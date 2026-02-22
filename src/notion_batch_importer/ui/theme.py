from __future__ import annotations

from textwrap import dedent

CATPPUCCIN_MOCHA_QSS = dedent(
    """
    QMainWindow, QWidget {
        background-color: #1E1E2E;
        color: #CDD6F4;
        font-size: 13px;
    }

    QStatusBar {
        background-color: #181825;
        color: #BAC2DE;
        border-top: 1px solid #313244;
    }

    QStatusBar::item {
        border: none;
    }

    QMenuBar {
        background-color: #181825;
        border-bottom: 1px solid #313244;
        color: #CDD6F4;
    }

    QMenuBar::item {
        background: transparent;
        border-radius: 6px;
        padding: 4px 10px;
    }

    QMenuBar::item:selected {
        background: #313244;
    }

    QMenu {
        background-color: #11111B;
        border: 1px solid #45475A;
        color: #CDD6F4;
    }

    QMenu::item {
        padding: 6px 20px;
    }

    QMenu::item:selected {
        background-color: #313244;
    }

    QGroupBox {
        background-color: #181825;
        border: 1px solid #45475A;
        border-radius: 10px;
        margin-top: 12px;
        padding: 12px;
        font-weight: 600;
    }

    QGroupBox::title {
        color: #B4BEFE;
        left: 10px;
        padding: 0 6px;
        subcontrol-origin: margin;
    }

    QTabWidget::pane {
        background-color: #181825;
        border: 1px solid #45475A;
        border-radius: 10px;
        top: -1px;
    }

    QTabBar::tab {
        background-color: #313244;
        border: 1px solid #45475A;
        border-bottom: none;
        border-top-left-radius: 8px;
        border-top-right-radius: 8px;
        color: #BAC2DE;
        min-width: 120px;
        padding: 7px 12px;
    }

    QTabBar::tab:selected {
        background-color: #181825;
        border-color: #89B4FA;
        color: #CDD6F4;
    }

    QTabBar::tab:hover:!selected {
        background-color: #45475A;
        color: #CDD6F4;
    }

    QFrame#dropArea {
        background-color: #11111B;
        border: 2px dashed #89B4FA;
        border-radius: 12px;
        min-height: 96px;
    }

    QLabel#dropLabel {
        color: #89B4FA;
        font-size: 16px;
        font-weight: 600;
    }

    QLabel#dropHint {
        color: #A6ADC8;
    }

    QLineEdit, QTextEdit, QTextBrowser, QListWidget, QTableWidget {
        background-color: #11111B;
        border: 1px solid #585B70;
        border-radius: 8px;
        color: #CDD6F4;
        padding: 6px;
        selection-background-color: #CBA6F7;
        selection-color: #1E1E2E;
    }

    QLineEdit:focus, QTextEdit:focus, QListWidget:focus, QTableWidget:focus {
        border: 1px solid #89B4FA;
    }

    QListWidget::item:selected, QTableWidget::item:selected {
        background-color: #45475A;
        color: #CDD6F4;
    }

    QTableWidget {
        gridline-color: #45475A;
    }

    QHeaderView::section {
        background-color: #313244;
        border-bottom: 1px solid #45475A;
        border-right: 1px solid #45475A;
        color: #B4BEFE;
        font-weight: 600;
        padding: 6px;
    }

    QPushButton {
        background-color: #313244;
        border: 1px solid #585B70;
        border-radius: 8px;
        color: #CDD6F4;
        font-weight: 600;
        padding: 6px 12px;
    }

    QPushButton:hover {
        background-color: #45475A;
        border-color: #89B4FA;
    }

    QPushButton:pressed {
        background-color: #585B70;
    }

    QPushButton:disabled {
        background-color: #313244;
        border-color: #45475A;
        color: #6C7086;
    }

    QProgressBar {
        background-color: #11111B;
        border: 1px solid #585B70;
        border-radius: 8px;
        color: #CDD6F4;
        min-height: 16px;
        text-align: center;
    }

    QProgressBar::chunk {
        background-color: #A6E3A1;
        border-radius: 7px;
    }

    QScrollBar:vertical {
        background: #181825;
        margin: 2px;
        width: 12px;
    }

    QScrollBar:horizontal {
        background: #181825;
        height: 12px;
        margin: 2px;
    }

    QScrollBar::handle:vertical, QScrollBar::handle:horizontal {
        background: #585B70;
        border-radius: 6px;
        min-height: 20px;
        min-width: 20px;
    }

    QScrollBar::handle:vertical:hover, QScrollBar::handle:horizontal:hover {
        background: #6C7086;
    }

    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
        width: 0;
        height: 0;
    }

    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical,
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
        background: transparent;
    }

    QToolTip {
        background-color: #11111B;
        border: 1px solid #585B70;
        border-radius: 4px;
        color: #CDD6F4;
        padding: 4px;
    }

    QMessageBox, QDialog {
        background-color: #1E1E2E;
    }
    """
).strip()


def get_app_stylesheet() -> str:
    return CATPPUCCIN_MOCHA_QSS
