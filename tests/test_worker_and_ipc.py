import uuid
from pathlib import Path

from caki.config import AppConfig
from caki.converters.base import (
    ConversionAction,
    ConversionRequest,
    ConversionResult,
    Converter,
)
from caki.converters.registry import ConversionRegistry
from caki.ipc import SingleInstanceIPC
from caki.worker import ConversionWorkerManager


class StubConverter(Converter):
    category = "stub"
    supported_extensions = {".txt"}

    def actions_for(self, sources: list[Path]) -> list[ConversionAction]:
        return [ConversionAction("stub_ok", "OK", "stub", ".out")]

    def convert(self, req: ConversionRequest) -> ConversionResult:
        out = req.sources[0].with_suffix(".out")
        out.write_text("done", encoding="utf-8")
        return ConversionResult(True, [out], "Tamamlandı")


def test_ipc_debounces_multi_file_storm_into_single_signal(qtbot, tmp_path: Path):
    pipe_name = f"caki_test_{uuid.uuid4().hex[:8]}"
    server = SingleInstanceIPC(server_name=pipe_name, debounce_ms=150)
    assert server.start_server() is True

    received: list[list[Path]] = []
    server.files_received.connect(lambda paths: received.append(paths))

    try:
        import threading

        files = [tmp_path / f"Kat Planı {i}.dxf" for i in range(5)]
        for f in files:
            f.write_text("x", encoding="utf-8")

        results: list[bool] = []
        threads = [
            threading.Thread(
                target=lambda p=str(f): results.append(
                    SingleInstanceIPC.try_send_to_running([p], server_name=pipe_name)
                )
            )
            for f in files
        ]
        for t in threads:
            t.start()
            qtbot.wait(10)
        qtbot.waitUntil(lambda: all(not t.is_alive() for t in threads), timeout=2000)

        assert results == [True] * 5
        qtbot.waitUntil(lambda: len(received) == 1, timeout=2000)
        qtbot.wait(250)
        assert len(received) == 1
        assert sorted(p.name for p in received[0]) == sorted(f.name for f in files)
    finally:
        server.close()


def test_worker_manager_runs_conversion_off_main_thread(qtbot, tmp_path: Path):
    reg = ConversionRegistry()
    reg.register(StubConverter())
    mgr = ConversionWorkerManager(reg)

    src = tmp_path / "not.txt"
    src.write_text("merhaba", encoding="utf-8")

    finished_results: list[ConversionResult] = []
    mgr.job_finished.connect(lambda res, req: finished_results.append(res))

    mgr.submit(ConversionRequest([src], "stub_ok", AppConfig(), {}))
    qtbot.waitUntil(lambda: len(finished_results) == 1, timeout=3000)
    assert finished_results[0].success is True
    assert finished_results[0].outputs[0].exists()
