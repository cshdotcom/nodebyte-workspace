"""云盘数据模型：目录树、文件、共享授权。

树用自引用 ``parent_id``，配合 ``deleted_at`` 做回收站：
删除是打时间戳，purge 才真正删存储对象——这样"恢复"不需要重传。
"""

from __future__ import annotations

import time
import uuid
from typing import Optional

from nodebyte.internal.db import Base
from pydantic import BaseModel, ConfigDict
from sqlalchemy import (
    BigInteger,
    Column,
    ForeignKey,
    Index,
    Text,
    UniqueConstraint,
    and_,
    delete,
    or_,
    select,
)
from sqlalchemy.ext.asyncio import AsyncSession


class DriveNode(Base):
    __tablename__ = 'drive_node'

    id = Column(Text, primary_key=True, unique=True)
    owner_id = Column(Text, nullable=False, index=True)
    parent_id = Column(Text, ForeignKey('drive_node.id', ondelete='CASCADE'), nullable=True)

    kind = Column(Text, nullable=False, default='file')  # folder | file
    name = Column(Text, nullable=False)

    # 文件才有：存储路径、大小、类型、摘要
    path = Column(Text, nullable=True)
    size = Column(BigInteger, nullable=False, default=0)
    mime = Column(Text, nullable=True)
    digest = Column(Text, nullable=True)

    created_at = Column(BigInteger, nullable=False)
    updated_at = Column(BigInteger, nullable=False)
    deleted_at = Column(BigInteger, nullable=True)

    __table_args__ = (
        Index('ix_drive_node_owner_parent', 'owner_id', 'parent_id'),
        UniqueConstraint('owner_id', 'parent_id', 'name', name='uq_drive_node_sibling_name'),
    )


class DriveShare(Base):
    __tablename__ = 'drive_share'

    id = Column(Text, primary_key=True, unique=True)
    node_id = Column(Text, ForeignKey('drive_node.id', ondelete='CASCADE'), nullable=False)
    owner_id = Column(Text, nullable=False)

    principal_type = Column(Text, nullable=False)  # user | group | anyone
    principal_id = Column(Text, nullable=True)
    permission = Column(Text, nullable=False)  # read | write | manage

    expires_at = Column(BigInteger, nullable=True)
    created_at = Column(BigInteger, nullable=False)

    __table_args__ = (
        UniqueConstraint(
            'node_id', 'principal_type', 'principal_id', 'permission',
            name='uq_drive_share_target',
        ),
    )


class DriveNodeModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    owner_id: str
    parent_id: Optional[str] = None
    kind: str
    name: str
    path: Optional[str] = None
    size: int = 0
    mime: Optional[str] = None
    digest: Optional[str] = None
    created_at: int
    updated_at: int
    deleted_at: Optional[int] = None


class DriveShareModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    node_id: str
    owner_id: str
    principal_type: str
    principal_id: Optional[str] = None
    permission: str
    expires_at: Optional[int] = None
    created_at: int


