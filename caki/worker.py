"""Background conversion worker queue using QThreadPool."""

from __future__ import annotations

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from caki.converters.base import ConversionRequest, ConversionResult
from caki.converters.registry import ConversionRegistry


class _WorkerSignals(QObject):
    finished = Signal(object, object)  # ConversionResult, ConversionRequest


class _ConversionTask(QRunnable):
    def __init__(self, registry: ConversionRegistry, req: ConversionRequest) -> None:
        super().__init__()
        self.registry = registry
        self.req = req
        self.signals = _WorkerSignals()

    def run(self) -> None:
        result = self.registry.execute(self.req)
        self.signals.finished.emit(result, self.req)


class ConversionWorkerManager(QObject):
    """Dispatches conversions to background threads so the Qt UI never blocks."""

    job_started = Signal(str)
    job_finished = Signal(object, object)  # ConversionResult, ConversionRequest

    def __init__(self, registry: ConversionRegistry, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.registry = registry
        self.pool = QThreadPool.globalInstance()
        self._active_tasks: set[_ConversionTask] = set()

    def submit(self, req: ConversionRequest) -> None:
        task = _ConversionTask(self.registry, req)
        self._active_tasks.add(task)

        def _done(result: ConversionResult, request: ConversionRequest) -> None:
            self._active_tasks.discard(task)
            self.job_finished.emit(result, request)

        task.signals.finished.connect(_done)
        summary = req.sources[0].name if len(req.sources) == 1 else f"{len(req.sources)} dosya"
        self.job_started.emit(summary)
        self.pool.start(task)
