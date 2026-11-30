"""tenant 0009: uom_checks (SQL ported from Go as-is)."""

from pathlib import Path

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

_DIR = Path(__file__).parent


def upgrade() -> None:
    op.execute((_DIR / "0009_uom_checks.up.sql").read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute((_DIR / "0009_uom_checks.down.sql").read_text(encoding="utf-8"))
