# Final Project Paper

The final paper is:

- [`FinalProject_F1D02410031.pdf`](FinalProject_F1D02410031.pdf) - four pages,
  IEEE-style two-column layout, English.

It contains the architecture diagram, functional and security test results,
benchmark results, threat model summary, requirements traceability table, ten
references, the repository URL, and the final version tag.

## Build

The PDF is generated from the real evidence files:

```powershell
.\.venv\Scripts\python.exe -m scripts.build_paper
```

Before building, run the tests and benchmark:

```powershell
.\.venv\Scripts\pytest.exe -q --junitxml=results\junit.xml 2>&1 |
    Tee-Object -FilePath results\pytest.txt
.\.venv\Scripts\python.exe -m scripts.run_benchmark
```

The builder reads `results/junit.xml` and `results/benchmark.json` and fails if
either is missing. It also regenerates `docs/architecture.png` and
`results/test_results.md`.

Development dependencies are listed in `requirements-dev.txt` (`Pillow`,
`reportlab`, and `pypdf`).
