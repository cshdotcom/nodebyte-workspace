"""画面分发：一帧进、多路出。

要点
----
- **只保留最新一帧**：浏览器画面看的是「现在」，慢的观众看旧帧没有意义；
- **慢消费者丢帧而不是排队**：队列满就丢最旧的，保证不会因为某个卡住的前端
  把整条链路拖死（这在远程桌面里比「一帧不丢」重要得多）；
- 帧率与质量由采样端控制，这里不做转码——转码要么吃 CPU，要么引入依赖。

线程模型：put() 可能在浏览器采样线程里调用，subscribe() 在请求线程/事件循环里，
所以用一把锁保护字典与计数器；队列本身是 thread-safe 的 LifoQueue。
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from queue import Empty, Full, LifoQueue


@dataclass
class Frame:
    data: bytes
    mime: str = 'image/jpeg'
    at: float = 0.0
    seq: int = 0


@dataclass
class Subscriber:
    queue: LifoQueue
    created_at: float
    dropped: int = 0
    delivered: int = 0

    def push(self, frame: Frame) -> None:
        try:
            self.queue.put_nowait(frame)
        except Full:
            # 满 -> 先丢一个最旧的再塞，保证「最新帧一定进得去」
            try:
                self.queue.get_nowait()
            except Empty:
                pass
            try:
                self.queue.put_nowait(frame)
            except Full:
                pass
            self.dropped += 1


@dataclass
class FrameHub:
    max_queue: int = 2
    _frames: dict[str, Frame] = field(default_factory=dict)
    _subs: dict[str, list[Subscriber]] = field(default_factory=dict)
    _seq: dict[str, int] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def put(self, session_id: str, data: bytes, mime: str = 'image/jpeg', at: float | None = None) -> Frame:
        now = at if at is not None else time.time()
        with self._lock:
            seq = self._seq.get(session_id, 0) + 1
            self._seq[session_id] = seq
            frame = Frame(data=data, mime=mime, at=now, seq=seq)
            self._frames[session_id] = frame
            subs = list(self._subs.get(session_id, ()))
        for sub in subs:
            sub.push(frame)
        return frame

    def latest(self, session_id: str) -> Frame | None:
        with self._lock:
            return self._frames.get(session_id)

    def subscribe(self, session_id: str) -> Subscriber:
        sub = Subscriber(queue=LifoQueue(maxsize=self.max_queue), created_at=time.time())
        with self._lock:
            self._subs.setdefault(session_id, []).append(sub)
            latest = self._frames.get(session_id)
        if latest is not None:
            sub.push(latest)  # 新观众先看到当前画面，不用等下一次刷新
        return sub

    def unsubscribe(self, session_id: str, sub: Subscriber) -> None:
        with self._lock:
            subs = self._subs.get(session_id) or []
            if sub in subs:
                subs.remove(sub)
            if not subs:
                self._subs.pop(session_id, None)

    def drop(self, session_id: str) -> None:
        with self._lock:
            self._frames.pop(session_id, None)
            self._subs.pop(session_id, None)
            self._seq.pop(session_id, None)

    def stats(self, session_id: str) -> dict:
        with self._lock:
            frame = self._frames.get(session_id)
            subs = list(self._subs.get(session_id) or [])
        return {
            'has_frame': frame is not None,
            'seq': frame.seq if frame else 0,
            'bytes': len(frame.data) if frame else 0,
            'mime': frame.mime if frame else None,
            'subscribers': len(subs),
            'dropped': sum(s.dropped for s in subs),
        }
