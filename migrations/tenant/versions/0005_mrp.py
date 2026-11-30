"""tenant 0005: mrp (SQL ported from Go as-is)."""

from pathlib import Path

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

_DIR = Path(__file__).parent


def upgrade() -> None:
    op.execute((_DIR / "0005_mrp.up.sql").read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute((_DIR / "0005_mrp.down.sql").read_text(encoding="utf-8"))
