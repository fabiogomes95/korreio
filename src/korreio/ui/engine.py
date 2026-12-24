"""O que a janela pede ao core. A prévia (mock.py) troca este objeto por um simulado."""
from __future__ import annotations

from dataclasses import dataclass

from ..core import calibre, kindle, pipeline, proc, usb
from ..core.config import Config
from ..core.models import Book
from ..core.pipeline import Delivery, Notify
from ..core.usb import UsbKindle


@dataclass(frozen=True)
class Status:
    """Estado das integrações, pronto para a barra de status."""
    calibre_open: bool
    kindle: str
    host: str = ""
    cable: UsbKindle | None = None   # montado: pode ser ejetado


class Engine:
    def prepare(self, book: Book, cfg: Config, notify: Notify) -> None:
        pipeline.prepare(book, cfg, notify)

    def look_up(self, book: Book, cfg: Config, notify: Notify) -> None:
        pipeline.look_up(book, cfg, notify)

    def next_cover(self, book: Book) -> bool:
        return pipeline.next_cover(book)

    def plan(self, books: list[Book], cfg: Config, to_calibre: bool,
             to_kindle: bool) -> list[Delivery]:
        return pipeline.plan(books, cfg, to_calibre, to_kindle)

    def deliver(self, delivery: Delivery, cfg: Config) -> None:
        pipeline.deliver(delivery, cfg)

    def status(self, cfg: Config) -> Status:
        busy = calibre.gui_is_running()
        if cfg.connection == "usb":
            cable = usb.find()
            if cable is None:
                return Status(busy, "Kindle não conectado")
            return Status(busy, "Kindle: conectado por USB",
                          cable=cable if cable.root is not None else None)
        if not cfg.kindle_host:
            return Status(busy, "Kindle: sem IP salvo")
        return Status(busy, "Kindle:" if kindle.is_online(cfg) else "Kindle offline",
                      cfg.kindle_host)

    def eject(self, cable: UsbKindle) -> None:
        usb.eject(cable)

    def discover(self, cfg: Config) -> str | None:
        return kindle.discover(cfg)

    def install_key(self, cfg: Config) -> None:
        kindle.install_key(cfg)

    def save(self, cfg: Config) -> None:
        cfg.save()

    def cleanup(self, book: Book) -> None:
        pipeline.cleanup(book)

    def shutdown(self) -> None:
        proc.shutdown()
