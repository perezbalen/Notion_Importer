from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from notion_batch_importer.parsers.types import ConversionPlan


@dataclass(slots=True)
class DryRunFilePlan:
    path: Path
    base_title: str
    resolved_title: str
    duplicate_suffix_applied: bool
    conversion: ConversionPlan


@dataclass(slots=True)
class DryRunSummary:
    files: list[DryRunFilePlan] = field(default_factory=list)
    existing_child_title_count: int = 0
    duplicate_rename_count: int = 0
    block_conversion_count: int = 0
    attachment_fallback_count: int = 0
    error_file_count: int = 0
    warning_count: int = 0
    error_count: int = 0
    continuation_page_count: int = 0
