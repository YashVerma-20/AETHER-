"""create task_evaluation_aggregates

Revision ID: c4d8f3b20004
Revises: c3c8f3b20003
Create Date: 2026-11-04 01:18:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'c4d8f3b20004'
down_revision: Union[str, Sequence[str], None] = 'c3c8f3b20003'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema: create task_evaluation_aggregates table."""
    op.execute("SET lock_timeout = '5s';")
    op.create_table(
        'task_evaluation_aggregates',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('task_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('condition_id', sa.String(length=32), nullable=False),
        sa.Column('scheduled_repetitions', sa.Integer(), nullable=False, server_default='3'),
        sa.Column('observed_repetitions', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('completed_repetitions', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('failed_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('timed_out_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('in_progress_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('batch_finalized', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('operational_completion_rate', sa.Float(), nullable=True),
        sa.Column('successful_evaluations_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('failed_evaluations_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('indeterminate_evaluations_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('unobserved_runs_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('abandoned_runs_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('evaluable_runs_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('task_success_rate', sa.Float(), nullable=True),
        sa.Column('evaluation_coverage', sa.Float(), nullable=True),
        sa.Column('mean_quality', sa.Float(), nullable=True),
        sa.Column('std_quality', sa.Float(), nullable=True),
        sa.Column('mean_latency_ms', sa.Float(), nullable=True),
        sa.Column('std_latency_ms', sa.Float(), nullable=True),
        sa.Column('mean_total_tokens', sa.Float(), nullable=True),
        sa.Column('std_total_tokens', sa.Float(), nullable=True),
        sa.Column('efficiency_index_j_eff', sa.Float(), nullable=True),
        sa.Column('aggregation_status', sa.String(length=32), nullable=False, server_default='UNAVAILABLE'),
        sa.Column('pareto_eligible', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('telemetry_completeness', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('last_calculated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.ForeignKeyConstraint(['task_id'], ['tasks.id'], ondelete='CASCADE', name='fk_task_eval_aggregates_task_id'),
        sa.ForeignKeyConstraint(['condition_id'], ['experimental_conditions.id'], name='fk_task_eval_aggregates_condition_id'),
        sa.CheckConstraint("aggregation_status IN ('COMPLETE', 'PARTIAL', 'UNAVAILABLE')", name='ck_aggregation_status'),
    )
    op.create_index('ix_task_eval_aggregates_task_id', 'task_evaluation_aggregates', ['task_id'])
    op.create_index('ix_task_eval_aggregates_condition_id', 'task_evaluation_aggregates', ['condition_id'])
    op.create_index('ix_task_eval_aggregates_task_cond', 'task_evaluation_aggregates', ['task_id', 'condition_id'], unique=True)


def downgrade() -> None:
    """Downgrade schema: drop task_evaluation_aggregates table."""
    op.execute("SET lock_timeout = '5s';")
    op.drop_index('ix_task_eval_aggregates_task_cond', table_name='task_evaluation_aggregates')
    op.drop_index('ix_task_eval_aggregates_condition_id', table_name='task_evaluation_aggregates')
    op.drop_index('ix_task_eval_aggregates_task_id', table_name='task_evaluation_aggregates')
    op.drop_table('task_evaluation_aggregates')

