"""Functional tests for Brankas CLI.

These tests exercise the normal command paths and the public vault API. They
use dummy credentials only.
"""

from __future__ import annotations

import json
import os
import stat
from pathlib import Path

import pytest

from src import cli, crypto, vault


def test_init_creates_empty_vault(vault_path: Path, master_password: str) -> None:
    """A valid master password creates an empty, valid vault file."""
    session = vault.Vault.create(vault_path, master_password)

    assert vault_path.is_file()
    assert session.list_services() == []

    document = json.loads(vault_path.read_text(encoding="utf-8"))
    assert document["version"] == vault.VAULT_VERSION
    assert document["kdf"]["name"] == "argon2id"
    assert document["cipher"]["name"] == "aes-256-gcm"
    assert len(document["fingerprint"]) > 0


def test_add_then_get_round_trip(
    vault_path: Path,
    master_password: str,
    entry_password: str,
) -> None:
    """A stored credential can be read back after reopening the vault."""
    session = vault.Vault.create(vault_path, master_password)
    session.add_entry("example.test", "dummy-user", entry_password)

    reopened = vault.Vault.open(vault_path, master_password)
    entry = reopened.get_entry("example.test")

    assert entry.service == "example.test"
    assert entry.username == "dummy-user"
    assert entry.password == entry_password


def test_add_replaces_existing_service(
    vault_path: Path,
    master_password: str,
    entry_password: str,
) -> None:
    """Adding the same service replaces its username and password."""
    session = vault.Vault.create(vault_path, master_password)
    session.add_entry("example.test", "first-user", entry_password)
    session.add_entry("example.test", "second-user", "new-" + entry_password)

    reopened = vault.Vault.open(vault_path, master_password)
    entry = reopened.get_entry("example.test")

    assert entry.username == "second-user"
    assert entry.password == "new-" + entry_password
    assert reopened.list_services() == ["example.test"]


def test_list_services_sorted(
    vault_path: Path,
    master_password: str,
    entry_password: str,
) -> None:
    """Listing services returns deterministic sorted names."""
    session = vault.Vault.create(vault_path, master_password)
    session.add_entry("service-two", "dummy-user", entry_password)
    session.add_entry("service-one", "dummy-user", entry_password)

    assert session.list_services() == ["service-one", "service-two"]


def test_vault_file_does_not_contain_plaintext(
    populated_vault: Path,
    master_password: str,
    entry_password: str,
) -> None:
    """The vault file must not expose the master password or entry fields."""
    raw = populated_vault.read_bytes()

    assert master_password.encode("utf-8") not in raw
    assert entry_password.encode("utf-8") not in raw
    assert b"example.test" not in raw
    assert b"dummy-user" not in raw


def test_save_uses_a_fresh_nonce(
    vault_path: Path,
    master_password: str,
    entry_password: str,
) -> None:
    """Each save generates a different nonce and ciphertext."""
    session = vault.Vault.create(vault_path, master_password)
    first = json.loads(vault_path.read_text(encoding="utf-8"))

    session.add_entry("example.test", "dummy-user", entry_password)
    second = json.loads(vault_path.read_text(encoding="utf-8"))

    assert first["cipher"]["nonce"] != second["cipher"]["nonce"]
    assert first["cipher"]["ciphertext"] != second["cipher"]["ciphertext"]


@pytest.mark.skipif(
    os.name == "nt",
    reason="POSIX permission bits are not available on Windows",
)
def test_vault_file_permissions_are_restrictive(
    vault_path: Path,
    master_password: str,
) -> None:
    """On POSIX, the vault file should not be group- or world-readable."""
    vault.Vault.create(vault_path, master_password)

    mode = stat.S_IMODE(vault_path.stat().st_mode)
    assert mode & 0o077 == 0


def test_derive_master_key_is_deterministic(master_password: str) -> None:
    """The same password and salt produce the same key; a new salt does not."""
    salt = crypto.generate_salt()
    first = crypto.derive_master_key(
        master_password,
        salt,
        time_cost=1,
        memory_cost_kib=8192,
        parallelism=1,
    )
    second = crypto.derive_master_key(
        master_password,
        salt,
        time_cost=1,
        memory_cost_kib=8192,
        parallelism=1,
    )
    third = crypto.derive_master_key(
        master_password,
        crypto.generate_salt(),
        time_cost=1,
        memory_cost_kib=8192,
        parallelism=1,
    )

    assert first == second
    assert first != third
    assert len(first) == crypto.KEY_SIZE


def test_aes_gcm_round_trip() -> None:
    """AES-GCM returns the original plaintext and authenticates AAD."""
    key = os.urandom(crypto.KEY_SIZE)
    plaintext = b"dummy plaintext for the AES-GCM round trip"
    aad = b"header"

    blob = crypto.encrypt(key, plaintext, associated_data=aad)
    recovered = crypto.decrypt(key, blob, associated_data=aad)

    assert recovered == plaintext
    assert len(blob.nonce) == crypto.NONCE_SIZE


def test_cli_init_add_get_list(
    vault_path: Path,
    master_password: str,
    entry_password: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The four CLI commands work end to end with dummy credentials."""
    responses = iter(
        [
            master_password,
            master_password,
            master_password,
            entry_password,
            entry_password,
            master_password,
            master_password,
        ]
    )
    monkeypatch.setattr(
        "src.cli.getpass.getpass",
        lambda prompt="": next(responses),
    )

    assert cli.main(["init", "--vault", str(vault_path)]) == 0
    assert "Vault created" in capsys.readouterr().out

    assert (
        cli.main(
            [
                "add",
                "--vault",
                str(vault_path),
                "--service",
                "example.test",
                "--username",
                "dummy-user",
            ]
        )
        == 0
    )
    assert "Entry saved" in capsys.readouterr().out

    assert (
        cli.main(
            [
                "get",
                "--vault",
                str(vault_path),
                "--service",
                "example.test",
            ]
        )
        == 0
    )
    output = capsys.readouterr().out
    assert "Service: example.test" in output
    assert "Username: dummy-user" in output
    assert f"Password: {entry_password}" in output

    assert cli.main(["list", "--vault", str(vault_path)]) == 0
    assert "example.test" in capsys.readouterr().out


def test_cli_parser_exposes_required_subcommands() -> None:
    """The parser accepts each required subcommand."""
    parser = cli.build_parser()
    cases = [
        ["init"],
        ["add", "--service", "example.test", "--username", "dummy-user"],
        ["get", "--service", "example.test"],
        ["list"],
    ]

    for argv in cases:
        assert parser.parse_args(argv).command == argv[0]
