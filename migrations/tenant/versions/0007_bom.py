"""tenant 0007: bom (SQL ported from Go as-is)."""

from pathlib import Path

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

_DIR = Path(__file__).parent


def upgrade() -> None:
    op.execute((_DIR / "0007_bom.up.sql").read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute((_DIR / "0007_bom.down.sql").read_text(encoding="utf-8"))
