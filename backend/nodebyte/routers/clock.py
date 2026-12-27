"""时间接口：AI 与前端都从这里取"现在"。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from nodebyte.models.sandbox_usage import SandboxSettingsTable
from nodebyte.runtime.clock import ClockError, TimeSettings, describe
from nodebyte.utils.auth import get_admin_user, get_verified_user
from nodebyte.utils.session import get_async_session
from open_webui.models.users import UserModel
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()

CLOCK_KEY = 'system.clock'


async def load_settings(db: AsyncSession) -> TimeSettings:
    payload = await SandboxSettingsTable.get(db, CLOCK_KEY)
    try:
        return TimeSettings.from_dict(payload)
    except ClockError:
        # 配置写坏时退回默认时区，而不是让所有取时间的接口挂掉
        return TimeSettings()


@router.get('/')
async def get_time(
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    """当前时间。登录用户与 AI 都可用，返回里带一句可直接塞进提示词的话。"""

    return describe(await load_settings(db))


@router.get('/settings')
async def get_settings(
    user: UserModel = Depends(get_verified_user),
    db: AsyncSession = Depends(get_async_session),
):
    settings = await load_settings(db)
    return settings.as_dict()


@router.put('/settings')
async def put_settings(
    payload: dict,
    user: UserModel = Depends(get_admin_user),
    db: AsyncSession = Depends(get_async_session),
):
    """管理员改时区与显示格式。默认北京时间。"""

    try:
        settings = TimeSettings.from_dict(payload)
    except ClockError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    await SandboxSettingsTable.put(db, settings.as_dict(), CLOCK_KEY)
    return {**settings.as_dict(), 'sample': describe(settings)}
