"""Entrada do KOrreio (PySide6)."""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from . import APP_ID, APP_NAME
from .ui import mock, theme
from .ui.main_window import MainWindow


def _scene(args: list[str]) -> str | None:
    """`--mock [livros|vazio|enviando]` abre a prévia."""
    if "--mock" not in args:
        return None
    rest = args[args.index("--mock") + 1:]
    scene = rest[0] if rest else mock.SCENES[0]
    if scene not in mock.SCENES:
        sys.exit(f"Prévia desconhecida: {scene}. Use: {', '.join(mock.SCENES)}.")
    return scene


def main() -> int:
    scene = _scene(sys.argv[1:])
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setDesktopFileName(APP_ID)
    icon = Path(__file__).resolve().parents[2] / "data" / f"{APP_ID}.svg"
    if icon.exists():
        app.setWindowIcon(QIcon(str(icon)))
    theme.apply(app)
    window = MainWindow(scene)
    window.show()
    window.add_paths([a for a in sys.argv[1:] if not a.startswith("--")] if scene is None else [])
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
