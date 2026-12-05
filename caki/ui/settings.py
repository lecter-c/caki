"""Turkish Settings dialog for Çakı (hotkey, DWG version, compression, clipboard, external tools, context menu)."""

from __future__ import annotations

import webbrowser

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from caki.ui.theme import STYLE, Switch
from caki.config import AppConfig
from caki.platform.windows import (
    is_context_menu_registered,
    is_startup_enabled,
    register_context_menu,
    set_startup_enabled,
    unregister_context_menu,
)
from caki.tools import ToolStatus, detect_external_tools


class SettingsDialog(QDialog):
    config_saved = Signal(object)  # AppConfig

    def __init__(self, config: AppConfig, tools: dict[str, ToolStatus], parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Çakı — Ayarlar")
        self.setMinimumWidth(680)
        self.setStyleSheet(STYLE)
        self._config = config
        self._tools = tools
        self._tool_edits: dict[str, QLineEdit] = {}
        self._tool_badges: dict[str, QLabel] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(14)
        title = QLabel("Ayarlar", objectName="heading")
        root.addWidget(title)
        tabs = QTabWidget(self)
        tabs.addTab(self._build_general_tab(), "Genel")
        tabs.addTab(self._build_tools_tab(), "Harici araçlar")
        root.addWidget(tabs)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Kaydet")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("İptal")
        buttons.button(QDialogButtonBox.StandardButton.Save).setObjectName("save")
        buttons.accepted.connect(self._on_save)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _build_general_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setContentsMargins(24, 20, 24, 20)
        form.setVerticalSpacing(10)
        form.setHorizontalSpacing(32)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.addRow(QLabel("Dönüşüm tercihleri", objectName="section"))

        self.hotkey_edit = QLineEdit(self._config.hotkey)
        self.hotkey_edit.setPlaceholderText("Örn: Alt+Q, Ctrl+Shift+Space")
        form.addRow("Çark kısayolu", self.hotkey_edit)
        form.addRow("", QLabel("Dosya Gezgini ve masaüstünde geçerli.", objectName="hint"))

        self.dwg_combo = QComboBox()
        self.dwg_combo.addItems(["ACAD2018", "ACAD2013", "ACAD2010", "ACAD2007"])
        idx = self.dwg_combo.findText(self._config.dwg_version)
        if idx >= 0:
            self.dwg_combo.setCurrentIndex(idx)
        form.addRow("DWG sürümü", self.dwg_combo)

        self.quality_combo = QComboBox()
        self.quality_combo.addItem("Yüksek Kalite", "high")
        self.quality_combo.addItem("Dengeli (Mail / WhatsApp)", "balanced")
        self.quality_combo.addItem("Maksimum Sıkıştırma", "small")
        q_idx = self.quality_combo.findData(self._config.compression_quality)
        if q_idx >= 0:
            self.quality_combo.setCurrentIndex(q_idx)
        form.addRow("Sıkıştırma profili", self.quality_combo)

        form.addRow("", QLabel("PDF, render ve video için geçerli.", objectName="hint"))
        form.addRow(QLabel("Windows ve pano", objectName="section"))
        self.clipboard_chk = Switch("Dönüşüm bitince sonucu panoya kopyala")
        self.clipboard_chk.setChecked(self._config.auto_copy_clipboard)
        form.addRow(self.clipboard_chk)

        self.context_menu_chk = Switch("Windows sağ tık menüsüne 'Çakı ile Dönüştür' ekle")
        self.context_menu_chk.setChecked(is_context_menu_registered())
        form.addRow(self.context_menu_chk)

        self.startup_chk = Switch("Windows açıldığında Çakı'yı otomatik başlat")
        self.startup_chk.setChecked(is_startup_enabled())
        form.addRow(self.startup_chk)

        self.updates_chk = Switch("Açılışta yeni sürüm kontrol et (GitHub)")
        self.updates_chk.setChecked(self._config.auto_check_updates)
        form.addRow(self.updates_chk)

        return w

    def _build_tools_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)
        layout.addWidget(QLabel("Dönüşüm araçları", objectName="section"))
        info = QLabel("Dönüşümler bilgisayarında yapılır. Çakı bir aracı bulamazsa program dosyasını seç veya aracı indir.", objectName="hint")
        info.setWordWrap(True)
        layout.addWidget(info)

        form = QFormLayout()
        form.setSpacing(12)
        for key in ("ffmpeg", "oda", "autocad", "libreoffice", "word"):
            st = self._tools.get(key)
            if not st:
                continue
            row = QHBoxLayout()
            badge = QLabel("Kurulu" if st.available else "Bulunamadı")
            badge.setStyleSheet(
                "color: #77e6bf; font-weight: bold;" if st.available else "color: #ffc88a; font-weight: bold;"
            )
            self._tool_badges[key] = badge
            badge.setMinimumWidth(88)
            row.addWidget(badge)

            if key != "word":
                edit = QLineEdit(self._config.tool_paths.get(key, st.path or ""))
                edit.setPlaceholderText("Otomatik tespit")
                self._tool_edits[key] = edit
                edit.setAccessibleName(st.label + " dosya yolu")
                row.addWidget(edit, 1)

                browse = QPushButton("Seç...")
                browse.clicked.connect(lambda _=False, k=key: self._browse_tool(k))
                row.addWidget(browse)

            if st.download_url:
                dl = QPushButton("İndir")
                dl.clicked.connect(lambda _=False, url=st.download_url: webbrowser.open(url))
                row.addWidget(dl)

            form.addRow(f"{st.label}:", row)

        layout.addLayout(form)
        refresh_btn = QPushButton("Araçları Yeniden Tara")
        refresh_btn.clicked.connect(self._rescan_tools)
        layout.addStretch()
        layout.addWidget(refresh_btn)
        return w

    def _browse_tool(self, key: str) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Araç Çalıştırılabilir Dosyasını Seç", "", "Programlar (*.exe);;Tümü (*.*)"
        )
        if path and key in self._tool_edits:
            self._tool_edits[key].setText(path)
            self._rescan_tools()

    def _rescan_tools(self) -> None:
        overrides = {k: e.text().strip() for k, e in self._tool_edits.items() if e.text().strip()}
        self._tools = detect_external_tools(overrides)
        for k, st in self._tools.items():
            badge = self._tool_badges.get(k)
            if badge:
                badge.setText("Kurulu" if st.available else "Bulunamadı")
                badge.setStyleSheet(
                    "color: #77e6bf; font-weight: bold;" if st.available else "color: #ffc88a; font-weight: bold;"
                )

    def _on_save(self) -> None:
        self._config.hotkey = self.hotkey_edit.text().strip() or "Alt+Q"
        self._config.dwg_version = self.dwg_combo.currentText()
        self._config.compression_quality = str(self.quality_combo.currentData())
        self._config.auto_copy_clipboard = self.clipboard_chk.isChecked()
        self._config.auto_check_updates = self.updates_chk.isChecked()
        self._config.tool_paths = {
            k: e.text().strip() for k, e in self._tool_edits.items() if e.text().strip()
        }

        if self.context_menu_chk.isChecked():
            register_context_menu()
        else:
            unregister_context_menu()

        set_startup_enabled(self.startup_chk.isChecked())
        self.config_saved.emit(self._config)
        self.accept()
