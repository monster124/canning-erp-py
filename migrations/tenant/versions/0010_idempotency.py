"""tenant 0010: idempotency (SQL ported from Go as-is)."""

from pathlib import Path

from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

_DIR = Path(__file__).parent


def upgrade() -> None:
    # exec_driver_sql: raw SQL без разбора :bind-параметров
    # (в SQL есть JSON вида "required":false и литеральные %)
    op.get_bind().exec_driver_sql(
        (_DIR / "0010_idempotency.up.sql").read_text(encoding="utf-8")
    )


def downgrade() -> None:
    op.get_bind().exec_driver_sql(
        (_DIR / "0010_idempotency.down.sql").read_text(encoding="utf-8")
    )
