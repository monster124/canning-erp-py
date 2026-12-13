"""Tenant provisioning use case.

Ported from Go ``internal/application/tenant/provision.go``
(ProvisionUseCase): validate slug, hash admin password, generate DB
password, create database -> migrations -> admin user -> persist registry.
"""

from __future__ import annotations

import re
import secrets
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from canning_erp.domain.security.ports import PasswordEncryptor, PasswordHasher

_SLUG_RE = re.compile(r"^[a-z][a-z0-9_]{4,62}$")
_ALPHABET = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"


def generate_db_password() -> str:
    """Port of Go ``generateDBPassword``: 32 chars from crypto/rand alphabet."""
    return "".join(secrets.choice(_ALPHABET) for _ in range(32))


@dataclass(slots=True, frozen=True)
class ProvisionInput:
    name: str
    slug: str
    admin_email: str
    admin_pass: str
    locale: str = "ru"


@dataclass(slots=True, frozen=True)
class TenantRecord:
    """Registry row payload (tenants + tenant_databases)."""

    name: str
    slug: str
    db_name: str
    db_user: str
    db_password_enc: str
    schema_version: int
    admin_email: str
    locale: str


@dataclass(slots=True, frozen=True)
class ProvisionedTenant:
    id: UUID
    name: str
    slug: str
    db_name: str
    schema_version: int


class DbManager(Protocol):
    """Port of Go ``tenant.DBManager`` (impl: infrastructure.TenantProvisioner)."""

    def create_database(self, db_name: str, password: str) -> None: ...

    def run_migrations(self, db_name: str) -> int: ...

    def create_admin_user(
        self, db_name: str, email: str, password_hash: str, locale: str
    ) -> None: ...


class TenantPersister(Protocol):
    """Port of Go ``tenant.SuperAdminRepository.Create``."""

    def create(self, record: TenantRecord) -> UUID: ...


class ProvisionUseCase:
    def __init__(
        self,
        *,
        db_manager: DbManager,
        persister: TenantPersister,
        hasher: PasswordHasher,
        encryptor: PasswordEncryptor,
    ) -> None:
        self._db_manager = db_manager
        self._persister = persister
        self._hasher = hasher
        self._encryptor = encryptor

    def execute(self, data: ProvisionInput) -> ProvisionedTenant:
        if not _SLUG_RE.fullmatch(data.slug):
            msg = "invalid tenant slug: must match [a-z][a-z0-9_]{4,62}"
            raise ValueError(msg)
        if not data.admin_email or not data.admin_pass:
            msg = "admin email and password are required"
            raise ValueError(msg)

        db_name = f"tenant_{data.slug}"
        password_hash = self._hasher.hash(data.admin_pass)
        db_password = generate_db_password()
        db_password_enc = self._encryptor.encrypt(db_password)

        self._db_manager.create_database(db_name, db_password)
        version = self._db_manager.run_migrations(db_name)
        self._db_manager.create_admin_user(db_name, data.admin_email, password_hash, data.locale)

        record = TenantRecord(
            name=data.name or data.slug,
            slug=data.slug,
            db_name=db_name,
            db_user=f"{db_name}_user",
            db_password_enc=db_password_enc,
            schema_version=version,
            admin_email=data.admin_email,
            locale=data.locale,
        )
        tenant_id = self._persister.create(record)
        return ProvisionedTenant(
            id=tenant_id,
            name=record.name,
            slug=record.slug,
            db_name=db_name,
            schema_version=version,
        )
