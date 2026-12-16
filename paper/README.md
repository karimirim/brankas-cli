# Final Project Paper

The final paper is:

- [`FinalProject_F1D02410031.pdf`](FinalProject_F1D02410031.pdf) - four pages,
  IEEE-style two-column layout, English. This is the page-checked deliverable.
- [`FinalProject_F1D02410031.docx`](FinalProject_F1D02410031.docx) - editable
  Word copy with the same text, five tables, and the architecture figure.
  Microsoft Word renders it as four pages on the recorded machine.

Both documents contain the architecture diagram, functional and security test
results, benchmark results, threat model summary, requirements traceability
table, ten references, the repository URL, and the final version tag.

## Build

Both files are generated from the real evidence files:

```powershell
.\.venv\Scripts\python.exe -m scripts.build_paper
.\.venv\Scripts\python.exe -m scripts.build_paper_docx
```

Before building, run the tests and benchmark:

```powershell
.\.venv\Scripts\pytest.exe -q --junitxml=results\junit.xml 2>&1 |
    Tee-Object -FilePath results\pytest.txt
.\.venv\Scripts\python.exe -m scripts.run_benchmark
```

Both builders read `results/junit.xml` and `results/benchmark.json` and fail if
either is missing. The DOCX builder walks the same ReportLab flowables that
produce the PDF, so the two documents cannot drift apart in text or tables. The
builders also regenerate `docs/architecture.png` and `results/test_results.md`.

Development dependencies are listed in `requirements-dev.txt` (`Pillow`,
`reportlab`, `pypdf`, and `python-docx`).
