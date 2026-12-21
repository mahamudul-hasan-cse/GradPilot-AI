"""Scholarship source verification and deadline status

Revision ID: 015_scholarship_verification
Revises: 014_app_activity_meta
Create Date: 2026-12-22

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "015_scholarship_verification"
down_revision: Union[str, None] = "014_app_activity_meta"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "scholarships",
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "scholarships",
        sa.Column("deadline_status", sa.String(length=32), nullable=True),
    )
    op.create_index(
        op.f("ix_scholarships_deadline_status"),
        "scholarships",
        ["deadline_status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_scholarships_last_checked_at"),
        "scholarships",
        ["last_checked_at"],
        unique=False,
    )
    op.create_unique_constraint(
        "uq_scholarships_external_id",
        "scholarships",
        ["external_id"],
    )

    op.add_column(
        "universities",
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "programs",
        sa.Column("source_url", sa.String(length=1000), nullable=True),
    )
    op.add_column(
        "programs",
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("programs", "last_checked_at")
    op.drop_column("programs", "source_url")
    op.drop_column("universities", "last_checked_at")
    op.drop_constraint("uq_scholarships_external_id", "scholarships", type_="unique")
    op.drop_index(op.f("ix_scholarships_last_checked_at"), table_name="scholarships")
    op.drop_index(op.f("ix_scholarships_deadline_status"), table_name="scholarships")
    op.drop_column("scholarships", "deadline_status")
    op.drop_column("scholarships", "last_checked_at")