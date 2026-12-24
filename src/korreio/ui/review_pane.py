"""Conferência do livro selecionado. Toda edição vai direto para `book.chosen`."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from ..core.models import Book, Status, Step, review_reasons
from . import theme
from .cover_picker import CoverPicker
from .field_row import ElidedLabel, FieldRow


class ReviewPane(QWidget):
    edited = Signal()
    readyRequested = Signal()
    retryRequested = Signal()
    coverSearchRequested = Signal()
    manualRequested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("Review")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setMinimumWidth(530)
        self._book: Book | None = None
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        body = QWidget()
        body.setObjectName("ReviewBody")
        lay = QVBoxLayout(body)
        lay.setContentsMargins(20, 16, 20, 20)
        lay.setSpacing(16)

        header = QVBoxLayout()
        header.setSpacing(2)
        self.title = ElidedLabel()
        self.title.setFont(theme.ui_font(2, bold=True))
        self.reason = QLabel()
        self.reason.setWordWrap(True)
        header.addWidget(self.title)
        header.addWidget(self.reason)
        lay.addLayout(header)

        self.error_box = QFrame()
        self.error_box.setObjectName("ErrorBox")
        error = QVBoxLayout(self.error_box)
        error.setContentsMargins(12, 12, 12, 12)
        error.setSpacing(12)
        self.error_text = QLabel()
        self.error_text.setWordWrap(True)
        self.error_text.setTextFormat(Qt.TextFormat.PlainText)
        self.error_text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.retry = QPushButton(theme.icon("refresh"), "")
        self.retry.clicked.connect(self.retryRequested)
        self.manual = QPushButton(theme.icon("edit"), "Editar manualmente")
        self.manual.clicked.connect(self.manualRequested)
        actions.addWidget(self.retry)
        actions.addWidget(self.manual)
        actions.addStretch(1)
        error.addWidget(self.error_text)
        error.addLayout(actions)
        lay.addWidget(self.error_box)

        self.fields = QWidget()
        fields = QVBoxLayout(self.fields)
        fields.setContentsMargins(0, 0, 0, 0)
        fields.setSpacing(12)
        self.covers = CoverPicker()
        self.covers.searchRequested.connect(self.coverSearchRequested)
        self.f_title = FieldRow("Título")
        self.f_authors = FieldRow("Autor")
        self.f_series = FieldRow("Série", with_index=True)
        self.f_comments = FieldRow("Sinopse", multiline=True)
        fields.addWidget(self.covers)
        fields.addSpacing(4)
        self.rows = (self.f_title, self.f_authors, self.f_series, self.f_comments)
        for row in self.rows:
            fields.addWidget(row)
            row.changed.connect(self._store)
        self.covers.changed.connect(self._store)
        lay.addWidget(self.fields)
        lay.addStretch(1)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setWidget(body)
        root.addWidget(self.scroll, 1)

        self.actions = QWidget()
        self.actions.setObjectName("Actions")
        self.actions.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        bar = QHBoxLayout(self.actions)
        bar.setContentsMargins(20, 8, 20, 8)
        self.ready = QPushButton(theme.icon("check"), "Marcar como pronto")
        self.ready.clicked.connect(self.readyRequested)
        bar.addStretch(1)
        bar.addWidget(self.ready)
        root.addWidget(self.actions)

    def load(self, book: Book) -> None:
        new_book = book is not self._book
        self._book = book
        cho, cur, sug = book.chosen, book.current, book.suggested
        self.load_covers()
        for row, keys in ((self.f_title, ("title",)), (self.f_authors, ("authors",)),
                          (self.f_series, ("series", "series_index")),
                          (self.f_comments, ("comments",))):
            row.load(*(tuple(getattr(m, k) for k in keys) for m in (cho, cur, sug)))
        self.refresh()
        if new_book:
            self.scroll.verticalScrollBar().setValue(0)

    def load_covers(self) -> None:
        """Só as capas, para não mexer no cursor de quem está digitando."""
        if self._book is not None:
            self.covers.load(*(m.cover_path for m in (
                self._book.chosen, self._book.current, self._book.suggested)))

    def refresh(self) -> None:
        """Atualiza o que depende do estado, sem mexer no que está sendo digitado."""
        book = self._book
        if book is None:
            return
        status = book.status
        self.title.set_full_text(book.display_name)
        if status.needs_review:
            extra = ("Mesmo título e autor na biblioteca."
                     if status is Status.IN_CALIBRE else " ".join(review_reasons(book))
                     or "Se estiver tudo certo, marque como pronto.")
            self.reason.setText(f"{status.label}. {extra}".strip())
        else:
            self.reason.setText(status.label)
        role = ("warning" if status.needs_review
                else "danger" if status is Status.ERROR else "muted")
        theme.set_role(self.reason, "role", role)
        self.error_text.setText(book.error)
        self.error_box.setVisible(status is Status.ERROR)
        self.retry.setText({Step.SEARCH: "Tentar outra busca", Step.SEND: "Enviar de novo"}
                           .get(book.failed, "Tentar de novo"))
        self.manual.setVisible(book.failed is not Step.PREPARE)
        self.fields.setVisible(status is not Status.ERROR)
        editable = book.is_editable
        self.covers.set_editable(editable)
        for row in self.rows:
            row.setEnabled(editable)
        self.actions.setVisible(status.needs_review)
        self.ready.setEnabled(bool(book.chosen.title))
        self.ready.setToolTip("" if book.chosen.title else "Preencha o título")

    def focus_title(self) -> None:
        self.f_title.edit.setFocus()

    def _store(self) -> None:
        if self._book is None:
            return
        chosen = self._book.chosen
        (chosen.title,) = self.f_title.value()
        (chosen.authors,) = self.f_authors.value()
        chosen.series, chosen.series_index = self.f_series.value()
        (chosen.comments,) = self.f_comments.value()
        chosen.cover_path = self.covers.value()
        self.refresh()
        self.edited.emit()
