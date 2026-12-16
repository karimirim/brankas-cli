"""Command-line entry point for Brankas CLI.

The CLI exposes exactly four subcommands:

* ``init`` - create a new encrypted vault.
* ``add``  - add or replace a credential entry.
* ``get``  - retrieve one credential entry.
* ``list`` - list stored service names.

Argument parsing and user-facing error handling live here. Cryptographic and
file-format logic lives in :mod:`src.crypto` and :mod:`src.vault`.
"""

from __future__ import annotations

import argparse
import getpass
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from src import __version__
from src.vault import DEFAULT_VAULT_PATH, Vault, VaultError

MIN_MASTER_PASSWORD_LENGTH = 12


def default_vault_path() -> Path:
    """Return the vault path from ``BRANKAS_VAULT`` or the default path."""
    configured = os.environ.get("BRANKAS_VAULT", "").strip()
    return Path(configured) if configured else DEFAULT_VAULT_PATH


def _prompt_master_password(*, confirm: bool) -> str:
    """Read and validate a master password without echoing it."""
    password = getpass.getpass("Master password: ")
    if password == "":
        raise ValueError("master password must not be empty")
    if len(password) < MIN_MASTER_PASSWORD_LENGTH:
        raise ValueError(
            "master password must be at least "
            f"{MIN_MASTER_PASSWORD_LENGTH} characters"
        )
    if confirm:
        confirmation = getpass.getpass("Confirm master password: ")
        if password != confirmation:
            raise ValueError("master passwords do not match")
    return password


def _prompt_entry_password() -> str:
    """Read and confirm a credential password without echoing it."""
    password = getpass.getpass("Entry password: ")
    if password == "":
        raise ValueError("entry password must not be empty")
    confirmation = getpass.getpass("Confirm entry password: ")
    if password != confirmation:
        raise ValueError("entry passwords do not match")
    return password


def build_parser() -> argparse.ArgumentParser:
    """Create the top-level parser and register the required subcommands."""
    parser = argparse.ArgumentParser(
        prog="brankas",
        description=(
            "Local password manager using Argon2id and AES-256-GCM. "
            "Only init, add, get, and list are supported."
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True,
        metavar="{init,add,get,list}",
    )

    init_parser = subparsers.add_parser(
        "init",
        help="Create a new encrypted vault.",
        description="Create a new empty encrypted vault.",
    )
    init_parser.add_argument(
        "--vault",
        type=Path,
        default=default_vault_path(),
        help="Vault file path (default: %(default)s).",
    )
    init_parser.set_defaults(handler=cmd_init)

    add_parser = subparsers.add_parser(
        "add",
        help="Add or replace a credential entry.",
        description=(
            "Add or replace a credential entry. The master password and the "
            "entry password are requested interactively."
        ),
    )
    add_parser.add_argument(
        "--vault",
        type=Path,
        default=default_vault_path(),
        help="Vault file path (default: %(default)s).",
    )
    add_parser.add_argument(
        "--service",
        required=True,
        help="Service label, for example github.",
    )
    add_parser.add_argument(
        "--username",
        required=True,
        help="Account name stored for the service.",
    )
    add_parser.set_defaults(handler=cmd_add)

    get_parser = subparsers.add_parser(
        "get",
        help="Retrieve one credential entry.",
        description=(
            "Retrieve the username and password for a service. The master "
            "password is requested interactively."
        ),
    )
    get_parser.add_argument(
        "--vault",
        type=Path,
        default=default_vault_path(),
        help="Vault file path (default: %(default)s).",
    )
    get_parser.add_argument(
        "--service",
        required=True,
        help="Service label to look up.",
    )
    get_parser.set_defaults(handler=cmd_get)

    list_parser = subparsers.add_parser(
        "list",
        help="List stored service names.",
        description=(
            "List stored service names. The master password is requested "
            "interactively."
        ),
    )
    list_parser.add_argument(
        "--vault",
        type=Path,
        default=default_vault_path(),
        help="Vault file path (default: %(default)s).",
    )
    list_parser.set_defaults(handler=cmd_list)

    return parser


def cmd_init(args: argparse.Namespace) -> int:
    """Handle ``brankas init``."""
    if args.vault.exists():
        raise FileExistsError(f"vault already exists: {args.vault}")
    master_password = _prompt_master_password(confirm=True)
    Vault.create(args.vault, master_password)
    print(f"Vault created: {args.vault}")
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    """Handle ``brankas add``."""
    master_password = _prompt_master_password(confirm=False)
    session = Vault.open(args.vault, master_password)
    entry_password = _prompt_entry_password()
    session.add_entry(args.service, args.username, entry_password)
    print(f"Entry saved for: {args.service.strip()}")
    return 0


def cmd_get(args: argparse.Namespace) -> int:
    """Handle ``brankas get``."""
    master_password = _prompt_master_password(confirm=False)
    session = Vault.open(args.vault, master_password)
    entry = session.get_entry(args.service)
    print(f"Service: {entry.service}")
    print(f"Username: {entry.username}")
    print(f"Password: {entry.password}")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    """Handle ``brankas list``."""
    master_password = _prompt_master_password(confirm=False)
    session = Vault.open(args.vault, master_password)
    services = session.list_services()
    if not services:
        print("Vault is empty.")
        return 0
    for service in services:
        print(service)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Parse ``argv`` and dispatch to the selected command handler.

    Args:
        argv: Argument list without the program name. ``None`` uses
            ``sys.argv[1:]``.

    Returns:
        Process exit code: zero on success, one for a vault or file error, two
        for input or usage errors, and 130 when interrupted.
    """
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        return int(args.handler(args))
    except VaultError as exc:
        print(f"brankas: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"brankas: {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"brankas: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nbrankas: interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
