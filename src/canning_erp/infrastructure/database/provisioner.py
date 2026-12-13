from __future__ import annotations

import os
from pathlib import Path

import psycopg2
from psycopg2 import sql
from psycopg2.extensions import connection as Connection  # noqa: N812

_ALLOWED_DB_CHARS = set("abcdefghijklmnopqrstuvwxyz0123456789_")


class ProvisionError(RuntimeError):
    """Raised when a provisioning step fails."""


def is_valid_db_name(name: str) -> bool:
    """Port of Go ``isValidDBName``: [a-z0-9_], no leading digit, len 5..63."""
    if not 5 <= len(name) <= 63:
        return False
    for i, ch in enumerate(name):
        if ch not in _ALLOWED_DB_CHARS:
            return False
        if i == 0 and ch.isdigit():
            return False
    return True


class TenantProvisioner:
    """Sync provisioner; runs migrations through the alembic Config API."""

    def __init__(
        self,
        *,
        host: str,
        port: int,
        maintenance_user: str,
        maintenance_password: str,
        migrations_root: Path | str = "migrations",
    ) -> None:
        self._host = host
        self._port = port
        self._user = maintenance_user
        self._password = maintenance_password
        self._migrations_root = Path(migrations_root)

    def _connect(self, dbname: str) -> Connection:
        return psycopg2.connect(
            host=self._host,
            port=self._port,
            user=self._user,
            password=self._password,
            dbname=dbname,
        )

    # Go CreateDatabase -------------------------------------------------

    def create_database(self, db_name: str, password: str) -> None:
        if not is_valid_db_name(db_name):
            msg = f"invalid database name: {db_name!r}"
            raise ProvisionError(msg)

        conn = self._connect("postgres")
        conn.autocommit = True  # CREATE DATABASE/ROLE cannot run in a txn
        try:
            with conn.cursor() as cur:
                cur.execute(
                    sql.SQL(
                        "CREATE DATABASE {} WITH OWNER = {} ENCODING = 'UTF8' "
                        "LC_COLLATE = 'C.UTF-8' LC_CTYPE = 'C.UTF-8' TEMPLATE = template0"
                    ).format(sql.Identifier(db_name), sql.Identifier(self._user)),
                )
                cur.execute(
                    sql.SQL("CREATE ROLE {} LOGIN PASSWORD %s").format(
                        sql.Identifier(f"{db_name}_user"),
                    ),
                    (password,),
                )
                cur.execute(
                    sql.SQL("GRANT ALL PRIVILEGES ON DATABASE {} TO {}").format(
                        sql.Identifier(db_name),
                        sql.Identifier(f"{db_name}_user"),
                    ),
                )
        except psycopg2.Error as exc:
            raise ProvisionError(f"create database {db_name}: {exc}") from exc
        finally:
            conn.close()

    # Go RunMigrations --------------------------------------------------

    def run_migrations(self, db_name: str) -> int:
        """Apply tenant migrations; returns the resulting schema version."""
        from urllib.parse import quote

        from alembic import command
        from alembic.config import Config

        dsn = (
            f"postgresql://{quote(self._user, safe='')}:{quote(self._password, safe='')}"
            f"@{self._host}:{self._port}/{db_name}"
        )
        # env.py reads the DSN from the environment (all three chains do).
        os.environ["ALEMBIC_DSN"] = dsn
        try:
            cfg = Config()
            cfg.set_main_option("script_location", str(self._migrations_root / "tenant"))
            command.upgrade(cfg, "head")
        except Exception as exc:
            msg = f"run migrations for {db_name}: {exc}"
            raise ProvisionError(msg) from exc

        conn = self._connect(db_name)
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT version_num FROM tenant_alembic_version")
                row = cur.fetchone()
                if row is None:
                    msg = f"no version row after migrations for {db_name}"
                    raise ProvisionError(msg)
                version = int(row[0])
                # PORT-FIX (PG>=15): grants the ON DATABASE grant does not give.
                role = sql.Identifier(f"{db_name}_user")
                cur.execute(
                    sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(role),
                )
                cur.execute(
                    sql.SQL("GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO {}").format(
                        role
                    ),
                )
                cur.execute(
                    sql.SQL("GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO {}").format(
                        role
                    ),
                )
                cur.execute(
                    sql.SQL(
                        "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO {}"
                    ).format(role),
                )
                cur.execute(
                    sql.SQL(
                        "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO {}"
                    ).format(role),
                )
            conn.commit()
        except psycopg2.Error as exc:
            conn.rollback()
            raise ProvisionError(f"grant schema privileges on {db_name}: {exc}") from exc
        finally:
            conn.close()
        return version

    # Go CreateAdminUser ------------------------------------------------

    def create_admin_user(
        self, db_name: str, email: str, password_hash: str, locale: str = "ru"
    ) -> None:
        conn = self._connect(db_name)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO users (id, email, password_hash, full_name, locale,
                                       status, created_by, updated_by)
                    VALUES (gen_random_uuid(), %s, %s, 'Administrator', %s,
                            'active', 'provision', 'provision')
                    RETURNING id
                    """,
                    (email, password_hash, locale),
                )
                user_id = cur.fetchone()[0]
                cur.execute(
                    """
                    INSERT INTO user_roles (user_id, role_id, granted_by)
                    SELECT %s, r.id, 'provision' FROM roles r WHERE r.code = 'admin'
                    """,
                    (user_id,),
                )
            conn.commit()
        except psycopg2.Error as exc:
            conn.rollback()
            raise ProvisionError(f"create admin user in {db_name}: {exc}") from exc
        finally:
            conn.close()
