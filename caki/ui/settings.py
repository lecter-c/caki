"""Turkish Settings dialog for Çakı (hotkey, DWG version, compression, clipboard, external tools, context menu)."""

from __future__ import annotations

import webbrowser

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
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
        self.setMinimumWidth(520)
        self._config = config
        self._tools = tools
        self._tool_edits: dict[str, QLineEdit] = {}
        self._tool_badges: dict[str, QLabel] = {}

        root = QVBoxLayout(self)
        tabs = QTabWidget(self)
        tabs.addTab(self._build_general_tab(), "Genel ve Kısayol")
        tabs.addTab(self._build_tools_tab(), "Harici Araçlar")
        root.addWidget(tabs)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Kaydet")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("İptal")
        buttons.accepted.connect(self._on_save)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _build_general_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)

        self.hotkey_edit = QLineEdit(self._config.hotkey)
        self.hotkey_edit.setPlaceholderText("Örn: Alt+Q, Ctrl+Shift+Space")
        form.addRow("Çark Kısayolu (yalnızca Explorer/Masaüstü):", self.hotkey_edit)

        self.dwg_combo = QComboBox()
        self.dwg_combo.addItems(["ACAD2018", "ACAD2013", "ACAD2010", "ACAD2007"])
        idx = self.dwg_combo.findText(self._config.dwg_version)
        if idx >= 0:
            self.dwg_combo.setCurrentIndex(idx)
        form.addRow("Varsayılan DWG Sürümü:", self.dwg_combo)

        self.quality_combo = QComboBox()
        self.quality_combo.addItem("Yüksek Kalite", "high")
        self.quality_combo.addItem("Dengeli (Mail / WhatsApp)", "balanced")
        self.quality_combo.addItem("Maksimum Sıkıştırma", "small")
        q_idx = self.quality_combo.findData(self._config.compression_quality)
        if q_idx >= 0:
            self.quality_combo.setCurrentIndex(q_idx)
        form.addRow("Sıkıştırma Profili (PDF / Render / Video):", self.quality_combo)

        self.clipboard_chk = QCheckBox("Dönüşüm bitince sonucu otomatik panoya kopyala (Ctrl+V hazır)")
        self.clipboard_chk.setChecked(self._config.auto_copy_clipboard)
        form.addRow("", self.clipboard_chk)

        self.context_menu_chk = QCheckBox("Windows sağ tık menüsüne 'Çakı ile Dönüştür' ekle")
        self.context_menu_chk.setChecked(is_context_menu_registered())
        form.addRow("", self.context_menu_chk)

        self.startup_chk = QCheckBox("Windows açıldığında Çakı'yı otomatik başlat")
        self.startup_chk.setChecked(is_startup_enabled())
        form.addRow("", self.startup_chk)

        return w

    def _build_tools_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        info = QLabel(
            "Çakı tüm dönüşümleri %100 çevrimdışı yapar. Aşağıdaki harici motorlar "
            "otomatik tespit edilir; istersen yolunu elle gösterebilir veya indirebilirsin:"
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        form = QFormLayout()
        for key in ("ffmpeg", "oda", "autocad", "libreoffice", "word"):
            st = self._tools.get(key)
            if not st:
                continue
            row = QHBoxLayout()
            badge = QLabel("Kurulu" if st.available else "Bulunamadı")
            badge.setStyleSheet(
                "color: #2ecc71; font-weight: bold;" if st.available else "color: #e67e22; font-weight: bold;"
            )
            self._tool_badges[key] = badge
            row.addWidget(badge)

            if key != "word":
                edit = QLineEdit(self._config.tool_paths.get(key, st.path or ""))
                edit.setPlaceholderText("Otomatik tespit")
                self._tool_edits[key] = edit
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
                    "color: #2ecc71; font-weight: bold;" if st.available else "color: #e67e22; font-weight: bold;"
                )

    def _on_save(self) -> None:
        self._config.hotkey = self.hotkey_edit.text().strip() or "Alt+Q"
        self._config.dwg_version = self.dwg_combo.currentText()
        self._config.compression_quality = str(self.quality_combo.currentData())
        self._config.auto_copy_clipboard = self.clipboard_chk.isChecked()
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
