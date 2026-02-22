from __future__ import annotations

from typing import Literal

from notion_batch_importer.parsers.types import BlockPayload

MAX_RICH_TEXT_CHARS = 2000


def rich_text_objects(text: str) -> list[dict]:
    clean = text.replace("\r\n", "\n")
    if not clean:
        return [{"type": "text", "text": {"content": ""}}]

    chunks = [clean[i : i + MAX_RICH_TEXT_CHARS] for i in range(0, len(clean), MAX_RICH_TEXT_CHARS)]
    return [{"type": "text", "text": {"content": chunk}} for chunk in chunks]


def paragraph_block(text: str) -> BlockPayload:
    return {"type": "paragraph", "paragraph": {"rich_text": rich_text_objects(text)}}


def heading_block(level: int, text: str) -> BlockPayload:
    mapped_level = max(1, min(level, 3))
    block_type = f"heading_{mapped_level}"
    return {"type": block_type, block_type: {"rich_text": rich_text_objects(text)}}


def list_item_block(kind: Literal["bulleted", "numbered"], text: str) -> BlockPayload:
    block_type = f"{kind}_list_item"
    return {"type": block_type, block_type: {"rich_text": rich_text_objects(text)}}


def quote_block(text: str) -> BlockPayload:
    return {"type": "quote", "quote": {"rich_text": rich_text_objects(text)}}


def code_block(text: str, language: str = "plain text") -> BlockPayload:
    return {
        "type": "code",
        "code": {
            "language": language,
            "rich_text": rich_text_objects(text),
        },
    }


def table_row_block(cells: list[str]) -> BlockPayload:
    return {
        "type": "table_row",
        "table_row": {
            "cells": [rich_text_objects(cell) for cell in cells],
        },
    }


def table_block(rows: list[list[str]], has_column_header: bool = True) -> BlockPayload:
    if not rows:
        rows = [[""]]
    width = max(len(row) for row in rows)
    normalized_rows = [row + [""] * (width - len(row)) for row in rows]

    return {
        "type": "table",
        "table": {
            "table_width": width,
            "has_column_header": has_column_header,
            "has_row_header": False,
            "children": [table_row_block(row) for row in normalized_rows],
        },
    }

