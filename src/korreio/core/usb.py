"""Kindle pelo cabo USB, como disco. Serve para qualquer Kindle, com ou sem KOReader.

- Sem KOReader: AZW3 em `documents`, porque o leitor da Amazon não abre EPUB copiado.
- Com KOReader: EPUB em `books`, se a pasta existir, ou em `documents`.
"""
from __future__ import annotations

import json
import os
import shutil
import struct
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from . import proc

_AMAZON = "1949"          # fabricante no barramento USB
_THUMBNAIL = (330, 470)


@dataclass(frozen=True)
class UsbKindle:
    device: str            # /dev/sdX, para montar e ejetar
    root: Path | None      # onde está montado

    @property
    def has_koreader(self) -> bool:
        return self.root is not None and (self.root / "koreader").is_dir()

    @property
    def folder(self) -> Path:
        assert self.root is not None
        books = self.root / "books"
        return books if self.has_koreader and books.is_dir() else self.root / "documents"

    @property
    def book_format(self) -> str:
        return "epub" if self.has_koreader else "azw3"


def find() -> UsbKindle | None:
    """Kindle ligado como disco, montado ou não."""
    out = proc.run(["lsblk", "-J", "-p", "-o", "NAME,LABEL,MOUNTPOINT,VENDOR,FSTYPE"]).stdout
    for disk in json.loads(out or b"{}").get("blockdevices", []):
        is_kindle = "kindle" in (disk.get("vendor") or "").casefold()
        for volume in [disk, *disk.get("children", [])]:
            named = "kindle" in (volume.get("label") or "").casefold()
            if volume.get("fstype") and (is_kindle or named):
                mount = volume.get("mountpoint")
                return UsbKindle(volume["name"], Path(mount) if mount else None)
    return None


def plugged_without_disk() -> bool:
    """Há um aparelho da Amazon no USB, mas ele não aparece como disco."""
    for vendor in Path("/sys/bus/usb/devices").glob("*/idVendor"):
        try:
            if vendor.read_text().strip() == _AMAZON:
                return True
        except OSError:
            continue
    return False


def require() -> UsbKindle:
    """Kindle montado e pronto para receber. Monta se for preciso."""
    kindle = find()
    if kindle is None:
        if plugged_without_disk():
            raise proc.ToolError("O Kindle está no cabo, mas não aparece como disco. Desbloqueie "
                                 "a tela. Alguns modelos novos usam MTP, ainda sem suporte.")
        raise proc.ToolError("Kindle não conectado. Ligue o cabo USB e desbloqueie a tela.")
    if kindle.root is None:
        proc.run(["udisksctl", "mount", "--no-user-interaction", "-b", kindle.device], timeout=30)
        kindle = find()
        if kindle is None or kindle.root is None:
            raise proc.ToolError("Não foi possível abrir o Kindle. "
                                 "Abra-o no gerenciador de arquivos e tente de novo.")
    if not os.access(kindle.root, os.W_OK):
        raise proc.ToolError("O Kindle está protegido contra gravação. "
                             "Tire o cabo, reinicie o aparelho e tente de novo.")
    return kindle


def existing(names: list[str], kindle: UsbKindle) -> set[str]:
    return {name for name in names if (kindle.folder / name).exists()}


def send(path: Path, name: str, cover: str | None, kindle: UsbKindle) -> None:
    """Copia com nome provisório e só troca pelo definitivo quando está no disco."""
    if not kindle.folder.parent.is_dir():
        raise proc.ToolError("O Kindle foi desconectado. Ligue o cabo e tente de novo.")
    target = kindle.folder / name
    part = target.with_name(name + ".part")
    try:
        target.parent.mkdir(exist_ok=True)
        if shutil.disk_usage(target.parent).free < path.stat().st_size + 1024 ** 2:
            raise proc.ToolError("O Kindle está sem espaço.")
        with path.open("rb") as source, part.open("wb") as copy:
            shutil.copyfileobj(source, copy, 1024 ** 2)
            copy.flush()
            os.fsync(copy.fileno())
        part.replace(target)
        if cover and path.suffix == ".azw3":
            _save_thumbnail(path, cover, kindle)
    except OSError:
        try:
            part.unlink(missing_ok=True)
        except OSError:
            pass
        raise proc.ToolError("A cópia para o Kindle falhou. Confira o cabo e tente de novo.") from None


def eject(kindle: UsbKindle) -> None:
    result = proc.run(["udisksctl", "unmount", "--no-user-interaction", "-b", kindle.device],
                      timeout=120)
    if result.returncode != 0:
        raise proc.ToolError("O Kindle está em uso por outro programa. Feche-o e tente de novo.")
    # Desliga a porta para o Kindle sair do modo USB; já é seguro tirar o cabo sem isso.
    proc.run(["udisksctl", "power-off", "--no-user-interaction", "-b", kindle.device], timeout=30)


# --------------------------- capa na estante ---------------------------
def _exth(path: Path) -> dict[int, bytes]:
    """Campos EXTH do AZW3 (113: identificador, 501: tipo)."""
    data = path.read_bytes()
    record = data[struct.unpack_from(">I", data, 78)[0]:]
    start = 16 + struct.unpack_from(">I", record, 20)[0]
    fields: dict[int, bytes] = {}
    if record[16:20] != b"MOBI" or record[start:start + 4] != b"EXTH":
        return fields
    position = start + 12
    for _ in range(struct.unpack_from(">I", record, start + 8)[0]):
        kind, size = struct.unpack_from(">II", record, position)
        fields[kind] = record[position + 8:position + size]
        position += max(size, 8)
    return fields


def _save_thumbnail(path: Path, cover: str, kindle: UsbKindle) -> None:
    """O Kindle não mostra a capa de livro copiado sem esta miniatura."""
    assert kindle.root is not None
    folder = kindle.root / "system" / "thumbnails"
    if not folder.is_dir():
        return
    try:
        fields = _exth(path)
        name = f"thumbnail_{fields[113].decode()}_{fields[501].decode()}_portrait.jpg"
        with Image.open(cover) as image:
            picture = image.convert("RGB")
            picture.thumbnail(_THUMBNAIL, Image.Resampling.LANCZOS)
            picture.save(folder / name, "JPEG", quality=85)
    except (OSError, KeyError, ValueError, struct.error):
        pass  # o livro já está no aparelho; sem miniatura, só falta a capa na estante
