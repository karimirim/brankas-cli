# Recorded Evidence

This directory contains actual output from the project's test and benchmark
runs. No values in these files were written by hand or copied from an expected
result.

| File | Source |
| --- | --- |
| `pytest.txt` | Captured output of the final `pytest` run. |
| `junit.xml` | JUnit XML written by the same final `pytest` run. |
| `test_results.md` | Human-readable summary generated from `junit.xml` by `scripts/build_paper.py`. |
| `benchmark.json` | Full benchmark samples and environment, written by `scripts/run_benchmark.py`. |
| `benchmark.md` | Human-readable benchmark report written by the same script. |

## Final test result

- Total test cases: 38
- Passed: 37
- Failed: 0
- Errors: 0
- Skipped: 1
- Recorded pytest time: 5.849 s

The skipped case is a POSIX permission-bit test that is not applicable on
Windows. It is not an unimplemented placeholder.

## Recorded environment

- OS: Windows 11 (10.0.26300)
- Processor: Intel Core i5-12500H, 12 cores / 16 logical processors
- Python: 3.14.3 (CPython)
- cryptography: 51.0.1
- argon2-cffi: 25.1.0
- pytest: 9.2.0

## Reproduction

Run from the repository root:

```powershell
.\.venv\Scripts\pytest.exe -q --junitxml=results\junit.xml 2>&1 |
    Tee-Object -FilePath results\pytest.txt
.\.venv\Scripts\python.exe -m scripts.run_benchmark
.\.venv\Scripts\python.exe -m scripts.build_paper
```

The benchmark script overwrites `benchmark.json` and `benchmark.md` with the
new run. The paper builder overwrites `test_results.md`, the architecture
image, and the paper PDF.
