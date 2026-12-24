"""Faixa discreta de aviso, abaixo da barra superior."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from . import theme


class NoticeBar(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("Notice")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 8, 16, 8)
        lay.setSpacing(8)
        icon = QLabel()
        icon.setPixmap(theme.pixmap("warning", "warning", 16, self.devicePixelRatioF()))
        self.text = QLabel()
        lay.addWidget(icon)
        lay.addWidget(self.text, 1)
        self._timer = QTimer(self, singleShot=True)
        self._timer.timeout.connect(self._show_standing)
        self._standing = ""
        self.hide()

    def show_message(self, text: str) -> None:
        """Aviso passageiro; depois volta o permanente, se houver."""
        self.text.setText(text)
        self.show()
        self._timer.start(8000)

    def set_standing(self, text: str) -> None:
        """Aviso que fica até a causa sumir. Texto vazio remove."""
        if text != self._standing:
            self._standing = text
            if not self._timer.isActive():
                self._show_standing()

    def _show_standing(self) -> None:
        self.text.setText(self._standing)
        self.setVisible(bool(self._standing))
