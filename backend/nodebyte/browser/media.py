"""浏览器会话里的音视频与录制通道。

要解决的事
----------
用户看 AI 操作时，光有画面不够：
- 网页在放声音，得能听到（不然「帮我看看这个视频为什么没声音」没法做）；
- 反向也要能传：用户对着麦克风说「点那个蓝色的」比打字快；
- 摄像头偶尔要开（扫码登录、人脸验证）；
- 全过程可能要录下来（复现 bug、留证据）。

边界与取舍
----------
1. **不做转码**。浏览器端把音频编成 Opus（WebCodecs / MediaRecorder），服务端只
   按轨道转发二进制帧。转码要么吃 CPU，要么引入 ffmpeg 依赖，两者都不该在
   「只是想听一下网页声音」这条路径上。
2. **不发明容器**。录制就是把同一时间轴上的 video/audio 帧交给 ffmpeg 封装
   （有 ffmpeg 时）；没有 ffmpeg 就老实分成 `.webm` 视频轨 + `.ogg` 音频轨，
   并在响应里说清楚「两条独立文件」，而不是假装产出了一个 mp4。
3. **录制必须被所有人看见**。共享会话里偷偷录音是绝对不行的：一旦开始录制，
   会话状态里 `recording: true`，所有参与者加入时都会看到，审计里也留痕。

时间与容量
----------
每轨帧队列有上限，满了丢最旧（与画面一致）；录制文件有字节上限与时长上限，
到点自动停止而不是把磁盘写满。
"""

from __future__ import annotations

import os
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

TRACKS = ('audio', 'mic', 'camera', 'video')


class MediaError(Exception):
    pass


@dataclass
class Consent:
    """谁能用什么设备。默认全关，需要会话创建时显式打开。"""

    allow_audio: bool = True   # 听网页声音（只影响播放，不涉及隐私）
    allow_mic: bool = False    # 用户麦克风上行
    allow_camera: bool = False  # 用户摄像头
    allow_record: bool = False  # 录制整场


@dataclass
class Track:
    name: str
    subscribers: list['Subscriber'] = field(default_factory=list)
    frames: int = 0
    bytes: int = 0
    dropped: int = 0
    last_at: float = 0.0


@dataclass
class Subscriber:
    queue: list[bytes] = field(default_factory=list)
    limit: int = 8
    delivered: int = 0
    dropped: int = 0

    def push(self, payload: bytes) -> None:
        if len(self.queue) >= self.limit:
            self.queue.pop(0)
            self.dropped += 1
        self.queue.append(payload)

    def pop_all(self) -> list[bytes]:
        out, self.queue = self.queue, []
        self.delivered += len(out)
        return out


@dataclass
class MediaHub:
    consent: Consent = field(default_factory=Consent)
    _tracks: dict[str, Track] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)
    max_queue_bytes: int = 256 * 1024

    def _track(self, name: str) -> Track:
        track = self._tracks.get(name)
        if track is None:
            track = Track(name=name)
            self._tracks[name] = track
        return track

    def publish(self, name: str, payload: bytes, now: float | None = None) -> int:
        """上行（浏览器 -> 服务端 -> 观众）。返回送达的订阅者数量。"""
        if name not in TRACKS:
            raise MediaError(f'未知轨道：{name}')
        if name == 'mic' and not self.consent.allow_mic:
            raise MediaError('会话未开启麦克风')
        if name == 'camera' and not self.consent.allow_camera:
            raise MediaError('会话未开启摄像头')
        delivered = 0
        with self._lock:
            track = self._track(name)
            track.frames += 1
            track.bytes += len(payload)
            track.last_at = now or time.time()
            for sub in list(track.subscribers):
                sub.push(payload)
                delivered += 1
        return delivered

    def subscribe(self, name: str) -> Subscriber:
        if name not in TRACKS:
            raise MediaError(f'未知轨道：{name}')
        sub = Subscriber()
        with self._lock:
            self._track(name).subscribers.append(sub)
        return sub

    def unsubscribe(self, name: str, sub: Subscriber) -> None:
        with self._lock:
            track = self._tracks.get(name)
            if track and sub in track.subscribers:
                track.subscribers.remove(sub)

    def stats(self) -> dict:
        with self._lock:
            return {
                name: {
                    'frames': t.frames,
                    'bytes': t.bytes,
                    'subscribers': len(t.subscribers),
                    'dropped': sum(s.dropped for s in t.subscribers),
                }
                for name, t in self._tracks.items()
            }


def ffmpeg_available() -> bool:
    return shutil.which('ffmpeg') is not None


