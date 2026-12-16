"""Performance and primitive tests for Brankas CLI.

The full benchmark is run separately with ``python -m scripts.run_benchmark``.
These tests keep the suite fast while still exercising the KDF and AEAD paths
with real library calls. No timing threshold is asserted because the measured
values depend on the machine.
"""

from __future__ import annotations

import os
import time

from src import crypto


def test_argon2id_kdf_smoke_benchmark() -> None:
    """Argon2id runs with explicit parameters and returns a 32-byte key."""
    salt = crypto.generate_salt()
    repetitions = 3

    started = time.perf_counter()
    key = b""
    for _ in range(repetitions):
        key = crypto.derive_master_key(
            "dummy-master-password-2026",
            salt,
            time_cost=1,
            memory_cost_kib=8192,
            parallelism=1,
        )
    elapsed = time.perf_counter() - started

    assert len(key) == crypto.KEY_SIZE
    assert elapsed > 0


def test_aes_gcm_large_payload_round_trip() -> None:
    """AES-GCM handles a larger payload and returns it unchanged."""
    key = os.urandom(crypto.KEY_SIZE)
    plaintext = os.urandom(1024 * 1024)

    blob = crypto.encrypt(key, plaintext)
    recovered = crypto.decrypt(key, blob)

    assert recovered == plaintext
    assert len(blob.ciphertext) == len(plaintext) + crypto.GCM_TAG_SIZE


def test_encrypt_uses_unique_nonces() -> None:
    """Repeated encryptions with one key must not reuse a nonce."""
    key = os.urandom(crypto.KEY_SIZE)
    nonces = {
        crypto.encrypt(key, b"dummy payload").nonce
        for _ in range(64)
    }

    assert len(nonces) == 64
