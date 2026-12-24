"""Capa atual × sugerida, em 2:3, com a escolha de qual usar."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QButtonGroup, QHBoxLayout, QLabel, QPushButton, QRadioButton, QVBoxLayout, QWidget,
)

from . import theme
from .queue_list import format_size

COVER_W, COVER_H = 140, 210


class _Option(QWidget):
    def __init__(self, caption: str) -> None:
        super().__init__()
        self.path: str | None = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        self.image = QLabel()
        self.image.setObjectName("Cover")
        self.image.setFixedSize(COVER_W, COVER_H)
        self.image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.radio = QRadioButton(caption)
        self.info = QLabel()
        self.info.setProperty("role", "muted")
        self.info.setFont(theme.mono_font(-2))
        lay.addWidget(self.image)
        lay.addWidget(self.radio)
        lay.addWidget(self.info)

    def load(self, path: str | None, empty_text: str) -> None:
        pm = QPixmap(path) if path else QPixmap()
        self.path = path if not pm.isNull() else None
        self.radio.setEnabled(self.path is not None)
        if self.path is None:
            self.image.setText(empty_text)
            self.info.setText("")
            return
        ratio = self.devicePixelRatioF()
        shown = pm.scaled(round((COVER_W - 2) * ratio), round((COVER_H - 2) * ratio),
                          Qt.AspectRatioMode.KeepAspectRatio,
                          Qt.TransformationMode.SmoothTransformation)
        shown.setDevicePixelRatio(ratio)
        self.image.setPixmap(shown)
        self.info.setText(f"{pm.width()} × {pm.height()} · "
                          f"{format_size(Path(self.path).stat().st_size)}")


class CoverPicker(QWidget):
    changed = Signal()
    searchRequested = Signal()

    def __init__(self) -> None:
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(20)
        self._chosen: str | None = None
        self.current = _Option("Atual")
        self.suggested = _Option("Sugerida")
        self.group = QButtonGroup(self)
        for option in (self.current, self.suggested):
            self.group.addButton(option.radio)
            lay.addWidget(option, 0, Qt.AlignmentFlag.AlignTop)
        self.group.buttonClicked.connect(lambda _: self.changed.emit())
        self.search = QPushButton(theme.icon("image"), "Buscar outra capa")
        self.search.clicked.connect(self.searchRequested)
        lay.addWidget(self.search, 0, Qt.AlignmentFlag.AlignTop)
        lay.addStretch(1)

    def load(self, chosen: str | None, current: str | None, suggested: str | None) -> None:
        self._chosen = chosen
        self.current.load(current, "Sem capa")
        self.suggested.load(suggested, "Nada encontrado")
        self.group.setExclusive(False)
        self.current.radio.setChecked(bool(chosen) and chosen == self.current.path)
        self.suggested.radio.setChecked(bool(chosen) and chosen == self.suggested.path
                                        and chosen != self.current.path)
        self.group.setExclusive(True)

    def set_editable(self, editable: bool) -> None:
        """Trava só os controles: imagem desativada ficaria cinza."""
        self.search.setEnabled(editable)
        for option in (self.current, self.suggested):
            option.radio.setEnabled(editable and option.path is not None)

    def value(self) -> str | None:
        for option in (self.current, self.suggested):
            if option.radio.isChecked():
                return option.path
        # Nenhuma marcada: a escolhida é uma sugestão anterior, que saiu da tela.
        return self._chosen
