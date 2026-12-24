"""Etapas de um livro, sempre em cópia temporária. O original nunca é alterado.

prepare -> [conferência na interface] -> plan -> [conflitos na interface] -> deliver
"""
from __future__ import annotations

import shutil
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from subprocess import TimeoutExpired

from . import calibre, convert, covers, kindle, metadata, proc, search, usb
from .config import Config
from .models import Book, Metadata, Status, Step, assess
from .search import SearchFailed

Notify = Callable[[], None]


@dataclass
class Delivery:
    """O que fazer com um livro no envio."""
    book: Book
    to_calibre: bool
    to_kindle: bool
    calibre_id: int | None = None   # já existe na biblioteca
    on_kindle: bool = False         # já existe na pasta do Kindle
    usb: usb.UsbKindle | None = None  # None: envia por Wi-Fi
    kindle_name: str = ""


def prepare(book: Book, cfg: Config, notify: Notify) -> None:
    """Copia, converte se preciso, lê os dados do arquivo e busca sugestões."""
    try:
        cleanup(book)
        book.workdir = Path(tempfile.mkdtemp(prefix="korreio-"))
        work = book.workdir / ("livro" + book.source.suffix.lower())
        try:
            shutil.copyfile(book.source, work)
        except OSError:
            raise proc.ToolError("Não foi possível ler o arquivo. "
                                 "Ele pode ter sido movido ou apagado.") from None
        if convert.needs_conversion(work):
            book.set_status(Status.CONVERTING)
            notify()
            work = convert.to(work, "epub")
        book.fmt = convert.fmt_of(work)
        found = metadata.read_embedded(work)
        if found.title.casefold() in ("livro", "unknown"):  # o arquivo não tem título
            found.title = ""
        if found.authors.casefold() == "unknown":
            found.authors = ""
        book.current = metadata.clean(found)
        if book.fmt == "epub":
            book.current.cover_path = covers.extract(work, book.workdir / "atual.jpg")
        book.chosen = replace(book.current)
        book.work = work
    except Exception as error:
        book.fail(Step.PREPARE, describe(error))
        return
    look_up(book, cfg, notify)


def look_up(book: Book, cfg: Config, notify: Notify) -> None:
    """Busca sugestões com os dados que estão valendo."""
    book.set_status(Status.SEARCHING)
    notify()
    try:
        query = book.chosen
        if not query.title:
            query = metadata.clean(Metadata(title=book.source.stem.replace("_", " ")))
        try:
            result = search.find(query.title, query.authors, book.workdir)
            book.suggested, book.covers, book.cover_index = result.meta, result.covers, 0
            _load_cover(book)
        except SearchFailed:
            if assess(book) is not Status.READY:
                book.fail(Step.SEARCH, "A busca não respondeu, e faltam dados neste livro. "
                          "Confira a internet e tente de novo, ou preencha você mesmo.")
                return
        status = assess(book)
        if status is Status.READY and _in_library(book, cfg):
            status = Status.IN_CALIBRE
        book.set_status(status)
    except Exception as error:
        book.fail(Step.SEARCH, describe(error))


def next_cover(book: Book) -> bool:
    """Troca a capa sugerida pela próxima opção. False se não há outra."""
    for _ in range(len(book.covers) - 1):
        book.cover_index = (book.cover_index + 1) % len(book.covers)
        if _load_cover(book):
            return True
    return False


def _load_cover(book: Book) -> bool:
    if not book.covers:
        return False
    target = book.workdir / f"sugerida-{book.cover_index}.jpg"
    path = str(target) if target.exists() else search.download_cover(
        book.covers[book.cover_index], target)
    if path:
        book.suggested.cover_path = path
    return path is not None


def _in_library(book: Book, cfg: Config) -> bool:
    if not (cfg.add_to_calibre and cfg.has_library):
        return False
    try:
        return calibre.find_id(book.chosen, cfg.calibre_library) is not None
    except (proc.ToolError, TimeoutExpired):
        return False  # Calibre aberto: o envio confere de novo


