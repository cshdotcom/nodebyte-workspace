"""沙箱生命周期：到期后是"停"还是"删"，以及数据留不留。

现实里最容易出事的是**误删**：到期自动清理把用户数据一起抹掉。
所以这里把状态与动作分开表达，并且"删除"永远要求显式配置，
默认到期只做 stop（保留卷）。

状态机：

    creating → running → idle → stopped → deleted
                   ↑        │
                   └────────┘   (再次有活动)

``idle`` 不等于 ``stopped``：idle 表示"AI 没在干活但容器还活着"，
超过等待期才真正 stop。这样正在思考的长任务不会被误杀。
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class State(str, Enum):
    CREATING = 'creating'
    RUNNING = 'running'
    IDLE = 'idle'
    STOPPED = 'stopped'
    DELETED = 'deleted'


class Action(str, Enum):
    """到期执行什么。"""

    STOP = 'stop'  # 停容器，保留卷
    STOP_KEEP_VOLUME = 'stop_keep_volume'  # 等价于 STOP，语义更明确
    STOP_PURGE_VOLUME = 'stop_purge_volume'  # 停容器并删卷
    DELETE = 'delete'  # 容器与卷全删
    ARCHIVE = 'archive'  # 停容器 + 打包卷，保留可恢复归档


# 允许的迁移：其余一律视为非法，避免出现"已删除又变成运行中"
_ALLOWED: dict[State, set[State]] = {
    State.CREATING: {State.RUNNING, State.STOPPED, State.DELETED},
    State.RUNNING: {State.IDLE, State.STOPPED, State.DELETED},
    State.IDLE: {State.RUNNING, State.STOPPED, State.DELETED},
    State.STOPPED: {State.RUNNING, State.DELETED},
    State.DELETED: set(),
}


class LifecycleError(ValueError):
    """非法迁移或非法配置。"""


@dataclass(frozen=True)
class Policy:
    """沙箱存活策略。时间单位为秒，``0`` 表示不启用该阶段。"""

    idle_grace: int = 600  # 空闲多久算 idle
    stop_after_idle: int = 1800  # idle 多久后停容器
    expire_after: int = 0  # 总寿命，0 表示不强制
    on_expire: Action = Action.STOP_KEEP_VOLUME  # 到期动作
    keep_volume: bool = True  # 停容器时是否保留卷

    def __post_init__(self) -> None:
        for name in ('idle_grace', 'stop_after_idle', 'expire_after'):
            if getattr(self, name) < 0:
                raise LifecycleError(f'{name} 不能为负')
        if self.stop_after_idle and self.idle_grace and self.stop_after_idle < self.idle_grace:
            raise LifecycleError('stop_after_idle 不能小于 idle_grace')
        if self.on_expire in (Action.DELETE, Action.STOP_PURGE_VOLUME) and self.keep_volume:
            raise LifecycleError('删除类动作与 keep_volume=True 矛盾，请显式关闭保留')

    @property
    def destroys_data(self) -> bool:
        return self.on_expire in (Action.DELETE, Action.STOP_PURGE_VOLUME)


@dataclass
class Sandbox:
    """一个沙箱的运行期状态。"""

    sandbox_id: str
    state: State = State.CREATING
    created_at: int = 0
    last_active_at: int = 0
    stopped_at: Optional[int] = None

    def transited(self, target: State, now: int) -> 'Sandbox':
        allowed = _ALLOWED[self.state]
        if target not in allowed:
            raise LifecycleError(f'非法状态迁移: {self.state} -> {target}')
        self.state = target
        if target is State.STOPPED:
            self.stopped_at = now
        return self


def next_state(sandbox: Sandbox, now: int, policy: Policy) -> State:
    """根据时间与策略算出"现在应该是什么状态"。

    纯函数：不碰容器，只回答状态问题，便于先测逻辑再接 Docker。
    """

    if sandbox.state in (State.DELETED, State.STOPPED, State.CREATING):
        return sandbox.state

    if policy.expire_after and now - sandbox.created_at >= policy.expire_after:
        return State.STOPPED

    inactive = now - sandbox.last_active_at
    if policy.stop_after_idle and inactive >= policy.stop_after_idle:
        return State.STOPPED
    if policy.idle_grace and inactive >= policy.idle_grace:
        return State.IDLE
    return State.RUNNING


def expiry_action(policy: Policy) -> Action:
    """到期动作统一在这里决定，避免各条清理路径各写一套。"""

    if policy.on_expire is Action.STOP_KEEP_VOLUME and not policy.keep_volume:
        return Action.STOP_PURGE_VOLUME
    return policy.on_expire


@dataclass(frozen=True)
class CleanupPlan:
    """清理计划：要执行什么，以及会不会动数据。"""

    action: Action
    stop_container: bool
    remove_volume: bool
    archive_volume: bool

    @property
    def is_destructive(self) -> bool:
        return self.remove_volume


def plan_cleanup(policy: Policy) -> CleanupPlan:
    action = expiry_action(policy)
    if action is Action.DELETE:
        return CleanupPlan(action, True, True, False)
    if action is Action.STOP_PURGE_VOLUME:
        return CleanupPlan(action, True, True, False)
    if action is Action.ARCHIVE:
        return CleanupPlan(action, True, False, True)
    # 默认：只停容器，卷原样保留
    return CleanupPlan(action, True, False, False)


def describe(policy: Policy) -> dict:
    """给管理界面用的可读摘要。"""

    plan = plan_cleanup(policy)
    return {
        'idle_grace': policy.idle_grace,
        'stop_after_idle': policy.stop_after_idle,
        'expire_after': policy.expire_after,
        'action': plan.action.value,
        'destroys_data': plan.is_destructive,
        'keeps_volume': not plan.remove_volume,
    }
