"""Security ports (implemented by infrastructure adapters).

Ported from Go ``internal/domain/tenant/ports.go`` (PasswordHasher,
PasswordEncryptor) and the TokenIssuer/TokenStore usage in auth
use-cases (``internal/application/auth``).
"""

from abc import ABC, abstractmethod
from datetime import datetime
from uuid import UUID


class PasswordHasher(ABC):
    """Password hashing port (argon2id in infrastructure)."""

    @abstractmethod
    def hash(self, password: str) -> str:
        """Hash a plaintext password (PHC string format)."""

    @abstractmethod
    def verify(self, encoded: str, password: str) -> bool:
        """Constant-time verification; False on any mismatch/format error."""


class PasswordEncryptor(ABC):
    """Symmetric encryption port for secrets at rest (AES-256-GCM)."""

    @abstractmethod
    def encrypt(self, plaintext: str) -> str:
        """Encrypt a string; returns base64(nonce || ciphertext+tag)."""

    @abstractmethod
    def decrypt(self, ciphertext: str) -> str:
        """Decrypt; raises on wrong key or corrupted data."""


class RefreshTokenPair:
    """Raw refresh token for the client + expiry (server stores SHA-256)."""

    __slots__ = ("expires_at", "raw")

    def __init__(self, raw: str, expires_at: datetime) -> None:
        self.raw = raw
        self.expires_at = expires_at


class TokenIssuer(ABC):
    """Access/refresh token issuance port."""

    @abstractmethod
    def issue_access_token(self, tenant_id: UUID, user_id: UUID, roles: list[str]) -> str:
        """Short-lived signed access token bound to the tenant."""

    @abstractmethod
    def generate_refresh_token(self) -> RefreshTokenPair:
        """CSPRNG refresh token (256 bits of entropy) + expiry."""
