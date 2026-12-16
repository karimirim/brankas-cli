"""Negative tests for Brankas CLI.

These tests verify safe rejection of wrong credentials, tampering, malformed
vaults, and invalid user input. They use dummy credentials only.
"""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path
from typing import Any

import pytest
from cryptography.exceptions import InvalidTag

from src import cli, crypto, vault


def _read_document(path: Path) -> dict[str, Any]:
    """Read the raw vault JSON for a tampering test."""
    return json.loads(path.read_text(encoding="utf-8"))


def _write_document(path: Path, document: dict[str, Any]) -> None:
    """Write modified vault JSON back to disk for a tampering test."""
    path.write_text(json.dumps(document), encoding="utf-8")


def _flip_base64_byte(
    document: dict[str, Any],
    section: str | None,
    field: str,
    index: int = 0,
) -> None:
    """Flip one bit in a Base64-encoded field."""
    container = document if section is None else document[section]
    raw = bytearray(base64.b64decode(container[field]))
    raw[index] ^= 0x01
    container[field] = base64.b64encode(raw).decode("ascii")


def test_wrong_master_password_is_rejected(
    populated_vault: Path,
    master_password: str,
) -> None:
    """Opening a vault with the wrong master password fails safely."""
    with pytest.raises(vault.AuthenticationError, match="authentication failed"):
        vault.Vault.open(
            populated_vault,
            "wrong-" + master_password,
        )


def test_modified_ciphertext_is_rejected(
    populated_vault: Path,
    master_password: str,
) -> None:
    """Changing encrypted entry bytes is detected before plaintext is returned."""
    document = _read_document(populated_vault)
    _flip_base64_byte(document, "cipher", "ciphertext", 0)
    _write_document(populated_vault, document)

    with pytest.raises(vault.AuthenticationError, match="authentication failed"):
        vault.Vault.open(populated_vault, master_password)


def test_modified_gcm_tag_is_rejected(
    populated_vault: Path,
    master_password: str,
) -> None:
    """Changing the appended GCM tag is detected during authentication."""
    document = _read_document(populated_vault)
    _flip_base64_byte(document, "cipher", "ciphertext", -1)
    _write_document(populated_vault, document)

    with pytest.raises(vault.AuthenticationError, match="authentication failed"):
        vault.Vault.open(populated_vault, master_password)


def test_modified_fingerprint_is_rejected(
    populated_vault: Path,
    master_password: str,
) -> None:
    """Changing the stored fingerprint is detected."""
    document = _read_document(populated_vault)
    _flip_base64_byte(document, None, "fingerprint", 0)
    _write_document(populated_vault, document)

    with pytest.raises(vault.AuthenticationError, match="authentication failed"):
        vault.Vault.open(populated_vault, master_password)


def test_modified_header_is_rejected(
    populated_vault: Path,
    master_password: str,
) -> None:
    """Changing authenticated KDF parameters is detected."""
    document = _read_document(populated_vault)
    current = document["kdf"]["time_cost"]
    document["kdf"]["time_cost"] = (
        current + 1 if current < crypto.MAX_TIME_COST else current - 1
    )
    _write_document(populated_vault, document)

    with pytest.raises(vault.AuthenticationError, match="authentication failed"):
        vault.Vault.open(populated_vault, master_password)


def test_modified_salt_is_rejected(
    populated_vault: Path,
    master_password: str,
) -> None:
    """Changing the salt changes the derived key and is detected."""
    document = _read_document(populated_vault)
    _flip_base64_byte(document, "kdf", "salt", 0)
    _write_document(populated_vault, document)

    with pytest.raises(vault.AuthenticationError, match="authentication failed"):
        vault.Vault.open(populated_vault, master_password)


def test_malformed_json_is_rejected(vault_path: Path) -> None:
    """A vault file that is not valid JSON raises a format error."""
    vault_path.write_text("{not-json", encoding="utf-8")

    with pytest.raises(vault.VaultFormatError, match="not valid JSON"):
        vault.Vault.open(vault_path, "dummy-master-password-2026")


def test_unsupported_version_is_rejected(
    populated_vault: Path,
    master_password: str,
) -> None:
    """An unknown vault version is rejected instead of being misread."""
    document = _read_document(populated_vault)
    document["version"] = vault.VAULT_VERSION + 1
    _write_document(populated_vault, document)

    with pytest.raises(vault.VaultFormatError, match="version"):
        vault.Vault.open(populated_vault, master_password)


def test_duplicate_json_keys_are_rejected(vault_path: Path) -> None:
    """Duplicate JSON keys are rejected instead of silently overwritten."""
    vault_path.write_text('{"version": 1, "version": 2}', encoding="utf-8")

    with pytest.raises(vault.VaultFormatError, match="duplicate JSON key"):
        vault.Vault.open(vault_path, "dummy-master-password-2026")