class DriveNodes:
    """所有树操作集中在这里，路由不直接拼 SQL。"""

    # -- 基础读写 -----------------------------------------------------

    async def create(
        self,
        db: AsyncSession,
        *,
        owner_id: str,
        name: str,
        kind: str = 'file',
        parent_id: str | None = None,
        path: str | None = None,
        size: int = 0,
        mime: str | None = None,
        digest: str | None = None,
    ) -> DriveNodeModel:
        now = int(time.time())
        row = DriveNode(
            id=str(uuid.uuid4()),
            owner_id=owner_id,
            parent_id=parent_id,
            kind=kind,
            name=name,
            path=path,
            size=size,
            mime=mime,
            digest=digest,
            created_at=now,
            updated_at=now,
        )
        db.add(row)
        await db.commit()
        await db.refresh(row)
        return DriveNodeModel.model_validate(row)

    async def get(self, db: AsyncSession, node_id: str) -> DriveNodeModel | None:
        row = await db.get(DriveNode, node_id)
        return DriveNodeModel.model_validate(row) if row else None

    async def sibling_exists(
        self, db: AsyncSession, owner_id: str, parent_id: str | None, name: str
    ) -> bool:
        condition = (
            DriveNode.parent_id.is_(None) if parent_id is None else DriveNode.parent_id == parent_id
        )
        result = await db.execute(
            select(DriveNode.id).where(
                DriveNode.owner_id == owner_id,
                condition,
                DriveNode.name == name,
                DriveNode.deleted_at.is_(None),
            )
        )
        return result.first() is not None

    # -- 树遍历 -------------------------------------------------------

    async def ancestors(self, db: AsyncSession, node_id: str, max_depth: int = 128) -> list[str]:
        """从根到该节点的 id 链（含自身），用于权限继承与环检测。"""

        chain: list[str] = [node_id]
        current = await self.get(db, node_id)
        for _ in range(max_depth):
            if current is None or not current.parent_id:
                break
            chain.append(current.parent_id)
            current = await self.get(db, current.parent_id)
        chain.reverse()
        return chain

    async def subtree_ids(self, db: AsyncSession, root_id: str, limit: int = 5000) -> list[str]:
        """BFS 收集子树 id，用于共享展开与批量删除。"""

        collected = [root_id]
        frontier = [root_id]
        while frontier and len(collected) < limit:
            result = await db.execute(
                select(DriveNode.id).where(DriveNode.parent_id.in_(frontier))
            )
            frontier = [row[0] for row in result.all()]
            collected.extend(frontier)
        return collected[:limit]

    async def children(
        self,
        db: AsyncSession,
        owner_id: str,
        parent_id: str | None,
        *,
        query: str = '',
        kind: str = '',
        min_size: int | None = None,
        max_size: int | None = None,
        after: int | None = None,
        before: int | None = None,
        sort: str = 'name',
        offset: int = 0,
        limit: int = 100,
    ) -> list[DriveNodeModel]:
        """列目录 + 搜索筛选，全部条件下推到 SQL。"""

        condition = (
            DriveNode.parent_id.is_(None) if parent_id is None else DriveNode.parent_id == parent_id
        )
        where = [DriveNode.owner_id == owner_id, condition, DriveNode.deleted_at.is_(None)]
        if query:
            where.append(DriveNode.name.ilike(f'%{query}%'))
        if kind:
            where.append(DriveNode.kind == kind)
        if min_size is not None:
            where.append(DriveNode.size >= min_size)
        if max_size is not None:
            where.append(DriveNode.size <= max_size)
        if after is not None:
            where.append(DriveNode.created_at >= after)
        if before is not None:
            where.append(DriveNode.created_at <= before)

        column = getattr(DriveNode, sort.lstrip('-'))
        ordered = column.desc() if sort.startswith('-') else column.asc()

        result = await db.execute(
            select(DriveNode).where(and_(*where)).order_by(ordered).offset(offset).limit(limit)
        )
        return [DriveNodeModel.model_validate(row) for row in result.scalars().all()]

    async def search_all(
        self,
        db: AsyncSession,
        owner_id: str,
        *,
        query: str = '',
        kind: str = '',
        min_size: int | None = None,
        max_size: int | None = None,
        in_trash: bool = False,
        limit: int = 200,
    ) -> list[DriveNodeModel]:
        """跨目录搜索（不只当前层）。"""

        where = [DriveNode.owner_id == owner_id]
        where.append(
            DriveNode.deleted_at.is_not(None) if in_trash else DriveNode.deleted_at.is_(None)
        )
        if query:
            where.append(DriveNode.name.ilike(f'%{query}%'))
        if kind:
            where.append(DriveNode.kind == kind)
        if min_size is not None:
            where.append(DriveNode.size >= min_size)
        if max_size is not None:
            where.append(DriveNode.size <= max_size)

        result = await db.execute(
            select(DriveNode).where(and_(*where)).order_by(DriveNode.updated_at.desc()).limit(limit)
        )
        return [DriveNodeModel.model_validate(row) for row in result.scalars().all()]

    # -- 变更 ---------------------------------------------------------

    async def rename(
        self, db: AsyncSession, node_id: str, name: str, parent_id: str | None = None
    ) -> None:
        row = await db.get(DriveNode, node_id)
        if row is None:
            return
        row.name = name
        if parent_id is not None:
            row.parent_id = parent_id
        row.updated_at = int(time.time())
        await db.commit()

    async def touch(self, db: AsyncSession, node_id: str) -> None:
        row = await db.get(DriveNode, node_id)
        if row is None:
            return
        row.updated_at = int(time.time())
        await db.commit()

    async def soft_delete_subtree(self, db: AsyncSession, root_id: str) -> list[str]:
        """软删除整棵子树，返回被标记的 id，供上层确认。"""

        ids = await self.subtree_ids(db, root_id)
        now = int(time.time())
        for node_id in ids:
            row = await db.get(DriveNode, node_id)
            if row is not None and row.deleted_at is None:
                row.deleted_at = now
        await db.commit()
        return ids

    async def restore_subtree(self, db: AsyncSession, root_id: str) -> list[str]:
        ids = await self.subtree_ids(db, root_id)
        for node_id in ids:
            row = await db.get(DriveNode, node_id)
            if row is not None:
                row.deleted_at = None
        await db.commit()
        return ids

    async def purge(self, db: AsyncSession, node_id: str) -> str | None:
        """真删：返回存储路径，交给上层删对象。"""

        row = await db.get(DriveNode, node_id)
        if row is None:
            return None
        path = row.path
        await db.execute(delete(DriveNode).where(DriveNode.id == node_id))
        await db.commit()
        return path

    async def move_subtree_parent(
        self, db: AsyncSession, root_id: str, new_parent_id: str | None
    ) -> None:
        row = await db.get(DriveNode, root_id)
        if row is None:
            return
        row.parent_id = new_parent_id
        row.updated_at = int(time.time())
        await db.commit()

    # -- 用量 ---------------------------------------------------------

    async def used_bytes(self, db: AsyncSession, owner_id: str) -> int:
        result = await db.execute(
            select(DriveNode.size).where(
                DriveNode.owner_id == owner_id,
                DriveNode.kind == 'file',
                DriveNode.deleted_at.is_(None),
            )
        )
        return sum(row[0] or 0 for row in result.all())

    async def stats(self, db: AsyncSession, owner_id: str) -> dict:
        nodes = await db.execute(
            select(DriveNode.kind, DriveNode.size).where(
                DriveNode.owner_id == owner_id, DriveNode.deleted_at.is_(None)
            )
        )
        folders = files = used = 0
        for kind, size in nodes.all():
            if kind == 'folder':
                folders += 1
            else:
                files += 1
                used += size or 0
        trash = await db.execute(
            select(DriveNode.id).where(
                DriveNode.owner_id == owner_id, DriveNode.deleted_at.is_not(None)
            )
        )
        return {
            'folders': folders,
            'files': files,
            'used_bytes': used,
            'trash_items': len(trash.all()),
        }


