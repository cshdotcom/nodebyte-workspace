"""AI 图形操作的 HTTP 入口。

只做三件事：列工具、执行工具、按用户维护动作闸门。
真正的注入在 :mod:`nodebyte.computer_use.driver`，权限复用具名依赖。
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from nodebyte.computer_use.driver import X11Driver
from nodebyte.computer_use.guard import ActionGuard, GuardPolicy
from nodebyte.computer_use.tools import Session
from nodebyte.utils.auth import get_admin_user, get_verified_user

log = logging.getLogger(__name__)

router = APIRouter()

# 每个用户一份闸门：动作预算与限速要跨请求累计，否则限速形同虚设
_guards: dict[str, ActionGuard] = {}


def _guard_for(user_id: str) -> ActionGuard:
    guard = _guards.get(user_id)
    if guard is None:
        guard = ActionGuard(GuardPolicy())
        _guards[user_id] = guard
    return guard


class ToolCallForm(BaseModel):
    name: str
    arguments: dict[str, Any] = {}


@router.get('/tools')
async def list_tools(user=Depends(get_verified_user)):
    """返回可用工具清单（MCP / 函数调用均可用同一份 schema）。"""

    return {'tools': Session(X11Driver()).specs()}


@router.post('/call')
async def call_tool(
    request: Request,
    form_data: ToolCallForm,
    user=Depends(get_verified_user),
):
    """执行一次图形操作。"""

    driver = X11Driver()
    if not driver.available():
        raise HTTPException(status_code=503, detail='当前环境未安装 xdotool，无法执行图形操作')

    session = Session(driver, guard=_guard_for(user.id))
    result = session.call(form_data.name, form_data.arguments)
    if not result.get('ok'):
        log.info('computer use 工具失败 user=%s tool=%s msg=%s', user.id, form_data.name, result.get('message'))
    return result


@router.post('/reset')
async def reset_guard(user=Depends(get_verified_user)):
    """重置本用户的动作预算（新一轮任务开始时调用）。"""

    _guard_for(user.id).reset()
    return {'ok': True}


@router.get('/policy')
async def get_policy(user=Depends(get_admin_user)):
    """管理员查看当前闸门策略（后续由设置页接管）。"""

    return {
        'max_actions': GuardPolicy.max_actions,
        'max_per_second': GuardPolicy.max_per_second,
        'confirm_kinds': list(GuardPolicy.confirm_kinds),
    }
