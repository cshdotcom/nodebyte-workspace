"""创建 OAuth 应用前的能力校验。

与连接器/MCP/技能共用同一套开关：管理员可以整体禁止用户建应用，
也可以只给某个组或个人更小的数量上限。
"""

from __future__ import annotations

from fastapi import HTTPException, status
from nodebyte.mcp_gateway.capabilities import (
    Capabilities,
    CapabilityDenied,
    assert_can_create,
    resolve_capabilities,
)
from nodebyte.models.groups import Groups
from nodebyte.models.oauth_server import Clients
from nodebyte.models.sandbox_usage import SandboxSettingsTable
from nodebyte.models.users import UserModel
from sqlalchemy.ext.asyncio import AsyncSession

CAPS_KEY = 'mcp.capabilities'


async def assert_oauth_capability(db: AsyncSession, user: UserModel) -> Capabilities:
    payload = await SandboxSettingsTable.get(db, CAPS_KEY) or {}
    base = Capabilities.from_dict(payload.get('default'))
    try:
        memberships = await Groups.get_groups_by_member_id(user.id, db=db)
        group_ids = [group.id for group in memberships or []]
    except Exception:
        group_ids = []
    effective = resolve_capabilities(
        base, payload.get('groups') or {}, group_ids, (payload.get('users') or {}).get(user.id)
    )
    owned = await Clients.list_for(db, user.id)
    try:
        assert_can_create(effective, 'oauth_client', len(owned))
    except CapabilityDenied as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    return effective
