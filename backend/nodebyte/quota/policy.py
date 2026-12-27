"""配额继承与合并。

这层逻辑只有一件事要做对：**冲突时谁赢**。所以规则写死在这里，
不散落在各处 if 里：

* 数量类：``min`` —— 越具体越优先，但撞不破上层天花板；
* 开关类：``and`` —— 任一上级关闭即关闭，下级不能开；
* 白名单类：交集。

每一列都允许 ``None`` 表示"未设置，继承上层"。这个区分是整套继承的基础：
把"没设过"和"显式设成 0"混在一起，就会出现"改了组上限，用户那边还挂着旧值"。
"""

from __future__ import annotations

from dataclasses import dataclass, fields
from typing import Any, Iterable, Optional

# 数量类：取最严
NUMERIC_FIELDS: tuple[str, ...] = (
    "cpu_cores",
    "mem_mb",
    "disk_gb",
    "gpu_count",
    "max_sandboxes",
    "max_phones",
    "max_devices",
    "max_controllers",
    "max_viewers",
    "ttl_minutes",
)

# 开关类：与逻辑，任一上级关闭即关闭
BOOLEAN_FIELDS: tuple[str, ...] = (
    "allow_anonymous_share",
    "allow_microphone",
)

# 白名单类：取交集
LIST_FIELDS: tuple[str, ...] = ("allowed_templates",)

SCOPES: tuple[str, ...] = ("system", "group", "user", "sandbox")


@dataclass(frozen=True)
class PolicyLayer:
    """一层策略。任何字段为 None 即表示该层不表态。"""

    scope: str
    scope_id: Optional[str] = None
    cpu_cores: Optional[float] = None
    mem_mb: Optional[int] = None
    disk_gb: Optional[int] = None
    gpu_count: Optional[int] = None
    max_sandboxes: Optional[int] = None
    max_phones: Optional[int] = None
    max_devices: Optional[int] = None
    max_controllers: Optional[int] = None
    max_viewers: Optional[int] = None
    ttl_minutes: Optional[int] = None
    allow_anonymous_share: Optional[bool] = None
    allow_microphone: Optional[bool] = None
    allowed_templates: Optional[tuple[str, ...]] = None

    def __post_init__(self) -> None:
        if self.scope not in SCOPES:
            raise ValueError(f"未知层级: {self.scope}")


@dataclass(frozen=True)
class Effective:
    """生效值 + 来源，便于界面显示"这个值哪来的"。"""

    field: str
    value: Any
    source: str
    source_id: Optional[str] = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "field": self.field,
            "value": self.value,
            "source": self.source,
            "source_id": self.source_id,
        }


def _layers_in_order(layers: Iterable[PolicyLayer]) -> list[PolicyLayer]:
    """按 system → group → user → sandbox 排序；同层重复即报错。"""

    ordered = sorted(layers, key=lambda layer: SCOPES.index(layer.scope))
    seen = {layer.scope for layer in ordered}
    if len(seen) != len(ordered):
        raise ValueError("同一个层级只能出现一次")
    return ordered


def _resolve_numeric(name: str, layers: list[PolicyLayer]) -> Effective | None:
    """取最严：任何一层给了值都要参与比较，来源记最严那层。"""

    candidates = [(getattr(layer, name), layer) for layer in layers if getattr(layer, name) is not None]
    if not candidates:
        return None
    value, layer = min(candidates, key=lambda item: item[0])
    return Effective(name, value, layer.scope, layer.scope_id)


def _resolve_bool(name: str, layers: list[PolicyLayer]) -> Effective | None:
    """与逻辑：只要有任意一层为 False，就为 False；来源记最严那层。"""

    stated = [(getattr(layer, name), layer) for layer in layers if getattr(layer, name) is not None]
    if not stated:
        return None
    for value, layer in stated:
        if not value:
            return Effective(name, False, layer.scope, layer.scope_id)
    value, layer = stated[-1]
    return Effective(name, True, layer.scope, layer.scope_id)


def _resolve_list(name: str, layers: list[PolicyLayer]) -> Effective | None:
    """交集：某一层没给就视为该层不限制；全都给了才算交集。"""

    stated = [(getattr(layer, name), layer) for layer in layers if getattr(layer, name) is not None]
    if not stated:
        return None
    allowed: set[str] = set(stated[0][0])
    for values, _layer in stated[1:]:
        allowed &= set(values)
    source = stated[-1][1]
    return Effective(name, tuple(sorted(allowed)), "intersection", source.scope_id)


def resolve(layers: Iterable[PolicyLayer]) -> dict[str, Effective]:
    """把多层策略合并成生效值表。"""

    ordered = _layers_in_order(layers)
    result: dict[str, Effective] = {}
    for name in NUMERIC_FIELDS:
        item = _resolve_numeric(name, ordered)
        if item is not None:
            result[name] = item
    for name in BOOLEAN_FIELDS:
        item = _resolve_bool(name, ordered)
        if item is not None:
            result[name] = item
    for name in LIST_FIELDS:
        item = _resolve_list(name, ordered)
        if item is not None:
            result[name] = item
    return result


def validate_user_override(base: Effective | None, proposed: Any, field: str) -> None:
    """校验用户级单项设置：只能更严，不能更宽。

    放宽必须改组或全局上限，而不是给单个人开特例——否则配额体系形同虚设。
    """

    if base is None:
        return
    if field in NUMERIC_FIELDS:
        if proposed is None:
            return
        if proposed > base.value:
            raise ValueError(f"{field} 只能下调（当前上限 {base.value}），放宽请改上层")
    elif field in BOOLEAN_FIELDS:
        if proposed is True and base.value is False:
            raise ValueError(f"{field} 已被上层关闭，下级不能开启")


def known_fields() -> tuple[str, ...]:
    return tuple(item.name for item in fields(PolicyLayer))
