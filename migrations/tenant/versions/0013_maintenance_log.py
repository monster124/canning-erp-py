"""tenant 0013: maintenance_log (SQL ported from Go as-is)."""

from pathlib import Path

from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None

_DIR = Path(__file__).parent


def _run(fname: str) -> None:
    sql = (_DIR / fname).read_text(encoding="utf-8")
    # Skip empty / comment-only SQL: in the Go source some files are
    # placeholders (e.g. 0002_products.up.sql is 0 bytes). psycopg2 raises
    # "can't execute an empty query" on those; Go migrator treated them
    # as no-op, so we keep parity by skipping.
    body = "\n".join(
        ln for ln in sql.splitlines()
        if ln.strip() and not ln.lstrip().startswith("--")
    ).strip()
    if body:
        op.get_bind().exec_driver_sql(sql)


def upgrade() -> None:
    _run("0013_maintenance_log.up.sql")


def downgrade() -> None:
    _run("0013_maintenance_log.down.sql")
