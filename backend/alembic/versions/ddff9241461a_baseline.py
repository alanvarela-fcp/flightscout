"""baseline

Revision ID: ddff9241461a
Revises:
Create Date: 2026-07-06 16:38:35.934144

"""

from collections.abc import Sequence

# revision identifiers, used by Alembic.
revision: str = "ddff9241461a"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
