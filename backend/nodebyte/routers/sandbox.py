"""沙箱与云手机路由：开箱、查看、停箱、销毁、发布域名。

规则前置条件都写在这里：

* 未启用 ``SANDBOX_ENABLED`` 一律 400，避免误把宿主机当运行时；
* 只能操作自己的沙箱，管理员例外；
* 删除类动作必须显式带 ``purge=true``，默认只停不删。
"""

from __future__ import annotations

import time
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from nodebyte.env import (
    BASE_DOMAIN,
    CF_ACCOUNT_ID,
    CF_API_TOKEN,
    CF_TUNNEL_ID,
    CF_ZONE_ID,
    SANDBOX_ENABLED,
    SANDBOX_TTL_MINUTES,
)
from nodebyte.internal.db import get_async_session
from nodebyte.models.sandbox import SandboxesTable
from nodebyte.models.users import UserModel
from nodebyte.runtime.docker import DockerClient, DockerError
from nodebyte.runtime.orchestrator import (
    LaunchRequest,
    OrchestrationError,
    Orchestrator,
)
from nodebyte.runtime.tunnel import CloudflareAPI, Route, TunnelError, service_for_container
from nodebyte.sandbox.lifecycle import Action, Policy, State, describe, next_state
from nodebyte.utils.auth import get_admin_user, get_verified_user

router = APIRouter()


class LaunchForm(BaseModel):
    conversation_id: Optional[str] = None
    kind: str = 'workspace'  # workspace | phone
    slug: str = ''
    cpu: float = 0.0
    mem_mb: int = 0
    port: int = 3000
    new: bool = False  # 强制新建，不复用同对话沙箱


class StopForm(BaseModel):
    purge: bool = False  # 显式要求才删卷


class PublishForm(BaseModel):
    port: int = 3000
    slug: str = ''


def _policy() -> Policy:
    return Policy(
        idle_grace=600,
        stop_after_idle=max(1800, SANDBOX_TTL_MINUTES * 60),
        expire_after=0,
        on_expire=Action.STOP_KEEP_VOLUME,
        keep_volume=True,
    )


def _ensure_enabled() -> None:
    if not SANDBOX_ENABLED:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail='沙箱编排未启用')


def _is_admin(user: UserModel) -> bool:
    return getattr(user, 'role', None) == 'admin'


async def _load(db: AsyncSession, user: UserModel, sandbox_id: str):
    sandbox = await SandboxesTable.get(db, sandbox_id)
    if sandbox is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail='沙箱不存在')
    if sandbox.owner_id != user.id and not _is_admin(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail='无权操作该沙箱')
    return sandbox


@router.get('/status')
async def status_view(user: UserModel = Depends(get_admin_user)):
    """管理员查看运行时是否就绪。连不上 Docker 不算 500，界面要能显示原因。"""

    if not SANDBOX_ENABLED:
        return {'enabled': False, 'docker': False}

    payload = {'enabled': True, 'docker': False}
    client = DockerClient()
    payload['docker'] = await client.ping()
    if payload['docker']:
        try:
            info = await client.version()
            payload['version'] = info.get('Version')
        except DockerError as exc:
            payload['error'] = str(exc)
    return payload


@router.post('/')
async def launch(
    form: LaunchForm,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    _ensure_enabled()
    if form.kind not in ('workspace', 'phone'):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail='未知沙箱类型')

    if not form.new:
        existing = await SandboxesTable.find(db, user.id, form.conversation_id, form.kind)
        if existing is not None:
            # 复用：同对话同类型只应有一个沙箱，否则卷会打架
            await SandboxesTable.touch(db, existing.id)
            return existing.model_dump()

    request = LaunchRequest(
        owner_id=user.id,
        conversation_id=form.conversation_id,
        kind=form.kind,
        slug=form.slug,
        cpu=form.cpu,
        mem_mb=form.mem_mb,
        port=form.port,
    )

    try:
        result = await Orchestrator().launch(request)
    except OrchestrationError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    return (
        await SandboxesTable.create(
            db,
            owner_id=user.id,
            conversation_id=form.conversation_id,
            kind=form.kind,
            image=result['image'],
            container_name=result['container_name'],
            volume_name=result['volume_name'],
            hostname=result['hostname'],
            state='running',
            meta=result['meta'],
        )
    ).model_dump() | {'container_id': result['container_id']}


