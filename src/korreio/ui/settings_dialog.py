"""Configurações: acesso ao Kindle e biblioteca do Calibre."""
from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtGui import QIntValidator
from PySide6.QtWidgets import (
    QDialog, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QRadioButton, QVBoxLayout, QWidget,
)

from ..core.config import Config
from ..core.pipeline import describe
from . import theme
from .engine import Engine
from .tasks import Tasks


class SettingsDialog(QDialog):
    def __init__(self, parent: QWidget, cfg: Config, engine: Engine, tasks: Tasks) -> None:
        super().__init__(parent)
        self._cfg, self._engine, self._tasks = cfg, engine, tasks
        self.setWindowTitle("Configurações")
        self.setMinimumWidth(520)

        self.host = QLineEdit(cfg.kindle_host)
        self.host.setPlaceholderText("192.168.0.10")
        self.port = QLineEdit(str(cfg.kindle_port))
        self.port.setValidator(QIntValidator(1, 65535, self))
        self.port.setFixedWidth(72)
        for edit in (self.host, self.port):
            edit.setFont(theme.mono_font())
        self.user = QLineEdit(cfg.kindle_user)
        self.password = QLineEdit(cfg.ssh_password)
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.folder = QLineEdit(cfg.kindle_dir)
        self.library = QLineEdit(cfg.calibre_library)
        self.library.setPlaceholderText("Opcional")
        self.find = QPushButton("Procurar na rede")
        self.find.clicked.connect(self._discover)
        self.key = QPushButton("Instalar chave no Kindle")
        self.key.setToolTip("Com a chave, o envio deixa de depender da senha")
        self.key.clicked.connect(self._install_key)
        choose = QPushButton("Escolher")
        choose.clicked.connect(self._choose_library)

        self.by_usb = QRadioButton("Cabo USB")
        self.by_ssh = QRadioButton("Wi-Fi (SSH)")
        self.by_ssh.setToolTip("Precisa de jailbreak e SSH ligado no Kindle")
        (self.by_ssh if cfg.connection == "ssh" else self.by_usb).setChecked(True)
        self.by_ssh.toggled.connect(self._show_connection)
        usb_help = QLabel("Funciona com qualquer Kindle que apareça como disco no computador. "
                          "Os livros vão em AZW3, ou em EPUB se houver KOReader.")
        usb_help.setWordWrap(True)
        usb_help.setProperty("role", "muted")

        self.form = form = QFormLayout()
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(8)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        form.addRow(self._heading("Kindle"))
        form.addRow("Enviar por", self._row(self.by_usb, self.by_ssh, stretch=False))
        form.addRow("", usb_help)
        form.addRow("IP", self._row(self.host, QLabel("Porta"), self.port, self.find))
        form.addRow("Usuário", self.user)
        form.addRow("Senha", self._row(self.password, self.key))
        form.addRow("Pasta", self.folder)
        form.addRow(self._heading("Calibre"))
        form.addRow("Biblioteca", self._row(self.library, choose))

        self._usb_rows = [usb_help]
        self._ssh_rows = [self.host.parentWidget(), self.user, self.password.parentWidget(),
                          self.folder]

        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.setMinimumHeight(36)
        cancel = QPushButton("Cancelar")
        cancel.setAutoDefault(False)
        cancel.clicked.connect(self.reject)
        save = QPushButton("Salvar")
        save.setDefault(True)
        save.clicked.connect(self._save)
        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        buttons.addStretch(1)
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        for button in (self.find, self.key, choose):
            button.setAutoDefault(False)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)
        root.addLayout(form)
        root.addWidget(self.message)
        root.addLayout(buttons)
        self._show_connection()

    def _show_connection(self) -> None:
        ssh = self.by_ssh.isChecked()
        for widget in self._usb_rows:
            self.form.setRowVisible(widget, not ssh)
        for widget in self._ssh_rows:
            self.form.setRowVisible(widget, ssh)
        self.adjustSize()

    @staticmethod
    def _heading(text: str) -> QLabel:
        label = QLabel(text)
        label.setFont(theme.ui_font(0, bold=True))
        label.setMinimumHeight(28)
        return label

    @staticmethod
    def _row(*widgets: QWidget, stretch: bool = True) -> QWidget:
        holder = QWidget()
        row = QHBoxLayout(holder)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        for i, widget in enumerate(widgets):
            row.addWidget(widget, 1 if stretch and i == 0 else 0)
        if not stretch:
            row.setSpacing(24)
            row.addStretch(1)
        return holder

    def _say(self, text: str, role: str = "muted") -> None:
        self.message.setText(text)
        theme.set_role(self.message, "role", role)

    def _values(self) -> Config:
        return replace(
            self._cfg, connection="ssh" if self.by_ssh.isChecked() else "usb",
            kindle_host=self.host.text().strip(),
            kindle_port=int(self.port.text() or 22),
            kindle_user=self.user.text().strip() or "root",
            ssh_password=self.password.text(),
            kindle_dir=self.folder.text().strip() or "/mnt/us/books",
            calibre_library=self.library.text().strip())

    def _busy(self, busy: bool) -> None:
        self.find.setEnabled(not busy)
        self.key.setEnabled(not busy)

    def _start(self, text: str, work, done) -> None:
        self._busy(True)
        self._say(text)

        def finished(result) -> None:
            self._busy(False)
            done(result)

        def failed(error: Exception) -> None:
            self._busy(False)
            self._say(describe(error), "danger")
        self._tasks.run("status", work, finished, failed)

    def _discover(self) -> None:
        cfg = self._values()

        def done(host: str | None) -> None:
            if host is None:
                self._say("Kindle não encontrado. Confira se ele está acordado, na mesma "
                          "rede e com o SSH ligado.", "warning")
            else:
                self.host.setText(host)
                self._say(f"Kindle encontrado em {host}.")
        self._start("Procurando na rede", lambda: self._engine.discover(cfg), done)

    def _install_key(self) -> None:
        cfg = self._values()
        if not cfg.kindle_host:
            self._say("Informe o IP ou use Procurar na rede.", "warning")
            return
        self._start("Instalando a chave", lambda: self._engine.install_key(cfg),
                    lambda _: self._say("Chave instalada. O envio não depende mais da senha."))

    def _choose_library(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Biblioteca do Calibre", self.library.text())
        if path:
            self.library.setText(path)

    def _save(self) -> None:
        values = self._values()
        if values.calibre_library and not values.has_library:
            self._say("Esta pasta não é uma biblioteca do Calibre.", "danger")
            self.library.setFocus()
            return
        for name in ("connection", "kindle_host", "kindle_port", "kindle_user", "ssh_password",
                     "kindle_dir", "calibre_library"):
            setattr(self._cfg, name, getattr(values, name))
        self._engine.save(self._cfg)
        self.accept()
