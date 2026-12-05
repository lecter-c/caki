"""Small floating drag-and-drop pocket window for Çakı."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


from caki.ui.theme import STYLE


class DropZoneWindow(QWidget):
    files_dropped = Signal(list, QPointF)  # list[Path], cursor global pos

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Çakı — Sürükle-Bırak Cebi")
        self.setWindowFlags(
            Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool
        )
        self.setAcceptDrops(True)
        self.setFixedSize(286, 166)
        self.setObjectName("panel")
        self.setStyleSheet(STYLE)
        layout = QVBoxLayout(self)
        self.label = QLabel(
            '<span style="font:28px Segoe MDL2 Assets;color:#77e6bf">&#xE896;</span>'
            '<p><b>Dosyaları buraya bırak</b><br>Çarktan bir biçim seç.</p>', self)
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.label)
        self._highlight(False)

    def _highlight(self, active):
        surface = "#224c48" if active else "#192a35"
        self.label.setStyleSheet(
            f"background:{surface}; border:2px dashed #77e6bf; border-radius:14px;")

    def dragLeaveEvent(self, event):
        self._highlight(False)

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            self._highlight(True)
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        self._highlight(False)
        paths = [
            Path(u.toLocalFile())
            for u in event.mimeData().urls()
            if u.isLocalFile() and Path(u.toLocalFile()).is_file()
        ]
        if paths:
            self.files_dropped.emit(paths, QPointF(QCursor.pos()))
