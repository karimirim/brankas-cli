# Test Plan and Recorded Results

This document describes the test strategy, maps it to the project
requirements, and records the actual test and benchmark results. It does not
invent pass/fail outcomes or timings. The raw evidence is in `results/`.

## Objectives

1. Prove that the four supported commands work end to end.
2. Prove that wrong credentials and modified vault files are rejected safely.
3. Prove that no plaintext credential fields appear in the vault file.
4. Prove that AES-GCM, Argon2id, and HMAC wrappers behave as intended.
5. Record machine-specific performance measurements with enough environment
   detail to reproduce them.

## Test environment

| Item | Value |
| --- | --- |
| OS | Windows 11 (10.0.26300) |
| Processor | Intel Core i5-12500H, 12 cores / 16 logical processors |
| Python | 3.14.3 (CPython) |
| cryptography | 51.0.1 |
| argon2-cffi | 25.1.0 |
| pytest | 9.2.0 |

The benchmark JSON contains the same environment fields and the exact
measurement timestamp.

## Test matrix

### Functional tests (`tests/test_functional.py`)

| Test | What it proves |
| --- | --- |
| `test_init_creates_empty_vault` | A valid master password creates a valid vault with the expected header and no entries. |
| `test_add_then_get_round_trip` | An entry survives save, reopen, authentication, and decryption. |
| `test_add_replaces_existing_service` | Adding an existing service replaces the old username and password and keeps one entry. |
| `test_list_services_sorted` | Listing returns deterministic sorted service names. |
| `test_vault_file_does_not_contain_plaintext` | The vault file does not contain the master password, entry password, service, or username in plaintext. |
| `test_save_uses_a_fresh_nonce` | Every save changes both the nonce and the ciphertext. |
| `test_vault_file_permissions_are_restrictive` | On POSIX, group and world permission bits are cleared. |
| `test_derive_master_key_is_deterministic` | The same password and salt derive the same key; a different salt derives a different key. |
| `test_aes_gcm_round_trip` | AES-GCM returns the original plaintext when the key and AAD are correct. |
| `test_cli_init_add_get_list` | The four CLI commands work end to end with hidden password prompts. |
| `test_cli_parser_exposes_required_subcommands` | Only the required subcommands are registered. |

### Negative tests (`tests/test_negative.py`)

| Test | What it proves |
| --- | --- |
| `test_wrong_master_password_is_rejected` | A wrong master password raises `AuthenticationError` before plaintext is returned. |
| `test_modified_ciphertext_is_rejected` | A modified ciphertext byte is detected. |
| `test_modified_gcm_tag_is_rejected` | A modified GCM tag is detected. |
| `test_modified_fingerprint_is_rejected` | A modified HMAC fingerprint is detected. |
| `test_modified_header_is_rejected` | A modified KDF work factor invalidates authentication. |
| `test_modified_salt_is_rejected` | A modified salt changes the key and is detected. |
| `test_malformed_json_is_rejected` | Invalid JSON raises `VaultFormatError`. |
| `test_unsupported_version_is_rejected` | An unknown vault version is rejected. |
| `test_duplicate_json_keys_are_rejected` | Duplicate JSON keys are rejected instead of silently accepted. |
| `test_invalid_base64_is_rejected` | Invalid Base64 in the vault is rejected. |
| `test_invalid_kdf_parameters_are_rejected` | Unreasonably low KDF parameters are rejected before derivation. |
| `test_missing_vault_is_reported` | A missing vault raises `VaultNotFoundError`. |
| `test_missing_entry_is_reported` | A missing service raises `EntryNotFoundError`. |
| `test_empty_fields_are_rejected` | Empty or whitespace-only service, username, or password is rejected. |
| `test_existing_vault_is_not_overwritten` | `init` refuses to overwrite an existing vault. |
| `test_aes_gcm_rejects_wrong_key_and_modified_tag` | The AEAD layer rejects a wrong key and a modified tag. |
| `test_cli_wrong_master_password` | The CLI returns exit code 1 and does not print stored secrets. |
| `test_cli_master_password_mismatch` | The CLI returns exit code 2 when confirmation does not match. |
| `test_cli_short_master_password_is_rejected` | The CLI enforces the minimum master-password length. |
| `test_cli_missing_entry` | The CLI reports a missing service as a vault error. |

### Benchmark and primitive tests (`tests/test_benchmark.py`)

