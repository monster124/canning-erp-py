"""super_admin 0002: super_admin_auth (SQL ported from Go as-is)."""

from pathlib import Path

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

_DIR = Path(__file__).parent


def upgrade() -> None:
    op.execute((_DIR / "0002_super_admin_auth.up.sql").read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute((_DIR / "0002_super_admin_auth.down.sql").read_text(encoding="utf-8"))
