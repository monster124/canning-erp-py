"""Application factory for the HTTP interface (composition root)."""

from fastapi import FastAPI

from canning_erp.interfaces.http.errors import register_error_handlers
from canning_erp.interfaces.http.health import router as health_router
from canning_erp.interfaces.http.middleware.request_id import RequestIDMiddleware


def create_app() -> FastAPI:
    """Create the FastAPI application.

    Keeps env-free so smoke tests can build it anywhere; runtime
    components (cache, pool, jwt, checker, registry) are attached via
    configure() by the composition root (P3 part 3).
    """
    app = FastAPI(title="Canning ERP", version="0.1.0")
    register_error_handlers(app)
    app.add_middleware(RequestIDMiddleware)
    app.include_router(health_router)
    return app


def configure(
    app: FastAPI,
    *,
    tenant_cache: object | None = None,
    engine_pool: object | None = None,
    jwt_manager: object | None = None,
    perm_checker: object | None = None,
    registry: object | None = None,
) -> None:
    """Attach runtime components (call once at startup, before serving)."""
    if tenant_cache is not None:
        app.state.tenant_cache = tenant_cache
    if engine_pool is not None:
        app.state.engine_pool = engine_pool
    if jwt_manager is not None:
        app.state.jwt_manager = jwt_manager
    if perm_checker is not None:
        app.state.perm_checker = perm_checker
    if registry is not None:
        app.state.registry = registry
