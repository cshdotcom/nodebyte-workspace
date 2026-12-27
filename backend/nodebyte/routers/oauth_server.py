"""OAuth2 / OIDC 授权服务器端点。

流程与常见授权服务器一致：

1. ``GET /authorize``：校验客户端与回调，返回一份"授权确认单"给前端渲染
   （应用名、目标地址、申请的权限、是否允许离线访问）；
2. ``POST /authorize``：用户同意 → 生成一次性授权码 → 返回带 code 的回调地址；
3. ``POST /token``：用 code + PKCE 换 access_token / id_token / refresh_token；
4. ``GET /userinfo``：用不透明 access_token 取用户声明。

自用定位下刻意保持两件事：令牌只存哈希；授权码 60 秒、一次性。
"""

from __future__ import annotations

import time
from typing import Optional
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse
from nodebyte.env import WEBUI_SECRET_KEY
from nodebyte.internal.db import get_async_session
from nodebyte.models.oauth_server import AuthCodes, Clients, Tokens
from nodebyte.models.users import UserModel
from nodebyte.oauth_server.logic import (
    SCOPE_DESCRIPTIONS,
    SUPPORTED_SCOPES,
    ClientSpec,
    OAuthError,
    build_redirect,
    code_ttl,
    hash_token,
    match_redirect,
    new_client_secret,
    new_token,
    select_scopes,
    sign_id_token,
    token_expired,
    verify_client_secret,
    verify_pkce,
)
from nodebyte.utils.auth import get_admin_user, get_verified_user
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()

ACCESS_TTL = 3600
REFRESH_TTL = 30 * 86400


def _issuer(request: Request) -> str:
    base = str(request.base_url).rstrip('/')
    return f'{base}/api/v1/oauth'


@router.get('/.well-known/openid-configuration')
async def discovery(request: Request):
    issuer = _issuer(request)
    return {
        'issuer': issuer,
        'authorization_endpoint': f'{issuer}/authorize',
        'token_endpoint': f'{issuer}/token',
        'userinfo_endpoint': f'{issuer}/userinfo',
        'jwks_uri': f'{issuer}/jwks.json',
        'response_types_supported': ['code'],
        'grant_types_supported': ['authorization_code', 'refresh_token'],
        'code_challenge_methods_supported': ['S256', 'plain'],
        'scopes_supported': list(SUPPORTED_SCOPES),
        'subject_types_supported': ['public'],
        'id_token_signing_alg_values_supported': ['HS256'],
        'token_endpoint_auth_methods_supported': ['client_secret_post', 'none'],
    }


@router.get('/jwks.json')
async def jwks():
    """HS256 没有公钥可发布；返回空集并说明，客户端据此走对称校验。"""

    return {'keys': [], 'note': '本服务使用 HS256 对称签名，不提供公钥'}


def _oauth_error(exc: OAuthError, http_status: int = status.HTTP_400_BAD_REQUEST):
    return JSONResponse(
        {'error': exc.code, 'error_description': exc.description},
        status_code=http_status,
    )


