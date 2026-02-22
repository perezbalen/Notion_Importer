from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class QueuedFile:
    path: Path
    planned_action: str = "Detect on dry-run"
    status: str = "Pending"

    @property
    def extension(self) -> str:
        return self.path.suffix.lower() or "(none)"
