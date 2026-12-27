"""云盘路由：目录树、上传、搜索、回收站、共享与配额。

权限与配额的判断都在 ``nodebyte.drive.access``，这里只负责
取数据、串权限、调存储。所有写操作都先算权限再动数据，
不存在"先写后校验"的路径。
"""

from __future__ import annotations

import asyncio
import hashlib
import os
import time
from pathlib import Path
from typing import Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from nodebyte.drive.access import (
    DriveError,
    Grant,
    QuotaExceeded,
    check_quota,
    effective_permissions,
    normalize_sort,
    require,
    resolve_quota,
    sanitize_name,
    would_cycle,
)
from nodebyte.env import (
    DRIVE_DEFAULT_QUOTA_BYTES,
    DRIVE_ENABLED,
    DRIVE_MAX_UPLOAD_BYTES,
)
from nodebyte.internal.db import get_async_session
from nodebyte.models.drive import (
    DriveNodeModel,
    DriveNodesTable,
    DriveShareModel,
    DriveSharesTable,
)
from nodebyte.models.groups import Groups
from nodebyte.models.users import UserModel
from nodebyte.storage.provider import Storage
from nodebyte.utils.auth import get_verified_user

router = APIRouter()


# -- 请求体 ---------------------------------------------------------------


class FolderForm(BaseModel):
    name: str
    parent_id: Optional[str] = None


class RenameForm(BaseModel):
    name: Optional[str] = None
    parent_id: Optional[str] = None


class ShareForm(BaseModel):
    principal_type: str = 'user'
    principal_id: Optional[str] = None
    permission: str = 'read'
    expires_in: Optional[int] = None  # 秒


# -- 权限 -----------------------------------------------------------------


def _is_admin(user: UserModel) -> bool:
    return getattr(user, 'role', None) == 'admin'


async def _group_ids(db: AsyncSession, user: UserModel) -> list[str]:
    groups = await Groups.get_groups_by_member_id(user.id, db=db)
    return [group.id for group in groups]


async def _permissions_for(
    db: AsyncSession, user: UserModel, node: DriveNodeModel
) -> frozenset[str]:
    """算当前用户对某个节点的权限（含从祖先继承的共享）。"""

    if _is_admin(user) or node.owner_id == user.id:
        from nodebyte.drive.access import PERMISSIONS

        return frozenset(PERMISSIONS)

    ancestors = await DriveNodesTable.ancestors(db, node.id)
    shares = await DriveSharesTable.list_all_for(db, ancestors)
    grants = [
        Grant(
            node_id=share.node_id,
            principal_type=share.principal_type,
            principal_id=share.principal_id,
            permission=share.permission,
            expires_at=share.expires_at,
        )
        for share in shares
    ]
    return effective_permissions(
        grants,
        ancestors,
        user.id,
        await _group_ids(db, user),
        owner_id=node.owner_id,
        now=int(time.time()),
    )


async def _load(db: AsyncSession, user: UserModel, node_id: str, need: str) -> DriveNodeModel:
    node = await DriveNodesTable.get(db, node_id)
    if node is None or node.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail='节点不存在')
    try:
        require(await _permissions_for(db, user, node), need)
    except DriveError as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    return node


def _quota_limit() -> int:
    return resolve_quota(None, None, default=DRIVE_DEFAULT_QUOTA_BYTES)


# -- 容量 -----------------------------------------------------------------