class DriveShares:
    async def create(
        self,
        db: AsyncSession,
        *,
        node_id: str,
        owner_id: str,
        principal_type: str,
        principal_id: str | None,
        permission: str,
        expires_at: int | None = None,
    ) -> DriveShareModel:
        existing = await db.execute(
            select(DriveShare).where(
                DriveShare.node_id == node_id,
                DriveShare.principal_type == principal_type,
                DriveShare.principal_id == principal_id,
                DriveShare.permission == permission,
            )
        )
        row = existing.scalars().first()
        if row is None:
            row = DriveShare(
                id=str(uuid.uuid4()),
                node_id=node_id,
                owner_id=owner_id,
                principal_type=principal_type,
                principal_id=principal_id,
                permission=permission,
                expires_at=expires_at,
                created_at=int(time.time()),
            )
            db.add(row)
            await db.commit()
            await db.refresh(row)
        return DriveShareModel.model_validate(row)

    async def list_for_node(self, db: AsyncSession, node_id: str) -> list[DriveShareModel]:
        result = await db.execute(
            select(DriveShare).where(DriveShare.node_id == node_id).order_by(DriveShare.created_at)
        )
        return [DriveShareModel.model_validate(row) for row in result.scalars().all()]

    async def list_all_for(self, db: AsyncSession, node_ids: list[str]) -> list[DriveShareModel]:
        if not node_ids:
            return []
        result = await db.execute(select(DriveShare).where(DriveShare.node_id.in_(node_ids)))
        return [DriveShareModel.model_validate(row) for row in result.scalars().all()]

    async def list_shared_with(
        self, db: AsyncSession, user_id: str, group_ids: list[str]
    ) -> list[DriveShareModel]:
        """别人共享给我的节点（含公开与组共享）。"""

        conditions = [
            and_(DriveShare.principal_type == 'user', DriveShare.principal_id == user_id),
            DriveShare.principal_type == 'anyone',
        ]
        if group_ids:
            conditions.append(
                and_(
                    DriveShare.principal_type == 'group',
                    DriveShare.principal_id.in_(group_ids),
                )
            )
        result = await db.execute(
            select(DriveShare).where(or_(*conditions)).order_by(DriveShare.created_at.desc())
        )
        now = int(time.time())
        return [
            model
            for model in (DriveShareModel.model_validate(row) for row in result.scalars().all())
            if model.expires_at is None or model.expires_at > now
        ]

    async def remove(self, db: AsyncSession, node_id: str, share_id: str) -> bool:
        result = await db.execute(
            delete(DriveShare).where(DriveShare.node_id == node_id, DriveShare.id == share_id)
        )
        await db.commit()
        return bool(result.rowcount)


DriveNodesTable = DriveNodes()
DriveSharesTable = DriveShares()
