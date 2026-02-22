from __future__ import annotations

import sys

from PyQt6.QtWidgets import QApplication

from notion_batch_importer.ui.main_window import MainWindow
from notion_batch_importer.ui.theme import get_app_stylesheet


def main() -> None:
    app = QApplication(sys.argv)
    app.setStyleSheet(get_app_stylesheet())
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
