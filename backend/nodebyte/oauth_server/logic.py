"""OAuth2 / OIDC 授权服务器的纯逻辑。

只做判断，不碰数据库，便于单测覆盖最容易出错的地方：

* 重定向地址必须**完全相等**（不做前缀匹配，防开放重定向）；
* PKCE 只接受 S256 与 plain 两种，S256 用标准变换；
* 申请的 scope 必须全部落在客户端被允许的范围内；
* 授权码一次性、短期；访问令牌只存哈希。

签名用 HS256 + ``WEBUI_SECRET_KEY``。自用场景不需要对外轮换非对称密钥，
但签名算法与 claims 仍按 OIDC 的要求给全，第三方客户端能正常校验。
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
import time
from dataclasses import dataclass
from typing import Iterable, Optional
from urllib.parse import urlencode, urlparse

SUPPORTED_SCOPES = ('openid', 'profile', 'email', 'offline_access', 'workspace')
SCOPE_DESCRIPTIONS = {
    'openid': '确认你的身份',
    'profile': '读取你的昵称与头像',
    'email': '读取你的邮箱',
    'offline_access': '在你离线时继续访问（刷新令牌）',
    'workspace': '访问你的工作区、沙箱与文件',
}
REQUIRED_SCOPE = 'openid'

_LABEL = re.compile(r'^[a-z0-9][a-z0-9 ._-]{0,63}$')


class OAuthError(ValueError):
    """带 OAuth2 标准 error code，便于 /token 原样返回。"""

    def __init__(self, code: str, description: str) -> None:
        super().__init__(description)
        self.code = code
        self.description = description


@dataclass(frozen=True)
class ClientSpec:
    name: str
    redirect_uris: tuple[str, ...]
    scopes: tuple[str, ...] = ('openid', 'profile')
    public: bool = True  # 公共客户端（无 secret），必须用 PKCE

    def __post_init__(self) -> None:
        if not _LABEL.match(self.name.strip().lower()):
            raise OAuthError('invalid_client_metadata', '应用名称只能是字母数字与少量符号')
        if not self.redirect_uris:
            raise OAuthError('invalid_redirect_uri', '至少需要一个回调地址')
        for uri in self.redirect_uris:
            validate_redirect_uri(uri)
        bad = [scope for scope in self.scopes if scope not in SUPPORTED_SCOPES]
        if bad:
            raise OAuthError('invalid_scope', f'不支持的 scope: {bad}')
        if REQUIRED_SCOPE not in self.scopes:
            raise OAuthError('invalid_scope', '必须包含 openid')


def validate_redirect_uri(uri: str) -> str:
    """只允许 https，或本机 http；禁止片段与通配符。"""

    parsed = urlparse(uri)
    if parsed.scheme not in ('https', 'http'):
        raise OAuthError('invalid_redirect_uri', '回调地址必须是 http(s)')
    if parsed.scheme == 'http' and parsed.hostname not in ('localhost', '127.0.0.1', '::1'):
        raise OAuthError('invalid_redirect_uri', 'http 只允许本机地址')
    if '*' in uri or parsed.fragment:
        raise OAuthError('invalid_redirect_uri', '回调地址不能包含通配符或片段')
    return uri


def match_redirect(registered: Iterable[str], requested: str) -> str:
    """完全相等才算匹配——前缀匹配是开放重定向的经典来源。"""

    for uri in registered:
        if uri == requested:
            return uri
    raise OAuthError('invalid_request', 'redirect_uri 未在应用里登记')


def select_scopes(requested: str, allowed: Iterable[str]) -> tuple[str, ...]:
    """交集校验：申请了未授权的 scope 直接拒绝，而不是悄悄降级。"""

    wanted = [item for item in (requested or '').split() if item]
    if not wanted:
        wanted = [REQUIRED_SCOPE]
    allowed_set = set(allowed)
    extra = [item for item in wanted if item not in allowed_set]
    if extra:
        raise OAuthError('invalid_scope', f'应用未被授权: {extra}')
    if REQUIRED_SCOPE not in wanted:
        wanted.insert(0, REQUIRED_SCOPE)
    return tuple(dict.fromkeys(wanted))


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip('=')


def verify_pkce(verifier: str, challenge: str, method: str = 'S256') -> bool:
    if not verifier or not challenge:
        return False
    if method == 'plain':
        return hmac.compare_digest(verifier, challenge)
    if method != 'S256':
        return False
    digest = hashlib.sha256(verifier.encode()).digest()
    return hmac.compare_digest(_b64url(digest), challenge)


def new_token(length: int = 32) -> str:
    return secrets.token_urlsafe(length)


def hash_token(token: str) -> str:
    """只存哈希：库被读走也拿不到可用令牌。"""

    return hashlib.sha256(token.encode()).hexdigest()


def new_client_secret() -> tuple[str, str]:
    """返回（明文, 哈希）。明文只展示一次。"""

    secret = secrets.token_urlsafe(32)
    return secret, hash_token(secret)


def verify_client_secret(secret: str, stored_hash: str) -> bool:
    return hmac.compare_digest(hash_token(secret), stored_hash or '')


def build_redirect(uri: str, params: dict) -> str:
    separator = '&' if '?' in uri else '?'
    return f'{uri}{separator}{urlencode({k: v for k, v in params.items() if v is not None})}'


def sign_id_token(
    *,
    secret: str,
    issuer: str,
    client_id: str,
    user_id: str,
    email: str = '',
    name: str = '',
    scopes: Iterable[str] = ('openid',),
    ttl_seconds: int = 3600,
    now: Optional[int] = None,
) -> str:
    """最小可用的 ID Token：iss/sub/aud/iat/exp，附带 profile 声明。"""

    import jwt

    issued = int(now if now is not None else time.time())
    claims = {
        'iss': issuer,
        'sub': user_id,
        'aud': client_id,
        'iat': issued,
        'exp': issued + ttl_seconds,
        'scope': ' '.join(scopes),
    }
    scope_set = set(scopes)
    if 'profile' in scope_set and name:
        claims['name'] = name
    if 'email' in scope_set and email:
        claims['email'] = email
        claims['email_verified'] = True
    return jwt.encode(claims, secret, algorithm='HS256')


def token_expired(expires_at: int, now: Optional[int] = None) -> bool:
    return (now if now is not None else int(time.time())) >= expires_at


def code_ttl() -> int:
    """授权码有效期：60 秒，够跳转，不够被翻出来复用。"""

    return 60
