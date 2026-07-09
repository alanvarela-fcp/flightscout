"""add xag column to player_season_stats

Revision ID: cd5fba706634
Revises: 282e29b30214
Create Date: 2026-07-09 20:23:07.246954

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "cd5fba706634"
down_revision: str | Sequence[str] | None = "282e29b30214"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "player_season_stats",
        sa.Column("xag", sa.Float(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("player_season_stats", "xag")
