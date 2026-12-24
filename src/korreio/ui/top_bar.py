"""Barra superior: contagem e ações da fila."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from ..core.models import Book, Status
from . import theme


class TopBar(QWidget):
    addRequested = Signal()
    searchRequested = Signal()
    sendRequested = Signal()
    cancelRequested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("TopBar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setFixedHeight(48)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 0, 12, 0)
        lay.setSpacing(8)
        name = QLabel("KOrreio")
        name.setFont(theme.ui_font(1, bold=True))
        self.count = QLabel()
        self.count.setProperty("role", "muted")
        self.add = QPushButton(theme.icon("plus"), "Adicionar")
        self.add.setToolTip("Ctrl+O")
        self.add.clicked.connect(self.addRequested)
        self.search = QPushButton(theme.icon("refresh"), "Rebuscar")
        self.search.setToolTip("Buscar de novo os metadados do livro selecionado")
        self.search.clicked.connect(self.searchRequested)
        self.send = QPushButton(theme.icon("send", "on_accent"), "Enviar")
        self.send.setObjectName("Primary")
        self.send.setToolTip("Ctrl+Enter")
        self.send.clicked.connect(self.sendRequested)
        self.cancel = QPushButton(theme.icon("stop", "danger"), "Cancelar")
        self.cancel.setObjectName("Danger")
        self.cancel.clicked.connect(self.cancelRequested)
        lay.addWidget(name)
        lay.addWidget(self.count)
        lay.addStretch(1)
        for button in (self.add, self.search, self.send, self.cancel):
            lay.addWidget(button)

    def refresh(self, books: list[Book], selected: Book | None,
                activity: str, can_send: bool, canceling: bool) -> None:
        total = len(books)
        text = f"· {total} livro" + ("" if total == 1 else "s")
        review = sum(b.status.needs_review for b in books)
        if activity:
            text += f", {activity}"
        elif review:
            text += f", {review} para conferir"
        self.count.setText(text)

        ready = sum(b.status is Status.READY for b in books)
        self.send.setText(f"Enviar ({ready})" if ready else "Enviar")
        self.send.setEnabled(ready > 0 and can_send)
        self.send.setVisible(not activity)
        self.cancel.setVisible(bool(activity))
        self.cancel.setText("Cancelando" if canceling else "Cancelar")
        self.cancel.setEnabled(not canceling)
        self.search.setEnabled(selected is not None and selected.is_editable)
