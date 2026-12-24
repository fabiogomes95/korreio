"""Executa programas externos, com erro legível e encerramento em conjunto."""
from __future__ import annotations

import os
import signal
import subprocess
import threading

_running: set[subprocess.Popen] = set()
_lock = threading.Lock()
_closing = False


class ToolError(RuntimeError):
    """Falha com mensagem pronta para mostrar a quem usa."""


def _kill(process: subprocess.Popen) -> None:
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def run(cmd: list[str], *, stdin: bytes = b"", timeout: float = 120,
        env: dict[str, str] | None = None) -> subprocess.CompletedProcess[bytes]:
    """Como subprocess.run, sem terminal. Lança TimeoutExpired e ToolError."""
    # Mensagens do Calibre em inglês, para podermos reconhecê-las.
    full_env = {**os.environ, "CALIBRE_OVERRIDE_LANG": "en", **(env or {})}
    with _lock:
        if _closing:
            raise ToolError("O app está fechando.")
        try:
            process = subprocess.Popen(
                cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                env=full_env, start_new_session=True)
        except FileNotFoundError:
            raise ToolError(f"Falta o programa {cmd[0]}. Confira se o Calibre "
                            "e o OpenSSH estão instalados.") from None
        _running.add(process)
    try:
        out, err = process.communicate(stdin, timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill(process)
        process.communicate()
        raise
    finally:
        with _lock:
            _running.discard(process)
    return subprocess.CompletedProcess(cmd, process.returncode, out, err)


def shutdown() -> None:
    """Encerra o que estiver rodando e recusa novas execuções."""
    global _closing
    with _lock:
        _closing = True
        for process in _running:
            _kill(process)
