"""add drive tables

Revision ID: f6b8d0e2c435
Revises: e5a7c9d1b324
Create Date: 2026-12-27 13:10:00.000000

云盘：目录树（drive_node）与共享授权（drive_share）。
与既有 file 表无关——file 是对话附件，drive 是用户的文件空间。
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from nodebyte.migrations.util import get_existing_tables

revision: str = 'f6b8d0e2c435'
down_revision: Union[str, None] = 'e5a7c9d1b324'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    existing = set(get_existing_tables())

    if 'drive_node' not in existing:
        op.create_table(
            'drive_node',
            sa.Column('id', sa.Text(), nullable=False, primary_key=True),
            sa.Column('owner_id', sa.Text(), nullable=False),
            sa.Column(
                'parent_id',
                sa.Text(),
                sa.ForeignKey('drive_node.id', ondelete='CASCADE'),
                nullable=True,
            ),
            sa.Column('kind', sa.Text(), nullable=False, server_default='file'),
            sa.Column('name', sa.Text(), nullable=False),
            sa.Column('path', sa.Text(), nullable=True),
            sa.Column('size', sa.BigInteger(), nullable=False, server_default='0'),
            sa.Column('mime', sa.Text(), nullable=True),
            sa.Column('digest', sa.Text(), nullable=True),
            sa.Column('created_at', sa.BigInteger(), nullable=False),
            sa.Column('updated_at', sa.BigInteger(), nullable=False),
            sa.Column('deleted_at', sa.BigInteger(), nullable=True),
            sa.UniqueConstraint(
                'owner_id', 'parent_id', 'name', name='uq_drive_node_sibling_name'
            ),
        )
        op.create_index('ix_drive_node_owner_id', 'drive_node', ['owner_id'])
        op.create_index('ix_drive_node_owner_parent', 'drive_node', ['owner_id', 'parent_id'])

    if 'drive_share' not in existing:
        op.create_table(
            'drive_share',
            sa.Column('id', sa.Text(), nullable=False, primary_key=True),
            sa.Column(
                'node_id',
                sa.Text(),
                sa.ForeignKey('drive_node.id', ondelete='CASCADE'),
                nullable=False,
            ),
            sa.Column('owner_id', sa.Text(), nullable=False),
            sa.Column('principal_type', sa.Text(), nullable=False),
            sa.Column('principal_id', sa.Text(), nullable=True),
            sa.Column('permission', sa.Text(), nullable=False),
            sa.Column('expires_at', sa.BigInteger(), nullable=True),
            sa.Column('created_at', sa.BigInteger(), nullable=False),
            sa.UniqueConstraint(
                'node_id',
                'principal_type',
                'principal_id',
                'permission',
                name='uq_drive_share_target',
            ),
        )
        op.create_index('ix_drive_share_node_id', 'drive_share', ['node_id'])


def downgrade() -> None:
    existing = set(get_existing_tables())
    if 'drive_share' in existing:
        op.drop_index('ix_drive_share_node_id', table_name='drive_share')
        op.drop_table('drive_share')
    if 'drive_node' in existing:
        op.drop_index('ix_drive_node_owner_parent', table_name='drive_node')
        op.drop_index('ix_drive_node_owner_id', table_name='drive_node')
        op.drop_table('drive_node')
