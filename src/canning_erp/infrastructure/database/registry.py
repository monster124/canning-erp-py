"""Async read access to the super admin registry.

Port of the read paths of Go ``postgres/tenant_repo.go`` /
``super_admin.go`` used by TenantResolver and TenantConnectionPool.
Writes live in the sync provisioner repo (stage P2).
"""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from canning_erp.infrastructure.database.pool import TenantDbConfig


@dataclass(frozen=True, slots=True)
class TenantInfo:
    """Row of ``tenants`` needed by the resolver."""

    id: UUID
    code: str
    status: str
    default_locale: str


class TenantNotFound(LookupError):
    """No active tenant row for the given key."""


class TenantRegistryRepo:
    """Registry queries against the maintenance (super admin) DB."""

    def __init__(self, dsn: str) -> None:
        self._engine: AsyncEngine = create_async_engine(dsn, pool_pre_ping=True)

    async def get_by_subdomain(self, subdomain: str) -> TenantInfo:
        async with self._engine.connect() as conn:
            row = (
                await conn.execute(
                    text(
                        "SELECT id::text, code, status::text, default_locale "
                        "FROM tenants WHERE subdomain = :sub AND deleted_at IS NULL"
                    ),
                    {"sub": subdomain},
                )
            ).first()
        if row is None:
            raise TenantNotFound(subdomain)
        return TenantInfo(id=UUID(row[0]), code=row[1], status=row[2], default_locale=row[3])

    async def get_active_database_config(self, tenant_id: UUID) -> TenantDbConfig:
        """Port of the pool's config provider (raises unless tenant is active)."""
        async with self._engine.connect() as conn:
            row = (
                await conn.execute(
                    text(
                        "SELECT db.db_name, db.db_host, db.db_port, db.db_user, "
                        "       db.db_password_enc "
                        "FROM tenants t JOIN tenant_databases db ON db.tenant_id = t.id "
                        "WHERE t.id = CAST(:tid AS uuid) "
                        "  AND t.status = 'active' AND t.deleted_at IS NULL"
                    ),
                    {"tid": str(tenant_id)},
                )
            ).first()
        if row is None:
            raise TenantNotFound(str(tenant_id))
        return TenantDbConfig(
            db_name=row[0],
            db_host=row[1],
            db_port=row[2],
            db_user=row[3],
            db_password_enc=row[4],
        )

    async def ping(self) -> None:
        async with self._engine.connect() as conn:
            await conn.execute(text("SELECT 1"))

    async def aclose(self) -> None:
        await self._engine.dispose()
