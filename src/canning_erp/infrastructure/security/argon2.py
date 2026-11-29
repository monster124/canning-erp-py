"""argon2id password hashing.

Ported from Go ``internal/infrastructure/security/argon2.go``.

Parameters (parity with Go): m=64 MiB, t=3, p=4, salt 16 bytes,
key length 32 bytes. Format: PHC string produced by argon2-cffi
(``$argon2id$v=19$m=...,t=...,p=...$salt$hash``) - the same layout the
Go implementation writes manually.
"""

from argon2 import PasswordHasher as _Argon2PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from canning_erp.domain.security.ports import PasswordHasher


class Argon2Hasher(PasswordHasher):
    """argon2id hasher - NEVER SHA-256 (invariant 7)."""

    def __init__(self) -> None:
        # argon2-cffi defaults: time_cost=3, memory_cost=65536 KiB,
        # parallelism=4, hash_len=32, salt_len=16 - exact Go parity.
        self._ph = _Argon2PasswordHasher()

    def hash(self, password: str) -> str:
        return self._ph.hash(password)

    def verify(self, encoded: str, password: str) -> bool:
        try:
            return self._ph.verify(encoded, password)
        except VerifyMismatchError:
            return False
        except (VerificationError, InvalidHashError):
            return False

    def needs_rehash(self, encoded: str) -> bool:
        """True if the hash was produced with older parameters."""
        try:
            return self._ph.check_needs_rehash(encoded)
        except InvalidHashError:
            return True