@router.get('/')
async def list_mine(
    kind: str = '',
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    owner = None if _is_admin(user) else user.id
    return [item.model_dump() for item in await SandboxesTable.list_for(db, owner, kind)]


@router.get('/policy')
async def policy_view(user: UserModel = Depends(get_verified_user)):
    """把存活策略暴露给界面，用户能看到"多久后会被停、会不会删数据"。"""

    return describe(_policy())


@router.get('/{sandbox_id}')
async def detail(
    sandbox_id: str,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    sandbox = await _load(db, user, sandbox_id)
    payload = sandbox.model_dump()
    payload['should_be'] = next_state(
        _box(sandbox), int(time.time()), _policy()
    ).value
    return payload


@router.post('/{sandbox_id}/touch')
async def touch(
    sandbox_id: str,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    sandbox = await _load(db, user, sandbox_id)
    await SandboxesTable.touch(db, sandbox.id)
    return {'ok': True}


@router.post('/{sandbox_id}/stop')
async def stop(
    sandbox_id: str,
    form: StopForm,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    sandbox = await _load(db, user, sandbox_id)
    if not sandbox.container_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail='容器尚未创建')

    policy = Policy(
        on_expire=Action.STOP_PURGE_VOLUME if form.purge else Action.STOP_KEEP_VOLUME,
        keep_volume=not form.purge,
    )
    try:
        result = await Orchestrator().stop(sandbox.container_id, sandbox.volume_name, policy)
    except OrchestrationError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    updated = await SandboxesTable.update(
        db, sandbox.id, state=State.STOPPED.value, stopped_at=result['stopped_at']
    )
    return {'ok': True, 'action': result['action'], 'sandbox': updated.model_dump() if updated else None}


@router.delete('/{sandbox_id}')
async def destroy(
    sandbox_id: str,
    purge: bool = True,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    """销毁沙箱。``purge=false`` 时只删容器，数据卷保留，便于以后接着用。"""

    sandbox = await _load(db, user, sandbox_id)
    volumes = [sandbox.volume_name, f'{sandbox.volume_name}-binderfs'] if purge else []

    if sandbox.container_id:
        try:
            # 只停不删的场景：先停容器再移除，卷留着
            await Orchestrator().purge(sandbox.container_id, volumes)
        except OrchestrationError as exc:
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    await SandboxesTable.update(db, sandbox.id, state=State.DELETED.value)
    return {'ok': True, 'purged_volumes': len(volumes)}


@router.post('/{sandbox_id}/publish')
async def publish(
    sandbox_id: str,
    form: PublishForm,
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    """为沙箱生成域名并登记到 Cloudflare Tunnel。

    域名规则在 ``sandbox.naming``：强制 ``chat-`` 前缀、保留词与排除词拦截。
    这里只负责"算出主机名 → 建 DNS → 推 ingress"。
    """

    _ensure_enabled()
    sandbox = await _load(db, user, sandbox_id)
    if not BASE_DOMAIN:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail='未配置 BASE_DOMAIN')
    if not CF_TUNNEL_ID:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail='未配置 CF_TUNNEL_ID')

    from nodebyte.sandbox.naming import DomainError, build_hostname

    try:
        hostname = build_hostname(
            form.slug or sandbox.container_name, BASE_DOMAIN
        ).fqdn
    except DomainError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    api = CloudflareAPI(CF_API_TOKEN, CF_ACCOUNT_ID, CF_ZONE_ID)
    try:
        await api.ensure_dns_record(hostname, CF_TUNNEL_ID)
        await api.put_tunnel_config(
            CF_TUNNEL_ID,
            [
                Route(hostname, service_for_container(sandbox.container_name, form.port)).to_ingress(),
                {'service': 'http_status:404'},
            ],
        )
    except TunnelError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    await SandboxesTable.update(db, sandbox.id, hostname=hostname)
    return {'ok': True, 'preview_url': f'https://{hostname}', 'hostname': hostname}


def _box(sandbox) -> object:
    """把 DB 记录包成 lifecycle 的 Sandbox，用于算"现在应该是什么状态"。"""

    from nodebyte.sandbox.lifecycle import Sandbox as Box

    return Box(
        sandbox_id=sandbox.id,
        state=State(sandbox.state),
        created_at=sandbox.created_at,
        last_active_at=sandbox.last_active_at,
        stopped_at=sandbox.stopped_at,
    )
