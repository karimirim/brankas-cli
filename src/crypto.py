"""Cryptographic primitives used by Brankas CLI.

The module deliberately wraps trusted library implementations instead of
implementing cryptographic algorithms:

* Argon2id (``argon2-cffi``) derives the 256-bit master key from the master
  password and a random per-vault salt.
* AES-256-GCM (``cryptography``) provides confidentiality and authenticity.
* HMAC-SHA256 (``cryptography``/``hashlib``) provides a keyed vault
  fingerprint.

Security rules for callers:

* Use a fresh, unpredictable 96-bit nonce for every AES-GCM encryption.
* Never write the master password, derived key, or plaintext entries to disk
  or to logs.
* Treat authentication failures uniformly; do not reveal whether the password,
  ciphertext, tag, or header was the failing input.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from dataclasses import dataclass

from argon2.low_level import Type, hash_secret_raw
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

SALT_SIZE = 16
KEY_SIZE = 32
NONCE_SIZE = 12
GCM_TAG_SIZE = 16

MIN_TIME_COST = 1
MAX_TIME_COST = 10
MIN_MEMORY_COST_KIB = 8 * 1024
MAX_MEMORY_COST_KIB = 1024 * 1024
MIN_PARALLELISM = 1
MAX_PARALLELISM = 16


def _env_int(name: str, default: int, minimum: int, maximum: int) -> int:
    """Read a bounded integer environment variable with a clear error."""
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer, got {raw!r}") from exc
    if not minimum <= value <= maximum:
        raise ValueError(
            f"{name} must be between {minimum} and {maximum}, got {value}"
        )
    return value


# Argon2id parameters. These are initial defaults and must be validated with a
# real benchmark on the target machine before being reported as final values.
ARGON2_TIME_COST = _env_int("BRANKAS_ARGON2_TIME_COST", 3, MIN_TIME_COST, MAX_TIME_COST)
ARGON2_MEMORY_COST_KIB = _env_int(
    "BRANKAS_ARGON2_MEMORY_COST_KIB",
    65536,
    MIN_MEMORY_COST_KIB,
    MAX_MEMORY_COST_KIB,
)
ARGON2_PARALLELISM = _env_int(
    "BRANKAS_ARGON2_PARALLELISM",
    4,
    MIN_PARALLELISM,
    MAX_PARALLELISM,
)


@dataclass(frozen=True, slots=True)
class EncryptedBlob:
    """An AES-256-GCM nonce and ciphertext.

    ``ciphertext`` includes the GCM authentication tag as produced by the
    ``cryptography`` AEAD API. The nonce must never be reused with the same
    key.
    """

    nonce: bytes
    ciphertext: bytes


def _validate_key(key: bytes) -> None:
    """Raise ``ValueError`` unless ``key`` is a 32-byte AES-256 key."""
    if not isinstance(key, bytes):
        raise TypeError("key must be bytes")
    if len(key) != KEY_SIZE:
        raise ValueError(f"key must be exactly {KEY_SIZE} bytes")


def _validate_associated_data(associated_data: bytes | None) -> None:
    """Raise ``TypeError`` for invalid associated data."""
    if associated_data is not None and not isinstance(associated_data, bytes):
        raise TypeError("associated_data must be bytes or None")


def _validate_argon2_parameters(
    time_cost: int,
    memory_cost_kib: int,
    parallelism: int,
) -> None:
    """Validate Argon2id parameters to avoid accidental resource exhaustion."""
    checks = (
        ("time_cost", time_cost, MIN_TIME_COST, MAX_TIME_COST),
        (
            "memory_cost_kib",
            memory_cost_kib,
            MIN_MEMORY_COST_KIB,
            MAX_MEMORY_COST_KIB,
        ),
        ("parallelism", parallelism, MIN_PARALLELISM, MAX_PARALLELISM),
    )
    for name, value, minimum, maximum in checks:
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f"{name} must be an integer")
        if not minimum <= value <= maximum:
            raise ValueError(
                f"{name} must be between {minimum} and {maximum}, got {value}"
            )


def generate_salt(length: int = SALT_SIZE) -> bytes:
    """Return a cryptographically secure random salt of ``length`` bytes.

    Args:
        length: Number of random bytes to generate. Must be positive.

    Raises:
        TypeError: If ``length`` is not an integer.
        ValueError: If ``length`` is not positive.
    """
    if isinstance(length, bool) or not isinstance(length, int):
        raise TypeError("length must be an integer")
    if length <= 0:
        raise ValueError("length must be positive")
    return secrets.token_bytes(length)


def derive_master_key(
    master_password: str,
    salt: bytes,
    *,
    time_cost: int = ARGON2_TIME_COST,
    memory_cost_kib: int = ARGON2_MEMORY_COST_KIB,
    parallelism: int = ARGON2_PARALLELISM,
) -> bytes:
    """Derive a 32-byte master key from ``master_password`` using Argon2id.

    Args:
        master_password: The user's master password. It is never stored.
        salt: Random per-vault salt generated by :func:`generate_salt`.
        time_cost: Number of Argon2id iterations.
        memory_cost_kib: Argon2id memory cost in KiB.
        parallelism: Argon2id parallelism (lanes).

    Returns:
        A 32-byte key suitable for AES-256-GCM and HMAC-SHA256.

    Raises:
        TypeError: If an argument has the wrong type.
        ValueError: If the password, salt, or parameters are invalid.
    """
    if not isinstance(master_password, str):
        raise TypeError("master_password must be a string")
    if master_password == "":
        raise ValueError("master_password must not be empty")
    if not isinstance(salt, bytes):
        raise TypeError("salt must be bytes")
    if not SALT_SIZE <= len(salt) <= 64:
        raise ValueError(
            f"salt must be between {SALT_SIZE} and 64 bytes, got {len(salt)}"
        )
    _validate_argon2_parameters(time_cost, memory_cost_kib, parallelism)

    return hash_secret_raw(
        secret=master_password.encode("utf-8"),
        salt=salt,
        time_cost=time_cost,
        memory_cost=memory_cost_kib,
        parallelism=parallelism,
        hash_len=KEY_SIZE,
        type=Type.ID,
    )


def encrypt(
    key: bytes,
    plaintext: bytes,
    *,
    associated_data: bytes | None = None,
) -> EncryptedBlob:
    """Encrypt ``plaintext`` with AES-256-GCM using a fresh random nonce.

    Args:
        key: A 32-byte key from :func:`derive_master_key`.
        plaintext: Serialized entries to protect.
        associated_data: Optional authenticated-but-unencrypted header bytes,
            such as the vault version and KDF parameters.

    Returns:
        The random nonce and the ciphertext (with its authentication tag).

    Raises:
        TypeError: If an argument has the wrong type.
        ValueError: If ``key`` does not have length :data:`KEY_SIZE`.
    """
    _validate_key(key)
    if not isinstance(plaintext, bytes):
        raise TypeError("plaintext must be bytes")
    _validate_associated_data(associated_data)

    nonce = secrets.token_bytes(NONCE_SIZE)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, associated_data)
    return EncryptedBlob(nonce=nonce, ciphertext=ciphertext)


def decrypt(
    key: bytes,
    blob: EncryptedBlob,
    *,
    associated_data: bytes | None = None,
) -> bytes:
    """Decrypt and authenticate an AES-256-GCM blob.

    Args:
        key: A 32-byte key from :func:`derive_master_key`.
        blob: The nonce and ciphertext returned by :func:`encrypt`.
        associated_data: The same associated data supplied during encryption.

    Returns:
        The original plaintext bytes.

    Raises:
        TypeError: If an argument has the wrong type.
        ValueError: If ``key``, ``blob.nonce``, or ``blob.ciphertext`` has an
            invalid length.
        cryptography.exceptions.InvalidTag: If authentication fails because
            the key, ciphertext, nonce, tag, or associated data is wrong.
    """
    _validate_key(key)
    if not isinstance(blob, EncryptedBlob):
        raise TypeError("blob must be an EncryptedBlob")
    if not isinstance(blob.nonce, bytes):
        raise TypeError("blob.nonce must be bytes")
    if len(blob.nonce) != NONCE_SIZE:
        raise ValueError(f"nonce must be exactly {NONCE_SIZE} bytes")
    if not isinstance(blob.ciphertext, bytes):
        raise TypeError("blob.ciphertext must be bytes")
    if len(blob.ciphertext) < GCM_TAG_SIZE:
        raise ValueError(f"ciphertext must include a {GCM_TAG_SIZE}-byte tag")
    _validate_associated_data(associated_data)

    return AESGCM(key).decrypt(blob.nonce, blob.ciphertext, associated_data)


def compute_fingerprint(key: bytes, payload: bytes) -> bytes:
    """Return a keyed HMAC-SHA256 fingerprint of ``payload``.

    The fingerprint is stored with the vault as a fast key/integrity check.
    It supplements, and does not replace, AES-GCM authentication.

    Args:
        key: A 32-byte key from :func:`derive_master_key`.
        payload: The bytes whose fingerprint is computed.

    Returns:
        The 32-byte HMAC-SHA256 digest.

    Raises:
        TypeError: If an argument has the wrong type.
        ValueError: If ``key`` does not have length :data:`KEY_SIZE`.
    """
    _validate_key(key)
    if not isinstance(payload, bytes):
        raise TypeError("payload must be bytes")
    return hmac.new(key, payload, hashlib.sha256).digest()


def fingerprints_match(expected: bytes, actual: bytes) -> bool:
    """Compare two fingerprints in constant time.

    Args:
        expected: Fingerprint read from the vault file.
        actual: Fingerprint recomputed from the current vault payload.

    Returns:
        ``True`` only when both fingerprints are identical.
    """
    if not isinstance(expected, bytes) or not isinstance(actual, bytes):
        raise TypeError("fingerprints must be bytes")
    return hmac.compare_digest(expected, actual)


__all__ = [
    "ARGON2_MEMORY_COST_KIB",
    "ARGON2_PARALLELISM",
    "ARGON2_TIME_COST",
    "EncryptedBlob",
    "GCM_TAG_SIZE",
    "KEY_SIZE",
    "NONCE_SIZE",
    "SALT_SIZE",
    "compute_fingerprint",
    "decrypt",
    "derive_master_key",
    "encrypt",
    "fingerprints_match",
    "generate_salt",
]
