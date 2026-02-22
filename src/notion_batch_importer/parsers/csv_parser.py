from __future__ import annotations

import csv
from pathlib import Path

from notion_batch_importer.parsers.notion_blocks import paragraph_block, table_block
from notion_batch_importer.parsers.types import BlockPayload, ContinuationPlan

MAX_ROWS_PER_TABLE = 90


def read_csv_rows(path: Path) -> tuple[list[list[str]], str]:
    encodings = ("utf-8-sig", "utf-8", "cp1252", "latin-1")
    for encoding in encodings:
        try:
            with path.open("r", encoding=encoding, newline="") as handle:
                reader = csv.reader(handle)
                rows = [[cell.strip() for cell in row] for row in reader]
                return rows, encoding
        except UnicodeDecodeError:
            continue
    raise UnicodeDecodeError("csv", b"", 0, 1, f"Could not decode CSV file: {path.name}")


def csv_rows_to_table_blocks(
    rows: list[list[str]],
    max_rows_per_table: int = MAX_ROWS_PER_TABLE,
) -> tuple[list[BlockPayload], list[ContinuationPlan], list[str]]:
    warnings: list[str] = []
    primary_blocks: list[BlockPayload] = []
    continuation_pages: list[ContinuationPlan] = []

    if not rows:
        primary_blocks.append(paragraph_block("Empty CSV file."))
        warnings.append("CSV file is empty.")
        return primary_blocks, continuation_pages, warnings

    header = rows[0]
    data_rows = rows[1:]
    has_column_header = True

    max_rows_per_table = max(2, max_rows_per_table)
    rows_per_chunk = max_rows_per_table - 1

    if not data_rows:
        primary_blocks.append(table_block([header], has_column_header=has_column_header))
        return primary_blocks, continuation_pages, warnings

    data_chunks: list[list[list[str]]] = [
        data_rows[i : i + rows_per_chunk] for i in range(0, len(data_rows), rows_per_chunk)
    ]
    tables = [[header] + chunk for chunk in data_chunks]

    primary_blocks.append(table_block(tables[0], has_column_header=has_column_header))

    if len(tables) > 1:
        primary_blocks.append(
            paragraph_block(
                f"CSV content continues in {len(tables) - 1} additional continuation page(s)."
            )
        )

    for index, table_rows in enumerate(tables[1:], start=2):
        row_count = len(table_rows) - 1
        continuation_pages.append(
            ContinuationPlan(
                title_suffix=f"(Part {index})",
                summary=f"CSV continuation part {index}: {row_count} data row(s).",
                blocks=[table_block(table_rows, has_column_header=has_column_header)],
            )
        )

    return primary_blocks, continuation_pages, warnings

