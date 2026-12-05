"""Main Çakı application controller wiring IPC, hotkey, wheel, worker, tray, and settings."""

from __future__ import annotations

import sys
import threading
import webbrowser
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, QPointF, QTimer, Signal
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QApplication, QMessageBox

from caki import __version__
from caki.config import AppConfig, HistoryEntry, load_config, save_config
from caki.converters.base import ConversionRequest, ConversionResult
from caki.converters.cad import CadConverter
from caki.converters.image import ImageConverter
from caki.converters.media import MediaConverter
from caki.converters.mesh3d import Mesh3DConverter
from caki.converters.pdf_doc import PdfDocConverter
from caki.converters.registry import ConversionRegistry
from caki.ipc import SingleInstanceIPC
from caki.platform.hotkey import HybridHotkeyListener, classify_press_mode
from caki.platform.windows import (
    copy_files_to_clipboard,
    copy_image_to_clipboard,
    get_selected_explorer_files,
)
from caki.tools import detect_external_tools
from caki.ui.dropzone import DropZoneWindow
from caki.ui.quick_picker import QuickPicker
from caki.ui.settings import SettingsDialog
from caki.ui.tray import CakiTray
from caki.ui.wheel import RadialWheel
from caki.updater import (
    UpdateInfo,
    check_for_update,
    download_and_launch_updater,
    get_install_dir,
)
from caki.worker import ConversionWorkerManager


def build_default_registry() -> ConversionRegistry:
    reg = ConversionRegistry()
    reg.register(CadConverter())
    reg.register(ImageConverter())
    reg.register(PdfDocConverter())
    reg.register(MediaConverter())
    reg.register(Mesh3DConverter())
    return reg


