"""create experiment_batches and add batch_id to experimental_runs

Revision ID: c2b8f3b20002
Revises: c1a8f3b20001
Create Date: 2026-11-04 01:16:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'c2b8f3b20002'
down_revision: Union[str, Sequence[str], None] = 'c1a8f3b20001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema: create experiment_batches and add batch_id to experimental_runs."""
    op.execute("SET lock_timeout = '5s';")
    op.create_table(
        'experiment_batches',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('name', sa.String(length=128), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('status', sa.String(length=32), nullable=False, server_default='OPEN'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('finalization_started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('finalized_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('finalized_by', sa.String(length=128), nullable=True),
        sa.Column('audit_metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.CheckConstraint("status IN ('OPEN', 'FINALIZING', 'FINALIZED')", name='ck_batch_status'),
    )
    op.create_index('ix_experiment_batches_status', 'experiment_batches', ['status'])

    op.add_column(
        'experimental_runs',
        sa.Column('batch_id', postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        'fk_experimental_runs_batch_id_experiment_batches',
        'experimental_runs',
        'experiment_batches',
        ['batch_id'],
        ['id'],
        ondelete='SET NULL',
    )
    op.create_index('ix_runs_batch_id', 'experimental_runs', ['batch_id'])


def downgrade() -> None:
    """Downgrade schema: drop batch_id from experimental_runs and drop experiment_batches."""
    op.execute("SET lock_timeout = '5s';")
    op.drop_index('ix_runs_batch_id', table_name='experimental_runs')
    op.drop_constraint('fk_experimental_runs_batch_id_experiment_batches', 'experimental_runs', type_='foreignkey')
    op.drop_column('experimental_runs', 'batch_id')
    op.drop_index('ix_experiment_batches_status', table_name='experiment_batches')
    op.drop_table('experiment_batches')

