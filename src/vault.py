"""Vault file handling for Brankas CLI.

The on-disk vault is a versioned JSON document. Public header fields (version,
KDF parameters, salt, nonce, and fingerprint) are stored in clear text so the
key can be derived when unlocking; credential entries are serialized and
encrypted as one AES-256-GCM payload.

Format (version 1)::

    {
      "version": 1,
      "kdf": {
        "name": "argon2id",
        "salt": "<base64>",
        "time_cost": 3,
        "memory_cost_kib": 65536,
        "parallelism": 4
      },
      "cipher": {
        "name": "aes-256-gcm",
        "nonce": "<base64>",
        "ciphertext": "<base64>"
      },
      "fingerprint": "<base64 HMAC-SHA256>"
    }

The header metadata is used as AES-GCM associated data. The HMAC-SHA256
fingerprint covers the header, nonce, and ciphertext, so a wrong password or a
modified file is rejected before plaintext is returned.

The master password and derived key are never written to disk. Vault writes
are atomic: data is written to a temporary file in the same directory, flushed,
and then replaced into place.
"""

from __future__ import annotations

import base64
import binascii
import json
import os
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidTag

from src import crypto

VAULT_VERSION = 1
DEFAULT_VAULT_PATH = Path("brankas.vault")
KDF_NAME = "argon2id"
CIPHER_NAME = "aes-256-gcm"

MAX_VAULT_SIZE = 10 * 1024 * 1024
MAX_SERVICE_LENGTH = 256
MAX_USERNAME_LENGTH = 1024
MAX_PASSWORD_LENGTH = 4096


class VaultError(Exception):
    """Base class for user-facing vault errors."""


class VaultNotFoundError(VaultError):
    """Raised when the requested vault file does not exist."""


class VaultFormatError(VaultError):
    """Raised when a vault file is malformed or uses an unsupported version."""


class AuthenticationError(VaultError):
    """Raised when the master password is wrong or authentication fails."""


class EntryNotFoundError(VaultError):
    """Raised when a requested service is not present in the vault."""


@dataclass(frozen=True, slots=True)
class VaultEntry:
    """A single credential entry held in memory after unlocking a vault."""

    service: str
    username: str
    password: str


@dataclass(frozen=True, slots=True)
class VaultHeader:
    """Public metadata needed to derive the key and authenticate the vault."""

    version: int
    salt: bytes
    time_cost: int
    memory_cost_kib: int
    parallelism: int
    nonce: bytes
    fingerprint: bytes


def _b64encode(data: bytes) -> str:
    """Encode bytes as standard Base64 ASCII."""
    return base64.b64encode(data).decode("ascii")


def _b64decode(value: Any, field: str) -> bytes:
    """Decode a Base64 field, raising ``VaultFormatError`` on bad input."""
    if not isinstance(value, str):
        raise VaultFormatError(f"{field} must be a Base64 string")
    try:
        return base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise VaultFormatError(f"{field} is not valid Base64") from exc


def _canonical_json(value: Any) -> bytes:
    """Return deterministic UTF-8 JSON bytes for authentication."""
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")


def _header_aad(header: VaultHeader) -> bytes:
    """Return the authenticated header metadata used as AES-GCM AAD."""
    return _canonical_json(
        {
            "version": header.version,
            "kdf": {
                "name": KDF_NAME,
                "salt": _b64encode(header.salt),
                "time_cost": header.time_cost,
                "memory_cost_kib": header.memory_cost_kib,
                "parallelism": header.parallelism,
            },
        }
    )


