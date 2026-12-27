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
from nodebyte.models.groups import Groups
from nodebyte.models.sandbox_usage import (
    SandboxSettingsTable,
    SandboxTrafficsTable,
)
from nodebyte.models.users import UserModel
from nodebyte.runtime import cf_settings as cf
from nodebyte.runtime.docker import DockerClient, DockerError
from nodebyte.runtime.orchestrator import (
    LaunchRequest,
    OrchestrationError,
    Orchestrator,
)
from nodebyte.runtime.tunnel import CloudflareAPI, Route, TunnelError, service_for_container
from nodebyte.sandbox.lifecycle import Action, Policy, State, describe, next_state
from nodebyte.sandbox.publish_policy import (
    PublishDenied,
    PublishQuota,
    TrafficState,
    addresses,
    assert_container_size,
    assert_hostname_in_base,
    assert_preview_slot,
    assert_sandbox_slot,
    assert_slug_allowed,
    resolve_for_user,
    validate_override,
)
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
    purpose: str = 'publish'  # publish → chat-…，preview → chat-preview-<会话UUID>
    chat_id: str = ''  # 预览时必填：域名默认绑定会话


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

    # 同时可用沙箱数由管理员按用户/分组下发
    quota = await _quota_for(db, user)
    active = [
        item
        for item in await SandboxesTable.list_for(db, user.id)
        if item.state in ('running', 'creating', 'idle')
    ]
    try:
        assert_sandbox_slot(len(active), quota)
    except PublishDenied as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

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
    cf_conf = await cf.load(db)
    if not cf_conf.configured:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail='还没配置 Cloudflare 凭据，请在管理后台的 Cloudflare 一栏填写 token 与 zone',
        )

    from nodebyte.sandbox.naming import (
        DomainError,
        build_hostname,
        build_preview_hostname,
    )

    quota = await _quota_for(db, user)
    base_domain = quota.base_domain or BASE_DOMAIN
    if not base_domain:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail='未配置发布基础域名')
    used_sites = len([item for item in await SandboxesTable.list_for(db, sandbox.owner_id) if item.hostname])

    # 只有"新开一个域名"才占站点名额；换端口/换用途不算新增
    adding_site = sandbox.hostname is None
    owned = await SandboxesTable.list_for(db, sandbox.owner_id)
    used_previews = len(
        [item for item in owned if (item.hostname or '').startswith('chat-preview-')]
    )
    traffic = await SandboxTrafficsTable.get(db, sandbox.owner_id)
    state = TrafficState(
        uploaded=traffic.uploaded,
        downloaded=traffic.downloaded,
        sites=used_sites,
        sandboxes=len([item for item in owned if item.state in ('running', 'creating', 'idle')]),
        previews=used_previews,
        quota=quota,
    )
    try:
        core = assert_slug_allowed(form.slug or sandbox.container_name, quota)
        state.check_all(adding_site=adding_site)
        if adding_site and form.purpose == 'preview':
            assert_preview_slot(used_previews, quota)
        if sandbox.meta and sandbox.meta.get('mem_mb'):
            assert_container_size(float(sandbox.meta['mem_mb']) / 1024 * 4, quota)
        if form.purpose == 'preview' and not form.slug:
            # 预览默认绑定会话：同一会话固定同一个域名
            if not form.chat_id:
                raise HTTPException(
                    status.HTTP_400_BAD_REQUEST, detail='预览需要 chat_id（会话标识）'
                )
            hostname = build_preview_hostname(form.chat_id, base_domain).fqdn
            core = form.chat_id
        else:
            hostname = build_hostname(
                core,
                base_domain,
                blocked=quota.blocklist,
                max_length=quota.max_site_slug_length,
                purpose=form.purpose,
            ).fqdn
        # 最后一道闸：任何主机名都必须落在基础域名之下
        assert_hostname_in_base(hostname, base_domain)
    except DomainError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except PublishDenied as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

    try:
        await cf.ensure_dns_and_ingress(
            cf_conf,
            hostname,
            service_for_container(sandbox.container_name, form.port),
        )
    except cf.CfConfigError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except TunnelError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    await SandboxesTable.update(db, sandbox.id, hostname=hostname)
    return {
        'ok': True,
        'hostname': hostname,
        'purpose': form.purpose,
        'url': f'https://{hostname}',
        'urls': addresses(base_domain, core, quota.max_site_slug_length, form.chat_id),
        'sites_remaining': max(0, quota.max_sites - used_sites - (1 if adding_site else 0))
        if quota.max_sites
        else -1,
    }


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


