"""Shared pytest fixtures for the Brankas CLI test suite."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.vault import Vault

MASTER_PASSWORD = "dummy-master-password-2026"
ENTRY_PASSWORD = "dummy-entry-password-2026"


@pytest.fixture
def vault_path(tmp_path: Path) -> Path:
    """Return a temporary vault path."""
    return tmp_path / "test.vault"


@pytest.fixture
def master_password() -> str:
    """Return the dummy master password used by tests."""
    return MASTER_PASSWORD


@pytest.fixture
def entry_password() -> str:
    """Return the dummy entry password used by tests."""
    return ENTRY_PASSWORD


@pytest.fixture
def populated_vault(
    vault_path: Path,
    master_password: str,
    entry_password: str,
) -> Path:
    """Create a vault with one dummy entry and return its path."""
    session = Vault.create(vault_path, master_password)
    session.add_entry("example.test", "dummy-user", entry_password)
    return vault_path
