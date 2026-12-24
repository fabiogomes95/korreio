"""Tokens do DESIGN.md, QPalette, QSS, fontes e ícones. Única fonte de cor e fonte."""
from __future__ import annotations

import re
import tempfile
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import (
    QColor, QFont, QFontDatabase, QIcon, QPainter, QPalette, QPixmap,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication, QWidget

TOKENS = {
    "bg": "#0F1012",
    "surface": "#16181B",
    "raised": "#1E2025",
    "line": "#26292E",
    "line_strong": "#6B717B",
    "text": "#E4E6EA",
    "text_muted": "#A0A5AE",
    "text_disabled": "#6B717B",
    "accent": "#D99B26",
    "accent_hover": "#E5AB3D",
    "accent_pressed": "#BF8720",
    "on_accent": "#16120A",
    "ok": "#86AD8E",
    "warning": "#D99B26",
    "danger": "#DB7A72",
    "danger_surface": "#2A1B1B",
    "danger_line": "#74423F",
}

_ICONS = Path(__file__).parent / "icons"
# O QSS só aceita imagem em arquivo, então o sinal do checkbox é gerado aqui.
_assets = tempfile.TemporaryDirectory(prefix="korreio-ui-")

_QSS = """
QDialog { background: @surface; }
QMainWindow, QStackedWidget, QListView { background: @bg; }
QWidget { color: @text; }
QListView { border: none; outline: none; }
#TopBar, #Review, #ReviewBody, #Actions, #Footer, #Notice, QStatusBar { background: @surface; }
#TopBar, #Notice { border-bottom: 1px solid @line; }
#Actions, #Footer, QStatusBar { border-top: 1px solid @line; }
QStatusBar::item { border: none; }
QScrollArea { border: none; background: @surface; }

QLabel[role="muted"] { color: @text_muted; }
QLabel[role="warning"] { color: @warning; }
QLabel[role="danger"] { color: @danger; }

QPushButton {
    background: @raised; color: @text; border: 1px solid @line;
    border-radius: 5px; padding: 0 12px; min-height: 28px;
}
QPushButton:hover, QPushButton:focus { border-color: @line_strong; }
QPushButton:pressed { background: @line; }
QPushButton:disabled { color: @text_disabled; border-color: @line; }
QPushButton[compact="true"] { min-height: 22px; padding: 0 8px; }
QPushButton#Primary { background: @accent; color: @on_accent; border-color: @accent; font-weight: 600; }
QPushButton#Primary:hover { background: @accent_hover; border-color: @accent_hover; }
QPushButton#Primary:pressed { background: @accent_pressed; border-color: @accent_pressed; }
QPushButton#Primary:focus { border-color: @text; }
QPushButton#Primary:disabled { background: @raised; color: @text_disabled; border-color: @line; }
QPushButton#Danger { background: transparent; color: @danger; border-color: @danger_line; }
QPushButton#Danger:hover, QPushButton#Danger:focus { background: @danger_surface; }
QPushButton#Danger:disabled { color: @text_disabled; border-color: @line; }
QToolButton { background: transparent; border: 1px solid transparent; border-radius: 5px; padding: 2px; }
QToolButton:hover { background: @raised; }
QToolButton:focus { border-color: @accent; }

QLineEdit, QPlainTextEdit {
    background: @bg; color: @text; border: 1px solid @line_strong; border-radius: 5px;
    selection-background-color: @accent; selection-color: @on_accent;
}
QLineEdit { padding: 0 8px; min-height: 30px; }
QPlainTextEdit { padding: 4px; }
QLineEdit:focus, QPlainTextEdit:focus { border-color: @accent; }
QLineEdit:disabled, QPlainTextEdit:disabled { color: @text_muted; border-color: @line; }

QCheckBox, QRadioButton { spacing: 8px; background: transparent; }
QCheckBox:disabled, QRadioButton:disabled { color: @text_disabled; }
QCheckBox::indicator, QRadioButton::indicator {
    width: 14px; height: 14px; background: @bg; border: 1px solid @line_strong;
}
QCheckBox::indicator { border-radius: 3px; }
QCheckBox::indicator:checked { background: @accent; border-color: @accent; image: url(@check); }
QCheckBox::indicator:checked:disabled { background: @line_strong; border-color: @line_strong; }
QCheckBox::indicator:focus, QRadioButton::indicator:focus { border-color: @accent; }
QRadioButton::indicator { border-radius: 8px; }
QRadioButton::indicator:checked { width: 6px; height: 6px; border: 5px solid @accent; }
QRadioButton::indicator:disabled { border-color: @line; }

#Cover { background: @bg; border: 1px solid @line; color: @text_muted; }
#ErrorBox { background: @danger_surface; border: 1px solid @danger_line; border-radius: 5px; }
#DropArea { border: 1px dashed @line_strong; border-radius: 5px; }
#DropArea[over="true"] { background: @surface; border-color: @text_muted; }

QSplitter::handle { background: @line; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: @line_strong; border-radius: 3px; margin: 2px; min-height: 32px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QToolTip { background: @raised; color: @text; border: 1px solid @line; padding: 4px; }
QMenu { background: @raised; border: 1px solid @line; padding: 4px; }
QMenu::item { padding: 6px 16px; border-radius: 3px; }
QMenu::item:selected { background: @line; }
"""


def color(token: str) -> QColor:
    return QColor(TOKENS[token])


def _tabular(font: QFont) -> QFont:
    font.setFeature(QFont.Tag("tnum"), 1)
    return font


def ui_font(delta: float = 0, bold: bool = False) -> QFont:
    font = QFont(QApplication.font())
    font.setPointSizeF(font.pointSizeF() + delta)
    if bold:
        font.setWeight(QFont.Weight.DemiBold)
    return _tabular(font)


def mono_font(delta: float = -1) -> QFont:
    font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
    font.setPointSizeF(QApplication.font().pointSizeF() + delta)
    return _tabular(font)


@lru_cache(maxsize=None)
def pixmap(name: str, token: str, size: int = 16, ratio: float = 1.0) -> QPixmap:
    svg = (_ICONS / f"{name}.svg").read_text("utf-8").replace("currentColor", TOKENS[token])
    px = round(size * ratio)
    pm = QPixmap(px, px)
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    QSvgRenderer(QByteArray(svg.encode())).render(painter, QRectF(0, 0, px, px))
    painter.end()
    pm.setDevicePixelRatio(ratio)
    return pm


def icon(name: str, token: str = "text") -> QIcon:
    result = QIcon()
    for ratio in (1.0, 2.0):
        result.addPixmap(pixmap(name, token, 16, ratio))
        result.addPixmap(pixmap(name, "text_disabled", 16, ratio), QIcon.Mode.Disabled)
    return result


def set_role(widget: QWidget, name: str, value: str) -> None:
    """Muda uma propriedade usada no QSS e reaplica o estilo."""
    if widget.property(name) != value:
        widget.setProperty(name, value)
        widget.style().unpolish(widget)
        widget.style().polish(widget)


def apply(app: QApplication) -> None:
    app.setStyle("Fusion")
    role = QPalette.ColorRole
    palette = QPalette()
    for r, token in {
        role.Window: "surface", role.WindowText: "text", role.Base: "bg",
        role.AlternateBase: "surface", role.Text: "text", role.Button: "raised",
        role.ButtonText: "text", role.ToolTipBase: "raised", role.ToolTipText: "text",
        role.PlaceholderText: "text_muted", role.Highlight: "accent",
        role.HighlightedText: "on_accent", role.Mid: "line", role.Accent: "accent",
    }.items():
        palette.setColor(r, color(token))
    for r in (role.WindowText, role.Text, role.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, r, color("text_disabled"))
    app.setPalette(palette)
    app.setFont(_tabular(QFont(app.font())))

    check = Path(_assets.name) / "check.svg"
    check.write_text((_ICONS / "check.svg").read_text("utf-8")
                     .replace("currentColor", TOKENS["on_accent"])
                     .replace('stroke-width="2"', 'stroke-width="3"'), "utf-8")
    values = {**TOKENS, "check": check.as_posix()}
    app.setStyleSheet(re.sub(r"@(\w+)", lambda m: values[m[1]], _QSS))
