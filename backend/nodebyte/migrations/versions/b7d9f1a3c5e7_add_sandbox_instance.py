"""add sandbox instance table

Revision ID: b7d9f1a3c5e7
Revises: f6b8d0e2c435
Create Date: 2026-12-27 14:20:00.000000

沙箱实例记录：谁、哪个对话、哪个容器、哪个卷、哪个域名、什么状态。
容器本身可 inspect，但"归属关系"只有应用侧知道，必须落库。
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from nodebyte.migrations.util import get_existing_tables

revision: str = 'b7d9f1a3c5e7'
down_revision: Union[str, None] = 'f6b8d0e2c435'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    existing = set(get_existing_tables())
    if 'sandbox_instance' in existing:
        return

    op.create_table(
        'sandbox_instance',
        sa.Column('id', sa.Text(), nullable=False, primary_key=True),
        sa.Column('owner_id', sa.Text(), nullable=False),
        sa.Column('conversation_id', sa.Text(), nullable=True),
        sa.Column('kind', sa.Text(), nullable=False, server_default='workspace'),
        sa.Column('image', sa.Text(), nullable=False),
        sa.Column('container_id', sa.Text(), nullable=True),
        sa.Column('container_name', sa.Text(), nullable=False),
        sa.Column('volume_name', sa.Text(), nullable=False),
        sa.Column('hostname', sa.Text(), nullable=True),
        sa.Column('state', sa.Text(), nullable=False, server_default='creating'),
        sa.Column('created_at', sa.BigInteger(), nullable=False),
        sa.Column('last_active_at', sa.BigInteger(), nullable=False),
        sa.Column('stopped_at', sa.BigInteger(), nullable=True),
        sa.Column('meta', sa.JSON(), nullable=True),
    )
    op.create_index('ix_sandbox_owner_conv', 'sandbox_instance', ['owner_id', 'conversation_id'])
    op.create_index('ix_sandbox_state', 'sandbox_instance', ['state'])


def downgrade() -> None:
    existing = set(get_existing_tables())
    if 'sandbox_instance' not in existing:
        return
    op.drop_index('ix_sandbox_state', table_name='sandbox_instance')
    op.drop_index('ix_sandbox_owner_conv', table_name='sandbox_instance')
    op.drop_table('sandbox_instance')
