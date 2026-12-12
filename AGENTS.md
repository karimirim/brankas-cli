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
- HMAC-SHA256 (`cryptography`) provides a keyed vault fingerprint.

Current status: **scaffold only**. Function signatures, type hints, docstrings,
argparse commands, test placeholders, and documentation exist. Cryptographic
and vault behavior is not implemented. All tests are skipped with the reason
`not implemented yet`.

## Non-negotiable rules

1. **Never fabricate evidence.** Test results, benchmark measurements, test
   environments, references, and performance claims may only come from a real
   run. If something has not been run, write `TBD` or state that it is not yet
   available.
2. **Never commit secrets.** Do not add real master passwords, entry passwords,
   keys, tokens, `.env` files, or `*.vault` files. Use dummy values only in
   tests, and keep `.env.example` free of real credentials.
3. **Do not implement cryptography from scratch.** Use `cryptography` and
   `argon2-cffi` only. Do not add classical ciphers or RC4 for real data
   protection.
4. **Keep the scope to four subcommands.** The only commands are `init`,
   `add`, `get`, and `list`. Do not add features such as synchronization,
   password generation, browser integration, import/export, or multiple users
   without an explicit request.
5. **Preserve the layering.** `src/cli.py` handles argument parsing and exit
   codes; `src/vault.py` handles the vault format and entry operations;
   `src/crypto.py` wraps cryptographic library calls. Do not put cryptography
   in the CLI or file-format code in the CLI.
6. **Keep error handling explicit.** Use the vault exceptions in
   `src/vault.py`, do not leak secret values in error messages, and avoid
   revealing whether a password, ciphertext, or tag was the failing input.
7. **Use type hints and docstrings.** New public functions and methods must
   explain purpose, arguments, return values, and raised errors.
8. **Update documentation truthfully.** Keep `README.md` aligned with the code.
   Leave unknown content as `TBD` instead of inventing it.
9. **Do not report a test as passing until it has actually run.** A skipped
   placeholder is not a pass. Record real evidence under `results/`.
10. **Disclose AI assistance.** Keep the README disclosure accurate if AI tools
    contribute to the work.

## Layout

```text
brankas-cli/
├── src/
│   ├── __init__.py
│   ├── cli.py
│   ├── crypto.py
│   └── vault.py
├── tests/
│   ├── test_functional.py
│   ├── test_negative.py
│   └── test_benchmark.py
├── results/          # real test and benchmark evidence
├── docs/             # diagrams and supporting documentation
├── examples/         # sample inputs and outputs, no real credentials
├── requirements.txt
├── pytest.ini
├── .env.example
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

Run the test suite:

```powershell
pytest
```

Without activation:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Run only the placeholder collection (useful while the scaffold is unfinished):

```powershell
pytest --collect-only
```

Check the CLI help:

```powershell
python -m src.cli --help
```

Try a command (it will report that the operation is not implemented yet):

```powershell
python -m src.cli init --vault .\brankas.vault
```

## Testing policy

- Keep the module-level skip marker `pytest.mark.skip(reason="not implemented
  yet")` until the corresponding behavior exists.
- Replace a placeholder with a real test only after its implementation is
  available.
- Negative tests must prove safe rejection, not merely that an exception type
  exists.
- AES-GCM ciphertext produced by `cryptography` includes the tag; to test tag
  tampering, modify bytes at the end of the ciphertext and expect
  authentication failure.
- Benchmark tests must record parameters, repetition count, Python version,
  operating system, processor information, and measured duration. Do not add
  invented thresholds or expected timings.
- Record actual evidence in `results/` and reference it from the README only
  after a real run.

## Implementation notes for the next session

- Read `README.md` and the RTM requirements before changing behavior.
- Implement in this order: `src/crypto.py`, `src/vault.py`, then `src/cli.py`.
- Use a fresh random nonce for every AES-GCM encryption.
- Store the salt and KDF parameters in the vault header; never store the master
  password or derived key.
- Verify the HMAC fingerprint and AES-GCM tag before returning plaintext.
- Write the vault atomically (temporary file plus replace) to avoid partial
  files.
- Keep `init`, `add`, `get`, and `list` as the only subcommands.
- After implementation, update the skipped tests, run them for real, and record
  the results without inventing values.
