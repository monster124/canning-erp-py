"""tenant_seed 0001: seed_demo (SQL ported from Go as-is)."""

from pathlib import Path

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

_DIR = Path(__file__).parent


def upgrade() -> None:
    op.execute((_DIR / "0001_seed_demo.up.sql").read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute((_DIR / "0001_seed_demo.down.sql").read_text(encoding="utf-8"))
