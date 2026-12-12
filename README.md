# Brankas CLI

## Title

**Brankas CLI: A Secure Password Manager for the Command Line**

Individual final project for the Cryptography and Information Security course,
Informatics Engineering, Faculty of Engineering, University of Mataram.

Current repository status: **scaffold only**. The command interface, module
boundaries, test placeholders, and documentation structure exist. Cryptographic
and vault operations are not implemented yet, so the commands currently exit
with a clear "not implemented yet" message.

## Objectives

- Build a local command-line password manager that stores credentials in an
  encrypted vault protected by one master password.
- Apply authenticated encryption for confidentiality and integrity, a
  memory-hard key derivation function for password-based key generation, and a
  keyed fingerprint for an additional integrity check.
- Evaluate normal functionality, rejection of wrong credentials, detection of
  tampering, and key-derivation performance using reproducible tests.
- Document the threat model, data flow, parameters, key management, and
  security limitations honestly.

## Features

The project scope is limited to four commands:

- `init` - create a new empty encrypted vault.
- `add` - add or replace a credential entry for a service.
- `get` - retrieve the username and password for one service.
- `list` - list the stored service names.

Planned security properties:

- Credential entries are never written to disk in plaintext.
- AES-256-GCM authenticates the encrypted payload, so modified ciphertext or
  authentication tags are rejected.
- Argon2id derives the encryption key from the master password and a random
  per-vault salt.
- An HMAC-SHA256 fingerprint provides a keyed integrity check stored with the
  vault.
- The master password is requested interactively and is never stored.
- Each encryption uses a fresh random nonce.

Features outside this scope, such as synchronization, password generation,
browser integration, import/export, and multiple users, are intentionally not
part of the project.

## Algorithms

| Purpose | Algorithm | Library | Intended use |
| --- | --- | --- | --- |
| Key derivation | Argon2id | `argon2-cffi` | Derive a 256-bit key from the master password and a random salt. |
| Confidentiality and authenticity | AES-256-GCM | `cryptography` | Encrypt the serialized credential payload and authenticate it. |
| Integrity and fingerprint | HMAC-SHA256 | `cryptography` | Compute a keyed fingerprint of the vault payload. |

No cryptographic algorithm is implemented from scratch. The project relies on
the trusted implementations provided by the two libraries above.

Initial parameter choices (to be validated by a real benchmark before final
submission):

| Parameter | Initial value |
| --- | --- |
| Argon2id time cost | `3` |
| Argon2id memory cost | `65536` KiB (64 MiB) |
| Argon2id parallelism | `4` |
| Salt length | 16 bytes |
| Derived key length | 32 bytes |
| GCM nonce length | 12 bytes |
| GCM tag length | 16 bytes |

Benchmark results and final parameter justification are **TBD** and will only
be added from an actual run.

## Architecture

The code is split into three layers so that command handling, vault storage,
and cryptographic operations remain independent:

| Path | Responsibility |
| --- | --- |
| `src/cli.py` | Define the `argparse` interface, dispatch commands, and translate errors into exit codes. |
| `src/vault.py` | Define the versioned vault format, unlock and save operations, entry handling, and vault-specific exceptions. |
| `src/crypto.py` | Wrap Argon2id, AES-256-GCM, and HMAC-SHA256 calls with clear contracts. |
| `tests/` | Functional, negative, and performance test placeholders. |
| `docs/` | Architecture diagrams and supporting documentation. |
| `results/` | Evidence from real test and benchmark runs. |
| `examples/` | Sample inputs and outputs, with no real credentials. |

Planned data flow:

1. The user enters the master password.
2. A random salt is read from the vault header (or created during `init`).
3. Argon2id derives a 32-byte key from the password and salt.
4. During save, the credential entries are serialized, encrypted with
   AES-256-GCM using a fresh nonce, and accompanied by an HMAC-SHA256
   fingerprint. The document is written atomically.
5. During unlock, the key is derived again, the fingerprint is verified, and
   the AES-GCM payload is decrypted and authenticated.
6. Any wrong password, modified ciphertext, modified tag, or malformed vault is
   rejected with a clear error.

Planned threat model:

- **Protected against:** an attacker who obtains a copy of the vault file but
  does not know the master password; undetected modification of the encrypted
  payload; casual inspection of local files.
- **Not protected against:** malware, keyloggers, memory inspection, a
  compromised operating system, shoulder surfing, or a weak master password.
- **Out of scope:** remote synchronization, multi-user access, recovery of a
  forgotten master password, and side-channel resistance claims.

