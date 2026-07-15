"""typed knowledge nodes, verbatim latex, and teaching strategies

Makes mathematics first-class in the knowledge graph (OPUS Task 1) and records which teaching
strategy produced each artifact (OPUS Tasks 2-5).

Purely additive. `concepts.node_type` is NOT NULL with a server default of 'concept', so every
pre-existing row becomes a prose concept — which is exactly what it was — and every query written
before this migration keeps returning what it always did. Nothing is backfilled by inference: an
old row's node_type is 'concept' because that is all we can honestly say about it, not because we
re-ran extraction over it.

Revision ID: a1c4e7b90f21
Revises: 9233cde25234
Create Date: 2026-07-14

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a1c4e7b90f21'
down_revision: Union[str, Sequence[str], None] = '9233cde25234'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Typed knowledge graph: formula / theorem / proof / derivation / algorithm / ... alongside
    # the plain prose 'concept' that every existing node already is.
    op.add_column(
        'concepts',
        sa.Column('node_type', sa.String(length=32), nullable=False, server_default='concept'),
    )
    op.create_index(op.f('ix_concepts_node_type'), 'concepts', ['node_type'], unique=False)

    # The notation itself, preserved verbatim rather than paraphrased into the summary.
    op.add_column('concepts', sa.Column('latex', sa.Text(), nullable=True))

    # Which teaching strategy produced this artifact — the record that lets the selector
    # guarantee the next explanation is a different way of thinking, not a rewording.
    op.add_column('content_items', sa.Column('strategy', sa.String(length=64), nullable=True))
    op.create_index(op.f('ix_content_items_strategy'), 'content_items', ['strategy'], unique=False)

    # Source document, so Skip can offer another angle on the same material. Nullable: rows
    # written before this column existed have no honest value for it.
    op.add_column('content_items', sa.Column('document_id', sa.String(length=36), nullable=True))
    op.create_index(op.f('ix_content_items_document_id'), 'content_items', ['document_id'], unique=False)
    # SQLite cannot add a FK to an existing table without a full table rebuild; batch_alter_table
    # performs that rebuild on SQLite and is a no-op wrapper on Postgres, so the same migration
    # is correct on both (docs/design-doc.md §4: SQLite locally, Postgres in the cloud).
    with op.batch_alter_table('content_items') as batch_op:
        batch_op.create_foreign_key(
            'fk_content_items_document_id_documents', 'documents', ['document_id'], ['id']
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('content_items') as batch_op:
        batch_op.drop_constraint('fk_content_items_document_id_documents', type_='foreignkey')
    op.drop_index(op.f('ix_content_items_document_id'), table_name='content_items')
    op.drop_column('content_items', 'document_id')
    op.drop_index(op.f('ix_content_items_strategy'), table_name='content_items')
    op.drop_column('content_items', 'strategy')

    op.drop_column('concepts', 'latex')
    op.drop_index(op.f('ix_concepts_node_type'), table_name='concepts')
    op.drop_column('concepts', 'node_type')
