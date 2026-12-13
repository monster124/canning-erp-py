"""Single mapping point: domain errors -> HTTP (port of Go http/errors.go).

Rules (parity with Go RespondError):
1. Known domain error -> mapped status + err message (safe: we wrote it).
2. Anything else -> 500 + generic body; details only in logs.
"""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from canning_erp.domain.errors import DomainError
from canning_erp.domain.inventory.errors import (
    DocAlreadyCancelled,
    DocAlreadyConfirmed,
    DocNotFound,
    FEFOAllLotsBlocked,
    FEFOAllLotsExpired,
    FEFOInsufficientStock,
    FEFOLotBlocked,
    FEFOLotExpired,
    FEFOLotInsufficient,
    FEFOLotNotFound,
    InsufficientStock,
    InvalidQuantity,
    LotBlocked,
    LotNotFound,
    TransferSameLocation,
)
from canning_erp.domain.uom.errors import IncompatibleCategories
from canning_erp.interfaces.http.context import get_request_id

logger = logging.getLogger("canning_erp.http")

#: Exact exception class -> status (nearest registered ancestor wins).
_STATUS_BY_CLASS: dict[type[Exception], int] = {
    # 404
    LotNotFound: 404,
    DocNotFound: 404,
    # 409
    DocAlreadyConfirmed: 409,
    DocAlreadyCancelled: 409,
    # 422 (business rules)
    InsufficientStock: 422,
    LotBlocked: 422,
    InvalidQuantity: 422,
    TransferSameLocation: 422,
    FEFOInsufficientStock: 422,
    FEFOAllLotsExpired: 422,
    FEFOAllLotsBlocked: 422,
    FEFOLotExpired: 422,
    FEFOLotBlocked: 422,
    FEFOLotInsufficient: 422,
    IncompatibleCategories: 422,
    # PORT-DECISION: FEFOLotNotFound is absent from the Go mapping table;
    # mapped to 404 instead of falling through to 500.
    FEFOLotNotFound: 404,
}


class ApiError(Exception):
    """Controlled HTTP error raised by middleware/dependencies (Go writeError)."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


def http_status_for(exc: Exception) -> int:
    for klass in type(exc).__mro__:
        if klass in _STATUS_BY_CLASS:
            return _STATUS_BY_CLASS[klass]
    return 500


def _body(message: str, *, code: str | None = None) -> dict[str, str]:
    body: dict[str, str] = {"error": message}
    if code:
        body["code"] = code
    rid = get_request_id()
    if rid:
        body["request_id"] = rid
    return body


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(_body(exc.message), status_code=exc.status)

    @app.exception_handler(DomainError)
    async def _domain_error(request: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(_body(str(exc)), status_code=http_status_for(exc))

    @app.exception_handler(StarletteHTTPException)
    async def _http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        # Go 404 fallback body is {"error": "route not found"}; FastAPI detail
        # is used here so route 404s keep the same shape.
        return JSONResponse(
            _body(str(exc.detail)), status_code=exc.status_code, headers=exc.headers
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(_body("invalid request body"), status_code=422)

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        # Never leak internals (invariant 9): full error only to the log.
        logger.exception(
            "internal error",
            extra={
                "request_id": get_request_id(),
                "method": request.method,
                "path": request.url.path,
            },
        )
        return JSONResponse(_body("internal error", code="internal_error"), status_code=500)
