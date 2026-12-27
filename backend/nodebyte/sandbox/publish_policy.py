"""发布策略：敏感词、站点数量、流量与容器大小。

这类"管理员能改的规则"必须单独成层，原因有两条：

1. 规则要能解释——用户看到"你的站点数量已用完"时，得知道是哪个上限；
2. 规则要能测——把判断写成纯函数，权限与配额就不依赖数据库状态。

敏感词默认一整套（含系统保留词），管理员再追加自己的；追加项不会
覆盖默认项，只做并集，避免"删掉几条就放行了 admin"。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from nodebyte.sandbox.naming import PURPOSES, RESERVED, DomainError, normalize_slug


class PublishDenied(ValueError):
    """发布被规则拒绝。``reason`` 给前端做差异化提示。"""

    def __init__(self, reason: str, message: str) -> None:
        super().__init__(message)
        self.reason = reason


# 默认敏感词：系统保留词 + 常见"看起来像官方"的词
DEFAULT_SENSITIVE: frozenset[str] = frozenset(
    set(RESERVED)
    | {
        'about',
        'account',
        'assets',
        'blog',
        'cdn',
        'console',
        'dashboard',
        'download',
        'help',
        'login',
        'logout',
        'oauth',
        'pay',
        'preview',
        'profile',
        'register',
        'root',
        'signin',
        'signup',
        'static',
        'upload',
        'webdav',
    }
)


def normalize_word(word: str) -> str:
    """把一个词规整成可比对的形态：小写、去前缀、转 slug。"""

    cleaned = (word or '').strip().lower()
    # 长前缀优先：chat-preview-xxx 不能被当成 chat- 的 slug
    for prefix in sorted(set(PURPOSES.values()), key=len, reverse=True):
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix):]
            break
    try:
        return normalize_slug(cleaned, max_length=32)
    except DomainError:
        return ''


def effective_blocklist(
    admin_words: Iterable[str] = (), *, use_defaults: bool = True
) -> tuple[str, ...]:
    """最终生效的敏感词集合：默认词 ∪ 管理员词。

    默认词时刻生效，管理员只能加、不能减——这是一条有意的限制：
    允许"减"就等于允许把 ``admin`` 放出去。
    """

    words: set[str] = set(DEFAULT_SENSITIVE) if use_defaults else set()
    for item in admin_words:
        normalized = normalize_word(item)
        if normalized:
            words.add(normalized)
    return tuple(sorted(words))


@dataclass(frozen=True)
class PublishQuota:
    """一个用户能用多少发布能力。``0`` 统一表示"不限"。"""

    # 同时可用的沙箱数量（不含已停止/已删除）
    max_sandboxes: int = 2
    # 最多几个会话能开预览域名
    max_previews: int = 2
    max_sites: int = 3
    max_upload_bytes_per_day: int = 2 * 1024**3
    max_download_bytes_per_day: int = 10 * 1024**3
    max_container_mb: int = 2048
    max_site_slug_length: int = 32
    sensitive_words: tuple[str, ...] = ()
    use_default_sensitive: bool = True
    # 发布基础域名：管理员可改，Cloudflare 调用一律被约束在这个域内
    base_domain: str = ''

    def __post_init__(self) -> None:
        for name in (
            'max_sandboxes',
            'max_previews',
            'max_sites',
            'max_upload_bytes_per_day',
            'max_download_bytes_per_day',
            'max_container_mb',
            'max_site_slug_length',
        ):
            if getattr(self, name) < 0:
                raise PublishDenied('invalid_policy', f'{name} 不能为负')
        if not 4 <= self.max_site_slug_length <= 63:
            raise PublishDenied('invalid_policy', '域名片段长度需在 4–63 之间')
        if self.base_domain:
            object.__setattr__(self, 'base_domain', validate_base_domain(self.base_domain))

    # -- 派生 ---------------------------------------------------------

    @property
    def blocklist(self) -> tuple[str, ...]:
        return effective_blocklist(self.sensitive_words, use_defaults=self.use_default_sensitive)

    def as_dict(self) -> dict:
        return {
            'max_sandboxes': self.max_sandboxes,
            'max_previews': self.max_previews,
            'max_sites': self.max_sites,
            'max_upload_bytes_per_day': self.max_upload_bytes_per_day,
            'max_download_bytes_per_day': self.max_download_bytes_per_day,
            'max_container_mb': self.max_container_mb,
            'max_site_slug_length': self.max_site_slug_length,
            'sensitive_words': list(self.sensitive_words),
            'use_default_sensitive': self.use_default_sensitive,
            'base_domain': self.base_domain,
            'effective_words_count': len(self.blocklist),
        }

    @classmethod
    def from_dict(cls, payload: dict | None) -> 'PublishQuota':
        """从管理员提交的 JSON 建策略；未知键忽略，类型错抛错而不是静默。"""

        if not payload:
            return cls()
        kwargs: dict = {}
        for name in (
            'max_sandboxes',
            'max_previews',
            'max_sites',
            'max_upload_bytes_per_day',
            'max_download_bytes_per_day',
            'max_container_mb',
            'max_site_slug_length',
        ):
            if name in payload:
                value = payload[name]
                if not isinstance(value, int) or isinstance(value, bool):
                    raise PublishDenied('invalid_policy', f'{name} 必须是整数')
                kwargs[name] = value
        if 'base_domain' in payload:
            domain = payload['base_domain']
            if not isinstance(domain, str):
                raise PublishDenied('invalid_policy', 'base_domain 必须是字符串')
            kwargs['base_domain'] = domain
        if 'use_default_sensitive' in payload:
            kwargs['use_default_sensitive'] = bool(payload['use_default_sensitive'])
        if 'sensitive_words' in payload:
            words = payload['sensitive_words']
            if not isinstance(words, list) or not all(isinstance(item, str) for item in words):
                raise PublishDenied('invalid_policy', 'sensitive_words 必须是字符串数组')
            kwargs['sensitive_words'] = tuple(words)
        return cls(**kwargs)


def assert_sandbox_slot(active: int, quota: PublishQuota) -> None:
    """开新沙箱前的闸门：按"同时运行的沙箱数"算。"""

    if quota.max_sandboxes and active >= quota.max_sandboxes:
        raise PublishDenied(
            'sandboxes_exhausted',
            f'同时可用的沙箱已达上限（{quota.max_sandboxes} 个），请先停掉不用的',
        )


def assert_preview_slot(used: int, quota: PublishQuota) -> None:
    """开预览域名前的闸门：按"已有预览的会话数"算。"""

    if quota.max_previews and used >= quota.max_previews:
        raise PublishDenied(
            'previews_exhausted', f'预览数量已达上限（{quota.max_previews} 个）'
        )


def assert_site_slot(used_sites: int, quota: PublishQuota) -> None:
    if quota.max_sites and used_sites >= quota.max_sites:
        raise PublishDenied(
            'sites_exhausted', f'已达到发布上限（{quota.max_sites} 个站点），请先下线旧站点'
        )


def assert_traffic(uploaded: int, downloaded: int, quota: PublishQuota) -> None:
    if quota.max_upload_bytes_per_day and uploaded > quota.max_upload_bytes_per_day:
        raise PublishDenied('upload_exceeded', '今日上传流量已用尽')
    if quota.max_download_bytes_per_day and downloaded > quota.max_download_bytes_per_day:
        raise PublishDenied('download_exceeded', '今日下载流量已用尽')


def assert_container_size(size_mb: float, quota: PublishQuota) -> None:
    if quota.max_container_mb and size_mb > quota.max_container_mb:
        raise PublishDenied(
            'container_too_large',
            f'容器体积 {size_mb:.0f}MB 超过上限 {quota.max_container_mb}MB',
        )


def assert_slug_allowed(slug: str, quota: PublishQuota) -> str:
    """发布前校验域名片段：长度、敏感词、保留词。"""

    cleaned = normalize_slug(slug, max_length=quota.max_site_slug_length)
    if cleaned in quota.blocklist:
        raise PublishDenied('sensitive_word', f'{cleaned} 是敏感/保留词，请换一个')
    return cleaned


def remaining(used: int, limit: int) -> int:
    """``limit=0`` 表示不限，返回 -1 便于前端区分"用完"和"无限"。"""

    if limit <= 0:
        return -1
    return max(0, limit - used)


@dataclass
class TrafficState:
    """某个用户当天的流量与站点占用，供界面展示与判断。"""

    uploaded: int = 0
    downloaded: int = 0
    sites: int = 0
    sandboxes: int = 0
    previews: int = 0
    quota: PublishQuota = field(default_factory=PublishQuota)

    def as_dict(self) -> dict:
        quota = self.quota
        return {
            'uploaded': self.uploaded,
            'downloaded': self.downloaded,
            'sites': self.sites,
            'sandboxes': self.sandboxes,
            'previews': self.previews,
            'sandboxes_remaining': remaining(self.sandboxes, quota.max_sandboxes),
            'previews_remaining': remaining(self.previews, quota.max_previews),
            'upload_remaining': remaining(self.uploaded, quota.max_upload_bytes_per_day),
            'download_remaining': remaining(self.downloaded, quota.max_download_bytes_per_day),
            'sites_remaining': remaining(self.sites, quota.max_sites),
            'quota': quota.as_dict(),
        }

    def check_all(self, adding_site: bool = False) -> None:
        assert_traffic(self.uploaded, self.downloaded, self.quota)
        if adding_site:
            assert_site_slot(self.sites, self.quota)


# -- 基础域名 --------------------------------------------------------------

_DOMAIN_LABEL = r'^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$'


def validate_base_domain(domain: str) -> str:
    """基础域名必须是裸域名：无协议、无端口、无路径、无通配符。

    这条校验存在的意义在于：Cloudflare 侧的每一次调用都以它为准，
    一旦它被污染成 ``https://x/y`` 或 ``*.x``，DNS 记录就会落到别处。
    """

    import re

    value = (domain or '').strip().lower().rstrip('.')
    if not value:
        raise PublishDenied('invalid_domain', '基础域名不能为空')
    for bad in ('://', '/', ' ', '*', '?', '#', '@', ':'):
        if bad in value:
            raise PublishDenied('invalid_domain', f'基础域名不能包含 {bad!r}')
    labels = value.split('.')
    if len(labels) < 2:
        raise PublishDenied('invalid_domain', '基础域名至少要有两级')
    for label in labels:
        if not re.match(_DOMAIN_LABEL, label):
            raise PublishDenied('invalid_domain', f'域名片段不合法: {label}')
    if len(value) > 180:
        raise PublishDenied('invalid_domain', '基础域名过长')
    return value


def assert_hostname_in_base(hostname: str, base_domain: str) -> str:
    """任何要写进 Cloudflare 的主机名，必须严格落在基础域名之下。

    用 ``endswith('.' + base)`` 而不是 ``in``，避免 ``evilnodebyte.cn``
    这类后缀伪装被放行。
    """

    host = (hostname or '').strip().lower().rstrip('.')
    base = validate_base_domain(base_domain)
    if not host.endswith('.' + base):
        raise PublishDenied('out_of_domain', f'{host} 不在 {base} 之下，拒绝写入')
    label = host[: -(len(base) + 1)]
    if not label or '.' in label:
        raise PublishDenied('out_of_domain', '只允许一级子域，禁止多层嵌套')
    return host


# -- 分组与个人策略合并 ----------------------------------------------------

_NUMERIC_FIELDS = (
    'max_sandboxes',
    'max_previews',
    'max_sites',
    'max_upload_bytes_per_day',
    'max_download_bytes_per_day',
    'max_container_mb',
)


def _stricter(name: str, values: list[int]) -> int:
    """取最严：0 视为不限，正数取最小；全为 0 才返回 0。"""

    positives = [value for value in values if value > 0]
    if not positives:
        return 0
    return min(positives)


def validate_override(base: PublishQuota, override: dict, scope: str = 'override') -> dict:
    """分组/个人覆盖只能更严，不能更宽。

    放宽必须改全局上限——否则给某个组开个洞，整套配额就形同虚设。
    """

    if not isinstance(override, dict):
        raise PublishDenied('invalid_policy', f'{scope} 必须是对象')
    for name in _NUMERIC_FIELDS:
        if name not in override:
            continue
        value = override[name]
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise PublishDenied('invalid_policy', f'{scope}.{name} 必须是非负整数')
        base_value = getattr(base, name)
        if base_value > 0 and (value == 0 or value > base_value):
            raise PublishDenied(
                'looser_than_base',
                f'{scope}.{name} 不得放宽（全局上限 {base_value}）',
            )
    if override.get('use_default_sensitive') is False and base.use_default_sensitive:
        raise PublishDenied('looser_than_base', f'{scope} 不得关闭默认敏感词')
    if 'base_domain' in override and override['base_domain'] != base.base_domain:
        raise PublishDenied('looser_than_base', f'{scope} 不得修改基础域名')
    words = override.get('sensitive_words')
    if words is not None and not (
        isinstance(words, list) and all(isinstance(item, str) for item in words)
    ):
        raise PublishDenied('invalid_policy', f'{scope}.sensitive_words 必须是字符串数组')
    return override


def merge_quotas(base: PublishQuota, overrides: list[dict]) -> PublishQuota:
    """把若干层覆盖合并到基础策略上，数值取最严、敏感词取并集。"""

    values = {name: getattr(base, name) for name in _NUMERIC_FIELDS}
    words: set[str] = set(base.sensitive_words)

    for override in overrides:
        validate_override(base, override)
        for name in _NUMERIC_FIELDS:
            if name in override:
                values[name] = _stricter(name, [values[name], override[name]])
        for word in override.get('sensitive_words') or ():
            normalized = normalize_word(word)
            if normalized:
                words.add(normalized)

    return PublishQuota(
        max_sandboxes=values['max_sandboxes'],
        max_previews=values['max_previews'],
        max_sites=values['max_sites'],
        max_upload_bytes_per_day=values['max_upload_bytes_per_day'],
        max_download_bytes_per_day=values['max_download_bytes_per_day'],
        max_container_mb=values['max_container_mb'],
        max_site_slug_length=base.max_site_slug_length,
        sensitive_words=tuple(sorted(words)),
        use_default_sensitive=base.use_default_sensitive,
        base_domain=base.base_domain,
    )


def resolve_for_user(
    base: PublishQuota,
    group_policies: dict[str, dict] | None,
    user_group_ids: list[str] | None = None,
    user_policy: dict | None = None,
) -> PublishQuota:
    """默认 → 所属各分组（取最严）→ 个人覆盖，得到该用户的实际配额。"""

    layers: list[dict] = []
    for group_id in user_group_ids or []:
        layer = (group_policies or {}).get(str(group_id))
        if layer:
            layers.append(layer)
    if user_policy:
        layers.append(user_policy)
    return merge_quotas(base, layers)


def addresses(
    base_domain: str, slug: str, max_length: int = 32, chat_id: str = ''
) -> dict[str, str]:
    """给同一份内容算出三种地址。

    预览地址优先绑定会话 UUID：同一会话永远同一个域名，刷新与分享都不变。
    """

    from nodebyte.sandbox.naming import build_preview_hostname

    if chat_id:
        preview = build_preview_hostname(chat_id, base_domain).fqdn
    else:
        preview = build_hostname_parts(slug, base_domain, 'preview', max_length)
    return {
        'publish_url': f'https://{build_hostname_parts(slug, base_domain, "publish", max_length)}',
        'preview_url': f'https://{preview}',
        'profile_url': f'https://{build_hostname_parts(slug, base_domain, "profile", max_length)}',
    }


def build_hostname_parts(slug: str, base_domain: str, purpose: str, max_length: int = 32) -> str:
    from nodebyte.sandbox.naming import build_hostname

    return build_hostname(slug, base_domain, purpose=purpose, max_length=max_length).fqdn
