"""student model composites and knowledge state

Revision ID: 4deafb27c8fd
Revises: 652f0ef3bc07
Create Date: 2026-07-13 10:49:37.384512

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '4deafb27c8fd'
down_revision: Union[str, Sequence[str], None] = '652f0ef3bc07'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema. Uses batch mode: SQLite can't ALTER a table to add a unique
    constraint directly, and NOT NULL columns need a server_default to backfill any
    existing rows — both are handled by batch_alter_table's copy-and-move strategy."""
    with op.batch_alter_table("review_state") as batch_op:
        batch_op.add_column(sa.Column("fsrs_state", sa.Integer(), nullable=False, server_default="1"))
        batch_op.add_column(sa.Column("fsrs_step", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("mental_model_maturity", sa.Float(), nullable=False, server_default="0"))
        batch_op.add_column(sa.Column("transfer_ability", sa.Float(), nullable=False, server_default="0"))
        batch_op.add_column(sa.Column("confidence", sa.Float(), nullable=False, server_default="0.5"))
        batch_op.add_column(sa.Column("curiosity", sa.Float(), nullable=False, server_default="0"))
        batch_op.add_column(sa.Column("concept_confusion", sa.Float(), nullable=False, server_default="0"))
        batch_op.add_column(sa.Column("misconception_pressure", sa.Integer(), nullable=False, server_default="0"))
        batch_op.add_column(sa.Column("mastery", sa.Float(), nullable=False, server_default="0"))
        batch_op.add_column(sa.Column("explanation_attempts", sa.Integer(), nullable=False, server_default="0"))
        batch_op.add_column(sa.Column("knowledge_state", sa.String(length=32), nullable=False, server_default="unknown"))
        batch_op.add_column(sa.Column("misconceived", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.create_unique_constraint("uq_review_state_user_concept", ["user_id", "concept_id"])


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("review_state") as batch_op:
        batch_op.drop_constraint("uq_review_state_user_concept", type_="unique")
        batch_op.drop_column("misconceived")
        batch_op.drop_column("knowledge_state")
        batch_op.drop_column("explanation_attempts")
        batch_op.drop_column("mastery")
        batch_op.drop_column("misconception_pressure")
        batch_op.drop_column("concept_confusion")
        batch_op.drop_column("curiosity")
        batch_op.drop_column("confidence")
        batch_op.drop_column("transfer_ability")
        batch_op.drop_column("mental_model_maturity")
        batch_op.drop_column("fsrs_step")
        batch_op.drop_column("fsrs_state")
