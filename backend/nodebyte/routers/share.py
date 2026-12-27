"""分享链接接口：创建、列出、撤销、公开访问、加入协作。

公开访问的返回体里不带任何令牌或容器信息，只给"能不能进、以什么身份进"。
"""

from __future__ import annotations

import time
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from nodebyte.internal.db import get_async_session
from nodebyte.models.share import Shares
from nodebyte.models.users import UserModel
from nodebyte.sandbox.shares import (
    ShareError,
    SharePolicy,
    can_join,
    describe,
    expired,
    hash_share_token,
    new_share_token,
    resolve_role,
    token_matches,
)
from nodebyte.utils.auth import get_verified_user
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()


@router.post('/')
async def create_share(
    payload: dict,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    """建分享。``mode`` 决定分享对话还是分享图形界面。"""

    kind = payload.get('kind') or 'screen'
    target_id = str(payload.get('target_id') or '').strip()
    if kind not in ('conversation', 'screen'):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail='kind 只能是 conversation 或 screen')
    if not target_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail='缺少 target_id')

    try:
        policy = SharePolicy.from_dict(payload.get('policy'))
    except ShareError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    # 免登录 + 控制会让机器暴露在公网，这里再挡一次
    if policy.allow_anonymous and kind == 'screen' and policy.allow_control:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail='免登录分享不能允许控制')

    token = new_share_token()
    record = await Shares.create(
        db,
        id=f'shr_{uuid.uuid4().hex[:16]}',
        token_hash=hash_share_token(token),
        owner_id=user.id,
        kind=kind,
        target_id=target_id,
        policy=policy.as_dict(),
        created_at=int(time.time()),
        expires_at=int(time.time()) + policy.expires_in_hours * 3600,
        revoked=False,
    )
    return {
        'id': record.id,
        'url': f'/share/{token}',
        'token': token,
        'kind': kind,
        'policy': policy.as_dict(),
        'describe': describe(policy),
        'expires_at': record.expires_at,
        'note': '令牌只显示这一次，丢了就重建一个',
    }


@router.get('/')
async def list_shares(
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    items = []
    for record in await Shares.list_for(db, user.id):
        policy = SharePolicy.from_dict(record.policy)
        items.append(
            {
                'id': record.id,
                'kind': record.kind,
                'target_id': record.target_id,
                'expires_at': record.expires_at,
                'revoked': record.revoked,
                'expired': expired(record.expires_at),
                'policy': record.policy,
                'describe': describe(policy),
            }
        )
    return {'items': items}


@router.delete('/{share_id}')
async def revoke_share(
    share_id: str,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    if not await Shares.revoke(db, share_id, user.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail='分享不存在或不属于你')
    return {'ok': True}


async def _load_public(db: AsyncSession, token: str):
    record = await Shares.by_token(db, hash_share_token(token))
    if record is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail='分享不存在')
    if record.revoked or expired(record.expires_at):
        raise HTTPException(status.HTTP_410_GONE, detail='分享已失效')
    try:
        policy = SharePolicy.from_dict(record.policy)
    except ShareError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return record, policy


@router.get('/public/{token}')
async def public_info(
    token: str,
    request: Request,
    db: AsyncSession = Depends(get_async_session),
):
    """未登录也能看这个分享是什么、需要不需要登录。"""

    record, policy = await _load_public(db, token)
    logged_in = bool(request.headers.get('authorization'))
    allowed, reason = can_join(policy, logged_in=logged_in)
    return {
        'kind': record.kind,
        'policy': policy.as_dict(),
        'describe': describe(policy),
        'joined': False,
        'need_login': not allowed and not policy.allow_anonymous,
        'reason': reason,
        'allowed': allowed or policy.allow_anonymous,
    }


@router.post('/public/{token}/join')
async def join_share(
    token: str,
    request: Request,
    payload: dict | None = None,
    db: AsyncSession = Depends(get_async_session),
):
    """加入协作，返回本次会话的角色。控制位由策略与当前人数决定。"""

    record, policy = await _load_public(db, token)
    logged_in = bool(request.headers.get('authorization'))
    allowed, reason = can_join(policy, logged_in=logged_in)
    if not allowed:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail=reason)

    requested = (payload or {}).get('role') or 'viewer'
    try:
        role, note = resolve_role(
            policy,
            logged_in=logged_in,
            owner=False,
            requested=requested,
            current_controllers=0,
        )
    except ShareError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return {
        'kind': record.kind,
        'role': role,
        'note': note,
        'policy': policy.as_dict(),
        'describe': describe(policy),
        'read_only': role == 'viewer',
    }


def verify_token(token: str, stored_hash: str) -> bool:
    """给隧道/信令侧复用的令牌校验。"""

    return token_matches(token, stored_hash)
