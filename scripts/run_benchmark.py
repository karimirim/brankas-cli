"""Run Argon2id and AES-256-GCM benchmarks and write real evidence.

Usage:
    python -m scripts.run_benchmark

The script writes ``results/benchmark.json`` and ``results/benchmark.md``.
Every value comes from the current machine and the current run; no expected
timings or fabricated measurements are stored.
"""

from __future__ import annotations

import json
import os
import platform
import statistics
import time
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

from src import crypto

REPO_ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = REPO_ROOT / "results"
KDF_REPETITIONS = 10
AES_CASES: tuple[tuple[int, int], ...] = (
    (1 * 1024, 200),
    (10 * 1024, 100),
    (100 * 1024, 50),
    (1024 * 1024, 20),
)


def _package_version(name: str) -> str:
    """Return an installed package version or ``unknown``."""
    try:
        return version(name)
    except PackageNotFoundError:
        return "unknown"


def _environment() -> dict[str, Any]:
    """Collect the environment details required for a comparable benchmark."""
    uname = platform.uname()
    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "python": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "system": uname.system,
        "release": uname.release,
        "version": uname.version,
        "machine": uname.machine,
        "processor": uname.processor or "unknown",
        "cpu_count": os.cpu_count(),
        "cryptography": _package_version("cryptography"),
        "argon2-cffi": _package_version("argon2-cffi"),
        "pytest": _package_version("pytest"),
    }


def _summary(samples_ns: list[int]) -> dict[str, Any]:
    """Summarize nanosecond samples in milliseconds."""
    samples_ms = [sample / 1_000_000 for sample in samples_ns]
    return {
        "samples_ms": [round(value, 6) for value in samples_ms],
        "min_ms": round(min(samples_ms), 6),
        "median_ms": round(statistics.median(samples_ms), 6),
        "mean_ms": round(statistics.mean(samples_ms), 6),
        "max_ms": round(max(samples_ms), 6),
    }


def _benchmark_kdf() -> dict[str, Any]:
    """Measure Argon2id key derivation with the project defaults."""
    salt = crypto.generate_salt()
    parameters = {
        "time_cost": crypto.ARGON2_TIME_COST,
        "memory_cost_kib": crypto.ARGON2_MEMORY_COST_KIB,
        "parallelism": crypto.ARGON2_PARALLELISM,
    }

    # Warm-up call, excluded from the reported samples.
    key = crypto.derive_master_key(
        "dummy-master-password-2026",
        salt,
        time_cost=parameters["time_cost"],
        memory_cost_kib=parameters["memory_cost_kib"],
        parallelism=parameters["parallelism"],
    )

    samples_ns: list[int] = []
    for _ in range(KDF_REPETITIONS):
        started = time.perf_counter_ns()
        key = crypto.derive_master_key(
            "dummy-master-password-2026",
            salt,
            time_cost=parameters["time_cost"],
            memory_cost_kib=parameters["memory_cost_kib"],
            parallelism=parameters["parallelism"],
        )
        samples_ns.append(time.perf_counter_ns() - started)

    return {
        "algorithm": "Argon2id",
        "parameters": parameters,
        "salt_length_bytes": len(salt),
        "key_length_bytes": len(key),
        "repetitions": KDF_REPETITIONS,
        **_summary(samples_ns),
    }


def _benchmark_aes_gcm() -> list[dict[str, Any]]:
    """Measure AES-256-GCM encryption and decryption at several sizes."""
    key = os.urandom(crypto.KEY_SIZE)
    results: list[dict[str, Any]] = []

    for payload_bytes, repetitions in AES_CASES:
        plaintext = os.urandom(payload_bytes)

        # Warm-up call, excluded from the reported samples.
        crypto.decrypt(key, crypto.encrypt(key, plaintext))

        encrypt_ns: list[int] = []
        decrypt_ns: list[int] = []

        for _ in range(repetitions):
            started = time.perf_counter_ns()
            blob = crypto.encrypt(key, plaintext)
            encrypt_ns.append(time.perf_counter_ns() - started)

            started = time.perf_counter_ns()
            recovered = crypto.decrypt(key, blob)
            decrypt_ns.append(time.perf_counter_ns() - started)
            if recovered != plaintext:
                raise RuntimeError("AES-GCM round trip failed during benchmark")

        encrypt_seconds = sum(encrypt_ns) / 1_000_000_000
        decrypt_seconds = sum(decrypt_ns) / 1_000_000_000
        total_bytes = payload_bytes * repetitions

        results.append(
            {
                "payload_bytes": payload_bytes,
                "payload_kib": round(payload_bytes / 1024, 3),
                "repetitions": repetitions,
                "encrypt": _summary(encrypt_ns),
                "decrypt": _summary(decrypt_ns),
                "encrypt_throughput_mb_s": round(
                    total_bytes / encrypt_seconds / 1_000_000,
                    3,
                ),
                "decrypt_throughput_mb_s": round(
                    total_bytes / decrypt_seconds / 1_000_000,
                    3,
                ),
            }
        )

    return results


