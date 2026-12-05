"""Small floating drag-and-drop pocket window for Çakı."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


class DropZoneWindow(QWidget):
    files_dropped = Signal(list, QPointF)  # list[Path], cursor global pos

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Çakı — Sürükle-Bırak Cebi")
        self.setWindowFlags(
            Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool
        )
        self.setAcceptDrops(True)
        self.setFixedSize(230, 130)
        self.setStyleSheet(
            """
            QWidget {
                background-color: #161a24;
                color: #dce4f5;
                font-family: 'Segoe UI';
            }
            QLabel {
                border: 2px dashed #47608a;
                border-radius: 12px;
                padding: 14px;
                background-color: #1c2230;
            }
            """
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        self.label = QLabel("Dosyaları buraya bırak\n(Çark anında açılır)", self)
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.label)

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        paths = [
            Path(u.toLocalFile())
            for u in event.mimeData().urls()
            if u.isLocalFile() and Path(u.toLocalFile()).is_file()
        ]
        if paths:
            self.files_dropped.emit(paths, QPointF(QCursor.pos()))
