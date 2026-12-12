"""Negative tests for Brankas CLI.

These placeholders cover the wrong-credential and tampering scenarios from the
RTM. They are skipped until the implementation exists. Assertions describe the
intended security behavior, not observed results.
"""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

import pytest

from src import vault

pytestmark = pytest.mark.skip(reason="not implemented yet")

MASTER_PASSWORD = "dummy-master-password"
ENTRY_PASSWORD = "dummy-entry-password"


def _read_vault_json(path: Path) -> dict[str, Any]:
    """Read the raw vault JSON for a tampering test."""
    return json.loads(path.read_text(encoding="utf-8"))


def _write_vault_json(path: Path, data: dict[str, Any]) -> None:
    """Write modified vault JSON back to disk for a tampering test."""
    path.write_text(json.dumps(data), encoding="utf-8")


def _new_vault(tmp_path: Path) -> Path:
    """Create a vault containing one dummy entry and return its path."""
    vault_path = tmp_path / "test.vault"
    session = vault.Vault.create(vault_path, MASTER_PASSWORD)
    session.add_entry("example.test", "dummy-user", ENTRY_PASSWORD)
    return vault_path


def test_wrong_master_password_is_rejected(tmp_path: Path) -> None:
    """Opening a vault with the wrong master password fails safely."""
    vault_path = _new_vault(tmp_path)

    with pytest.raises(vault.AuthenticationError):
        vault.Vault.open(vault_path, "wrong-dummy-master-password")


def test_modified_ciphertext_is_rejected(tmp_path: Path) -> None:
    """Changing encrypted entry bytes is detected by AES-GCM."""
    vault_path = _new_vault(tmp_path)
    document = _read_vault_json(vault_path)

    ciphertext = bytearray(
        base64.b64decode(document["cipher"]["ciphertext"])
    )
    ciphertext[0] ^= 0x01
    document["cipher"]["ciphertext"] = base64.b64encode(ciphertext).decode(
        "ascii"
    )
    _write_vault_json(vault_path, document)

    with pytest.raises(vault.AuthenticationError):
        vault.Vault.open(vault_path, MASTER_PASSWORD)


def test_modified_gcm_tag_is_rejected(tmp_path: Path) -> None:
    """Changing the appended GCM tag is detected during authentication."""
    vault_path = _new_vault(tmp_path)
    document = _read_vault_json(vault_path)

    ciphertext = bytearray(
        base64.b64decode(document["cipher"]["ciphertext"])
    )
    ciphertext[-1] ^= 0x01
    document["cipher"]["ciphertext"] = base64.b64encode(ciphertext).decode(
        "ascii"
    )
    _write_vault_json(vault_path, document)

    with pytest.raises(vault.AuthenticationError):
        vault.Vault.open(vault_path, MASTER_PASSWORD)


def test_modified_fingerprint_is_rejected(tmp_path: Path) -> None:
    """Changing the stored fingerprint is detected before decryption."""
    vault_path = _new_vault(tmp_path)
    document = _read_vault_json(vault_path)

    fingerprint = bytearray(base64.b64decode(document["fingerprint"]))
    fingerprint[0] ^= 0x01
    document["fingerprint"] = base64.b64encode(fingerprint).decode("ascii")
    _write_vault_json(vault_path, document)

    with pytest.raises(vault.AuthenticationError):
        vault.Vault.open(vault_path, MASTER_PASSWORD)


def test_missing_vault_is_reported(tmp_path: Path) -> None:
    """Opening a non-existent vault raises a clear vault error."""
    with pytest.raises(vault.VaultNotFoundError):
        vault.Vault.open(tmp_path / "missing.vault", MASTER_PASSWORD)


def test_missing_entry_is_reported(tmp_path: Path) -> None:
    """Requesting an unknown service raises a clear vault error."""
    vault_path = _new_vault(tmp_path)

    with pytest.raises(vault.EntryNotFoundError):
        vault.Vault.open(vault_path, MASTER_PASSWORD).get_entry("unknown")
