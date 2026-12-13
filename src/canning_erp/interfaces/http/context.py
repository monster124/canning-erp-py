from contextvars import ContextVar
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncEngine

_request_id: ContextVar[str] = ContextVar("request_id", default="")
_tenant_id: ContextVar[UUID | None] = ContextVar("tenant_id", default=None)
_tenant_code: ContextVar[str | None] = ContextVar("tenant_code", default=None)
_tenant_locale: ContextVar[str | None] = ContextVar("tenant_locale", default=None)
_tenant_engine: ContextVar[AsyncEngine | None] = ContextVar("tenant_engine", default=None)
_user_id: ContextVar[UUID | None] = ContextVar("user_id", default=None)
_roles: ContextVar[tuple[str, ...]] = ContextVar("roles", default=())


def set_request_id(value: str) -> object:
    return _request_id.set(value)


def reset_request_id(token: object) -> None:
    _request_id.reset(token)  # type: ignore[arg-type]


def get_request_id() -> str:
    return _request_id.get()


def bind_tenant(tenant_id: UUID, code: str, locale: str, engine: AsyncEngine | None) -> None:
    _tenant_id.set(tenant_id)
    _tenant_code.set(code)
    _tenant_locale.set(locale)
    _tenant_engine.set(engine)


def bind_user(user_id: UUID, roles: tuple[str, ...]) -> None:
    _user_id.set(user_id)
    _roles.set(roles)


def get_tenant_id() -> UUID | None:
    return _tenant_id.get()


def get_tenant_code() -> str | None:
    return _tenant_code.get()


def get_tenant_locale() -> str | None:
    return _tenant_locale.get()


def get_tenant_engine() -> AsyncEngine | None:
    return _tenant_engine.get()


def get_user_id() -> UUID | None:
    return _user_id.get()


def get_roles() -> tuple[str, ...]:
    return _roles.get()
