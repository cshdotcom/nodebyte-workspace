"""沙箱进程存活血名单。

为什么要有白名单：沙箱里跑的容器可能被塞进挖矿进程、反弹 shell 或
长期驻留的守护进程。存活判定只认"该有的进程"，出现不该有的名字就
报警，而不是等资源被吃掉才发现。
"""

from __future__ import annotations

from dataclasses import dataclass

# 工作区与云手机分别认哪些进程名
WORKSPACE_ALLOWED = frozenset(
    {
        'Xvfb',
        'xfwm4',
        'x11vnc',
        'websockify',
        'selkies',
        'python3',
        'node',
        'nginx',
        'tini',
        'pulseaudio',
        'dbus-daemon',
    }
)

PHONE_ALLOWED = frozenset(
    {
        'init',
        'redroid',
        'android.hardware',
        'surfaceflinger',
        'zygote',
        'adbd',
        'mediaserver',
        'netd',
        'logd',
    }
)

# 明确高危：见到就报，不讨论
FORBIDDEN = frozenset(
    {
        'xmrig',
        'minerd',
        'cpuminer',
        'kdevtmpfsi',
        'kinsing',
        'nc',
        'ncat',
        'socat',
        'nc.traditional',
        'ttyd',
        'chisel',
        'frpc',
        'ngrok',
    }
)


@dataclass(frozen=True)
class ProcessReport:
    alive: bool
    missing: tuple[str, ...]
    unexpected: tuple[str, ...]
    forbidden: tuple[str, ...]

    @property
    def healthy(self) -> bool:
        return self.alive and not self.forbidden

    def as_dict(self) -> dict:
        return {
            'alive': self.alive,
            'healthy': self.healthy,
            'missing': list(self.missing),
            'unexpected': list(self.unexpected),
            'forbidden': list(self.forbidden),
        }


def _normalize(name: str) -> str:
    return (name or '').strip().split('/')[-1].lower()


def allowlist_for(kind: str) -> frozenset[str]:
    return PHONE_ALLOWED if kind == 'phone' else WORKSPACE_ALLOWED


def inspect(
    processes: list[str],
    *,
    kind: str = 'workspace',
    required: tuple[str, ...] = ('tini', 'Xvfb'),
    allowed: frozenset[str] | None = None,
) -> ProcessReport:
    """按白名单体检：必备在不在、有没有多余、有没有明确高危。"""

    names = {_normalize(name) for name in processes if name}
    whitelist = allowed or allowlist_for(kind)
    normalized_required = tuple(_normalize(item) for item in required)

    missing = tuple(item for item in normalized_required if item not in names)
    forbidden = tuple(sorted(names & FORBIDDEN))
    unexpected = tuple(
        sorted(name for name in names if name not in whitelist and name not in FORBIDDEN)
    )
    alive = bool(names)

    return ProcessReport(
        alive=alive,
        missing=missing,
        unexpected=unexpected,
        forbidden=forbidden,
    )


def should_stop(report: ProcessReport, *, stop_on_unexpected: bool = False) -> bool:
    """该不该停箱：有高危必停；缺必备进程算失活，也停。"""

    if report.forbidden:
        return True
    if not report.alive or report.missing:
        return True
    return stop_on_unexpected and bool(report.unexpected)
