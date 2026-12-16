"""Build an editable DOCX copy of the four-page conference paper.

Usage:
    python -m scripts.build_paper_docx

The DOCX is generated from the same evidence and the same content as the PDF:
the script imports ``scripts.build_paper``, loads ``results/junit.xml`` and
``results/benchmark.json``, and walks the exact flowables that the PDF builder
uses, so both documents always contain identical text, tables, and the
architecture figure. The PDF remains the page-checked deliverable; the DOCX is
an editable mirror for review and submission forms that request a word
processor file.

Raises:
    FileNotFoundError: If the JUnit or benchmark evidence is missing, because
        the paper may not report numbers that were never measured.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

from docx import Document
from docx.document import Document as DocumentType
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (
    FrameBreak,
    Image,
    KeepTogether,
    NextPageTemplate,
    Paragraph,
    Table,
)

from scripts.build_paper import (
    COLUMN_GAP,
    DOCS_DIR,
    MARGIN_BOTTOM,
    MARGIN_TOP,
    MARGIN_X,
    PAPER_DIR,
    _build_story,
    _styles,
    draw_architecture,
    load_evidence,
)

OUTPUT_PATH = PAPER_DIR / "FinalProject_F1D02410031.docx"

FONT_FAMILY = "Times New Roman"
COLUMN_COUNT = 2
BORDER_COLOR = "8C99AA"
HEADER_FILL = "E8EEF7"
CELL_PADDING_TWIPS = 45
FRAME_BREAK_TYPE = type(FrameBreak)

# Word sets type on a coarser grid than ReportLab, so the DOCX styles are
# scaled slightly to land on four pages when rendered by Microsoft Word. The
# scale applies to every copied style uniformly, keeping headings, body text,
# captions, and tables in proportion. Measured with Microsoft Word on the
# recorded machine; the PDF remains the page-count-checked deliverable.
DOCX_SCALE = 1.10

ALIGNMENTS = {
    TA_LEFT: WD_ALIGN_PARAGRAPH.LEFT,
    TA_CENTER: WD_ALIGN_PARAGRAPH.CENTER,
    TA_JUSTIFY: WD_ALIGN_PARAGRAPH.JUSTIFY,
}


def _style_color(style: ParagraphStyle) -> RGBColor | None:
    """Return the DOCX colour for a ReportLab style, or ``None`` for black."""
    color = getattr(style, "textColor", None)
    if color is None:
        return None
    try:
        red, green, blue = (round(channel * 255) for channel in color.rgb())
    except (AttributeError, TypeError):
        return None
    if (red, green, blue) == (0, 0, 0):
        return None
    return RGBColor(red, green, blue)


def _apply_style(
    paragraph: Any, style: ParagraphStyle, text: str | None = None
) -> None:
    """Copy the ReportLab paragraph style and text onto a DOCX paragraph.

    Args:
        paragraph: The DOCX paragraph to format.
        style: The ReportLab style that defines size, leading, and indents.
        text: Text to write, usually ``Paragraph.getPlainText()``. When omitted
            the paragraph's existing text is restyled in place.
    """
    fmt = paragraph.paragraph_format
    fmt.space_before = Pt((style.spaceBefore or 0) * DOCX_SCALE)
    fmt.space_after = Pt((style.spaceAfter or 0) * DOCX_SCALE)
    if style.leading:
        fmt.line_spacing = Pt(style.leading * DOCX_SCALE)
    fmt.alignment = ALIGNMENTS.get(style.alignment, WD_ALIGN_PARAGRAPH.LEFT)
    if style.leftIndent:
        fmt.left_indent = Pt(style.leftIndent * DOCX_SCALE)
    if style.firstLineIndent:
        fmt.first_line_indent = Pt(style.firstLineIndent * DOCX_SCALE)
    fmt.widow_control = True

    color = _style_color(style)
    for offset, line in enumerate((paragraph.text if text is None else text).split("\n")):
        if offset:
            paragraph.add_run().add_break()
        run = paragraph.add_run(line)
        run.font.name = FONT_FAMILY
        run.font.size = Pt(style.fontSize * DOCX_SCALE)
        run.bold = "Bold" in style.fontName
        run.italic = "Italic" in style.fontName
        if color is not None:
            run.font.color.rgb = color


def _add_text(document: DocumentType, text: str, style: ParagraphStyle) -> Any:
    """Append one styled paragraph built from ReportLab paragraph text."""
    paragraph = document.add_paragraph()
    _apply_style(paragraph, style, text)
    return paragraph


def _set_cell_background(cell: Any, fill: str) -> None:
    """Fill one table cell with a solid colour."""
    properties = cell._tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:val"), "clear")
    shading.set(qn("w:color"), "auto")
    shading.set(qn("w:fill"), fill)
    properties.append(shading)


def _set_table_borders(table: Any) -> None:
    """Draw thin grey borders around every table cell."""
    properties = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        border = OxmlElement(f"w:{edge}")
        border.set(qn("w:val"), "single")
        border.set(qn("w:sz"), "4")
        border.set(qn("w:space"), "0")
        border.set(qn("w:color"), BORDER_COLOR)
        borders.append(border)
    properties.insert_element_before(
        borders,
        "w:shd",
        "w:tblLayout",
        "w:tblCellMar",
        "w:tblLook",
        "w:tblCaption",
        "w:tblDescription",
    )

    margins = OxmlElement("w:tblCellMar")
    for edge in ("top", "left", "bottom", "right"):
        margin = OxmlElement(f"w:{edge}")
        margin.set(
            qn("w:w"), str(CELL_PADDING_TWIPS if edge in {"left", "right"} else 18)
        )
        margin.set(qn("w:type"), "dxa")
        margins.append(margin)
    properties.insert_element_before(
        margins, "w:tblLook", "w:tblCaption", "w:tblDescription"
    )


def _mark_header_row(row: Any) -> None:
    """Repeat a table header row and stop rows from splitting across pages."""
    properties = row._tr.get_or_add_trPr()

    cant_split = OxmlElement("w:cantSplit")
    properties.insert_element_before(
        cant_split,
        "w:trHeight",
        "w:tblHeader",
        "w:tblCellSpacing",
        "w:jc",
        "w:hidden",
    )

    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    properties.insert_element_before(
        header, "w:tblCellSpacing", "w:jc", "w:hidden"
    )


def _add_table(
    document: DocumentType,
    table: Table,
    styles: dict[str, ParagraphStyle],
) -> Any:
    """Append a DOCX table that mirrors one ReportLab paper table."""
    rows = table._cellvalues
    column_count = len(rows[0])
    widths = list(getattr(table, "_argW", []) or [])
    if len(widths) != column_count:
        widths = [table._width / column_count] * column_count

    docx_table = document.add_table(rows=len(rows), cols=column_count)
    docx_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    docx_table.autofit = False
    _set_table_borders(docx_table)

    for column, width in enumerate(widths):
        docx_table.columns[column].width = Inches(width / 72)

    for row_index, row in enumerate(rows):
        docx_row = docx_table.rows[row_index]
        if row_index == 0:
            _mark_header_row(docx_row)
        for column_index, cell_value in enumerate(row):
            text = (
                cell_value.getPlainText()
                if isinstance(cell_value, Paragraph)
                else str(cell_value)
            )
            cell = docx_row.cells[column_index]
            cell.width = Inches(widths[column_index] / 72)
            if row_index == 0:
                _set_cell_background(cell, HEADER_FILL)
            paragraph = cell.paragraphs[0]
            style = styles["table_header" if row_index == 0 else "table_cell"]
            _apply_style(paragraph, style, text)
            paragraph.paragraph_format.space_after = Pt(0)
    return docx_table


def _add_picture(document: DocumentType, picture: Image) -> Any:
    """Append the architecture figure at its printed column width."""
    shape = document.add_picture(
        str(picture.filename), width=Inches(picture.drawWidth / 72)
    )
    document.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    document.paragraphs[-1].paragraph_format.space_before = Pt(3)
    document.paragraphs[-1].paragraph_format.space_after = Pt(0)
    return shape


def _set_two_columns(section: Any) -> None:
    """Switch one DOCX section to the paper's two-column layout."""
    properties = section._sectPr
    columns = properties.find(qn("w:cols"))
    if columns is None:
        columns = OxmlElement("w:cols")
        properties.append(columns)
    columns.set(qn("w:num"), str(COLUMN_COUNT))
    columns.set(qn("w:space"), str(int(COLUMN_GAP * 20)))
    columns.set(qn("w:equalWidth"), "true")


