"""Searchable quick-picker popup for overflow conversion formats ('Diğer...')."""

from __future__ import annotations

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtWidgets import (
    QApplication, QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from caki.ui.theme import STYLE
from caki.converters.base import ConversionAction


class QuickPicker(QWidget):
    action_selected = Signal(str)
    cancelled = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Popup
        )
        self.setFixedSize(326, 344)
        self.setObjectName("panel")
        self.setStyleSheet(STYLE + "QWidget#panel { border:1px solid #59717f; }")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)
        layout.addWidget(QLabel("Çıktı biçimi", objectName="heading"))

        self.search_input = QLineEdit(self)
        self.search_input.setPlaceholderText("Biçim ara…")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._apply_filter)
        self.search_input.returnPressed.connect(self._select_current)
        layout.addWidget(self.search_input)

        self.list_widget = QListWidget(self)
        self.list_widget.setMaximumHeight(220)
        self.list_widget.itemActivated.connect(self._on_item_activated)
        self.list_widget.itemClicked.connect(self._on_item_activated)
        layout.addWidget(self.list_widget, 1)
        self.empty = QLabel("Eşleşen biçim bulunamadı.", objectName="hint")
        layout.addWidget(self.empty, 1)
        layout.addWidget(QLabel("Enter   Dönüştür          Esc   Kapat", objectName="hint"))

        self._all_actions: list[ConversionAction] = []

    def open_for_actions(self, actions: list[ConversionAction], pos_global: QPointF) -> None:
        self._all_actions = list(actions)
        self.search_input.clear()
        self._populate(self._all_actions)

        x = int(pos_global.x() - self.width() / 2)
        y = int(pos_global.y() - 30)
        screen = QApplication.screenAt(pos_global.toPoint()) or QApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            x = max(geo.left() + 8, min(x, geo.right() - self.width() - 8))
            y = max(geo.top() + 8, min(y, geo.bottom() - self.height() - 8))

        self.move(x, y)
        self.show()
        self.raise_()
        self.activateWindow()
        self.search_input.setFocus()

    def _populate(self, items: list[ConversionAction]) -> None:
        self.empty.setVisible(not items)
        self.list_widget.setVisible(bool(items))
        self.list_widget.clear()
        for act in items:
            item = QListWidgetItem(act.label)
            item.setData(Qt.ItemDataRole.UserRole, act.id)
            self.list_widget.addItem(item)
        if self.list_widget.count() > 0:
            self.list_widget.setCurrentRow(0)

    def _apply_filter(self, query: str) -> None:
        q = query.strip().casefold()
        if not q:
            self._populate(self._all_actions)
            return
        filtered = [
            a
            for a in self._all_actions
            if q in a.label.casefold() or q in a.id.casefold()
        ]
        self._populate(filtered)

    def _select_current(self) -> None:
        item = self.list_widget.currentItem()
        if item is not None:
            self._on_item_activated(item)

    def _on_item_activated(self, item: QListWidgetItem) -> None:
        aid = item.data(Qt.ItemDataRole.UserRole)
        self.hide()
        if aid:
            self.action_selected.emit(str(aid))

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
            self.cancelled.emit()
            return
        super().keyPressEvent(event)
