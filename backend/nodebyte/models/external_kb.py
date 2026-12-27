"""外部知识库绑定与授权的持久化。

知识库不是文件副本，而是一条**指向外部系统某段子树的绑定**：
这里只存 provider、endpoint、根节点、范围开关和授权，正文永远以外部系统为准，
避免两处数据漂移。

凭据只存"名字"（credential），真实 token 从环境变量读，备份数据库不会带走密钥。
"""

from __future__ import annotations

import time
import uuid
from typing import Optional

from nodebyte.internal.db import Base
from pydantic import BaseModel, ConfigDict
from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    Column,
    ForeignKey,
    Index,
    Text,
    UniqueConstraint,
    delete,
    select,
)
from sqlalchemy.ext.asyncio import AsyncSession


class ExternalKnowledge(Base):
    __tablename__ = 'external_knowledge'

    id = Column(Text, primary_key=True, unique=True)
    name = Column(Text, nullable=False)
    description = Column(Text, nullable=True)

    # 后端类型与连接信息（token 不放这里）
    provider = Column(Text, nullable=False, default='trilium')
    endpoint = Column(Text, nullable=True)
    credential = Column(Text, nullable=True)

    # 绑定的根节点与范围
    root_ref = Column(Text, nullable=False)
    recursive = Column(Boolean, nullable=False, default=True)
    include_labels = Column(JSON, nullable=False, default=list)
    exclude_labels = Column(JSON, nullable=False, default=list)

    created_by = Column(Text, nullable=False)
    created_at = Column(BigInteger, nullable=False)
    updated_at = Column(BigInteger, nullable=False)

    item_count = Column(BigInteger, nullable=False, default=0)
    synced_at = Column(BigInteger, nullable=True)

    __table_args__ = (Index('ix_external_knowledge_root_ref', 'root_ref'),)


class ExternalGrant(Base):
    __tablename__ = 'external_grant'

    id = Column(Text, primary_key=True, unique=True)
    knowledge_id = Column(
        Text, ForeignKey('external_knowledge.id', ondelete='CASCADE'), nullable=False
    )

    principal_type = Column(Text, nullable=False)  # user | group | anyone
    principal_id = Column(Text, nullable=True)  # anyone 时为空
    permission = Column(Text, nullable=False)  # read | write | ai_read | admin

    created_at = Column(BigInteger, nullable=False)

    __table_args__ = (
        UniqueConstraint(
            'knowledge_id', 'principal_type', 'principal_id', 'permission',
            name='uq_external_grant_target',
        ),
    )


class ExternalGrantModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    knowledge_id: str
    principal_type: str
    principal_id: Optional[str] = None
    permission: str
    created_at: int


class ExternalKnowledgeModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: Optional[str] = None
    provider: str
    endpoint: Optional[str] = None
    credential: Optional[str] = None
    root_ref: str
    recursive: bool
    include_labels: list[str] = []
    exclude_labels: list[str] = []
    created_by: str
    created_at: int
    updated_at: int
    item_count: int
    synced_at: Optional[int] = None


class ExternalKnowledges:
    """绑定表的所有写操作都收在这里，router 不直接拼 SQL。"""

    async def create(
        self,
        db: AsyncSession,
        *,
        name: str,
        root_ref: str,
        created_by: str,
        provider: str = 'trilium',
        endpoint: str | None = None,
        credential: str | None = None,
        description: str | None = None,
        recursive: bool = True,
        include_labels: list[str] | None = None,
        exclude_labels: list[str] | None = None,
    ) -> ExternalKnowledgeModel:
        now = int(time.time())
        row = ExternalKnowledge(
            id=str(uuid.uuid4()),
            name=name,
            description=description,
            provider=provider,
            endpoint=endpoint,
            credential=credential,
            root_ref=root_ref,
            recursive=recursive,
            include_labels=include_labels or [],
            exclude_labels=exclude_labels or [],
            created_by=created_by,
            created_at=now,
            updated_at=now,
            item_count=0,
        )
        db.add(row)
        await db.commit()
        await db.refresh(row)
        return ExternalKnowledgeModel.model_validate(row)

    async def get(self, db: AsyncSession, knowledge_id: str) -> ExternalKnowledgeModel | None:
        result = await db.execute(
            select(ExternalKnowledge).where(ExternalKnowledge.id == knowledge_id)
        )
        row = result.scalars().first()
        return ExternalKnowledgeModel.model_validate(row) if row else None

    async def list_all(self, db: AsyncSession) -> list[ExternalKnowledgeModel]:
        result = await db.execute(select(ExternalKnowledge).order_by(ExternalKnowledge.created_at))
        return [ExternalKnowledgeModel.model_validate(row) for row in result.scalars().all()]

    async def update_meta(
        self,
        db: AsyncSession,
        knowledge_id: str,
        *,
        item_count: int | None = None,
        name: str | None = None,
        description: str | None = None,
        recursive: bool | None = None,
    ) -> None:
        row = await db.get(ExternalKnowledge, knowledge_id)
        if row is None:
            return
        if item_count is not None:
            row.item_count = item_count
            row.synced_at = int(time.time())
        if name is not None:
            row.name = name
        if description is not None:
            row.description = description
        if recursive is not None:
            row.recursive = recursive
        row.updated_at = int(time.time())
        await db.commit()

    async def delete(self, db: AsyncSession, knowledge_id: str) -> None:
        await db.execute(delete(ExternalKnowledge).where(ExternalKnowledge.id == knowledge_id))
        await db.commit()

    # -- 授权 ---------------------------------------------------------

    async def add_grant(
        self,
        db: AsyncSession,
        *,
        knowledge_id: str,
        principal_type: str,
        principal_id: str | None,
        permission: str,
    ) -> ExternalGrantModel:
        # 幂等：同目标同权限重复授予直接返回已有记录
        existing = await db.execute(
            select(ExternalGrant).where(
                ExternalGrant.knowledge_id == knowledge_id,
                ExternalGrant.principal_type == principal_type,
                ExternalGrant.principal_id == principal_id,
                ExternalGrant.permission == permission,
            )
        )
        row = existing.scalars().first()
        if row is None:
            row = ExternalGrant(
                id=str(uuid.uuid4()),
                knowledge_id=knowledge_id,
                principal_type=principal_type,
                principal_id=principal_id,
                permission=permission,
                created_at=int(time.time()),
            )
            db.add(row)
            await db.commit()
            await db.refresh(row)
        return ExternalGrantModel.model_validate(row)

    async def list_grants(self, db: AsyncSession, knowledge_id: str) -> list[ExternalGrantModel]:
        result = await db.execute(
            select(ExternalGrant)
            .where(ExternalGrant.knowledge_id == knowledge_id)
            .order_by(ExternalGrant.created_at)
        )
        return [ExternalGrantModel.model_validate(row) for row in result.scalars().all()]

    async def list_grants_for(
        self, db: AsyncSession, knowledge_ids: list[str]
    ) -> list[ExternalGrantModel]:
        if not knowledge_ids:
            return []
        result = await db.execute(
            select(ExternalGrant).where(ExternalGrant.knowledge_id.in_(knowledge_ids))
        )
        return [ExternalGrantModel.model_validate(row) for row in result.scalars().all()]

    async def remove_grant(self, db: AsyncSession, knowledge_id: str, grant_id: str) -> bool:
        result = await db.execute(
            delete(ExternalGrant).where(
                ExternalGrant.knowledge_id == knowledge_id,
                ExternalGrant.id == grant_id,
            )
        )
        await db.commit()
        return bool(result.rowcount)


ExternalKnowledgesTable = ExternalKnowledges()
