"""浏览器的控制权租约：谁在操作这个浏览器。

为什么需要它
------------
同一个浏览器画面，AI 和用户都可能操作。如果两边同时发鼠标事件，就会出现
「AI 在点 A，用户点了 B，结果点到了 C」这种谁都说不清的状态。真实产品（云桌面、
远程协助）都是同一时刻只有一个控制器，其余人只读。

规则（按「安全的一侧总是用户」设计）
------------------------------------
1. 空闲时任何一方都可以申请，先到先得；
2. **用户可以随时从 AI 手里接管**，不需要 AI 同意——这是用户点「接管」按钮的语义；
3. **AI 不能从用户手里抢**，必须等用户释放、或租约自然过期；
4. 用户租约过期后回到空闲，而不是直接还给 AI，避免用户只是去接个电话、AI 就在
   他背后继续点；
5. 每次转移都记审计，出问题能复盘「那一刻到底谁在操作」。

时间由调用方传入（now），不在内部读时钟，方便测试与回放。
"""

from __future__ import annotations

from dataclasses import dataclass, field

AI = 'ai'
USER = 'user'
ACTORS = (AI, USER)

# 「AI 卡住了，问用户要不要接手」的中间态：此时谁都没有输入权，直到用户答复。
PENDING = 'pending'


class LeaseError(Exception):
    """非法申请（比如 AI 试图抢用户的控制权）。"""


@dataclass
class LeasePolicy:
    # 用户空闲多久后自动放手（秒）。0 表示永不自动放手。
    user_idle_seconds: int = 300
    # AI 一次操作序列的租约；AI 每发一个动作都会续期，所以这只是兜底
    ai_lease_seconds: int = 120
    # 用户是否允许接管 AI（产品语义上必须为真，留成配置是为了可回滚）
    allow_user_preempt: bool = True
    # 用户放手后，AI 是否自动拿回（默认不，等 AI 侧主动申请，避免惊吓）
    auto_return_to_ai: bool = False


@dataclass
class Lease:
    holder: str = ''  # '' = 空闲
    since: float = 0.0
    last_action_at: float = 0.0
    policy: LeasePolicy = field(default_factory=LeasePolicy)
    # AI 请求协助：''=无；否则是等待用户答复的原因说明
    help_reason: str = ''
    help_requested_at: float = 0.0
    # 用户交回时留给 AI 的说明（例如「验证码已经填好了」）
    handback_note: str = ''

    # -- 查询 ------------------------------------------------------
    def current(self, now: float) -> str:
        self._expire(now)
        return self.holder

    def _ttl(self) -> int:
        return self.policy.user_idle_seconds if self.holder == USER else self.policy.ai_lease_seconds

    def _expire(self, now: float) -> None:
        if not self.holder:
            return
        ttl = self._ttl()
        if ttl and now - self.last_action_at >= ttl:
            self.holder = ''
            self.since = 0.0

    # -- 变更 ------------------------------------------------------
    def acquire(self, actor: str, now: float, *, force: bool = False) -> None:
        if actor not in ACTORS:
            raise LeaseError(f'未知操作方：{actor}')
        self._expire(now)
        if self.help_reason:
            if actor == USER:
                self.accept_help(now)
                return
            raise LeaseError('正在等待用户答复协助请求，AI 不能继续操作')
        if self.holder == actor:
            self.last_action_at = now
            return
        if self.holder == '':
            self._grant(actor, now)
            return
        if self.holder == AI and actor == USER:
            if not self.policy.allow_user_preempt:
                raise LeaseError('策略禁止用户接管')
            self._grant(actor, now)
            return
        if self.holder == USER and actor == AI:
            if not force:
                raise LeaseError('用户正在操作，AI 必须等待释放')
            self._grant(actor, now)
            return
        raise LeaseError(f'{self.holder} 持有控制权，{actor} 不能直接获取')

    def release(self, actor: str, now: float) -> None:
        self._expire(now)
        if self.holder != actor:
            raise LeaseError(f'{actor} 没有控制权，无法释放')
        self.holder = ''
        self.since = 0.0
        if self.policy.auto_return_to_ai:
            self._grant(AI, now)

    def touch(self, actor: str, now: float) -> None:
        """动作心跳：续期，顺便确认操作方确实是当前持有者。"""
        self._expire(now)
        if self.holder != actor:
            raise LeaseError(f'{actor} 当前没有控制权')
        self.last_action_at = now

    def _grant(self, actor: str, now: float) -> None:
        self.holder = actor
        self.since = now
        self.last_action_at = now
        # 拿到控制权意味着协助请求已被处理
        self.help_reason = ''
        self.help_requested_at = 0.0

    # -- 求助流程 --------------------------------------------------
    def request_help(self, reason: str, now: float) -> None:
        """AI 主动把控制权让出来，请用户接手。

        这比「AI 一直瞎点」有价值得多：登录、验证码、需要人判断的图表，
        AI 自己越试越糟，交给人反而更快。
        """
        if self.holder != AI:
            raise LeaseError('只有正在操作的 AI 才能发起协助请求')
        if not reason.strip():
            raise LeaseError('请求协助必须说明原因，否则用户不知道要做什么')
        self.holder = ''
        self.since = 0.0
        self.help_reason = reason.strip()[:500]
        self.help_requested_at = now
        self.last_action_at = now

    def accept_help(self, now: float) -> None:
        if not self.help_reason:
            raise LeaseError('当前没有待处理的协助请求')
        self._grant(USER, now)

    def decline_help(self, now: float) -> None:
        if not self.help_reason:
            raise LeaseError('当前没有待处理的协助请求')
        self.help_reason = ''
        self.help_requested_at = 0.0
        self._grant(AI, now)  # 用户不接，控制权还给 AI，让它换个办法

    def handback(self, note: str, now: float) -> None:
        """用户做完交回：控制权回 AI，并留一句说明。"""
        if self.holder != USER:
            raise LeaseError('只有正在操作的用户才能交回')
        self.handback_note = (note or '').strip()[:500]
        self._grant(AI, now)

    def help_pending(self) -> bool:
        return bool(self.help_reason)

    # -- 展示 ------------------------------------------------------
    def describe(self, now: float) -> dict:
        self._expire(now)
        return {
            'holder': self.holder or None,
            'since': self.since or None,
            'idle_seconds': round(now - self.last_action_at, 1) if self.holder else None,
            'help': {
                'pending': bool(self.help_reason),
                'reason': self.help_reason or None,
                'requested_at': self.help_requested_at or None,
            },
            'handback_note': self.handback_note or None,
            'policy': {
                'user_idle_seconds': self.policy.user_idle_seconds,
                'ai_lease_seconds': self.policy.ai_lease_seconds,
                'allow_user_preempt': self.policy.allow_user_preempt,
                'auto_return_to_ai': self.policy.auto_return_to_ai,
            },
        }


@dataclass
class AuditEntry:
    at: float
    actor: str
    action: str
    detail: str = ''


class AuditLog:
    """环形审计：只保留最近 N 条，避免长会话把内存吃光。"""

    def __init__(self, limit: int = 500):
        self.limit = limit
        self._entries: list[AuditEntry] = []

    def add(self, at: float, actor: str, action: str, detail: str = '') -> None:
        self._entries.append(AuditEntry(at=at, actor=actor, action=action, detail=detail))
        if len(self._entries) > self.limit:
            del self._entries[: len(self._entries) - self.limit]

    def recent(self, n: int = 50) -> list[dict]:
        return [
            {'at': e.at, 'actor': e.actor, 'action': e.action, 'detail': e.detail}
            for e in self._entries[-n:]
        ]