@router.get('/authorize')
async def authorize_view(
    request: Request,
    client_id: str,
    redirect_uri: str,
    response_type: str = 'code',
    scope: str = 'openid',
    state: str = '',
    code_challenge: str = '',
    code_challenge_method: str = 'S256',
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    """给前端渲染的授权确认单。"""

    client = await Clients.get(db, client_id)
    if client is None or not client.enabled:
        return _oauth_error(OAuthError('invalid_client', '应用不存在或已停用'))
    if response_type != 'code':
        return _oauth_error(OAuthError('unsupported_response_type', '只支持 code 模式'))

    try:
        uri = match_redirect(client.redirect_uris, redirect_uri)
        scopes = select_scopes(scope, client.scopes.split())
        if not client.public and not code_challenge:
            pass  # 机密客户端可以不强制 PKCE
        elif client.public and not code_challenge:
            raise OAuthError('invalid_request', '公共客户端必须使用 PKCE')
    except OAuthError as exc:
        return _oauth_error(exc)

    return {
        'client': {'id': client.id, 'name': client.name},
        'redirect_uri': uri,
        'redirect_host': urlparse(uri).hostname,
        'scopes': [
            {'name': item, 'description': SCOPE_DESCRIPTIONS.get(item, item)} for item in scopes
        ],
        'state': state,
        'code_challenge_method': code_challenge_method,
    }


@router.post('/authorize')
async def authorize_approve(
    payload: dict,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    """同意则发码，拒绝则带 error 回到回调地址。"""

    client_id = payload.get('client_id') or ''
    redirect_uri = payload.get('redirect_uri') or ''
    state = payload.get('state') or ''
    approve = bool(payload.get('approve'))

    client = await Clients.get(db, client_id)
    if client is None or not client.enabled:
        return _oauth_error(OAuthError('invalid_client', '应用不存在或已停用'))

    try:
        uri = match_redirect(client.redirect_uris, redirect_uri)
        scopes = select_scopes(payload.get('scope') or 'openid', client.scopes.split())
        if not approve:
            return {
                'redirect_url': build_redirect(
                    uri, {'error': 'access_denied', 'state': state}
                )
            }
        code = new_token(24)
        await AuthCodes.create(
            db,
            code_hash=hash_token(code),
            client_id=client.id,
            user_id=user.id,
            redirect_uri=uri,
            scopes=' '.join(scopes),
            expires_at=int(time.time()) + code_ttl(),
            code_challenge=payload.get('code_challenge') or '',
            code_challenge_method=payload.get('code_challenge_method') or '',
        )
    except OAuthError as exc:
        return _oauth_error(exc)

    return {'redirect_url': build_redirect(uri, {'code': code, 'state': state})}


@router.post('/token')
async def token(request: Request, db: AsyncSession = Depends(get_async_session)):
    form = await request.form()
    grant_type = (form.get('grant_type') or '').strip()

    if grant_type == 'refresh_token':
        refresh = (form.get('refresh_token') or '').strip()
        row = await Tokens.by_refresh(db, hash_token(refresh))
        if row is None:
            return _oauth_error(OAuthError('invalid_grant', '刷新令牌无效'), status.HTTP_401_UNAUTHORIZED)
        access = new_token()
        await Tokens.create(
            db,
            token_hash=hash_token(access),
            client_id=row.client_id,
            user_id=row.user_id,
            scopes=row.scopes,
            expires_at=int(time.time()) + ACCESS_TTL,
            refresh_hash=hash_token(refresh),
        )
        return {'access_token': access, 'token_type': 'Bearer', 'expires_in': ACCESS_TTL,
                'scope': row.scopes, 'refresh_token': refresh}

    if grant_type != 'authorization_code':
        return _oauth_error(OAuthError('unsupported_grant_type', f'不支持的 {grant_type}'))

    client_id = (form.get('client_id') or '').strip()
    client_secret = (form.get('client_secret') or '').strip()
    code = (form.get('code') or '').strip()
    redirect_uri = (form.get('redirect_uri') or '').strip()
    verifier = (form.get('code_verifier') or '').strip()

    client = await Clients.get(db, client_id)
    if client is None or not client.enabled:
        return _oauth_error(OAuthError('invalid_client', '应用不存在或已停用'), status.HTTP_401_UNAUTHORIZED)
    if not client.public:
        stored = await Clients.secret_hash(db, client.id)
        if not verify_client_secret(client_secret, stored or ''):
            return _oauth_error(OAuthError('invalid_client', '客户端密钥不正确'), status.HTTP_401_UNAUTHORIZED)

    row = await AuthCodes.consume(db, hash_token(code))
    if row is None:
        return _oauth_error(OAuthError('invalid_grant', '授权码无效或已被使用'))
    if token_expired(row.expires_at):
        return _oauth_error(OAuthError('invalid_grant', '授权码已过期'))
    if row.redirect_uri != redirect_uri:
        return _oauth_error(OAuthError('invalid_grant', '回调地址与授权时不一致'))
    if row.code_challenge:
        if not verify_pkce(verifier, row.code_challenge, row.code_challenge_method or 'S256'):
            return _oauth_error(OAuthError('invalid_grant', 'PKCE 校验失败'))

    scopes = row.scopes.split()
    access = new_token()
    refresh = new_token(32) if 'offline_access' in scopes else ''
    await Tokens.create(
        db,
        token_hash=hash_token(access),
        client_id=client.id,
        user_id=row.user_id,
        scopes=row.scopes,
        expires_at=int(time.time()) + ACCESS_TTL,
        refresh_hash=hash_token(refresh) if refresh else '',
    )

    response = {
        'access_token': access,
        'token_type': 'Bearer',
        'expires_in': ACCESS_TTL,
        'scope': row.scopes,
    }
    if refresh:
        response['refresh_token'] = refresh
    if 'openid' in scopes:
        from nodebyte.models.users import Users

        user = await Users.get_user_by_id(row.user_id, db=db)
        response['id_token'] = sign_id_token(
            secret=WEBUI_SECRET_KEY,
            issuer=_issuer(request),
            client_id=client.id,
            user_id=row.user_id,
            email=getattr(user, 'email', '') or '',
            name=getattr(user, 'name', '') or '',
            scopes=scopes,
        )
    return response


@router.get('/userinfo')
async def userinfo(request: Request, db: AsyncSession = Depends(get_async_session)):
    auth = request.headers.get('authorization', '')
    if not auth.lower().startswith('bearer '):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail='缺少 Bearer 令牌')
    row = await Tokens.get(db, hash_token(auth.split(' ', 1)[1].strip()))
    if row is None or token_expired(row.expires_at):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail='令牌无效或已过期')

    from nodebyte.models.users import Users

    user = await Users.get_user_by_id(row.user_id, db=db)
    scopes = set(row.scopes.split())
    claims = {'sub': row.user_id}
    if 'profile' in scopes and user is not None:
        claims.update({'name': user.name, 'preferred_username': user.name})
    if 'email' in scopes and user is not None:
        claims.update({'email': user.email, 'email_verified': True})
    claims['scope'] = row.scopes
    return claims