def _fingerprint_input(aad: bytes, nonce: bytes, ciphertext: bytes) -> bytes:
    """Build an unambiguous length-prefixed HMAC input."""
    return b"".join(
        len(part).to_bytes(8, "big") + part
        for part in (aad, nonce, ciphertext)
    )


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Reject duplicate JSON object keys instead of silently keeping the last."""
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise VaultFormatError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _expect_mapping(value: Any, context: str) -> dict[str, Any]:
    """Require a JSON object."""
    if not isinstance(value, dict):
        raise VaultFormatError(f"{context} must be a JSON object")
    return value


def _expect_keys(
    mapping: dict[str, Any],
    expected: set[str],
    context: str,
) -> None:
    """Require exactly the expected keys in a JSON object."""
    missing = expected - set(mapping)
    extra = set(mapping) - expected
    if missing:
        raise VaultFormatError(
            f"{context} is missing fields: {', '.join(sorted(missing))}"
        )
    if extra:
        raise VaultFormatError(
            f"{context} has unexpected fields: {', '.join(sorted(extra))}"
        )


def _expect_int(
    value: Any,
    context: str,
    minimum: int,
    maximum: int,
) -> int:
    """Require a bounded integer, excluding booleans."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise VaultFormatError(f"{context} must be an integer")
    if not minimum <= value <= maximum:
        raise VaultFormatError(
            f"{context} must be between {minimum} and {maximum}"
        )
    return value


def _expect_text(
    value: Any,
    context: str,
    maximum_length: int,
    *,
    allow_empty: bool = False,
) -> str:
    """Require a non-empty (by default) string with a length limit."""
    if not isinstance(value, str):
        raise VaultFormatError(f"{context} must be a string")
    if not allow_empty and value == "":
        raise VaultFormatError(f"{context} must not be empty")
    if len(value) > maximum_length:
        raise VaultFormatError(
            f"{context} must be at most {maximum_length} characters"
        )
    return value


def _clean_service(service: str) -> str:
    """Validate and normalize a service label supplied by the caller."""
    if not isinstance(service, str):
        raise TypeError("service must be a string")
    value = service.strip()
    if value == "":
        raise ValueError("service must not be empty")
    if len(value) > MAX_SERVICE_LENGTH:
        raise ValueError(
            f"service must be at most {MAX_SERVICE_LENGTH} characters"
        )
    return value


def _clean_username(username: str) -> str:
    """Validate and normalize a username supplied by the caller."""
    if not isinstance(username, str):
        raise TypeError("username must be a string")
    value = username.strip()
    if value == "":
        raise ValueError("username must not be empty")
    if len(value) > MAX_USERNAME_LENGTH:
        raise ValueError(
            f"username must be at most {MAX_USERNAME_LENGTH} characters"
        )
    return value


def _clean_password(password: str) -> str:
    """Validate an entry password without altering its bytes."""
    if not isinstance(password, str):
        raise TypeError("password must be a string")
    if password == "":
        raise ValueError("password must not be empty")
    if len(password) > MAX_PASSWORD_LENGTH:
        raise ValueError(
            f"password must be at most {MAX_PASSWORD_LENGTH} characters"
        )
    return password


def _serialize_payload(entries: dict[str, VaultEntry]) -> bytes:
    """Serialize entries deterministically before encryption."""
    ordered = [
        {
            "service": entry.service,
            "username": entry.username,
            "password": entry.password,
        }
        for entry in sorted(entries.values(), key=lambda item: item.service)
    ]
    return _canonical_json({"entries": ordered})


def _parse_payload(plaintext: bytes) -> dict[str, VaultEntry]:
    """Parse and validate decrypted payload bytes."""
    try:
        text = plaintext.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise VaultFormatError("decrypted payload is not valid UTF-8") from exc

    try:
        document = json.loads(text, object_pairs_hook=_reject_duplicate_keys)
    except json.JSONDecodeError as exc:
        raise VaultFormatError("decrypted payload is not valid JSON") from exc
    except RecursionError as exc:
        raise VaultFormatError("decrypted payload is nested too deeply") from exc

    document = _expect_mapping(document, "payload")
    _expect_keys(document, {"entries"}, "payload")
    raw_entries = document["entries"]
    if not isinstance(raw_entries, list):
        raise VaultFormatError("payload.entries must be a list")

    entries: dict[str, VaultEntry] = {}
    for index, raw_entry in enumerate(raw_entries):
        context = f"payload.entries[{index}]"
        entry = _expect_mapping(raw_entry, context)
        _expect_keys(entry, {"service", "username", "password"}, context)
        service = _expect_text(
            entry["service"],
            f"{context}.service",
            MAX_SERVICE_LENGTH,
        )
        username = _expect_text(
            entry["username"],
            f"{context}.username",
            MAX_USERNAME_LENGTH,
        )
        password = _expect_text(
            entry["password"],
            f"{context}.password",
            MAX_PASSWORD_LENGTH,
        )
        if service.strip() == "":
            raise VaultFormatError(f"{context}.service must not be blank")
        if username.strip() == "":
            raise VaultFormatError(f"{context}.username must not be blank")
        if service in entries:
            raise VaultFormatError(f"duplicate service in payload: {service}")
        entries[service] = VaultEntry(
            service=service,
            username=username,
            password=password,
        )
    return entries


