"""Tenant engine/pool manager.

Ported from Go ``internal/infrastructure/database/postgres/pool.go``.

Lazy per-tenant async engine creation with double-checked locking,
ping validation (pool_pre_ping), AES-GCM password decryption, and
invalidation on suspend/terminate.
"""

import asyncio
from dataclasses import dataclass
from datetime import timedelta
from typing import Protocol
from uuid import UUID

from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from canning_erp.domain.security.ports import PasswordEncryptor


@dataclass(slots=True)
class TenantDbConfig:
    """Connection params of a tenant database (super admin DB row)."""

    db_name: str
    db_host: str
    db_port: int
    db_user: str
    db_password_enc: str


class TenantDbConfigProvider(Protocol):
    """Port: resolve tenant DB connection params.

    Implementations must raise if the tenant does not exist or is not
    active (parity with the status check in Go pool.go).
    """

    async def get_active_database_config(self, tenant_id: UUID) -> TenantDbConfig: ...


class TenantEnginePool:
    """Lazy async engine per tenant with double-checked locking."""

    def __init__(
        self,
        provider: TenantDbConfigProvider,
        encryptor: PasswordEncryptor,
        *,
        max_open: int = 25,
        max_idle: int = 5,
        lifetime: timedelta = timedelta(minutes=30),
        idle_timeout: timedelta = timedelta(minutes=5),
    ) -> None:
        self._provider = provider
        self._encryptor = encryptor
        self._max_open = max_open
        self._max_idle = max_idle
        self._lifetime = lifetime
        self._idle_timeout = idle_timeout
        self._engines: dict[str, AsyncEngine] = {}
        self._lock = asyncio.Lock()

    async def get_engine(self, tenant_id: UUID) -> AsyncEngine:
        """Return (lazily creating) the engine for the tenant."""
        key = str(tenant_id)
        engine = self._engines.get(key)  # fast path (single event loop)
        if engine is not None:
            return engine

        async with self._lock:
            engine = self._engines.get(key)  # double-check after lock
            if engine is not None:
                return engine

            cfg = await self._provider.get_active_database_config(tenant_id)
            password = self._encryptor.decrypt(cfg.db_password_enc)
            url = URL.create(
                "postgresql+asyncpg",
                username=cfg.db_user,
                password=password,
                host=cfg.db_host,
                port=cfg.db_port,
                database=cfg.db_name,
            )
            engine = create_async_engine(
                url,
                pool_size=self._max_idle,
                max_overflow=self._max_open - self._max_idle,
                pool_recycle=self._lifetime.total_seconds(),
                pool_pre_ping=True,
            )
            self._engines[key] = engine
            return engine

    def invalidate(self, tenant_id: UUID) -> None:
        """Drop the tenant engine (suspend/terminate); disposal is async."""
        engine = self._engines.pop(str(tenant_id), None)
        if engine is not None:
            asyncio.get_running_loop().create_task(engine.dispose())

    async def close_all(self) -> None:
        """Dispose every engine (graceful shutdown)."""
        engines = list(self._engines.values())
        self._engines.clear()
        for engine in engines:
            await engine.dispose()
