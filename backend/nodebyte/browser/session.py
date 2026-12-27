"""浏览器会话注册表。

一个会话 = 一个被控浏览器 + 一份控制权租约 + 一份审计 + 一路画面。

刻意做成**进程内**的：浏览器本身活在这个进程的旁边，进程一重启浏览器就没了，
把会话写进数据库只会留下一堆指向已死浏览器的行。需要跨重启保留的是「用户看过
什么」，那属于聊天记录/审计落盘，不属于这里。
"""

from __future__ import annotations

import hashlib
import os
import time
import uuid
from dataclasses import dataclass, field

from .cdp import CDP, CDPError
from .frames import FrameHub
from .lease import AI, USER, AuditLog, Lease, LeasePolicy


class SessionError(Exception):
    pass


@dataclass
class FakeDriver:
    """没有真实浏览器时的占位驱动。

    存在的意义不是「假装能用」，而是让权限、租约、画面分发、路由这些逻辑
    能在没有 Chromium 的环境里被真实执行和测试；`/status` 会明确报告
    `driver: "fake"`，不会让人误以为 AI 真的在点网页。
    """

    url: str = 'about:blank'
    width: int = 1280
    height: int = 800
    _png: bytes = b''

    def _frame(self) -> bytes:
        if self._png:
            return self._png
        try:
            from PIL import Image, ImageDraw

            img = Image.new('RGB', (self.width, self.height), (24, 26, 30))
            draw = ImageDraw.Draw(img)
            draw.text((24, 24), f'fake browser\n{self.url}', fill=(230, 230, 230))
            import io

            buf = io.BytesIO()
            img.save(buf, format='JPEG', quality=60)
            self._png = buf.getvalue()
        except Exception:
            self._png = (
                b'\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00'
                b'\xff\xdb\x00C\x00' + b'\x08' * 64 + b'\xff\xc9\x00\x0b\x08\x00\x01\x00\x01'
                b'\x01\x01\x11\x00\xff\xda\x00\x08\x01\x01\x00\x00?\x00\xd2\xcf \xff\xd9'
            )
        return self._png

    def navigate(self, url: str) -> dict:
        self.url = url
        return {'frameId': 'fake'}

    def screenshot(self, fmt: str = 'jpeg', quality: int = 70) -> bytes:
        return self._frame()

    def evaluate(self, expression: str):
        return {'title': 'Fake page', 'url': self.url, 'text': '', 'links': [], 'w': self.width, 'h': self.height}

    def click(self, x: float, y: float) -> None:
        return None

    def type_text(self, text: str) -> None:
        return None

    def press_key(self, key: str) -> None:
        return None

    def scroll(self, dx: float, dy: float) -> None:
        return None

    def close(self) -> None:
        return None


@dataclass
class BrowserSession:
    id: str
    owner_id: str
    conversation_id: str | None
    driver: object
    lease: Lease
    audit: AuditLog
    url: str = 'about:blank'
    created_at: float = field(default_factory=time.time)
    dpr: float = 1.0
    closed: bool = False

    def view(self, now: float | None = None) -> dict:
        now = now if now is not None else time.time()
        return {
            'id': self.id,
            'owner_id': self.owner_id,
            'conversation_id': self.conversation_id,
            'url': self.url,
            'created_at': self.created_at,
            'closed': self.closed,
            'lease': self.lease.describe(now),
            'audit': self.audit.recent(20),
        }


def _session_id(owner_id: str, conversation_id: str | None) -> str:
    raw = f'{owner_id}:{conversation_id or ""}:{uuid.uuid4().hex}'
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def driver_from_env(url: str, cdp_url: str | None = None) -> tuple[object, str]:
    """按配置造驱动：有 CDP 端点就连真的，否则给占位驱动并如实标注。"""
    cdp = cdp_url if cdp_url is not None else os.environ.get('BROWSER_CDP_URL', '')
    if not cdp:
        return FakeDriver(url=url), 'fake'
    try:
        return CDP(cdp).connect(), 'cdp'
    except (CDPError, OSError):
        # 连不上不抛给用户：让他们看到 fake 画面 + 状态里的原因，比 500 好排
        return FakeDriver(url=url), 'cdp-unreachable'


@dataclass
class Registry:
    hub: FrameHub = field(default_factory=FrameHub)
    policy: LeasePolicy = field(default_factory=LeasePolicy)
    _sessions: dict[str, BrowserSession] = field(default_factory=dict)

    def create(self, owner_id: str, conversation_id: str | None, url: str = 'about:blank',
               dpr: float = 1.0, cdp_url: str | None = None) -> BrowserSession:
        driver, kind = driver_from_env(url, cdp_url)
        session = BrowserSession(
            id=_session_id(owner_id, conversation_id),
            owner_id=owner_id,
            conversation_id=conversation_id,
            driver=driver,
            lease=Lease(policy=self.policy),
            audit=AuditLog(),
            url=url,
            dpr=dpr,
        )
        try:
            driver.kind = kind  # type: ignore[attr-defined]
        except Exception:
            pass
        self._sessions[session.id] = session
        session.audit.add(session.created_at, 'system', 'create', f'{kind} {url}')
        return session

    def get(self, session_id: str) -> BrowserSession:
        session = self._sessions.get(session_id)
        if session is None or session.closed:
            raise SessionError('会话不存在或已关闭')
        return session

    def list_for(self, owner_id: str | None) -> list[BrowserSession]:
        items = [s for s in self._sessions.values() if not s.closed]
        if owner_id is not None:
            items = [s for s in items if s.owner_id == owner_id]
        return sorted(items, key=lambda s: s.created_at, reverse=True)

    def close(self, session_id: str) -> None:
        session = self.get(session_id)
        try:
            session.driver.close()  # type: ignore[attr-defined]
        except Exception:
            pass
        session.closed = True
        self.hub.drop(session_id)
        self._sessions.pop(session_id, None)

    def sweep_idle(self, now: float) -> int:
        """回收彻底空闲的会话（没人持权且很久没人操作），避免占着内存。"""
        removed = 0
        for sid, session in list(self._sessions.items()):
            if session.lease.current(now) == '' and now - session.lease.last_action_at > 3600:
                self.close(sid)
                removed += 1
        return removed


__all__ = [
    'AI',
    'USER',
    'BrowserSession',
    'FakeDriver',
    'Registry',
    'SessionError',
    'driver_from_env',
]
