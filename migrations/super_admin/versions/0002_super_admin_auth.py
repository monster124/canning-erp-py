"""super_admin 0002: super_admin_auth (SQL ported from Go as-is)."""

from pathlib import Path

from alembic import op

revision = "0002"
down_revision = "0001"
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
        # Raw DBAPI cursor, vars=None: psycopg2 sends SQL as-is —
        # no % placeholder parsing, multi-statement OK. Exact parity
        # with Go lib/pq Exec(). exec_driver_sql() injects an empty
        # params dict, which forces psycopg2 to parse % and fail on
        # bare % (e.g. the comment -- "°C", "g", "%", "kPa" in 0004).
        cur = op.get_bind().connection.cursor()
        try:
            cur.execute(sql)
        finally:
            cur.close()


def upgrade() -> None:
    _run("0002_super_admin_auth.up.sql")


def downgrade() -> None:
    _run("0002_super_admin_auth.down.sql")
