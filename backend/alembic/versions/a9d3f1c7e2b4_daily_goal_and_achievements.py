"""daily goal and achievements

Revision ID: a9d3f1c7e2b4
Revises: f7b2d4e9c310
Create Date: 2026-10-07

The gamification layer's two pieces of state. `users.daily_goal` is the lessons-per-day that close
the goal ring (default 3, applied to existing users by the server default). `achievements` records
which badges were earned, when, and whether they've been celebrated — definitions themselves live in
code. Both are engagement-only: nothing in the learning pipeline reads them.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a9d3f1c7e2b4'
down_revision: Union[str, Sequence[str], None] = 'f7b2d4e9c310'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("daily_goal", sa.Integer(), server_default="3", nullable=False))

    op.create_table(
        "achievements",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("key", sa.String(length=64), nullable=False),
        sa.Column("unlocked_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=False),
        sa.Column("seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "key", name="uq_achievement_user_key"),
    )
    op.create_index(op.f("ix_achievements_user_id"), "achievements", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_achievements_user_id"), table_name="achievements")
    op.drop_table("achievements")
    with op.batch_alter_table("users") as batch:
        batch.drop_column("daily_goal")
