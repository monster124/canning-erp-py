"""X-Request-ID middleware (port of Go middleware/requestid.go).

Pure ASGI (not BaseHTTPMiddleware) so the request contextvar lives in
the same task as the endpoint. Accepts an incoming X-Request-ID,
otherwise generates one; always echoes it in the response.
"""

import uuid

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Receive, Scope, Send

from canning_erp.interfaces.http.context import reset_request_id, set_request_id


class RequestIDMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming = Headers(scope=scope).get("x-request-id")
        rid = incoming or uuid.uuid4().hex
        token = set_request_id(rid)

        async def send_with_request_id(message: object) -> None:
            if isinstance(message, dict) and message.get("type") == "http.response.start":
                MutableHeaders(scope=message).append("x-request-id", rid)
            await send(message)  # type: ignore[arg-type]

        try:
            await self.app(scope, receive, send_with_request_id)
        finally:
            reset_request_id(token)
