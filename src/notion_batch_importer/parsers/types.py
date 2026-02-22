from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal


BlockPayload = dict[str, Any]


@dataclass(slots=True)
class ContinuationPlan:
    title_suffix: str
    summary: str
    blocks: list[BlockPayload] = field(default_factory=list)


@dataclass(slots=True)
class ConversionPlan:
    path: Path
    mode: Literal["blocks", "attachment"]
    planned_action: str
    summary: str
    blocks: list[BlockPayload] = field(default_factory=list)
    continuation_pages: list[ContinuationPlan] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def continuation_count(self) -> int:
        return len(self.continuation_pages)

