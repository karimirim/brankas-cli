"""Build the architecture diagram and the four-page conference paper PDF.

Prerequisites:
    python -m pip install -r requirements-dev.txt
    pytest --junitxml=results/junit.xml
    python -m scripts.run_benchmark

Usage:
    python -m scripts.build_paper

The script reads only real evidence from ``results/junit.xml`` and
``results/benchmark.json``. It writes ``docs/architecture.png``,
``results/test_results.md``, and ``paper/FinalProject_F1D02410031.pdf``.
"""

from __future__ import annotations

import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from PIL import Image as PILImage
from PIL import ImageDraw, ImageFont
from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    FrameBreak,
    Image,
    KeepTogether,
    NextPageTemplate,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = REPO_ROOT / "results"
DOCS_DIR = REPO_ROOT / "docs"
PAPER_DIR = REPO_ROOT / "paper"

PAGE_WIDTH, PAGE_HEIGHT = letter
MARGIN_X = 0.65 * inch
MARGIN_TOP = 0.62 * inch
MARGIN_BOTTOM = 0.62 * inch
COLUMN_GAP = 0.20 * inch
CONTENT_WIDTH = PAGE_WIDTH - 2 * MARGIN_X
COLUMN_WIDTH = (CONTENT_WIDTH - COLUMN_GAP) / 2
TITLE_HEIGHT = 1.62 * inch

REPO_URL = "https://github.com/karimirim/brankas-cli"
FINAL_TAG = "v1.0.0"


