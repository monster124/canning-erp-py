"""Unit tests for the tenant LRU+TTL cache."""

from canning_erp.infrastructure.cache.tenant_cache import TenantCache


class FakeTenant:
    def __init__(self, tenant_id: str, slug: str) -> None:
        self.id = tenant_id
        self.slug = slug


def make_loader(calls: list[str], tenants: dict[str, FakeTenant]):
    async def loader(subdomain: str) -> FakeTenant:
        calls.append(subdomain)
        return tenants[subdomain]

    return loader


async def test_hit_does_not_call_loader() -> None:
    calls: list[str] = []
    tenants = {"alpha": FakeTenant("t1", "alpha")}
    cache = TenantCache(make_loader(calls, tenants))
    t1 = await cache.get_by_subdomain("alpha")
    t2 = await cache.get_by_subdomain("alpha")
    assert t1 is t2
    assert calls == ["alpha"]


async def test_ttl_expiry_reloads() -> None:
    import asyncio

    calls: list[str] = []
    tenants = {"alpha": FakeTenant("t1", "alpha")}
    cache = TenantCache(make_loader(calls, tenants), ttl_seconds=0.01)
    await cache.get_by_subdomain("alpha")
    await asyncio.sleep(0.02)
    await cache.get_by_subdomain("alpha")
    assert calls == ["alpha", "alpha"]


async def test_lru_eviction() -> None:
    calls: list[str] = []
    tenants = {s: FakeTenant(f"t-{s}", s) for s in ("a", "b", "c")}
    cache = TenantCache(make_loader(calls, tenants), size=2)
    await cache.get_by_subdomain("a")
    await cache.get_by_subdomain("b")
    await cache.get_by_subdomain("c")  # evicts "a"
    assert len(cache) == 2
    await cache.get_by_subdomain("a")  # reload
    assert calls.count("a") == 2


async def test_invalidate() -> None:
    calls: list[str] = []
    tenants = {"alpha": FakeTenant("t1", "alpha")}
    cache = TenantCache(make_loader(calls, tenants))
    await cache.get_by_subdomain("alpha")
    cache.invalidate("alpha")
    await cache.get_by_subdomain("alpha")
    assert calls == ["alpha", "alpha"]


async def test_invalidate_tenant_id() -> None:
    calls: list[str] = []
    tenants = {"alpha": FakeTenant("t1", "alpha")}
    cache = TenantCache(make_loader(calls, tenants))
    await cache.get_by_subdomain("alpha")
    cache.invalidate_tenant_id("t1")
    await cache.get_by_subdomain("alpha")
    assert calls == ["alpha", "alpha"]
