from __future__ import annotations

from pathlib import Path

from docx import Document

from notion_batch_importer.parsers.text_parser import read_text_file


def extract_docx_text(path: Path) -> tuple[str, list[str]]:
    warnings: list[str] = []
    doc = Document(path)

    lines: list[str] = []
    for paragraph in doc.paragraphs:
        text = paragraph.text.strip()
        if text:
            lines.append(text)

    for table in doc.tables:
        for row in table.rows:
            cell_texts = [cell.text.strip().replace("\n", " ") for cell in row.cells]
            lines.append(" | ".join(cell_texts))

    if not lines:
        warnings.append("DOCX contains no visible text content.")
        return "", warnings

    return "\n\n".join(lines), warnings


def extract_doc_text_best_effort(path: Path) -> tuple[str | None, list[str]]:
    warnings: list[str] = []
    try:
        text, encoding = read_text_file(path)
    except UnicodeDecodeError:
        warnings.append("Legacy .doc extraction failed; binary attachment fallback recommended.")
        return None, warnings

    warnings.append(f"Legacy .doc parsed as plain text using {encoding}. Formatting may be lost.")
    return text, warnings

