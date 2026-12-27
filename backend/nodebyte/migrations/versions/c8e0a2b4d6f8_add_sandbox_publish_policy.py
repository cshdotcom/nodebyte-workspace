"""add sandbox publish policy and traffic tables

Revision ID: c8e0a2b4d6f8
Revises: b7d9f1a3c5e7
Create Date: 2026-12-27 15:05:00.000000

* sandbox_setting：管理员发布策略（单行 JSON，含敏感词与各项配额）
* sandbox_traffic：按用户 + 日期累计的上传/下载字节，跨天自然归零
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from nodebyte.migrations.util import get_existing_tables

revision: str = 'c8e0a2b4d6f8'
down_revision: Union[str, None] = 'b7d9f1a3c5e7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    existing = set(get_existing_tables())

    if 'sandbox_setting' not in existing:
        op.create_table(
            'sandbox_setting',
            sa.Column('key', sa.Text(), nullable=False, primary_key=True),
            sa.Column('value', sa.JSON(), nullable=True),
            sa.Column('updated_at', sa.BigInteger(), nullable=False),
        )

    if 'sandbox_traffic' not in existing:
        op.create_table(
            'sandbox_traffic',
            sa.Column('id', sa.Text(), nullable=False, primary_key=True),
            sa.Column('owner_id', sa.Text(), nullable=False),
            sa.Column('day', sa.Text(), nullable=False),
            sa.Column('uploaded', sa.BigInteger(), nullable=False, server_default='0'),
            sa.Column('downloaded', sa.BigInteger(), nullable=False, server_default='0'),
            sa.Column('updated_at', sa.BigInteger(), nullable=False),
        )
        op.create_index(
            'ix_sandbox_traffic_owner_day', 'sandbox_traffic', ['owner_id', 'day']
        )


def downgrade() -> None:
    existing = set(get_existing_tables())
    if 'sandbox_traffic' in existing:
        op.drop_index('ix_sandbox_traffic_owner_day', table_name='sandbox_traffic')
        op.drop_table('sandbox_traffic')
    if 'sandbox_setting' in existing:
        op.drop_table('sandbox_setting')
