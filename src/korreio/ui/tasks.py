"""Trabalho fora da thread da interface, com retorno na thread da interface."""
from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from PySide6.QtCore import QObject, Qt, Signal, Slot


class Tasks(QObject):
    _posted = Signal(object)

    def __init__(self, parent: QObject) -> None:
        super().__init__(parent)
        self._closed = False
        self._pools = {
            "books": ThreadPoolExecutor(3),   # preparar e buscar
            "send": ThreadPoolExecutor(1),    # um envio por vez, na ordem
            "status": ThreadPoolExecutor(2),  # verificações rápidas
        }
        self._posted.connect(self._call, Qt.ConnectionType.QueuedConnection)

    @Slot(object)
    def _call(self, function: Callable[[], None]) -> None:
        if not self._closed:
            function()

    def post(self, function: Callable[[], None]) -> None:
        """Executa `function` na thread da interface."""
        if not self._closed:
            self._posted.emit(function)

    def run(self, pool: str, work: Callable[[], Any], done: Callable[[Any], None],
            failed: Callable[[Exception], None]) -> None:
        def job() -> None:
            try:
                result = work()
            except Exception as error:
                self.post(lambda error=error: failed(error))
            else:
                self.post(lambda: done(result))
        self._pools[pool].submit(job)

    def close(self) -> None:
        self._closed = True
        for pool in self._pools.values():
            pool.shutdown(wait=True, cancel_futures=True)