def _add_page_number(document: DocumentType) -> None:
    """Place a centred page number in the footer."""
    footer = document.sections[0].footer
    paragraph = footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    run.font.name = FONT_FAMILY
    run.font.size = Pt(9)
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = "PAGE"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(instruction)
    run._r.append(end)


def _flatten(items: Iterable[Any]) -> list[Any]:
    """Expand ``KeepTogether`` groups into their ordered children."""
    flat: list[Any] = []
    for item in items:
        if isinstance(item, KeepTogether):
            flat.extend(_flatten(item._content))
        else:
            flat.append(item)
    return flat


def _configure_document(styles: dict[str, ParagraphStyle]) -> DocumentType:
    """Create a letter-size document whose defaults match the PDF."""
    document = Document()
    section = document.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.left_margin = Inches(MARGIN_X / 72)
    section.right_margin = Inches(MARGIN_X / 72)
    section.top_margin = Inches(MARGIN_TOP / 72)
    section.bottom_margin = Inches(MARGIN_BOTTOM / 72)
    section.header_distance = Inches(0.3)
    section.footer_distance = Inches(0.3)

    body = styles["body"]
    normal = document.styles["Normal"]
    normal.font.name = FONT_FAMILY
    normal.font.size = Pt(body.fontSize * DOCX_SCALE)
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(0)
    normal.paragraph_format.line_spacing = Pt(body.leading * DOCX_SCALE)

    document.core_properties.title = (
        "Brankas CLI: A Local Password Manager Using Argon2id and AES-256-GCM"
    )
    document.core_properties.author = "Abdurrahman Karim (Meep), F1D02410031"
    document.core_properties.subject = (
        "Cryptography and Information Security final project, University of Mataram"
    )
    document.core_properties.keywords = (
        "password manager; authenticated encryption; Argon2id; AES-GCM; key derivation"
    )
    document.core_properties.comments = (
        "Editable DOCX mirror of paper/FinalProject_F1D02410031.pdf, generated "
        "from results/junit.xml and results/benchmark.json."
    )
    return document


