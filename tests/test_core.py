"""Testes do núcleo, sem Kindle, Calibre nem internet: tudo em pasta temporária."""
import http.client
import json
import stat
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from subprocess import TimeoutExpired
from unittest import mock

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from korreio.core import config, kindle, metadata, pipeline, search, usb  # noqa: E402
from korreio.core.config import Config  # noqa: E402
from korreio.core.models import Book, Metadata, Status  # noqa: E402
from korreio.core.proc import ToolError  # noqa: E402

OPF = """<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:title>O Alienista</dc:title><dc:creator id="a">Machado de Assis</dc:creator>
<dc:creator id="b">Fulano Ilustrador</dc:creator><meta refines="#b" property="role">ill</meta>
<dc:description>&lt;p&gt;Um&lt;/p&gt;&lt;p&gt;Dois&lt;/p&gt;</dc:description>
<meta name="calibre:series" content="Contos"/><meta name="calibre:series_index" content="2.0"/>
</metadata></package>"""


class Temp(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def epub(self) -> Path:
        path = self.folder / "a.epub"
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("mimetype", "application/epub+zip")
            z.writestr("content.opf", OPF)
        return path


class TestMetadata(Temp):
    def test_reads_opf_ignoring_illustrator(self) -> None:
        meta = metadata.read_embedded(self.epub())
        self.assertEqual((meta.title, meta.authors), ("O Alienista", "Machado de Assis"))
        self.assertEqual((meta.series, meta.series_index), ("Contos", "2"))
        self.assertEqual(meta.comments, "Um\nDois")

    def test_erasing_series_and_synopsis_reaches_the_file(self) -> None:
        path = self.epub()
        original = metadata.read_embedded(path)
        with mock.patch.object(metadata.proc, "run", return_value=mock.Mock(returncode=0)):
            metadata.write(path, Metadata(title=original.title, authors=original.authors), original)
        after = metadata.read_embedded(path)
        self.assertEqual((after.series, after.comments, after.title), ("", "", "O Alienista"))

    def test_splits_author_from_title_only_when_missing(self) -> None:
        split = metadata.clean(Metadata(title="Dom Casmurro - Machado"))
        self.assertEqual((split.title, split.authors), ("Dom Casmurro", "Machado"))
        kept = metadata.clean(Metadata(title="A - B", authors="C"))
        self.assertEqual((kept.title, kept.authors), ("A - B", "C"))


class TestNames(unittest.TestCase):
    def test_safe_for_fat32_and_within_limit(self) -> None:
        self.assertEqual(kindle.sanitize(' A/B: "C"?  D. '), "AB C D")
        name = kindle.sanitize("ação " * 100)
        self.assertLessEqual(len((name + ".epub.part").encode()), 255)


class TestConfig(Temp):
    def test_saves_private_and_whole(self) -> None:
        with mock.patch.object(config, "CONFIG_DIR", self.folder), \
                mock.patch.object(config, "CONFIG_FILE", self.folder / "config.json"):
            Config(kindle_host="kindle.local", connection="ssh").save()
            self.assertEqual(stat.S_IMODE((self.folder / "config.json").stat().st_mode), 0o600)
            self.assertEqual(Config.load().kindle_host, "kindle.local")
            self.assertEqual([p.name for p in self.folder.iterdir()], ["config.json"])


class TestSearch(Temp):
    def test_matches_title_and_author(self) -> None:
        data = {"results": [
            {"trackName": "Outro Livro", "artistName": "X"},
            {"trackName": "O Alienista", "artistName": "Joaquim Maria Machado de Assis",
             "description": "d" * 200, "artworkUrl100": "https://x/y/100x100bb.jpg"}]}
        with mock.patch.object(search, "_get", return_value=json.dumps(data).encode()):
            found = search.find("O alienista", "Machado de Assis", self.folder)
        self.assertEqual((found.meta.title, found.meta.authors), ("O alienista", "Machado de Assis"))
        self.assertEqual(found.covers, ["https://x/y/1200x1200bb.jpg"])

    def test_dropped_connection_counts_as_offline(self) -> None:
        with mock.patch.object(search, "_get", side_effect=http.client.IncompleteRead(b"")), \
                mock.patch.object(search, "_calibre", return_value=None):
            with self.assertRaises(search.SearchFailed):
                search.find("X", "", self.folder)
            self.assertIsNone(search.download_cover("u", self.folder / "c.jpg"))


class TestUsb(Temp):
    def test_copies_whole_and_leaves_nothing_behind_on_failure(self) -> None:
        (self.folder / "kindle" / "documents").mkdir(parents=True)
        device = usb.UsbKindle("/dev/x", self.folder / "kindle")
        book = self.epub()
        usb.send(book, "A.epub", None, device)
        self.assertEqual((device.folder / "A.epub").read_bytes(), book.read_bytes())
        with mock.patch.object(usb.shutil, "copyfileobj", side_effect=OSError):
            with self.assertRaises(ToolError):
                usb.send(book, "B.epub", None, device)
        self.assertEqual([p.name for p in device.folder.iterdir()], ["A.epub"])

    def test_koreader_changes_folder_and_format(self) -> None:
        for name in ("koreader", "books", "documents"):
            (self.folder / name).mkdir()
        device = usb.UsbKindle("/dev/x", self.folder)
        self.assertEqual((device.folder.name, device.book_format), ("books", "epub"))


class TestPlan(Temp):
    def test_same_name_in_the_queue_is_a_conflict(self) -> None:
        (self.folder / "documents").mkdir()
        device = usb.UsbKindle("/dev/x", self.folder)
        books = [Book(Path("a.epub"), fmt="epub", chosen=Metadata(title=t, authors="Z"))
                 for t in ("Livro", "LIVRO", "Outro")]
        with mock.patch.object(pipeline.usb, "require", return_value=device):
            deliveries = pipeline.plan(books, Config(calibre_library=""), False, True)
        self.assertEqual([d.on_kindle for d in deliveries], [False, True, False])
        self.assertEqual(deliveries[0].kindle_name, "Livro - Z.azw3")

    def test_timeout_has_a_readable_message(self) -> None:
        text = pipeline.describe(TimeoutExpired(["calibredb", "segredo"], 9))
        self.assertNotIn("segredo", text)

    def test_missing_file_becomes_an_error_on_the_book(self) -> None:
        book = Book(self.folder / "sumiu.epub")
        pipeline.prepare(book, Config(calibre_library=""), lambda: None)
        self.addCleanup(pipeline.cleanup, book)
        self.assertIs(book.status, Status.ERROR)
        self.assertIn("movido ou apagado", book.error)


if __name__ == "__main__":
    unittest.main()
