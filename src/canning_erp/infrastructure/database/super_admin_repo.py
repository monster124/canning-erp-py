from __future__ import annotations

from uuid import UUID

import psycopg2

from canning_erp.application.tenant.provision import TenantRecord
from canning_erp.infrastructure.database.provisioner import ProvisionError


class SuperAdminTenantRepo:
    def __init__(self, *, host: str, port: int, user: str, password: str, dbname: str) -> None:
        self._conn_kw = {
            "host": host,
            "port": port,
            "user": user,
            "password": password,
            "dbname": dbname,
        }

    def _connect(self) -> psycopg2.extensions.connection:
        return psycopg2.connect(**self._conn_kw)

    def create(self, record: TenantRecord) -> UUID:
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO tenants (code, legal_name, display_name, subdomain,
                                         status, plan, contact_email, default_locale,
                                         created_by, updated_by)
                    VALUES (%s, %s, %s, %s, 'active', 'trial', %s, %s,
                            'provision', 'provision')
                    RETURNING id
                    """,
                    (
                        record.slug,
                        record.name,
                        record.name,
                        record.slug,
                        record.admin_email,
                        record.locale,
                    ),
                )
                tenant_id = UUID(cur.fetchone()[0])
                cur.execute(
                    """
                    INSERT INTO tenant_databases (tenant_id, db_name, db_host, db_port,
                                                  db_user, db_password_enc, schema_version)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        tenant_id,
                        record.db_name,
                        self._conn_kw["host"],
                        self._conn_kw["port"],
                        record.db_user,
                        record.db_password_enc,
                        record.schema_version,
                    ),
                )
            conn.commit()
            return tenant_id
        except psycopg2.Error as exc:
            conn.rollback()
            msg = f"persist tenant {record.slug}: {exc}"
            raise ProvisionError(msg) from exc
        finally:
            conn.close()

    def list_active_db_names(self) -> list[str]:
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT db.db_name
                    FROM tenants t
                    JOIN tenant_databases db ON db.tenant_id = t.id
                    WHERE t.status = 'active' AND t.deleted_at IS NULL
                    ORDER BY t.code
                    """
                )
                return [row[0] for row in cur.fetchall()]
        finally:
            conn.close()
