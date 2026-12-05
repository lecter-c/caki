"""Single-instance localhost TCP IPC with Win32 mutex election and 150 ms multi-select debounce."""

from __future__ import annotations

import ctypes
import json
import socket
import socketserver
import tempfile
import threading
import time
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal

DEFAULT_SERVER_NAME = "caki_single_instance_v1"

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
_kernel32.CreateMutexW.restype = ctypes.c_void_p
_kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
_kernel32.CloseHandle.restype = ctypes.c_bool
ERROR_ALREADY_EXISTS = 183


def _port_file(server_name: str) -> Path:
    return Path(tempfile.gettempdir()) / f"{server_name}.port"


class _ThreadedTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


class SingleInstanceIPC(QObject):
    """Receives file paths from secondary context-menu invocations and coalesces bursts."""

    files_received = Signal(list)  # list[Path]
    _paths_arrived = Signal(list)  # internal cross-thread signal -> main thread

    def __init__(
        self,
        server_name: str = DEFAULT_SERVER_NAME,
        debounce_ms: int = 150,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.server_name = server_name
        self._mutex_handle: int | None = None
        self._tcp_server: _ThreadedTCPServer | None = None
        self._thread: threading.Thread | None = None
        self._pending: list[Path] = []

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(debounce_ms)
        self._timer.timeout.connect(self._flush)

        self._paths_arrived.connect(self._enqueue_on_main)

    @staticmethod
    def try_send_to_running(paths: list[str], server_name: str = DEFAULT_SERVER_NAME) -> bool:
        pfile = _port_file(server_name)
        payload = (json.dumps({"paths": paths}, ensure_ascii=False) + "\n").encode("utf-8")

        for attempt in range(6):
            if pfile.exists():
                try:
                    port = int(pfile.read_text(encoding="utf-8").strip())
                    with socket.create_connection(("127.0.0.1", port), timeout=0.5) as sock:
                        sock.sendall(payload)
                        ack = sock.recv(4)
                        if ack == b"OK\n":
                            return True
                except (OSError, ValueError):
                    pass
            if attempt < 5:
                time.sleep(0.03)
        return False

    def start_server(self) -> bool:
        mutex_name = f"Local\\{self.server_name}"
        handle = _kernel32.CreateMutexW(None, False, mutex_name)
        if not handle:
            return False
        if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
            _kernel32.CloseHandle(handle)
            return False
        self._mutex_handle = handle

        outer = self

        class _Handler(socketserver.StreamRequestHandler):
            def handle(self) -> None:
                raw = self.rfile.readline(1024 * 1024)
                if not raw:
                    return
                try:
                    obj = json.loads(raw.decode("utf-8"))
                    raw_paths = [str(p) for p in obj.get("paths", [])]
                except (UnicodeDecodeError, json.JSONDecodeError):
                    return
                outer._paths_arrived.emit(raw_paths)
                self.wfile.write(b"OK\n")
                self.wfile.flush()

        self._tcp_server = _ThreadedTCPServer(("127.0.0.1", 0), _Handler)
        port = self._tcp_server.server_address[1]
        _port_file(self.server_name).write_text(str(port), encoding="utf-8")

        self._thread = threading.Thread(
            target=self._tcp_server.serve_forever,
            name=f"CakiIPC-{self.server_name}",
            daemon=True,
        )
        self._thread.start()
        return True

    def close(self) -> None:
        self._timer.stop()
        if self._tcp_server is not None:
            self._tcp_server.shutdown()
            self._tcp_server.server_close()
            self._tcp_server = None
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=1.0)
            self._thread = None
        _port_file(self.server_name).unlink(missing_ok=True)
        if self._mutex_handle:
            _kernel32.CloseHandle(self._mutex_handle)
            self._mutex_handle = None

    def _enqueue_on_main(self, raw_paths: list[str]) -> None:
        added = False
        for raw in raw_paths:
            p = Path(raw)
            if p not in self._pending:
                self._pending.append(p)
                added = True
        if added:
            self._timer.start()

    def _flush(self) -> None:
        if not self._pending:
            return
        batch = list(self._pending)
        self._pending.clear()
        self.files_received.emit(batch)
