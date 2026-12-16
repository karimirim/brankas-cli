# Architecture and Security Design

Brankas CLI is a local, single-user password manager. It stores credential
entries in one encrypted vault file and exposes only four commands: `init`,
`add`, `get`, and `list`. This document describes the component boundaries,
the vault format, the cryptographic design, the threat model, and the known
limitations. It reflects the implementation in `src/crypto.py`,
`src/vault.py`, and `src/cli.py`.

## Component diagram

```mermaid
flowchart TD
    U[User / terminal] --> C[CLI: argparse]
    C --> V[Vault layer]
    V --> K[Crypto layer]
    K --> F[(Vault file)]
    V --> F
```

The rendered diagram used in the paper is
[`docs/architecture.png`](architecture.png).

## Component responsibilities

| Component | Responsibility | Must not do |
| --- | --- | --- |
| `src/cli.py` | Parse arguments, prompt for passwords with `getpass`, print results, translate errors into exit codes. | Derive keys, encrypt data, or define the vault format. |
| `src/vault.py` | Own the JSON format, validate entries and headers, authenticate and decrypt, perform atomic writes, enforce file permissions. | Implement cryptographic primitives directly. |
| `src/crypto.py` | Wrap Argon2id, AES-256-GCM, and HMAC-SHA256 from `argon2-cffi` and `cryptography`. | Touch the filesystem or print user-facing messages. |

This layering keeps cryptographic calls in one small module and keeps
file-format logic out of the command handlers.

## Data flow

### Create a vault

```mermaid
sequenceDiagram
    participant User
    participant CLI
    participant Vault
    participant Crypto
    participant File
    User->>CLI: init --vault brankas.vault
    CLI->>User: master password (hidden, confirmed)
    CLI->>Vault: create(path, master_password)
    Vault->>Crypto: generate_salt(16)
    Vault->>Crypto: derive_master_key(password, salt)
    Vault->>Crypto: encrypt(key, empty payload, AAD=header)
    Vault->>Crypto: compute_fingerprint(key, header+nonce+ciphertext)
    Vault->>File: atomic write
    CLI-->>User: Vault created
```

### Add an entry

```mermaid
sequenceDiagram
    participant User
    participant CLI
    participant Vault
    participant Crypto
    participant File
    User->>CLI: add --service github --username meep
    CLI->>User: master password (hidden)
    CLI->>Vault: open(path, master_password)
    Vault->>Crypto: derive_master_key(password, stored salt, stored parameters)
    Vault->>Crypto: recompute fingerprint and compare
    Vault->>Crypto: decrypt payload (AES-256-GCM)
    CLI->>User: entry password (hidden, confirmed)
    CLI->>Vault: add_entry(service, username, password)
    Vault->>Crypto: encrypt updated payload with fresh nonce
    Vault->>File: atomic write
    CLI-->>User: Entry saved
```

### Get or list entries

1. The CLI prompts for the master password.
2. The vault layer reads and validates the JSON document.
3. The salt and KDF parameters are read from the header.
4. The key is derived with Argon2id.
5. The HMAC fingerprint is recomputed and compared in constant time.
6. AES-256-GCM decrypts and authenticates the payload.
7. The payload JSON is parsed and validated.
8. Only then does the CLI print the requested entry or service list.

A wrong password, a modified ciphertext, a modified tag, a modified header, or
a modified fingerprint all produce the same generic authentication error before
plaintext is returned.

## Vault format

The vault is a versioned JSON document. The header is public because the key
must be derivable before decryption; the credential payload is encrypted.

```json
{
  "version": 1,
  "kdf": {
    "name": "argon2id",
    "salt": "<base64 of 16 random bytes>",
    "time_cost": 3,
    "memory_cost_kib": 65536,
    "parallelism": 4
  },
  "cipher": {
    "name": "aes-256-gcm",
    "nonce": "<base64 of 12 random bytes>",
    "ciphertext": "<base64 of AES-GCM ciphertext and 16-byte tag>"
  },
  "fingerprint": "<base64 of 32-byte HMAC-SHA256>"
}
```

The decrypted payload has this shape:

```json
{
  "entries": [
    {
      "service": "example.test",
      "username": "dummy-user",
      "password": "dummy-entry-password"
    }
  ]
}
```

Entries are sorted by service before serialization so the plaintext is
deterministic. Adding an entry with an existing service replaces that entry.

## Cryptographic parameters

| Parameter | Value | Rationale |
| --- | --- | --- |
| KDF | Argon2id (`argon2-cffi`) | Memory-hard, side-channel-resistant hybrid mode; RFC 9106. |
| Salt | 16 random bytes per vault | Prevents precomputed tables and makes identical passwords derive different keys. |
| Time cost | 3 | Interactive profile; measured mean derivation time is recorded in `results/benchmark.md`. |
| Memory cost | 65536 KiB (64 MiB) | Increases the cost of parallel offline guessing. |
| Parallelism | 4 lanes | Uses available cores while keeping the profile portable. |
| Master key | 32 bytes | AES-256 key length. |
| AEAD | AES-256-GCM (`cryptography`) | Confidentiality plus authentication; FIPS 197 and NIST SP 800-38D. |
| Nonce | 12 random bytes per save | GCM-recommended size; a fresh nonce is generated for every save. |
| Tag | 16 bytes, appended by the library | Detects ciphertext modification. |
| Fingerprint | HMAC-SHA256 with the master key | Keyed early integrity and password check. |
| AAD | Canonical JSON of version and KDF header | Binds public parameters to the ciphertext. |