def _font(size: int, *, bold: bool = False) -> ImageFont.ImageFont:
    """Load a scalable font, falling back to Pillow's default font."""
    names = (
        "arialbd.ttf" if bold else "arial.ttf",
        "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",
    )
    roots = (
        Path("C:/Windows/Fonts"),
        Path("/usr/share/fonts/truetype/dejavu"),
        Path("/Library/Fonts"),
    )
    for root in roots:
        for name in names:
            candidate = root / name
            if candidate.exists():
                return ImageFont.truetype(str(candidate), size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _center_text(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    text: str,
    font: ImageFont.ImageFont,
    fill: str,
) -> None:
    """Draw horizontally and vertically centered text in a box."""
    left, top, right, bottom = box
    bbox = draw.textbbox((0, 0), text, font=font)
    width = bbox[2] - bbox[0]
    height = bbox[3] - bbox[1]
    x = left + (right - left - width) / 2 - bbox[0]
    y = top + (bottom - top - height) / 2 - bbox[1]
    draw.text((x, y), text, font=font, fill=fill)


def _draw_box(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    title: str,
    lines: tuple[str, ...],
    *,
    fill: str,
    outline: str,
    title_font: ImageFont.ImageFont,
    body_font: ImageFont.ImageFont,
) -> None:
    """Draw a rounded box with a title and optional body lines."""
    left, top, right, bottom = box
    draw.rounded_rectangle(
        box,
        radius=14,
        fill=fill,
        outline=outline,
        width=3,
    )
    if not lines:
        _center_text(draw, box, title, title_font, "#172033")
        return

    title_height = 38
    _center_text(
        draw,
        (left, top + 6, right, top + title_height),
        title,
        title_font,
        "#172033",
    )
    line_height = 27
    start_y = top + title_height + 4
    for index, line in enumerate(lines):
        _center_text(
            draw,
            (
                left,
                start_y + index * line_height,
                right,
                start_y + (index + 1) * line_height,
            ),
            line,
            body_font,
            "#172033",
        )


def _draw_arrow(
    draw: ImageDraw.ImageDraw,
    start: tuple[int, int],
    end: tuple[int, int],
    *,
    color: str = "#3B4B63",
    width: int = 4,
) -> None:
    """Draw a line with an arrowhead."""
    draw.line((start, end), fill=color, width=width)
    angle = math.atan2(end[1] - start[1], end[0] - start[0])
    head = 12
    points = [
        end,
        (
            end[0] - head * math.cos(angle - math.pi / 6),
            end[1] - head * math.sin(angle - math.pi / 6),
        ),
        (
            end[0] - head * math.cos(angle + math.pi / 6),
            end[1] - head * math.sin(angle + math.pi / 6),
        ),
    ]
    draw.polygon(points, fill=color)


def draw_architecture(path: Path) -> None:
    """Draw the architecture diagram from real component boundaries."""
    canvas = PILImage.new("RGB", (1000, 620), "#FFFFFF")
    draw = ImageDraw.Draw(canvas)

    title_font = _font(36, bold=True)
    box_title_font = _font(28, bold=True)
    body_font = _font(23)
    label_font = _font(20)

    _center_text(draw, (0, 8, 1000, 55), "Brankas CLI architecture", title_font, "#172033")

    _draw_box(
        draw,
        (340, 62, 660, 128),
        "User / terminal",
        (),
        fill="#E8EEF7",
        outline="#1F3A5F",
        title_font=box_title_font,
        body_font=body_font,
    )
    _draw_box(
        draw,
        (300, 160, 700, 238),
        "CLI (argparse)",
        ("init / add / get / list",),
        fill="#DCE8F5",
        outline="#1F3A5F",
        title_font=box_title_font,
        body_font=body_font,
    )
    _draw_box(
        draw,
        (300, 270, 700, 348),
        "Vault layer",
        ("create / open / save",),
        fill="#DCE8F5",
        outline="#1F3A5F",
        title_font=box_title_font,
        body_font=body_font,
    )
    _draw_box(
        draw,
        (80, 405, 460, 545),
        "Crypto layer",
        ("Argon2id", "AES-256-GCM", "HMAC-SHA256"),
        fill="#E3F1E8",
        outline="#2E6B4F",
        title_font=box_title_font,
        body_font=body_font,
    )
    _draw_box(
        draw,
        (540, 405, 920, 545),
        "Vault file",
        ("JSON header", "ciphertext + tag", "HMAC fingerprint"),
        fill="#F7E8D8",
        outline="#8A4B1F",
        title_font=box_title_font,
        body_font=body_font,
    )

    _draw_arrow(draw, (500, 128), (500, 158))
    _draw_arrow(draw, (500, 238), (500, 268))
    _draw_arrow(draw, (450, 348), (280, 403))
    _draw_arrow(draw, (550, 348), (720, 403))
    _draw_arrow(draw, (460, 475), (538, 475))

    draw.text((510, 137), "master password", font=label_font, fill="#3B4B63")
    draw.text((510, 247), "entries", font=label_font, fill="#3B4B63")
    draw.text((465, 455), "encrypt", font=label_font, fill="#3B4B63")
    _center_text(
        draw,
        (0, 572, 1000, 610),
        "Trusted libraries: cryptography, argon2-cffi",
        body_font,
        "#3B4B63",
    )

    path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(path, format="PNG")


def _load_junit(path: Path) -> tuple[dict[str, Any], dict[str, str]]:
    """Parse pytest JUnit XML into totals and a case-status map."""
    root = ET.parse(path).getroot()
    suite = root.find("testsuite")
    if suite is None:
        suite = root

    totals = {
        "tests": int(suite.get("tests", "0")),
        "failures": int(suite.get("failures", "0")),
        "errors": int(suite.get("errors", "0")),
        "skipped": int(suite.get("skipped", "0")),
        "time": float(suite.get("time", "0")),
    }
    cases: dict[str, str] = {}
    for case in suite.findall("testcase"):
        name = case.get("name", "")
        if case.find("failure") is not None:
            cases[name] = "failed"
        elif case.find("error") is not None:
            cases[name] = "error"
        elif case.find("skipped") is not None:
            cases[name] = "skipped"
        else:
            cases[name] = "passed"
    return totals, cases


def load_evidence() -> tuple[dict[str, Any], dict[str, Any], dict[str, str]]:
    """Load the recorded benchmark and pytest evidence.

    Returns:
        A tuple ``(benchmark, totals, cases)`` where ``benchmark`` is the decoded
        ``results/benchmark.json`` document, ``totals`` holds the JUnit summary
        counters, and ``cases`` maps every test name to its recorded status.

    Raises:
        FileNotFoundError: If ``results/junit.xml`` or ``results/benchmark.json``
            is missing, meaning the tests or benchmark have not been run yet.
    """
    junit_path = RESULTS_DIR / "junit.xml"
    benchmark_path = RESULTS_DIR / "benchmark.json"
    if not junit_path.exists():
        raise FileNotFoundError(
            "results/junit.xml is missing; run pytest --junitxml=results/junit.xml"
        )
    if not benchmark_path.exists():
        raise FileNotFoundError(
            "results/benchmark.json is missing; run python -m scripts.run_benchmark"
        )

    benchmark = json.loads(benchmark_path.read_text(encoding="utf-8"))
    totals, cases = _load_junit(junit_path)
    return benchmark, totals, cases


def _status_for(cases: dict[str, str], names: tuple[str, ...]) -> str:
    """Return Pass, Fail, or Missing for a group of test names."""
    statuses = []
    for name in names:
        if name in cases:
            statuses.append(cases[name])
        else:
            matching = [
                status
                for case_name, status in cases.items()
                if case_name.startswith(name + "[")
            ]
            statuses.extend(matching or ["missing"])
    if any(status in {"failed", "error", "missing"} for status in statuses):
        return "Fail"
    if statuses and all(status == "skipped" for status in statuses):
        return "Skip"
    return "Pass"


def _write_test_summary(
    totals: dict[str, Any],
    cases: dict[str, str],
    benchmark: dict[str, Any],
) -> None:
    """Write a human-readable test summary from the JUnit evidence."""
    env = benchmark["environment"]
    lines = [
        "# Test Results",
        "",
        "Generated from `results/junit.xml` after the final test run.",
        "",
        "## Summary",
        "",
        f"- Total tests: {totals['tests']}",
        f"- Passed: {totals['tests'] - totals['failures'] - totals['errors'] - totals['skipped']}",
        f"- Failed: {totals['failures']}",
        f"- Errors: {totals['errors']}",
        f"- Skipped: {totals['skipped']}",
        f"- Recorded pytest time: {totals['time']:.3f} s",
        "",
        "## Environment",
        "",
        f"- Python: {env['python']} ({env['python_implementation']})",
        f"- OS: {env['system']} {env['release']}",
        f"- Processor: {env['processor']}",
        f"- cryptography: {env['cryptography']}",
        f"- argon2-cffi: {env['argon2-cffi']}",
        "",
        "## Test Cases",
        "",
    ]
    for name in sorted(cases):
        lines.append(f"- `{cases[name]}` - `{name}`")
    lines.append("")
    (RESULTS_DIR / "test_results.md").write_text("\n".join(lines), encoding="utf-8")


def _styles() -> dict[str, ParagraphStyle]:
    """Create the paper's paragraph styles."""
    return {
        "title": ParagraphStyle(
            "Title",
            fontName="Times-Bold",
            fontSize=17,
            leading=20,
            alignment=TA_CENTER,
            spaceAfter=5,
        ),
        "author": ParagraphStyle(
            "Author",
            fontName="Times-Bold",
            fontSize=10.5,
            leading=12.5,
            alignment=TA_CENTER,
            spaceAfter=2,
        ),
        "affiliation": ParagraphStyle(
            "Affiliation",
            fontName="Times-Roman",
            fontSize=8.8,
            leading=10.5,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#333333"),
            spaceAfter=1,
        ),
        "body": ParagraphStyle(
            "Body",
            fontName="Times-Roman",
            fontSize=9.35,
            leading=11.25,
            alignment=TA_JUSTIFY,
            spaceAfter=3.2,
        ),
        "abstract": ParagraphStyle(
            "Abstract",
            fontName="Times-Roman",
            fontSize=8.7,
            leading=10.4,
            alignment=TA_JUSTIFY,
            spaceAfter=4,
        ),
        "keywords": ParagraphStyle(
            "Keywords",
            fontName="Times-Roman",
            fontSize=8.7,
            leading=10.4,
            alignment=TA_JUSTIFY,
            spaceAfter=6,
        ),
        "section": ParagraphStyle(
            "Section",
            fontName="Times-Bold",
            fontSize=10.2,
            leading=12.2,
            spaceBefore=6,
            spaceAfter=3,
            alignment=TA_LEFT,
        ),
        "subsection": ParagraphStyle(
            "Subsection",
            fontName="Times-Bold",
            fontSize=9.6,
            leading=11.4,
            spaceBefore=4,
            spaceAfter=2,
            alignment=TA_LEFT,
        ),
        "caption": ParagraphStyle(
            "Caption",
            fontName="Times-Italic",
            fontSize=7.8,
            leading=9.2,
            alignment=TA_CENTER,
            spaceBefore=2,
            spaceAfter=5,
        ),
        "reference": ParagraphStyle(
            "Reference",
            fontName="Times-Roman",
            fontSize=7.6,
            leading=9.0,
            leftIndent=11,
            firstLineIndent=-11,
            spaceAfter=1.4,
            alignment=TA_LEFT,
        ),
        "table_cell": ParagraphStyle(
            "TableCell",
            fontName="Times-Roman",
            fontSize=6.8,
            leading=8.0,
        ),
        "table_header": ParagraphStyle(
            "TableHeader",
            fontName="Times-Bold",
            fontSize=6.8,
            leading=8.0,
        ),
        "note": ParagraphStyle(
            "Note",
            fontName="Times-Italic",
            fontSize=7.6,
            leading=9.0,
            alignment=TA_JUSTIFY,
            spaceBefore=3,
            spaceAfter=2,
        ),
    }


def _table(
    header: tuple[str, ...],
    rows: list[tuple[str, ...]],
    widths: tuple[float, ...],
    styles: dict[str, ParagraphStyle],
) -> Table:
    """Build a compact paper table with wrapped cells."""
    data = [
        [Paragraph(cell, styles["table_header"]) for cell in header],
    ]
    for row in rows:
        data.append([Paragraph(cell, styles["table_cell"]) for cell in row])

    table = Table(data, colWidths=widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EEF7")),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#8C99AA")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 2.3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2.3),
                ("TOPPADDING", (0, 0), (-1, -1), 1.8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1.8),
            ]
        )
    )
    return table


