"""Tenant/auth/RBAC dependencies (port of Go tenant_resolver/auth/rbac).

Go composes middleware chains (protectedChain = resolver + auth); the
FastAPI equivalent is dependency chaining: current_user() itself depends
on resolve_tenant(), so the order is guaranteed for protected routes.
"""

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncEngine

from canning_erp.interfaces.http.context import (
    bind_tenant,
    bind_user,
    get_tenant_id,
)
from canning_erp.interfaces.http.errors import ApiError

_bearer = HTTPBearer(auto_error=False)

_STATUS_ACTIVE = "active"


@dataclass(frozen=True, slots=True)
class AuthUser:
    id: UUID
    roles: tuple[str, ...]


class _ResolverState(Protocol):
    tenant_cache: object  # TenantCache
    engine_pool: object  # TenantEnginePool-compatible (get_engine)


def _extract_subdomain(request: Request) -> str:
    host = request.headers.get("host", "")
    if ":" in host:
        host = host.rsplit(":", 1)[0]
    parts = host.split(".")
    if len(parts) < 3:
        # Fallback for API clients without a subdomain (Go parity).
        return request.headers.get("x-tenant-code", "")
    return parts[0]


async def resolve_tenant(request: Request) -> object:
    """Resolve tenant by subdomain, connect its engine, bind the context.

    Port of Go TenantResolver: cache lookup -> active check -> pool;
    on pool failure invalidate the cache and retry ONCE with fresh data.
    """
    state = request.app.state
    subdomain = _extract_subdomain(request)
    if not subdomain:
        raise ApiError(400, "tenant subdomain not found")

    try:
        tenant = await state.tenant_cache.get_by_subdomain(subdomain)
    except LookupError as exc:  # TenantNotFound and subclasses
        raise ApiError(404, "tenant not found") from exc
    except Exception as exc:
        raise ApiError(500, "failed to resolve tenant") from exc

    if tenant.status != _STATUS_ACTIVE:
        raise ApiError(403, "tenant is not active")

    tenant_id = tenant.id if isinstance(tenant.id, UUID) else UUID(str(tenant.id))

    try:
        engine = await state.engine_pool.get_engine(tenant_id)
    except Exception:
        state.tenant_cache.invalidate(subdomain)
        try:
            tenant = await state.tenant_cache.get_by_subdomain(subdomain)
        except Exception as exc:
            raise ApiError(500, "failed to resolve tenant") from exc
        if tenant.status != _STATUS_ACTIVE:
            raise ApiError(403, "tenant is not active") from None
        try:
            engine = await state.engine_pool.get_engine(tenant_id)
        except Exception as exc:
            raise ApiError(500, "failed to connect to tenant database") from exc

    bind_tenant(tenant_id, tenant.code, tenant.default_locale, engine)
    return tenant


async def current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    _tenant: object = Depends(resolve_tenant),
) -> AuthUser:
    """Validate the bearer token against the resolved tenant (Go Auth).

    Go's uuid.Nil check collapses here: superadmin tokens carry no tid,
    so validate_access_token already rejects them (missing claims).
    """
    if credentials is None:
        raise ApiError(401, "missing bearer token")
    jwt_manager = request.app.state.jwt_manager
    try:
        claims = jwt_manager.validate_access_token(credentials.credentials)
    except ValueError as exc:
        raise ApiError(401, "invalid or expired token") from exc

    token_tenant_id = UUID(claims["tid"])
    resolved = get_tenant_id()
    if resolved is None or resolved != token_tenant_id:
        raise ApiError(403, "token tenant mismatch")

    user_id = UUID(claims["uid"])
    roles = tuple(claims.get("roles", []))
    bind_user(user_id, roles)
    return AuthUser(id=user_id, roles=roles)


class PermissionChecker(Protocol):
    """Port of Go user.PermissionChecker (impl lands with the user repo)."""

    async def has_permission(self, user_id: UUID, code: str) -> bool: ...

    async def log_denied(self, user_id: UUID, code: str, client_ip: str) -> None: ...


def require_permission(code: str):
    """Port of Go rbac.RequirePermission: audit denial, then 403."""

    async def dep(request: Request, user: AuthUser = Depends(current_user)) -> None:
        checker: PermissionChecker | None = getattr(request.app.state, "perm_checker", None)
        if checker is None:
            raise ApiError(500, "permission checker not configured")
        allowed = await checker.has_permission(user.id, code)
        if not allowed:
            client_ip = request.client.host if request.client else ""
            await checker.log_denied(user.id, code, client_ip)
            raise ApiError(403, f"permission denied: {code}")

    return dep


__all__ = [
    "AsyncEngine",
    "AuthUser",
    "PermissionChecker",
    "current_user",
    "require_permission",
    "resolve_tenant",
]