def _markdown(data: dict[str, Any]) -> str:
    """Render a human-readable benchmark report."""
    environment = data["environment"]
    kdf = data["kdf"]
    lines = [
        "# Benchmark Results",
        "",
        f"Generated: {environment['generated_at_utc']}",
        "",
        "All values below come from the run that produced this file. "
        "They are machine-specific and are not pass/fail thresholds.",
        "",
        "## Environment",
        "",
        "| Item | Value |",
        "| --- | --- |",
        f"| Python | {environment['python']} |",
        f"| Implementation | {environment['python_implementation']} |",
        f"| OS | {environment['system']} {environment['release']} |",
        f"| Machine | {environment['machine']} |",
        f"| Processor | {environment['processor']} |",
        f"| Logical CPUs | {environment['cpu_count']} |",
        f"| cryptography | {environment['cryptography']} |",
        f"| argon2-cffi | {environment['argon2-cffi']} |",
        "",
        "## Argon2id Key Derivation",
        "",
        "| Parameter | Value |",
        "| --- | --- |",
        f"| time_cost | {kdf['parameters']['time_cost']} |",
        f"| memory_cost_kib | {kdf['parameters']['memory_cost_kib']} |",
        f"| parallelism | {kdf['parameters']['parallelism']} |",
        f"| salt length (bytes) | {kdf['salt_length_bytes']} |",
        f"| key length (bytes) | {kdf['key_length_bytes']} |",
        f"| repetitions | {kdf['repetitions']} |",
        f"| minimum (ms) | {kdf['min_ms']:.3f} |",
        f"| median (ms) | {kdf['median_ms']:.3f} |",
        f"| mean (ms) | {kdf['mean_ms']:.3f} |",
        f"| maximum (ms) | {kdf['max_ms']:.3f} |",
        "",
        "## AES-256-GCM",
        "",
        "| Payload (KiB) | Repetitions | Encrypt mean (ms) | Decrypt mean (ms) | Encrypt (MB/s) | Decrypt (MB/s) |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for row in data["aes_gcm"]:
        lines.append(
            f"| {row['payload_kib']:.1f} | {row['repetitions']} | "
            f"{row['encrypt']['mean_ms']:.3f} | {row['decrypt']['mean_ms']:.3f} | "
            f"{row['encrypt_throughput_mb_s']:.1f} | "
            f"{row['decrypt_throughput_mb_s']:.1f} |"
        )
    lines.extend(
        [
            "",
            "MB/s uses 10^6 bytes per second. Encryption includes fresh nonce "
            "generation. Decryption includes authentication.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    """Run all benchmarks and write JSON and Markdown evidence."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    data = {
        "environment": _environment(),
        "kdf": _benchmark_kdf(),
        "aes_gcm": _benchmark_aes_gcm(),
    }

    json_path = RESULTS_DIR / "benchmark.json"
    markdown_path = RESULTS_DIR / "benchmark.md"
    json_path.write_text(
        json.dumps(data, indent=2) + "\n",
        encoding="utf-8",
    )
    markdown_path.write_text(_markdown(data), encoding="utf-8")

    print(f"Wrote {json_path}")
    print(f"Wrote {markdown_path}")
    print(
        "Argon2id mean: "
        f"{data['kdf']['mean_ms']:.3f} ms "
        f"(min {data['kdf']['min_ms']:.3f} ms, "
        f"max {data['kdf']['max_ms']:.3f} ms)"
    )
    for row in data["aes_gcm"]:
        print(
            f"AES-GCM {row['payload_kib']:.1f} KiB: "
            f"encrypt {row['encrypt']['mean_ms']:.3f} ms, "
            f"decrypt {row['decrypt']['mean_ms']:.3f} ms"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