| Test | What it proves |
| --- | --- |
| `test_argon2id_kdf_smoke_benchmark` | Argon2id executes with explicit parameters, returns a 32-byte key, and completes in measurable time. |
| `test_aes_gcm_large_payload_round_trip` | AES-GCM round-trips a 1 MiB payload and appends a 16-byte tag. |
| `test_encrypt_uses_unique_nonces` | Sixty-four encryptions with one key produce sixty-four distinct nonces. |

The smoke benchmark is not used as a pass/fail threshold. The full performance
measurement is produced by `scripts/run_benchmark.py`.

## Recorded test result

The final run was executed with:

```powershell
.\.venv\Scripts\pytest.exe -q --junitxml=results\junit.xml 2>&1 |
    Tee-Object -FilePath results\pytest.txt
```

Actual result from that run:

- Total test cases: **38**
- Passed: **37**
- Failed: **0**
- Errors: **0**
- Skipped: **1**
- Recorded pytest time: **5.849 s**

The single skipped test is
`test_vault_file_permissions_are_restrictive`. It is skipped on Windows because
POSIX permission bits are not available there; it is not an unimplemented
placeholder. The test runs on POSIX systems.

## Recorded benchmark result

The benchmark was executed with:

```powershell
.\.venv\Scripts\python.exe -m scripts.run_benchmark
```

Argon2id with `time_cost=3`, `memory_cost_kib=65536`, and `parallelism=4`:

| Statistic | Value |
| --- | --- |
| Repetitions | 10 |
| Minimum | 98.861 ms |
| Median | 108.672 ms |
| Mean | 111.134 ms |
| Maximum | 129.099 ms |

AES-256-GCM:

| Payload | Repetitions | Encrypt mean | Decrypt mean | Encrypt throughput | Decrypt throughput |
| --- | --- | --- | --- | --- | --- |
| 1 KiB | 200 | 0.010 ms | 0.007 ms | 105.9 MB/s | 143.5 MB/s |
| 10 KiB | 100 | 0.012 ms | 0.010 ms | 838.0 MB/s | 1052.6 MB/s |
| 100 KiB | 50 | 0.056 ms | 0.048 ms | 1836.2 MB/s | 2124.3 MB/s |
| 1 MiB | 20 | 1.041 ms | 1.119 ms | 1007.4 MB/s | 937.0 MB/s |

MB/s uses 10^6 bytes per second. These values are specific to the recorded
machine and run. They are not thresholds and should not be treated as
guarantees for other hardware.

## Requirement coverage

| Requirement | Evidence |
| --- | --- |
| AES-256-GCM | `test_aes_gcm_round_trip`, `test_aes_gcm_large_payload_round_trip`, `test_aes_gcm_rejects_wrong_key_and_modified_tag`, benchmark |
| Argon2id | `test_derive_master_key_is_deterministic`, `test_argon2id_kdf_smoke_benchmark`, benchmark |
| HMAC-SHA256 fingerprint | `test_modified_fingerprint_is_rejected`, `test_modified_header_is_rejected`, `test_modified_salt_is_rejected` |
| Four subcommands only | `test_cli_parser_exposes_required_subcommands`, `test_cli_init_add_get_list` |
| Safe error handling | Negative test suite and CLI exit-code tests |
| No plaintext secrets | `test_vault_file_does_not_contain_plaintext` |
| Fresh nonce per save | `test_save_uses_a_fresh_nonce`, `test_encrypt_uses_unique_nonces` |
| Atomic writes | Implemented in `_write_document`; failure path reviewed manually |
| Documentation and evidence | `README.md`, `docs/`, `results/`, `paper/` |

## Limitations of this test plan

- The tests are not an independent security audit.
- No timing thresholds are asserted because hardware varies.
- Windows ACL behavior is not covered; only POSIX mode bits are tested, and
  that test is skipped on Windows.
- The tests do not simulate malware, keyloggers, memory inspection, or a
  compromised host.
- The benchmark measures one machine and one dependency set.

## Reproduction

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
.\.venv\Scripts\pytest.exe -q --junitxml=results\junit.xml 2>&1 |
    Tee-Object -FilePath results\pytest.txt
.\.venv\Scripts\python.exe -m scripts.run_benchmark
.\.venv\Scripts\python.exe -m scripts.build_paper
```

The paper builder reads `results/junit.xml` and `results/benchmark.json` and
fails when either file is missing, so the PDF cannot silently use stale or
invented evidence.