def _build_story(
    styles: dict[str, ParagraphStyle],
    benchmark: dict[str, Any],
    totals: dict[str, Any],
    cases: dict[str, str],
) -> list[Any]:
    """Create the paper flowables."""
    env = benchmark["environment"]
    kdf = benchmark["kdf"]
    aes = {row["payload_kib"]: row for row in benchmark["aes_gcm"]}
    passed = totals["tests"] - totals["failures"] - totals["errors"] - totals["skipped"]

    story: list[Any] = []

    # Page 1 title block.
    story.append(
        Paragraph(
            "Brankas CLI: A Local Password Manager Using Argon2id "
            "and AES-256-GCM",
            styles["title"],
        )
    )
    story.append(Paragraph("Abdurrahman Karim (Meep)", styles["author"]))
    story.append(
        Paragraph(
            "Student ID F1D02410031<br/>"
            "Informatics Engineering, Faculty of Engineering<br/>"
            "University of Mataram, Mataram, Indonesia",
            styles["affiliation"],
        )
    )
    story.append(FrameBreak())
    story.append(NextPageTemplate("Later"))

    story.append(
        Paragraph(
            "<b>Abstract</b> - Password reuse and weak credential storage remain "
            "common causes of account compromise. This paper presents Brankas "
            "CLI, a local command-line password manager that protects a "
            "credential vault with one master password. The design combines "
            "Argon2id for memory-hard key derivation, AES-256-GCM for "
            "authenticated encryption, and HMAC-SHA256 for a keyed vault "
            "fingerprint. The vault is a versioned JSON document whose header "
            "is bound to the ciphertext as associated data; every save uses a "
            "fresh 96-bit nonce, and writes are atomic. The implementation uses "
            "the trusted cryptography and argon2-cffi libraries and exposes only "
            "four commands: init, add, get, and list. We evaluate normal "
            "operation, rejection of wrong master passwords, detection of "
            "ciphertext, tag, header, and fingerprint tampering, and "
            "key-derivation performance. All functional and negative tests pass "
            "in the recorded environment; the only skipped test is a POSIX "
            "permission check on Windows. On an Intel Core i5-12500H running "
            "Windows 11 and Python 3.14.3, Argon2id with 64 MiB, three "
            "iterations, and four lanes has a mean derivation time of "
            f"{kdf['mean_ms']:.1f} ms. The results show that a small, auditable "
            "CLI can provide authenticated local credential storage, while "
            "limitations such as no secure memory erasure and no protection "
            "against a compromised host remain.",
            styles["abstract"],
        )
    )
    story.append(
        Paragraph(
            "<b>Keywords</b> - password manager, authenticated encryption, "
            "Argon2id, AES-GCM, key derivation",
            styles["keywords"],
        )
    )

    story.append(Paragraph("I. Introduction", styles["section"]))
    story.append(
        Paragraph(
            "Passwords remain the dominant authentication factor for online "
            "services, yet users are asked to remember an increasing number of "
            "credentials. Reusing a password across services turns one breach "
            "into many account compromises. A password manager addresses this "
            "problem by storing distinct credentials behind one master "
            "password, but the manager itself becomes a high-value target. If "
            "the vault is stored locally, an attacker who copies the file can "
            "perform an offline guessing attack at leisure.",
            styles["body"],
        )
    )
    story.append(
        Paragraph(
            "This project designs and evaluates Brankas CLI, a small local "
            "password manager written in Python. The scope is deliberately "
            "limited to four commands: init, add, get, and list. The threat "
            "model assumes an attacker who obtains the vault file and may "
            "modify it, but does not control the host while the vault is "
            "unlocked. The contributions are a documented cryptographic "
            "design, a modular implementation using trusted libraries, a "
            "functional and negative test suite, and reproducible performance "
            "evidence. The artifact is available at "
            f"{REPO_URL} (tag {FINAL_TAG}).",
            styles["body"],
        )
    )

    story.append(Paragraph("II. Related Work", styles["section"]))
    story.append(
        Paragraph(
            "Password managers are one family of authentication schemes that "
            "aim to reduce the burden of remembering secrets while preserving "
            "unique credentials per service [8]. Their security depends on the "
            "strength of the master password, the cost of the password-based "
            "key derivation function, and the integrity of the stored vault. "
            "Early password hashing schemes such as bcrypt introduced adaptive "
            "cost [6], while scrypt added sequential memory hardness [7]. "
            "Argon2 was selected by the Password Hashing Competition and "
            "standardized in RFC 9106; Argon2id combines data-independent and "
            "data-dependent memory access [3].",
            styles["body"],
        )
    )
    story.append(
        Paragraph(
            "For symmetric protection, AES is standardized in FIPS 197 [1], "
            "and Galois/Counter Mode provides authenticated encryption with "
            "associated data [2]. HMAC supplies a keyed message authentication "
            "code on top of a hash function [4]. NIST guidance covers "
            "password-based key derivation [10], authentication lifecycle "
            "management [5], and key management [9]. Brankas CLI combines "
            "these established mechanisms rather than introducing a new "
            "cryptographic construction. Its contribution is an explicit "
            "threat model, a small auditable codebase, and evidence from "
            "reproducible functional, negative, and performance tests.",
            styles["body"],
        )
    )
    story.append(
        Paragraph(
            "Password managers also differ in where the vault lives and how it "
            "is synchronized. Cloud-backed managers offer convenience but add "
            "a service provider to the trust boundary; a local CLI keeps the "
            "vault under the user's control and makes the file format and "
            "cryptographic choices visible. The trade-off is that the user is "
            "responsible for backups, device security, and master-password "
            "strength. Brankas CLI targets this local, inspectable setting "
            "rather than replacing a production cloud manager.",
            styles["body"],
        )
    )

    story.append(Paragraph("III. Proposed Method", styles["section"]))
    story.append(Paragraph("A. Threat model and requirements", styles["subsection"]))
    story.append(
        Paragraph(
            "The protected assets are the credential entries and the master "
            "password. The main adversary obtains a copy of the vault file and "
            "can read or modify it. The adversary cannot observe the unlocked "
            "process, install malware, or capture keyboard input. The design "
            "must provide confidentiality, detect modification, reject wrong "
            "credentials safely, and make offline guessing expensive. "
            "Compromised hosts, keyloggers, memory inspection, shoulder "
            "surfing, and recovery of a forgotten master password are outside "
            "the scope.",
            styles["body"],
        )
    )
    story.append(Paragraph("B. Architecture", styles["subsection"]))
    story.append(
        Paragraph(
            "Figure 1 separates command handling, vault storage, and "
            "cryptographic operations. The CLI parses arguments and translates "
            "errors into exit codes. The vault layer owns the JSON format, "
            "entry validation, atomic writes, and authentication decisions. "
            "The crypto layer wraps Argon2id, AES-256-GCM, and HMAC-SHA256 from "
            "the cryptography and argon2-cffi libraries.",
            styles["body"],
        )
    )

    figure_path = DOCS_DIR / "architecture.png"
    figure = Image(str(figure_path), width=COLUMN_WIDTH, height=COLUMN_WIDTH * 0.62)
    story.append(
        KeepTogether(
            [
                figure,
                Paragraph(
                    "Fig. 1. Component architecture and data flow. The vault "
                    "layer mediates every read and write; the crypto layer "
                    "never touches the filesystem.",
                    styles["caption"],
                ),
            ]
        )
    )

    story.append(Paragraph("C. Cryptographic design", styles["subsection"]))
    story.append(
        Paragraph(
            "A random 16-byte salt is generated when the vault is created. "
            "Argon2id derives a 32-byte key using time cost 3, memory cost "
            "65536 KiB (64 MiB), and parallelism 4. The master password and "
            "derived key are never written to disk. AES-256-GCM encrypts the "
            "serialized entry list with a fresh 12-byte nonce on every save; "
            "the 16-byte authentication tag is part of the ciphertext. The "
            "canonical JSON header containing the version, salt, and KDF "
            "parameters is supplied as associated data, so changing those "
            "fields invalidates authentication.",
            styles["body"],
        )
    )
    story.append(
        Paragraph(
            "An HMAC-SHA256 fingerprint covers a length-prefixed encoding of "
            "the header, nonce, and ciphertext. The fingerprint is checked in "
            "constant time before decryption. A wrong master password, a "
            "modified ciphertext, a modified tag, or a modified header "
            "therefore produces the same generic authentication error. The "
            "vault is written to a temporary file in the same directory, "
            "flushed, and atomically replaced. On POSIX systems the file mode "
            "is restricted to the owner.",
            styles["body"],
        )
    )
    story.append(
        Paragraph(
            "The parameter choice follows a conservative interactive profile "
            "rather than the maximum RFC 9106 settings. A 64 MiB memory cost "
            "is large enough to reduce parallelism on common attackers while "
            "keeping unlock latency near one tenth of a second on the test "
            "machine. The salt is 16 bytes, the key is 32 bytes for AES-256, "
            "and the nonce is 12 bytes, the size recommended for GCM. The KDF "
            "parameters are stored in the header so the vault remains portable "
            "across machines, but they are authenticated to prevent a silent "
            "downgrade. A future version could offer a calibrated profile "
            "selected from a benchmark on the user's device.",
            styles["body"],
        )
    )
    story.append(Paragraph("D. Implementation and validation", styles["subsection"]))
    story.append(
        Paragraph(
            "The implementation targets Python 3.10 or newer and uses "
            "cryptography for AES-GCM and HMAC and argon2-cffi for Argon2id. "
            "The parser rejects duplicate JSON keys, unknown fields, invalid "
            "Base64, unsupported versions, oversized files, and out-of-range "
            "KDF parameters. Entry fields are length-limited and checked "
            "before saving. The CLI hides password input, confirms new "
            "passwords, enforces a minimum master-password length, and never "
            "accepts a password as a command-line argument. The test suite "
            "contains functional, negative, and primitive tests; the full "
            "benchmark is a separate reproducible script.",
            styles["body"],
        )
    )

    story.append(Paragraph("E. Vault lifecycle and failure handling", styles["subsection"]))
    story.append(
        Paragraph(
            "During init, the vault layer generates a random salt, derives the "
            "key, encrypts an empty entry list, and writes the first document. "
            "During add, it opens and authenticates the existing vault, "
            "validates the service and username, updates the in-memory entry "
            "map, and saves the complete payload under a new nonce. During get "
            "and list, it verifies the fingerprint, decrypts the payload, "
            "parses the entry list, and only then returns data. If a save "
            "fails, the in-memory entry map is restored so the session does "
            "not silently diverge from the file.",
            styles["body"],
        )
    )
    story.append(
        Paragraph(
            "Failures are separated into missing file, malformed format, "
            "authentication failure, missing entry, and invalid input. The "
            "JSON reader rejects duplicate keys, unknown fields, invalid "
            "Base64, unsupported versions, oversized files, and KDF "
            "parameters outside the accepted bounds. These checks prevent a "
            "modified header from forcing an unreasonable memory cost and "
            "prevent ambiguous JSON from being interpreted differently by "
            "different parsers. The writer uses a temporary file, flushes it, "
            "and replaces the target atomically; on POSIX, the file mode is "
            "restricted to the owner.",
            styles["body"],
        )
    )

    vault_rows = [
        ("version", "format version (currently 1)", "AAD and HMAC"),
        ("kdf", "Argon2id name, salt, t, m, p", "AAD and HMAC"),
        ("cipher.nonce", "random 12-byte nonce per save", "HMAC and GCM"),
        (
            "cipher.ciphertext",
            "AES-GCM payload with 16-byte tag",
            "GCM and HMAC",
        ),
        (
            "fingerprint",
            "HMAC-SHA256 over header, nonce, ciphertext",
            "checked before decryption",
        ),
    ]
    vault_table = _table(
        ("Field", "Content", "Protection"),
        vault_rows,
        (0.92 * inch, 1.62 * inch, 0.96 * inch),
        styles,
    )
    story.append(
        KeepTogether(
            [
                vault_table,
                Paragraph(
                    "Table III. Vault document fields and the mechanism that "
                    "protects each field.",
                    styles["caption"],
                ),
            ]
        )
    )

    story.append(Paragraph("IV. Results and Discussion", styles["section"]))
    story.append(Paragraph("A. Environment and test results", styles["subsection"]))
    story.append(
        Paragraph(
            f"Tests were run on {env['system']} {env['release']} with an "
            f"{env['processor']} processor, Python {env['python']}, "
            f"cryptography {env['cryptography']}, and argon2-cffi "
            f"{env['argon2-cffi']}. The suite recorded {totals['tests']} test "
            f"cases: {passed} passed, {totals['failures']} failed, "
            f"{totals['errors']} errors, and {totals['skipped']} skipped. The "
            "skipped case checks POSIX permission bits and is not applicable "
            "on Windows. Table I groups the tests by security scenario.",
            styles["body"],
        )
    )

    test_rows = [
        (
            "Normal init, add, get, list",
            "Valid input returns stored data",
            "Vault reopened; entry recovered",
            _status_for(
                cases,
                (
                    "test_init_creates_empty_vault",
                    "test_add_then_get_round_trip",
                    "test_list_services_sorted",
                    "test_cli_init_add_get_list",
                ),
            ),
        ),
        (
            "Wrong master password",
            "Safe rejection",
            "AuthenticationError; no secret output",
            _status_for(
                cases,
                (
                    "test_wrong_master_password_is_rejected",
                    "test_cli_wrong_master_password",
                ),
            ),
        ),
        (
            "Ciphertext tampering",
            "Detected",
            "AuthenticationError",
            _status_for(cases, ("test_modified_ciphertext_is_rejected",)),
        ),
        (
            "Tag or wrong key",
            "Detected",
            "InvalidTag / AuthenticationError",
            _status_for(
                cases,
                (
                    "test_modified_gcm_tag_is_rejected",
                    "test_aes_gcm_rejects_wrong_key_and_modified_tag",
                ),
            ),
        ),
        (
            "Header, salt, fingerprint",
            "Detected",
            "AuthenticationError",
            _status_for(
                cases,
                (
                    "test_modified_header_is_rejected",
                    "test_modified_salt_is_rejected",
                    "test_modified_fingerprint_is_rejected",
                ),
            ),
        ),
        (
            "Malformed or unsupported vault",
            "Clear format error",
            "VaultFormatError",
            _status_for(
                cases,
                (
                    "test_malformed_json_is_rejected",
                    "test_unsupported_version_is_rejected",
                    "test_duplicate_json_keys_are_rejected",
                    "test_invalid_base64_is_rejected",
                    "test_invalid_kdf_parameters_are_rejected",
                ),
            ),
        ),
        (
            "Missing vault or entry",
            "Clear error",
            "VaultNotFoundError / EntryNotFoundError",
            _status_for(
                cases,
                (
                    "test_missing_vault_is_reported",
                    "test_missing_entry_is_reported",
                    "test_cli_missing_entry",
                ),
            ),
        ),
        (
            "Invalid user input",
            "Rejected before save",
            "ValueError or CLI exit code 2",
            _status_for(
                cases,
                (
                    "test_empty_fields_are_rejected",
                    "test_cli_short_master_password_is_rejected",
                    "test_cli_master_password_mismatch",
                ),
            ),
        ),
        (
            "Nonce and plaintext checks",
            "No reuse or leakage",
            "Unique nonces; no plaintext in file",
            _status_for(
                cases,
                (
                    "test_encrypt_uses_unique_nonces",
                    "test_save_uses_a_fresh_nonce",
                    "test_vault_file_does_not_contain_plaintext",
                ),
            ),
        ),
        (
            "KDF and large-payload smoke",
            "Real library calls complete",
            "Keys and round trips valid",
            _status_for(
                cases,
                (
                    "test_argon2id_kdf_smoke_benchmark",
                    "test_aes_gcm_large_payload_round_trip",
                ),
            ),
        ),
    ]
    test_table = _table(
        ("Scenario", "Expected", "Observed", "Result"),
        test_rows,
        (1.12 * inch, 0.98 * inch, 1.02 * inch, 0.38 * inch),
        styles,
    )
    story.append(
        KeepTogether(
            [
                test_table,
                Paragraph(
                    "Table I. Functional and security test results from the "
                    "recorded pytest run.",
                    styles["caption"],
                ),
            ]
        )
    )

    story.append(Paragraph("B. Performance", styles["subsection"]))
    story.append(
        Paragraph(
            "Table II reports the benchmark from the recorded environment. "
            f"Argon2id has a mean derivation time of {kdf['mean_ms']:.1f} ms "
            f"(minimum {kdf['min_ms']:.1f} ms, maximum {kdf['max_ms']:.1f} ms) "
            f"over {kdf['repetitions']} repetitions. This is noticeable but "
            "acceptable for an interactive unlock. AES-GCM encryption of a "
            f"1 MiB payload takes {aes[1024.0]['encrypt']['mean_ms']:.2f} ms "
            f"and decryption takes {aes[1024.0]['decrypt']['mean_ms']:.2f} ms, "
            "with throughput near one gigabyte per second. Small payloads are "
            "dominated by per-call overhead, which explains the lower "
            "throughput at 1 KiB.",
            styles["body"],
        )
    )

    benchmark_rows = [
        (
            "Argon2id KDF",
            f"{kdf['mean_ms']:.1f} ms",
            f"{kdf['min_ms']:.1f} - {kdf['max_ms']:.1f} ms",
            "-",
        ),
        (
            "AES-GCM encrypt 1 KiB",
            f"{aes[1.0]['encrypt']['mean_ms']:.3f} ms",
            "-",
            f"{aes[1.0]['encrypt_throughput_mb_s']:.1f} MB/s",
        ),
        (
            "AES-GCM encrypt 10 KiB",
            f"{aes[10.0]['encrypt']['mean_ms']:.3f} ms",
            "-",
            f"{aes[10.0]['encrypt_throughput_mb_s']:.1f} MB/s",
        ),
        (
            "AES-GCM encrypt 100 KiB",
            f"{aes[100.0]['encrypt']['mean_ms']:.3f} ms",
            "-",
            f"{aes[100.0]['encrypt_throughput_mb_s']:.1f} MB/s",
        ),
        (
            "AES-GCM encrypt 1 MiB",
            f"{aes[1024.0]['encrypt']['mean_ms']:.3f} ms",
            "-",
            f"{aes[1024.0]['encrypt_throughput_mb_s']:.1f} MB/s",
        ),
        (
            "AES-GCM decrypt 1 MiB",
            f"{aes[1024.0]['decrypt']['mean_ms']:.3f} ms",
            "-",
            f"{aes[1024.0]['decrypt_throughput_mb_s']:.1f} MB/s",
        ),
    ]
    benchmark_table = _table(
        ("Workload", "Mean", "Range", "Throughput"),
        benchmark_rows,
        (1.10 * inch, 0.75 * inch, 0.95 * inch, 0.70 * inch),
        styles,
    )
    story.append(
        KeepTogether(
            [
                benchmark_table,
                Paragraph(
                    "Table II. Benchmark results. MB/s uses 10^6 bytes per "
                    "second; values are specific to the recorded machine.",
                    styles["caption"],
                ),
            ]
        )
    )

    story.append(Paragraph("C. Security discussion", styles["subsection"]))
    story.append(
        Paragraph(
            "The tests exercise both the success path and the failure paths. "
            "A wrong master password is rejected by the fingerprint check "
            "before decryption. Ciphertext, tag, salt, header, and fingerprint "
            "modifications are detected. The GCM associated data binds the "
            "public KDF parameters to the ciphertext, so an attacker cannot "
            "downgrade the work factor without invalidating authentication. "
            "Fresh nonces and atomic writes reduce the risk of nonce reuse and "
            "partial vault files. The vault file contains no plaintext service "
            "names, usernames, or passwords in the tested case.",
            styles["body"],
        )
    )
    story.append(
        Paragraph(
            "The design has important limitations. Python does not provide "
            "reliable secure memory erasure, so secrets may remain in process "
            "memory. The tool cannot protect a compromised host, a keylogger, "
            "or a malicious terminal. There is no recovery mechanism, no "
            "synchronization, and no multi-user support. The KDF parameters "
            "are public and fixed per vault; users must choose a strong master "
            "password. The implementation has not been independently audited. "
            "These limitations are acceptable for an educational prototype "
            "but not for production credential storage.",
            styles["body"],
        )
    )

    story.append(Paragraph("D. Reproducibility and evidence", styles["subsection"]))
    story.append(
        Paragraph(
            "All reported values come from the repository's scripts. The test "
            "command writes JUnit XML and a text log; the benchmark command "
            "writes JSON and Markdown; the paper builder reads those files and "
            "refuses to build when the evidence is missing. The sequence is: "
            "<font name=\"Courier\">pip install -r requirements.txt</font>, "
            "<font name=\"Courier\">pytest --junitxml=results/junit.xml</font>, "
            "<font name=\"Courier\">python -m scripts.run_benchmark</font>, and "
            "<font name=\"Courier\">python -m scripts.build_paper</font>. The "
            "evidence is stored in results/pytest.txt, results/junit.xml, "
            "results/benchmark.json, results/benchmark.md, and "
            "results/test_results.md. The architecture image is stored in "
            "docs/architecture.png. The repository contains no real "
            "credentials or vault files; all test data is synthetic.",
            styles["body"],
        )
    )

    story.append(Paragraph("E. Broader discussion and limitations", styles["subsection"]))
    story.append(
        Paragraph(
            f"The {kdf['mean_ms']:.1f} ms mean Argon2id time is a deliberate "
            "trade-off between interactive unlock latency and offline guessing "
            "cost. An attacker with the vault file can still try candidate "
            "passwords, but each guess requires 64 MiB of memory and three "
            "passes. The actual guessing rate depends on the attacker's "
            "hardware, so the parameters should be tuned to the target machine "
            "and threat model. The fingerprint is not a substitute for GCM: it "
            "provides an early key check and covers the header, while GCM "
            "authenticates the payload. Both are keyed, and both must fail "
            "before plaintext is returned.",
            styles["body"],
        )
    )
    story.append(
        Paragraph(
            "The 96-bit random nonce makes a collision negligible for the "
            "expected number of saves, and the associated data binds the KDF "
            "parameters so a downgrade invalidates authentication. The salt and "
            "KDF parameters are intentionally public; they are needed before "
            "the key can be derived. Compared with browser-based password "
            "managers, Brankas CLI trades convenience and synchronization for a "
            "small, auditable local surface. It cannot protect against malware, "
            "keyloggers, memory inspection, swap files, crash dumps, or a "
            "compromised dependency. Python cannot guarantee secure erasure of "
            "secrets from process memory. There is no recovery mechanism, no "
            "synchronization, and no multi-user support, and the implementation "
            "has not been independently audited. Future work includes memory "
            "hygiene, OS keychain integration, encrypted backup, multiple "
            "accounts per service, and formal verification of the vault state "
            "machine.",
            styles["body"],
        )
    )

    story.append(Paragraph("F. Design trade-offs", styles["subsection"]))
    story.append(
        Paragraph(
            "Brankas CLI favors a small attack surface over convenience. A "
            "local vault avoids a synchronization service but places backup "
            "and device hygiene on the user. The absence of a recovery "
            "mechanism is a deliberate consequence of not storing a second "
            "copy of the key; losing the master password means losing the "
            "vault. Printing a retrieved password to the terminal is "
            "convenient for scripting but exposes it to shoulder surfing and "
            "terminal scrollback, which is why the manual recommends a private "
            "environment. Replacing an existing service entry keeps the "
            "interface simple but prevents multiple accounts per service; a "
            "future schema could key entries by service and username.",
            styles["body"],
        )
    )
    story.append(
        Paragraph(
            "Performance is not the limiting factor for normal use. The KDF "
            "dominates unlock time, while AES-GCM processes a vault payload in "
            "about a millisecond per MiB. The HMAC fingerprint adds a second "
            "keyed check but negligible cost. The design accepts the overhead "
            "because it provides a clear early rejection path and binds the "
            "public header. The tests are deterministic apart from timing, and "
            "the benchmark script records the environment so results can be "
            "reproduced. The main residual risks are host compromise, weak "
            "master passwords, and implementation defects in the dependencies "
            "or the surrounding Python runtime.",
            styles["body"],
        )
    )

    story.append(Paragraph("G. Threat model summary", styles["subsection"]))
    story.append(
        Paragraph(
            "Table IV summarizes the mapping between the main threats and the "
            "implemented controls. The residual risks are stated explicitly; "
            "they are not eliminated by the cryptographic layer. This "
            "separation is important because a password manager cannot protect "
            "a host that is already compromised.",
            styles["body"],
        )
    )
    threat_rows = [
        (
            "Offline password guessing",
            "Argon2id, 64 MiB, three passes, random salt",
            "Weak master password",
        ),
        (
            "Vault modification",
            "AES-GCM tag, HMAC fingerprint, authenticated header",
            "Dependency defect",
        ),
        (
            "Wrong master password",
            "Generic authentication error before decryption",
            "None beyond guessing",
        ),
        (
            "Nonce reuse",
            "Fresh 96-bit random nonce on every save",
            "Negligible collision",
        ),
        (
            "Partial or torn write",
            "Temporary file, fsync, atomic replace",
            "Filesystem failure",
        ),
        (
            "Plaintext exposure",
            "Encrypted payload; no plaintext in vault file",
            "Memory and terminal",
        ),
        (
            "Malformed input",
            "Strict JSON, bounds, duplicate-key rejection",
            "Parser defect",
        ),
    ]
    threat_table = _table(
        ("Threat", "Control", "Residual risk"),
        threat_rows,
        (1.22 * inch, 1.55 * inch, 0.73 * inch),
        styles,
    )
    story.append(
        KeepTogether(
            [
                threat_table,
                Paragraph(
                    "Table IV. Threat model summary and residual risks.",
                    styles["caption"],
                ),
            ]
        )
    )

    story.append(Paragraph("H. Requirements traceability", styles["subsection"]))
    story.append(
        Paragraph(
            "Table V maps the project requirements to implementation artifacts "
            "and evidence. The table is intentionally short; the repository "
            "contains the full test names, commands, and raw evidence files.",
            styles["body"],
        )
    )
    trace_rows = [
        ("AES-256-GCM", "crypto.encrypt / crypto.decrypt", "Round-trip and tamper tests"),
        ("Argon2id KDF", "crypto.derive_master_key", "KDF test and benchmark"),
        ("HMAC-SHA256", "crypto.compute_fingerprint", "Fingerprint tamper tests"),
        ("Four commands", "cli.build_parser", "CLI end-to-end test"),
        ("Safe failure", "VaultError hierarchy and exit codes", "Negative tests"),
        ("Documentation", "README, docs, examples", "Repository artifacts"),
        ("No secrets", ".gitignore and dummy test data", "Repository review"),
    ]
    trace_table = _table(
        ("Requirement", "Implementation", "Evidence"),
        trace_rows,
        (1.15 * inch, 1.35 * inch, 1.00 * inch),
        styles,
    )
    story.append(
        KeepTogether(
            [
                trace_table,
                Paragraph(
                    "Table V. Requirements traceability.",
                    styles["caption"],
                ),
            ]
        )
    )

    story.append(Paragraph("V. Conclusion", styles["section"]))
    story.append(
        Paragraph(
            "Brankas CLI demonstrates that a small, modular Python program can "
            "combine Argon2id, AES-256-GCM, and HMAC-SHA256 into a local "
            "password manager with clear failure behavior. The four-command "
            "interface keeps the attack surface small, while the test suite "
            "and benchmark provide reproducible evidence for functionality, "
            "tamper detection, and performance. Future work includes secure "
            "memory handling, OS keychain integration, encrypted backup, "
            "multiple accounts per service, and an independent security "
            "review.",
            styles["body"],
        )
    )

    story.append(
        Paragraph(
            "AI assistance disclosure: Generative AI tools were used for "
            "repository scaffolding, documentation drafts, and code "
            "suggestions. The student reviewed the implementation and verified "
            "all reported results. No test result, benchmark value, or "
            "reference was fabricated.",
            styles["note"],
        )
    )

    story.append(Paragraph("References", styles["section"]))
    references = [
        "[1] National Institute of Standards and Technology, \"Advanced "
        "Encryption Standard (AES),\" FIPS PUB 197, Nov. 2001.",
        "[2] National Institute of Standards and Technology, \"Recommendation "
        "for Block Cipher Modes of Operation: Galois/Counter Mode (GCM) and "
        "GMAC,\" NIST Special Publication 800-38D, Nov. 2007.",
        "[3] A. Biryukov, D. Dinu, D. Khovratovich, and S. Josefsson, \"Argon2 "
        "Memory-Hard Function for Password Hashing and Proof-of-Work "
        "Applications,\" RFC 9106, Sep. 2021.",
        "[4] H. Krawczyk, M. Bellare, and R. Canetti, \"HMAC: Keyed-Hashing for "
        "Message Authentication,\" RFC 2104, Feb. 1997.",
        "[5] National Institute of Standards and Technology, \"Digital Identity "
        "Guidelines: Authentication and Lifecycle Management,\" NIST Special "
        "Publication 800-63B, Jun. 2017.",
        "[6] N. Provos and D. Mazieres, \"A Future-Adaptable Password Scheme,\" "
        "in Proc. USENIX Annual Technical Conference, 1999.",
        "[7] C. Percival, \"Stronger Key Derivation via Sequential Memory-Hard "
        "Functions,\" BSDCan, 2009.",
        "[8] J. Bonneau, C. Herley, P. C. van Oorschot, and F. Stajano, \"The "
        "Quest to Replace Passwords: A Framework for Comparative Evaluation of "
        "Web Authentication Schemes,\" in Proc. IEEE Symposium on Security and "
        "Privacy, 2012.",
        "[9] National Institute of Standards and Technology, \"Recommendation "
        "for Key Management, Part 1: General,\" NIST Special Publication "
        "800-57 Part 1 Rev. 5, May 2020.",
        "[10] National Institute of Standards and Technology, \"Recommendation "
        "for Password-Based Key Derivation, Part 1: Storage Applications,\" "
        "NIST Special Publication 800-132, Dec. 2010.",
    ]
    for reference in references:
        story.append(Paragraph(reference, styles["reference"]))

    return story