A detailed architecture diagram is **TBD** and will be placed under `docs/`.

## Prerequisites

- Python 3.10 or newer.
- `pip`.
- A terminal (PowerShell, Command Prompt, or a POSIX shell).
- Git is optional and only needed to clone or version the repository.

No network service, database server, or cloud account is required.

## Installation

Create a virtual environment and install the dependencies from the repository
root.

Windows PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Linux or macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If the `python` command opens the Microsoft Store alias on Windows, use `py`
instead. The project can also be run without activating the environment by
calling `.venv\Scripts\python.exe` directly.

## Configuration

The CLI reads configuration from environment variables. `.env.example` lists
the supported names and contains no real credentials. It is a template, not an
automatically loaded file; export the values in your shell before running the
CLI.

| Variable | Default | Purpose |
| --- | --- | --- |
| `BRANKAS_VAULT` | `./brankas.vault` | Default vault path. |
| `BRANKAS_ARGON2_TIME_COST` | `3` | Argon2id iteration count. |
| `BRANKAS_ARGON2_MEMORY_COST_KIB` | `65536` | Argon2id memory cost in KiB. |
| `BRANKAS_ARGON2_PARALLELISM` | `4` | Argon2id parallelism. |

The master password is deliberately not a configuration variable. It is
entered interactively and is never stored in the repository, a `.env` file, or
the vault.

`.env` and all `*.vault` files are ignored by Git. Never commit real secrets,
keys, tokens, or personal data.

## User Manual

The intended command interface is shown below. Because this repository is
currently a scaffold, each command parses its arguments but exits with a
"not implemented yet" message until the implementation is completed.

Show the available commands:

```bash
python -m src.cli --help
```

Create a new vault:

```bash
python -m src.cli init --vault ./brankas.vault
```

Add or replace an entry:

```bash
python -m src.cli add --vault ./brankas.vault --service github --username meep
```

The master password and the entry password are requested interactively. Do not
put real passwords in shell arguments or shell history.

Retrieve one entry:

```bash
python -m src.cli get --vault ./brankas.vault --service github
```

List stored service names:

```bash
python -m src.cli list --vault ./brankas.vault
```

Exit codes:

| Code | Meaning |
| --- | --- |
| `0` | Success. |
| `1` | Vault or authentication error. |
| `2` | Usage error or operation not implemented yet. |
| `130` | Interrupted by the user. |

Adding an existing service replaces that service's stored username and
password. The exact terminal output of each command is **TBD** until the
implementation is completed and tested; no output is fabricated here.

## Testing

Run the test suite from the repository root:

```bash
pytest
```

The test files cover the following intended scenarios:

- `tests/test_functional.py` - normal vault creation, storing and retrieving an
  entry, listing services, and the required command interface.
- `tests/test_negative.py` - wrong master password, modified ciphertext,
  modified authentication tag, modified fingerprint, missing vault, and
  missing entry.
- `tests/test_benchmark.py` - KDF timing with fixed parameters and repetitions,
  including recorded environment details.

All tests are currently placeholders skipped with the reason
`not implemented yet`. Actual results, benchmark values, and the test
environment are **TBD**. Only output from a real run will be recorded under
`results/`.

## Limitations

- This is an educational prototype, not an audited or production-ready
  password manager.
- The vault is local to one machine. There is no synchronization, backup,
  sharing, or multi-user support.
- There is no recovery mechanism. If the master password is lost, the vault
  cannot be decrypted.
- Security depends on the strength of the master password and on the chosen
  Argon2id parameters.
- Python cannot guarantee secure erasure of secrets from process memory.
- The design does not protect against a compromised host, malware, keyloggers,
  screen capture, memory inspection, or physical access to an unlocked session.
- Secret values may be visible in the terminal when `get` prints them; the user
  is responsible for the surrounding environment.
- The threat model, residual risks, and any benchmark-based parameter tuning
  are **TBD** until the implementation and testing phases are complete.

## Student Name and ID

- **Name:** Abdurrahman Karim (Meep)
- **Student ID:** F1D02410031
- **Program:** Informatics Engineering, Faculty of Engineering, University of
  Mataram
- **Course:** Cryptography and Information Security (MKL1304132)

## AI Assistance Disclosure

Generative AI tools, including an OpenCode coding assistant, were used as an
aid for repository scaffolding, documentation drafts, and code suggestions.
The student reviewed the suggestions and remains responsible for all code,
sources, and results. AI was not used to fabricate test results, benchmarks,
or references. Any AI-assisted material will be verified and adapted before
final submission.
