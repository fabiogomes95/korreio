"""Testes da conferência, com a interface fora da tela."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from PIL import Image  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from korreio.core.models import Book, Metadata, Status  # noqa: E402
from korreio.ui import theme  # noqa: E402
from korreio.ui.review_pane import ReviewPane  # noqa: E402

app = QApplication.instance() or QApplication([])
theme.apply(app)


class TestReview(unittest.TestCase):
    def test_editing_keeps_a_cover_that_left_the_screen(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            paths = [str(Path(folder) / f"{i}.jpg") for i in range(3)]
            for path in paths:
                Image.new("RGB", (20, 30)).save(path)
            book = Book(Path("a.epub"), work=Path("a.epub"), status=Status.REVIEW,
                        current=Metadata(cover_path=paths[0]),
                        suggested=Metadata(cover_path=paths[2]),
                        chosen=Metadata(title="A", cover_path=paths[1]))
            pane = ReviewPane()
            pane.load(book)
            pane.f_title.edit.setText("Outro título")
            self.assertEqual((book.chosen.title, book.chosen.cover_path), ("Outro título", paths[1]))
            pane.covers.current.radio.click()
            self.assertEqual(book.chosen.cover_path, paths[0])


if __name__ == "__main__":
    unittest.main()
