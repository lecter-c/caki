"""System tray icon, recent conversion history menu, and toast notifications."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from caki.config import HistoryEntry
from caki.platform.windows import (
    copy_files_to_clipboard,
    copy_image_to_clipboard,
    open_in_explorer,
)


from caki.ui.theme import STYLE, INK, MINT


def create_caki_icon() -> QIcon:
    pix = QPixmap(64, 64)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setBrush(QColor(MINT))
    p.setPen(QPen(QColor(INK), 4))
    p.drawEllipse(4, 4, 56, 56)
    p.setPen(QColor(INK))
    p.setFont(QFont("Segoe UI", 26, QFont.Weight.Bold))
    p.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, "Ç")
    p.end()
    return QIcon(pix)


class CakiTray(QSystemTrayIcon):
    open_settings_requested = Signal()
    toggle_dropzone_requested = Signal()
    check_updates_requested = Signal()
    quit_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(create_caki_icon(), parent)
        self.setToolTip("Çakı — Hızlı Dosya Dönüştürücü")
        self._menu = QMenu()
        self._menu.setStyleSheet(STYLE)
        self._history_menu = QMenu("Son Dönüşümler", self._menu)
        self._rebuild_menu([])
        self.setContextMenu(self._menu)

    def refresh_history(self, entries: list[HistoryEntry]) -> None:
        self._rebuild_menu(entries)

    def _rebuild_menu(self, entries: list[HistoryEntry]) -> None:
        self._menu.clear()
        self._history_menu.clear()

        title = QAction("Çakı (Aktif)", self._menu)
        title.setEnabled(False)
        self._menu.addAction(title)
        self._menu.addSeparator()

        if not entries:
            empty = QAction("Henüz dönüşüm yok", self._history_menu)
            empty.setEnabled(False)
            self._history_menu.addAction(empty)
        else:
            for entry in entries:
                src_name = Path(entry.source).name if entry.source else "Dosya"
                sub = QMenu(f"{src_name} → {entry.action}", self._history_menu)
                target = Path(entry.output_dir) if entry.output_dir else (Path(entry.outputs[0]) if entry.outputs else None)

                if target is not None:
                    act_open = QAction("Klasörde Aç", sub)
                    act_open.triggered.connect(lambda _=False, t=target: open_in_explorer(t))
                    sub.addAction(act_open)

                    act_copy = QAction("Panoya Kopyala", sub)
                    act_copy.triggered.connect(lambda _=False, e=entry: self._copy_entry(e))
                    sub.addAction(act_copy)
                self._history_menu.addMenu(sub)

        self._menu.addMenu(self._history_menu)

        act_drop = QAction("Sürükle-Bırak Cebi", self._menu)
        act_drop.triggered.connect(self.toggle_dropzone_requested.emit)
        self._menu.addAction(act_drop)

        act_settings = QAction("Ayarlar...", self._menu)
        act_settings.triggered.connect(self.open_settings_requested.emit)
        self._menu.addAction(act_settings)

        act_update = QAction("Güncellemeleri Kontrol Et", self._menu)
        act_update.triggered.connect(self.check_updates_requested.emit)
        self._menu.addAction(act_update)

        self._menu.addSeparator()

        act_quit = QAction("Çıkış", self._menu)
        act_quit.triggered.connect(self.quit_requested.emit)
        self._menu.addAction(act_quit)

    def _copy_entry(self, entry: HistoryEntry) -> None:
        if entry.output_dir:
            copy_files_to_clipboard([Path(entry.output_dir)])
            return
        outs = [Path(p) for p in entry.outputs if Path(p).exists()]
        if len(outs) == 1 and outs[0].suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".bmp"}:
            copy_image_to_clipboard(outs[0])
        elif outs:
            copy_files_to_clipboard(outs)

    def notify(self, title: str, message: str, error: bool = False) -> None:
        icon = QSystemTrayIcon.MessageIcon.Warning if error else QSystemTrayIcon.MessageIcon.Information
        self.showMessage(title, message, icon, 3500)
