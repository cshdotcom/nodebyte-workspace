"""MCP / 技能的管理接口（与 ``routers/mcp.py`` 的协议端点分开）。

* ``/admin/settings``：默认策略（内联预算、落盘目录、保留天数）与能力开关；
* ``/admin/capabilities``：当前用户能不能自建连接器/MCP/技能及剩余额度；
* ``/admin/workspace``：落进工作区的工具结果清单。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from nodebyte.internal.db import get_async_session
from nodebyte.mcp_gateway.apply import workspace_root
from nodebyte.mcp_gateway.capabilities import (
    Capabilities,
    resolve_capabilities,
    validate_override as validate_caps_override,
)
from nodebyte.mcp_gateway.policy import McpDefaults, McpPolicyError
from nodebyte.mcp_gateway.spool import list_spooled
from nodebyte.models.groups import Groups
from nodebyte.models.sandbox_usage import SandboxSettingsTable
from nodebyte.models.users import UserModel
from nodebyte.workspace.hints import classify, manifest, prompt_block
from nodebyte.utils.auth import get_admin_user, get_verified_user
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()

POLICY_KEY = 'mcp.defaults'
CAPS_KEY = 'mcp.capabilities'


async def _load(db: AsyncSession):
    policy_payload = await SandboxSettingsTable.get(db, POLICY_KEY) or {}
    caps_payload = await SandboxSettingsTable.get(db, CAPS_KEY) or {}
    try:
        policy = McpDefaults.from_dict(policy_payload.get('default'))
        caps = Capabilities.from_dict(caps_payload.get('default'))
    except (McpPolicyError, ValueError) as exc:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc
    return (
        policy,
        policy_payload.get('groups') or {},
        policy_payload.get('users') or {},
        caps,
        caps_payload.get('groups') or {},
        caps_payload.get('users') or {},
    )


async def _group_ids(db: AsyncSession, user: UserModel) -> list[str]:
    try:
        memberships = await Groups.get_groups_by_member_id(user.id, db=db)
        return [group.id for group in memberships or []]
    except Exception:
        return []


def _validate_policy_layer(base: McpDefaults, layer: dict, scope: str) -> None:
    """分层只能更紧：预算更小、保留更短、目录不许改。"""

    if layer.get('max_inline_bytes') is not None and layer['max_inline_bytes'] > base.max_inline_bytes:
        raise McpPolicyError(f'{scope}.max_inline_bytes 不得放宽')
    if layer.get('max_inline_chars') is not None and layer['max_inline_chars'] > base.max_inline_chars:
        raise McpPolicyError(f'{scope}.max_inline_chars 不得放宽')
    if layer.get('max_file_mb') is not None and layer['max_file_mb'] > base.max_file_mb:
        raise McpPolicyError(f'{scope}.max_file_mb 不得放宽')
    if layer.get('retention_days') is not None:
        if base.retention_days and layer['retention_days'] > base.retention_days:
            raise McpPolicyError(f'{scope}.retention_days 不得放宽')
    if layer.get('workspace_dir') is not None and layer['workspace_dir'] != base.workspace_dir:
        raise McpPolicyError(f'{scope}.workspace_dir 不得修改')


@router.get('/settings')
async def get_settings(
    user: UserModel = Depends(get_admin_user),
    db: AsyncSession = Depends(get_async_session),
):
    policy, p_groups, p_users, caps, c_groups, c_users = await _load(db)
    return {
        'policy': {'default': policy.as_dict(), 'groups': p_groups, 'users': p_users},
        'capabilities': {'default': caps.as_dict(), 'groups': c_groups, 'users': c_users},
    }


@router.put('/settings')
async def put_settings(
    payload: dict,
    user: UserModel = Depends(get_admin_user),
    db: AsyncSession = Depends(get_async_session),
):
    """整体替换；分组与个人层只能收紧。"""

    policy_payload = payload.get('policy') or {}
    caps_payload = payload.get('capabilities') or {}

    try:
        policy = McpDefaults.from_dict(policy_payload.get('default'))
        caps = Capabilities.from_dict(caps_payload.get('default'))
        for scope, layers in (
            ('policy.groups', policy_payload.get('groups') or {}),
            ('policy.users', policy_payload.get('users') or {}),
        ):
            for key, layer in layers.items():
                # 先确认整层能构成合法策略，再检查是否放宽
                McpDefaults.from_dict({**policy.as_dict(), **(layer or {})})
                _validate_policy_layer(policy, layer or {}, f'{scope}.{key}')
        for scope, layers in (
            ('capabilities.groups', caps_payload.get('groups') or {}),
            ('capabilities.users', caps_payload.get('users') or {}),
        ):
            for key, layer in layers.items():
                validate_caps_override(caps, layer or {}, f'{scope}.{key}')
    except (McpPolicyError, ValueError) as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    await SandboxSettingsTable.put(
        db,
        {
            'default': policy.as_dict(),
            'groups': policy_payload.get('groups') or {},
            'users': policy_payload.get('users') or {},
        },
        POLICY_KEY,
    )
    await SandboxSettingsTable.put(
        db,
        {
            'default': caps.as_dict(),
            'groups': caps_payload.get('groups') or {},
            'users': caps_payload.get('users') or {},
        },
        CAPS_KEY,
    )
    return await get_settings(user=user, db=db)


@router.get('/capabilities')
async def my_capabilities(
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    _policy, _pg, _pu, caps, groups, users = await _load(db)
    effective = resolve_capabilities(
        caps, groups, await _group_ids(db, user), users.get(str(user.id))
    )
    return {
        **effective.as_dict(),
        'kinds': {
            kind: {'allowed': effective.allowed(kind), 'limit': effective.limit(kind)}
            for kind in ('connector', 'mcp_server', 'skill')
        },
    }


@router.get('/workspace')
async def workspace_files(
    limit: int = Query(200, ge=1, le=1000),
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    """落盘清单。AI 与界面都从这里找"刚才那个大文件在哪"。"""

    policy, _pg, _pu, _caps, _cg, _cu = await _load(db)
    items = list_spooled(workspace_root() / user.id, policy)
    return {'root': policy.workspace_dir, 'total': len(items), 'items': items[:limit]}


# -- 文件可读性 ------------------------------------------------------------


@router.get('/guidance')
async def file_guidance(
    path: list[str] = Query(default=[]),
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    """单文件或多文件"怎么读"。不给 path 时返回工作区全部文件的清单。"""

    policy, _pg, _pu, _caps, _cg, _cu = await _load(db)
    if path:
        return {'items': [{'path': item, **classify(item).as_dict()} for item in path]}

    items = list_spooled(workspace_root() / user.id, policy)
    paths = [item['path'] for item in items]
    sizes = {item['path']: item['size'] for item in items}
    data = manifest(paths, sizes)
    data['root'] = policy.workspace_dir
    return data


@router.get('/guidance/prompt')
async def guidance_prompt(
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    """只返回可直接拼进系统提示的一段文字；没有需要拦截的文件时为空串。"""

    policy, _pg, _pu, _caps, _cg, _cu = await _load(db)
    items = list_spooled(workspace_root() / user.id, policy)
    return {'prompt_block': prompt_block(items)}
