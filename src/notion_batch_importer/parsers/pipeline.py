from __future__ import annotations

from pathlib import Path

from notion_batch_importer.parsers.csv_parser import csv_rows_to_table_blocks, read_csv_rows
from notion_batch_importer.parsers.fountain_parser import fountain_to_blocks
from notion_batch_importer.parsers.markdown_parser import markdown_to_blocks
from notion_batch_importer.parsers.office_parser import extract_doc_text_best_effort, extract_docx_text
from notion_batch_importer.parsers.text_parser import read_text_file
from notion_batch_importer.parsers.types import ConversionPlan

MARKDOWN_EXTENSIONS = {".md", ".markdown", ".txt"}


def plan_file_conversion(path: Path) -> ConversionPlan:
    extension = path.suffix.lower()

    try:
        if extension in MARKDOWN_EXTENSIONS:
            return _plan_markdown_like_file(path)
        if extension == ".fountain":
            return _plan_fountain_file(path)
        if extension == ".csv":
            return _plan_csv_file(path)
        if extension == ".docx":
            return _plan_docx_file(path)
        if extension == ".doc":
            return _plan_doc_file(path)
        return _plan_unknown_file(path)
    except Exception as exc:  # noqa: BLE001
        return ConversionPlan(
            path=path,
            mode="attachment",
            planned_action="Attach file to child page",
            summary="Parser error, falling back to attachment.",
            errors=[str(exc)],
        )


def _plan_markdown_like_file(path: Path) -> ConversionPlan:
    text, encoding = read_text_file(path)
    blocks, warnings = markdown_to_blocks(text)
    return ConversionPlan(
        path=path,
        mode="blocks",
        planned_action="Convert to Notion blocks",
        summary=f"Markdown-like text converted to {len(blocks)} block(s) using {encoding}.",
        blocks=blocks,
        warnings=warnings,
    )


def _plan_fountain_file(path: Path) -> ConversionPlan:
    text, encoding = read_text_file(path)
    blocks, warnings = fountain_to_blocks(text)
    warnings.append(f"Fountain converted to markdown-style blocks using {encoding}.")
    return ConversionPlan(
        path=path,
        mode="blocks",
        planned_action="Convert Fountain to Markdown blocks",
        summary=f"Fountain converted to {len(blocks)} block(s).",
        blocks=blocks,
        warnings=warnings,
    )


def _plan_csv_file(path: Path) -> ConversionPlan:
    rows, encoding = read_csv_rows(path)
    blocks, continuation_pages, warnings = csv_rows_to_table_blocks(rows)
    mode_summary = (
        f"CSV parsed to {len(blocks)} primary block(s)"
        f" with {len(continuation_pages)} continuation page(s)."
    )
    return ConversionPlan(
        path=path,
        mode="blocks",
        planned_action=(
            "Convert CSV to Notion table blocks"
            if not continuation_pages
            else f"Convert CSV and split across {len(continuation_pages) + 1} page(s)"
        ),
        summary=f"{mode_summary} Encoding: {encoding}.",
        blocks=blocks,
        continuation_pages=continuation_pages,
        warnings=warnings,
    )


def _plan_docx_file(path: Path) -> ConversionPlan:
    text, warnings = extract_docx_text(path)
    if not text.strip():
        return ConversionPlan(
            path=path,
            mode="attachment",
            planned_action="Attach DOCX file to child page",
            summary="DOCX had no readable text content for conversion.",
            warnings=warnings,
        )

    blocks, markdown_warnings = markdown_to_blocks(text)
    return ConversionPlan(
        path=path,
        mode="blocks",
        planned_action="Extract DOCX text and convert to blocks",
        summary=f"DOCX text extracted and converted to {len(blocks)} block(s).",
        blocks=blocks,
        warnings=[*warnings, *markdown_warnings],
    )


def _plan_doc_file(path: Path) -> ConversionPlan:
    text, warnings = extract_doc_text_best_effort(path)
    if not text:
        return ConversionPlan(
            path=path,
            mode="attachment",
            planned_action="Attach DOC file to child page",
            summary="Legacy DOC could not be read as text. Attachment fallback selected.",
            warnings=warnings,
        )

    blocks, markdown_warnings = markdown_to_blocks(text)
    return ConversionPlan(
        path=path,
        mode="blocks",
        planned_action="Best-effort DOC text extraction and conversion",
        summary=f"Legacy DOC extracted to text and converted to {len(blocks)} block(s).",
        blocks=blocks,
        warnings=[*warnings, *markdown_warnings],
    )


def _plan_unknown_file(path: Path) -> ConversionPlan:
    try:
        text, encoding = read_text_file(path)
    except UnicodeDecodeError:
        return ConversionPlan(
            path=path,
            mode="attachment",
            planned_action="Attach unsupported/binary file",
            summary="Unsupported extension is not text-decodable. Attachment fallback selected.",
            warnings=["Unsupported extension treated as binary attachment."],
        )

    blocks, warnings = markdown_to_blocks(text)
    warnings.append(f"Unsupported extension treated as markdown-like text ({encoding}).")
    return ConversionPlan(
        path=path,
        mode="blocks",
        planned_action="Unsupported extension decoded as text and converted to blocks",
        summary=f"Unsupported extension decoded as text and converted to {len(blocks)} block(s).",
        blocks=blocks,
        warnings=warnings,
    )

