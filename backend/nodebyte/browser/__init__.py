"""共视浏览器：AI 与用户看同一块屏幕、共用同一套动作。

模块分工：
- :mod:`cdp`     最小 CDP 客户端（不依赖 playwright）
- :mod:`lease`   控制权租约、协助请求、审计
- :mod:`frames`  画面只留最新一帧、慢观众丢帧
- :mod:`tools`   动作集（AI 与用户共用同一个入口）
- :mod:`session` 进程内会话注册表
- :mod:`media`   音视频轨道与录制
- ``nodebyte.routers.browser``  HTTP / WebSocket 入口
"""

from .lease import AI, USER, AuditLog, Lease, LeaseError, LeasePolicy
from .media import Consent, MediaError, MediaHub, Recorder
from .session import BrowserSession, Registry, SessionError, driver_from_env
from .tools import BrowserTools, ToolDenied, tool_catalog

__all__ = [
    'AI',
    'USER',
    'AuditLog',
    'BrowserSession',
    'BrowserTools',
    'Consent',
    'Lease',
    'LeaseError',
    'LeasePolicy',
    'MediaError',
    'MediaHub',
    'Recorder',
    'Registry',
    'SessionError',
    'ToolDenied',
    'driver_from_env',
    'tool_catalog',
]