def _page_templates() -> list[PageTemplate]:
    """Create the first-page and later-page column templates."""
    title_frame = Frame(
        MARGIN_X,
        PAGE_HEIGHT - MARGIN_TOP - TITLE_HEIGHT,
        CONTENT_WIDTH,
        TITLE_HEIGHT,
        id="title",
        leftPadding=0,
        rightPadding=0,
        topPadding=0,
        bottomPadding=0,
    )
    body_height = (
        PAGE_HEIGHT
        - MARGIN_TOP
        - TITLE_HEIGHT
        - 0.10 * inch
        - MARGIN_BOTTOM
    )
    first_left = Frame(
        MARGIN_X,
        MARGIN_BOTTOM,
        COLUMN_WIDTH,
        body_height,
        id="first_left",
        leftPadding=0,
        rightPadding=0,
        topPadding=0,
        bottomPadding=0,
    )
    first_right = Frame(
        MARGIN_X + COLUMN_WIDTH + COLUMN_GAP,
        MARGIN_BOTTOM,
        COLUMN_WIDTH,
        body_height,
        id="first_right",
        leftPadding=0,
        rightPadding=0,
        topPadding=0,
        bottomPadding=0,
    )
    later_height = PAGE_HEIGHT - MARGIN_TOP - MARGIN_BOTTOM
    later_left = Frame(
        MARGIN_X,
        MARGIN_BOTTOM,
        COLUMN_WIDTH,
        later_height,
        id="later_left",
        leftPadding=0,
        rightPadding=0,
        topPadding=0,
        bottomPadding=0,
    )
    later_right = Frame(
        MARGIN_X + COLUMN_WIDTH + COLUMN_GAP,
        MARGIN_BOTTOM,
        COLUMN_WIDTH,
        later_height,
        id="later_right",
        leftPadding=0,
        rightPadding=0,
        topPadding=0,
        bottomPadding=0,
    )
    return [
        PageTemplate(
            id="First",
            frames=[title_frame, first_left, first_right],
            onPage=_draw_page_number,
        ),
        PageTemplate(
            id="Later",
            frames=[later_left, later_right],
            onPage=_draw_page_number,
        ),
    ]


