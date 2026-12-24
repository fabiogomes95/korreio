"""Busca online de metadados e capas.

1. Apple Books, catálogo brasileiro: rápido, sinopse em português e capa grande.
2. `fetch-ebook-metadata` do Calibre (Google), só quando o primeiro não acha.
"""
from __future__ import annotations

import json
import re
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from http.client import HTTPException
from pathlib import Path
from subprocess import TimeoutExpired

from . import metadata, proc
from .models import Metadata

TIMEOUT = 15
_API = "https://itunes.apple.com/search?"
_throttle = threading.Lock()


class SearchFailed(Exception):
    """A busca não respondeu (diferente de não achar nada)."""


@dataclass
class Result:
    meta: Metadata = field(default_factory=Metadata)
    covers: list[str] = field(default_factory=list)


def _get(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return response.read()


def _words(text: str) -> list[str]:
    plain = unicodedata.normalize("NFKD", text.casefold())
    plain = "".join(c for c in plain if not unicodedata.combining(c))
    return re.findall(r"\w+", plain)


def _same_title(a: str, b: str) -> bool:
    return SequenceMatcher(None, " ".join(_words(a)), " ".join(_words(b))).ratio() >= 0.85


def _same_author(a: str, b: str) -> bool:
    """`Machado de Assis` e `Joaquim Maria Machado de Assis` são a mesma pessoa."""
    first, second = set(_words(a)), set(_words(b))
    return bool(first and second) and (first <= second or second <= first)


def _first_author(authors: str) -> str:
    return re.split(r"\s*[&,;]\s*", authors)[0].strip()


def _apple(title: str, authors: str) -> Result | None:
    author = _first_author(authors)
    query = urllib.parse.urlencode({
        "term": f"{title} {author}".strip(), "media": "ebook", "country": "br", "limit": 15})
    with _throttle:  # o serviço limita consultas em rajada
        data = json.loads(_get(_API + query))
        time.sleep(0.3)
    found: list[tuple[str, str, dict]] = []
    for item in data.get("results", []):
        name, artist = item.get("trackName", ""), item.get("artistName", "")
        # "Título - Autor" no próprio título do catálogo
        name = re.sub(rf"\s+[-–—]\s+{re.escape(_first_author(artist))}$", "", name)
        if _same_title(title, name) and (not author or _same_author(author, _first_author(artist))):
            found.append((name, _first_author(artist), item))
    if not found:
        return None
    name, artist, _ = found[0]
    descriptions = [metadata.to_text(i.get("description", "")) for _, _, i in found]
    covers = [i["artworkUrl100"].rsplit("/", 1)[0] + "/1200x1200bb.jpg"
              for _, _, i in found if i.get("artworkUrl100")]
    return Result(
        Metadata(title=name, authors=artist,
                 comments=next((d for d in descriptions if len(d) >= 150), descriptions[0])),
        list(dict.fromkeys(covers)))


def _calibre(title: str, authors: str, folder: Path) -> Result | None:
    cover = folder / "google.jpg"
    cmd = ["fetch-ebook-metadata", "--allowed-plugin=Google", f"--timeout={TIMEOUT}",
           f"--title={title}", "--opf", f"--cover={cover}"]
    if authors:
        cmd.append(f"--authors={authors}")
    result = proc.run(cmd, timeout=60)
    if result.returncode != 0 or not result.stdout.strip():
        return None
    meta = metadata.from_opf(result.stdout)
    if not _same_title(title, meta.title):
        return None
    meta.authors = _first_author(meta.authors)
    return Result(meta, [cover.as_uri()] if cover.exists() else [])


def find(title: str, authors: str, folder: Path) -> Result:
    """Resultado vazio: nada encontrado. Lança SearchFailed se ninguém respondeu."""
    if not title:
        return Result()
    offline = False
    try:
        result = _apple(title, authors)
    except urllib.error.HTTPError:
        result = None                     # limite de uso: tenta a reserva
    except (OSError, ValueError, HTTPException):
        result, offline = None, True
    if result is None:
        try:
            result = _calibre(title, authors, folder)
        except TimeoutExpired:
            offline = True
    if result is None:
        if offline:
            raise SearchFailed
        return Result()

    # Diferença só de caixa ou de nome abreviado não vira sugestão.
    if result.meta.title.casefold() == title.casefold():
        result.meta.title = title
    if authors and _same_author(_first_author(authors), result.meta.authors):
        result.meta.authors = authors
    return result


def download_cover(url: str, target: Path) -> str | None:
    try:
        data = _get(url)
    except (OSError, HTTPException):  # HTTPException: a conexão caiu no meio da resposta
        return None
    if not data:
        return None
    target.write_bytes(data)
    return str(target)
