"""生态总览：一次看清这台实例上"有什么能用"。

聚合四类东西，全部只读、全部容错——某一路数据取不到不影响整体：

* 工具服务器（MCP 连接器）数量与名称；
* 用户可用的能力开关（能不能自建连接器/MCP/技能/OAuth 应用）；
* 已发布站点与沙箱概况；
* 应用登记表（OAuth 客户端）数量。

这个接口的价值在于：AI 与管理员问"现在能干什么"，不必逐个接口翻。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from nodebyte.internal.db import get_async_session
from nodebyte.mcp_gateway.capabilities import Capabilities, resolve_capabilities
from nodebyte.models.groups import Groups
from nodebyte.models.oauth_server import Clients
from nodebyte.models.sandbox import SandboxesTable
from nodebyte.models.sandbox_usage import SandboxSettingsTable
from nodebyte.models.users import UserModel
from nodebyte.utils.auth import get_verified_user
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()


async def _connections(db: AsyncSession) -> list[dict]:
    try:
        from nodebyte.models.config import Config

        items = await Config.get('tool_server.connections', []) or []
        return [
            {
                'id': (item.get('info') or {}).get('id') or item.get('url', ''),
                'name': item.get('name') or (item.get('info') or {}).get('name', ''),
                'type': item.get('type', ''),
                'enabled': item.get('enabled', True),
            }
            for item in items
            if isinstance(item, dict)
        ]
    except Exception:
        return []


async def _capabilities(db: AsyncSession, user: UserModel) -> Capabilities:
    payload = await SandboxSettingsTable.get(db, 'mcp.capabilities') or {}
    base = Capabilities.from_dict(payload.get('default'))
    try:
        memberships = await Groups.get_groups_by_member_id(user.id, db=db)
        group_ids = [group.id for group in memberships or []]
    except Exception:
        group_ids = []
    return resolve_capabilities(
        base, payload.get('groups') or {}, group_ids, (payload.get('users') or {}).get(user.id)
    )


@router.get('/')
async def overview(
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    caps = await _capabilities(db, user)
    connections = await _connections(db)

    try:
        sandboxes = await SandboxesTable.list_for(db, user.id)
    except Exception:
        sandboxes = []

    try:
        apps = await Clients.list_for(db, user.id)
    except Exception:
        apps = []

    published = [item for item in sandboxes if item.hostname]
    return {
        'tool_servers': {
            'total': len(connections),
            'items': connections,
        },
        'capabilities': {
            'connector': {'allowed': caps.allowed('connector'), 'limit': caps.limit('connector')},
            'mcp_server': {'allowed': caps.allowed('mcp_server'), 'limit': caps.limit('mcp_server')},
            'skill': {'allowed': caps.allowed('skill'), 'limit': caps.limit('skill')},
            'oauth_client': {
                'allowed': caps.allowed('oauth_client'),
                'limit': caps.limit('oauth_client'),
            },
        },
        'sandboxes': {
            'total': len(sandboxes),
            'running': len([i for i in sandboxes if i.state in ('running', 'creating', 'idle')]),
            'published': len(published),
            'items': [
                {
                    'id': item.id,
                    'kind': item.kind,
                    'state': item.state,
                    'hostname': item.hostname,
                }
                for item in sandboxes[:50]
            ],
        },
        'apps': {
            'total': len(apps),
            'items': [{'id': app.id, 'name': app.name, 'scopes': app.scopes.split()} for app in apps],
        },
    }