@router.get('/stats')
async def stats(
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    counts = await DriveNodesTable.stats(db, user.id)
    limit = _quota_limit()
    counts['quota_bytes'] = limit
    counts['remaining_bytes'] = max(0, limit - counts['used_bytes']) if limit > 0 else -1
    counts['percent'] = round(counts['used_bytes'] / limit * 100, 2) if limit > 0 else 0
    return counts


# -- 列目录 / 搜索 ---------------------------------------------------------


@router.get('/')
async def list_nodes(
    parent_id: Optional[str] = None,
    q: str = '',
    kind: str = '',
    min_size: Optional[int] = None,
    max_size: Optional[int] = None,
    after: Optional[int] = None,
    before: Optional[int] = None,
    sort: str = 'name',
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    if parent_id:
        await _load(db, user, parent_id, 'read')

    try:
        order = normalize_sort(sort)
    except DriveError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return await DriveNodesTable.children(
        db,
        user.id,
        parent_id,
        query=q,
        kind=kind,
        min_size=min_size,
        max_size=max_size,
        after=after,
        before=before,
        sort=order,
        offset=offset,
        limit=limit,
    )


@router.get('/search')
async def search(
    q: str = '',
    kind: str = '',
    min_size: Optional[int] = None,
    max_size: Optional[int] = None,
    in_trash: bool = False,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    return await DriveNodesTable.search_all(
        db,
        user.id,
        query=q,
        kind=kind,
        min_size=min_size,
        max_size=max_size,
        in_trash=in_trash,
    )


@router.get('/trash')
async def trash(
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    return await DriveNodesTable.search_all(db, user.id, in_trash=True)


# -- 创建 -----------------------------------------------------------------


@router.post('/folders', response_model=DriveNodeModel)
async def create_folder(
    form: FolderForm,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    if not DRIVE_ENABLED:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail='云盘未启用')
    try:
        name = sanitize_name(form.name)
    except DriveError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if form.parent_id:
        await _load(db, user, form.parent_id, 'write')

    if await DriveNodesTable.sibling_exists(db, user.id, form.parent_id, name):
        raise HTTPException(status.HTTP_409_CONFLICT, detail='同级已存在同名节点')

    return await DriveNodesTable.create(
        db, owner_id=user.id, name=name, kind='folder', parent_id=form.parent_id
    )


@router.post('/files', response_model=DriveNodeModel)
async def upload_file(
    file: UploadFile = File(...),
    parent_id: Optional[str] = None,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    if not DRIVE_ENABLED:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail='云盘未启用')

    try:
        name = sanitize_name(file.filename or '未命名')
    except DriveError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if parent_id:
        await _load(db, user, parent_id, 'write')

    if await DriveNodesTable.sibling_exists(db, user.id, parent_id, name):
        raise HTTPException(status.HTTP_409_CONFLICT, detail='同级已存在同名节点')

    # 先按声明大小做一次快速拒绝，免得白传一遍再由存储报错
    declared = getattr(file, 'size', None)
    limit = _quota_limit()
    if declared is not None and DRIVE_MAX_UPLOAD_BYTES and declared > DRIVE_MAX_UPLOAD_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail='单文件超出上限')

    used = await DriveNodesTable.used_bytes(db, user.id)
    try:
        check_quota(used, declared or 0, limit)
    except QuotaExceeded as exc:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f'容量不足：已用 {exc.used} / {exc.limit}，本次 {exc.incoming}',
        ) from exc

    # 存储层用唯一文件名，展示名与物理名解耦，重名/特殊字符都不会踩到文件系统
    storage_name = f"drive-{user.id[:8]}-{int(time.time()*1000)}-{hashlib.sha256(name.encode()).hexdigest()[:10]}"
    data = await file.read()
    if DRIVE_MAX_UPLOAD_BYTES and len(data) > DRIVE_MAX_UPLOAD_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail='单文件超出上限')

    try:
        check_quota(used, len(data), limit)
    except QuotaExceeded as exc:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail='容量不足'
        ) from exc

    from io import BytesIO

    size, path = await asyncio.to_thread(
        Storage.upload_file, BytesIO(data), storage_name, {}
    )

    return await DriveNodesTable.create(
        db,
        owner_id=user.id,
        name=name,
        kind='file',
        parent_id=parent_id,
        path=path,
        size=size,
        mime=file.content_type,
        digest=hashlib.sha256(data).hexdigest(),
    )


# -- 读取 / 下载 ----------------------------------------------------------


@router.get('/nodes/{node_id}', response_model=DriveNodeModel)
async def get_node(
    node_id: str,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    return await _load(db, user, node_id, 'read')


@router.get('/nodes/{node_id}/download')
async def download(
    node_id: str,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    node = await _load(db, user, node_id, 'read')
    if node.kind != 'file' or not node.path:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail='该节点不是文件')

    file_path = Path(await asyncio.to_thread(Storage.get_file, node.path))
    if not file_path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail='文件内容不可用')

    headers = {
        'Content-Disposition': f"attachment; filename*=UTF-8''{quote(node.name)}",
    }
    return FileResponse(str(file_path), filename=node.name, headers=headers)


# -- 变更 -----------------------------------------------------------------


