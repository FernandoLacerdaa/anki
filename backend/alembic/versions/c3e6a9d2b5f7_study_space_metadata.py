"""study space metadata

Adds the Study Space metadata columns to `documents` (IMPROVEMENTS.md): AI-generated title,
description, subject, difficulty, estimated duration, dominant topics, a denormalized concept
count, a last-studied timestamp for the library, and a soft-delete marker.

Additive and non-destructive. Every column is nullable or defaulted, so existing documents remain
valid — they simply show their filename until a metadata backfill runs, and count as "never
studied" until first taught.

Revision ID: c3e6a9d2b5f7
Revises: b2d5f8c1a3e4
Create Date: 2026-07-15

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c3e6a9d2b5f7'
down_revision: Union[str, Sequence[str], None] = 'b2d5f8c1a3e4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('documents', sa.Column('title', sa.String(length=128), nullable=True))
    op.add_column('documents', sa.Column('description', sa.Text(), nullable=True))
    op.add_column('documents', sa.Column('subject', sa.String(length=128), nullable=True))
    op.add_column('documents', sa.Column('difficulty', sa.String(length=32), nullable=True))
    op.add_column('documents', sa.Column('estimated_duration_minutes', sa.Integer(), nullable=True))
    op.add_column('documents', sa.Column('dominant_topics', sa.Text(), nullable=True))
    op.add_column('documents', sa.Column('concept_count', sa.Integer(), nullable=False, server_default='0'))
    op.add_column('documents', sa.Column('last_studied_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('documents', sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True))
    op.create_index(op.f('ix_documents_deleted_at'), 'documents', ['deleted_at'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_documents_deleted_at'), table_name='documents')
    op.drop_column('documents', 'deleted_at')
    op.drop_column('documents', 'last_studied_at')
    op.drop_column('documents', 'concept_count')
    op.drop_column('documents', 'dominant_topics')
    op.drop_column('documents', 'estimated_duration_minutes')
    op.drop_column('documents', 'difficulty')
    op.drop_column('documents', 'subject')
    op.drop_column('documents', 'description')
    op.drop_column('documents', 'title')
