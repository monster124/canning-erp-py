"""Unit tests for application settings."""

import pytest

from canning_erp.infrastructure.config import Settings


def test_settings_defaults() -> None:
    s = Settings(
        super_admin_dsn="postgresql+asyncpg://u:p@localhost:5432/m",
        encryption_key="00" * 32,
        jwt_secret="s",
    )
    assert s.access_ttl.total_seconds() == 15 * 60
    assert s.refresh_ttl.days == 30
    assert s.tenant_cache_size == 1000
    assert s.tenant_cache_ttl.total_seconds() == 60
    assert s.rate_limit_requests_per_min == 120
    assert s.rate_limit_login_per_min == 10


def test_settings_requires_64_hex_key() -> None:
    with pytest.raises(ValueError):
        Settings(
            super_admin_dsn="postgresql+asyncpg://u:p@localhost:5432/m",
            encryption_key="short",
            jwt_secret="s",
        )