@router.patch('/nodes/{node_id}', response_model=DriveNodeModel)
async def rename_or_move(
    node_id: str,
    form: RenameForm,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    node = await _load(db, user, node_id, 'write')

    name = node.name
    if form.name is not None:
        try:
            name = sanitize_name(form.name)
        except DriveError as exc:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    target_parent = form.parent_id if form.parent_id is not None else node.parent_id
    if form.parent_id is not None:
        if form.parent_id:
            await _load(db, user, form.parent_id, 'write')
        chain = await DriveNodesTable.ancestors(db, form.parent_id) if form.parent_id else []
        if would_cycle(node.id, form.parent_id, chain):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail='不能移动到自身子树')

    if (name != node.name or target_parent != node.parent_id) and await DriveNodesTable.sibling_exists(
        db, node.owner_id, target_parent, name
    ):
        raise HTTPException(status.HTTP_409_CONFLICT, detail='目标位置已存在同名节点')

    await DriveNodesTable.rename(db, node.id, name, form.parent_id)
    refreshed = await DriveNodesTable.get(db, node.id)
    assert refreshed is not None
    return refreshed


@router.delete('/nodes/{node_id}')
async def trash_node(
    node_id: str,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    node = await _load(db, user, node_id, 'write')
    marked = await DriveNodesTable.soft_delete_subtree(db, node.id)
    return {'ok': True, 'affected': len(marked)}


@router.post('/nodes/{node_id}/restore')
async def restore_node(
    node_id: str,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    node = await DriveNodesTable.get(db, node_id)
    if node is None or node.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail='节点不存在')

    # 恢复前核对容量：回收站可能长期占着配额，恢复要重新算
    if node.kind == 'file':
        used = await DriveNodesTable.used_bytes(db, user.id)
        try:
            check_quota(used, node.size, _quota_limit())
        except QuotaExceeded as exc:
            raise HTTPException(
                status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail='容量不足，无法恢复'
            ) from exc

    restored = await DriveNodesTable.restore_subtree(db, node.id)
    return {'ok': True, 'affected': len(restored)}


@router.delete('/nodes/{node_id}/purge')
async def purge_node(
    node_id: str,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    """永久删除：先删存储对象，再删记录。"""

    node = await DriveNodesTable.get(db, node_id)
    if node is None or node.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail='节点不存在')

    ids = await DriveNodesTable.subtree_ids(db, node.id)
    removed_files = 0
    for item_id in ids:
        item = await DriveNodesTable.get(db, item_id)
        if item is None:
            continue
        if item.path:
            try:
                await asyncio.to_thread(Storage.delete_file, item.path)
                removed_files += 1
            except Exception:
                # 存储里已经没有这个对象也不该阻断清理流程
                pass
        await DriveNodesTable.purge(db, item_id)

    return {'ok': True, 'deleted': len(ids), 'files_removed': removed_files}


# -- 共享 -----------------------------------------------------------------


@router.get('/nodes/{node_id}/shares', response_model=list[DriveShareModel])
async def list_shares(
    node_id: str,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    node = await _load(db, user, node_id, 'manage')
    return await DriveSharesTable.list_for_node(db, node.id)


@router.post('/nodes/{node_id}/shares', response_model=DriveShareModel)
async def create_share(
    node_id: str,
    form: ShareForm,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    node = await _load(db, user, node_id, 'manage')
    try:
        grant = Grant(
            node_id=node.id,
            principal_type=form.principal_type,
            principal_id=form.principal_id,
            permission=form.permission,
        )
    except DriveError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    expires_at = int(time.time()) + form.expires_in if form.expires_in else None
    return await DriveSharesTable.create(
        db,
        node_id=node.id,
        owner_id=node.owner_id,
        principal_type=grant.principal_type,
        principal_id=grant.principal_id,
        permission=grant.permission,
        expires_at=expires_at,
    )


@router.delete('/nodes/{node_id}/shares/{share_id}')
async def remove_share(
    node_id: str,
    share_id: str,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    node = await _load(db, user, node_id, 'manage')
    removed = await DriveSharesTable.remove(db, node.id, share_id)
    if not removed:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail='共享不存在')
    return {'ok': True}


@router.get('/shared')
async def shared_with_me(
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    """别人共享给我的节点，带上我实际拿到的权限。"""

    shares = await DriveSharesTable.list_shared_with(db, user.id, await _group_ids(db, user))
    seen: dict[str, dict] = {}
    for share in shares:
        if share.owner_id == user.id:
            continue
        if share.node_id in seen:
            continue
        node = await DriveNodesTable.get(db, share.node_id)
        if node is None or node.deleted_at is not None:
            continue
        permissions = await _permissions_for(db, user, node)
        if not permissions:
            continue
        seen[share.node_id] = {
            'node': node.model_dump(),
            'permissions': sorted(permissions),
            'shared_by': share.owner_id,
        }
    return list(seen.values())
