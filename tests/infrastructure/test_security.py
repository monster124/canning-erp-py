"""Unit tests for security adapters (P2)."""

from datetime import timedelta
from uuid import uuid4

import pytest

from canning_erp.domain.security.ports import PasswordHasher
from canning_erp.infrastructure.security import AesGcmEncryptor, Argon2Hasher, JWTManager

KEY = "00" * 32


class TestAesGcm:
    def test_roundtrip(self) -> None:
        enc = AesGcmEncryptor(KEY)
        ct = enc.encrypt("s3cret-password")
        assert ct != "s3cret-password"
        assert enc.decrypt(ct) == "s3cret-password"

    def test_unique_nonces(self) -> None:
        enc = AesGcmEncryptor(KEY)
        assert enc.encrypt("x") != enc.encrypt("x")

    def test_wrong_key_fails(self) -> None:
        ct = AesGcmEncryptor(KEY).encrypt("data")
        other = AesGcmEncryptor("11" * 32)
        with pytest.raises(ValueError):
            other.decrypt(ct)

    def test_invalid_key_length(self) -> None:
        with pytest.raises(ValueError):
            AesGcmEncryptor("short")


class TestArgon2:
    def test_hash_verify_roundtrip(self) -> None:
        h = Argon2Hasher()
        encoded = h.hash("correct horse")
        assert encoded.startswith("$argon2id$")
        assert h.verify(encoded, "correct horse")
        assert not h.verify(encoded, "wrong password")

    def test_satisfies_domain_port(self) -> None:
        assert isinstance(Argon2Hasher(), PasswordHasher)


class TestJwt:
    def make(self) -> JWTManager:
        return JWTManager("secret", timedelta(minutes=15), timedelta(days=30))

    def test_tenant_token_roundtrip(self) -> None:
        mgr = self.make()
        tid, uid = uuid4(), uuid4()
        token = mgr.issue_access_token(tid, uid, ["admin"])
        claims = mgr.validate_access_token(token)
        assert claims["tid"] == str(tid)
        assert claims["uid"] == str(uid)
        assert claims["roles"] == ["admin"]
        assert claims["typ"] == "access"

    def test_superadmin_token_roundtrip(self) -> None:
        mgr = self.make()
        sid = uuid4()
        token = mgr.issue_super_admin_access_token(sid, "superadmin")
        claims = mgr.validate_super_admin_access_token(token)
        assert claims["sid"] == str(sid)
        assert claims["scope"] == "superadmin"

    def test_tenant_token_rejected_as_superadmin(self) -> None:
        mgr = self.make()
        token = mgr.issue_access_token(uuid4(), uuid4(), [])
        with pytest.raises(ValueError):
            mgr.validate_super_admin_access_token(token)

    def test_garbage_token_rejected(self) -> None:
        mgr = self.make()
        with pytest.raises(ValueError):
            mgr.validate_access_token("not-a-token")

    def test_refresh_token_entropy_and_expiry(self) -> None:
        pair = self.make().generate_refresh_token()
        assert len(pair.raw) >= 40
        assert pair.expires_at is not None
