from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import QUrl, Qt, pyqtSignal
from PyQt6.QtGui import QDesktopServices, QDragEnterEvent, QDropEvent
from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QProgressBar,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from notion_batch_importer.models import QueuedFile
from notion_batch_importer.notion import NotionClient, NotionClientError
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
        label.setStyleSheet("font-size: 16px; font-weight: 600;")
        label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(label)

        hint = QLabel("Supports .md, .txt, .fountain, .csv, .doc, .docx and more")
        hint.setStyleSheet("color: #555;")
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

        self._build_ui()
        self._load_saved_token(silent=True)
        self.statusBar().showMessage("Ready")

    def _build_ui(self) -> None:
        root = QWidget()
        root_layout = QVBoxLayout(root)

        root_layout.addWidget(self._build_credentials_group())
        root_layout.addWidget(self._build_parent_group())
        root_layout.addWidget(self._build_files_group(), stretch=1)
        root_layout.addWidget(self._build_dry_run_group())
        root_layout.addWidget(self._build_execution_group())

        self.setCentralWidget(root)

    def _build_credentials_group(self) -> QGroupBox:
        box = QGroupBox("Credentials")
        layout = QGridLayout(box)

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
        return box

    def _build_parent_group(self) -> QGroupBox:
        box = QGroupBox("Parent Page Selection")
        layout = QGridLayout(box)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search pages shared with your integration")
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
        layout.addWidget(self.search_results, 1, 1, 2, 2)
        layout.addWidget(QLabel("Manual"), 3, 0)
        layout.addWidget(self.manual_parent_input, 3, 1)
        layout.addWidget(use_manual_button, 3, 2)
        layout.addWidget(QLabel("Test"), 4, 0)
        layout.addWidget(self.test_child_title_input, 4, 1)
        layout.addWidget(create_test_child_button, 4, 2)
        layout.addWidget(self.parent_status, 5, 1, 1, 2)
        return box

    def _build_files_group(self) -> QGroupBox:
        box = QGroupBox("File Queue")
        layout = QVBoxLayout(box)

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

        layout.addWidget(self.drop_area)
        layout.addLayout(action_row)
        layout.addWidget(self.file_table, stretch=1)
        return box

    def _build_dry_run_group(self) -> QGroupBox:
        box = QGroupBox("Dry-Run")
        layout = QVBoxLayout(box)

        self.dry_run_button = QPushButton("Run Dry-Run (Online Validation)")
        self.dry_run_button.clicked.connect(self._run_dry_run)
        self.dry_run_output = QTextEdit()
        self.dry_run_output.setReadOnly(True)
        self.dry_run_output.setPlaceholderText("Dry-run summary and validation results will appear here.")

        layout.addWidget(self.dry_run_button)
        layout.addWidget(self.dry_run_output)
        return box

    def _build_execution_group(self) -> QGroupBox:
        box = QGroupBox("Execution")
        layout = QVBoxLayout(box)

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
        return box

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
        if not query:
            self._show_warning("Enter a search query.")
            return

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
            self.parent_status.setText("No results found.")
            return

        self.parent_status.setText(f"Found {len(results)} result(s). Select one.")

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
            "Dry-run completed (M4 planner + parser pipeline):",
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
        self.execution_log.append("Upload not implemented in M4. Execution engine starts in M5.")
        self.progress.setValue(0)
        self.statusBar().showMessage("Upload placeholder invoked.")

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

    def _open_url(self, url: str) -> None:
        QDesktopServices.openUrl(QUrl(url))
