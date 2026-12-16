# Brankas CLI

## Title

**Brankas CLI: A Secure Password Manager for the Command Line**

Individual final project for the Cryptography and Information Security course,
Informatics Engineering, Faculty of Engineering, University of Mataram.

- **Student:** Abdurrahman Karim (Meep)
- **Student ID:** F1D02410031
- **Repository:** <https://github.com/karimirim/brankas-cli>
- **Final version:** `v1.0.0`
- **Paper (PDF):** [`paper/FinalProject_F1D02410031.pdf`](paper/FinalProject_F1D02410031.pdf)
- **Paper (editable DOCX):** [`paper/FinalProject_F1D02410031.docx`](paper/FinalProject_F1D02410031.docx)

Status: implemented, tested, and documented. The last recorded run produced
37 passed tests, 0 failed tests, and 1 platform-specific skip; see
[`results/test_results.md`](results/test_results.md) and
[`results/pytest.txt`](results/pytest.txt).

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

Implemented security properties:

- Credential entries are never written to disk in plaintext.
- AES-256-GCM authenticates the encrypted payload, so modified ciphertext or
  authentication tags are rejected.
- Argon2id derives the encryption key from the master password and a random
  per-vault salt.
- An HMAC-SHA256 fingerprint provides a keyed integrity check and an early
  password check before decryption.
- The master password is requested interactively and is never stored or placed
  in a shell argument.
- Each save uses a fresh random 96-bit nonce.
- The canonical public header is authenticated as AES-GCM associated data.
- Vault writes are atomic: a temporary file is written, flushed, and replaced.
- Vault files receive restrictive POSIX permissions where the platform
  supports them.
- The CLI enforces a minimum master-password length of 12 characters and
  confirms new passwords.
- The parser rejects duplicate JSON keys, unknown fields, invalid Base64,
  unsupported versions, oversized files, and unreasonable KDF parameters.

Features outside this scope, such as synchronization, password generation,
browser integration, import/export, multiple users, and recovery, are
intentionally not part of the project.

## Algorithms

| Purpose | Algorithm | Library | Use |
| --- | --- | --- | --- |
| Key derivation | Argon2id | `argon2-cffi` | Derive a 256-bit key from the master password and a random salt. |
| Confidentiality and authenticity | AES-256-GCM | `cryptography` | Encrypt the serialized credential payload and authenticate it. |
| Integrity and fingerprint | HMAC-SHA256 | `cryptography` / `hashlib` | Compute a keyed fingerprint over the authenticated header, nonce, and ciphertext. |

No cryptographic algorithm is implemented from scratch. The project relies on
the trusted implementations provided by the two libraries above.

Final parameters and measured behavior:

| Parameter | Value |
| --- | --- |
| Argon2id time cost | `3` |
| Argon2id memory cost | `65536` KiB (64 MiB) |
| Argon2id parallelism | `4` |
| Salt length | 16 random bytes per vault |
| Derived key length | 32 bytes |
| GCM nonce length | 12 random bytes per save |
| GCM tag length | 16 bytes |
| Fingerprint | HMAC-SHA256, 32 bytes |
| AAD | Canonical JSON of the version and KDF header |

The measured Argon2id mean derivation time was **111.134 ms** (minimum
98.861 ms, maximum 129.099 ms) over 10 repetitions on the recorded machine.
The full benchmark is in [`results/benchmark.md`](results/benchmark.md) and
[`results/benchmark.json`](results/benchmark.json). These are measurements, not
guaranteed thresholds for other hardware.

## Architecture

The code is split into three layers so that command handling, vault storage,
and cryptographic operations remain independent:

| Path | Responsibility |
| --- | --- |
| `src/cli.py` | Define the `argparse` interface, prompt for passwords, dispatch commands, and translate errors into exit codes. |
| `src/vault.py` | Define the versioned vault format, authenticate and decrypt, handle entries, perform atomic writes, and expose vault exceptions. |
| `src/crypto.py` | Wrap Argon2id, AES-256-GCM, and HMAC-SHA256 calls with clear contracts. |
| `tests/` | Functional, negative, and primitive/benchmark tests. |
| `docs/` | Architecture, threat model, test plan, and the rendered diagram. |
| `results/` | Evidence from real test and benchmark runs. |
| `examples/` | A generated sample CLI session with dummy credentials. |
| `scripts/` | Benchmark, example, and paper-generation scripts. |
| `paper/` | The four-page conference paper PDF. |

Data flow:

