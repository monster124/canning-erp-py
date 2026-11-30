import os

from alembic import context
from sqlalchemy import engine_from_config, pool

config = context.config
VERSION_TABLE = "super_admin_alembic_version"

dsn = os.environ.get("ALEMBIC_DSN")
if not dsn:
    raise SystemExit("ALEMBIC_DSN env var is required")
config.set_main_option("sqlalchemy.url", dsn.replace("+asyncpg", "+psycopg2"))


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=None, version_table=VERSION_TABLE)
        with context.begin_transaction():
            context.run_migrations()


run_migrations_online()