# -- 管理员发布策略 --------------------------------------------------------


def _split_payload(payload: dict) -> tuple[dict, dict, dict]:
    """兼容两种形态：扁平（旧）= 默认层；带 default/groups/users = 分层。"""

    if any(key in payload for key in ('default', 'groups', 'users')):
        default = payload.get('default') or {}
        groups = payload.get('groups') or {}
        users = payload.get('users') or {}
        if not isinstance(default, dict) or not isinstance(groups, dict) or not isinstance(users, dict):
            raise PublishDenied('invalid_policy', 'default/groups/users 必须是对象')
        return default, groups, users
    return payload, {}, {}


async def _base_quota(db: AsyncSession) -> tuple[PublishQuota, dict, dict]:
    payload = await SandboxSettingsTable.get(db)
    try:
        default, groups, users = _split_payload(payload or {})
        quota = PublishQuota.from_dict(default)
        if not quota.base_domain and BASE_DOMAIN:
            # 管理员没设时用部署时的 BASE_DOMAIN，仍是"唯一域名"的同一来源
            from dataclasses import replace

            quota = replace(quota, base_domain=BASE_DOMAIN)
        return quota, groups, users
    except PublishDenied as exc:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc


async def _quota(db: AsyncSession) -> PublishQuota:
    quota, _groups, _users = await _base_quota(db)
    return quota


async def _quota_for(db: AsyncSession, user) -> PublishQuota:
    """默认 → 所属分组（取最严）→ 个人覆盖。"""

    base, groups, users = await _base_quota(db)
    group_ids: list[str] = []
    try:
        memberships = await Groups.get_groups_by_member_id(user.id, db=db)
        group_ids = [group.id for group in memberships or []]
    except Exception:
        group_ids = []
    return resolve_for_user(base, groups, group_ids, users.get(str(user.id)))


@router.get('/settings')
async def get_settings(
    user: UserModel = Depends(get_admin_user),
    db: AsyncSession = Depends(get_async_session),
):
    """管理员查看当前发布策略，附带生效敏感词数量。"""

    quota, groups, users = await _base_quota(db)
    return {
        'default': quota.as_dict(),
        'groups': groups,
        'users': users,
        'effective_words_count': len(quota.blocklist),
    }


@router.put('/settings')
async def put_settings(
    payload: dict,
    user: UserModel = Depends(get_admin_user),
    db: AsyncSession = Depends(get_async_session),
):
    """整体替换发布策略。敏感词是"追加"，不会覆盖默认保留词。

    结构：``{default: {...}, groups: {gid: {...}}, users: {uid: {...}}}``；
    分组与个人的覆盖只能比默认更严，放宽会被拒绝。
    """

    try:
        default, groups, users = _split_payload(payload)
        quota = PublishQuota.from_dict(default)
        for gid, layer in groups.items():
            validate_override(quota, layer, f'groups.{gid}')
        for uid, layer in users.items():
            validate_override(quota, layer, f'users.{uid}')
    except PublishDenied as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    stored = {
        'default': {**quota.as_dict(), 'effective_words_count': None},
        'groups': groups,
        'users': users,
    }
    stored['default'].pop('effective_words_count', None)
    await SandboxSettingsTable.put(db, stored)
    return {
        'default': quota.as_dict(),
        'groups': groups,
        'users': users,
        'effective_words_count': len(quota.blocklist),
    }


