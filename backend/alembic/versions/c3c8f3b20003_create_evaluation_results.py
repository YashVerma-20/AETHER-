"""create evaluation_results

Revision ID: c3c8f3b20003
Revises: c2b8f3b20002
Create Date: 2026-11-04 01:17:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'c3c8f3b20003'
down_revision: Union[str, Sequence[str], None] = 'c2b8f3b20002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema: create evaluation_results table."""
    op.execute("SET lock_timeout = '5s';")
    op.create_table(
        'evaluation_results',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('run_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('evaluator_type', sa.String(length=32), nullable=False),
        sa.Column('evaluation_sequence', sa.Integer(), nullable=False),
        sa.Column('rubric_version', sa.String(length=32), nullable=False, server_default='v1.0'),
        sa.Column('model_name', sa.String(length=64), nullable=True),
        sa.Column('model_prompt_version', sa.String(length=32), nullable=True),
        sa.Column('evaluator_id', sa.String(length=128), nullable=True),
        sa.Column('evaluation_timestamp', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('rubric_correctness', sa.Float(), nullable=True),
        sa.Column('rubric_completeness', sa.Float(), nullable=True),
        sa.Column('rubric_coherence', sa.Float(), nullable=True),
        sa.Column('rubric_relevance', sa.Float(), nullable=True),
        sa.Column('rubric_quality_score', sa.Float(), nullable=True),
        sa.Column('constraint_success', sa.Boolean(), nullable=True),
        sa.Column('constraint_score', sa.Float(), nullable=True),
        sa.Column('constraint_details', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('pipeline_completion', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('task_success', sa.Boolean(), nullable=True),
        sa.Column('task_success_reason', sa.String(length=128), nullable=True),
        sa.Column('telemetry_snapshot', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('status', sa.String(length=32), nullable=False, server_default='SUCCESS'),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['run_id'], ['experimental_runs.id'], ondelete='RESTRICT', name='fk_eval_results_run_id'),
        sa.CheckConstraint("evaluator_type IN ('AUTOMATED', 'HUMAN', 'ADJUDICATED')", name='ck_eval_type'),
        sa.CheckConstraint("status IN ('SUCCESS', 'INCOMPLETE', 'FAILED')", name='ck_eval_status'),
        sa.CheckConstraint("evaluation_sequence >= 1", name='ck_eval_sequence_positive'),
    )
    op.create_index('ix_eval_results_run_id', 'evaluation_results', ['run_id'])
    op.create_index('ix_eval_results_run_type_seq', 'evaluation_results', ['run_id', 'evaluator_type', 'evaluation_sequence'], unique=True)
    op.create_index('ix_eval_results_run_type_status', 'evaluation_results', ['run_id', 'evaluator_type', 'status'])


def downgrade() -> None:
    """Downgrade schema: drop evaluation_results table."""
    op.execute("SET lock_timeout = '5s';")
    op.drop_index('ix_eval_results_run_type_status', table_name='evaluation_results')
    op.drop_index('ix_eval_results_run_type_seq', table_name='evaluation_results')
    op.drop_index('ix_eval_results_run_id', table_name='evaluation_results')
    op.drop_table('evaluation_results')

