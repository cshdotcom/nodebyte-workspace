"""外部知识库路由：把外部系统的一段子树挂成知识库。

支持的形态由 ``nodebyte.external_kb.registry`` 决定，当前内置 Trilium（ETAPI）；
再接新的外部系统只需要加适配器，这里一行不用改。

与原生上传式知识库并列：`/api/v1/knowledge` 完全不动，这里是 `/api/v1/external-kb`。
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from nodebyte.env import EXTERNAL_KB_ENABLED, EXTERNAL_KB_MAX_ITEMS
from nodebyte.external_kb import registry
from nodebyte.external_kb.base import ExternalKbError, Provider
from nodebyte.external_kb.scopes import (
    Grant,
    Scope,
    can_ai_read,
    can_manage,
    effective_permissions,
    in_scope,
)
from nodebyte.internal.db import get_async_session
from nodebyte.models.external_kb import (
    ExternalGrantModel,
    ExternalKnowledgeModel,
    ExternalKnowledgesTable,
)
from nodebyte.models.groups import Groups
from nodebyte.models.users import UserModel
from nodebyte.utils.auth import get_admin_user, get_verified_user

router = APIRouter()


# -- 请求体 ---------------------------------------------------------------


class KnowledgeForm(BaseModel):
    name: str
    root_ref: str
    provider: str = ''
    endpoint: Optional[str] = None
    credential: Optional[str] = None
    description: Optional[str] = None
    recursive: bool = True
    include_labels: list[str] = []
    exclude_labels: list[str] = []


class KnowledgeUpdateForm(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    recursive: Optional[bool] = None


class GrantForm(BaseModel):
    principal_type: str = 'user'
    principal_id: Optional[str] = None
    permission: str = 'read'


# -- 内部工具 -------------------------------------------------------------


def _provider_for(kb: ExternalKnowledgeModel) -> Provider:
    try:
        return registry.build(kb.provider, endpoint=kb.endpoint or '', credential=kb.credential or '')
    except ExternalKbError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


def _is_admin(user: UserModel) -> bool:
    return getattr(user, 'role', None) == 'admin'


async def _group_ids(db: AsyncSession, user: UserModel) -> list[str]:
    groups = await Groups.get_groups_by_member_id(user.id, db=db)
    return [group.id for group in groups]


def _domain_grants(rows: list[ExternalGrantModel]) -> list[Grant]:
    return [
        Grant(
            principal_type=row.principal_type,
            principal_id=row.principal_id,
            permission=row.permission,
        )
        for row in rows
    ]


async def _permissions(
    db: AsyncSession, user: UserModel, knowledge_id: str, grants: list[ExternalGrantModel]
) -> frozenset[str]:
    groups = await _group_ids(db, user)
    return effective_permissions(
        _domain_grants([g for g in grants if g.knowledge_id == knowledge_id]),
        user.id,
        groups,
        is_admin=_is_admin(user),
    )


async def _require(
    db: AsyncSession, user: UserModel, knowledge_id: str, need: str
) -> ExternalKnowledgeModel:
    """取知识库并要求至少具备某个权限，否则 404/403。"""

    kb = await ExternalKnowledgesTable.get(db, knowledge_id)
    if kb is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail='知识库不存在')

    grants = await ExternalKnowledgesTable.list_grants(db, knowledge_id)
    permissions = await _permissions(db, user, knowledge_id, grants)
    if need == 'manage' and not can_manage(permissions):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail='需要该知识库的管理权限')
    if need == 'ai' and not can_ai_read(permissions):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail='该知识库未对你开放 AI 读取')
    if need == 'read' and 'read' not in permissions:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail='无权访问该知识库')
    return kb


async def _can_bind(
    db: AsyncSession, user: UserModel, provider: Provider, root_ref: str
) -> None:
    """普通用户只能在"自己已有管理权限的子树内"再建知识库。"""

    if _is_admin(user):
        return

    knowledges = await ExternalKnowledgesTable.list_all(db)
    if not knowledges:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, detail='尚无可管理范围，请让管理员先分配知识库'
        )

    grants = await ExternalKnowledgesTable.list_grants_for(db, [k.id for k in knowledges])
    groups = await _group_ids(db, user)

    try:
        path = await provider.path_of(root_ref)
    except ExternalKbError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    for kb in knowledges:
        permissions = effective_permissions(
            _domain_grants([g for g in grants if g.knowledge_id == kb.id]),
            user.id,
            groups,
        )
        if can_manage(permissions) and in_scope(path, Scope(kb.root_ref, kb.recursive)):
            return

    raise HTTPException(status.HTTP_403_FORBIDDEN, detail='目标节点不在你的可管理范围内')


# -- 元信息 ---------------------------------------------------------------


@router.get('/providers')
async def list_providers(user: UserModel = Depends(get_verified_user)):
    """前端用它渲染"外部知识库类型"下拉框。"""

    return {'enabled': EXTERNAL_KB_ENABLED, 'providers': registry.supported()}


@router.get('/status')
async def get_status(
    provider: str = '',
    credential: str = '',
    user: UserModel = Depends(get_admin_user),
):
    """管理员探测连通性。刻意不抛 500：界面要区分"没配"和"连不上"。"""

    if not EXTERNAL_KB_ENABLED:
        return {'enabled': False, 'reachable': False}

    payload: dict = {'enabled': True, 'reachable': False, 'provider': provider or 'default'}
    try:
        instance = registry.build(provider, credential=credential)
        info = await instance.app_info()
    except (ExternalKbError, HTTPException) as exc:
        payload['error'] = str(getattr(exc, 'detail', exc))
        return payload

    payload['reachable'] = True
    payload['version'] = info.get('appVersion') or info.get('version')
    payload['root_ref'] = info.get('rootNoteId') or ''
    return payload


@router.get('/browse')
async def browse(
    root_ref: str = '',
    provider: str = '',
    credential: str = '',
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    """列直接子节点，用于界面上点选"要绑哪一段"。"""

    if not EXTERNAL_KB_ENABLED:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail='未启用外部知识库')

    try:
        instance = registry.build(provider, credential=credential)
        target = root_ref
        if not target:
            info = await instance.app_info()
            target = info.get('rootNoteId') or ''
            if not target:
                raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail='无法获取根节点')

        if not _is_admin(user):
            knowledges = await ExternalKnowledgesTable.list_all(db)
            grants = await ExternalKnowledgesTable.list_grants_for(
                db, [k.id for k in knowledges]
            )
            groups = await _group_ids(db, user)
            path = await instance.path_of(target)
            reachable = False
            for kb in knowledges:
                permissions = effective_permissions(
                    _domain_grants([g for g in grants if g.knowledge_id == kb.id]),
                    user.id,
                    groups,
                )
                if 'read' in permissions and in_scope(path, Scope(kb.root_ref, kb.recursive)):
                    reachable = True
                    break
            if not reachable:
                raise HTTPException(
                    status.HTTP_403_FORBIDDEN, detail='该目录不在你可见的知识库范围内'
                )

        children = await instance.children(target)
    except ExternalKbError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    return [
        {
            'root_ref': item.ref,
            'title': item.title,
            'kind': item.kind,
            'protected': item.is_protected,
            'is_text': item.is_text,
        }
        for item in children
    ]


# -- 知识库 CRUD ----------------------------------------------------------


@router.post('/knowledge', response_model=ExternalKnowledgeModel)
async def create_knowledge(
    form: KnowledgeForm,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    if not EXTERNAL_KB_ENABLED:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail='未启用外部知识库')
    if not form.name.strip():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail='知识库名称不能为空')

    try:
        scope = Scope(
            form.root_ref,
            recursive=form.recursive,
            include_labels=tuple(form.include_labels),
            exclude_labels=tuple(form.exclude_labels),
        )
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    try:
        instance = registry.build(
            form.provider, endpoint=form.endpoint or '', credential=form.credential or ''
        )
        # 先确认节点真实存在，避免把错 ref 存进库
        await instance.get_item(scope.root_ref)
    except ExternalKbError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    await _can_bind(db, user, instance, scope.root_ref)

    kb = await ExternalKnowledgesTable.create(
        db,
        name=form.name.strip(),
        root_ref=scope.root_ref,
        created_by=user.id,
        provider=form.provider or instance.kind,
        endpoint=form.endpoint or None,
        credential=form.credential or None,
        description=form.description,
        recursive=scope.recursive,
        include_labels=list(scope.include_labels),
        exclude_labels=list(scope.exclude_labels),
    )
    # 创建者必须拿到管理权，否则建完自己改不了
    await ExternalKnowledgesTable.add_grant(
        db,
        knowledge_id=kb.id,
        principal_type='user',
        principal_id=user.id,
        permission='admin',
    )
    return kb


@router.get('/knowledge')
async def list_knowledge(
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    knowledges = await ExternalKnowledgesTable.list_all(db)
    grants = await ExternalKnowledgesTable.list_grants_for(db, [k.id for k in knowledges])
    groups = await _group_ids(db, user)

    result = []
    for kb in knowledges:
        permissions = effective_permissions(
            _domain_grants([g for g in grants if g.knowledge_id == kb.id]),
            user.id,
            groups,
            is_admin=_is_admin(user),
        )
        if not permissions:
            continue
        item = kb.model_dump()
        item['permissions'] = sorted(permissions)
        result.append(item)
    return result


@router.patch('/knowledge/{knowledge_id}', response_model=ExternalKnowledgeModel)
async def update_knowledge(
    knowledge_id: str,
    form: KnowledgeUpdateForm,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    kb = await _require(db, user, knowledge_id, 'manage')
    await ExternalKnowledgesTable.update_meta(
        db,
        kb.id,
        name=form.name,
        description=form.description,
        recursive=form.recursive,
    )
    refreshed = await ExternalKnowledgesTable.get(db, kb.id)
    assert refreshed is not None
    return refreshed


@router.delete('/knowledge/{knowledge_id}')
async def delete_knowledge(
    knowledge_id: str,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    kb = await _require(db, user, knowledge_id, 'manage')
    await ExternalKnowledgesTable.delete(db, kb.id)
    return {'ok': True}


# -- 授权 ----------------------------------------------------------------


@router.get('/knowledge/{knowledge_id}/grants', response_model=list[ExternalGrantModel])
async def list_grants(
    knowledge_id: str,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    kb = await _require(db, user, knowledge_id, 'manage')
    return await ExternalKnowledgesTable.list_grants(db, kb.id)


@router.post('/knowledge/{knowledge_id}/grants', response_model=ExternalGrantModel)
async def add_grant(
    knowledge_id: str,
    form: GrantForm,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    kb = await _require(db, user, knowledge_id, 'manage')
    try:
        grant = Grant(form.principal_type, form.principal_id, form.permission)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return await ExternalKnowledgesTable.add_grant(
        db,
        knowledge_id=kb.id,
        principal_type=grant.principal_type,
        principal_id=grant.principal_id,
        permission=grant.permission,
    )


@router.delete('/knowledge/{knowledge_id}/grants/{grant_id}')
async def remove_grant(
    knowledge_id: str,
    grant_id: str,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    kb = await _require(db, user, knowledge_id, 'manage')
    removed = await ExternalKnowledgesTable.remove_grant(db, kb.id, grant_id)
    if not removed:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail='授权不存在')
    return {'ok': True}


# -- 范围解析 ------------------------------------------------------------


@router.get('/knowledge/{knowledge_id}/scope')
async def resolve_scope(
    knowledge_id: str,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    """回答"这个知识库到底覆盖了哪些内容"，用于核对绑对没绑对。"""

    kb = await _require(db, user, knowledge_id, 'read')
    scope = Scope(
        kb.root_ref,
        recursive=kb.recursive,
        include_labels=tuple(kb.include_labels or ()),
        exclude_labels=tuple(kb.exclude_labels or ()),
    )
    instance = _provider_for(kb)

    try:
        root = await instance.get_item(kb.root_ref)
        items = await instance.walk(
            kb.root_ref, recursive=scope.recursive, limit=EXTERNAL_KB_MAX_ITEMS
        )
    except ExternalKbError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    accepted = [item for item in items if item.is_text and scope.accepts_labels(item.labels)]
    # 抓取结果写回，界面不用每次再算
    await ExternalKnowledgesTable.update_meta(db, kb.id, item_count=len(accepted))

    return {
        'root_ref': scope.root_ref,
        'title': root.title,
        'provider': kb.provider,
        'recursive': scope.recursive,
        'include_labels': list(scope.include_labels),
        'exclude_labels': list(scope.exclude_labels),
        'item_count': len(accepted),
        'sample_titles': [item.title for item in accepted[:20]],
        'truncated': len(items) >= EXTERNAL_KB_MAX_ITEMS,
    }


@router.get('/knowledge/{knowledge_id}/resolve')
async def resolve_item(
    knowledge_id: str,
    root_ref: str,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    """判断某个节点是否落在这个知识库里，以及当前用户能否让 AI 读它。"""

    kb = await _require(db, user, knowledge_id, 'read')
    grants = await ExternalKnowledgesTable.list_grants(db, knowledge_id)
    permissions = await _permissions(db, user, knowledge_id, grants)
    instance = _provider_for(kb)

    try:
        path = await instance.path_of(root_ref)
    except ExternalKbError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    scope = Scope(kb.root_ref, recursive=kb.recursive)
    return {
        'root_ref': root_ref,
        'in_scope': in_scope(path, scope),
        'ai_readable': can_ai_read(permissions),
    }
