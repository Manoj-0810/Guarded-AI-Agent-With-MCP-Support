"""add_message_fields

Revision ID: 4f8d68ef211d
Revises: 0c3b56eca62a
Create Date: 2026-06-24 20:45:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '4f8d68ef211d'
down_revision: Union[str, Sequence[str], None] = '0c3b56eca62a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('messages', sa.Column('name', sa.String(), nullable=True))
    op.add_column('messages', sa.Column('function_calls', sa.JSON(), nullable=True))
    op.add_column('messages', sa.Column('is_error', sa.Boolean(), nullable=True, server_default=sa.text('false')))


def downgrade() -> None:
    op.drop_column('messages', 'is_error')
    op.drop_column('messages', 'function_calls')
    op.drop_column('messages', 'name')
