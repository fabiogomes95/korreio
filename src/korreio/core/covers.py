"""Capa: extrair do arquivo e reduzir (até 1200 px de altura, JPEG 85%).

Quem embute é o `ebook-meta --cover` (ver metadata.write), compatível com
EPUB 2 e EPUB 3.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image

from . import proc

MAX_HEIGHT = 1200
QUALITY = 85


def resize(source: str, target: Path) -> str:
    try:
        with Image.open(source) as image:
            picture = image.convert("RGB")
            picture.thumbnail((picture.width, MAX_HEIGHT), Image.Resampling.LANCZOS)
            picture.save(target, "JPEG", quality=QUALITY, optimize=True)
    except (OSError, ValueError):
        raise proc.ToolError("Não foi possível ler a capa escolhida. Escolha outra.") from None
    return str(target)


def extract(book_path: Path, target: Path) -> str | None:
    """Capa embutida no arquivo. None se não houver."""
    result = proc.run(["ebook-meta", str(book_path), f"--get-cover={target}"])
    if result.returncode == 0 and target.exists() and target.stat().st_size > 0:
        return str(target)
    return None