1. The user enters the master password.
2. A random salt is read from the vault header (or created during `init`).
3. Argon2id derives a 32-byte key from the password and salt.
4. During save, the credential entries are serialized, encrypted with
   AES-256-GCM using a fresh nonce, and accompanied by an HMAC-SHA256
   fingerprint. The document is written atomically.
5. During unlock, the key is derived again, the fingerprint is verified in
   constant time, and the AES-GCM payload is decrypted and authenticated.
6. Any wrong password, modified ciphertext, modified tag, modified header, or
   malformed vault is rejected before plaintext is returned.

Threat model summary:

- **Protected against:** an attacker who obtains a copy of the vault file but
  does not know the master password; undetected modification of the encrypted
  payload or public header; casual inspection of local files.
- **Not protected against:** malware, keyloggers, memory inspection, a
  compromised operating system, shoulder surfing, terminal scrollback, or a
  weak master password.
- **Out of scope:** remote synchronization, multi-user access, recovery of a
  forgotten master password, and side-channel resistance claims.

See [`docs/architecture.md`](docs/architecture.md) for the full design,
[`docs/architecture.png`](docs/architecture.png) for the diagram, and
[`docs/test-plan.md`](docs/test-plan.md) for the test matrix.

## Prerequisites

- Python 3.10 or newer. The recorded environment used Python 3.14.3.
- `pip`.
- A terminal (PowerShell, Command Prompt, or a POSIX shell).
- Git is optional and only needed to clone or version the repository.
- Optional for regenerating the paper: the packages in
  `requirements-dev.txt` (`Pillow`, `reportlab`, `pypdf`).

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

To regenerate the paper and its supporting image, install the development
dependencies as well:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

## Configuration

The CLI reads configuration from environment variables. `.env.example` lists
the supported names and contains no real credentials. It is a template, not an
automatically loaded file; export the values in your shell before running the
CLI.

| Variable | Default | Purpose |
| --- | --- | --- |
| `BRANKAS_VAULT` | `./brankas.vault` | Default vault path. |
| `BRANKAS_ARGON2_TIME_COST` | `3` | Argon2id iteration count for new vaults. |
| `BRANKAS_ARGON2_MEMORY_COST_KIB` | `65536` | Argon2id memory cost in KiB for new vaults. |
| `BRANKAS_ARGON2_PARALLELISM` | `4` | Argon2id parallelism for new vaults. |

The Argon2id variables are read when the `src.crypto` module is imported. The
parameters are stored in each vault header, so changing the environment later
does not silently change an existing vault. The accepted bounds are
`time_cost` 1-10, `memory_cost_kib` 8192-1048576, and `parallelism` 1-16.

The master password is deliberately not a configuration variable. It is
entered interactively and is never stored in the repository, a `.env` file, or
the vault.

`.env` and all `*.vault` files are ignored by Git. Never commit real secrets,
keys, tokens, or personal data.

## User Manual

Show the available commands:

```bash
python -m src.cli --help
```

Create a new vault:

```bash
python -m src.cli init --vault ./brankas.vault
```

The CLI asks for the master password twice. It must contain at least 12
characters. `init` refuses to overwrite an existing vault.

Add or replace an entry:

```bash
python -m src.cli add --vault ./brankas.vault --service github --username meep
```

The CLI asks for the master password and then for the entry password twice.
Do not put real passwords in shell arguments or shell history. Adding an
existing service replaces that service's stored username and password.

Retrieve one entry:

```bash
python -m src.cli get --vault ./brankas.vault --service github
```

`get` prints the service, username, and password to standard output. Run it in
a private terminal; the password can be visible in terminal scrollback.

List stored service names:

```bash
python -m src.cli list --vault ./brankas.vault
```

If the vault is empty, `list` prints `Vault is empty.` Service names are
printed in sorted order after successful authentication.

Exit codes:

| Code | Meaning |
| --- | --- |
| `0` | Success. |
| `1` | Vault, authentication, format, or file error. |
| `2` | Invalid input, password policy failure, or mismatched confirmation. |
| `130` | Interrupted by the user. |

A generated transcript with dummy credentials is available in
[`examples/sample_session.md`](examples/sample_session.md). It was produced by
`python -m scripts.generate_examples`; the temporary vault was deleted after
the run.

## Testing

Run the test suite from the repository root:

```powershell
.\.venv\Scripts\pytest.exe -q
```

To regenerate the JUnit and text evidence used by the paper:

```powershell
.\.venv\Scripts\pytest.exe -q --junitxml=results\junit.xml 2>&1 |
    Tee-Object -FilePath results\pytest.txt
```

Recorded result from the final run:

| Metric | Value |
| --- | --- |
| Total test cases | 38 |
| Passed | 37 |
| Failed | 0 |
| Errors | 0 |
| Skipped | 1 |
| Recorded pytest time | 5.849 s |

