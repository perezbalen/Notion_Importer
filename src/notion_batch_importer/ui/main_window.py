from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import QSettings, QThread, QUrl, Qt, pyqtSignal
from PyQt6.QtGui import QAction, QDesktopServices, QDragEnterEvent, QDropEvent
from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QProgressBar,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from notion_batch_importer.models import QueuedFile
from notion_batch_importer.notion import NotionClient, NotionClientError
from notion_batch_importer.executor import ExecutionReport, ExecutionWorker, FileExecutionResult
from notion_batch_importer.parsers import ConversionPlan
from notion_batch_importer.planner import DryRunFilePlan, build_dry_run_summary
from notion_batch_importer.storage import CredentialStore, CredentialStoreError


class DropArea(QFrame):
    files_dropped = pyqtSignal(list)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setObjectName("dropArea")
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setFrameShadow(QFrame.Shadow.Raised)

        layout = QVBoxLayout(self)
        label = QLabel("Drag and drop files here")
        label.setObjectName("dropLabel")
        label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(label)

        hint = QLabel("Supports .md, .txt, .fountain, .csv, .doc, .docx and more")
        hint.setObjectName("dropHint")
        hint.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(hint)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            return
        event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        urls = event.mimeData().urls()
        files = [Path(url.toLocalFile()) for url in urls if url.isLocalFile()]
        files = [path for path in files if path.is_file()]
        if files:
            self.files_dropped.emit(files)
            event.acceptProposedAction()
            return
        event.ignore()


