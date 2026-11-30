"""tenant 0011: traceability (SQL ported from Go as-is)."""

from pathlib import Path

from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None

_DIR = Path(__file__).parent


def upgrade() -> None:
    # exec_driver_sql: raw SQL без разбора :bind-параметров
    # (в SQL есть JSON вида "required":false и литеральные %)
    op.get_bind().exec_driver_sql(
        (_DIR / "0011_traceability.up.sql").read_text(encoding="utf-8")
    )


def downgrade() -> None:
    op.get_bind().exec_driver_sql(
        (_DIR / "0011_traceability.down.sql").read_text(encoding="utf-8")
    )
