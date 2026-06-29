"""add_policy_snapshots

Revision ID: 5e9f78ef211d
Revises: 4f8d68ef211d
Create Date: 2026-06-25 13:30:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = '5e9f78ef211d'
down_revision: Union[str, Sequence[str], None] = '4f8d68ef211d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    # 1. Add agent_id column to policy_rules table
    op.add_column('policy_rules', sa.Column('agent_id', sa.String(), nullable=True))
    op.create_index(op.f('ix_policy_rules_agent_id'), 'policy_rules', ['agent_id'], unique=False)
    
    # 2. Add agent_id column to conversations table
    op.add_column('conversations', sa.Column('agent_id', sa.String(), nullable=True))
    op.create_index(op.f('ix_conversations_agent_id'), 'conversations', ['agent_id'], unique=False)
    
    # 3. Create policy_snapshots table
    op.create_table(
        'policy_snapshots',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('timestamp', sa.TIMESTAMP(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('description', sa.String(), nullable=True),
        sa.Column('rules_json', sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_policy_snapshots_id'), 'policy_snapshots', ['id'], unique=False)

def downgrade() -> None:
    # 1. Drop index and table policy_snapshots
    op.drop_index(op.f('ix_policy_snapshots_id'), table_name='policy_snapshots')
    op.drop_table('policy_snapshots')
    
    # 2. Drop column agent_id from conversations table
    op.drop_index(op.f('ix_conversations_agent_id'), table_name='conversations')
    op.drop_column('conversations', 'agent_id')
    
    # 3. Drop column agent_id from policy_rules table
    op.drop_index(op.f('ix_policy_rules_agent_id'), table_name='policy_rules')
    op.drop_column('policy_rules', 'agent_id')
