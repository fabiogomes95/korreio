"""Pergunta sobre um conflito real: o livro já existe no destino."""
from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QMessageBox, QWidget


def ask(parent: QWidget, title: str, where: str, accept: str,
        more: bool) -> tuple[bool, bool] | None:
    """(substituir, aplicar a todos). None: cancelar o envio."""
    box = QMessageBox(parent)
    box.setWindowTitle(f"Já existe no {where}")
    box.setText(f"“{title}” já está no {where}.")
    replace = box.addButton(accept, QMessageBox.ButtonRole.AcceptRole)
    skip = box.addButton("Pular", QMessageBox.ButtonRole.DestructiveRole)
    cancel = box.addButton("Cancelar envio", QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(skip)
    box.setEscapeButton(cancel)
    every = QCheckBox("Aplicar a todos")
    if more:
        box.setCheckBox(every)
    box.exec()
    clicked = box.clickedButton()
    if clicked not in (replace, skip):
        return None
    return clicked is replace, every.isChecked()