The skipped test is `test_vault_file_permissions_are_restrictive`. It is
skipped on Windows because POSIX permission bits are not available there; it
is not an unimplemented placeholder. The same test runs on POSIX systems.

The test files cover:

- `tests/test_functional.py` - vault creation, storing and retrieving entries,
  listing services, fresh nonces, no plaintext in the vault file, deterministic
  key derivation, AES-GCM round trips, and the four-command CLI.
- `tests/test_negative.py` - wrong master password, modified ciphertext,
  modified authentication tag, modified fingerprint, modified header, modified
  salt, malformed JSON, unsupported versions, duplicate JSON keys, invalid
  Base64, unreasonable KDF parameters, missing vault, missing entry, invalid
  input, and CLI error behavior.
- `tests/test_benchmark.py` - Argon2id execution, a 1 MiB AES-GCM round trip,
  and nonce uniqueness.

Actual evidence:

- [`results/pytest.txt`](results/pytest.txt) - captured pytest output.
- [`results/junit.xml`](results/junit.xml) - JUnit XML used to build the paper.
- [`results/test_results.md`](results/test_results.md) - human-readable summary.
- [`docs/test-plan.md`](docs/test-plan.md) - test matrix and reproduction steps.

## Results

### Benchmark

The full benchmark is produced by:

```powershell
.\.venv\Scripts\python.exe -m scripts.run_benchmark
```

Recorded environment: Windows 11, Intel Core i5-12500H (12 cores / 16 logical
processors), Python 3.14.3, cryptography 51.0.1, argon2-cffi 25.1.0.

Argon2id with `time_cost=3`, `memory_cost_kib=65536`, `parallelism=4`:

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
machine and run; they are not thresholds or guarantees.

Evidence:

- [`results/benchmark.json`](results/benchmark.json) - full samples and
  environment.
- [`results/benchmark.md`](results/benchmark.md) - human-readable report.

### Paper

The four-page conference paper is
[`paper/FinalProject_F1D02410031.pdf`](paper/FinalProject_F1D02410031.pdf). It
contains the architecture diagram, the test results table, the benchmark
table, the threat model summary, the requirements traceability table, and ten
references.

An editable Word copy with the same text, tables, and figure is
[`paper/FinalProject_F1D02410031.docx`](paper/FinalProject_F1D02410031.docx).
Microsoft Word renders that DOCX as four pages on the recorded machine; the
PDF remains the page-checked deliverable.

Regenerate the PDF after running the tests and benchmark:

```powershell
.\.venv\Scripts\python.exe -m scripts.build_paper
```

Regenerate the DOCX:
```powershell
.\.venv\Scripts\python.exe -m scripts.build_paper_docx
```

Both builders read `results/junit.xml` and `results/benchmark.json` and fail
when either file is missing. The DOCX builder reuses the PDF builder's
flowables, so both documents always carry identical content. They also
regenerate [`docs/architecture.png`](docs/architecture.png) and
[`results/test_results.md`](results/test_results.md).

## Limitations

- This is an educational prototype, not an audited or production-ready
  password manager.
- The vault is local to one machine. There is no synchronization, backup,
  sharing, or multi-user support.
- There is no recovery mechanism. If the master password is lost, the vault
  cannot be decrypted.
- Security depends on the strength of the master password and on the chosen
  Argon2id parameters.
- The KDF parameters and salt are public by design; they are needed before the
  key can be derived.
- Python cannot guarantee secure erasure of secrets from process memory.
- The design does not protect against a compromised host, malware, keyloggers,
  screen capture, memory inspection, swap files, crash dumps, or physical
  access to an unlocked session.
- Secret values may be visible in the terminal when `get` prints them; the user
  is responsible for the surrounding environment.
- POSIX permission bits are applied where supported. Windows ACLs are not
  explicitly configured.
- The implementation has not been independently audited.

## Student Name and ID

- **Name:** Abdurrahman Karim (Meep)
- **Student ID:** F1D02410031
- **Program:** Informatics Engineering, Faculty of Engineering, University of
  Mataram
- **Course:** Cryptography and Information Security (MKL1304132)

## AI Assistance Disclosure

Generative AI tools, including an OpenCode coding assistant, were used as an
aid for repository scaffolding, documentation drafts, paper-generation scripts,
and code suggestions. The student reviewed the implementation, ran the tests
and benchmarks, and remains responsible for all code, sources, and results. AI
was not used to fabricate test results, benchmark values, or references. All
reported evidence comes from the runs recorded under `results/`.
