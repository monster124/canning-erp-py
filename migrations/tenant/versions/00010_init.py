"""tenant 00010: base schema (ported from Go as-is)."""

from pathlib import Path

from alembic import op

revision = "00010"
down_revision = None
branch_labels = None
depends_on = None

_DIR = Path(__file__).parent


def upgrade() -> None:
    op.execute((_DIR / "00010_init.up.sql").read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute((_DIR / "00010_init.down.sql").read_text(encoding="utf-8"))
