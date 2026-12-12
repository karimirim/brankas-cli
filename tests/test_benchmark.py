"""Performance test placeholders for Brankas CLI.

The RTM asks for benchmarks with comparable parameters and recorded testing
conditions. This file defines the intended KDF benchmark. It is skipped until
the implementation exists, and it must never contain invented measurements.
"""

from __future__ import annotations

import platform
import time

import pytest

from src import crypto

pytestmark = pytest.mark.skip(reason="not implemented yet")

MASTER_PASSWORD = "dummy-master-password"
REPETITIONS = 5


def test_argon2id_kdf_benchmark() -> None:
    """Measure KDF time with fixed parameters and record the environment.

    The real test should store the Python version, operating system, CPU
    information, Argon2id parameters, repetition count, and measured durations
    in ``results/``. Report only values produced by an actual run.
    """
    salt = crypto.generate_salt()

    started = time.perf_counter()
    for _ in range(REPETITIONS):
        crypto.derive_master_key(MASTER_PASSWORD, salt)
    elapsed = time.perf_counter() - started

    evidence = {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "processor": platform.processor(),
        "repetitions": REPETITIONS,
        "elapsed_seconds": elapsed,
    }

    # A benchmark records evidence; it does not invent a pass/fail threshold.
    assert evidence["elapsed_seconds"] > 0
