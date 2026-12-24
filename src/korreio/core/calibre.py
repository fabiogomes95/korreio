"""Integração com o Calibre, só via `calibredb` (nunca o metadata.db)."""
from __future__ import annotations

import json
import re
import threading
from pathlib import Path

from . import proc
from .models import Metadata

# O calibredb não aceita duas execuções ao mesmo tempo, nem para leitura.
_lock = threading.Lock()


def gui_is_running() -> bool:
    """True se o Calibre está aberto (o calibredb recusa trabalhar nesse caso)."""
    lines = proc.run(["pgrep", "-af", "calibre"]).stdout.decode("utf-8", "replace").splitlines()
    return any(re.search(r"/bin/calibre(-server)?(\s|$)", line) for line in lines)


def _db(library: str, command: str, *args: str) -> str:
    with _lock:
        result = proc.run(["calibredb", command, f"--with-library={library}", *args])
    if result.returncode == 0:
        return result.stdout.decode("utf-8", "replace")
    if b"Another calibre program" in result.stdout + result.stderr:
        raise proc.ToolError("O Calibre está aberto. Feche e tente de novo.")
    detail = result.stderr.decode("utf-8", "replace").strip().splitlines()
    raise proc.ToolError("O Calibre recusou a operação"
                         + (f": {detail[-1]}" if detail else "."))


def find_id(meta: Metadata, library: str) -> int | None:
    """Livro com o mesmo título e autor na biblioteca."""
    def exact(value: str) -> str:
        return '"=' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'

    query = f"title:{exact(meta.title)}"
    if meta.authors:
        query += f" and authors:{exact(meta.authors.split('&')[0].strip())}"
    found = json.loads(_db(library, "list", f"--search={query}", "--fields=id",
                           "--for-machine") or "[]")
    return found[0]["id"] if found else None


def add(path: Path, library: str) -> None:
    out = _db(library, "add", str(path))
    if "Added book ids" not in out:
        raise proc.ToolError("O Calibre não adicionou o livro, porque já existe um igual.")


def update(book_id: int, path: Path, meta: Metadata, library: str) -> None:
    """Troca o arquivo e atualiza os campos preenchidos do livro existente."""
    _db(library, "add_format", str(book_id), str(path))
    fields = {"title": meta.title, "authors": meta.authors, "series": meta.series,
              "series_index": meta.series_index if meta.series else "",
              "comments": meta.comments, "cover": meta.cover_path or ""}
    args = [f"--field={name}:{value}" for name, value in fields.items() if value]
    _db(library, "set_metadata", *args, str(book_id))
