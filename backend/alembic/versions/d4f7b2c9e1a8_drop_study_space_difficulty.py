"""drop study space difficulty

Removes `documents.difficulty`. The label was generated once at ingestion from concept names alone,
was never read by the orchestrator, the Teacher Agent, or the student model, and a static
"Advanced" badge told the student nothing actionable about material they were already studying.
Dropping the column rather than leaving it unread keeps the schema honest about what the product
actually uses.

Scope note: this is the *study space* difficulty only. `review_states.difficulty` (FSRS card
difficulty — core student-model state), `expansion_opportunities.difficulty` and
`connection_opportunities.difficulty` (real teaching signals) are different fields and are
untouched.

The downgrade re-adds the column as nullable; the old values are not recoverable, which is
acceptable for a label that was a re-derivable guess rather than user data.

Revision ID: d4f7b2c9e1a8
Revises: c3e6a9d2b5f7
Create Date: 2026-07-16

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'd4f7b2c9e1a8'
down_revision: Union[str, Sequence[str], None] = 'c3e6a9d2b5f7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # batch_alter_table: SQLite cannot DROP COLUMN in place on older versions, so this rebuilds the
    # table there and is a plain ALTER on Postgres — the same migration is correct on both.
    with op.batch_alter_table('documents') as batch_op:
        batch_op.drop_column('difficulty')


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('documents') as batch_op:
        batch_op.add_column(sa.Column('difficulty', sa.String(length=32), nullable=True))
