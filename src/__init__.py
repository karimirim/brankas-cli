"""Brankas CLI: a local, encrypted password manager (educational prototype).

The package is split into three layers:

* :mod:`src.cli` - command-line parsing and user-facing error handling.
* :mod:`src.vault` - vault file format, unlocking, and credential operations.
* :mod:`src.crypto` - Argon2id, AES-256-GCM, and HMAC-SHA256 primitives.

Only the four documented commands (``init``, ``add``, ``get``, ``list``) are
in scope for this project.
"""

from __future__ import annotations

__all__ = ["__version__"]

__version__ = "1.0.0"
