"""Restauração local e isolamento das referências de EPUB."""
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from zipfile import ZipFile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import QSettings
from PySide6.QtGui import QColor, QImage, QPainter, QPdfWriter
from PySide6.QtWidgets import QApplication

from epub import Epub, target
from main_window import MainWindow
from readers import EpubReader, PdfReader, PAGE_BACKGROUND, PAGE_TEXT, READING_WIDTH, illustration


def make_epub(path):
    with ZipFile(path, "w") as book:
        book.writestr("META-INF/container.xml", '<container><rootfiles><rootfile full-path="OEBPS/book.opf"/></rootfiles></container>')
        book.writestr("OEBPS/book.opf", """<package><metadata/><manifest>
          <item id="one" href="one.xhtml" media-type="application/xhtml+xml"/>
          <item id="two" href="two.xhtml" media-type="application/xhtml+xml"/>
        </manifest><spine><itemref idref="one"/><itemref idref="two"/></spine></package>""")
        book.writestr("OEBPS/one.xhtml", """<html><body><h1>Capítulo um</h1><p>Texto de teste</p>
          <a href="two.xhtml#fim">Capítulo dois</a>
          <img src="file:///imagem-externa.png"/>
          <img src="https://exemplo.invalid/imagem.png"/>
          <script>conteudoOculto()</script></body></html>""")
        book.writestr("OEBPS/two.xhtml", '<html><body><p id="fim">Fim do livro</p></body></html>')


class ReadersTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setOrganizationName("Rede Off tests")
        cls.app.setApplicationName("Lêgal tests")
        cls.tmp = tempfile.TemporaryDirectory()
        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, cls.tmp.name)
        cls.root = Path(cls.tmp.name) / "books"
        cls.root.mkdir()
        cls.epub = cls.root / "História.epub"
        cls.pdf = cls.root / "Manual local.pdf"
        make_epub(cls.epub)
        author = QPdfWriter(str(cls.pdf))
        painter = QPainter(author)
        painter.drawText(400, 500, "Manual")
        author.newPage()
        painter.drawText(400, 500, "Segunda página")
        painter.end()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.app.setApplicationName("Lêgal tests " + self._testMethodName)

    def wait_for(self, predicate, seconds=3):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.app.processEvents()
            if predicate():
                return
            time.sleep(0.01)
        self.fail("O leitor não respondeu no tempo esperado")

    def test_silica_reader_and_legacy_preferences(self):
        from PySide6.QtWidgets import QPushButton
        import book_theme as theme

        settings = QSettings()
        settings.setValue("server", "http://127.0.0.1:1")
        settings.setValue("fosforo.aparencia.v1", '{"cor":"Lavanda","brilho":100}')
        window = MainWindow()
        self.addCleanup(window.close)
        window.resize(680, 510)
        window.show()
        window.open_local_file(self.epub)
        self.wait_for(lambda: not window.reader.loading)
        self.assertEqual(window.reader.next.palette().highlight().color().name(), theme.ACCENTS["Ardósia"][1])
        for button in window.findChildren(QPushButton):
            self.assertNotIn("Aparência", button.text() + button.toolTip())
        window.reader.open_chapter(1)
        self.wait_for(lambda: not window.reader.loading)
        self.assertEqual(window.reader.current, 1)
        self.assertEqual(window.reader.text.viewport().grab().toImage().pixelColor(30, 30).name(), PAGE_BACKGROUND)
        window.set_appearance("light", True)
        self.app.processEvents()
        self.assertEqual(window.reader.current, 1)
        self.assertEqual(window.reader.text.viewport().grab().toImage().pixelColor(30, 30).name(), "#fbfaf6")
        window.set_appearance("light", False)

    def test_cover_light_is_local_to_book(self):
        from unittest.mock import patch
        from PySide6.QtCore import QBuffer
        import book_theme as theme

        QSettings().setValue("server", "http://127.0.0.1:1")
        window = MainWindow()
        self.addCleanup(window.close)
        window.add_item(dict(type="epub", title="Livro"))
        window.add_item(dict(type="pdf", title="Manual"))
        cell = window.items.item(0)
        with patch.object(window.client, "cover") as request:
            window.load_cover(cell, "livro.epub", window.view_serial)
            image = QImage(60, 80, QImage.Format.Format_RGB32)
            image.fill(QColor("red"))
            buf = QBuffer()
            buf.open(QBuffer.OpenModeFlag.WriteOnly)
            image.save(buf, "PNG")
            request.call_args.args[1](buf.data(), None, 200)
        halo, wash = cell.data(theme.COVER_LIGHT)
        self.assertGreater(halo.red(), halo.blue())
        self.assertGreater(wash.alpha(), 0)
        self.assertIsNone(window.items.item(1).data(theme.COVER_LIGHT))

    def test_cancel_file_does_not_leave_button_focused(self):
        from unittest.mock import patch
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QPushButton
        QSettings().setValue("server", "http://127.0.0.1:1")
        w = MainWindow()
        self.addCleanup(w.close)
        w.show()
        self.app.processEvents()
        button = w.findChild(QPushButton, "btnGold")
        with patch("main_window.QFileDialog.getOpenFileName", return_value=("", "")) as choose:
            QTest.mouseClick(button, Qt.MouseButton.LeftButton)
            self.app.processEvents()
            choose.assert_called_once()
            self.assertFalse(button.hasFocus())

    def test_vault_retry(self):
        from unittest.mock import patch
        from silica3.vault import VaultDialog
        with patch("main_window.Client.json") as request:
            window = MainWindow()
            self.addCleanup(window.close)
            window.toggle_vault()
            dialog = window.findChild(VaultDialog)
            dialog.pin.setText("1234")
            dialog.try_unlock()
            request.call_args.args[1](None, "PIN inválido", 403)
            self.assertFalse(window.unlocked)
            self.assertEqual(dialog.pin.text(), "")
            self.assertTrue(dialog.pin.isEnabled())
            dialog.pin.setText("5678")
            dialog.try_unlock()
            request.call_args.args[1]({"ok": True}, None, 200)
            self.assertTrue(window.unlocked)
            self.assertFalse(dialog.isVisible())

    def test_floating_controls(self):
        from PySide6.QtWidgets import QToolButton
        QSettings().setValue("server", "http://127.0.0.1:1")
        w = MainWindow()
        self.addCleanup(w.close)
        w.show()
        self.app.processEvents()
        self.assertEqual(w.grab().toImage().pixelColor(0, 0).alpha(), 0)
        buttons = {b.accessibleName(): b for b in w.findChildren(QToolButton, "windowControl")}
        buttons["Maximizar"].click()
        self.assertTrue(w.isMaximized())
        buttons["Maximizar"].click()
        self.assertFalse(w.isMaximized())
        buttons["Minimizar"].click()
        self.assertTrue(w.isMinimized())
        w.showNormal()
        buttons["Fechar"].click()
        self.assertTrue(w.closed)

    def test_fast_reader_switch_and_close(self):
        QSettings().setValue("server", "http://127.0.0.1:1")
        window = MainWindow()
        window.show()
        window.open_local_file(self.epub)
        old = window.reader
        window.open_local_file(self.pdf)
        self.assertTrue(old.isHidden())
        window.close()
        self.assertEqual(self.app.legal_pdf_pool.activeThreadCount(), 0)

    def test_epub_cfi_and_resources(self):
        book = Epub(self.epub)
        self.addCleanup(book.close)
        chapter = book.chapters[0]
        html = book.html(chapter)
        self.assertIn("ebook:/OEBPS/two.xhtml#fim", html)
        for blocked in ("imagem-externa", "exemplo.invalid", "conteudoOculto"):
            self.assertNotIn(blocked, html)
        self.assertEqual(book.from_cfi("epubcfi(/6/4[two]!/4/2/1:4)"), 1)
        self.assertEqual(book.cfi(book.chapters[1]), "epubcfi(/6/4!/4)")
        self.assertIsNone(target("../../outside", chapter.path))
        self.assertIsNone(target("https://exemplo.invalid/x", chapter.path))

    def test_epub_reading_column_and_text_size(self):
        reader = EpubReader(self.epub, {})
        self.addCleanup(reader.dispose)
        self.addCleanup(reader.close)
        reader.resize(1600, 700)
        reader.show()
        self.wait_for(lambda: reader.text.width() == READING_WIDTH and not reader.loading)
        self.assertEqual(reader.text.x(), (reader.width() - READING_WIDTH) // 2)
        document = reader.text.document()
        paragraph = document.firstBlock().next()
        self.assertEqual(paragraph.blockFormat().lineHeight(), 150)
        self.assertEqual(paragraph.begin().fragment().charFormat().foreground().color().name(), PAGE_TEXT)
        rendered = reader.text.viewport().grab().toImage()
        self.assertEqual(rendered.pixelColor(3, 3).name(), PAGE_BACKGROUND)
        initial = document.defaultFont().pointSize()
        reader.resize_text(1)
        self.assertEqual(document.defaultFont().pointSize(), initial + 1)
        reader.resize(680, 700)
        self.wait_for(lambda: reader.text.width() < READING_WIDTH)

    def test_transparent_illustrations_keep_contrast(self):
        image = QImage(24, 24, QImage.Format.Format_ARGB32)
        image.fill(QColor(0, 0, 0, 0))
        image.setPixelColor(13, 13, QColor("#111111"))
        result = illustration(image)
        self.assertEqual(result.pixelColor(0, 0).name(), "#a4a29b")
        self.assertEqual(result.pixelColor(21, 21).name(), "#111111")

        image.setPixelColor(13, 13, QColor("#ffffff"))
        result = illustration(image)
        self.assertEqual(result.pixelColor(0, 0).name(), "#34383b")
        self.assertEqual(result.pixelColor(21, 21).name(), "#ffffff")

        image.fill(QColor("#777777"))
        self.assertEqual(illustration(image), image)

    def test_local_open_and_resume_without_server(self):
        QSettings().setValue("server", "http://127.0.0.1:1")
        window = MainWindow()
        self.addCleanup(window.close)
        window.show()
        window.open_local_file(self.epub)
        self.assertIsInstance(window.reader, EpubReader)
        self.assertIn("Texto de teste", window.reader.text.toPlainText())
        window.reader.open_chapter(1)
        window.back_to_library()
        window.open_local_file(self.epub)
        self.assertEqual(window.reader.current, 1)
        window.open_local_file(self.pdf)
        self.assertIsInstance(window.reader, PdfReader)
        self.wait_for(lambda: window.reader.total == 2)
        self.assertFalse(window.reader.label.pixmap().isNull())
        window.reader.go(1)
        self.wait_for(lambda: window.reader.spin.value() == 2)
        window.back_to_library()
        window.open_local_file(self.pdf)
        self.wait_for(lambda: window.reader.spin.value() == 2)
        window.local_root = window.local_folder = self.root
        window.back_to_library()
        self.assertEqual(window.items.count(), 2)


if __name__ == "__main__":
    unittest.main()
