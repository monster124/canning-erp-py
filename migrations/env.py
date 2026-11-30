"""Alembic environment: dual chains (tenant / super_admin / tenant_seed).

The chain is selected via -x chain=<name>; DSN comes from ALEMBIC_DSN
env var (sync psycopg2-compatible URL or asyncpg URL converted here).
"""

import os
import sys
from pathlib import Path

from alembic import context
from sqlalchemy import engine_from_config, pool

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

config = context.config

x_args = context.get_x_argument()  # list like ["chain=tenant"]
chain = "tenant"
for arg in x_args:
    if arg.startswith("chain="):
        chain = arg.split("=", 1)[1]
        break
version_locations = {
    "tenant": "migrations/tenant/versions",
    "super_admin": "migrations/super_admin/versions",
    "tenant_seed": "migrations/tenant_seed/versions",
}
if chain not in version_locations:
    raise SystemExit(f"unknown chain: {chain} (use -x chain=tenant|super_admin|tenant_seed)")

dsn = os.environ.get("ALEMBIC_DSN")
if not dsn:
    raise SystemExit("ALEMBIC_DSN env var is required")
# asyncpg -> psycopg2-compatible driver for sync alembic runs
dsn = dsn.replace("+asyncpg", "+psycopg2")

config.set_main_option("sqlalchemy.url", dsn)
config.set_main_option("version_locations", version_locations[chain])

target_metadata = None  # raw SQL migrations only (ported from Go as-is)


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        version_table=f"{chain}_alembic_version",
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            version_table=f"{chain}_alembic_version",
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