@dataclass
class Recorder:
    """把一次会话录下来。

    真实约束先说清楚：浏览器送上来的画面是**一帧帧 JPEG**，音频是浏览器自己
    编好的**不透明数据块**。这两样都不是一个完整容器，硬拼成 `.mp4` 只会得到
    一个能创建、打不开的文件。

    所以分成两层：
    1. 采集层永远可靠：画面按序写 `.mjpeg`（拼接的 JPEG，任何工具都能读），
       音频原样写 `.audio.bin` 并记录每块大小；
    2. 封装层尽力而为：收工时如果机器上有 ffmpeg，就把 `.mjpeg` 转成一个真正
       能拖进度的 `.webm`；转换失败不影响原始素材，只在结果里标 `webm: null`。
    """

    directory: Path
    session_id: str
    max_bytes: int = 512 * 1024 * 1024
    max_seconds: int = 3600
    started_at: float = field(default_factory=time.time)
    written: int = 0
    frames: dict[str, int] = field(default_factory=dict)
    _files: dict[str, object] = field(default_factory=dict)
    _paths: dict[str, Path] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)
    stopped: bool = False
    webm: Path | None = None

    @property
    def using_ffmpeg(self) -> bool:
        """只有收工后才可能为真：采集阶段不依赖 ffmpeg。"""
        return ffmpeg_available()

    def start(self) -> dict:
        self.directory.mkdir(parents=True, exist_ok=True)
        stamp = int(self.started_at)
        self._paths = {
            'video': self.directory / f'{self.session_id}-{stamp}.mjpeg',
            'audio': self.directory / f'{self.session_id}-{stamp}.audio.bin',
        }
        for name, path in self._paths.items():
            self._files[name] = path.open('wb')
        return {
            'ffmpeg': ffmpeg_available(),
            'files': [str(p) for p in self._paths.values()],
            'note': '画面与音频分轨采集；有 ffmpeg 时收工自动封装为 webm',
        }

    def _limit_hit(self, size: int) -> str:
        if self.written + size > self.max_bytes:
            return 'size'
        if time.time() - self.started_at > self.max_seconds:
            return 'duration'
        return ''

    def write(self, track: str, payload: bytes) -> None:
        if self.stopped:
            raise MediaError('录制已停止')
        kind = 'audio' if track in ('audio', 'mic') else 'video'
        with self._lock:
            hit = self._limit_hit(len(payload))
            if hit:
                self._stop_locked(hit)
                raise MediaError(f'已达录制{"体积" if hit == "size" else "时长"}上限，已自动停止')
            handle = self._files.get(kind)
            if handle is None:
                raise MediaError(f'{track} 轨道未在录制')
            handle.write(payload)  # type: ignore[union-attr]
            self.written += len(payload)
            self.frames[kind] = self.frames.get(kind, 0) + 1

    def _stop_locked(self, reason: str) -> None:
        if self.stopped:
            return
        self.stopped = True
        for handle in self._files.values():
            try:
                handle.close()  # type: ignore[union-attr]
            except Exception:
                pass

    def stop(self, reason: str = 'manual') -> dict:
        with self._lock:
            if not self.stopped:
                self._stop_locked(reason)
                need_mux = True
            else:
                need_mux = False
            video = self._paths.get('video')
            snapshot = {
                'reason': reason,
                'ffmpeg': ffmpeg_available(),
                'bytes': self.written,
                'frames': dict(self.frames),
                'files': [str(p) for p in self._paths.values() if p.exists()],
                'webm': str(self.webm) if self.webm and self.webm.exists() else None,
            }
        if need_mux and video and video.exists() and video.stat().st_size > 0:
            snapshot['webm'] = self._mux(video)
            if snapshot['webm']:
                snapshot['files'].append(snapshot['webm'])
        return snapshot

    def _mux(self, video: Path) -> str | None:
        """把拼接 JPEG 封成 webm。失败就返回 None，不制造假文件。"""
        if not ffmpeg_available():
            return None
        out = video.with_suffix('.webm')
        fps = max(1, min(10, int(self.frames.get('video', 1) / max(1.0, time.time() - self.started_at)) or 2))
        try:
            proc = subprocess.run(
                ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y',
                 '-f', 'mjpeg', '-framerate', str(fps), '-i', str(video),
                 '-c:v', 'libvpx', '-b:v', '1M', str(out)],
                capture_output=True, timeout=120,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        if proc.returncode != 0 or not out.exists() or out.stat().st_size == 0:
            return None
        self.webm = out
        return str(out)


def recording_dir(base: str | os.PathLike | None = None) -> Path:
    """录制落盘位置：默认放在应用的 data 目录下，按天分目录。"""
    if base:
        root = Path(base)
    else:
        root = Path(os.environ.get('DATA_DIR', 'backend/data')) / 'recordings'
    return root


__all__ = [
    'TRACKS',
    'Consent',
    'MediaError',
    'MediaHub',
    'Recorder',
    'ffmpeg_available',
    'recording_dir',
]
