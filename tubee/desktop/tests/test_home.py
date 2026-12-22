"""Início do Tubee com acervo fictício e sem rede."""
import os
import sys
import unittest
from unittest.mock import Mock, patch
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QPixmap
from main_window import MainWindow
from home_feature import Feature, highlights


class HomeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.client = Mock()
        self.w = MainWindow(self.client, load_library=False)
        self.addCleanup(self.w.close)
        self.w.show()
        self.app.processEvents()

    def test_history_first_and_manual_switch(self):
        item = dict(id="v", title="Mar", fraction=.4, left="faltam 3 min")
        self.client.home.return_value = dict(continue_items=[item], videos=[item],
                                            categories=[dict(id="c", name="Viagens", total=4)])
        self.w.load_home()
        f = self.w.feature
        self.assertEqual(len(f.items), 2)
        self.assertEqual(f.progress.value(), 40)
        with patch.object(self.w, "open_video") as play, patch.object(self.w, "load_category") as folder:
            play.assert_not_called()
            f.action.click()
            play.assert_called_once_with("v")
            f.next.click()
            f.action.click()
            folder.assert_called_once_with("c")
            f.previous.click()
            self.assertEqual(f.index, 0)

    def test_empty_and_offline(self):
        self.client.home.return_value = {}
        self.w.load_home()
        with patch.object(self.w, "_choose_local_files") as choose:
            self.w.feature.action.click()
            self.w._render_offline("Indisponível")
            self.w.feature.action.click()
            self.assertEqual(choose.call_count, 2)
            self.assertTrue(self.w.feature.next.isHidden())

    def test_late_image_and_banner_fallback(self):
        responses = {}
        items = highlights(dict(categories=[dict(id="a", name="AAA", banner_url="/a"),
                                 dict(id="b", name="BBB", banner_url="/b", thumb_id="2")]))
        f = Feature(items, responses.__setitem__)
        self.addCleanup(f.close)
        f.select(0)
        f.next.click()
        def png(color):
            buf = QBuffer()
            buf.open(QIODevice.OpenModeFlag.WriteOnly)
            art = QPixmap(128, 72)
            art.fill(color)
            art.save(buf, "PNG")
            return bytes(buf.data())
        responses["/b"](b"")
        responses["/thumb/2"](png(Qt.GlobalColor.blue))
        responses["/a"](png(Qt.GlobalColor.red))
        self.assertEqual(f.art.toImage().pixelColor(1,1), Qt.GlobalColor.blue)
        f.fade.setCurrentTime(f.fade.duration())
        self.assertFalse(f.grab().isNull())

    def test_search_reflows(self):
        self.client.home.return_value = dict(videos=[dict(id="x", title="Vídeo " * 50)])
        self.w.load_home()
        for width in (1200, 680, 1200):
            self.w.resize(width, 720)
            self.app.processEvents()
            self.assertEqual(self.w.top_row.indexOf(self.w.search_input) >= 0, width >= 1020)
            self.assertTrue(self.w.search_input.isVisible())
            self.assertTrue(self.w.feature.title.text().endswith("…"))
