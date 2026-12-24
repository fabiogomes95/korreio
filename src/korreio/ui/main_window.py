"""Janela principal: troca de tela, atalhos, destinos e barra de status."""
from __future__ import annotations

import tempfile
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox, QFileDialog, QHBoxLayout, QLabel, QMainWindow, QPushButton,
    QSplitter,
    QStackedWidget, QToolButton, QVBoxLayout, QWidget,
)

from ..core.config import Config
from ..core.kindle import KindleOffline
from ..core.models import Book, Status, Step
from ..core.pipeline import Delivery, describe
from ..core.usb import UsbKindle
from . import conflict_dialog, mock, theme
from .drop_area import DropArea
from .engine import Engine, Status as Integrations
from .notice_bar import NoticeBar
from .queue_list import QueueList
from .review_pane import ReviewPane
from .settings_dialog import SettingsDialog
from .tasks import Tasks
from .top_bar import TopBar

SUPPORTED = (".epub", ".mobi", ".azw3", ".azw", ".prc", ".kfx", ".pdf")
CALIBRE_OPEN = "Calibre aberto. Feche para adicionar livros."


class MainWindow(QMainWindow):
    def __init__(self, scene: str | None = None) -> None:
        super().__init__()
        self._is_mock = is_mock = scene is not None
        self.engine = mock.MockEngine() if is_mock else Engine()
        self.cfg = mock.config() if is_mock else Config.load()
        self.tasks = Tasks(self)
        self.books: list[Book] = []
        self._sending: list[Book] = []           # livros do envio em andamento
        self._deliveries: list[Delivery] = []    # entregas que ainda faltam
        self._removed: list[Book] = []           # tirados da fila durante a busca
        self._activity = ""
        self._canceling = False
        self._calibre_open = False
        self._checking = False
        self._cable: UsbKindle | None = None
        self.setWindowTitle("KOrreio")
        self.resize(1040, 780)
        self.setMinimumSize(820, 560)
        self.setAcceptDrops(True)

        self.drop = DropArea()
        self.drop.chooseRequested.connect(self.choose_files)
        self.top = TopBar()
        self.top.addRequested.connect(self.choose_files)
        self.top.searchRequested.connect(self.look_up_again)
        self.top.sendRequested.connect(lambda: self.send())
        self.top.cancelRequested.connect(self.cancel)
        self.notice = NoticeBar()
        self.stack = QStackedWidget()
        self.work = self._build_work()
        self.stack.addWidget(self.drop)
        self.stack.addWidget(self.work)

        central = QWidget()
        lay = QVBoxLayout(central)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self.top)
        lay.addWidget(self.notice)
        lay.addWidget(self.stack, 1)
        self.setCentralWidget(central)
        self._build_statusbar()

        for keys, slot in (("Ctrl+O", self.choose_files), ("Ctrl+Return", self.top.send.click),
                           ("Ctrl+Enter", self.top.send.click)):
            QShortcut(QKeySequence(keys), self, activated=slot)

        if scene is not None:
            self._mock_dir = tempfile.TemporaryDirectory(prefix="korreio-mock-")
            for book in mock.books(scene, Path(self._mock_dir.name)):
                self.queue.add_book(book)
            if scene == "enviando":
                self.send()
        self.refresh()

        self._poll = QTimer(self, interval=10_000)
        self._poll.timeout.connect(self.check_status)
        self._poll.start()
        self.check_status()

    # ------------------------------ montagem ------------------------------
    def _build_work(self) -> QWidget:
        self.queue = QueueList(self.books)
        self.queue.bookSelected.connect(self._on_selected)
        self.queue.removeRequested.connect(self.remove_selected)
        self.review = ReviewPane()
        self.review.edited.connect(self.queue.refresh)
        self.review.readyRequested.connect(self.mark_ready)
        self.review.retryRequested.connect(self.retry)
        self.review.coverSearchRequested.connect(self.next_cover)
        self.review.manualRequested.connect(self.edit_manually)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(1)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(self.queue)
        splitter.addWidget(self.review)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([340, 700])

        footer = QWidget()
        footer.setObjectName("Footer")
        footer.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        footer.setFixedHeight(44)
        row = QHBoxLayout(footer)
        row.setContentsMargins(16, 0, 16, 0)
        row.setSpacing(24)
        self.to_calibre = QCheckBox("Adicionar no Calibre")
        self.to_calibre.setChecked(
            self.cfg.add_to_calibre and (self._is_mock or self.cfg.has_library))
        self.to_kindle = QCheckBox("Mandar pro Kindle")
        self.to_kindle.setChecked(self.cfg.send_to_kindle)
        for box in (self.to_calibre, self.to_kindle):
            box.toggled.connect(self._on_destination)
            row.addWidget(box)
        row.addStretch(1)

        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(splitter, 1)
        lay.addWidget(footer)
        return page

    def _build_statusbar(self) -> None:
        content = QWidget()
        row = QHBoxLayout(content)
        row.setContentsMargins(16, 0, 0, 0)
        row.setSpacing(6)
        self.calibre_label, self.kindle_label = QLabel("Calibre: verificando"), QLabel("Kindle:")
        self.host_label = QLabel()
        for label in (self.calibre_label, QLabel("·"), self.kindle_label, self.host_label):
            label.setProperty("role", "muted")
            label.setFont(theme.ui_font(-1))
            row.addWidget(label)
        self.host_label.setFont(theme.mono_font(-1.5))
        bar = self.statusBar()
        bar.setSizeGripEnabled(False)
        bar.addWidget(content)
        self.eject_button = QPushButton(theme.icon("eject"), "Ejetar Kindle")
        self.eject_button.setProperty("compact", True)
        self.eject_button.clicked.connect(self.eject)
        self.eject_button.hide()
        bar.addPermanentWidget(self.eject_button)
        settings = QToolButton()
        settings.setIcon(theme.icon("settings", "text_muted"))
        settings.setToolTip("Configurações")
        settings.setAccessibleName("Configurações")
        settings.clicked.connect(self.open_settings)
        bar.addPermanentWidget(settings)

    # ------------------------------- estado -------------------------------
    def refresh(self) -> None:
        has_books = bool(self.books)
        self.top.setVisible(has_books)
        self.stack.setCurrentWidget(self.work if has_books else self.drop)
        if has_books and self.queue.current_book() is None:
            self.queue.select_row(0)
            self.queue.setFocus()
        self.queue.refresh()
        self.review.refresh()
        to_calibre = self.to_calibre.isChecked()
        blocked = to_calibre and self._calibre_open
        self.notice.set_standing(CALIBRE_OPEN if blocked and has_books else "")
        for box in (self.to_calibre, self.to_kindle):
            box.setEnabled(not self._activity)
        self.eject_button.setVisible(self._cable is not None)
        self.eject_button.setEnabled(not self._activity)
        self.top.refresh(self.books, self.queue.current_book(), self._activity,
                         (to_calibre or self.to_kindle.isChecked()) and not blocked,
                         self._canceling)

    def _on_selected(self, book: Book | None) -> None:
        if book is not None:
            self.review.load(book)
        self.refresh()

    # ------------------------------- ações --------------------------------
    def choose_files(self) -> None:
        patterns = " ".join(f"*{ext}" for ext in SUPPORTED)
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Escolher livros", str(Path.home()), f"Livros ({patterns})")
        self.add_paths(paths)

    def add_paths(self, paths: list[str]) -> None:
        known = {b.source for b in self.books}
        skipped = 0
        for path in map(Path, paths):
            if path in known:
                continue
            if path.suffix.lower() not in SUPPORTED or not path.is_file():
                skipped += 1
                continue
            book = Book(path, fmt=path.suffix.lower().lstrip("."), size=path.stat().st_size)
            self.queue.add_book(book)
            self._prepare(book)
            known.add(path)
        self.refresh()
        if skipped:
            self.notice.show_message(
                "Alguns arquivos ficaram de fora. Aceita .epub, .mobi, .azw3 e .pdf.")

    def remove_selected(self) -> None:
        book = self.queue.current_book()
        if book is None or book in self._sending:
            return
        self.queue.remove_book(book)
        if book.status is not Status.QUEUED and not book.status.is_active:
            self.engine.cleanup(book)
        else:
            self._removed.append(book)  # limpo quando o trabalho em curso terminar
        self.refresh()

    def mark_ready(self) -> None:
        book = self.queue.current_book()
        if book is not None and book.status.needs_review and book.chosen.title:
            book.set_status(Status.READY)
            self.refresh()

    def edit_manually(self) -> None:
        book = self.queue.current_book()
        if book is not None:
            book.set_status(Status.REVIEW)
            self.refresh()
            self.review.focus_title()

    # ------------------------- preparo e busca ----------------------------
    def _prepare(self, book: Book) -> None:
        self._work_on(book, self.engine.prepare)

    def look_up_again(self) -> None:
        book = self.queue.current_book()
        if book is not None and book.is_editable:
            self._work_on(book, self.engine.look_up)

    def retry(self) -> None:
        book = self.queue.current_book()
        if book is None or book.status is not Status.ERROR:
            return
        if book.failed is Step.PREPARE:
            self._prepare(book)
        elif book.failed is Step.SEARCH:
            self.look_up_again()
        else:
            book.set_status(Status.READY)
            self.send([book])
            self.refresh()

    def _work_on(self, book: Book, step) -> None:
        book.set_status(Status.QUEUED)
        self.refresh()

        def work() -> None:
            if book in self.books:
                step(book, self.cfg, lambda: self.tasks.post(self.refresh))
        self.tasks.run("books", work, lambda _: self._after_work(book),
                       lambda error: self.notice.show_message(describe(error)))

    def _after_work(self, book: Book) -> None:
        if book not in self.books:
            self.engine.cleanup(book)
            return
        if book is self.queue.current_book():
            self.review.load(book)
        self.refresh()

    def next_cover(self) -> None:
        book = self.queue.current_book()
        if book is None or not book.is_editable:
            return
        self.review.covers.search.setEnabled(False)
        previous = book.suggested.cover_path

        def done(changed: bool) -> None:
            if changed and previous and book.chosen.cover_path == previous:
                book.chosen.cover_path = book.suggested.cover_path  # já usava a sugerida
            if book is self.queue.current_book():
                self.review.load_covers()
                self.review.refresh()
            if not changed:
                self.notice.show_message("Nenhuma outra capa encontrada para este livro.")
        self.tasks.run("status", lambda: self.engine.next_cover(book), done,
                       lambda error: self.notice.show_message(describe(error)))

    # ------------------------------- envio --------------------------------
    def send(self, books: list[Book] | None = None) -> None:
        ready = books or [b for b in self.books if b.status is Status.READY]
        to_calibre, to_kindle = self.to_calibre.isChecked(), self.to_kindle.isChecked()
        if self._activity or not ready or not (to_calibre or to_kindle):
            return
        self._sending, self._canceling = ready, False
        self._activity = "verificando os destinos"
        for book in ready:
            book.set_status(Status.QUEUED)
        self.refresh()
        self.tasks.run("send", lambda: self.engine.plan(ready, self.cfg, to_calibre, to_kindle),
                       self._on_planned, self._stop_sending)

    def _on_planned(self, deliveries: list[Delivery]) -> None:
        self.check_status()
        if self._canceling or not self._resolve_conflicts(deliveries):
            self._stop_sending()
            return
        self._deliveries = deliveries
        self._next_delivery()

    def _resolve_conflicts(self, deliveries: list[Delivery]) -> bool:
        """Pergunta o que fazer com cada livro que já existe. False: cancelar."""
        for where, accept, exists, target in (
                ("Calibre", "Atualizar", lambda d: d.calibre_id is not None, "to_calibre"),
                ("Kindle", "Sobrescrever", lambda d: d.on_kindle, "to_kindle")):
            conflicts = [d for d in deliveries if getattr(d, target) and exists(d)]
            answer: bool | None = None
            for i, delivery in enumerate(conflicts):
                if answer is None:
                    result = conflict_dialog.ask(self, delivery.book.display_name, where, accept,
                                                 more=i < len(conflicts) - 1)
                    if result is None:
                        return False
                    choice, every = result
                    if every:
                        answer = choice
                else:
                    choice = answer
                setattr(delivery, target, choice)
        return True

    def _next_delivery(self) -> None:
        if self._canceling or not self._deliveries:
            copied = self._cable is not None and any(
                b.status is Status.ON_KINDLE for b in self._sending)
            self._stop_sending()
            if copied:
                self.notice.show_message("Ejete o Kindle antes de tirar o cabo.")
            return
        delivery = self._deliveries.pop(0)
        total = len(self._sending)
        self._activity = f"enviando {total - len(self._deliveries)} de {total}"
        delivery.book.set_status(Status.SENDING)
        self.refresh()
        self.tasks.run("send", lambda: self.engine.deliver(delivery, self.cfg),
                       lambda _: self._next_delivery(), self._stop_sending)

    def cancel(self) -> None:
        """Termina o livro atual, para não deixar nada pela metade, e para."""
        if self._activity:
            self._canceling = True
            self.refresh()

    def _stop_sending(self, error: Exception | None = None) -> None:
        for book in self._sending:
            if book.status in (Status.QUEUED, Status.SENDING):
                book.set_status(Status.READY)
        self._sending, self._deliveries = [], []
        self._activity, self._canceling = "", False
        if error is not None:
            self.notice.show_message(describe(error))
            if isinstance(error, KindleOffline):
                self.check_status()
        self.refresh()

    # -------------------------- integrações -------------------------------
    def check_status(self) -> None:
        if self._checking:
            return
        self._checking = True

        def done(result: Integrations) -> None:
            self._checking = False
            self._calibre_open, self._cable = result.calibre_open, result.cable
            self.calibre_label.setText(f"Calibre: {'aberto' if self._calibre_open else 'pronto'}")
            self.kindle_label.setText(result.kindle)
            self.host_label.setText(result.host)
            self.refresh()

        def failed(_: Exception) -> None:
            self._checking = False
        self.tasks.run("status", lambda: self.engine.status(self.cfg), done, failed)

    def eject(self) -> None:
        cable = self._cable
        if cable is None or self._activity:
            return
        self.eject_button.setEnabled(False)

        def done(_: None) -> None:
            self._cable = None
            self.notice.show_message("Pode tirar o cabo.")
            self.refresh()

        def failed(error: Exception) -> None:
            self.notice.show_message(describe(error))
            self.refresh()
        self.tasks.run("send", lambda: self.engine.eject(cable), done, failed)

    def _on_destination(self) -> None:
        self.cfg.add_to_calibre = self.to_calibre.isChecked()
        self.cfg.send_to_kindle = self.to_kindle.isChecked()
        self.engine.save(self.cfg)
        self.refresh()

    def open_settings(self) -> None:
        if self._activity:
            self.notice.show_message("Espere o envio terminar para mudar as configurações.")
            return
        if SettingsDialog(self, self.cfg, self.engine, self.tasks).exec():
            self.check_status()

    def closeEvent(self, event) -> None:
        if self._activity:
            self.notice.show_message("Envio em andamento. Cancele ou espere terminar para fechar.")
            event.ignore()
            return
        self._poll.stop()
        self.hide()
        self.engine.shutdown()
        self.tasks.close()
        for book in self.books + self._removed:
            self.engine.cleanup(book)
        event.accept()

    # -------------------------- arrastar e soltar --------------------------
    def dragEnterEvent(self, event) -> None:
        if any(u.isLocalFile() for u in event.mimeData().urls()):
            event.acceptProposedAction()
            self.drop.set_over(True)

    def dragLeaveEvent(self, event) -> None:
        self.drop.set_over(False)

    def dropEvent(self, event) -> None:
        self.drop.set_over(False)
        event.acceptProposedAction()
        self.add_paths([u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()])
