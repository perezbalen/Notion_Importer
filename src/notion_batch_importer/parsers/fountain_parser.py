from __future__ import annotations

import re

from notion_batch_importer.parsers.markdown_parser import markdown_to_blocks
from notion_batch_importer.parsers.types import BlockPayload

SCENE_HEADING_RE = re.compile(r"^\s*(INT|EXT|EST|INT/EXT|I/E)\.?\b.*$", re.IGNORECASE)
CHARACTER_RE = re.compile(r"^[A-Z0-9 .'\-()]{2,40}$")
TRANSITION_RE = re.compile(r"^[A-Z0-9 .'\-]+TO:$")


def fountain_to_markdown(fountain_text: str) -> str:
    lines = fountain_text.replace("\r\n", "\n").split("\n")
    converted: list[str] = []

    for raw_line in lines:
        line = raw_line.rstrip()
        stripped = line.strip()

        if not stripped:
            converted.append("")
            continue

        upper = stripped.upper()
        if SCENE_HEADING_RE.match(stripped):
            converted.append(f"## {stripped}")
            continue

        if TRANSITION_RE.match(upper):
            converted.append(f"**{stripped}**")
            continue

        if stripped.startswith("(") and stripped.endswith(")"):
            converted.append(f"> {stripped}")
            continue

        if CHARACTER_RE.match(upper) and stripped == upper and not stripped.endswith(":"):
            converted.append(f"### {stripped}")
            continue

        converted.append(stripped)

    return "\n".join(converted)


def fountain_to_blocks(fountain_text: str) -> tuple[list[BlockPayload], list[str]]:
    markdown_text = fountain_to_markdown(fountain_text)
    return markdown_to_blocks(markdown_text)

