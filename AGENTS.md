# AGENTS.md

## Project summary

Brankas CLI is an individual final project for the Cryptography and
Information Security course at the University of Mataram. It is a local,
command-line password manager written in Python.

Student: Abdurrahman Karim (Meep), NIM F1D02410031.

Cryptographic design:

- Argon2id (`argon2-cffi`) derives a 256-bit master key from the master
  password and a random per-vault salt.
- AES-256-GCM (`cryptography`) encrypts and authenticates the vault payload.
- HMAC-SHA256 (`cryptography` / `hashlib`) provides a keyed vault fingerprint.

Current status: **implemented, tested, documented, and packaged with a
four-page paper**. Final version tag: `v1.0.0`. Repository:
<https://github.com/karimirim/brankas-cli>.

Recorded final test result: 38 test cases, 37 passed, 0 failed, 0 errors, and 1
platform-specific skip (POSIX permission bits on Windows). See
`results/test_results.md`, `results/pytest.txt`, and `results/junit.xml`.
Recorded benchmark: Argon2id mean 111.134 ms with `time_cost=3`,
`memory_cost_kib=65536`, `parallelism=4`; full data in
`results/benchmark.json` and `results/benchmark.md`.

## Non-negotiable rules

1. **Never fabricate evidence.** Test results, benchmark measurements, test
   environments, references, and performance claims may only come from a real
   run. If something has not been run, write `TBD` or state that it is not yet
   available.
2. **Never commit secrets.** Do not add real master passwords, entry passwords,
   keys, tokens, `.env` files, or `*.vault` files. Use dummy values only in
   tests and examples, and keep `.env.example` free of real credentials.
3. **Do not implement cryptography from scratch.** Use `cryptography` and
   `argon2-cffi` only. Do not add classical ciphers or RC4 for real data
   protection.
4. **Keep the scope to four subcommands.** The only commands are `init`,
   `add`, `get`, and `list`. Do not add features such as synchronization,
   password generation, browser integration, import/export, or multiple users
   without an explicit request.
5. **Preserve the layering.** `src/cli.py` handles argument parsing and exit
   codes; `src/vault.py` handles the vault format, authentication, and entry
   operations; `src/crypto.py` wraps cryptographic library calls. Do not put
   cryptography in the CLI or file-format code in the CLI.
6. **Keep error handling explicit.** Use the vault exceptions in
   `src/vault.py`, do not leak secret values in error messages, and avoid
   revealing whether a password, ciphertext, tag, header, or fingerprint was
   the failing input.
7. **Use type hints and docstrings.** New public functions and methods must
   explain purpose, arguments, return values, and raised errors.
8. **Update documentation truthfully.** Keep `README.md` aligned with the code.
   Leave unknown content as `TBD` instead of inventing it.
9. **Do not report a test as passing until it has actually run.** A skipped
   placeholder is not a pass. Record real evidence under `results/`.
10. **Disclose AI assistance.** Keep the README and paper disclosure accurate
    if AI tools contribute to the work.

## Layout

```text
brankas-cli/
├── src/
│   ├── __init__.py
│   ├── cli.py
│   ├── crypto.py
│   └── vault.py
├── tests/
│   ├── conftest.py
│   ├── test_functional.py
│   ├── test_negative.py
│   └── test_benchmark.py
├── scripts/
│   ├── __init__.py
│   ├── build_paper.py
│   ├── build_paper_docx.py
│   ├── generate_examples.py
│   └── run_benchmark.py
├── results/
│   ├── README.md
│   ├── benchmark.json
│   ├── benchmark.md
│   ├── junit.xml
│   ├── pytest.txt
│   └── test_results.md
├── docs/
│   ├── architecture.md
│   ├── architecture.png
│   └── test-plan.md
├── examples/
│   ├── README.md
│   └── sample_session.md
├── paper/
│   ├── README.md
│   └── FinalProject_F1D02410031.pdf
├── requirements.txt
├── requirements-dev.txt
├── pytest.ini
├── .env.example
├── .gitattributes
├── .gitignore
├── README.md
└── AGENTS.md
```

