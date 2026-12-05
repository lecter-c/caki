"""Global hybrid hotkey listener (click < 250ms vs. hold >= 250ms) with Explorer foreground guard."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wintypes
import threading
import time
from dataclasses import dataclass

from PySide6.QtCore import QObject, Signal

from caki.platform.windows import is_explorer_or_desktop_foreground

HOLD_THRESHOLD_MS = 250

WH_KEYBOARD_LL = 13
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
WM_QUIT = 0x0012

VK_CONTROL = 0x11
VK_LCONTROL = 0xA2
VK_RCONTROL = 0xA3
VK_MENU = 0x12
VK_LMENU = 0xA4
VK_RMENU = 0xA5
VK_SHIFT = 0x10
VK_LSHIFT = 0xA0
VK_RSHIFT = 0xA1

SPECIAL_VK: dict[str, int] = {
    "SPACE": 0x20,
    "TAB": 0x09,
    "ESC": 0x1B,
    "ESCAPE": 0x1B,
    "ENTER": 0x0D,
    "RETURN": 0x0D,
    "F1": 0x70,
    "F2": 0x71,
    "F3": 0x72,
    "F4": 0x73,
    "F5": 0x74,
    "F6": 0x75,
    "F7": 0x76,
    "F8": 0x77,
    "F9": 0x78,
    "F10": 0x79,
    "F11": 0x7A,
    "F12": 0x7B,
}

LRESULT = ctypes.c_ssize_t
HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

_user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
_user32.GetAsyncKeyState.restype = ctypes.c_short
_user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
_user32.SetWindowsHookExW.restype = wintypes.HHOOK
_user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
_user32.UnhookWindowsHookEx.restype = wintypes.BOOL
_user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
_user32.CallNextHookEx.restype = LRESULT
_user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
_user32.GetMessageW.restype = wintypes.BOOL
_user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
_user32.TranslateMessage.restype = wintypes.BOOL
_user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
_user32.DispatchMessageW.restype = LRESULT
_user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
_user32.PostThreadMessageW.restype = wintypes.BOOL
_kernel32.GetCurrentThreadId.argtypes = []
_kernel32.GetCurrentThreadId.restype = wintypes.DWORD


@dataclass(frozen=True)
class ParsedHotkey:
    ctrl: bool
    alt: bool
    shift: bool
    vk: int


def parse_hotkey(shortcut: str) -> ParsedHotkey:
    parts = [p.strip().upper() for p in shortcut.split("+") if p.strip()]
    ctrl = "CTRL" in parts or "CONTROL" in parts
    alt = "ALT" in parts
    shift = "SHIFT" in parts
    key_tokens = [p for p in parts if p not in ("CTRL", "CONTROL", "ALT", "SHIFT")]
    if not key_tokens:
        return ParsedHotkey(ctrl=False, alt=True, shift=False, vk=ord("Q"))
    token = key_tokens[-1]
    if token in SPECIAL_VK:
        vk = SPECIAL_VK[token]
    elif len(token) == 1 and token.isascii() and token.isalnum():
        vk = ord(token)
    else:
        vk = ord("Q")
    return ParsedHotkey(ctrl=ctrl, alt=alt, shift=shift, vk=vk)


def classify_press_mode(hold_ms: int) -> str:
    return "hold" if hold_ms >= HOLD_THRESHOLD_MS else "click"


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wintypes.DWORD),
        ("scanCode", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


def _is_key_down(vk: int) -> bool:
    return bool(_user32.GetAsyncKeyState(vk) & 0x8000)


class HybridHotkeyListener(QObject):
    """Listens for a global shortcut only when Windows Explorer / Desktop is focused."""

    pressed_in_explorer = Signal()
    released = Signal(int)  # hold duration in ms

    def __init__(self, shortcut: str = "Alt+Q", parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._lock = threading.Lock()
        self._hotkey = parse_hotkey(shortcut)
        self._thread: threading.Thread | None = None
        self._thread_id: int | None = None
        self._active_down = False
        self._down_ts = 0.0
        self._hook_proc_ref = None

    def set_shortcut(self, shortcut: str) -> None:
        with self._lock:
            self._hotkey = parse_hotkey(shortcut)
            self._active_down = False

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._run_loop, name="CakiHotkeyHook", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._thread_id:
            _user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        self._thread = None
        self._thread_id = None

    def _modifiers_match(self, hk: ParsedHotkey) -> bool:
        return (
            _is_key_down(VK_CONTROL) == hk.ctrl
            and _is_key_down(VK_MENU) == hk.alt
            and _is_key_down(VK_SHIFT) == hk.shift
        )

    def _is_release_vk(self, hk: ParsedHotkey, vk: int) -> bool:
        if vk == hk.vk:
            return True
        if hk.alt and vk in (VK_MENU, VK_LMENU, VK_RMENU):
            return True
        if hk.ctrl and vk in (VK_CONTROL, VK_LCONTROL, VK_RCONTROL):
            return True
        if hk.shift and vk in (VK_SHIFT, VK_LSHIFT, VK_RSHIFT):
            return True
        return False

    def _run_loop(self) -> None:
        self._thread_id = int(_kernel32.GetCurrentThreadId())

        def _callback(nCode: int, wParam: int, lParam: int) -> int:
            if nCode >= 0:
                kb = ctypes.cast(lParam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                vk = int(kb.vkCode)
                with self._lock:
                    hk = self._hotkey
                    active = self._active_down
                if wParam in (WM_KEYDOWN, WM_SYSKEYDOWN):
                    if vk == hk.vk and self._modifiers_match(hk):
                        if not active and is_explorer_or_desktop_foreground():
                            with self._lock:
                                self._active_down = True
                                self._down_ts = time.perf_counter()
                            self.pressed_in_explorer.emit()
                            return 1  # consume only when Explorer/Desktop is active
                        elif active:
                            return 1  # suppress auto-repeat while held
                elif wParam in (WM_KEYUP, WM_SYSKEYUP):
                    if active and self._is_release_vk(hk, vk):
                        with self._lock:
                            hold_ms = int((time.perf_counter() - self._down_ts) * 1000)
                            self._active_down = False
                        self.released.emit(hold_ms)
                        if vk == hk.vk:
                            return 1
            return int(_user32.CallNextHookEx(None, nCode, wParam, lParam))

        self._hook_proc_ref = HOOKPROC(_callback)
        hook = _user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._hook_proc_ref, None, 0)
        if not hook:
            return
        try:
            msg = wintypes.MSG()
            while _user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                _user32.TranslateMessage(ctypes.byref(msg))
                _user32.DispatchMessageW(ctypes.byref(msg))
        finally:
            _user32.UnhookWindowsHookEx(hook)
