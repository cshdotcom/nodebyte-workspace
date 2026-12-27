"""分享与多人协作：分享对话、分享图形界面、分享给谁。

三条原则写在这里，前端只管渲染：

1. **分享界面 = 分享一个有权限边界的入口**，不是把容器端口直接暴露；
2. 公开分享默认**必须登录**；管理员可以把某个分享显式设为"免登录可看"，
   但免登录永远只能看（viewer），不能控制；
3. 控制者数量受管理员配额约束（``max_controllers``），并且支持抢占：
   后到的人可以接管，被接管者降级为观看者，避免多人抢鼠标。
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from dataclasses import dataclass
from typing import Iterable, Optional

MODES = ('conversation', 'screen')
ROLES = ('viewer', 'controller')
ROLE_ORDER = {'viewer': 0, 'controller': 1}


class ShareError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class SharePolicy:
    """一个分享链接的规则。"""

    mode: str = 'screen'
    allow_anonymous: bool = False  # 免登录观看（永远只读）
    allow_control: bool = True
    max_controllers: int = 1
    allow_preempt: bool = True
    expires_in_hours: int = 24

    def __post_init__(self) -> None:
        if self.mode not in MODES:
            raise ShareError('invalid_mode', f'未知分享类型: {self.mode}')
        if not 0 <= self.max_controllers <= 8:
            raise ShareError('invalid_policy', 'max_controllers 需在 0–8 之间')
        if not 1 <= self.expires_in_hours <= 24 * 30:
            raise ShareError('invalid_policy', '有效期需在 1 小时到 30 天之间')
        if self.allow_anonymous and self.allow_control:
            # 免登录还能控制，等于把机器交给互联网
            raise ShareError('invalid_policy', '免登录分享不能同时允许控制')

    def as_dict(self) -> dict:
        return {
            'mode': self.mode,
            'allow_anonymous': self.allow_anonymous,
            'allow_control': self.allow_control,
            'max_controllers': self.max_controllers,
            'allow_preempt': self.allow_preempt,
            'expires_in_hours': self.expires_in_hours,
        }

    @classmethod
    def from_dict(cls, payload: Optional[dict]) -> 'SharePolicy':
        if not payload:
            return cls()
        kwargs = {}
        for name in ('mode',):
            if name in payload:
                if not isinstance(payload[name], str):
                    raise ShareError('invalid_policy', f'{name} 必须是字符串')
                kwargs[name] = payload[name]
        for name in ('allow_anonymous', 'allow_control', 'allow_preempt'):
            if name in payload:
                kwargs[name] = bool(payload[name])
        for name in ('max_controllers', 'expires_in_hours'):
            if name in payload:
                value = payload[name]
                if not isinstance(value, int) or isinstance(value, bool):
                    raise ShareError('invalid_policy', f'{name} 必须是整数')
                kwargs[name] = value
        return cls(**kwargs)


def new_share_token() -> str:
    return secrets.token_urlsafe(24)


def hash_share_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def token_matches(token: str, stored_hash: str) -> bool:
    return hmac.compare_digest(hash_share_token(token), stored_hash or '')


def can_join(policy: SharePolicy, *, logged_in: bool) -> tuple[bool, str]:
    """能不能进这个分享。免登录也必须过这一关。"""

    if not logged_in and not policy.allow_anonymous:
        return False, '这个分享需要登录后才能查看'
    return True, ''


def resolve_role(
    policy: SharePolicy,
    *,
    logged_in: bool,
    owner: bool,
    requested: str = 'viewer',
    current_controllers: int = 0,
) -> tuple[str, str]:
    """定角色：返回（生效角色, 抢占说明）。

    * 非登录用户恒为 viewer；
    * 关闭控制时恒为 viewer；
    * 控制位满且允许抢占 → 接管最早上位者；不允许 → 降级为 viewer。
    """

    if requested not in ROLES:
        raise ShareError('invalid_role', f'未知角色: {requested}')
    if owner:
        return 'controller', ''
    if not logged_in or not policy.allow_control:
        return 'viewer', ''
    if requested == 'viewer':
        return 'viewer', ''
    if current_controllers < policy.max_controllers:
        return 'controller', ''
    if policy.allow_preempt and policy.max_controllers > 0:
        return 'controller', '已接管最早的控制者'
    return 'viewer', '控制位已满，当前为观看'


def describe(policy: SharePolicy, joined: int = 0, controllers: int = 0) -> dict:
    """给界面的一句话说明，避免用户误解"公开"到底公开到什么程度。"""

    if policy.allow_anonymous:
        visibility = '任何人可查看（只读，无需登录）'
    else:
        visibility = '需登录后查看'
    if not policy.allow_control:
        control = '不允许控制'
    elif policy.max_controllers == 0:
        control = '不允许控制'
    else:
        control = f'最多 {policy.max_controllers} 人同时控制' + ('，可被接管' if policy.allow_preempt else '')

    return {
        'visibility': visibility,
        'control': control,
        'mode': '图形界面' if policy.mode == 'screen' else '对话',
        'joined': joined,
        'controllers': controllers,
        'summary': f'{visibility}；{control}',
    }


def expired(expires_at: int, now: Optional[int] = None) -> bool:
    return (now if now is not None else int(time.time())) >= expires_at


def clamp_controllers(requested: int, limit: int) -> int:
    """管理员上限优先：用户不能给自己多开控制位。"""

    if limit <= 0:
        return 0
    return max(0, min(requested, limit))


def filter_modes(modes: Iterable[str]) -> tuple[str, ...]:
    return tuple(mode for mode in modes if mode in MODES)
