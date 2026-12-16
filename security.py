from __future__ import annotations

import hashlib
import hmac
import os

from interfaces import PasswordHasher


class Pbkdf2PasswordHasher(PasswordHasher):
    def __init__(self, iterations: int = 200_000) -> None:
        self._iterations = iterations

    def hash_password(self, plain_password: str) -> tuple[str, str]:
        salt = os.urandom(16).hex()
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            plain_password.encode("utf-8"),
            salt.encode("utf-8"),
            self._iterations,
        ).hex()
        return digest, salt

    def verify(self, plain_password: str, password_hash: str, password_salt: str) -> bool:
        expected = hashlib.pbkdf2_hmac(
            "sha256",
            plain_password.encode("utf-8"),
            password_salt.encode("utf-8"),
            self._iterations,
        ).hex()
        return hmac.compare_digest(expected, password_hash)


class FastTestHasher(PasswordHasher):
    """Lightweight salted SHA-256 hasher to keep unit/acceptance tests fast."""

    def hash_password(self, plain_password: str) -> tuple[str, str]:
        salt = os.urandom(8).hex()
        digest = hashlib.sha256(f"{salt}:{plain_password}".encode("utf-8")).hexdigest()
        return digest, salt

    def verify(self, plain_password: str, password_hash: str, password_salt: str) -> bool:
        expected = hashlib.sha256(f"{password_salt}:{plain_password}".encode("utf-8")).hexdigest()
        return hmac.compare_digest(expected, password_hash)
