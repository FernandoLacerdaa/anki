"""folders for organizing study spaces

Revision ID: f7b2d4e9c310
Revises: e5a8c3d7b201
Create Date: 2026-10-03

Adds a purely organizational shelf for Study Spaces.

A folder groups spaces in the library so a student with thirty uploads can find things. It is NOT
a learning boundary: the Study Space remains the only scope the orchestrator, student model and
Teacher Agent know about (NEW_STRUCTURE.MD §5). Nothing in app/pipeline/ reads this table.

`documents.folder_id` is nullable with no cascade, deliberately: an unfiled space is the normal
state, and deleting a shelf must never delete the books on it.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'f7b2d4e9c310'
down_revision: Union[str, Sequence[str], None] = 'e5a8c3d7b201'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "folders",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_folders_user_id"), "folders", ["user_id"], unique=False)

    # SQLite cannot add a FK to an existing table with a plain ALTER, so the constraint is created
    # inside a batch operation (which rebuilds the table). Named explicitly — an unnamed constraint
    # cannot be dropped again on SQLite.
    with op.batch_alter_table("documents") as batch:
        batch.add_column(sa.Column("folder_id", sa.String(length=36), nullable=True))
        batch.create_foreign_key("fk_documents_folder_id", "folders", ["folder_id"], ["id"])
    op.create_index(op.f("ix_documents_folder_id"), "documents", ["folder_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_documents_folder_id"), table_name="documents")
    with op.batch_alter_table("documents") as batch:
        batch.drop_constraint("fk_documents_folder_id", type_="foreignkey")
        batch.drop_column("folder_id")
    op.drop_index(op.f("ix_folders_user_id"), table_name="folders")
    op.drop_table("folders")
