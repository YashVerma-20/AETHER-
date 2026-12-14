"""add rubric_relevance to performance_measurements

Revision ID: c1a8f3b20001
Revises: bee8c24b9098
Create Date: 2026-11-04 01:15:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c1a8f3b20001'
down_revision: Union[str, Sequence[str], None] = 'bee8c24b9098'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema: add rubric_relevance with 5s lock timeout."""
    op.execute("SET lock_timeout = '5s';")
    op.add_column(
        'performance_measurements',
        sa.Column('rubric_relevance', sa.Float(), nullable=True),
    )


def downgrade() -> None:
    """Downgrade schema: drop rubric_relevance."""
    op.execute("SET lock_timeout = '5s';")
    op.drop_column('performance_measurements', 'rubric_relevance')

