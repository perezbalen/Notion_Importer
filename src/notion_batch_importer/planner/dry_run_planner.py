from __future__ import annotations

from pathlib import Path

from notion_batch_importer.parsers import plan_file_conversion
from notion_batch_importer.planner.types import DryRunFilePlan, DryRunSummary


def build_dry_run_summary(
    queued_paths: list[Path],
    existing_child_titles: list[str],
) -> DryRunSummary:
    summary = DryRunSummary(existing_child_title_count=len(existing_child_titles))
    reserved_title_keys = {normalize_title_key(title) for title in existing_child_titles if title.strip()}

    for path in queued_paths:
        conversion = plan_file_conversion(path)
        base_title = derive_base_title(path)
        resolved_title, duplicate_suffix_applied = resolve_unique_title(base_title, reserved_title_keys)

        file_plan = DryRunFilePlan(
            path=path,
            base_title=base_title,
            resolved_title=resolved_title,
            duplicate_suffix_applied=duplicate_suffix_applied,
            conversion=conversion,
        )
        summary.files.append(file_plan)

        if duplicate_suffix_applied:
            summary.duplicate_rename_count += 1
        if conversion.mode == "attachment":
            summary.attachment_fallback_count += 1
        else:
            summary.block_conversion_count += 1

        if conversion.errors:
            summary.error_file_count += 1
        summary.warning_count += len(conversion.warnings)
        summary.error_count += len(conversion.errors)
        summary.continuation_page_count += conversion.continuation_count

    return summary


def derive_base_title(path: Path) -> str:
    stem = path.stem.strip()
    return stem or "Untitled"


def normalize_title_key(title: str) -> str:
    return title.strip().lower()


def resolve_unique_title(base_title: str, reserved_title_keys: set[str]) -> tuple[str, bool]:
    normalized_base = normalize_title_key(base_title)
    if normalized_base not in reserved_title_keys:
        reserved_title_keys.add(normalized_base)
        return base_title, False

    index = 2
    while True:
        candidate = f"{base_title} ({index})"
        normalized_candidate = normalize_title_key(candidate)
        if normalized_candidate not in reserved_title_keys:
            reserved_title_keys.add(normalized_candidate)
            return candidate, True
        index += 1
