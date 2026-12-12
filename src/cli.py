"""Command-line entry point for Brankas CLI.

The CLI exposes exactly four subcommands:

* ``init`` - create a new encrypted vault.
* ``add``  - add or replace a credential entry.
* ``get``  - retrieve one credential entry.
* ``list`` - list stored service names.

This module only wires ``argparse`` to command handlers. The handlers raise
``NotImplementedError`` in the scaffold, and :func:`main` turns that into a
clear message and a non-zero exit status. Cryptographic and file-format logic
belongs in :mod:`src.crypto` and :mod:`src.vault`, not here.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from src import __version__
from src.vault import DEFAULT_VAULT_PATH, VaultError


def default_vault_path() -> Path:
    """Return the vault path from ``BRANKAS_VAULT`` or the default path."""
    return Path(os.environ.get("BRANKAS_VAULT", str(DEFAULT_VAULT_PATH)))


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
    """Handle ``brankas init``.

    Args:
        args: Parsed arguments containing ``vault``.

    Returns:
        Process exit code zero on success.
    """
    raise NotImplementedError("The init command is not implemented yet.")


def cmd_add(args: argparse.Namespace) -> int:
    """Handle ``brankas add``.

    Args:
        args: Parsed arguments containing ``vault``, ``service``, and
            ``username``. The entry password is requested interactively.

    Returns:
        Process exit code zero on success.
    """
    raise NotImplementedError("The add command is not implemented yet.")


def cmd_get(args: argparse.Namespace) -> int:
    """Handle ``brankas get``.

    Args:
        args: Parsed arguments containing ``vault`` and ``service``.

    Returns:
        Process exit code zero on success.
    """
    raise NotImplementedError("The get command is not implemented yet.")


def cmd_list(args: argparse.Namespace) -> int:
    """Handle ``brankas list``.

    Args:
        args: Parsed arguments containing ``vault``.

    Returns:
        Process exit code zero on success.
    """
    raise NotImplementedError("The list command is not implemented yet.")


def main(argv: Sequence[str] | None = None) -> int:
    """Parse ``argv`` and dispatch to the selected command handler.

    Args:
        argv: Argument list without the program name. ``None`` uses
            ``sys.argv[1:]``.

    Returns:
        Process exit code: zero on success, one for a vault error, two for
        usage or unimplemented operations, and 130 when interrupted.
    """
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        return int(args.handler(args))
    except NotImplementedError as exc:
        print(f"brankas: {exc}", file=sys.stderr)
        return 2
    except VaultError as exc:
        print(f"brankas: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nbrankas: interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
