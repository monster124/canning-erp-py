"""Tenant cache: LRU + per-entry TTL.

Ported from Go ``internal/infrastructure/cache/tenant_cache.go``.
Pure Python (no external LRU dep); asyncio-safe via a lock.
"""

import asyncio
import time
from collections import OrderedDict
from typing import Any, Protocol


class TenantLoader(Protocol):
    async def __call__(self, subdomain: str) -> Any: ...


class _Entry:
    __slots__ = ("expires_at", "value")

    def __init__(self, value: Any, expires_at: float) -> None:
        self.value = value
        self.expires_at = expires_at


class TenantCache:
    """LRU(size) + per-entry TTL cache in front of an async loader."""

    def __init__(self, loader: TenantLoader, size: int = 1000, ttl_seconds: float = 60.0) -> None:
        self._loader = loader
        self._size = size if size > 0 else 1000
        self._ttl = ttl_seconds if ttl_seconds > 0 else 60.0
        self._entries: OrderedDict[str, _Entry] = OrderedDict()
        self._lock = asyncio.Lock()

    async def get_by_subdomain(self, subdomain: str) -> Any:
        """Cache lookup -> TTL check -> loader -> fill (Go parity)."""
        entry = self._entries.get(subdomain)
        if entry is not None:
            if time.monotonic() < entry.expires_at:
                self._entries.move_to_end(subdomain)
                return entry.value
            self._entries.pop(subdomain, None)  # TTL expired

        value = await self._loader(subdomain)
        async with self._lock:
            self._entries[subdomain] = _Entry(value, time.monotonic() + self._ttl)
            self._entries.move_to_end(subdomain)
            while len(self._entries) > self._size:
                self._entries.popitem(last=False)
        return value

    def invalidate(self, subdomain: str) -> None:
        """Evict by subdomain."""
        self._entries.pop(subdomain, None)

    def invalidate_tenant_id(self, tenant_id: str) -> None:
        """Evict every entry whose tenant object has the given id."""
        for key, entry in list(self._entries.items()):
            value_id = getattr(entry.value, "id", None)
            if value_id is not None and str(value_id) == tenant_id:
                self._entries.pop(key, None)

    def __len__(self) -> int:
        return len(self._entries)
