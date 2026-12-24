"""Tela vazia: uma área para soltar arquivos e uma ação."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QVBoxLayout, QWidget

from . import theme


class DropArea(QWidget):
    chooseRequested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.frame = QFrame()
        self.frame.setObjectName("DropArea")
        inner = QVBoxLayout(self.frame)
        inner.setContentsMargins(32, 32, 32, 32)
        inner.setSpacing(0)

        title = QLabel("Arraste livros aqui para conferir\nmetadados e enviar ao Kindle")
        title.setFont(theme.ui_font(4, bold=True))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        formats = QLabel(".epub · .mobi · .azw3 · .pdf")
        formats.setFont(theme.mono_font())
        formats.setProperty("role", "muted")
        formats.setAlignment(Qt.AlignmentFlag.AlignCenter)
        choose = QPushButton("Escolher livros")
        choose.setToolTip("Ctrl+O")
        choose.clicked.connect(self.chooseRequested)

        inner.addStretch(1)
        inner.addWidget(title)
        inner.addSpacing(12)
        inner.addWidget(formats)
        inner.addSpacing(24)
        inner.addWidget(choose, 0, Qt.AlignmentFlag.AlignHCenter)
        inner.addStretch(1)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 24, 24, 24)
        outer.addWidget(self.frame)

    def set_over(self, over: bool) -> None:
        theme.set_role(self.frame, "over", "true" if over else "false")
