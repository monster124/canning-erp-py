"""Health/liveness/readiness endpoints."""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict[str, str]:
    """Liveness probe: process is up and serving requests."""
    return {"status": "ok"}


@router.get("/ready")
async def ready(request: Request) -> JSONResponse:
    """Readiness probe: registry DB answers SELECT 1 (503 otherwise)."""
    registry = getattr(request.app.state, "registry", None)
    if registry is None:
        return JSONResponse({"status": "registry not configured"}, status_code=503)
    try:
        await registry.ping()
    except Exception:
        return JSONResponse({"status": "registry unavailable"}, status_code=503)
    return JSONResponse({"status": "ok"})
