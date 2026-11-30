"""super_admin 0001: init (SQL ported from Go as-is)."""

from pathlib import Path

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

_DIR = Path(__file__).parent


def upgrade() -> None:
    # exec_driver_sql: raw SQL без разбора :bind-параметров
    # (в SQL есть JSON вида "required":false и литеральные %)
    op.get_bind().exec_driver_sql(
        (_DIR / "0001_init.up.sql").read_text(encoding="utf-8")
    )


def downgrade() -> None:
    op.get_bind().exec_driver_sql(
        (_DIR / "0001_init.down.sql").read_text(encoding="utf-8")
    )
