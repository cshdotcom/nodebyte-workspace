"""动作闸门：控制 AI 能点多快、点多少次、哪些位置需要二次确认。

为什么要有这一层：图形操作是不可逆的（点掉一个"删除"就没了）。
所以这里做三件事，且都在**注入事件之前**判定：

* 速率——令牌桶限速，防止误入循环把桌面刷爆；
* 预算——单轮/单会话动作上限，循环能停住；
* 危险区——管理员配置的矩形区域（如"永久删除"按钮），命中即要求显式确认。
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable


@dataclass(frozen=True)
class GuardPolicy:
    max_actions: int = 200
    max_per_second: float = 8.0
    forbidden: tuple[tuple[int, int, int, int], ...] = ()  # 逻辑坐标 x, y, w, h
    confirm_kinds: tuple[str, ...] = ("click", "double_click", "right_click", "drag")


@dataclass
class Decision:
    allow: bool
    reason: str = ""
    need_confirm: bool = False


@dataclass
class ActionGuard:
    """按会话（通常是一个用户）维护动作预算与速率。"""

    policy: GuardPolicy = field(default_factory=GuardPolicy)
    clock: Callable[[], float] = time.monotonic
    _used: int = 0
    _tokens: float = 0.0
    _last: float = 0.0

    def __post_init__(self) -> None:
        self._tokens = self.policy.max_per_second
        self._last = self.clock()

    def reset(self) -> None:
        self._used = 0
        self._tokens = self.policy.max_per_second
        self._last = self.clock()

    def _refill(self) -> None:
        now = self.clock()
        elapsed = max(0.0, now - self._last)
        self._last = now
        self._tokens = min(
            self.policy.max_per_second, self._tokens + elapsed * self.policy.max_per_second
        )

    def _in_forbidden(self, x: int, y: int) -> bool:
        for fx, fy, fw, fh in self.policy.forbidden:
            if fx <= x < fx + fw and fy <= y < fy + fh:
                return True
        return False

    def check(self, kind: str, x: int | None = None, y: int | None = None) -> Decision:
        """在注入事件前调用；返回是否允许、是否需要确认。不消耗额度。"""

        if self._used >= self.policy.max_actions:
            return Decision(False, f"已达动作上限 {self.policy.max_actions}，请结束本轮")

        self._refill()
        if self._tokens < 1.0:
            return Decision(False, "动作过快，已被限速，请稍后再试")

        if (
            x is not None
            and y is not None
            and kind in self.policy.confirm_kinds
            and self._in_forbidden(x, y)
        ):
            return Decision(True, "目标位于受保护区，需要显式确认", need_confirm=True)

        return Decision(True)

    def commit(self) -> None:
        """真正注入事件后调用，记账。"""

        self._refill()
        self._tokens = max(0.0, self._tokens - 1.0)
        self._used += 1
