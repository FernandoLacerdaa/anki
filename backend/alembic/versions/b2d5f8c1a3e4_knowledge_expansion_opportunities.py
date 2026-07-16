"""knowledge expansion opportunities

Adds the `expansion_opportunities` table for the Knowledge Expansion Engine (FEATURES.md), which
supersedes the cross-document Connection Discovery Engine in the continuous loop.

Additive and non-destructive. The `connection_opportunities` table is deliberately LEFT IN PLACE:
its `/connections` API still works for the rare deliberately-requested cross-document connection,
and dropping it would discard data and break the four connection tests. The philosophy changed;
the old table did not need to be destroyed to change it.

Revision ID: b2d5f8c1a3e4
Revises: a1c4e7b90f21
Create Date: 2026-07-15

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b2d5f8c1a3e4'
down_revision: Union[str, Sequence[str], None] = 'a1c4e7b90f21'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'expansion_opportunities',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('concept_id', sa.String(length=36), nullable=False),
        sa.Column('expansion_type', sa.String(length=48), nullable=False),
        sa.Column('title', sa.String(length=512), nullable=False),
        sa.Column('insight', sa.Text(), nullable=False),
        sa.Column('teaching_angle', sa.Text(), nullable=False),
        sa.Column('educational_value', sa.Float(), nullable=False),
        sa.Column('difficulty', sa.String(length=32), nullable=False),
        sa.Column('status', sa.String(length=16), nullable=False, server_default='pending'),
        sa.Column('taught', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
        sa.ForeignKeyConstraint(['concept_id'], ['concepts.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('concept_id', 'expansion_type', name='uq_expansion_concept_type'),
    )
    op.create_index(op.f('ix_expansion_opportunities_concept_id'), 'expansion_opportunities', ['concept_id'], unique=False)
    op.create_index(op.f('ix_expansion_opportunities_expansion_type'), 'expansion_opportunities', ['expansion_type'], unique=False)
    op.create_index(op.f('ix_expansion_opportunities_status'), 'expansion_opportunities', ['status'], unique=False)
    op.create_index(op.f('ix_expansion_opportunities_taught'), 'expansion_opportunities', ['taught'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_expansion_opportunities_taught'), table_name='expansion_opportunities')
    op.drop_index(op.f('ix_expansion_opportunities_status'), table_name='expansion_opportunities')
    op.drop_index(op.f('ix_expansion_opportunities_expansion_type'), table_name='expansion_opportunities')
    op.drop_index(op.f('ix_expansion_opportunities_concept_id'), table_name='expansion_opportunities')
    op.drop_table('expansion_opportunities')
