"""Modelos: Book, seus metadados e o estado de cada item da fila."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto
from pathlib import Path


class Status(Enum):
    QUEUED = "Na fila"
    SEARCHING = "Buscando"
    CONVERTING = "Convertendo"
    SENDING = "Enviando"
    READY = "Pronto"
    REVIEW = "Vale conferir"
    NO_COVER = "Sem capa"
    IN_CALIBRE = "Já no Calibre"
    ON_KINDLE = "No Kindle"
    ADDED = "No Calibre"
    ERROR = "Não deu certo"

    @property
    def label(self) -> str:
        return self.value

    @property
    def is_active(self) -> bool:
        """Há trabalho em andamento."""
        return self in (Status.SEARCHING, Status.CONVERTING, Status.SENDING)

    @property
    def needs_review(self) -> bool:
        return self in (Status.REVIEW, Status.NO_COVER, Status.IN_CALIBRE)

    @property
    def is_done(self) -> bool:
        return self in (Status.ON_KINDLE, Status.ADDED)


@dataclass
class Metadata:
    title: str = ""
    authors: str = ""              # separados por " & "
    series: str = ""
    series_index: str = ""
    comments: str = ""             # sinopse
    cover_path: str | None = None  # caminho local (temp) da imagem de capa


class Step(Enum):
    """Etapa em que o livro falhou; define as saídas oferecidas na conferência."""
    PREPARE = auto()
    SEARCH = auto()
    SEND = auto()


@dataclass(eq=False)  # cada item da fila é único, mesmo com dados iguais
class Book:
    source: Path                                           # original: NUNCA alterar
    workdir: Path | None = None                            # diretório temporário
    work: Path | None = None                               # cópia em que trabalhamos
    fmt: str = ""                                          # formato da cópia
    size: int = 0                                          # bytes do original
    current: Metadata = field(default_factory=Metadata)    # o que veio no arquivo
    suggested: Metadata = field(default_factory=Metadata)  # o que a busca achou
    chosen: Metadata = field(default_factory=Metadata)     # o que vai valer
    status: Status = Status.QUEUED
    error: str = ""
    failed: Step | None = None
    covers: list[str] = field(default_factory=list)        # URLs achadas na busca
    cover_index: int = 0
    in_calibre: bool = False                               # já entrou neste uso do app

    @property
    def is_editable(self) -> bool:
        """Já foi lido e não está em uso por nenhuma etapa."""
        return self.work is not None and (
            self.status.needs_review or self.status is Status.READY
            or self.status is Status.ERROR)

    def fail(self, step: Step, message: str) -> None:
        self.status, self.failed, self.error = Status.ERROR, step, message

    def set_status(self, status: Status) -> None:
        self.status, self.failed, self.error = status, None, ""

    @property
    def display_name(self) -> str:
        return self.chosen.title or self.current.title or self.source.stem


def _differs(chosen: str, suggested: str) -> bool:
    a, b = chosen.strip().casefold(), suggested.strip().casefold()
    return bool(a and b and a != b)


def review_reasons(book: Book) -> list[str]:
    """O que ainda falta resolver no livro. Lista vazia: nada a conferir."""
    cho, sug = book.chosen, book.suggested
    reasons = []
    if not cho.title:
        reasons.append("Falta o título.")
    if not cho.authors:
        reasons.append("Falta o autor.")
    if _differs(cho.title, sug.title):
        reasons.append("A busca sugere outro título.")
    if _differs(cho.authors, sug.authors):
        reasons.append("A busca sugere outro autor.")
    if _differs(cho.series, sug.series):
        reasons.append("A busca sugere outra série.")
    if not cho.cover_path and book.fmt != "pdf":
        reasons.append("Falta a capa.")
    return reasons


def assess(book: Book) -> Status:
    """Estado do livro depois da busca (regras no DESIGN.md)."""
    reasons = review_reasons(book)
    if not reasons:
        return Status.READY
    return Status.NO_COVER if reasons == ["Falta a capa."] else Status.REVIEW
