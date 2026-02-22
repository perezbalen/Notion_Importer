from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QObject, pyqtSignal

from notion_batch_importer.executor.runner import BatchExecutor
from notion_batch_importer.executor.types import ExecutionReport, FileExecutionResult
from notion_batch_importer.planner import DryRunFilePlan


class ExecutionWorker(QObject):
    progress = pyqtSignal(int, int)
    log_message = pyqtSignal(str)
    file_finished = pyqtSignal(object)
    completed = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(
        self,
        token: str,
        parent_page_id: str,
        parent_page_title: str,
        file_plans: list[DryRunFilePlan],
        report_dir: Path | None = None,
    ) -> None:
        super().__init__()
        self.token = token
        self.parent_page_id = parent_page_id
        self.parent_page_title = parent_page_title
        self.file_plans = file_plans
        self.report_dir = report_dir

    def run(self) -> None:
        try:
            executor = BatchExecutor(
                token=self.token,
                parent_page_id=self.parent_page_id,
                parent_page_title=self.parent_page_title,
                file_plans=self.file_plans,
                report_dir=self.report_dir,
            )
            report = executor.run(
                progress_callback=self._on_progress,
                log_callback=self._on_log,
                file_result_callback=self._on_file_result,
            )
            self.completed.emit(report)
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))

    def _on_progress(self, current: int, total: int) -> None:
        self.progress.emit(current, total)

    def _on_log(self, message: str) -> None:
        self.log_message.emit(message)

    def _on_file_result(self, result: FileExecutionResult) -> None:
        self.file_finished.emit(result)


__all__ = ["ExecutionWorker", "ExecutionReport", "FileExecutionResult"]

