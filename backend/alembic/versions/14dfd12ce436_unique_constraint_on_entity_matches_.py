"""unique constraint on entity_matches.fbref_id

Revision ID: 14dfd12ce436
Revises: cd5fba706634
Create Date: 2026-07-09 21:56:45.511841

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "14dfd12ce436"
down_revision: str | Sequence[str] | None = "cd5fba706634"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_unique_constraint("uq_entity_match_fbref", "entity_matches", ["fbref_id"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint("uq_entity_match_fbref", "entity_matches", type_="unique")
