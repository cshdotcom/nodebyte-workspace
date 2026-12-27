"""沙箱访问域名规则：预览与发布都用独立子域，且必须带 ``chat-`` 前缀。

规则来自实际约束，不是审美偏好：

* **不用子路由，用子域**：子域可以整条走 Cloudflare Tunnel，不依赖反代改写路径，
  沙箱里跑的任意框架都能直接工作；
* **强制 ``chat-`` 前缀**：每个对话一个沙箱，域名天然带上对话维度，
  管理员还能用一条通配记录覆盖全部沙箱，不必逐个加 DNS；
* **管理员可设排除词**：防止有人拿 ``chat-admin``、``chat-api`` 这类名字
  占住看起来像官方的子域。

这里只产出"该不该允许、最终域名是什么"，实际建 DNS 记录与 tunnel 由上层做。
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Iterable, Optional

# 两个用途分开命名空间：
#   publish → chat-<slug>   对外发布的网站
#   preview → profile-<slug> 对话内的临时预览
# 分开的好处是能分别做 DNS、分别做策略，也便于在日志里一眼区分。
PURPOSES: dict[str, str] = {
    'publish': 'chat-',
    'preview': 'chat-preview-',
    'profile': 'profile-',
}
PREFIX = 'chat-'

# 只允许小写字母、数字、连字符；不允许下划线（DNS 不认）、不允许连续连字符
_LABEL = re.compile(r'^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$')

# 系统保留词：即使加了 chat- 前缀也不允许，避免冒充官方入口
RESERVED = frozenset(
    {
        'admin',
        'api',
        'app',
        'auth',
        'billing',
        'docs',
        'ftp',
        'imap',
        'internal',
        'mail',
        'mx',
        'ns',
        'ns1',
        'ns2',
        'pop',
        'root',
        'smtp',
        'ssh',
        'status',
        'support',
        'system',
        'www',
    }
)


class DomainError(ValueError):
    """域名不合规。"""


@dataclass(frozen=True)
class Hostname:
    """解析结果：完整子域 + 由哪一段生成。"""

    label: str
    base_domain: str

    @property
    def fqdn(self) -> str:
        return f'{self.label}.{self.base_domain}' if self.base_domain else self.label


def normalize_slug(raw: str, max_length: int = 32) -> str:
    """把用户输入压成合法 DNS 标签片段。

    与文件名不同，这里必须做替换而不是拒绝：域名里出现中文、空格、
    大写都是常见输入，直接报错体验很差，替换成连字符是行业惯例。
    """

    slug = (raw or '').strip().lower()
    slug = re.sub(r'[^a-z0-9-]+', '-', slug)
    slug = re.sub(r'-{2,}', '-', slug).strip('-')
    slug = slug[:max_length].strip('-')
    if not slug:
        # 纯中文/emoji 输入压不出 ASCII 片段：用稳定短哈希兜底，
        # 保证同一名字每次都得到同一个域名，而不是直接报错让用户猜。
        origin = (raw or '').strip()
        if not origin:
            raise DomainError('域名片段不能为空')
        return 'n' + hashlib.sha256(origin.encode()).hexdigest()[:8]
    return slug


def _check_base(base_domain: str) -> str:
    base = (base_domain or '').strip().lower().strip('.')
    if not base:
        raise DomainError('未配置基础域名（BASE_DOMAIN）')
    for part in base.split('.'):
        if not _LABEL.match(part):
            raise DomainError(f'基础域名不合法: {base}')
    return base


def _prefixes_longest_first() -> list[str]:
    """长前缀优先匹配：chat-preview- 必须先于 chat-，否则会被截错。"""

    return sorted(set(PURPOSES.values()), key=len, reverse=True)


def prefix_for(purpose: str) -> str:
    """按用途取前缀；未知用途直接报错，避免拼出无前缀域名。"""

    try:
        return PURPOSES[purpose]
    except KeyError:
        raise DomainError(f'未知用途: {purpose}（可用: {", ".join(PURPOSES)}）') from None


def build_hostname(
    slug: str,
    base_domain: str,
    *,
    blocked: Iterable[str] = (),
    max_length: int = 32,
    purpose: str = 'publish',
) -> Hostname:
    """生成 ``<prefix><slug>.<base>``，并校验保留词与排除词。"""

    base = _check_base(base_domain)
    core = normalize_slug(slug, max_length=max_length)

    blocked_set = {item.strip().lower() for item in blocked if item and item.strip()}
    if core in RESERVED:
        raise DomainError(f'{core} 是系统保留名')
    if core in blocked_set:
        raise DomainError(f'{core} 被管理员排除')
    # 也挡住 "chat-admin" / "profile-admin" 这类把前缀拼进来的写法
    for item in _prefixes_longest_first():
        if core.startswith(item) and core[len(item):] in RESERVED:
            raise DomainError(f'{core} 指向系统保留名')

    prefix = prefix_for(purpose)
    label = f'{prefix}{core}'
    if len(label) > 63:
        raise DomainError('域名标签过长（最多 63 字符）')
    if not _LABEL.match(label):
        raise DomainError(f'域名标签不合法: {label}')

    return Hostname(label=label, base_domain=base)


def preview_slug(conversation_id: str, suffix: Optional[str] = None) -> str:
    """预览地址用对话 id 派生的稳定片段，避免同一对话每次刷新换域名。"""

    raw = (conversation_id or '').replace('-', '')
    if not raw:
        raise DomainError('缺少对话 id')
    return f'{raw[:16]}-{suffix}' if suffix else raw[:16]


def publish_slug(conversation_id: str, user_choice: str) -> str:
    """发布地址：用户自己起名，但必须落在 chat- 前缀下。"""

    if not (user_choice or '').strip():
        raise DomainError('发布域名不能为空')
    return user_choice


def validate_blocklist(entries: Iterable[str]) -> list[str]:
    """管理员配置的排除词要能直接拿去用，先规整再返回。"""

    cleaned: list[str] = []
    for entry in entries:
        value = (entry or '').strip().lower()
        if not value:
            continue
        core = value
        for item in PURPOSES.values():
            if core.startswith(item):
                core = core[len(item):]
                break
        if not _LABEL.match(core):
            raise DomainError(f'排除词不合法: {entry}')
        cleaned.append(core)
    return sorted(set(cleaned))


# -- 预览：默认绑定会话 UUID ------------------------------------------------

_UUID_HEX = set('0123456789abcdef')


def normalize_uuid(value: str) -> str:
    """把会话 UUID 规整成 32 位小写十六进制。

    UUID 带横杠是 36 字符，加上 ``chat-preview-`` 前缀会顶到 49，
    虽然还没超 63，但为了不留余量、也为了看起来一致，统一压成 32 位。
    """

    raw = (value or '').strip().lower().replace('-', '')
    if len(raw) != 32 or any(char not in _UUID_HEX for char in raw):
        raise DomainError('会话标识不是合法 UUID')
    return raw


def build_preview_hostname(chat_id: str, base_domain: str) -> Hostname:
    """预览域名默认就是 ``chat-preview-<会话UUID>.<基础域名>``。

    这样同一会话永远拿到同一个地址，刷新、重连、分享都不会变。
    """

    label = f'{PURPOSES["preview"]}{normalize_uuid(chat_id)}'
    base = (base_domain or '').strip().lower().strip('.')
    if not base:
        raise DomainError('未配置基础域名（BASE_DOMAIN）')
    return Hostname(label=label, base_domain=base)