def _read_document(path: Path) -> dict[str, Any]:
    """Read and parse the outer vault JSON document."""
    if not path.exists():
        raise VaultNotFoundError(f"vault not found: {path}")
    if not path.is_file():
        raise VaultNotFoundError(f"vault path is not a file: {path}")

    try:
        size = path.stat().st_size
    except OSError as exc:
        raise VaultError(f"cannot read vault metadata: {exc}") from exc
    if size > MAX_VAULT_SIZE:
        raise VaultFormatError(
            f"vault file is larger than the {MAX_VAULT_SIZE}-byte limit"
        )

    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise VaultFormatError("vault file is not valid UTF-8") from exc
    except OSError as exc:
        raise VaultError(f"cannot read vault: {exc}") from exc

    try:
        document = json.loads(text, object_pairs_hook=_reject_duplicate_keys)
    except json.JSONDecodeError as exc:
        raise VaultFormatError("vault file is not valid JSON") from exc
    except RecursionError as exc:
        raise VaultFormatError("vault JSON is nested too deeply") from exc

    return _expect_mapping(document, "vault")


def _parse_document(
    document: dict[str, Any],
) -> tuple[VaultHeader, bytes]:
    """Validate the outer document and return its header and ciphertext."""
    _expect_keys(document, {"version", "kdf", "cipher", "fingerprint"}, "vault")

    version = _expect_int(
        document["version"],
        "version",
        VAULT_VERSION,
        VAULT_VERSION,
    )

    kdf = _expect_mapping(document["kdf"], "kdf")
    _expect_keys(
        kdf,
        {"name", "salt", "time_cost", "memory_cost_kib", "parallelism"},
        "kdf",
    )
    if kdf["name"] != KDF_NAME:
        raise VaultFormatError(f"unsupported KDF: {kdf['name']!r}")
    salt = _b64decode(kdf["salt"], "kdf.salt")
    if not crypto.SALT_SIZE <= len(salt) <= 64:
        raise VaultFormatError(
            f"kdf.salt must be between {crypto.SALT_SIZE} and 64 bytes"
        )
    time_cost = _expect_int(
        kdf["time_cost"],
        "kdf.time_cost",
        crypto.MIN_TIME_COST,
        crypto.MAX_TIME_COST,
    )
    memory_cost_kib = _expect_int(
        kdf["memory_cost_kib"],
        "kdf.memory_cost_kib",
        crypto.MIN_MEMORY_COST_KIB,
        crypto.MAX_MEMORY_COST_KIB,
    )
    parallelism = _expect_int(
        kdf["parallelism"],
        "kdf.parallelism",
        crypto.MIN_PARALLELISM,
        crypto.MAX_PARALLELISM,
    )

    cipher = _expect_mapping(document["cipher"], "cipher")
    _expect_keys(cipher, {"name", "nonce", "ciphertext"}, "cipher")
    if cipher["name"] != CIPHER_NAME:
        raise VaultFormatError(f"unsupported cipher: {cipher['name']!r}")
    nonce = _b64decode(cipher["nonce"], "cipher.nonce")
    if len(nonce) != crypto.NONCE_SIZE:
        raise VaultFormatError(
            f"cipher.nonce must be exactly {crypto.NONCE_SIZE} bytes"
        )
    ciphertext = _b64decode(cipher["ciphertext"], "cipher.ciphertext")
    if len(ciphertext) < crypto.GCM_TAG_SIZE:
        raise VaultFormatError(
            f"cipher.ciphertext must include a {crypto.GCM_TAG_SIZE}-byte tag"
        )

    fingerprint = _b64decode(document["fingerprint"], "fingerprint")
    if len(fingerprint) != 32:
        raise VaultFormatError("fingerprint must be exactly 32 bytes")

    header = VaultHeader(
        version=version,
        salt=salt,
        time_cost=time_cost,
        memory_cost_kib=memory_cost_kib,
        parallelism=parallelism,
        nonce=nonce,
        fingerprint=fingerprint,
    )
    return header, ciphertext


