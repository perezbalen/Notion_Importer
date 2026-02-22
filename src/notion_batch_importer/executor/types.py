from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal


@dataclass(slots=True)
class FileExecutionResult:
    path: Path
    resolved_title: str
    status: Literal["success", "failed"]
    mode: Literal["blocks", "attachment"]
    page_id: str | None = None
    page_url: str | None = None
    continuation_pages_created: int = 0
    message: str = ""
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


@dataclass(slots=True)
class ExecutionReport:
    parent_page_id: str
    parent_page_title: str
    total_files: int
    success_count: int
    failure_count: int
    warning_count: int
    started_at_iso: str
    finished_at_iso: str
    results: list[FileExecutionResult] = field(default_factory=list)
    report_json_path: Path | None = None
    report_csv_path: Path | None = None

