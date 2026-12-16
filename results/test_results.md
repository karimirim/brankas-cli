# Test Results

Generated from `results/junit.xml` after the final test run.

## Summary

- Total tests: 38
- Passed: 37
- Failed: 0
- Errors: 0
- Skipped: 1
- Recorded pytest time: 5.849 s

## Environment

- Python: 3.14.3 (CPython)
- OS: Windows 11
- Processor: Intel64 Family 6 Model 154 Stepping 3, GenuineIntel
- cryptography: 51.0.1
- argon2-cffi: 25.1.0

## Test Cases

- `passed` - `test_add_replaces_existing_service`
- `passed` - `test_add_then_get_round_trip`
- `passed` - `test_aes_gcm_large_payload_round_trip`
- `passed` - `test_aes_gcm_rejects_wrong_key_and_modified_tag`
- `passed` - `test_aes_gcm_round_trip`
- `passed` - `test_argon2id_kdf_smoke_benchmark`
- `passed` - `test_cli_init_add_get_list`
- `passed` - `test_cli_master_password_mismatch`
- `passed` - `test_cli_missing_entry`
- `passed` - `test_cli_parser_exposes_required_subcommands`
- `passed` - `test_cli_short_master_password_is_rejected`
- `passed` - `test_cli_wrong_master_password`
- `passed` - `test_derive_master_key_is_deterministic`
- `passed` - `test_duplicate_json_keys_are_rejected`
- `passed` - `test_empty_fields_are_rejected[   -dummy-user-dummy-entry-password-2026]`
- `passed` - `test_empty_fields_are_rejected[-dummy-user-dummy-entry-password-2026]`
- `passed` - `test_empty_fields_are_rejected[example.test-   -dummy-entry-password-2026]`
- `passed` - `test_empty_fields_are_rejected[example.test--dummy-entry-password-2026]`
- `passed` - `test_empty_fields_are_rejected[example.test-dummy-user-]`
- `passed` - `test_encrypt_uses_unique_nonces`
- `passed` - `test_existing_vault_is_not_overwritten`
- `passed` - `test_init_creates_empty_vault`
- `passed` - `test_invalid_base64_is_rejected`
- `passed` - `test_invalid_kdf_parameters_are_rejected`
- `passed` - `test_list_services_sorted`
- `passed` - `test_malformed_json_is_rejected`
- `passed` - `test_missing_entry_is_reported`
- `passed` - `test_missing_vault_is_reported`
- `passed` - `test_modified_ciphertext_is_rejected`
- `passed` - `test_modified_fingerprint_is_rejected`
- `passed` - `test_modified_gcm_tag_is_rejected`
- `passed` - `test_modified_header_is_rejected`
- `passed` - `test_modified_salt_is_rejected`
- `passed` - `test_save_uses_a_fresh_nonce`
- `passed` - `test_unsupported_version_is_rejected`
- `passed` - `test_vault_file_does_not_contain_plaintext`
- `skipped` - `test_vault_file_permissions_are_restrictive`
- `passed` - `test_wrong_master_password_is_rejected`
