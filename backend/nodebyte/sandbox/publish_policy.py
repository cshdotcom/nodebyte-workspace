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

    max_sites: int = 3
    max_upload_bytes_per_day: int = 2 * 1024**3
    max_download_bytes_per_day: int = 10 * 1024**3
    max_container_mb: int = 2048
    max_site_slug_length: int = 32
    sensitive_words: tuple[str, ...] = ()
    use_default_sensitive: bool = True

    def __post_init__(self) -> None:
        for name in (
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

    # -- 派生 ---------------------------------------------------------

    @property
    def blocklist(self) -> tuple[str, ...]:
        return effective_blocklist(self.sensitive_words, use_defaults=self.use_default_sensitive)

    def as_dict(self) -> dict:
        return {
            'max_sites': self.max_sites,
            'max_upload_bytes_per_day': self.max_upload_bytes_per_day,
            'max_download_bytes_per_day': self.max_download_bytes_per_day,
            'max_container_mb': self.max_container_mb,
            'max_site_slug_length': self.max_site_slug_length,
            'sensitive_words': list(self.sensitive_words),
            'use_default_sensitive': self.use_default_sensitive,
            'effective_words_count': len(self.blocklist),
        }

    @classmethod
    def from_dict(cls, payload: dict | None) -> 'PublishQuota':
        """从管理员提交的 JSON 建策略；未知键忽略，类型错抛错而不是静默。"""

        if not payload:
            return cls()
        kwargs: dict = {}
        for name in (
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
        if 'use_default_sensitive' in payload:
            kwargs['use_default_sensitive'] = bool(payload['use_default_sensitive'])
        if 'sensitive_words' in payload:
            words = payload['sensitive_words']
            if not isinstance(words, list) or not all(isinstance(item, str) for item in words):
                raise PublishDenied('invalid_policy', 'sensitive_words 必须是字符串数组')
            kwargs['sensitive_words'] = tuple(words)
        return cls(**kwargs)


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
    quota: PublishQuota = field(default_factory=PublishQuota)

    def as_dict(self) -> dict:
        quota = self.quota
        return {
            'uploaded': self.uploaded,
            'downloaded': self.downloaded,
            'sites': self.sites,
            'upload_remaining': remaining(self.uploaded, quota.max_upload_bytes_per_day),
            'download_remaining': remaining(self.downloaded, quota.max_download_bytes_per_day),
            'sites_remaining': remaining(self.sites, quota.max_sites),
            'quota': quota.as_dict(),
        }

    def check_all(self, adding_site: bool = False) -> None:
        assert_traffic(self.uploaded, self.downloaded, self.quota)
        if adding_site:
            assert_site_slot(self.sites, self.quota)
