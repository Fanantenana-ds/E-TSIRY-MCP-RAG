"""Extraction locale des documents avec conservation des repères de source."""

import csv
from io import BytesIO, StringIO
from pathlib import Path
import re
from zipfile import ZipFile

MAX_UPLOAD_BYTES = 10_000_000
MAX_EXPANDED_BYTES = 64_000_000
MAX_TEXT_LENGTH = 750_000
MAX_CELLS = 100_000
ROWS_PER_SECTION = 25
OFFICE_ARCHIVES = {".docx", ".pptx", ".xlsx"}


class DocumentImportError(ValueError):
    """Erreur présentable lors de l’import d’un document."""


def decode_text(content: bytes, *, csv_encoding: bool = False) -> str:
    try:
        encoding = "utf-16" if csv_encoding and content.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
        text = content.decode(encoding)
    except UnicodeDecodeError:
        if not csv_encoding:
            raise DocumentImportError("Enregistrez le fichier en UTF-8 avant de l’importer.") from None
        text = content.decode("cp1252")
    if "\x00" in text:
        raise DocumentImportError("Le fichier contient du contenu non textuel.")
    return text.strip()


def markdown_sections(content: bytes, title: str):
    raw = decode_text(content)
    match = re.match(r"#[ \t]+([^\n]+)(?:\n|$)", raw)
    if match:
        title = match[1].strip()
        raw = raw[match.end():]
    introduction, *subsections = re.split(r"(?m)^##[ \t]+", raw)
    sections = [("Introduction" if subsections else "Contenu", introduction)]
    for subsection in subsections:
        heading, _, body = subsection.partition("\n")
        sections.append((heading.strip(), body))
    return title, sections


def pdf_sections(content: bytes):
    import pymupdf

    with pymupdf.open(stream=content, filetype="pdf") as pdf:
        if pdf.needs_pass:
            raise DocumentImportError("Déverrouillez le PDF avant de l’importer.")
        if len(pdf) > 300:
            raise DocumentImportError("Le PDF dépasse la limite de 300 pages.")
        for number, page in enumerate(pdf, 1):
            yield f"Page {number}", page.get_text(sort=True)


def word_sections(content: bytes):
    from docx import Document
    from docx.text.paragraph import Paragraph

    document = Document(BytesIO(content))
    heading = "Contenu"
    paragraphs = []
    for block in document.iter_inner_content():
        if isinstance(block, Paragraph):
            text = block.text.strip()
            if text and block.style and block.style.name.lower().startswith(("heading", "titre")):
                yield heading, "\n".join(paragraphs)
                heading, paragraphs = text, []
            elif text:
                paragraphs.append(text)
        else:
            paragraphs.extend(" | ".join(cell.text for cell in row.cells) for row in block.rows)
    yield heading, "\n".join(paragraphs)


def slide_text(shapes):
    for shape in shapes:
        if hasattr(shape, "shapes"):
            yield from slide_text(shape.shapes)
        if shape.has_text_frame:
            yield shape.text
        if shape.has_table:
            yield from (" | ".join(cell.text for cell in row.cells) for row in shape.table.rows)


def presentation_sections(content: bytes):
    from pptx import Presentation

    presentation = Presentation(BytesIO(content))
    if len(presentation.slides) > 300:
        raise DocumentImportError("La présentation dépasse la limite de 300 diapositives.")
    for number, slide in enumerate(presentation.slides, 1):
        heading = f"Diapositive {number}"
        if slide.shapes.title is not None and slide.shapes.title.text.strip():
            heading += f" — {slide.shapes.title.text.strip()}"
        yield heading, "\n".join(slide_text(slide.shapes))


def tabular_sections(label, rows, counter):
    group = []
    for number, row in enumerate(rows, 1):
        counter[0] += len(row)
        if counter[0] > MAX_CELLS:
            raise DocumentImportError("Le tableau dépasse la limite de 100 000 cellules.")
        cells = [" ".join(str(cell).split()) if cell is not None else "" for cell in row]
        while cells and not cells[-1]:
            cells.pop()
        if any(cells):
            group.append((number, f"Ligne {number} : " + " | ".join(cells)))
        if len(group) == ROWS_PER_SECTION:
            yield format_rows(label, group)
            group = []
    if group:
        yield format_rows(label, group)


def format_rows(label, rows):
    return f"{label} · lignes {rows[0][0]} à {rows[-1][0]}", "\n".join(text for _, text in rows)


def xlsx_sections(content: bytes):
    from openpyxl import load_workbook

    workbook = load_workbook(BytesIO(content), read_only=True, data_only=True, keep_links=False)
    counter = [0]
    try:
        for sheet in workbook.worksheets:
            if sheet.sheet_state == "visible":
                if (sheet.max_column or 0) > MAX_CELLS:
                    raise DocumentImportError("La feuille dépasse la limite de 100 000 cellules.")
                yield from tabular_sections(f"Feuille « {sheet.title} »", sheet.iter_rows(values_only=True), counter)
    finally:
        workbook.close()


def xls_sections(content: bytes):
    import xlrd

    workbook = xlrd.open_workbook(file_contents=content, on_demand=True)
    counter = [0]
    try:
        for index in range(workbook.nsheets):
            sheet = workbook.sheet_by_index(index)
            if sheet.visibility == 0:
                rows = (sheet.row_values(row) for row in range(sheet.nrows))
                yield from tabular_sections(f"Feuille « {sheet.name} »", rows, counter)
            workbook.unload_sheet(index)
    finally:
        workbook.release_resources()


def csv_sections(content: bytes):
    raw = decode_text(content, csv_encoding=True)
    try:
        dialect = csv.Sniffer().sniff(raw[:8192], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    yield from tabular_sections("CSV", csv.reader(StringIO(raw), dialect, strict=True), [0])


PARSERS = {
    ".pdf": pdf_sections, ".docx": word_sections, ".pptx": presentation_sections,
    ".xlsx": xlsx_sections, ".xls": xls_sections, ".csv": csv_sections,
}
SUPPORTED_FORMATS = {".md", ".txt", *PARSERS}


def extract_document(filename: str, content: bytes) -> tuple[str, list[tuple[str, str]]]:
    suffix = Path(filename).suffix.lower()
    title = Path(filename).stem
    try:
        if suffix in OFFICE_ARCHIVES:
            with ZipFile(BytesIO(content)) as archive:
                if sum(entry.file_size for entry in archive.infolist()) > MAX_EXPANDED_BYTES:
                    raise DocumentImportError("Le document Office dépasse la limite de 64 Mo après décompression.")
        if suffix == ".md":
            title, sections = markdown_sections(content, title)
        elif suffix == ".txt":
            sections = [("Contenu", decode_text(content))]
        else:
            sections = PARSERS[suffix](content)

        extracted = []
        total = 0
        for heading, body in sections:
            body = body.strip()
            total += len(body)
            if total > MAX_TEXT_LENGTH:
                raise DocumentImportError("Le document contient trop de texte. Importez-le en plusieurs parties.")
            if body:
                extracted.append((heading, body))
    except (DocumentImportError, ImportError):
        raise
    except Exception as error:
        raise DocumentImportError("Impossible de lire ce fichier. Vérifiez son format et son intégrité.") from error
    if not extracted:
        hint = " Les PDF scannés nécessitent une extraction OCR préalable." if suffix == ".pdf" else ""
        raise DocumentImportError("Aucun texte lisible à indexer." + hint)
    return title, extracted