def file_name(book: Book, fmt: str = "") -> str:
    base = " - ".join(p for p in (book.chosen.title, book.chosen.authors) if p)
    return (kindle.sanitize(base) or "Livro") + "." + (fmt or book.fmt)


def plan(books: list[Book], cfg: Config, to_calibre: bool, to_kindle: bool) -> list[Delivery]:
    """Confere os destinos antes de tocar em qualquer um. Lança ToolError."""
    deliveries = [Delivery(b, to_calibre and not b.in_calibre, to_kindle) for b in books]
    if to_calibre and calibre.gui_is_running():
        raise proc.ToolError("Calibre aberto. Feche para adicionar livros.")
    if to_calibre and not cfg.has_library:
        raise proc.ToolError("Escolha a biblioteca do Calibre em Configurações.")
    cable = usb.require() if to_kindle and cfg.connection == "usb" else None
    if to_kindle:
        if cable is None and not kindle.is_online(cfg):
            host = kindle.discover(cfg)  # o IP pode ter mudado
            if host is None:
                raise kindle.KindleOffline
            cfg.kindle_host = host
            cfg.save()
        names = [file_name(b, cable.book_format if cable and b.fmt == "epub" else "")
                 for b in books]
        present = usb.existing(names, cable) if cable else kindle.existing(names, cfg)
        earlier: set[str] = set()  # o disco do Kindle não diferencia maiúsculas
        for delivery, name in zip(deliveries, names):
            delivery.usb, delivery.kindle_name = cable, name
            delivery.on_kindle = name in present or name.casefold() in earlier
            earlier.add(name.casefold())
    for delivery in deliveries:
        if delivery.to_calibre:
            delivery.calibre_id = calibre.find_id(delivery.book.chosen, cfg.calibre_library)
    return deliveries


def deliver(delivery: Delivery, cfg: Config) -> None:
    """Grava os dados na cópia e entrega. Lança KindleOffline para a fila parar."""
    book = delivery.book
    try:
        chosen = replace(book.chosen)
        if book.fmt == "epub" and chosen.cover_path:
            chosen.cover_path = covers.resize(chosen.cover_path, book.workdir / "capa.jpg")
        else:
            chosen.cover_path = None
        if delivery.to_calibre or delivery.to_kindle:
            metadata.write(book.work, chosen, book.current)
            final = book.work.with_name(file_name(book))
            book.work = book.work.rename(final)
        if delivery.to_calibre:
            if delivery.calibre_id is None:
                calibre.add(book.work, cfg.calibre_library)
            else:
                calibre.update(delivery.calibre_id, book.work, chosen, cfg.calibre_library)
            book.in_calibre = True
        if delivery.to_kindle:
            if delivery.usb is None:
                kindle.send(book.work, cfg)
            else:
                ready = book.work
                if ready.suffix != Path(delivery.kindle_name).suffix:
                    ready = convert.to(ready, delivery.usb.book_format)
                usb.send(ready, delivery.kindle_name, chosen.cover_path, delivery.usb)
    except kindle.KindleOffline:
        raise
    except Exception as error:
        prefix = "Entrou no Calibre, mas não no Kindle. " if book.in_calibre else ""
        book.fail(Step.SEND, prefix + describe(error))
        return
    book.set_status(Status.ON_KINDLE if delivery.to_kindle or delivery.on_kindle
                    else Status.ADDED)


def describe(error: Exception) -> str:
    if isinstance(error, TimeoutExpired):
        return "Demorou demais e foi interrompido. Tente de novo."
    return str(error) if isinstance(error, proc.ToolError) else f"Erro inesperado: {error}"


def cleanup(book: Book) -> None:
    if book.workdir is not None:
        shutil.rmtree(book.workdir, ignore_errors=True)
        book.workdir = None
