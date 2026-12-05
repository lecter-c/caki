"""Single-instance QLocalServer/QLocalSocket IPC with 150 ms multi-select debounce."""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

DEFAULT_SERVER_NAME = "caki_single_instance_v1"


class SingleInstanceIPC(QObject):
    """Receives file paths from secondary context-menu invocations and coalesces bursts."""

    files_received = Signal(list)  # list[Path]

    def __init__(
        self,
        server_name: str = DEFAULT_SERVER_NAME,
        debounce_ms: int = 150,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.server_name = server_name
        self._server = QLocalServer(self)
        self._server.newConnection.connect(self._on_new_connection)
        self._buffers: dict[int, bytearray] = {}
        self._pending: list[Path] = []
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(debounce_ms)
        self._timer.timeout.connect(self._flush)

    @staticmethod
    def try_send_to_running(paths: list[str], server_name: str = DEFAULT_SERVER_NAME) -> bool:
        import time

        payload = (json.dumps({"paths": paths}, ensure_ascii=False) + "\n").encode("utf-8")
        for attempt in range(4):
            sock = QLocalSocket()
            sock.connectToServer(server_name)
            if sock.waitForConnected(250):
                sock.write(payload)
                sock.flush()
                sock.waitForBytesWritten(500)
                sock.waitForReadyRead(300)
                sock.disconnectFromServer()
                return True
            if attempt < 3:
                time.sleep(0.02)
        return False

    def start_server(self) -> bool:
        QLocalServer.removeServer(self.server_name)
        return self._server.listen(self.server_name)

    def close(self) -> None:
        self._timer.stop()
        self._server.close()

    def _on_new_connection(self) -> None:
        while self._server.hasPendingConnections():
            sock = self._server.nextPendingConnection()
            if sock is None:
                continue
            sid = id(sock)
            self._buffers[sid] = bytearray()
            sock.readyRead.connect(lambda s=sock: self._read_socket(s))
            sock.disconnected.connect(lambda s=sock: self._on_disconnected(s))
            if sock.bytesAvailable() > 0:
                self._read_socket(sock)

    def _read_socket(self, sock: QLocalSocket) -> None:
        sid = id(sock)
        buf = self._buffers.setdefault(sid, bytearray())
        chunk = bytes(sock.readAll())
        if chunk:
            buf.extend(chunk)
        while b"\n" in buf:
            line, _, rest = buf.partition(b"\n")
            buf[:] = rest
            self._ingest_payload(bytes(line))
            sock.write(b"K")
            sock.flush()

    def _on_disconnected(self, sock: QLocalSocket) -> None:
        self._read_socket(sock)
        sid = id(sock)
        leftover = bytes(self._buffers.pop(sid, b"")).strip()
        if leftover:
            self._ingest_payload(leftover)
        sock.deleteLater()

    def _ingest_payload(self, raw_bytes: bytes) -> None:
        if not raw_bytes:
            return
        try:
            obj = json.loads(raw_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return
        raw_paths = obj.get("paths", [])
        added = False
        for raw in raw_paths:
            p = Path(str(raw))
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