The KDF parameters are stored in the header so the vault remains portable, but
they are covered by both the AAD and the fingerprint. A modified work factor
therefore invalidates authentication instead of silently lowering the cost.

## Key and nonce management

- The master password is never written to disk, passed as a command-line
  argument, or included in error messages.
- The derived key exists only in process memory for the lifetime of the
  unlocked vault session.
- The salt is generated once per vault with `secrets.token_bytes`.
- The nonce is generated fresh on every save with `secrets.token_bytes(12)`.
  Reusing a nonce with the same key would be catastrophic for GCM, so the vault
  never reuses a saved nonce.
- The HMAC fingerprint is computed over a length-prefixed encoding of the AAD,
  nonce, and ciphertext. Length prefixes prevent ambiguous concatenations.
- Fingerprint comparison uses `hmac.compare_digest`.

## Validation and failure handling

The vault reader and parser reject:

- missing files and non-file paths;
- files larger than 10 MiB;
- invalid UTF-8 or invalid JSON;
- duplicate JSON keys;
- unknown or missing top-level, KDF, cipher, or entry fields;
- unsupported vault versions, KDF names, and cipher names;
- invalid Base64;
- wrong salt, nonce, ciphertext, or fingerprint lengths;
- Argon2id parameters outside the accepted bounds (`time_cost` 1-10,
  `memory_cost_kib` 8192-1048576, `parallelism` 1-16);
- empty or overlong service, username, and password fields.

The CLI maps outcomes to exit codes:

| Exit code | Meaning |
| --- | --- |
| 0 | Success. |
| 1 | Vault, authentication, format, or file error. |
| 2 | Invalid input, password policy failure, or mismatched confirmation. |
| 130 | Interrupted with Ctrl+C. |

Authentication failures use one generic message. The program does not reveal
whether the master password, ciphertext, tag, header, or fingerprint was the
failing input.

## Atomic writes and file permissions

Saving a vault performs these steps:

1. Serialize the complete document in memory.
2. Create a temporary file in the same directory as the vault.
3. Write the JSON, flush it, and call `os.fsync`.
4. Apply mode `0600` where the operating system supports POSIX permission bits.
5. Replace the target with `os.replace`.
6. Apply mode `0600` to the final path.

If a write fails, the temporary file is removed and the previous vault file
remains in place. The in-memory entry map is also restored when `add_entry`
fails, so the session does not silently diverge from the file.

On Windows, POSIX mode bits are not a complete access-control mechanism. The
file is still written through the same atomic path, but users who need strong
local access control should rely on Windows account permissions and disk
encryption.

## Threat model

### In scope

- An attacker obtains a copy of the vault file and can read or modify it.
- The attacker performs an offline password-guessing attack.
- The attacker modifies the ciphertext, tag, header, salt, nonce, or
  fingerprint.
- The attacker supplies malformed JSON or unreasonable KDF parameters.
- A user enters a wrong master password or invalid input.

### Out of scope

- Malware, keyloggers, or a compromised operating system.
- Memory inspection, swap file analysis, or crash dump analysis.
- Shoulder surfing, terminal scrollback, or screen capture.
- Recovery of a forgotten master password.
- Multi-user access control, synchronization, or remote backup.
- Denial of service against the host beyond the bounded KDF parameters.

### Security properties

- **Confidentiality:** credential fields are encrypted with AES-256-GCM; the
  vault file contains no plaintext service names, usernames, or passwords in
  the tested case.
- **Integrity and authenticity:** the GCM tag and the keyed HMAC fingerprint
  detect modification.
- **Offline guessing resistance:** Argon2id with 64 MiB and three passes makes
  each candidate password expensive in memory and time.
- **Header binding:** the canonical header is authenticated as AAD, preventing
  parameter downgrade.
- **Safe failure:** wrong credentials and tampered files produce a generic
  error before plaintext is returned.
- **Crash safety:** atomic replacement avoids partially written vaults.

## Known limitations

- Python cannot guarantee secure erasure of secrets from process memory.
- The tool cannot protect a host that is already compromised.
- The KDF parameters and salt are public by design.
- The master password policy is enforced by the CLI, not by the vault format.
- There is no recovery mechanism, synchronization, or multi-user support.
- The implementation has not been independently audited.
- Windows ACLs are not explicitly configured; POSIX mode bits are applied only
  where supported.

These limitations are acceptable for an educational final project. They are
not acceptable for production credential storage without further work.

## Related files

- [`src/crypto.py`](../src/crypto.py) - cryptographic wrappers.
- [`src/vault.py`](../src/vault.py) - vault format, authentication, atomic writes.
- [`src/cli.py`](../src/cli.py) - command handlers and exit codes.
- [`docs/test-plan.md`](test-plan.md) - test matrix and reproduction steps.
- [`results/benchmark.md`](../results/benchmark.md) - measured performance.
- [`results/test_results.md`](../results/test_results.md) - recorded test results.
