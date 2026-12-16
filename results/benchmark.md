# Benchmark Results

Generated: 2026-12-16T03:53:24.392102+00:00

All values below come from the run that produced this file. They are machine-specific and are not pass/fail thresholds.

## Environment

| Item | Value |
| --- | --- |
| Python | 3.14.3 |
| Implementation | CPython |
| OS | Windows 11 |
| Machine | AMD64 |
| Processor | Intel64 Family 6 Model 154 Stepping 3, GenuineIntel |
| Logical CPUs | 16 |
| cryptography | 51.0.1 |
| argon2-cffi | 25.1.0 |

## Argon2id Key Derivation

| Parameter | Value |
| --- | --- |
| time_cost | 3 |
| memory_cost_kib | 65536 |
| parallelism | 4 |
| salt length (bytes) | 16 |
| key length (bytes) | 32 |
| repetitions | 10 |
| minimum (ms) | 98.861 |
| median (ms) | 108.672 |
| mean (ms) | 111.134 |
| maximum (ms) | 129.099 |

## AES-256-GCM

| Payload (KiB) | Repetitions | Encrypt mean (ms) | Decrypt mean (ms) | Encrypt (MB/s) | Decrypt (MB/s) |
| --- | --- | --- | --- | --- | --- |
| 1.0 | 200 | 0.010 | 0.007 | 105.9 | 143.5 |
| 10.0 | 100 | 0.012 | 0.010 | 838.0 | 1052.6 |
| 100.0 | 50 | 0.056 | 0.048 | 1836.2 | 2124.3 |
| 1024.0 | 20 | 1.041 | 1.119 | 1007.4 | 937.0 |

MB/s uses 10^6 bytes per second. Encryption includes fresh nonce generation. Decryption includes authentication.
