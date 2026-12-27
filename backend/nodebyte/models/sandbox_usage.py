"""发布配额相关的持久化：管理员策略、按天流量、站点计数。

流量按"用户 + 日期"累计，一天一行；跨天自然归零，不需要定时任务清理。
策略存一行 JSON，读的时候套默认值，缺字段不会把旧配置读坏。
"""

from __future__ import annotations

import json
import time
from typing import Optional

from nodebyte.internal.db import Base
from pydantic import BaseModel, ConfigDict
from sqlalchemy import JSON, BigInteger, Column, Index, Text, select, update
from sqlalchemy.ext.asyncio import AsyncSession


class SandboxSetting(Base):
    __tablename__ = 'sandbox_setting'

    key = Column(Text, primary_key=True, unique=True)
    value = Column(JSON, nullable=True)
    updated_at = Column(BigInteger, nullable=False)


class SandboxTraffic(Base):
    __tablename__ = 'sandbox_traffic'

    id = Column(Text, primary_key=True, unique=True)
    owner_id = Column(Text, nullable=False)
    day = Column(Text, nullable=False)  # YYYY-MM-DD
    uploaded = Column(BigInteger, nullable=False, default=0)
    downloaded = Column(BigInteger, nullable=False, default=0)
    updated_at = Column(BigInteger, nullable=False)

    __table_args__ = (Index('ix_sandbox_traffic_owner_day', 'owner_id', 'day'),)


class TrafficModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    owner_id: str
    day: str
    uploaded: int
    downloaded: int


def today() -> str:
    return time.strftime('%Y-%m-%d', time.gmtime())


class SandboxSettings:
    """单行 JSON 配置的读写。"""

    POLICY_KEY = 'sandbox.publish_policy'

    async def get(self, db: AsyncSession, key: str = POLICY_KEY) -> Optional[dict]:
        row = await db.get(SandboxSetting, key)
        if row is None or row.value is None:
            return None
        value = row.value
        # 兼容历史数据里存成字符串的情况
        if isinstance(value, str):
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                return None
        return value

    async def put(self, db: AsyncSession, value: dict, key: str = POLICY_KEY) -> dict:
        row = await db.get(SandboxSetting, key)
        if row is None:
            row = SandboxSetting(key=key, value=value, updated_at=int(time.time()))
            db.add(row)
        else:
            row.value = value
            row.updated_at = int(time.time())
        await db.commit()
        return value


class SandboxTraffics:
    async def add(
        self, db: AsyncSession, owner_id: str, uploaded: int = 0, downloaded: int = 0
    ) -> TrafficModel:
        day = today()
        result = await db.execute(
            select(SandboxTraffic).where(
                SandboxTraffic.owner_id == owner_id, SandboxTraffic.day == day
            )
        )
        row = result.scalars().first()
        if row is None:
            row = SandboxTraffic(
                id=f'{owner_id}:{day}',
                owner_id=owner_id,
                day=day,
                uploaded=max(0, uploaded),
                downloaded=max(0, downloaded),
                updated_at=int(time.time()),
            )
            db.add(row)
        else:
            row.uploaded += max(0, uploaded)
            row.downloaded += max(0, downloaded)
            row.updated_at = int(time.time())
        await db.commit()
        await db.refresh(row)
        return TrafficModel.model_validate(row)

    async def get(self, db: AsyncSession, owner_id: str, day: str = '') -> TrafficModel:
        target = day or today()
        result = await db.execute(
            select(SandboxTraffic).where(
                SandboxTraffic.owner_id == owner_id, SandboxTraffic.day == target
            )
        )
        row = result.scalars().first()
        if row is None:
            return TrafficModel(owner_id=owner_id, day=target, uploaded=0, downloaded=0)
        return TrafficModel.model_validate(row)

    async def reset(self, db: AsyncSession, owner_id: str, day: str = '') -> None:
        target = day or today()
        await db.execute(
            update(SandboxTraffic)
            .where(SandboxTraffic.owner_id == owner_id, SandboxTraffic.day == target)
            .values(uploaded=0, downloaded=0, updated_at=int(time.time()))
        )
        await db.commit()


SandboxSettingsTable = SandboxSettings()
SandboxTrafficsTable = SandboxTraffics()
