"""能力开关：谁可以自己加连接器、MCP 服务器、技能。

与配额同一个思路——管理员定默认，分组和个人只能收紧不能放宽。
区别在类型：这里是布尔（允许/禁止）与数量上限，布尔用"与"合并，
数量用"最小正数"（0 = 不限）。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional


class CapabilityDenied(PermissionError):
    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind = kind


KINDS = ('connector', 'mcp_server', 'skill', 'oauth_client')

_KIND_FIELDS = {
    'connector': ('allow_user_connectors', 'max_connectors_per_user'),
    'mcp_server': ('allow_user_mcp_servers', 'max_mcp_servers_per_user'),
    'skill': ('allow_user_skills', 'max_skills_per_user'),
    'oauth_client': ('allow_user_oauth_clients', 'max_oauth_clients_per_user'),
}

_BOOL_FIELDS = (
    'allow_user_connectors',
    'allow_user_mcp_servers',
    'allow_user_skills',
    'allow_user_oauth_clients',
    'allow_user_publish',
    'allow_public_sharing',
)

_NUM_FIELDS = (
    'max_connectors_per_user',
    'max_mcp_servers_per_user',
    'max_skills_per_user',
    'max_oauth_clients_per_user',
)


@dataclass(frozen=True)
class Capabilities:
    """默认值取"允许但有数量上限"：新装环境不会一上来就把用户锁死。"""

    allow_user_connectors: bool = True
    allow_user_mcp_servers: bool = True
    allow_user_skills: bool = True
    allow_user_publish: bool = True
    allow_public_sharing: bool = True
    max_connectors_per_user: int = 10
    max_mcp_servers_per_user: int = 5
    max_skills_per_user: int = 20
    allow_user_oauth_clients: bool = True
    max_oauth_clients_per_user: int = 5

    def __post_init__(self) -> None:
        for name in _NUM_FIELDS:
            value = getattr(self, name)
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise ValueError(f'{name} 必须是非负整数')

    def as_dict(self) -> dict:
        return {name: getattr(self, name) for name in _BOOL_FIELDS + _NUM_FIELDS}

    @classmethod
    def from_dict(cls, payload: Optional[dict]) -> 'Capabilities':
        if not payload:
            return cls()
        kwargs: dict = {}
        for name in _BOOL_FIELDS:
            if name in payload:
                kwargs[name] = bool(payload[name])
        for name in _NUM_FIELDS:
            if name in payload:
                value = payload[name]
                if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                    raise ValueError(f'{name} 必须是非负整数')
                kwargs[name] = value
        return cls(**kwargs)

    # -- 查询 ---------------------------------------------------------

    def allowed(self, kind: str) -> bool:
        if kind not in _KIND_FIELDS:
            raise CapabilityDenied(kind, f'未知类型: {kind}')
        return getattr(self, _KIND_FIELDS[kind][0])

    def limit(self, kind: str) -> int:
        if kind not in _KIND_FIELDS:
            raise CapabilityDenied(kind, f'未知类型: {kind}')
        return getattr(self, _KIND_FIELDS[kind][1])


def validate_override(base: Capabilities, override: dict, scope: str = 'override') -> dict:
    """覆盖只能收紧：把 True 改 False、把上限改小；反之直接报错。"""

    if not isinstance(override, dict):
        raise ValueError(f'{scope} 必须是对象')
    for name in _BOOL_FIELDS:
        if name in override:
            wanted = bool(override[name])
            if wanted and not getattr(base, name):
                raise ValueError(f'{scope}.{name} 不得放宽（全局已禁止）')
    for name in _NUM_FIELDS:
        if name in override:
            value = override[name]
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise ValueError(f'{scope}.{name} 必须是非负整数')
            base_value = getattr(base, name)
            if value == 0:
                raise ValueError(f'{scope}.{name} 不得改为不限（全局上限 {base_value}）')
            if base_value > 0 and value > base_value:
                raise ValueError(f'{scope}.{name} 不得放宽（全局上限 {base_value}）')
    return override


def merge(base: Capabilities, overrides: Iterable[dict]) -> Capabilities:
    values = base.as_dict()
    for override in overrides:
        validate_override(base, override)
        for name in _BOOL_FIELDS:
            if name in override:
                values[name] = values[name] and bool(override[name])
        for name in _NUM_FIELDS:
            if name in override:
                candidates = [v for v in (values[name], override[name]) if v > 0]
                values[name] = min(candidates) if candidates else 0
    return Capabilities(**values)


def resolve_capabilities(
    base: Capabilities,
    group_policies: dict[str, dict] | None = None,
    user_group_ids: list[str] | None = None,
    user_policy: dict | None = None,
) -> Capabilities:
    layers: list[dict] = []
    for group_id in user_group_ids or []:
        layer = (group_policies or {}).get(str(group_id))
        if layer:
            layers.append(layer)
    if user_policy:
        layers.append(user_policy)
    return merge(base, layers)


def assert_can_create(caps: Capabilities, kind: str, current_count: int = 0) -> None:
    """建连接器/MCP/技能前的闸门。"""

    if not caps.allowed(kind):
        raise CapabilityDenied(kind, f'管理员已关闭"用户自建{_label(kind)}"')
    limit = caps.limit(kind)
    if limit and current_count >= limit:
        label = '自建' + _label(kind)
        raise CapabilityDenied(kind, f'已达{label}上限（{limit} 个）')


def _label(kind: str) -> str:
    return {'connector': '连接器', 'mcp_server': 'MCP 服务器', 'skill': '技能'}.get(kind, kind)