class MainWindow(QMainWindow):
    NOTION_AUTH_GUIDE_URL = "https://developers.notion.com/guides/get-started/authorization"
    NOTION_CREATE_INTEGRATION_DOC_URL = "https://developers.notion.com/docs/create-a-notion-integration"
    NOTION_AUTH_REFERENCE_URL = "https://developers.notion.com/reference/authentication"
    NOTION_NEW_INTEGRATION_URL = "https://www.notion.so/profile/integrations/internal/form/new-integration"
    WINDOW_SETTINGS_FILE = ".notion_batch_importer.ini"
    WORKFLOW_FILE_NAME = "WORKFLOW.md"

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Notion Batch Importer")
        self.resize(1200, 860)

        self.credential_store = CredentialStore()
        self.queued_files: dict[Path, QueuedFile] = {}
        self.conversion_plans: dict[Path, ConversionPlan] = {}
        self.dry_run_file_plans: dict[Path, DryRunFilePlan] = {}
        self.selected_parent_id: str | None = None
        self.selected_parent_title: str | None = None
        self.execution_thread: QThread | None = None
        self.execution_worker: ExecutionWorker | None = None
        self.last_execution_report: ExecutionReport | None = None
        self.window_settings_path = Path.home() / self.WINDOW_SETTINGS_FILE
        self.window_settings = QSettings(
            str(self.window_settings_path),
            QSettings.Format.IniFormat,
        )

        self._build_ui()
        self._build_menu_bar()
        self._restore_window_geometry()
        self._load_saved_token(silent=True)
        self.statusBar().showMessage("Ready")

    def _build_ui(self) -> None:
        self.tab_widget = QTabWidget()
        self.credentials_tab_index = self.tab_widget.addTab(
            self._build_tab_page(self._build_credentials_group()),
            "Credentials",
        )
        self.parent_tab_index = self.tab_widget.addTab(
            self._build_tab_page(self._build_parent_group()),
            "Parent Page",
        )
        self.file_queue_tab_index = self.tab_widget.addTab(
            self._build_tab_page(self._build_files_group(), expand=True),
            "File Queue",
        )
        self.dry_run_tab_index = self.tab_widget.addTab(
            self._build_tab_page(self._build_dry_run_group(), expand=True),
            "Dry-Run",
        )
        self.execution_tab_index = self.tab_widget.addTab(
            self._build_tab_page(self._build_execution_group(), expand=True),
            "Execution",
        )
        self.tab_widget.setCurrentIndex(self.parent_tab_index)
        self.setCentralWidget(self.tab_widget)

    def _build_menu_bar(self) -> None:
        help_action = QAction("Help", self)
        help_action.triggered.connect(self._show_workflow_help)
        self.menuBar().addAction(help_action)

    def _build_tab_page(self, content: QWidget, expand: bool = False) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(content, stretch=1 if expand else 0)
        if not expand:
            layout.addStretch(1)
        return page

    def _build_credentials_group(self) -> QWidget:
        panel = QWidget()
        layout = QGridLayout(panel)

        self.token_input = QLineEdit()
        self.token_input.setPlaceholderText("Notion internal token (ntn_...)")
        self.token_input.setEchoMode(QLineEdit.EchoMode.Password)

        save_button = QPushButton("Save Token")
        load_button = QPushButton("Load Saved")
        test_button = QPushButton("Test Connection")
        self.connection_status = QLabel("Connection not tested")

        save_button.clicked.connect(self._save_token)
        load_button.clicked.connect(self._load_token)
        test_button.clicked.connect(self._test_connection)

        layout.addWidget(QLabel("Notion Token"), 0, 0)
        layout.addWidget(self.token_input, 0, 1, 1, 3)
        layout.addWidget(save_button, 1, 1)
        layout.addWidget(load_button, 1, 2)
        layout.addWidget(test_button, 1, 3)
        layout.addWidget(self.connection_status, 2, 1, 1, 3)
        return panel

    def _build_parent_group(self) -> QWidget:
        panel = QWidget()
        layout = QGridLayout(panel)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search pages shared with your integration (leave blank for all)")
        search_button = QPushButton("Search")
        search_button.clicked.connect(self._search_parent_pages)

        self.search_results = QListWidget()
        self.search_results.itemSelectionChanged.connect(self._select_search_result)

        self.manual_parent_input = QLineEdit()
        self.manual_parent_input.setPlaceholderText("Paste Notion page URL or page ID")
        use_manual_button = QPushButton("Use Manual ID/URL")
        use_manual_button.clicked.connect(self._use_manual_parent)

        self.test_child_title_input = QLineEdit()
        self.test_child_title_input.setPlaceholderText("Optional test child page title")
        create_test_child_button = QPushButton("Create Test Child Page")
        create_test_child_button.clicked.connect(self._create_test_child_page)

        self.parent_status = QLabel("No parent selected")

        layout.addWidget(QLabel("Search"), 0, 0)
        layout.addWidget(self.search_input, 0, 1)
        layout.addWidget(search_button, 0, 2)
        layout.addWidget(self.search_results, 1, 1, 1, 2)
        layout.addWidget(QLabel("Manual"), 2, 0)
        layout.addWidget(self.manual_parent_input, 2, 1)
        layout.addWidget(use_manual_button, 2, 2)
        layout.addWidget(QLabel("Test"), 3, 0)
        layout.addWidget(self.test_child_title_input, 3, 1)
        layout.addWidget(create_test_child_button, 3, 2)
        layout.addWidget(self.parent_status, 4, 1, 1, 2)
        layout.setColumnStretch(1, 1)
        layout.setRowStretch(1, 1)
        return panel

    def _build_files_group(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)

        self.drop_area = DropArea()
        self.drop_area.files_dropped.connect(self._add_files)

        action_row = QHBoxLayout()
        add_files_button = QPushButton("Add Files")
        remove_files_button = QPushButton("Remove Selected")
        clear_files_button = QPushButton("Clear Queue")

        add_files_button.clicked.connect(self._open_file_dialog)
        remove_files_button.clicked.connect(self._remove_selected_files)
        clear_files_button.clicked.connect(self._clear_files)

        action_row.addWidget(add_files_button)
        action_row.addWidget(remove_files_button)
        action_row.addWidget(clear_files_button)
        action_row.addStretch(1)

        self.file_table = QTableWidget(0, 4)
        self.file_table.setHorizontalHeaderLabels(["File", "Extension", "Planned Action", "Status"])
        self.file_table.horizontalHeader().setStretchLastSection(True)

        self.queue_upload_button = QPushButton("Start Upload")
        self.queue_upload_button.clicked.connect(self._start_upload_from_file_queue)

        layout.addWidget(self.drop_area)
        layout.addLayout(action_row)
        layout.addWidget(self.file_table, stretch=1)
        layout.addWidget(self.queue_upload_button)
        return panel

    def _build_dry_run_group(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)

        self.dry_run_button = QPushButton("Run Dry-Run (Online Validation)")
        self.dry_run_button.clicked.connect(self._run_dry_run)
        self.dry_run_output = QTextEdit()
        self.dry_run_output.setReadOnly(True)
        self.dry_run_output.setPlaceholderText("Dry-run summary and validation results will appear here.")

        layout.addWidget(self.dry_run_button)
        layout.addWidget(self.dry_run_output)
        return panel

    def _build_execution_group(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)

        self.upload_button = QPushButton("Start Upload")
        self.upload_button.clicked.connect(self._start_upload)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)

        self.execution_log = QTextEdit()
        self.execution_log.setReadOnly(True)
        self.execution_log.setPlaceholderText("Execution logs will appear here.")

        layout.addWidget(self.upload_button)
        layout.addWidget(self.progress)
        layout.addWidget(self.execution_log)
        return panel

    def closeEvent(self, event) -> None:  # noqa: N802
        self._save_window_geometry()
        super().closeEvent(event)

    def _read_window_setting_int(self, key: str) -> int | None:
        value = self.window_settings.value(key)
        if value is None:
            return None
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    def _restore_window_geometry(self) -> None:
        x = self._read_window_setting_int("window/x")
        y = self._read_window_setting_int("window/y")
        width = self._read_window_setting_int("window/width")
        height = self._read_window_setting_int("window/height")

        if x is None or y is None or width is None or height is None:
            return
        if width <= 0 or height <= 0:
            return

        self.resize(width, height)
        self.move(x, y)

    def _save_window_geometry(self) -> None:
        self.window_settings.setValue("window/x", self.x())
        self.window_settings.setValue("window/y", self.y())
        self.window_settings.setValue("window/width", self.width())
        self.window_settings.setValue("window/height", self.height())
        self.window_settings.sync()

    def _save_token(self) -> None:
        token = self.token_input.text().strip()
        if not token:
            self._open_url(self.NOTION_AUTH_GUIDE_URL)
            self._show_token_setup_help()
            return
        try:
            self.credential_store.save_token(token)
        except CredentialStoreError as exc:
            self._show_warning(f"Failed to save token: {exc}")
            return

        self.connection_status.setText("Token saved to keychain.")
        self.statusBar().showMessage("Token saved.")

    def _load_token(self) -> None:
        self._load_saved_token(silent=False)

    def _load_saved_token(self, silent: bool) -> None:
        try:
            token = self.credential_store.load_token()
        except CredentialStoreError as exc:
            if not silent:
                self._show_warning(f"Failed to load token: {exc}")
            return

        if not token:
            if not silent:
                self._show_warning("No saved token found.")
            return

        self.token_input.setText(token)
        self.connection_status.setText("Token loaded from keychain.")
        self.statusBar().showMessage("Saved token loaded.")

    def _test_connection(self) -> None:
        client = self._build_notion_client()
        if not client:
            return
        try:
            identity = client.test_connection()
        except NotionClientError as exc:
            self.connection_status.setText(f"Connection failed: {exc}")
            return

        self.connection_status.setText(f"Connected as: {identity}")
        self.statusBar().showMessage("Connection test passed.")

    def _search_parent_pages(self) -> None:
        query = self.search_input.text().strip()

        client = self._build_notion_client()
        if not client:
            return
        self.search_results.clear()
        try:
            results = client.search_parent_pages(query)
        except NotionClientError as exc:
            self._show_warning(str(exc))
            return

        for result in results:
            item = QListWidgetItem(f"{result.title} [{result.page_id}]")
            item.setData(
                Qt.ItemDataRole.UserRole,
                {
                    "page_id": result.page_id,
                    "title": result.title,
                    "url": result.url,
                },
            )
            self.search_results.addItem(item)

        if not results:
            self.parent_status.setText("No pages found.")
            return

        if query:
            self.parent_status.setText(f"Found {len(results)} result(s) for '{query}'. Select one.")
            return
        self.parent_status.setText(f"Found {len(results)} page(s). Select one.")

    def _select_search_result(self) -> None:
        item = self.search_results.currentItem()
        if not item:
            return

        data = item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(data, dict):
            return

        page_id = str(data.get("page_id", ""))
        title = str(data.get("title", "Untitled"))
        if not page_id:
            return

        self.selected_parent_id = page_id
        self.selected_parent_title = title
        self.parent_status.setText(f"Selected via search: {title} [{page_id}]")
        self.statusBar().showMessage("Parent selected via search.")

    def _use_manual_parent(self) -> None:
        raw = self.manual_parent_input.text().strip()
        if not raw:
            self._show_warning("Enter a page URL or page ID.")
            return

        client = self._build_notion_client()
        if not client:
            return

        try:
            parent = client.resolve_page_reference(raw)
        except NotionClientError as exc:
            self._show_warning(str(exc))
            return

        self.selected_parent_id = parent.page_id
        self.selected_parent_title = parent.title
        self.parent_status.setText(f"Selected manually: {parent.title} [{parent.page_id}]")
        self.statusBar().showMessage("Parent selected manually.")

    def _create_test_child_page(self) -> None:
        if not self.selected_parent_id:
            self._show_warning("Select a parent page first.")
            return

        client = self._build_notion_client()
        if not client:
            return

        title = self.test_child_title_input.text().strip()
        if not title:
            stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            title = f"Notion Batch Importer - Test Page ({stamp})"

        try:
            created = client.create_child_page(parent_page_id=self.selected_parent_id, title=title)
        except NotionClientError as exc:
            self._show_warning(str(exc))
            return

        self.execution_log.append(
            f"Created test page: {created.title} [{created.page_id}] {created.url}".strip()
        )
        self.statusBar().showMessage("Created test child page successfully.")

    def _open_file_dialog(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, "Select files")
        if not files:
            return
        self._add_files([Path(path) for path in files])

    def _add_files(self, paths: list[Path]) -> None:
        if self.execution_thread and self.execution_thread.isRunning():
            self._show_warning("Cannot add files while upload is running.")
            return
        added = 0
        for path in paths:
            resolved = path.resolve()
            if resolved in self.queued_files:
                continue
            self.queued_files[resolved] = QueuedFile(path=resolved)
            self.conversion_plans.pop(resolved, None)
            self.dry_run_file_plans.pop(resolved, None)
            added += 1

        if added:
            self._refresh_file_table()
            self.statusBar().showMessage(f"Added {added} file(s). Queue size: {len(self.queued_files)}")

    def _remove_selected_files(self) -> None:
        if self.execution_thread and self.execution_thread.isRunning():
            self._show_warning("Cannot remove files while upload is running.")
            return
        selected_rows = sorted({item.row() for item in self.file_table.selectedItems()}, reverse=True)
        if not selected_rows:
            return

        paths = list(self.queued_files.keys())
        for row in selected_rows:
            if row < len(paths):
                file_path = paths[row]
                self.queued_files.pop(file_path, None)
                self.conversion_plans.pop(file_path, None)
                self.dry_run_file_plans.pop(file_path, None)

        self._refresh_file_table()
        self.statusBar().showMessage(f"Removed {len(selected_rows)} file(s).")

    def _clear_files(self) -> None:
        if self.execution_thread and self.execution_thread.isRunning():
            self._show_warning("Cannot clear queue while upload is running.")
            return
        if not self.queued_files:
            return
        self.queued_files.clear()
        self.conversion_plans.clear()
        self.dry_run_file_plans.clear()
        self._refresh_file_table()
        self.statusBar().showMessage("Queue cleared.")

    def _refresh_file_table(self) -> None:
        self.file_table.setRowCount(0)
        for queued in self.queued_files.values():
            row = self.file_table.rowCount()
            self.file_table.insertRow(row)
            self.file_table.setItem(row, 0, QTableWidgetItem(str(queued.path)))
            self.file_table.setItem(row, 1, QTableWidgetItem(queued.extension))
            self.file_table.setItem(row, 2, QTableWidgetItem(queued.planned_action))
            self.file_table.setItem(row, 3, QTableWidgetItem(queued.status))
        self.file_table.resizeColumnsToContents()

    def _run_dry_run(self) -> None:
        if self.execution_thread and self.execution_thread.isRunning():
            self._show_warning("Dry-run is disabled while upload is running.")
            return
        if not self.queued_files:
            self._show_warning("Queue is empty.")
            return
        if not self.selected_parent_id:
            self._show_warning("Select a parent page first.")
            return
        client = self._build_notion_client()
        if not client:
            return

        try:
            identity = client.test_connection()
            parent = client.resolve_page_reference(self.selected_parent_id)
            existing_child_titles = client.list_child_page_titles(parent.page_id)
        except NotionClientError as exc:
            self._show_warning(str(exc))
            return

        summary = build_dry_run_summary(list(self.queued_files.keys()), existing_child_titles)
        self.conversion_plans.clear()
        self.dry_run_file_plans.clear()
        file_lines: list[str] = []

        for file_plan in summary.files:
            queued = self.queued_files[file_plan.path]
            conversion = file_plan.conversion
            self.conversion_plans[file_plan.path] = conversion
            self.dry_run_file_plans[file_plan.path] = file_plan
            queued.planned_action = f"{conversion.planned_action} -> {file_plan.resolved_title}"

            if conversion.errors:
                queued.status = "Failed"
            elif conversion.mode == "attachment":
                queued.status = "Fallback"
            else:
                queued.status = "Dry-run OK"

            line = (
                f"- {file_plan.path.name}: Title '{file_plan.base_title}' -> '{file_plan.resolved_title}'. "
                f"Mode: {conversion.mode}. {conversion.summary}"
            )
            if file_plan.duplicate_suffix_applied:
                line += " Duplicate suffix applied."
            if conversion.warnings:
                line += f" Warnings: {len(conversion.warnings)}."
            if conversion.errors:
                line += f" Errors: {len(conversion.errors)}."
            file_lines.append(line)

        self._refresh_file_table()

        lines = [
            "Dry-run completed (M5 planner + parser pipeline):",
            f"- Auth validated as: {identity}",
            f"- Parent page: {parent.title} [{parent.page_id}]",
            f"- Files queued: {len(self.queued_files)}",
            "- Online validation: enabled by default",
            f"- Existing child page titles checked: {summary.existing_child_title_count}",
            f"- Duplicate renames planned: {summary.duplicate_rename_count}",
            f"- Block conversion files: {summary.block_conversion_count}",
            f"- Attachment fallback files: {summary.attachment_fallback_count}",
            f"- Continuation pages required: {summary.continuation_page_count}",
            f"- Files with parser errors: {summary.error_file_count}",
            f"- Total warnings: {summary.warning_count}",
            f"- Total parser errors: {summary.error_count}",
            "",
            "Per-file plan:",
            *file_lines,
        ]
        self.dry_run_output.setPlainText("\n".join(lines))
        self.statusBar().showMessage("Dry-run completed with parser plans.")

    def _start_upload(self) -> None:
        if self.execution_thread and self.execution_thread.isRunning():
            self._show_warning("Upload is already running.")
            return
        if not self.queued_files:
            self._show_warning("Queue is empty.")
            return
        if not self.selected_parent_id:
            self._show_warning("Select a parent page first.")
            return

        token = self.token_input.text().strip()
        if not token:
            self._show_warning("Enter a token first.")
            return

        if not self.dry_run_file_plans:
            self.execution_log.append("No dry-run plans available. Running dry-run now...")
            self._run_dry_run()
            if not self.dry_run_file_plans:
                self._show_warning("Dry-run failed or produced no plans. Fix issues and try again.")
                return

        ordered_plans: list[DryRunFilePlan] = []
        missing_paths: list[Path] = []
        for path in self.queued_files.keys():
            plan = self.dry_run_file_plans.get(path)
            if not plan:
                missing_paths.append(path)
                continue
            ordered_plans.append(plan)

        if missing_paths:
            self._show_warning(
                "Some files are missing dry-run plans. Run dry-run again.\n"
                + "\n".join(f"- {path.name}" for path in missing_paths[:10])
            )
            return

        for plan in ordered_plans:
            queued = self.queued_files.get(plan.path)
            if queued and queued.status != "Failed":
                queued.status = "Uploading"
        self._refresh_file_table()

        self.progress.setValue(0)
        self.execution_log.append(
            f"Starting upload for {len(ordered_plans)} file(s) under parent [{self.selected_parent_id}]..."
        )
        self.statusBar().showMessage("Upload started.")
        self.upload_button.setEnabled(False)
        self.dry_run_button.setEnabled(False)

        thread = QThread(self)
        worker = ExecutionWorker(
            token=token,
            parent_page_id=self.selected_parent_id,
            parent_page_title=self.selected_parent_title or "Unknown Parent",
            file_plans=ordered_plans,
            report_dir=Path.cwd() / "reports",
        )
        worker.moveToThread(thread)

        thread.started.connect(worker.run)
        worker.progress.connect(self._on_execution_progress)
        worker.log_message.connect(self._on_execution_log)
        worker.file_finished.connect(self._on_execution_file_finished)
        worker.completed.connect(self._on_execution_completed)
        worker.failed.connect(self._on_execution_failed)

        worker.completed.connect(thread.quit)
        worker.failed.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(self._on_execution_thread_finished)
        thread.finished.connect(thread.deleteLater)

        self.execution_worker = worker
        self.execution_thread = thread
        thread.start()

    def _start_upload_from_file_queue(self) -> None:
        self.tab_widget.setCurrentIndex(self.execution_tab_index)
        self.upload_button.click()

    def _on_execution_progress(self, current: int, total: int) -> None:
        if total <= 0:
            self.progress.setValue(0)
            return
        percent = int((current / total) * 100)
        self.progress.setValue(max(0, min(100, percent)))
        self.statusBar().showMessage(f"Uploading... {current}/{total}")

    def _on_execution_log(self, message: str) -> None:
        self.execution_log.append(message)

    def _on_execution_file_finished(self, result: FileExecutionResult) -> None:
        queued = self.queued_files.get(result.path)
        if queued:
            if result.status == "success":
                queued.status = "Success"
            else:
                queued.status = "Failed"
        self._refresh_file_table()

        if result.status == "success":
            target = result.page_url or result.page_id or "unknown page"
            self.execution_log.append(f"Completed {result.path.name} -> {target}")
        else:
            self.execution_log.append(f"Failed {result.path.name}: {result.message}")

    def _on_execution_completed(self, report: ExecutionReport) -> None:
        self.last_execution_report = report
        self.progress.setValue(100)
        self.upload_button.setEnabled(True)
        self.dry_run_button.setEnabled(True)

        self.execution_log.append(
            f"Upload finished. Success: {report.success_count}, Failed: {report.failure_count}, "
            f"Warnings: {report.warning_count}"
        )
        if report.report_json_path:
            self.execution_log.append(f"JSON report: {report.report_json_path}")
        if report.report_csv_path:
            self.execution_log.append(f"CSV report: {report.report_csv_path}")

        self.statusBar().showMessage(
            f"Upload completed. {report.success_count} success, {report.failure_count} failed."
        )

    def _on_execution_failed(self, error_message: str) -> None:
        self.upload_button.setEnabled(True)
        self.dry_run_button.setEnabled(True)
        self.execution_log.append(f"Execution worker failed: {error_message}")
        self.statusBar().showMessage("Upload failed to start or crashed.")
        self._show_warning(f"Execution failed: {error_message}")

    def _on_execution_thread_finished(self) -> None:
        self.execution_thread = None
        self.execution_worker = None

    def _build_notion_client(self) -> NotionClient | None:
        token = self.token_input.text().strip()
        if not token:
            self._show_warning("Enter a token first.")
            return None

        try:
            return NotionClient(token=token)
        except NotionClientError as exc:
            self._show_warning(str(exc))
            return None

    def _show_warning(self, message: str) -> None:
        QMessageBox.warning(self, "Notion Batch Importer", message)

    def _show_token_setup_help(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle("Create a Notion Token")
        dialog.resize(760, 480)

        layout = QVBoxLayout(dialog)

        intro = QLabel(
            "Token field is empty. To continue, create an Internal Integration and copy its secret token."
        )
        intro.setWordWrap(True)

        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)
        browser.setHtml(
            f"""
            <p><b>Official Notion docs:</b></p>
            <ul>
              <li><a href="{self.NOTION_AUTH_GUIDE_URL}">Authorization guide (internal integration flow)</a></li>
              <li><a href="{self.NOTION_CREATE_INTEGRATION_DOC_URL}">Create a Notion integration</a></li>
              <li><a href="{self.NOTION_AUTH_REFERENCE_URL}">Authentication API reference</a></li>
            </ul>
            <p><b>Direct Notion integration form:</b></p>
            <p><a href="{self.NOTION_NEW_INTEGRATION_URL}">{self.NOTION_NEW_INTEGRATION_URL}</a></p>
            <p>
              After creating the integration, share your target parent page with it,
              then paste the token in this app and click <b>Save Token</b>.
            </p>
            """
        )

        open_integration_button = QPushButton("Open New Integration Page")
        open_integration_button.clicked.connect(lambda: self._open_url(self.NOTION_NEW_INTEGRATION_URL))

        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        button_box.rejected.connect(dialog.reject)

        layout.addWidget(intro)
        layout.addWidget(browser)
        layout.addWidget(open_integration_button)
        layout.addWidget(button_box)

        dialog.exec()

    def _show_workflow_help(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle("Help")
        dialog.resize(900, 620)

        layout = QVBoxLayout(dialog)
        text = QTextBrowser()
        text.setReadOnly(True)
        text.setOpenExternalLinks(True)

        workflow_path = self._resolve_workflow_path()
        if workflow_path.exists():
            try:
                workflow_contents = workflow_path.read_text(encoding="utf-8")
            except OSError as exc:
                workflow_contents = f"Failed to read {workflow_path}:\n{exc}"
        else:
            workflow_contents = f"Could not find {self.WORKFLOW_FILE_NAME} at:\n{workflow_path}"

        text.setMarkdown(workflow_contents)

        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        button_box.rejected.connect(dialog.reject)

        layout.addWidget(text)
        layout.addWidget(button_box)
        dialog.exec()

    def _resolve_workflow_path(self) -> Path:
        root_candidate = Path(__file__).resolve().parents[3] / self.WORKFLOW_FILE_NAME
        if root_candidate.exists():
            return root_candidate
        cwd_candidate = Path.cwd() / self.WORKFLOW_FILE_NAME
        if cwd_candidate.exists():
            return cwd_candidate
        return root_candidate

    def _open_url(self, url: str) -> None:
        QDesktopServices.openUrl(QUrl(url))
