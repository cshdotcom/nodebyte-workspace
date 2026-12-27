"""OAuth2 客户端、授权码、访问令牌的持久化。"""

from __future__ import annotations

import time
from typing import Optional

from nodebyte.internal.db import Base
from pydantic import BaseModel, ConfigDict
from sqlalchemy import JSON, BigInteger, Boolean, Column, Text, select
from sqlalchemy.ext.asyncio import AsyncSession


class OAuthClient(Base):
    __tablename__ = 'oauth_client'

    id = Column(Text, primary_key=True, unique=True)
    name = Column(Text, nullable=False)
    secret_hash = Column(Text, nullable=True)  # 公共客户端为空
    redirect_uris = Column(JSON, nullable=False, default=list)
    scopes = Column(Text, nullable=False, default='openid profile')
    owner_id = Column(Text, nullable=False)
    public = Column(Boolean, nullable=False, default=True)
    enabled = Column(Boolean, nullable=False, default=True)
    created_at = Column(BigInteger, nullable=False)


class OAuthAuthCode(Base):
    __tablename__ = 'oauth_auth_code'

    code_hash = Column(Text, primary_key=True, unique=True)
    client_id = Column(Text, nullable=False)
    user_id = Column(Text, nullable=False)
    redirect_uri = Column(Text, nullable=False)
    scopes = Column(Text, nullable=False)
    code_challenge = Column(Text, nullable=True)
    code_challenge_method = Column(Text, nullable=True)
    expires_at = Column(BigInteger, nullable=False)
    used = Column(Boolean, nullable=False, default=False)
    created_at = Column(BigInteger, nullable=False)


class OAuthAccessToken(Base):
    __tablename__ = 'oauth_access_token'

    token_hash = Column(Text, primary_key=True, unique=True)
    refresh_hash = Column(Text, nullable=True)
    client_id = Column(Text, nullable=False)
    user_id = Column(Text, nullable=False)
    scopes = Column(Text, nullable=False)
    expires_at = Column(BigInteger, nullable=False)
    created_at = Column(BigInteger, nullable=False)


class ClientModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    redirect_uris: list
    scopes: str
    owner_id: str
    public: bool
    enabled: bool
    created_at: int


class ClientsTable:
    async def create(
        self,
        db: AsyncSession,
        *,
        client_id: str,
        name: str,
        redirect_uris: list[str],
        scopes: str,
        owner_id: str,
        public: bool = True,
        secret_hash: Optional[str] = None,
    ) -> ClientModel:
        row = OAuthClient(
            id=client_id,
            name=name,
            secret_hash=secret_hash,
            redirect_uris=redirect_uris,
            scopes=scopes,
            owner_id=owner_id,
            public=public,
            enabled=True,
            created_at=int(time.time()),
        )
        db.add(row)
        await db.commit()
        await db.refresh(row)
        return ClientModel.model_validate(row)

    async def get(self, db: AsyncSession, client_id: str) -> Optional[ClientModel]:
        row = await db.get(OAuthClient, client_id)
        return ClientModel.model_validate(row) if row else None

    async def list_all(self, db: AsyncSession) -> list[ClientModel]:
        rows = (await db.execute(select(OAuthClient))).scalars().all()
        return [ClientModel.model_validate(row) for row in rows]

    async def list_for(self, db: AsyncSession, owner_id: str) -> list[ClientModel]:
        rows = (
            await db.execute(select(OAuthClient).where(OAuthClient.owner_id == owner_id))
        ).scalars().all()
        return [ClientModel.model_validate(row) for row in rows]

    async def delete(self, db: AsyncSession, client_id: str) -> None:
        row = await db.get(OAuthClient, client_id)
        if row is not None:
            await db.delete(row)
            await db.commit()

    async def secret_hash(self, db: AsyncSession, client_id: str) -> Optional[str]:
        row = await db.get(OAuthClient, client_id)
        return row.secret_hash if row else None

    async def set_enabled(self, db: AsyncSession, client_id: str, enabled: bool) -> None:
        row = await db.get(OAuthClient, client_id)
        if row is not None:
            row.enabled = enabled
            await db.commit()


class AuthCodesTable:
    async def create(
        self,
        db: AsyncSession,
        *,
        code_hash: str,
        client_id: str,
        user_id: str,
        redirect_uri: str,
        scopes: str,
        expires_at: int,
        code_challenge: str = '',
        code_challenge_method: str = '',
    ) -> None:
        db.add(
            OAuthAuthCode(
                code_hash=code_hash,
                client_id=client_id,
                user_id=user_id,
                redirect_uri=redirect_uri,
                scopes=scopes,
                code_challenge=code_challenge or None,
                code_challenge_method=code_challenge_method or None,
                expires_at=expires_at,
                used=False,
                created_at=int(time.time()),
            )
        )
        await db.commit()

    async def consume(self, db: AsyncSession, code_hash: str) -> Optional[OAuthAuthCode]:
        """取出并标记已用。已用过的第二次调用返回 None（防重放）。"""

        row = await db.get(OAuthAuthCode, code_hash)
        if row is None or row.used:
            return None
        row.used = True
        await db.commit()
        await db.refresh(row)
        return row


class TokensTable:
    async def create(
        self,
        db: AsyncSession,
        *,
        token_hash: str,
        client_id: str,
        user_id: str,
        scopes: str,
        expires_at: int,
        refresh_hash: str = '',
    ) -> None:
        db.add(
            OAuthAccessToken(
                token_hash=token_hash,
                refresh_hash=refresh_hash or None,
                client_id=client_id,
                user_id=user_id,
                scopes=scopes,
                expires_at=expires_at,
                created_at=int(time.time()),
            )
        )
        await db.commit()

    async def get(self, db: AsyncSession, token_hash: str) -> Optional[OAuthAccessToken]:
        return await db.get(OAuthAccessToken, token_hash)

    async def by_refresh(self, db: AsyncSession, refresh_hash: str) -> Optional[OAuthAccessToken]:
        rows = (
            await db.execute(
                select(OAuthAccessToken).where(OAuthAccessToken.refresh_hash == refresh_hash)
            )
        ).scalars().all()
        return rows[0] if rows else None

    async def revoke(self, db: AsyncSession, token_hash: str) -> None:
        row = await db.get(OAuthAccessToken, token_hash)
        if row is not None:
            await db.delete(row)
            await db.commit()


Clients = ClientsTable()
AuthCodes = AuthCodesTable()
Tokens = TokensTable()