@router.get('/usage')
async def my_usage(
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    """我的今日流量与站点占用，附剩余额度。"""

    quota = await _quota(db)
    traffic = await SandboxTrafficsTable.get(db, user.id)
    owned = await SandboxesTable.list_for(db, user.id)
    return TrafficState(
        uploaded=traffic.uploaded,
        downloaded=traffic.downloaded,
        sites=len([item for item in owned if item.hostname]),
        sandboxes=len([item for item in owned if item.state in ('running', 'creating', 'idle')]),
        previews=len([item for item in owned if (item.hostname or '').startswith('chat-preview-')]),
        quota=quota,
    ).as_dict()


@router.post('/{sandbox_id}/usage')
async def record_usage(
    sandbox_id: str,
    uploaded: int = 0,
    downloaded: int = 0,
    user: UserModel = Depends(get_admin_user),
    db: AsyncSession = Depends(get_async_session),
):
    """上报流量。由隧道侧或代理侧按周期调用，按天累加。

    这里只做累加，不做限速——限速必须在数据面做，控制面拦不住既有连接。
    """

    sandbox = await SandboxesTable.get(db, sandbox_id)
    if sandbox is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail='沙箱不存在')

    row = await SandboxTrafficsTable.add(db, sandbox.owner_id, uploaded, downloaded)
    return row.model_dump()


# -- 给 AI 的自我认知 ------------------------------------------------------


@router.get('/{sandbox_id}/addresses')
async def sandbox_addresses(
    sandbox_id: str,
    chat_id: str = '',
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    """AI 用来确认"我发布了什么、地址是什么"。

    返回三种用途的完整地址、当前状态与配额余量，模型不必自己拼域名。
    """

    sandbox = await _load(db, user, sandbox_id)
    quota = await _quota_for(db, user)
    base_domain = quota.base_domain or BASE_DOMAIN
    if not base_domain:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail='未配置发布基础域名')

    slug = sandbox.meta.get('slug') if sandbox.meta else None
    slug = slug or sandbox.container_name
    from nodebyte.sandbox.naming import DomainError, normalize_slug

    try:
        slug = normalize_slug(slug, max_length=quota.max_site_slug_length)
    except DomainError:
        slug = sandbox.container_name

    traffic = await SandboxTrafficsTable.get(db, sandbox.owner_id)
    owned = await SandboxesTable.list_for(db, sandbox.owner_id)
    sites = len([item for item in owned if item.hostname])
    return {
        'sandbox_id': sandbox.id,
        'state': sandbox.state,
        'hostname': sandbox.hostname,
        'base_domain': base_domain,
        'urls': addresses(base_domain, slug, quota.max_site_slug_length, chat_id),
        'usage': TrafficState(
            uploaded=traffic.uploaded,
            downloaded=traffic.downloaded,
            sites=sites,
            sandboxes=len([item for item in owned if item.state in ('running', 'creating', 'idle')]),
            previews=len([item for item in owned if (item.hostname or '').startswith('chat-preview-')]),
            quota=quota,
        ).as_dict(),
        'note': 'urls 中的地址未发布时不可访问，发布后才生效',
    }


# -- Cloudflare 凭据（管理员在后台填写） -----------------------------------


@router.get('/settings/cloudflare')
async def get_cloudflare(
    user: UserModel = Depends(get_admin_user),
    db: AsyncSession = Depends(get_async_session),
):
    """返回配置状态；token 只给掩码，不回明文。"""

    conf = await cf.load(db)
    return conf.as_dict()


@router.put('/settings/cloudflare')
async def put_cloudflare(
    payload: dict,
    user: UserModel = Depends(get_admin_user),
    db: AsyncSession = Depends(get_async_session),
):
    """保存凭据。空字段表示沿用原值；token 传掩码不会覆盖原 token。"""

    try:
        incoming = cf.CfSettings.from_dict(payload)
        merged = await cf.save(db, incoming)
    except cf.CfConfigError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return merged.as_dict()


@router.post('/settings/cloudflare/test')
async def test_cloudflare(
    user: UserModel = Depends(get_admin_user),
    db: AsyncSession = Depends(get_async_session),
):
    """按官方接口实测：token 是否 active、zone 是否可读、隧道是否存在。"""

    conf = await cf.load(db)
    try:
        return await cf.verify(conf)
    except cf.CfConfigError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
