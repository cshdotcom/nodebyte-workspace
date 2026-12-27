"""沙箱实例记录：把"哪个对话对应哪个容器"落库。

容器本身是事实来源（能 inspect 出来），但**归属关系**（谁、哪个对话、
用哪个镜像、域名是什么）只有我们有，必须自己存；否则重启后无法把
一堆容器还原成用户视角的沙箱。
"""

from __future__ import annotations

import time
import uuid
from typing import Optional

from nodebyte.internal.db import Base
from pydantic import BaseModel, ConfigDict
from sqlalchemy import JSON, BigInteger, Column, Index, Text, delete, select
from sqlalchemy.ext.asyncio import AsyncSession


class SandboxInstance(Base):
    __tablename__ = 'sandbox_instance'

    id = Column(Text, primary_key=True, unique=True)
    owner_id = Column(Text, nullable=False)
    conversation_id = Column(Text, nullable=True)

    kind = Column(Text, nullable=False, default='workspace')  # workspace | phone
    image = Column(Text, nullable=False)
    container_id = Column(Text, nullable=True)
    container_name = Column(Text, nullable=False)
    volume_name = Column(Text, nullable=False)
    hostname = Column(Text, nullable=True)

    state = Column(Text, nullable=False, default='creating')
    created_at = Column(BigInteger, nullable=False)
    last_active_at = Column(BigInteger, nullable=False)
    stopped_at = Column(BigInteger, nullable=True)

    meta = Column(JSON, nullable=True)

    __table_args__ = (
        Index('ix_sandbox_owner_conv', 'owner_id', 'conversation_id'),
        Index('ix_sandbox_state', 'state'),
    )


class SandboxModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    owner_id: str
    conversation_id: Optional[str] = None
    kind: str
    image: str
    container_id: Optional[str] = None
    container_name: str
    volume_name: str
    hostname: Optional[str] = None
    state: str
    created_at: int
    last_active_at: int
    stopped_at: Optional[int] = None
    meta: Optional[dict] = None


class Sandboxes:
    async def create(
        self,
        db: AsyncSession,
        *,
        owner_id: str,
        conversation_id: str | None,
        kind: str,
        image: str,
        container_name: str,
        volume_name: str,
        hostname: str | None = None,
        state: str = 'creating',
        meta: dict | None = None,
    ) -> SandboxModel:
        now = int(time.time())
        row = SandboxInstance(
            id=str(uuid.uuid4()),
            owner_id=owner_id,
            conversation_id=conversation_id,
            kind=kind,
            image=image,
            container_name=container_name,
            volume_name=volume_name,
            hostname=hostname,
            state=state,
            created_at=now,
            last_active_at=now,
            meta=meta or {},
        )
        db.add(row)
        await db.commit()
        await db.refresh(row)
        return SandboxModel.model_validate(row)

    async def get(self, db: AsyncSession, sandbox_id: str) -> SandboxModel | None:
        row = await db.get(SandboxInstance, sandbox_id)
        return SandboxModel.model_validate(row) if row else None

    async def find(
        self,
        db: AsyncSession,
        owner_id: str,
        conversation_id: str | None = None,
        kind: str = 'workspace',
    ) -> SandboxModel | None:
        condition = (
            SandboxInstance.conversation_id.is_(None)
            if conversation_id is None
            else SandboxInstance.conversation_id == conversation_id
        )
        result = await db.execute(
            select(SandboxInstance)
            .where(
                SandboxInstance.owner_id == owner_id,
                condition,
                SandboxInstance.kind == kind,
                SandboxInstance.state != 'deleted',
            )
            .order_by(SandboxInstance.created_at.desc())
        )
        row = result.scalars().first()
        return SandboxModel.model_validate(row) if row else None

    async def list_for(
        self, db: AsyncSession, owner_id: str | None = None, kind: str = ''
    ) -> list[SandboxModel]:
        statement = select(SandboxInstance).where(SandboxInstance.state != 'deleted')
        if owner_id:
            statement = statement.where(SandboxInstance.owner_id == owner_id)
        if kind:
            statement = statement.where(SandboxInstance.kind == kind)
        result = await db.execute(statement.order_by(SandboxInstance.created_at.desc()))
        return [SandboxModel.model_validate(row) for row in result.scalars().all()]

    async def update(self, db: AsyncSession, sandbox_id: str, **fields) -> SandboxModel | None:
        row = await db.get(SandboxInstance, sandbox_id)
        if row is None:
            return None
        for key, value in fields.items():
            if hasattr(row, key):
                setattr(row, key, value)
        await db.commit()
        await db.refresh(row)
        return SandboxModel.model_validate(row)

    async def touch(self, db: AsyncSession, sandbox_id: str) -> None:
        row = await db.get(SandboxInstance, sandbox_id)
        if row is None:
            return
        row.last_active_at = int(time.time())
        await db.commit()

    async def delete(self, db: AsyncSession, sandbox_id: str) -> None:
        await db.execute(delete(SandboxInstance).where(SandboxInstance.id == sandbox_id))
        await db.commit()


SandboxesTable = Sandboxes()
