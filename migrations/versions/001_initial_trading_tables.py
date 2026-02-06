"""Initial trading tables

Revision ID: 001
Revises:
Create Date: 2024-01-01 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = '001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create agent_runs table
    op.create_table(
        'agent_runs',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('request_id', sa.String(), nullable=True),
        sa.Column('agent_name', sa.String(), nullable=False),
        sa.Column('status', sa.String(), nullable=False, server_default='started'),
        sa.Column('model', sa.String(), nullable=True),
        sa.Column('provider', sa.String(), nullable=True),
        sa.Column('prompt_tokens', sa.Integer(), nullable=True, server_default='0'),
        sa.Column('completion_tokens', sa.Integer(), nullable=True, server_default='0'),
        sa.Column('total_tokens', sa.Integer(), nullable=True, server_default='0'),
        sa.Column('latency_ms', sa.Float(), nullable=True),
        sa.Column('error_message', sa.String(), nullable=True),
        sa.Column('metadata', postgresql.JSONB(), nullable=True),
        sa.Column('created_at', sa.BigInteger(), nullable=False),
        sa.Column('updated_at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_agent_runs_request_id', 'agent_runs', ['request_id'])
    op.create_index('ix_agent_runs_agent_name', 'agent_runs', ['agent_name'])
    op.create_index('ix_agent_runs_status', 'agent_runs', ['status'])
    op.create_index('ix_agent_runs_created_at', 'agent_runs', ['created_at'])

    # Create trading_sessions table
    op.create_table(
        'trading_sessions',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('symbol', sa.String(), nullable=False),
        sa.Column('request_id', sa.String(), nullable=True),
        sa.Column('status', sa.String(), nullable=False, server_default='pending'),
        sa.Column('risk_profile', sa.String(), nullable=False, server_default='neutral'),
        sa.Column('model_provider', sa.String(), nullable=True),
        sa.Column('model_name', sa.String(), nullable=True),
        sa.Column('analyst_outputs', postgresql.JSONB(), nullable=True),
        sa.Column('researcher_output', postgresql.JSONB(), nullable=True),
        sa.Column('risk_assessment', postgresql.JSONB(), nullable=True),
        sa.Column('trading_proposal', postgresql.JSONB(), nullable=True),
        sa.Column('authorization', postgresql.JSONB(), nullable=True),
        sa.Column('execution_result', postgresql.JSONB(), nullable=True),
        sa.Column('final_signal', sa.String(), nullable=True),
        sa.Column('final_confidence', sa.Float(), nullable=True),
        sa.Column('latency_ms', sa.Float(), nullable=True),
        sa.Column('error_message', sa.String(), nullable=True),
        sa.Column('created_at', sa.BigInteger(), nullable=False),
        sa.Column('updated_at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_trading_sessions_symbol', 'trading_sessions', ['symbol'])
    op.create_index('ix_trading_sessions_request_id', 'trading_sessions', ['request_id'])
    op.create_index(
        'ix_trading_sessions_symbol_status',
        'trading_sessions',
        ['symbol', 'status', 'created_at']
    )

    # Create trading_decisions table
    op.create_table(
        'trading_decisions',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('session_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('symbol', sa.String(), nullable=False),
        sa.Column('action', sa.String(), nullable=False),
        sa.Column('shares', sa.Integer(), nullable=True),
        sa.Column('entry_price', sa.Float(), nullable=True),
        sa.Column('stop_loss', sa.Float(), nullable=True),
        sa.Column('target_price', sa.Float(), nullable=True),
        sa.Column('authorized', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('executed', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('execution_price', sa.Float(), nullable=True),
        sa.Column('conviction', sa.String(), nullable=True),
        sa.Column('risk_reward_ratio', sa.Float(), nullable=True),
        sa.Column('rationale', sa.String(), nullable=True),
        sa.Column('created_at', sa.BigInteger(), nullable=False),
        sa.Column('updated_at', sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_trading_decisions_session_id', 'trading_decisions', ['session_id'])
    op.create_index('ix_trading_decisions_symbol', 'trading_decisions', ['symbol'])
    op.create_index(
        'ix_trading_decisions_symbol_action',
        'trading_decisions',
        ['symbol', 'action', 'created_at']
    )


def downgrade() -> None:
    op.drop_table('trading_decisions')
    op.drop_table('trading_sessions')
    op.drop_table('agent_runs')
