"""Windows Explorer selection, foreground guard, clipboard, HKCU context menu, and startup."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wintypes
import subprocess
import sys
import winreg
from pathlib import Path

from PySide6.QtCore import QMimeData, QUrl
from PySide6.QtGui import QGuiApplication, QImage

EXPLORER_CLASSES = {"CabinetWClass", "ExploreWClass", "Progman", "WorkerW"}
CONTEXT_MENU_KEY = r"Software\Classes\*\shell\CakiConvert"
STARTUP_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
STARTUP_VALUE_NAME = "Caki"

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_user32.GetForegroundWindow.argtypes = []
_user32.GetForegroundWindow.restype = wintypes.HWND
_user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
_user32.GetClassNameW.restype = ctypes.c_int


def is_explorer_class_name(class_name: str) -> bool:
    return class_name in EXPLORER_CLASSES


def get_foreground_hwnd() -> int:
    return int(_user32.GetForegroundWindow() or 0)


def get_window_class_name(hwnd: int) -> str:
    buf = ctypes.create_unicode_buffer(256)
    _user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def is_explorer_or_desktop_foreground() -> bool:
    hwnd = get_foreground_hwnd()
    if not hwnd:
        return False
    return is_explorer_class_name(get_window_class_name(hwnd))


def get_selected_explorer_files() -> list[Path]:
    """Return currently selected file paths from the active Windows Explorer or Desktop window."""
    try:
        import pythoncom
        import win32com.client
    except ImportError:
        return []

    hwnd = get_foreground_hwnd()
    cls_name = get_window_class_name(hwnd)
    if not is_explorer_class_name(cls_name):
        return []

    com_inited = False
    try:
        try:
            pythoncom.CoInitialize()
            com_inited = True
        except Exception:
            # Already initialized on this thread with a different apartment model
            pass

        shell = win32com.client.Dispatch("Shell.Application")
        windows = shell.Windows()
        selected: list[Path] = []

        # 1. Match active Explorer window by HWND (Windows 11 tabs share HWND; scan all matching tabs)
        for i in range(windows.Count):
            try:
                win = windows.Item(i)
                if win is None or int(win.HWND) != hwnd:
                    continue
                items = win.Document.SelectedItems()
                tab_files = [
                    Path(items.Item(j).Path)
                    for j in range(items.Count)
                    if Path(items.Item(j).Path).is_file()
                ]
                if tab_files:
                    return tab_files
            except Exception:
                continue

        # 2. Desktop fallback (Progman / WorkerW) using SWC_DESKTOP (8)
        if cls_name in ("Progman", "WorkerW"):
            try:
                desktop_win = windows.FindWindowSW(0, 0, 8, 0, 1)
                if desktop_win is not None:
                    items = desktop_win.Document.SelectedItems()
                    for j in range(items.Count):
                        p = Path(items.Item(j).Path)
                        if p.is_file():
                            selected.append(p)
                    return selected
            except Exception:
                pass
        return selected
    finally:
        if com_inited:
            pythoncom.CoUninitialize()


def copy_files_to_clipboard(paths: list[Path]) -> bool:
    cb = QGuiApplication.clipboard()
    if cb is None or not paths:
        return False
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(p.resolve())) for p in paths])
    cb.setMimeData(mime)
    return True


def copy_image_to_clipboard(path: Path) -> bool:
    cb = QGuiApplication.clipboard()
    if cb is None or not path.is_file():
        return False
    img = QImage(str(path))
    if img.isNull():
        return copy_files_to_clipboard([path])
    mime = QMimeData()
    mime.setImageData(img)
    mime.setUrls([QUrl.fromLocalFile(str(path.resolve()))])
    cb.setMimeData(mime)
    return True


def open_in_explorer(target: Path) -> None:
    resolved = target.resolve()
    if resolved.is_dir():
        subprocess.Popen(["explorer", str(resolved)])
    elif resolved.is_file():
        subprocess.Popen(["explorer", f"/select,{resolved}"])


def format_context_menu_command(executable: str, args: list[str] | None = None) -> str:
    parts = [f'"{executable}"']
    for a in args or []:
        parts.append(f'"{a}"' if " " in a else a)
    parts.append('"%1"')
    return " ".join(parts)


def default_launch_command() -> str:
    exe = Path(sys.executable)
    if getattr(sys, "frozen", False):
        return format_context_menu_command(str(exe))
    pythonw = exe.with_name("pythonw.exe")
    runner = str(pythonw if pythonw.exists() else exe)
    return format_context_menu_command(runner, ["-m", "caki"])


def default_startup_command() -> str:
    exe = Path(sys.executable)
    if getattr(sys, "frozen", False):
        return f'"{exe}"'
    pythonw = exe.with_name("pythonw.exe")
    runner = str(pythonw if pythonw.exists() else exe)
    return f'"{runner}" -m caki'


def register_context_menu(command: str | None = None) -> None:
    cmd = command or default_launch_command()
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CONTEXT_MENU_KEY) as key:
        winreg.SetValueEx(key, "", 0, winreg.REG_SZ, "Çakı ile Dönüştür")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, f"{CONTEXT_MENU_KEY}\\command") as cmd_key:
        winreg.SetValueEx(cmd_key, "", 0, winreg.REG_SZ, cmd)


def unregister_context_menu() -> None:
    for sub in (f"{CONTEXT_MENU_KEY}\\command", CONTEXT_MENU_KEY):
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, sub)
        except OSError:
            pass


def is_context_menu_registered() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, f"{CONTEXT_MENU_KEY}\\command"):
            return True
    except OSError:
        return False


def set_startup_enabled(enabled: bool, command: str | None = None) -> None:
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, STARTUP_RUN_KEY) as key:
        if enabled:
            winreg.SetValueEx(key, STARTUP_VALUE_NAME, 0, winreg.REG_SZ, command or default_startup_command())
        else:
            try:
                winreg.DeleteValue(key, STARTUP_VALUE_NAME)
            except OSError:
                pass


def is_startup_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_RUN_KEY) as key:
            winreg.QueryValueEx(key, STARTUP_VALUE_NAME)
            return True
    except OSError:
        return False
