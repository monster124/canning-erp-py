"""AES-256-GCM string encryption.

Ported from Go ``internal/infrastructure/security/aes-gcm.go``.

Key: 64 hex chars (32 bytes) from ``ENCRYPTION_KEY``.
Format: base64(nonce[12] || ciphertext+tag) - RawStdEncoding in Go
(no '=' padding); the same encoding is used here for cross-compatibility.
"""

import base64
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from canning_erp.domain.security.ports import PasswordEncryptor

_NONCE_SIZE = 12


def _b64_encode(data: bytes) -> str:
    """base64 without padding (Go RawStdEncoding parity)."""
    return base64.b64encode(data).decode("ascii").rstrip("=")


def _b64_decode(data: str) -> bytes:
    """base64 decode tolerating missing padding."""
    return base64.b64decode(data + "=" * (-len(data) % 4))


class AesGcmEncryptor(PasswordEncryptor):
    """AES-256-GCM encryptor satisfying the domain port."""

    def __init__(self, hex_key: str) -> None:
        if len(hex_key) != 64:
            msg = f"encryption key must be 64 hex chars (32 bytes), got {len(hex_key)} chars"
            raise ValueError(msg)
        try:
            key = bytes.fromhex(hex_key)
        except ValueError as exc:
            msg = f"decode encryption key hex: {exc}"
            raise ValueError(msg) from exc
        self._aead = AESGCM(key)

    def encrypt(self, plaintext: str) -> str:
        nonce = os.urandom(_NONCE_SIZE)
        sealed = self._aead.encrypt(nonce, plaintext.encode("utf-8"), None)
        return _b64_encode(nonce + sealed)

    def decrypt(self, ciphertext: str) -> str:
        try:
            data = _b64_decode(ciphertext)
        except Exception as exc:
            msg = f"decode base64: {exc}"
            raise ValueError(msg) from exc
        if len(data) < _NONCE_SIZE:
            msg = f"ciphertext too short: {len(data)} bytes"
            raise ValueError(msg)
        nonce, ct = data[:_NONCE_SIZE], data[_NONCE_SIZE:]
        try:
            plaintext = self._aead.decrypt(nonce, ct, None)
        except Exception as exc:
            msg = f"decrypt (wrong key or corrupted data): {exc}"
            raise ValueError(msg) from exc
        return plaintext.decode("utf-8")
