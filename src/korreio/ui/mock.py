"""Prévia do visual. Não toca em Calibre, Kindle, internet nem na configuração."""
from __future__ import annotations

import time
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter

from ..core.config import Config
from ..core.models import Book, Metadata, Status, Step, assess
from ..core.pipeline import Delivery, Notify
from ..core.usb import UsbKindle
from . import engine

SCENES = ("livros", "vazio", "enviando")

NO_ANSWER = ("O arquivo não tem autor nem capa, e a busca não respondeu em 15 s. "
             "Confira a internet e tente de novo, ou preencha você mesmo.")


def config() -> Config:
    return Config(connection="ssh", kindle_host="192.168.1.42", calibre_library="/livros")


class MockEngine(engine.Engine):
    """Mesmas operações, só com espera."""

    def prepare(self, book: Book, cfg: Config, notify: Notify) -> None:
        book.work = book.source
        book.chosen = replace(book.current)
        self.look_up(book, cfg, notify)

    def look_up(self, book: Book, cfg: Config, notify: Notify) -> None:
        book.set_status(Status.SEARCHING)
        notify()
        time.sleep(1.8)
        if not book.suggested.title:
            book.fail(Step.SEARCH, NO_ANSWER)
        else:
            book.set_status(assess(book))

    def next_cover(self, book: Book) -> bool:
        time.sleep(0.6)
        return False

    def plan(self, books: list[Book], cfg: Config, to_calibre: bool,
             to_kindle: bool) -> list[Delivery]:
        time.sleep(0.6)
        return [Delivery(b, to_calibre, to_kindle) for b in books]

    def deliver(self, delivery: Delivery, cfg: Config) -> None:
        time.sleep(1.8)
        delivery.book.set_status(Status.ON_KINDLE if delivery.to_kindle else Status.ADDED)

    def status(self, cfg: Config) -> engine.Status:
        if cfg.connection == "usb":
            return engine.Status(False, "Kindle: conectado por USB",
                                 cable=UsbKindle("", Path("/kindle")))
        return engine.Status(False, "Kindle:", cfg.kindle_host)

    def eject(self, cable: UsbKindle) -> None:
        time.sleep(0.6)

    def discover(self, cfg: Config) -> str | None:
        time.sleep(1.2)
        return "192.168.1.42"

    def install_key(self, cfg: Config) -> None:
        time.sleep(1.2)

    def save(self, cfg: Config) -> None:
        pass

    def cleanup(self, book: Book) -> None:
        pass


def _cover(folder: Path, name: str, title: str, author: str, back: str, ink: str,
           size: tuple[int, int]) -> str:
    width, height = size
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(QColor(back))
    painter = QPainter(image)
    painter.setPen(QColor(ink))
    font = QFont("serif")
    margin = width // 10
    font.setPixelSize(width // 9)
    painter.setFont(font)
    painter.drawText(QRect(margin, height // 8, width - 2 * margin, height // 2),
                     int(Qt.TextFlag.TextWordWrap), title)
    font.setPixelSize(width // 16)
    painter.setFont(font)
    painter.drawText(QRect(margin, height - height // 6, width - 2 * margin, height // 10),
                     int(Qt.AlignmentFlag.AlignLeft), author)
    painter.end()
    path = folder / f"{name}.jpg"
    image.save(str(path), quality=85)
    return str(path)


def books(scene: str, folder: Path) -> list[Book]:
    if scene == "vazio":
        return []
    kafka = Metadata(
        "A Metamorfose", "Franz Kafka",
        comments="Gregor Samsa acorda transformado em um inseto e passa a ser um peso "
                 "para a família que sustentava.",
        cover_path=_cover(folder, "kafka", "A Metamorfose", "Franz Kafka",
                          "#8C3B2E", "#F1E6D2", (672, 1008)))
    machado = Metadata(
        "O Alienista - Machado de Assis", "",
        cover_path=_cover(folder, "machado", "O Alienista", "Machado de Assis",
                          "#C9BC9C", "#2B2A26", (420, 630)))
    machado_sug = Metadata(
        "O Alienista", "Machado de Assis", "Clássicos Brasileiros", "3",
        "O médico Simão Bacamarte abre a Casa Verde, em Itaguaí, para estudar a loucura. "
        "Aos poucos, quase toda a vila vai parar lá dentro.",
        _cover(folder, "machado2", "O Alienista", "Machado de Assis",
               "#2F4A45", "#E9E2CF", (800, 1200)))
    casmurro = Metadata("dom_casmurro_v2_final")
    mb = 1024 ** 2
    result = [
        Book(Path("O Alienista - Machado de Assis.epub"), fmt="epub", size=int(2.4 * mb),
             current=machado, suggested=machado_sug),
        Book(Path("A Metamorfose.epub"), fmt="epub", size=int(1.1 * mb),
             current=kafka, suggested=replace(kafka)),
        Book(Path("dom_casmurro_v2_final.mobi"), fmt="epub", size=int(4.2 * mb),
             current=casmurro),
    ]
    for book in result:
        book.chosen = replace(book.current)
        book.work = book.source
        book.status = assess(book)
    result[2].fail(Step.SEARCH, NO_ANSWER)
    if scene == "enviando":
        result[0].chosen = replace(machado_sug)
        result[2].chosen = Metadata("Dom Casmurro", "Machado de Assis")
        for book, status in zip(result, (Status.READY, Status.ON_KINDLE, Status.READY)):
            book.set_status(status)
    return result