def _build_document(
    header: VaultHeader,
    blob: crypto.EncryptedBlob,
    fingerprint: bytes,
) -> dict[str, Any]:
    """Build the JSON document written to disk."""
    return {
        "version": header.version,
        "kdf": {
            "name": KDF_NAME,
            "salt": _b64encode(header.salt),
            "time_cost": header.time_cost,
            "memory_cost_kib": header.memory_cost_kib,
            "parallelism": header.parallelism,
        },
        "cipher": {
            "name": CIPHER_NAME,
            "nonce": _b64encode(blob.nonce),
            "ciphertext": _b64encode(blob.ciphertext),
        },
        "fingerprint": _b64encode(fingerprint),
    }


def _write_document(path: Path, document: dict[str, Any]) -> None:
    """Write a vault document atomically with restrictive permissions."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise VaultError(f"cannot create vault directory: {exc}") from exc

    serialized = json.dumps(document, indent=2, sort_keys=True) + "\n"
    temp_path: Path | None = None
    file_descriptor: int | None = None

    try:
        file_descriptor, temp_name = tempfile.mkstemp(
            prefix=f".{path.name}.",
            suffix=".tmp",
            dir=path.parent,
        )
        temp_path = Path(temp_name)
        with os.fdopen(
            file_descriptor,
            "w",
            encoding="utf-8",
            newline="\n",
        ) as handle:
            file_descriptor = None
            handle.write(serialized)
            handle.flush()
            os.fsync(handle.fileno())

        try:
            os.chmod(temp_path, 0o600)
        except OSError:
            pass

        os.replace(temp_path, path)
        temp_path = None

        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
    except OSError as exc:
        raise VaultError(f"cannot write vault: {exc}") from exc
    finally:
        if file_descriptor is not None:
            os.close(file_descriptor)
        if temp_path is not None:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass


class Vault:
    """An unlocked vault session.

    Use :meth:`create` or :meth:`open` to obtain an instance. Mutations are
    kept in memory and persisted immediately by :meth:`add_entry`, which calls
    :meth:`save`.
    """

    path: Path
    header: VaultHeader
    entries: dict[str, VaultEntry]
    _key: bytes

    def __init__(
        self,
        path: Path,
        header: VaultHeader,
        entries: dict[str, VaultEntry],
        key: bytes,
    ) -> None:
        """Store the unlocked session state."""
        if len(key) != crypto.KEY_SIZE:
            raise ValueError(f"key must be exactly {crypto.KEY_SIZE} bytes")
        self.path = Path(path)
        self.header = header
        self.entries = entries
        self._key = key

    @classmethod
    def create(cls, path: Path, master_password: str) -> "Vault":
        """Create a new empty vault at ``path``.

        Args:
            path: Destination vault file.
            master_password: Password used to derive the vault key.

        Returns:
            An unlocked, empty vault session.

        Raises:
            FileExistsError: If ``path`` already exists.
            ValueError: If the master password is empty.
            VaultError: If the vault cannot be initialized or written.
            OSError: If the file cannot be created.
        """
        path = Path(path)
        if path.exists():
            raise FileExistsError(f"vault already exists: {path}")
        if not isinstance(master_password, str):
            raise TypeError("master_password must be a string")
        if master_password == "":
            raise ValueError("master password must not be empty")

        salt = crypto.generate_salt()
        key = crypto.derive_master_key(master_password, salt)
        header = VaultHeader(
            version=VAULT_VERSION,
            salt=salt,
            time_cost=crypto.ARGON2_TIME_COST,
            memory_cost_kib=crypto.ARGON2_MEMORY_COST_KIB,
            parallelism=crypto.ARGON2_PARALLELISM,
            nonce=b"",
            fingerprint=b"",
        )
        vault = cls(path=path, header=header, entries={}, key=key)
        vault.save()
        return vault

    @classmethod
    def open(cls, path: Path, master_password: str) -> "Vault":
        """Open, authenticate, and decrypt an existing vault.

        Args:
            path: Location of the vault file.
            master_password: Password used to derive the vault key.

        Returns:
            An unlocked vault session.

        Raises:
            VaultNotFoundError: If ``path`` does not exist.
            VaultFormatError: If the JSON structure, encoding, version, or
                parameters are invalid.
            AuthenticationError: If the master password is wrong or the
                ciphertext, tag, header, or fingerprint has been modified.
            ValueError: If the master password is empty.
        """
        path = Path(path)
        if not isinstance(master_password, str):
            raise TypeError("master_password must be a string")
        if master_password == "":
            raise ValueError("master password must not be empty")

        document = _read_document(path)
        header, ciphertext = _parse_document(document)

        try:
            key = crypto.derive_master_key(
                master_password,
                header.salt,
                time_cost=header.time_cost,
                memory_cost_kib=header.memory_cost_kib,
                parallelism=header.parallelism,
            )
        except (TypeError, ValueError) as exc:
            raise VaultFormatError("invalid key derivation parameters") from exc

        aad = _header_aad(header)
        actual_fingerprint = crypto.compute_fingerprint(
            key,
            _fingerprint_input(aad, header.nonce, ciphertext),
        )
        if not crypto.fingerprints_match(header.fingerprint, actual_fingerprint):
            raise AuthenticationError(
                "authentication failed; wrong master password or corrupted vault"
            )

        try:
            plaintext = crypto.decrypt(
                key,
                crypto.EncryptedBlob(header.nonce, ciphertext),
                associated_data=aad,
            )
        except InvalidTag as exc:
            raise AuthenticationError(
                "authentication failed; wrong master password or corrupted vault"
            ) from exc

        entries = _parse_payload(plaintext)
        return cls(path=path, header=header, entries=entries, key=key)

    def add_entry(self, service: str, username: str, password: str) -> None:
        """Add or replace a credential entry and persist the vault.

        Args:
            service: Unique service label, for example ``"github"``.
            username: Account name stored for the service.
            password: Secret stored for the service.

        Raises:
            TypeError: If an argument is not a string.
            ValueError: If any field is empty or too long.
            VaultError: If the updated vault cannot be encrypted or written.
        """
        clean_service = _clean_service(service)
        clean_username = _clean_username(username)
        clean_password = _clean_password(password)

        new_entries = dict(self.entries)
        new_entries[clean_service] = VaultEntry(
            service=clean_service,
            username=clean_username,
            password=clean_password,
        )

        previous_entries = self.entries
        self.entries = new_entries
        try:
            self.save()
        except BaseException:
            self.entries = previous_entries
            raise

    def get_entry(self, service: str) -> VaultEntry:
        """Return the credential entry for ``service``.

        Args:
            service: Service label to look up.

        Returns:
            The matching entry.

        Raises:
            ValueError: If ``service`` is empty or too long.
            EntryNotFoundError: If no entry with that service exists.
        """
        clean_service = _clean_service(service)
        try:
            return self.entries[clean_service]
        except KeyError as exc:
            raise EntryNotFoundError(
                f"no entry found for service: {clean_service}"
            ) from None

    def list_services(self) -> list[str]:
        """Return service names in deterministic (sorted) order."""
        return sorted(self.entries)

    def save(self) -> None:
        """Encrypt and atomically persist the current in-memory state.

        A fresh random nonce is generated on every save.

        Raises:
            VaultError: If encryption or the atomic write fails.
            OSError: If the file cannot be replaced.
        """
        aad = _header_aad(self.header)
        payload = _serialize_payload(self.entries)
        blob = crypto.encrypt(self._key, payload, associated_data=aad)
        fingerprint = crypto.compute_fingerprint(
            self._key,
            _fingerprint_input(aad, blob.nonce, blob.ciphertext),
        )
        document = _build_document(self.header, blob, fingerprint)
        _write_document(self.path, document)
        self.header = replace(
            self.header,
            nonce=blob.nonce,
            fingerprint=fingerprint,
        )


__all__ = [
    "AuthenticationError",
    "DEFAULT_VAULT_PATH",
    "EntryNotFoundError",
    "Vault",
    "VaultEntry",
    "VaultError",
    "VaultFormatError",
    "VaultHeader",
    "VaultNotFoundError",
]
