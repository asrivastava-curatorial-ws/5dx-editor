"""Authentication primitives: passwords, session tokens, roles, device keys."""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
import time
from enum import IntEnum
from pathlib import Path

from .protocol import PROTOCOL_ID

_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1


class Role(IntEnum):
    """Ordered roles: each role includes the permissions of the roles below it."""

    VIEWER = 10
    OPERATOR = 20
    TECHNICIAN = 30
    ADMIN = 40

    @classmethod
    def parse(cls, value: str) -> Role:
        try:
            return cls[value.strip().upper()]
        except KeyError as exc:
            raise ValueError(f"unknown role {value!r} (use ADMIN, OPERATOR, TECHNICIAN or VIEWER)") from exc


def hash_password(password: str) -> str:
    if len(password) < 8:
        raise ValueError("password must be at least 8 characters")
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P, dklen=32)
    salt_b64 = base64.b64encode(salt).decode()
    hash_b64 = base64.b64encode(digest).decode()
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${salt_b64}${hash_b64}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt_b64, hash_b64 = stored.split("$")
        if scheme != "scrypt":
            return False
        expected = base64.b64decode(hash_b64)
        digest = hashlib.scrypt(
            password.encode("utf-8"),
            salt=base64.b64decode(salt_b64),
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(expected),
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(digest, expected)


def new_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class SecretStore:
    """Holds the installation master secret (data_dir/secret.key, mode 0600)."""

    def __init__(self, data_dir: Path) -> None:
        self.path = data_dir / "secret.key"
        if not self.path.exists():
            data_dir.mkdir(parents=True, exist_ok=True)
            fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w") as fh:
                fh.write(secrets.token_hex(32))
        self._secret = bytes.fromhex(self.path.read_text().strip())
        if len(self._secret) < 16:
            raise RuntimeError(f"{self.path} is too short; delete it to regenerate")

    def device_key(self, device_id: str) -> str:
        """Per-device pre-shared key, derived from the master secret (see ADMIN_GUIDE.md)."""
        return hmac.new(self._secret, f"device-key|{device_id}".encode(), hashlib.sha256).hexdigest()[:40]


def device_mac(device_key: str, device_id: str, nonce: str) -> str:
    message = f"{PROTOCOL_ID}|{device_id}|{nonce}".encode()
    return hmac.new(device_key.encode("utf-8"), message, hashlib.sha256).hexdigest()


def verify_device_mac(device_key: str, device_id: str, nonce: str, mac: str) -> bool:
    return hmac.compare_digest(device_mac(device_key, device_id, nonce), mac.lower())


class LoginThrottle:
    """Locks a username after repeated failed logins."""

    def __init__(self, max_failures: int, lockout_seconds: float) -> None:
        self.max_failures = max_failures
        self.lockout_seconds = lockout_seconds
        self._failures: dict[str, tuple[int, float]] = {}

    def locked(self, username: str) -> float:
        count, until = self._failures.get(username.lower(), (0, 0.0))
        remaining = until - time.monotonic()
        return remaining if count >= self.max_failures and remaining > 0 else 0.0

    def failure(self, username: str) -> None:
        key = username.lower()
        count, until = self._failures.get(key, (0, 0.0))
        if until and time.monotonic() > until:
            count = 0
        count += 1
        self._failures[key] = (count, time.monotonic() + self.lockout_seconds)

    def success(self, username: str) -> None:
        self._failures.pop(username.lower(), None)