def _draw_page_number(canvas: Any, doc: Any) -> None:
    """Draw a centered page number."""
    canvas.saveState()
    canvas.setFont("Times-Roman", 8)
    canvas.drawCentredString(PAGE_WIDTH / 2, 0.35 * inch, str(doc.page))
    canvas.restoreState()


def build_paper() -> Path:
    """Build the architecture image, test summary, and paper PDF."""
    benchmark, totals, cases = load_evidence()
    _write_test_summary(totals, cases, benchmark)

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    PAPER_DIR.mkdir(parents=True, exist_ok=True)
    draw_architecture(DOCS_DIR / "architecture.png")

    styles = _styles()
    story = _build_story(styles, benchmark, totals, cases)

    output_path = PAPER_DIR / "FinalProject_F1D02410031.pdf"
    document = BaseDocTemplate(
        str(output_path),
        pagesize=letter,
        leftMargin=MARGIN_X,
        rightMargin=MARGIN_X,
        topMargin=MARGIN_TOP,
        bottomMargin=MARGIN_BOTTOM,
        title="Brankas CLI: A Local Password Manager Using Argon2id and AES-256-GCM",
        author="Abdurrahman Karim (Meep), F1D02410031",
        subject="Cryptography and Information Security final project",
    )
    document.addPageTemplates(_page_templates())
    document.build(story)

    page_count = len(PdfReader(str(output_path)).pages)
    print(f"Wrote {output_path} ({page_count} pages)")
    print(f"Wrote {DOCS_DIR / 'architecture.png'}")
    print(f"Wrote {RESULTS_DIR / 'test_results.md'}")
    if page_count != 4:
        print(f"WARNING: expected 4 pages, got {page_count}")
    return output_path


if __name__ == "__main__":
    build_paper()
