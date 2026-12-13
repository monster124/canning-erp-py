"""Unit tests for the DomainError -> HTTP mapping (no DB, no Docker)."""

import httpx
from fastapi import FastAPI

from canning_erp.domain.inventory.errors import InvalidQuantity
from canning_erp.interfaces.http.app import create_app


def _app_with_boom() -> FastAPI:
    app = create_app()

    @app.get("/_boom-domain")
    async def boom_domain() -> None:
        raise InvalidQuantity("bad qty")

    @app.get("/_boom-unknown")
    async def boom_unknown() -> None:
        raise RuntimeError("secret internals")

    @app.get("/_boom-api")
    async def boom_api() -> None:
        from canning_erp.interfaces.http.errors import ApiError

        raise ApiError(418, "teapot")

    return app


async def test_domain_error_mapped_to_status() -> None:
    app = _app_with_boom()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/_boom-domain")
    assert resp.status_code == 422
    assert resp.json()["error"] == "bad qty"


async def test_unknown_error_is_generic_500() -> None:
    app = _app_with_boom()
    # ServerErrorMiddleware re-raises after sending the 500 response;
    # transport must swallow it and return the response instead.
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/_boom-unknown")
    assert resp.status_code == 500
    body = resp.json()
    assert body["error"] == "internal error"
    assert body["code"] == "internal_error"
    assert "secret" not in resp.text


async def test_api_error_and_request_id_echo() -> None:
    app = _app_with_boom()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/_boom-api", headers={"X-Request-ID": "rid-1"})
    assert resp.status_code == 418
    assert resp.json()["request_id"] == "rid-1"
    assert resp.headers["x-request-id"] == "rid-1"
