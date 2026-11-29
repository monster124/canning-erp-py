"""JWT access tokens (tenant + superadmin scopes).

Ported from Go ``internal/infrastructure/security/jwt.go`` and
``jwt_superadmin.go``.

- HS256 with algorithm-confusion protection (only HMAC accepted).
- Tenant token claims: tid (tenant), uid (user), roles, typ=access.
- Superadmin token claims: sid, scope=superadmin, role, typ=access.
- Refresh tokens are CSPRNG (256 bit), stored server-side as SHA-256.
"""

import base64
import os
import uuid as uuid_lib
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import jwt

from canning_erp.domain.security.ports import RefreshTokenPair, TokenIssuer

_ISSUER = "canning-erp"
_SUPERADMIN_SCOPE = "superadmin"


class JWTManager(TokenIssuer):
    """HS256 token manager for tenant and superadmin domains."""

    def __init__(self, secret: str, access_ttl: timedelta, refresh_ttl: timedelta) -> None:
        self._secret = secret
        self._access_ttl = access_ttl
        self._refresh_ttl = refresh_ttl if refresh_ttl > timedelta(0) else timedelta(days=30)

    # --- tenant tokens ---

    def issue_access_token(self, tenant_id: UUID, user_id: UUID, roles: list[str]) -> str:
        now = datetime.now(UTC)
        payload: dict[str, Any] = {
            "iss": _ISSUER,
            "sub": str(user_id),
            "iat": now,
            "exp": now + self._access_ttl,
            "jti": str(uuid_lib.uuid4()),
            "tid": str(tenant_id),
            "uid": str(user_id),
            "roles": roles,
            "typ": "access",
        }
        return jwt.encode(payload, self._secret, algorithm="HS256")

    def validate_access_token(self, token: str) -> dict[str, Any]:
        payload = self._decode(token)
        if payload.get("typ") != "access":
            msg = "wrong token type"
            raise ValueError(msg)
        if "tid" not in payload or "uid" not in payload:
            msg = "missing tenant/user claims"
            raise ValueError(msg)
        return payload

    # --- superadmin tokens ---

    def issue_super_admin_access_token(self, super_admin_id: UUID, role: str) -> str:
        now = datetime.now(UTC)
        payload: dict[str, Any] = {
            "iss": _ISSUER,
            "sub": str(super_admin_id),
            "iat": now,
            "exp": now + self._access_ttl,
            "jti": str(uuid_lib.uuid4()),
            "sid": str(super_admin_id),
            "scope": _SUPERADMIN_SCOPE,
            "role": role,
            "typ": "access",
        }
        return jwt.encode(payload, self._secret, algorithm="HS256")

    def validate_super_admin_access_token(self, token: str) -> dict[str, Any]:
        payload = self._decode(token)
        if payload.get("typ") != "access":
            msg = "wrong token type"
            raise ValueError(msg)
        if payload.get("scope") != _SUPERADMIN_SCOPE:
            msg = "token is not a superadmin token"
            raise ValueError(msg)
        if not payload.get("sid"):
            msg = "missing super admin id"
            raise ValueError(msg)
        return payload

    # --- refresh tokens ---

    def generate_refresh_token(self) -> RefreshTokenPair:
        raw = base64.urlsafe_b64encode(os.urandom(32)).decode("ascii").rstrip("=")
        expires_at = datetime.now(UTC) + self._refresh_ttl
        return RefreshTokenPair(raw, expires_at)

    # --- internals ---

    def _decode(self, token: str) -> dict[str, Any]:
        try:
            # algorithms whitelist protects against algorithm confusion
            return jwt.decode(token, self._secret, algorithms=["HS256"], issuer=_ISSUER)
        except jwt.PyJWTError as exc:
            msg = f"parse token: {exc}"
            raise ValueError(msg) from exc
