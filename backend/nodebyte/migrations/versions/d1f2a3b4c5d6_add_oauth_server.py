"""add oauth2 authorization server tables

Revision ID: d1f2a3b4c5d6
Revises: c8e0a2b4d6f8
Create Date: 2026-12-27 16:20:00.000000

三张表：客户端、授权码（只存哈希、一次性）、访问令牌（只存哈希）。
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from nodebyte.migrations.util import get_existing_tables

revision: str = 'd1f2a3b4c5d6'
down_revision: Union[str, None] = 'c8e0a2b4d6f8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    existing = set(get_existing_tables())

    if 'oauth_client' not in existing:
        op.create_table(
            'oauth_client',
            sa.Column('id', sa.Text(), nullable=False, primary_key=True),
            sa.Column('name', sa.Text(), nullable=False),
            sa.Column('secret_hash', sa.Text(), nullable=True),
            sa.Column('redirect_uris', sa.JSON(), nullable=False),
            sa.Column('scopes', sa.Text(), nullable=False, server_default='openid profile'),
            sa.Column('owner_id', sa.Text(), nullable=False),
            sa.Column('public', sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column('enabled', sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column('created_at', sa.BigInteger(), nullable=False),
        )

    if 'oauth_auth_code' not in existing:
        op.create_table(
            'oauth_auth_code',
            sa.Column('code_hash', sa.Text(), nullable=False, primary_key=True),
            sa.Column('client_id', sa.Text(), nullable=False),
            sa.Column('user_id', sa.Text(), nullable=False),
            sa.Column('redirect_uri', sa.Text(), nullable=False),
            sa.Column('scopes', sa.Text(), nullable=False),
            sa.Column('code_challenge', sa.Text(), nullable=True),
            sa.Column('code_challenge_method', sa.Text(), nullable=True),
            sa.Column('expires_at', sa.BigInteger(), nullable=False),
            sa.Column('used', sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column('created_at', sa.BigInteger(), nullable=False),
        )

    if 'oauth_access_token' not in existing:
        op.create_table(
            'oauth_access_token',
            sa.Column('token_hash', sa.Text(), nullable=False, primary_key=True),
            sa.Column('refresh_hash', sa.Text(), nullable=True),
            sa.Column('client_id', sa.Text(), nullable=False),
            sa.Column('user_id', sa.Text(), nullable=False),
            sa.Column('scopes', sa.Text(), nullable=False),
            sa.Column('expires_at', sa.BigInteger(), nullable=False),
            sa.Column('created_at', sa.BigInteger(), nullable=False),
        )


def downgrade() -> None:
    existing = set(get_existing_tables())
    for table in ('oauth_access_token', 'oauth_auth_code', 'oauth_client'):
        if table in existing:
            op.drop_table(table)
