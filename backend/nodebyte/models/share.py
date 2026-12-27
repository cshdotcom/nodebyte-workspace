"""分享链接的持久化。令牌只存哈希，撤销即失效。"""

from __future__ import annotations

import time
from typing import Optional

from nodebyte.internal.db import Base
from pydantic import BaseModel, ConfigDict
from sqlalchemy import JSON, BigInteger, Boolean, Column, Text, select
from sqlalchemy.ext.asyncio import AsyncSession


class ShareLink(Base):
    __tablename__ = 'share_link'

    id = Column(Text, primary_key=True, unique=True)
    token_hash = Column(Text, nullable=False, unique=True)
    owner_id = Column(Text, nullable=False)
    kind = Column(Text, nullable=False)  # conversation | screen
    target_id = Column(Text, nullable=False)  # chat_id 或 sandbox_id
    policy = Column(JSON, nullable=False)
    created_at = Column(BigInteger, nullable=False)
    expires_at = Column(BigInteger, nullable=False)
    revoked = Column(Boolean, nullable=False, default=False)


class ShareModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    owner_id: str
    kind: str
    target_id: str
    policy: dict
    created_at: int
    expires_at: int
    revoked: bool


class SharesTable:
    async def create(self, db: AsyncSession, **kwargs) -> ShareModel:
        row = ShareLink(**kwargs)
        db.add(row)
        await db.commit()
        await db.refresh(row)
        return ShareModel.model_validate(row)

    async def by_token(self, db: AsyncSession, token_hash: str) -> Optional[ShareModel]:
        rows = (
            await db.execute(select(ShareLink).where(ShareLink.token_hash == token_hash))
        ).scalars().all()
        return ShareModel.model_validate(rows[0]) if rows else None

    async def list_for(self, db: AsyncSession, owner_id: str) -> list[ShareModel]:
        rows = (
            await db.execute(select(ShareLink).where(ShareLink.owner_id == owner_id))
        ).scalars().all()
        return [ShareModel.model_validate(row) for row in rows]

    async def revoke(self, db: AsyncSession, share_id: str, owner_id: str) -> bool:
        row = await db.get(ShareLink, share_id)
        if row is None or row.owner_id != owner_id:
            return False
        row.revoked = True
        await db.commit()
        return True

    async def active_for_target(
        self, db: AsyncSession, target_id: str, kind: str
    ) -> list[ShareModel]:
        rows = (
            await db.execute(
                select(ShareLink).where(
                    ShareLink.target_id == target_id,
                    ShareLink.kind == kind,
                    ShareLink.revoked.is_(False),
                    ShareLink.expires_at > int(time.time()),
                )
            )
        ).scalars().all()
        return [ShareModel.model_validate(row) for row in rows]


Shares = SharesTable()