## Commands

Run commands from the repository root.

Create and activate a virtual environment on Windows PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If `python` opens the Microsoft Store alias on Windows, use `py` instead of
`python`.

Install dependencies without activation:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Install development dependencies for the paper and diagram:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

Run the test suite:

```powershell
.\.venv\Scripts\pytest.exe -q
```

Record final test evidence:

```powershell
.\.venv\Scripts\pytest.exe -q --junitxml=results\junit.xml 2>&1 |
    Tee-Object -FilePath results\pytest.txt
```

Run the full benchmark and overwrite the benchmark evidence:

```powershell
.\.venv\Scripts\python.exe -m scripts.run_benchmark
```

Regenerate the example CLI transcript:

```powershell
.\.venv\Scripts\python.exe -m scripts.generate_examples
```

Build the architecture image, test summary, and four-page paper PDF:

```powershell
.\.venv\Scripts\python.exe -m scripts.build_paper
```

Build the editable Word copy of the paper:

```powershell
.\.venv\Scripts\python.exe -m scripts.build_paper_docx
```

Check the CLI help:

```powershell
python -m src.cli --help
```

Try a command with a throwaway vault:

```powershell
python -m src.cli init --vault .\brankas.vault
```

Do not commit the resulting `*.vault` file.

## Testing policy

- All tests in `tests/` are real tests; the old
  `pytest.mark.skip(reason="not implemented yet")` markers must not be
  reintroduced.
- A platform-specific skip is acceptable only when the test cannot run on the
  current operating system. Document the reason in the test and in
  `docs/test-plan.md`.
- Negative tests must prove safe rejection, not merely that an exception type
  exists.
- AES-GCM ciphertext produced by `cryptography` includes the tag; tag
  tampering tests modify bytes at the end of the ciphertext and expect
  authentication failure.
- Benchmark tests must record parameters, repetition count, Python version,
  operating system, processor information, and measured duration. Do not add
  invented thresholds or expected timings.
- Record actual evidence in `results/` and reference it from the README only
  after a real run.
- The paper builder must read `results/junit.xml` and
  `results/benchmark.json`; it must not hardcode test counts or benchmark
  values.

## Implementation notes

- `src/crypto.py` uses Argon2id with `time_cost=3`, `memory_cost_kib=65536`,
  and `parallelism=4` by default. The values can be overridden with
  `BRANKAS_ARGON2_*` environment variables for new vaults; existing vaults use
  the parameters stored in their headers.
- Every save generates a fresh 12-byte nonce.
- The vault header is canonical JSON and is used as AES-GCM associated data.
- The HMAC fingerprint covers a length-prefixed encoding of the header, nonce,
  and ciphertext and is checked in constant time before decryption.
- Vault writes use a temporary file, `flush`, `os.fsync`, and `os.replace`.
- The JSON reader rejects duplicate keys, unknown fields, invalid Base64,
  unsupported versions, oversized files, and out-of-range KDF parameters.
- The CLI enforces a minimum master-password length of 12, hides password
  input with `getpass`, and never accepts a password as a command-line
  argument.
- Keep `init`, `add`, `get`, and `list` as the only subcommands.
- Do not push unless the user explicitly requests it.

## Paper and evidence

- The paper is `paper/FinalProject_F1D02410031.pdf`; the editable Word mirror
  is `paper/FinalProject_F1D02410031.docx`.
- The architecture diagram is `docs/architecture.png`.
- The test evidence is under `results/`.
- The paper builder is `scripts/build_paper.py` and uses ReportLab, Pillow, and
  pypdf from `requirements-dev.txt`.
- The DOCX builder is `scripts/build_paper_docx.py` and uses `python-docx`. It
  walks the same ReportLab flowables as the PDF builder, so both documents
  carry identical text, tables, and figure. Microsoft Word renders the DOCX as
  four pages on the recorded machine; the PDF remains the page-checked
  deliverable.
- If the paper page count changes, verify it is exactly four pages and review
  the rendered pages before committing.
- References in the paper must remain real standards, RFCs, or published
  papers. Do not invent citations.
