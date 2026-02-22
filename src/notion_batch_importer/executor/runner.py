from __future__ import annotations

import csv
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Callable

from notion_batch_importer.executor.types import ExecutionReport, FileExecutionResult
from notion_batch_importer.notion import NotionClient, NotionClientError
from notion_batch_importer.parsers.notion_blocks import paragraph_block
from notion_batch_importer.planner import DryRunFilePlan

ProgressCallback = Callable[[int, int], None]
LogCallback = Callable[[str], None]
FileResultCallback = Callable[[FileExecutionResult], None]


class BatchExecutor:
    def __init__(
        self,
        token: str,
        parent_page_id: str,
        parent_page_title: str,
        file_plans: list[DryRunFilePlan],
        report_dir: Path | None = None,
    ) -> None:
        self.client = NotionClient(token=token)
        self.parent_page_id = parent_page_id
        self.parent_page_title = parent_page_title
        self.file_plans = file_plans
        self.report_dir = report_dir or (Path.cwd() / "reports")

    def run(
        self,
        progress_callback: ProgressCallback | None = None,
        log_callback: LogCallback | None = None,
        file_result_callback: FileResultCallback | None = None,
    ) -> ExecutionReport:
        started_at = datetime.now(timezone.utc)
        results: list[FileExecutionResult] = []

        total = len(self.file_plans)
        for index, file_plan in enumerate(self.file_plans, start=1):
            if log_callback:
                log_callback(f"[{index}/{total}] Processing {file_plan.path.name}")

            result = self._execute_file_plan(file_plan, log_callback=log_callback)
            results.append(result)

            if file_result_callback:
                file_result_callback(result)
            if progress_callback:
                progress_callback(index, total)

        success_count = sum(1 for item in results if item.status == "success")
        failure_count = len(results) - success_count
        warning_count = sum(len(item.warnings) for item in results)
        finished_at = datetime.now(timezone.utc)

        report = ExecutionReport(
            parent_page_id=self.parent_page_id,
            parent_page_title=self.parent_page_title,
            total_files=len(results),
            success_count=success_count,
            failure_count=failure_count,
            warning_count=warning_count,
            started_at_iso=started_at.isoformat(),
            finished_at_iso=finished_at.isoformat(),
            results=results,
        )
        self._write_report(report)
        return report

    def _execute_file_plan(
        self,
        file_plan: DryRunFilePlan,
        log_callback: LogCallback | None = None,
    ) -> FileExecutionResult:
        conversion = file_plan.conversion
        result = FileExecutionResult(
            path=file_plan.path,
            resolved_title=file_plan.resolved_title,
            status="failed",
            mode=conversion.mode,
            warnings=list(conversion.warnings),
            errors=list(conversion.errors),
        )

        if conversion.errors:
            result.message = "Skipped due to parser errors from dry-run."
            return result

        try:
            created = self.client.create_child_page(self.parent_page_id, file_plan.resolved_title)
            result.page_id = created.page_id
            result.page_url = created.url

            if conversion.mode == "blocks":
                self.client.append_child_blocks(created.page_id, conversion.blocks)
                if log_callback:
                    log_callback(
                        f"  Added {len(conversion.blocks)} primary block(s) to '{file_plan.resolved_title}'."
                    )

                for continuation in conversion.continuation_pages:
                    continuation_title = f"{file_plan.resolved_title} {continuation.title_suffix}".strip()
                    continuation_page = self.client.create_child_page(self.parent_page_id, continuation_title)
                    self.client.append_child_blocks(continuation_page.page_id, continuation.blocks)
                    result.continuation_pages_created += 1
                    if log_callback:
                        log_callback(f"  Added continuation page '{continuation_title}'.")

                result.status = "success"
                result.message = "Page(s) created with converted blocks."
                return result

            # attachment fallback mode
            file_upload_id = self.client.upload_file(file_plan.path)
            self.client.append_uploaded_file_block(
                page_id=created.page_id,
                file_upload_id=file_upload_id,
                caption=f"Original file: {file_plan.path.name}",
            )
            result.status = "success"
            result.message = "Page created and source file attached."
            return result

        except NotionClientError as exc:
            result.errors.append(str(exc))
            result.message = str(exc)

            # Last-resort user context if a page was created but upload/append failed.
            if result.page_id:
                try:
                    self.client.append_child_blocks(
                        result.page_id,
                        [paragraph_block(f"Import warning: {exc}")],
                    )
                except Exception:  # noqa: BLE001
                    pass
            return result
        except Exception as exc:  # noqa: BLE001
            result.errors.append(str(exc))
            result.message = str(exc)
            return result

    def _write_report(self, report: ExecutionReport) -> None:
        self.report_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        base_name = f"notion_import_report_{timestamp}"
        json_path = self.report_dir / f"{base_name}.json"
        csv_path = self.report_dir / f"{base_name}.csv"

        json_payload = {
            "parent_page_id": report.parent_page_id,
            "parent_page_title": report.parent_page_title,
            "total_files": report.total_files,
            "success_count": report.success_count,
            "failure_count": report.failure_count,
            "warning_count": report.warning_count,
            "started_at_iso": report.started_at_iso,
            "finished_at_iso": report.finished_at_iso,
            "results": [
                {
                    "path": str(item.path),
                    "resolved_title": item.resolved_title,
                    "status": item.status,
                    "mode": item.mode,
                    "page_id": item.page_id,
                    "page_url": item.page_url,
                    "continuation_pages_created": item.continuation_pages_created,
                    "message": item.message,
                    "warnings": item.warnings,
                    "errors": item.errors,
                }
                for item in report.results
            ],
        }
        json_path.write_text(json.dumps(json_payload, indent=2, ensure_ascii=True), encoding="utf-8")

        with csv_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=[
                    "path",
                    "resolved_title",
                    "status",
                    "mode",
                    "page_id",
                    "page_url",
                    "continuation_pages_created",
                    "message",
                    "warnings",
                    "errors",
                ],
            )
            writer.writeheader()
            for item in report.results:
                writer.writerow(
                    {
                        "path": str(item.path),
                        "resolved_title": item.resolved_title,
                        "status": item.status,
                        "mode": item.mode,
                        "page_id": item.page_id or "",
                        "page_url": item.page_url or "",
                        "continuation_pages_created": item.continuation_pages_created,
                        "message": item.message,
                        "warnings": " | ".join(item.warnings),
                        "errors": " | ".join(item.errors),
                    }
                )

        report.report_json_path = json_path
        report.report_csv_path = csv_path

