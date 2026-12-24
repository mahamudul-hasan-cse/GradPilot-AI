"""Scholarship opening dates and round notes.

Revision ID: 020_scholarship_rounds
Revises: 019_password_reset_tokens
Create Date: 2026-12-24
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "020_scholarship_rounds"
down_revision: Union[str, None] = "019_password_reset_tokens"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("scholarships", sa.Column("opens_on", sa.Date(), nullable=True))
    op.add_column("scholarships", sa.Column("opens_text", sa.String(length=120), nullable=True))
    op.add_column("scholarships", sa.Column("dates_vary_by", sa.String(length=50), nullable=True))
    op.add_column("scholarships", sa.Column("status_until", sa.Date(), nullable=True))
    op.add_column("scholarships", sa.Column("dates_note", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("scholarships", "dates_note")
    op.drop_column("scholarships", "status_until")
    op.drop_column("scholarships", "dates_vary_by")
    op.drop_column("scholarships", "opens_text")
    op.drop_column("scholarships", "opens_on")
