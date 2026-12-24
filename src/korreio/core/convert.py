"""Conversão via `ebook-convert`: MOBI/AZW3 para EPUB na entrada, AZW3 na saída por USB."""
from __future__ import annotations

from pathlib import Path

from . import proc

CONVERTIBLE = {"mobi", "azw", "azw3", "azw4", "prc", "kfx"}


def fmt_of(path: Path) -> str:
    return path.suffix.lower().lstrip(".")


def needs_conversion(path: Path) -> bool:
    return fmt_of(path) in CONVERTIBLE


def to(source: Path, fmt: str) -> Path:
    target = source.with_suffix("." + fmt)
    result = proc.run(["ebook-convert", str(source), str(target)], timeout=600)
    if result.returncode != 0 or not target.exists():
        if b"DRM" in result.stdout + result.stderr:
            raise proc.ToolError("O arquivo tem proteção (DRM) e não pode ser convertido.")
        raise proc.ToolError(f"Não foi possível converter para {fmt.upper()}. "
                             "O arquivo pode estar danificado.")
    return target
