"""Campo da conferência: o valor que vale e, embaixo, a sugestão da busca."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QSizePolicy,
    QVBoxLayout, QWidget,
)

from . import theme

LABEL_WIDTH = 64


class ElidedLabel(QLabel):
    """QLabel de uma linha que corta com reticências e mostra tudo na dica."""

    def __init__(self) -> None:
        super().__init__()
        self._full = ""
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

    def set_full_text(self, text: str) -> None:
        self._full = " ".join(text.split())
        self._elide()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._elide()

    def _elide(self) -> None:
        shown = QFontMetrics(self.font()).elidedText(
            self._full, Qt.TextElideMode.ElideRight, self.width())
        self.setText(shown)
        self.setToolTip(self._full if shown != self._full else "")


class FieldRow(QWidget):
    changed = Signal()

    def __init__(self, label: str, *, multiline: bool = False, with_index: bool = False) -> None:
        super().__init__()
        self._current: tuple[str, ...] = ()
        self._suggested: tuple[str, ...] = ()
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        name = QLabel(label)
        name.setProperty("role", "muted")
        name.setFixedWidth(LABEL_WIDTH)
        name.setMinimumHeight(32)
        name.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight)
        root.addWidget(name, 0, Qt.AlignmentFlag.AlignTop)

        column = QVBoxLayout()
        column.setSpacing(4)
        root.addLayout(column, 1)
        line = QHBoxLayout()
        line.setSpacing(8)
        column.addLayout(line)

        self.edit: QLineEdit | QPlainTextEdit
        if multiline:
            self.edit = QPlainTextEdit()
            self.edit.setTabChangesFocus(True)
            self.edit.setFixedHeight(96)
            self.edit.setPlaceholderText("Sem sinopse")
        else:
            self.edit = QLineEdit()
        self.edit.setAcceptDrops(False)  # arquivo solto aqui vai para a fila
        self.edit.setAccessibleName(label)
        self.edit.textChanged.connect(self._on_edit)
        line.addWidget(self.edit, 1)

        self.index: QLineEdit | None = None
        if with_index:
            number = QLabel("Nº")
            number.setProperty("role", "muted")
            self.index = QLineEdit()
            self.index.setAcceptDrops(False)
            self.index.setAccessibleName("Número na série")
            self.index.setFixedWidth(64)
            self.index.textChanged.connect(self._on_edit)
            line.addWidget(number)
            line.addWidget(self.index)

        self.hint = QWidget()
        hint = QHBoxLayout(self.hint)
        hint.setContentsMargins(0, 0, 0, 0)
        hint.setSpacing(8)
        self.hint_text = ElidedLabel()
        self.hint_text.setFont(theme.ui_font(-1))
        self.hint_text.setProperty("role", "muted")
        self.hint_button = QPushButton()
        self.hint_button.setProperty("compact", True)
        self.hint_button.setFont(theme.ui_font(-1))
        self.hint_button.clicked.connect(self._on_hint)
        hint.addWidget(self.hint_text, 1)
        hint.addWidget(self.hint_button)
        column.addWidget(self.hint)

    def load(self, value: tuple[str, ...], current: tuple[str, ...],
             suggested: tuple[str, ...]) -> None:
        self._current, self._suggested = current, suggested
        self._set_value(value)

    def value(self) -> tuple[str, ...]:
        text = (self.edit.toPlainText() if isinstance(self.edit, QPlainTextEdit)
                else self.edit.text()).strip()
        return (text,) if self.index is None else (text, self.index.text().strip())

    def _set_value(self, value: tuple[str, ...]) -> None:
        widgets = [self.edit] if self.index is None else [self.edit, self.index]
        for widget, text in zip(widgets, value):
            widget.blockSignals(True)
            if isinstance(widget, QPlainTextEdit):
                widget.setPlainText(text)
            else:
                widget.setText(text)
                widget.setCursorPosition(0)
            widget.blockSignals(False)
        self._refresh_hint()

    def _on_edit(self) -> None:
        self._refresh_hint()
        self.changed.emit()

    def _on_hint(self) -> None:
        applied = self.value() == self._suggested
        self._set_value(self._current if applied else self._suggested)
        self.changed.emit()

    def _refresh_hint(self) -> None:
        has_suggestion = bool(self._suggested[0]) and self._suggested != self._current
        self.hint.setVisible(has_suggestion)
        if not has_suggestion:
            return
        if self.value() == self._suggested:
            self.hint_text.set_full_text("Sugestão aplicada")
            self.hint_button.setText("Desfazer")
        else:
            text = self._suggested[0]
            if len(self._suggested) > 1 and self._suggested[1]:
                text += f", nº {self._suggested[1]}"
            self.hint_text.set_full_text(f"Sugerido: {text}")
            self.hint_button.setText("Usar")