def build_paper_docx() -> Path:
    """Write the DOCX paper and return its path.

    The function reuses the PDF builder's flowables, so the DOCX text and tables
    cannot drift from the recorded evidence.

    Returns:
        The path of the generated ``paper/FinalProject_F1D02410031.docx``.

    Raises:
        FileNotFoundError: If the JUnit or benchmark evidence is missing.
    """
    benchmark, totals, cases = load_evidence()
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    PAPER_DIR.mkdir(parents=True, exist_ok=True)
    draw_architecture(DOCS_DIR / "architecture.png")

    styles = _styles()
    story = _flatten(_build_story(styles, benchmark, totals, cases))
    document = _configure_document(styles)

    columns_started = False
    table_count = 0
    picture_count = 0
    for item in story:
        if isinstance(item, FRAME_BREAK_TYPE):
            section = document.add_section(WD_SECTION.CONTINUOUS)
            _set_two_columns(section)
            columns_started = True
        elif isinstance(item, NextPageTemplate):
            continue
        elif isinstance(item, Paragraph):
            paragraph = _add_text(document, item.getPlainText(), item.style)
            if item.style.name in {"Section", "Subsection"}:
                paragraph.paragraph_format.keep_with_next = True
            elif item.style.name == "Caption":
                paragraph.paragraph_format.keep_with_next = False
        elif isinstance(item, Table):
            _add_table(document, item, styles)
            table_count += 1
        elif isinstance(item, Image):
            _add_picture(document, item)
            picture_count += 1
        else:  # pragma: no cover - defensive guard for future flowables
            raise TypeError(f"Unsupported paper flowable: {type(item).__name__}")

    if not columns_started:
        raise RuntimeError("The paper story did not switch to two columns")

    _add_page_number(document)
    document.save(str(OUTPUT_PATH))

    print(f"Wrote {OUTPUT_PATH}")
    print(
        f"{len(document.paragraphs)} paragraphs, {table_count} tables, "
        f"{picture_count} figure(s), {COLUMN_COUNT}-column body"
    )
    return OUTPUT_PATH


if __name__ == "__main__":
    build_paper_docx()