# -- 应用管理 --------------------------------------------------------------


def _client_view(client) -> dict:
    return {
        'id': client.id,
        'name': client.name,
        'redirect_uris': client.redirect_uris,
        'scopes': client.scopes.split(),
        'public': client.public,
        'enabled': client.enabled,
        'owner_id': client.owner_id,
        'created_at': client.created_at,
    }


@router.get('/clients')
async def list_clients(
    user: UserModel = Depends(get_admin_user),
    db: AsyncSession = Depends(get_async_session),
):
    """管理员看全部应用：谁建的、回调到哪、要了哪些权限。"""

    return {'items': [_client_view(client) for client in await Clients.list_all(db)]}


@router.get('/me/clients')
async def my_clients(
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    return {'items': [_client_view(client) for client in await Clients.list_for(db, user.id)]}


@router.post('/me/clients')
async def create_client(
    payload: dict,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    """创建应用。是否允许由能力开关决定（管理员可整体关闭）。"""

    from nodebyte.oauth_server.caps import assert_oauth_capability

    await assert_oauth_capability(db, user)

    try:
        spec = ClientSpec(
            name=str(payload.get('name') or '').strip(),
            redirect_uris=tuple(payload.get('redirect_uris') or ()),
            scopes=tuple(payload.get('scopes') or ('openid', 'profile')),
            public=bool(payload.get('public', True)),
        )
    except OAuthError as exc:
        return _oauth_error(exc)

    client_id = f'nb_{new_token(12)}'
    secret = ''
    secret_hash = None
    if not spec.public:
        secret, secret_hash = new_client_secret()

    created = await Clients.create(
        db,
        client_id=client_id,
        name=spec.name,
        redirect_uris=list(spec.redirect_uris),
        scopes=' '.join(spec.scopes),
        owner_id=user.id,
        public=spec.public,
        secret_hash=secret_hash,
    )
    return {**_client_view(created), 'client_secret': secret or None}


@router.delete('/me/clients/{client_id}')
async def delete_client(
    client_id: str,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    client = await Clients.get(db, client_id)
    if client is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail='应用不存在')
    if client.owner_id != user.id and user.role != 'admin':
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail='只能删除自己的应用')
    await Clients.delete(db, client_id)
    return {'ok': True}


@router.post('/clients/{client_id}/toggle')
async def toggle_client(
    client_id: str,
    enabled: bool = True,
    user: UserModel = Depends(get_admin_user),
    db: AsyncSession = Depends(get_async_session),
):
    await Clients.set_enabled(db, client_id, enabled)
    return {'ok': True, 'enabled': enabled}
