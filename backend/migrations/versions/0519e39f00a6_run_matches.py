"""run matches

Revision ID: 0519e39f00a6
Revises: 88c012f2c610
Create Date: 2026-12-22 07:47:48.983101

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0519e39f00a6"
down_revision: str | Sequence[str] | None = "88c012f2c610"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "check_runs",
        sa.Column("matches", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("check_runs", "matches")
