"""Fila de livros: modelo + delegate. Cor só onde alguém precisa agir."""
from __future__ import annotations

from PySide6.QtCore import (
    QAbstractListModel, QModelIndex, QPoint, QRect, QSize, Qt, QTimer, Signal,
)
from PySide6.QtGui import QFontMetrics, QKeySequence, QPainter, QShortcut
from PySide6.QtWidgets import QListView, QMenu, QStyle, QStyledItemDelegate, QWidget

from ..core import convert
from ..core.models import Book, Status
from . import theme

ROW_HEIGHT = 52
BOOK_ROLE = int(Qt.ItemDataRole.UserRole)


def format_size(size: int) -> str:
    if size >= 1024 ** 2:
        return f"{size / 1024 ** 2:.1f} MB".replace(".", ",")
    return f"{max(1, round(size / 1024))} KB"


def format_label(book: Book) -> str:
    fmt = book.source.suffix.lstrip(".").upper()
    return f"{fmt} → EPUB" if convert.needs_conversion(book.source) else fmt


def status_style(status: Status) -> tuple[str, str, str]:
    """(ícone, cor do ícone, cor do texto)."""
    if status.is_active:
        return "spinner", "text", "text"
    if status.needs_review:
        return "warning", "warning", "warning"
    if status is Status.ERROR:
        return "error", "danger", "danger"
    if status is Status.READY or status.is_done:
        return "check", "ok", "text_muted"
    return "clock", "text_muted", "text_muted"


class QueueModel(QAbstractListModel):
    def __init__(self, books: list[Book]) -> None:
        super().__init__()
        self.books = books

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.books)

    def data(self, index: QModelIndex, role: int = 0):
        if not index.isValid():
            return None
        book = self.books[index.row()]
        if role == BOOK_ROLE:
            return book
        if role == Qt.ItemDataRole.DisplayRole:
            return book.display_name
        if role == Qt.ItemDataRole.ToolTipRole:
            return f"{book.display_name}\n{book.source.name}"
        if role == Qt.ItemDataRole.AccessibleTextRole:
            return f"{book.display_name}, {book.status.label}"
        return None

    def add(self, book: Book) -> None:
        self.beginInsertRows(QModelIndex(), len(self.books), len(self.books))
        self.books.append(book)
        self.endInsertRows()

    def remove(self, row: int) -> None:
        self.beginRemoveRows(QModelIndex(), row, row)
        del self.books[row]
        self.endRemoveRows()

    def refresh(self) -> None:
        if self.books:
            self.dataChanged.emit(self.index(0), self.index(len(self.books) - 1))