def test_invalid_base64_is_rejected(
    populated_vault: Path,
    master_password: str,
) -> None:
    """Malformed Base64 in the vault is a format error."""
    document = _read_document(populated_vault)
    document["cipher"]["nonce"] = "***not-base64***"
    _write_document(populated_vault, document)

    with pytest.raises(vault.VaultFormatError, match="not valid Base64"):
        vault.Vault.open(populated_vault, master_password)


def test_invalid_kdf_parameters_are_rejected(
    populated_vault: Path,
    master_password: str,
) -> None:
    """Unreasonably low KDF parameters are rejected before derivation."""
    document = _read_document(populated_vault)
    document["kdf"]["memory_cost_kib"] = 1
    _write_document(populated_vault, document)

    with pytest.raises(vault.VaultFormatError, match="memory_cost_kib"):
        vault.Vault.open(populated_vault, master_password)


def test_missing_vault_is_reported(tmp_path: Path) -> None:
    """Opening a non-existent vault raises a clear vault error."""
    with pytest.raises(vault.VaultNotFoundError, match="vault not found"):
        vault.Vault.open(tmp_path / "missing.vault", "dummy-master-password-2026")


def test_missing_entry_is_reported(
    populated_vault: Path,
    master_password: str,
) -> None:
    """Requesting an unknown service raises a clear vault error."""
    with pytest.raises(vault.EntryNotFoundError, match="no entry found"):
        vault.Vault.open(populated_vault, master_password).get_entry("unknown")


@pytest.mark.parametrize(
    ("service", "username", "password"),
    [
        ("", "dummy-user", "dummy-entry-password-2026"),
        ("   ", "dummy-user", "dummy-entry-password-2026"),
        ("example.test", "", "dummy-entry-password-2026"),
        ("example.test", "   ", "dummy-entry-password-2026"),
        ("example.test", "dummy-user", ""),
    ],
)
def test_empty_fields_are_rejected(
    vault_path: Path,
    master_password: str,
    service: str,
    username: str,
    password: str,
) -> None:
    """Empty or whitespace-only fields are rejected before saving."""
    session = vault.Vault.create(vault_path, master_password)

    with pytest.raises(ValueError):
        session.add_entry(service, username, password)


def test_existing_vault_is_not_overwritten(
    populated_vault: Path,
    master_password: str,
) -> None:
    """``Vault.create`` refuses to overwrite an existing vault."""
    with pytest.raises(FileExistsError, match="vault already exists"):
        vault.Vault.create(populated_vault, master_password)


def test_aes_gcm_rejects_wrong_key_and_modified_tag() -> None:
    """The AEAD layer rejects a wrong key and a modified authentication tag."""
    key = os.urandom(crypto.KEY_SIZE)
    wrong_key = bytes([key[0] ^ 0x01]) + key[1:]
    blob = crypto.encrypt(key, b"dummy secret", associated_data=b"header")

    with pytest.raises(InvalidTag):
        crypto.decrypt(wrong_key, blob, associated_data=b"header")

    tampered = crypto.EncryptedBlob(
        nonce=blob.nonce,
        ciphertext=blob.ciphertext[:-1]
        + bytes([blob.ciphertext[-1] ^ 0x01]),
    )
    with pytest.raises(InvalidTag):
        crypto.decrypt(key, tampered, associated_data=b"header")


def test_cli_wrong_master_password(
    populated_vault: Path,
    entry_password: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The CLI returns a vault error and does not print stored secrets."""
    monkeypatch.setattr(
        "src.cli.getpass.getpass",
        lambda prompt="": "wrong-dummy-master-password-2026",
    )

    assert cli.main(["list", "--vault", str(populated_vault)]) == 1
    captured = capsys.readouterr()
    assert "authentication failed" in captured.err
    assert entry_password not in captured.out
    assert entry_password not in captured.err


def test_cli_master_password_mismatch(
    vault_path: Path,
    master_password: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The CLI rejects a mismatched master password confirmation."""
    responses = iter([master_password, "different-" + master_password])
    monkeypatch.setattr(
        "src.cli.getpass.getpass",
        lambda prompt="": next(responses),
    )

    assert cli.main(["init", "--vault", str(vault_path)]) == 2
    assert "do not match" in capsys.readouterr().err
    assert not vault_path.exists()


def test_cli_short_master_password_is_rejected(
    vault_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The CLI enforces the minimum master-password length."""
    monkeypatch.setattr(
        "src.cli.getpass.getpass",
        lambda prompt="": "short",
    )

    assert cli.main(["init", "--vault", str(vault_path)]) == 2
    assert "at least" in capsys.readouterr().err
    assert not vault_path.exists()


def test_cli_missing_entry(
    populated_vault: Path,
    master_password: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The CLI reports a missing service as a vault error."""
    monkeypatch.setattr(
        "src.cli.getpass.getpass",
        lambda prompt="": master_password,
    )

    assert (
        cli.main(
            [
                "get",
                "--vault",
                str(populated_vault),
                "--service",
                "missing",
            ]
        )
        == 1
    )
    assert "no entry found" in capsys.readouterr().err
