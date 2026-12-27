"""add share_link table

Revision ID: e2a3b4c5d6f7
Revises: d1f2a3b4c5d6
Create Date: 2026-12-27 16:45:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from nodebyte.migrations.util import get_existing_tables

revision: str = 'e2a3b4c5d6f7'
down_revision: Union[str, None] = 'd1f2a3b4c5d6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    if 'share_link' in set(get_existing_tables()):
        return
    op.create_table(
        'share_link',
        sa.Column('id', sa.Text(), nullable=False, primary_key=True),
        sa.Column('token_hash', sa.Text(), nullable=False, unique=True),
        sa.Column('owner_id', sa.Text(), nullable=False),
        sa.Column('kind', sa.Text(), nullable=False),
        sa.Column('target_id', sa.Text(), nullable=False),
        sa.Column('policy', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.BigInteger(), nullable=False),
        sa.Column('expires_at', sa.BigInteger(), nullable=False),
        sa.Column('revoked', sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    if 'share_link' in set(get_existing_tables()):
        op.drop_table('share_link')
