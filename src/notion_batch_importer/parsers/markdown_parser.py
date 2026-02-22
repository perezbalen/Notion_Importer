from __future__ import annotations

import re

from notion_batch_importer.parsers.notion_blocks import (
    code_block,
    heading_block,
    list_item_block,
    paragraph_block,
    quote_block,
)
from notion_batch_importer.parsers.types import BlockPayload

HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})\s+(.*)$")
BULLET_RE = re.compile(r"^\s*[-*+]\s+(.*)$")
NUMBERED_RE = re.compile(r"^\s*\d+[.)]\s+(.*)$")
QUOTE_RE = re.compile(r"^\s*>\s?(.*)$")
CODE_FENCE_RE = re.compile(r"^\s*```(.*)$")


def markdown_to_blocks(markdown_text: str) -> tuple[list[BlockPayload], list[str]]:
    lines = markdown_text.replace("\r\n", "\n").split("\n")
    blocks: list[BlockPayload] = []
    warnings: list[str] = []

    paragraph_lines: list[str] = []
    code_lines: list[str] = []
    code_language = "plain text"
    in_code_block = False

    def flush_paragraph() -> None:
        if paragraph_lines:
            blocks.append(paragraph_block("\n".join(paragraph_lines).strip()))
            paragraph_lines.clear()

    for line in lines:
        code_match = CODE_FENCE_RE.match(line)
        if in_code_block:
            if code_match:
                blocks.append(code_block("\n".join(code_lines), language=code_language))
                code_lines.clear()
                code_language = "plain text"
                in_code_block = False
            else:
                code_lines.append(line)
            continue

        if code_match:
            flush_paragraph()
            in_code_block = True
            candidate_language = code_match.group(1).strip()
            code_language = candidate_language or "plain text"
            continue

        if not line.strip():
            flush_paragraph()
            continue

        heading_match = HEADING_RE.match(line)
        if heading_match:
            flush_paragraph()
            level = min(3, len(heading_match.group(1)))
            text = heading_match.group(2).strip()
            blocks.append(heading_block(level, text))
            continue

        bullet_match = BULLET_RE.match(line)
        if bullet_match:
            flush_paragraph()
            blocks.append(list_item_block("bulleted", bullet_match.group(1).strip()))
            continue

        numbered_match = NUMBERED_RE.match(line)
        if numbered_match:
            flush_paragraph()
            blocks.append(list_item_block("numbered", numbered_match.group(1).strip()))
            continue

        quote_match = QUOTE_RE.match(line)
        if quote_match:
            flush_paragraph()
            blocks.append(quote_block(quote_match.group(1).strip()))
            continue

        paragraph_lines.append(line)

    flush_paragraph()

    if in_code_block:
        blocks.append(code_block("\n".join(code_lines), language=code_language))
        warnings.append("Markdown contained an unclosed code fence. It was closed automatically.")

    if not blocks:
        blocks.append(paragraph_block(""))
    return blocks, warnings

