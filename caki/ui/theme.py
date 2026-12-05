"""Shared Windows palette and controls."""
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QCheckBox

INK = "#101c25"
MINT = "#77e6bf"

STYLE = """
QWidget { color:#edf6fa; font:14px "Segoe UI"; }
QDialog, QWidget#panel, QMenu { background:#101c25; }
QLabel#heading { font:600 22px "Segoe UI"; }
QLabel#section { color:#77e6bf; font:600 15px "Segoe UI"; }
QLabel#hint { color:#adc3cf; font-size:13px; }
QTabWidget::pane { border:1px solid #344854; background:#192a35; border-radius:12px; }
QTabBar::tab { color:#adc3cf; padding:12px 20px; border-bottom:3px solid transparent; }
QTabBar::tab:hover { color:white; }
QTabBar::tab:selected { color:#77e6bf; border-color:#77e6bf; }
QLineEdit, QComboBox, QPushButton {
 background:#101e28; border:1px solid #59717f; border-radius:7px; padding:8px 12px;
 selection-background-color:#77e6bf; selection-color:#101c25;
}
QLineEdit { placeholder-text-color:#a1b7c4; }
QPushButton { background:#273d4b; font-weight:600; }
QPushButton:hover, QComboBox:hover { background:#334e60; }
QPushButton:pressed { background:#152733; }
QPushButton#save { background:#77e6bf; border-color:#77e6bf; color:#101c25; min-width:94px; }
QPushButton#save:hover { background:#a2f5d8; }
QPushButton#save:pressed { background:#50caa3; }
QLineEdit:focus, QComboBox:focus, QPushButton:focus { border-color:#77e6bf; }
QPushButton#save:focus { border-color:white; }
QAbstractItemView { background:#192a35; selection-background-color:#77e6bf; selection-color:#101c25; }
QListWidget { background:transparent; border:none; }
QListWidget::item, QMenu::item { padding:9px 14px; border-radius:6px; }
QMenu { padding:6px; border:1px solid #476071; }
QMenu::item { padding:8px 32px; }
QMenu::separator { height:1px; background:#344854; margin:5px 10px; }
QMenu::item:disabled { color:#adc3cf; }
QListWidget::item:hover { background:#334e60; }
QListWidget::item:selected, QMenu::item:selected { background:#77e6bf; color:#101c25; }
QCheckBox { spacing:12px; padding:4px 0; }
QCheckBox:hover, QCheckBox:focus { color:#77e6bf; }
QCheckBox::indicator { width:36px; height:20px; background:transparent; border:none; }
"""


class Switch(QCheckBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        on = self.isChecked()
        y = self.height() / 2 - 10
        painter.setBrush(QColor(MINT if on else "#617987"))
        painter.drawRoundedRect(QRectF(0, y, 36, 20), 10, 10)
        painter.setBrush(QColor(INK if on else "white"))
        painter.drawEllipse(QRectF(19 if on else 3, y + 3, 14, 14))