class QueueDelegate(QStyledItemDelegate):
    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.angle = 0

    def sizeHint(self, option, index) -> QSize:
        return QSize(0, ROW_HEIGHT)

    def paint(self, painter: QPainter, option, index) -> None:
        book: Book = index.data(BOOK_ROLE)
        rect = option.rect
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hover = bool(option.state & QStyle.StateFlag.State_MouseOver)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.fillRect(rect, theme.color("raised" if selected or hover else "bg"))
        if selected:
            painter.fillRect(QRect(rect.topLeft(), QSize(3, rect.height())), theme.color("accent"))
        painter.fillRect(QRect(rect.left(), rect.bottom(), rect.width(), 1), theme.color("line"))

        left, right = rect.left() + 16, rect.right() - 12
        icon_name, icon_token, text_token = status_style(book.status)
        small = theme.ui_font(-1)
        status_w = QFontMetrics(small).horizontalAdvance(book.status.label)
        status_x = right - status_w
        painter.setFont(small)
        painter.setPen(theme.color(text_token))
        painter.drawText(QRect(status_x, rect.top(), status_w + 1, rect.height()),
                         Qt.AlignmentFlag.AlignVCenter, book.status.label)
        self._draw_icon(painter, icon_name, icon_token,
                        QPoint(status_x - 14, rect.center().y() + 1), book.status.is_active)

        text_w = status_x - 22 - 12 - left
        title_font = theme.ui_font(0, bold=True)
        painter.setFont(title_font)
        painter.setPen(theme.color("text"))
        title = QFontMetrics(title_font).elidedText(
            book.display_name, Qt.TextElideMode.ElideRight, text_w)
        painter.drawText(QRect(left, rect.top() + 7, text_w, 20),
                         Qt.AlignmentFlag.AlignVCenter, title)

        # O dado técnico nunca é cortado; quem cede espaço é o autor.
        painter.setPen(theme.color("text_muted"))
        mono = theme.mono_font(-1.5)
        tech = f"{format_label(book)} · {format_size(book.size)}"
        tech_w = QFontMetrics(mono).horizontalAdvance(tech)
        x = left
        author = book.chosen.authors or "Sem autor"
        metrics = QFontMetrics(small)
        gap = metrics.horizontalAdvance(" · ")
        room = text_w - tech_w - gap
        if metrics.horizontalAdvance(author) <= room or room > 64:
            shown = metrics.elidedText(author, Qt.TextElideMode.ElideRight, room) + " · "
            painter.setFont(small)
            width = metrics.horizontalAdvance(shown)
            painter.drawText(QRect(x, rect.top() + 27, width + 1, 18),
                             Qt.AlignmentFlag.AlignVCenter, shown)
            x += width
        painter.setFont(mono)
        painter.drawText(QRect(x, rect.top() + 27, left + text_w - x, 18),
                         Qt.AlignmentFlag.AlignVCenter, tech)
        painter.restore()

    def _draw_icon(self, painter, name: str, token: str, center: QPoint, spin: bool) -> None:
        pm = theme.pixmap(name, token, 14, painter.device().devicePixelRatioF())
        painter.save()
        painter.translate(center)
        if spin:
            painter.rotate(self.angle)
        painter.drawPixmap(-7, -7, pm)
        painter.restore()


class QueueList(QListView):
    bookSelected = Signal(object)  # Book | None
    removeRequested = Signal()

    def __init__(self, books: list[Book], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.books = QueueModel(books)
        self.setModel(self.books)
        self.delegate = QueueDelegate(self)
        self.setItemDelegate(self.delegate)
        self.setMouseTracking(True)
        self.setMinimumWidth(260)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.setAccessibleName("Fila de livros")
        self.selectionModel().currentChanged.connect(
            lambda current, _: self.bookSelected.emit(current.data(BOOK_ROLE)))

        delete = QShortcut(QKeySequence(QKeySequence.StandardKey.Delete), self)
        delete.setContext(Qt.ShortcutContext.WidgetShortcut)
        delete.activated.connect(self.removeRequested)

        self._spin = QTimer(self, interval=40)
        self._spin.timeout.connect(self._tick)

    def current_book(self) -> Book | None:
        return self.currentIndex().data(BOOK_ROLE)

    def add_book(self, book: Book) -> None:
        self.books.add(book)
        self.refresh()

    def remove_book(self, book: Book) -> None:
        row = self.books.books.index(book)
        self.books.remove(row)
        self.select_row(min(row, self.books.rowCount() - 1))
        self.refresh()

    def select_row(self, row: int) -> None:
        self.setCurrentIndex(self.books.index(row) if row >= 0 else QModelIndex())

    def refresh(self) -> None:
        self.books.refresh()
        if any(b.status.is_active for b in self.books.books):
            self._spin.start()
        else:
            self._spin.stop()

    def _tick(self) -> None:
        self.delegate.angle = (self.delegate.angle + 15) % 360
        for row, book in enumerate(self.books.books):
            if book.status.is_active:
                self.update(self.books.index(row))

    def contextMenuEvent(self, event) -> None:
        book = self.indexAt(event.pos()).data(BOOK_ROLE)
        if book is None:
            return
        menu = QMenu(self)
        remove = menu.addAction(theme.icon("trash", "danger"), "Remover da fila")
        remove.setEnabled(not book.status.is_active)
        remove.triggered.connect(self.removeRequested)
        menu.exec(event.globalPos())
