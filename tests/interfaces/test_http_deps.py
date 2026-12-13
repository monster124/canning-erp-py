"""Unit tests for tenant-resolver / auth / rbac dependencies (fakes only)."""

from datetime import timedelta
from uuid import uuid4

import httpx
from fastapi import Depends, FastAPI

from canning_erp.infrastructure.cache.tenant_cache import TenantCache
from canning_erp.infrastructure.database.registry import TenantInfo, TenantNotFound
from canning_erp.infrastructure.security.jwt import JWTManager
from canning_erp.interfaces.http.app import create_app
from canning_erp.interfaces.http.context import get_tenant_engine
from canning_erp.interfaces.http.deps import (
    AuthUser,
    current_user,
    require_permission,
    resolve_tenant,
)

TENANT = TenantInfo(id=uuid4(), code="alpha", status="active", default_locale="ru")
OTHER_TENANT_ID = uuid4()


class FakeLoader:
    def __init__(self, tenants: dict[str, TenantInfo]) -> None:
        self.tenants = tenants
        self.calls = 0

    async def __call__(self, subdomain: str) -> TenantInfo:
        self.calls += 1
        tenant = self.tenants.get(subdomain)
        if tenant is None:
            raise TenantNotFound(subdomain)
        return tenant


class FakePool:
    def __init__(self, fail_times: int = 0) -> None:
        self.calls = 0
        self.fail_times = fail_times

    async def get_engine(self, tenant_id: object) -> object:
        self.calls += 1
        if self.calls <= self.fail_times:
            raise RuntimeError("boom")
        return object()


class FakeChecker:
    def __init__(self, allowed: bool) -> None:
        self.allowed = allowed
        self.denied: list[tuple[str, str]] = []

    async def has_permission(self, user_id: object, code: str) -> bool:
        return self.allowed

    async def log_denied(self, user_id: object, code: str, client_ip: str) -> None:
        self.denied.append((code, client_ip))


def _make_app(
    tenants: dict[str, TenantInfo],
    *,
    fail_times: int = 0,
    allowed: bool = True,
) -> tuple[FastAPI, FakePool, FakeChecker]:
    app = create_app()
    loader = FakeLoader(tenants)
    pool = FakePool(fail_times=fail_times)
    checker = FakeChecker(allowed=allowed)
    app.state.tenant_cache = TenantCache(loader)
    app.state.engine_pool = pool
    app.state.jwt_manager = JWTManager("unit-test-secret-0123456789abcdef0123456789abcdef", timedelta(minutes=15), timedelta(days=30))
    app.state.perm_checker = checker

    @app.get("/_probe")
    async def probe(tenant: object = Depends(resolve_tenant)) -> dict[str, object]:
        return {"tenant": TENANT.code, "has_engine": get_tenant_engine() is not None}

    @app.get("/_me")
    async def me(user: AuthUser = Depends(current_user)) -> dict[str, object]:
        return {"uid": str(user.id), "roles": list(user.roles)}

    @app.get("/_guarded")
    async def guarded(_=Depends(require_permission("admin.users.read"))) -> dict[str, bool]:
        return {"ok": True}

    return app, pool, checker


def _client(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        headers={"X-Tenant-Code": "alpha"},
    )


def _token(app: FastAPI, tenant_id: object, user_id: object | None = None) -> str:
    jwt_manager: JWTManager = app.state.jwt_manager
    return jwt_manager.issue_access_token(tenant_id, user_id or uuid4(), ["admin"])


async def test_resolver_paths() -> None:
    app, pool, _ = _make_app({"alpha": TENANT})

    async with _client(app) as client:
        # no subdomain/header -> 400
        client.headers.pop("X-Tenant-Code")
        resp = await client.get("/_probe")
        assert resp.status_code == 400
        assert resp.json()["error"] == "tenant subdomain not found"

        # unknown -> 404
        resp = await client.get("/_probe", headers={"X-Tenant-Code": "ghost"})
        assert resp.status_code == 404

        # suspended -> 403
        suspended = TenantInfo(id=uuid4(), code="beta", status="suspended", default_locale="ru")
        app.state.tenant_cache = TenantCache(FakeLoader({"alpha": TENANT, "beta": suspended}))
        resp = await client.get("/_probe", headers={"X-Tenant-Code": "beta"})
        assert resp.status_code == 403

        # happy path: header fallback, context bound
        client.headers["X-Tenant-Code"] = "alpha"
        resp = await client.get("/_probe")
        assert resp.status_code == 200
        assert resp.json() == {"tenant": "alpha", "has_engine": True}
        assert pool.calls == 1


async def test_resolver_pool_retry_once_then_fail() -> None:
    app, pool, _ = _make_app({"alpha": TENANT}, fail_times=1)
    async with _client(app) as client:
        resp = await client.get("/_probe")
        assert resp.status_code == 200  # invalidate + one retry succeeded
        assert pool.calls == 2

    app, pool, _ = _make_app({"alpha": TENANT}, fail_times=99)
    async with _client(app) as client:
        resp = await client.get("/_probe")
        assert resp.status_code == 500
        assert resp.json()["error"] == "failed to connect to tenant database"


async def test_auth_paths() -> None:
    app, _, _ = _make_app({"alpha": TENANT})
    async with _client(app) as client:
        resp = await client.get("/_me")
        assert resp.status_code == 401
        assert resp.json()["error"] == "missing bearer token"

        resp = await client.get("/_me", headers={"Authorization": "Bearer garbage"})
        assert resp.status_code == 401

        mismatch = _token(app, OTHER_TENANT_ID)
        resp = await client.get("/_me", headers={"Authorization": f"Bearer {mismatch}"})
        assert resp.status_code == 403
        assert resp.json()["error"] == "token tenant mismatch"

        good = _token(app, TENANT.id, uuid4())
        resp = await client.get("/_me", headers={"Authorization": f"Bearer {good}"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["roles"] == ["admin"]


async def test_rbac_paths() -> None:
    app, _, checker = _make_app({"alpha": TENANT}, allowed=False)
    good = _token(app, TENANT.id)
    async with _client(app) as client:
        resp = await client.get("/_guarded", headers={"Authorization": f"Bearer {good}"})
        assert resp.status_code == 403
        assert resp.json()["error"] == "permission denied: admin.users.read"
        assert checker.denied and checker.denied[0][0] == "admin.users.read"

    app, _, checker = _make_app({"alpha": TENANT}, allowed=True)
    good = _token(app, TENANT.id)
    async with _client(app) as client:
        resp = await client.get("/_guarded", headers={"Authorization": f"Bearer {good}"})
        assert resp.status_code == 200
