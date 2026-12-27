"""add external knowledge binding tables

Revision ID: e5a7c9d1b324
Revises: a8c3e5f2d917
Create Date: 2026-12-27 12:00:00.000000

新增"外部知识库（绑定外部系统的一段子树）"所需的两张表。
原生上传式知识库（knowledge / knowledge_file / knowledge_directory）完全不动，
两类知识库并列存在，互不影响。
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from nodebyte.migrations.util import get_existing_tables

revision: str = 'e5a7c9d1b324'
down_revision: Union[str, None] = 'a8c3e5f2d917'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    existing = set(get_existing_tables())

    if 'external_knowledge' not in existing:
        op.create_table(
            'external_knowledge',
            sa.Column('id', sa.Text(), nullable=False, primary_key=True),
            sa.Column('name', sa.Text(), nullable=False),
            sa.Column('description', sa.Text(), nullable=True),
            sa.Column('provider', sa.Text(), nullable=False, server_default='trilium'),
            sa.Column('endpoint', sa.Text(), nullable=True),
            sa.Column('credential', sa.Text(), nullable=True),
            sa.Column('root_ref', sa.Text(), nullable=False),
            sa.Column('recursive', sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column('include_labels', sa.JSON(), nullable=True),
            sa.Column('exclude_labels', sa.JSON(), nullable=True),
            sa.Column('created_by', sa.Text(), nullable=False),
            sa.Column('created_at', sa.BigInteger(), nullable=False),
            sa.Column('updated_at', sa.BigInteger(), nullable=False),
            sa.Column('item_count', sa.BigInteger(), nullable=False, server_default='0'),
            sa.Column('synced_at', sa.BigInteger(), nullable=True),
        )
        op.create_index(
            'ix_external_knowledge_root_ref', 'external_knowledge', ['root_ref']
        )

    if 'external_grant' not in existing:
        op.create_table(
            'external_grant',
            sa.Column('id', sa.Text(), nullable=False, primary_key=True),
            sa.Column(
                'knowledge_id',
                sa.Text(),
                sa.ForeignKey('external_knowledge.id', ondelete='CASCADE'),
                nullable=False,
            ),
            sa.Column('principal_type', sa.Text(), nullable=False),
            sa.Column('principal_id', sa.Text(), nullable=True),
            sa.Column('permission', sa.Text(), nullable=False),
            sa.Column('created_at', sa.BigInteger(), nullable=False),
            sa.UniqueConstraint(
                'knowledge_id',
                'principal_type',
                'principal_id',
                'permission',
                name='uq_external_grant_target',
            ),
        )


def downgrade() -> None:
    existing = set(get_existing_tables())
    if 'external_grant' in existing:
        op.drop_table('external_grant')
    if 'external_knowledge' in existing:
        op.drop_index('ix_external_knowledge_root_ref', table_name='external_knowledge')
        op.drop_table('external_knowledge')
