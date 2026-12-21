"""Deadline email reminder preferences and send tracking.

Revision ID: 017_deadline_email_reminders
Revises: 014_app_activity_meta
Create Date: 2026-12-22

Branches PR #12 (015) and PR #13 (016) also extend 014; reconcile down_revision when merging.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSON

revision: str = "017_deadline_email_reminders"
down_revision: Union[str, None] = "014_app_activity_meta"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "deadline_email_reminders_enabled",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )
    op.add_column(
        "users",
        sa.Column("email_unsubscribe_token", sa.String(length=64), nullable=True),
    )
    op.create_index(
        op.f("ix_users_email_unsubscribe_token"),
        "users",
        ["email_unsubscribe_token"],
        unique=True,
    )

    op.add_column(
        "application_deadlines",
        sa.Column("reminder_offsets_sent", JSON(), server_default="[]", nullable=False),
    )

    op.create_table(
        "saved_scholarship_deadlines",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("scholarship_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("is_completed", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("reminder_offsets_sent", JSON(), server_default="[]", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["scholarship_id"], ["scholarships.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "scholarship_id", name="uq_saved_scholarship_deadline_user_scholarship"),
    )
    op.create_index(
        op.f("ix_saved_scholarship_deadlines_user_id"),
        "saved_scholarship_deadlines",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_saved_scholarship_deadlines_due_date"),
        "saved_scholarship_deadlines",
        ["due_date"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_saved_scholarship_deadlines_due_date"), table_name="saved_scholarship_deadlines")
    op.drop_index(op.f("ix_saved_scholarship_deadlines_user_id"), table_name="saved_scholarship_deadlines")
    op.drop_table("saved_scholarship_deadlines")
    op.drop_column("application_deadlines", "reminder_offsets_sent")
    op.drop_index(op.f("ix_users_email_unsubscribe_token"), table_name="users")
    op.drop_column("users", "email_unsubscribe_token")
    op.drop_column("users", "deadline_email_reminders_enabled")