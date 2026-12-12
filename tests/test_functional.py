"""Functional tests for Brankas CLI.

These placeholders cover the normal-functionality scenarios from the RTM.
They are skipped until the vault and CLI behavior is implemented. Do not
replace the skip marker until the tests can run against real code and their
actual output can be recorded.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src import vault
from src.cli import build_parser

pytestmark = pytest.mark.skip(reason="not implemented yet")

MASTER_PASSWORD = "dummy-master-password"
ENTRY_PASSWORD = "dummy-entry-password"


def test_init_creates_empty_vault(tmp_path: Path) -> None:
    """A valid master password creates a vault with no entries."""
    vault_path = tmp_path / "test.vault"

    session = vault.Vault.create(vault_path, MASTER_PASSWORD)

    assert vault_path.is_file()
    assert session.list_services() == []


def test_add_then_get_round_trip(tmp_path: Path) -> None:
    """A stored credential can be read back after reopening the vault."""
    vault_path = tmp_path / "test.vault"

    session = vault.Vault.create(vault_path, MASTER_PASSWORD)
    session.add_entry("example.test", "dummy-user", ENTRY_PASSWORD)

    reopened = vault.Vault.open(vault_path, MASTER_PASSWORD)
    entry = reopened.get_entry("example.test")

    assert entry.service == "example.test"
    assert entry.username == "dummy-user"
    assert entry.password == ENTRY_PASSWORD


def test_list_returns_stored_services(tmp_path: Path) -> None:
    """Listing services returns the names stored in the vault."""
    vault_path = tmp_path / "test.vault"

    session = vault.Vault.create(vault_path, MASTER_PASSWORD)
    session.add_entry("service-one", "dummy-user", ENTRY_PASSWORD)
    session.add_entry("service-two", "dummy-user", ENTRY_PASSWORD)

    assert session.list_services() == ["service-one", "service-two"]


def test_cli_parser_exposes_required_subcommands() -> None:
    """The parser accepts each required subcommand."""
    parser = build_parser()

    for command in ("init", "add", "get", "list"):
        assert parser.parse_args([command]).command == command