class CakiApp(QObject):
    _update_checked = Signal(object, bool)  # UpdateInfo | None, manual
    _update_applied = Signal(bool, str)

    def __init__(self, qt_app: QApplication, initial_files: list[Path] | None = None) -> None:
        super().__init__(qt_app)
        self.qt_app = qt_app
        self.config: AppConfig = load_config()
        self.tools = detect_external_tools(self.config.tool_paths)
        self.registry = build_default_registry()
        self.worker = ConversionWorkerManager(self.registry, self)

        self.ipc = SingleInstanceIPC(parent=self)
        self.ipc.files_received.connect(self._on_ipc_files)

        self.wheel = RadialWheel()
        self.wheel.action_selected.connect(self._on_action_selected)
        self.wheel.more_requested.connect(self._on_more_requested)

        self.picker = QuickPicker()
        self.picker.action_selected.connect(self._on_action_selected)

        self.dropzone = DropZoneWindow()
        self.dropzone.files_dropped.connect(self._on_dropzone_files)

        self.tray = CakiTray(self)
        self.tray.refresh_history(self.config.recent_history)
        self.tray.open_settings_requested.connect(self._open_settings)
        self.tray.toggle_dropzone_requested.connect(self._toggle_dropzone)
        self.tray.check_updates_requested.connect(lambda: self._start_update_check(manual=True))
        self.tray.quit_requested.connect(self.quit)

        self._update_checked.connect(self._on_update_checked)
        self._update_applied.connect(self._on_update_applied)

        self.hotkey = HybridHotkeyListener(self.config.hotkey, self)
        self.hotkey.pressed_in_explorer.connect(self._on_hotkey_pressed)
        self.hotkey.released.connect(self._on_hotkey_released)

        self.worker.job_started.connect(
            lambda summary: self.tray.notify("Çakı", f"Dönüştürülüyor: {summary}")
        )
        self.worker.job_finished.connect(self._on_job_finished)

        self._active_sources: list[Path] = []
        self._initial_files = initial_files or []

    def start(self) -> bool:
        if not self.ipc.start_server():
            return False
        self.tray.show()
        self.hotkey.start()
        if self._initial_files:
            self._open_wheel_for_files(self._initial_files, QPointF(QCursor.pos()), mode="click")
        else:
            self.tray.notify(
                "Çakı Hazır",
                f"Explorer'da dosya seçip {self.config.hotkey} tuşuna basın veya sağ tıklayın.",
            )
        if self.config.auto_check_updates:
            QTimer.singleShot(5000, lambda: self._start_update_check(manual=False))
        return True

    def quit(self) -> None:
        self.hotkey.stop()
        self.ipc.close()
        self.tray.hide()
        self.qt_app.quit()

    def _on_ipc_files(self, paths: list[Path]) -> None:
        valid = [p for p in paths if p.is_file()]
        if valid:
            self._open_wheel_for_files(valid, QPointF(QCursor.pos()), mode="click")

    def _on_dropzone_files(self, paths: list[Path], pos: QPointF) -> None:
        if paths:
            self._open_wheel_for_files(paths, pos, mode="click")

    def _on_hotkey_pressed(self) -> None:
        files = get_selected_explorer_files()
        if not files:
            self.tray.notify("Çakı", "Seçili dosya bulunamadı.")
            return
        self._open_wheel_for_files(files, QPointF(QCursor.pos()), mode="hold")

    def _on_hotkey_released(self, hold_ms: int) -> None:
        if not self.wheel.isVisible():
            return
        mode = classify_press_mode(hold_ms)
        if mode == "hold":
            self.wheel.complete_hold_selection()
        else:
            self.wheel.set_mode("click")

    def _open_wheel_for_files(self, files: list[Path], pos: QPointF, mode: str) -> None:
        plan = self.registry.plan_wheel(files, favorites=self.config.favorite_slices)
        if not plan.primary:
            self.tray.notify(
                "Çakı",
                "Seçili dosya(lar) için uygun ortak dönüştürme bulunamadı.",
                error=True,
            )
            return
        self._active_sources = list(files)
        self.wheel.open_for_plan(plan, center_global=pos, mode=mode)

    def _on_more_requested(self, overflow_actions: list, pos: QPointF) -> None:
        self.picker.open_for_actions(overflow_actions, pos)

    def _on_action_selected(self, action_id: str) -> None:
        if not self._active_sources:
            return
        self.tools = detect_external_tools(self.config.tool_paths)
        req = ConversionRequest(
            sources=list(self._active_sources),
            action_id=action_id,
            config=self.config,
            tools=self.tools,
        )
        self.worker.submit(req)

    def _on_job_finished(self, result: ConversionResult, req: ConversionRequest) -> None:
        if not result.success:
            self.tray.notify("Çakı — Hata", result.message or "Dönüştürme başarısız.", error=True)
            return

        entry = HistoryEntry(
            source=str(req.sources[0]),
            outputs=[str(p) for p in result.outputs],
            action=req.action_id,
            timestamp=datetime.now().isoformat(timespec="seconds"),
            output_dir=str(result.output_dir) if result.output_dir else None,
        )
        self.config.add_history(entry)
        save_config(self.config)
        self.tray.refresh_history(self.config.recent_history)

        if self.config.auto_copy_clipboard:
            if result.output_dir:
                copy_files_to_clipboard([result.output_dir])
            elif len(result.outputs) == 1 and result.outputs[0].suffix.lower() in {
                ".png",
                ".jpg",
                ".jpeg",
                ".webp",
                ".bmp",
            }:
                copy_image_to_clipboard(result.outputs[0])
            elif result.outputs:
                copy_files_to_clipboard(result.outputs)

        self.tray.notify("Çakı — Tamamlandı", result.message)

    def _toggle_dropzone(self) -> None:
        if self.dropzone.isVisible():
            self.dropzone.hide()
        else:
            self.dropzone.show()
            self.dropzone.raise_()

    def _open_settings(self) -> None:
        self.tools = detect_external_tools(self.config.tool_paths)
        dlg = SettingsDialog(self.config, self.tools)
        dlg.config_saved.connect(self._on_config_saved)
        dlg.exec()

    def _on_config_saved(self, cfg: AppConfig) -> None:
        self.config = cfg
        save_config(self.config)
        self.tools = detect_external_tools(self.config.tool_paths)
        self.hotkey.set_shortcut(self.config.hotkey)
        self.tray.notify("Çakı", "Ayarlar kaydedildi.")

    def _start_update_check(self, manual: bool = False) -> None:
        def _worker() -> None:
            info = check_for_update(__version__)
            self._update_checked.emit(info, manual)

        threading.Thread(target=_worker, name="CakiUpdateCheck", daemon=True).start()

    def _on_update_checked(self, info: UpdateInfo | None, manual: bool) -> None:
        if info is None:
            if manual:
                self.tray.notify("Çakı", f"Çakı güncel (v{__version__}).")
            return

        reply = QMessageBox.question(
            None,
            "Çakı — Yeni Sürüm Mevcut",
            f"Yeni sürüm bulundu: v{info.version} (mevcut: v{__version__})\n\n"
            "Şimdi otomatik olarak indirip güncellemek ister misiniz?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        install_dir = get_install_dir()
        if install_dir is None or not info.download_url:
            webbrowser.open(info.html_url)
            return

        self.tray.notify("Çakı", f"v{info.version} indiriliyor, lütfen bekleyin...")

        def _dl() -> None:
            ok, msg = download_and_launch_updater(info, install_dir)
            self._update_applied.emit(ok, msg)

        threading.Thread(target=_dl, name="CakiUpdateDownload", daemon=True).start()

    def _on_update_applied(self, ok: bool, message: str) -> None:
        if ok:
            self.tray.notify("Çakı Güncelleniyor", message)
            QTimer.singleShot(400, self.quit)
        else:
            self.tray.notify("Çakı — Güncelleme Hatası", message, error=True)


def run_app(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    cli_files = [str(Path(a).resolve()) for a in args if not a.startswith("-") and Path(a).is_file()]

    # If another Çakı instance is already running, hand off files and exit immediately
    if SingleInstanceIPC.try_send_to_running(cli_files):
        return 0

    qt_app = QApplication(sys.argv)
    qt_app.setQuitOnLastWindowClosed(False)
    qt_app.setApplicationName("Çakı")

    controller = CakiApp(qt_app, initial_files=[Path(p) for p in cli_files])
    if not controller.start():
        # Lost cold-start mutex race to another instance: forward files and exit
        SingleInstanceIPC.try_send_to_running(cli_files)
        return 0
    return qt_app.exec()
