"""Paleta, geometria e arte sem som ou acervo pessoal."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import QPointF, QSettings, Qt
from PySide6.QtWidgets import QApplication, QMenu
from PySide6.QtGui import QPixmap
from silica import SilicaPlayer, panel
from local_cover import read_cover


class AppearanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_header_and_cover(self):
        self.assertGreater(panel.ART.width(), 300)
        for name, (x, y, _, _) in panel.BUTTONS.items():
            self.assertEqual(panel.hit(QPointF(x, y)), name)
            self.assertFalse(panel.ART.contains(QPointF(x, y)))
        self.assertEqual(panel.hit(panel.ART.center()), "open")
        self.assertEqual(panel.hit(QPointF(231, 556)), "seek")

    def test_themes(self):
        with tempfile.TemporaryDirectory() as tmp, patch("silica.MpvAudioEngine"):
            settings = QSettings(str(Path(tmp)/"test.ini"), QSettings.Format.IniFormat)
            with patch("silica.QSettings", return_value=settings):
                w = SilicaPlayer()
                try:
                    w.engine.mpv.volume = 50
                    w.cover = QPixmap(600, 300)
                    w.cover.fill(Qt.GlobalColor.red)
                    w.show()
                    menu = QMenu(w)
                    w.appearance_menu(menu)
                    actions = menu.actions()[0].menu().actions()
                    actions[0].trigger()
                    actions[1].trigger()
                    actions[2].menu().actions()[2].trigger()
                    self.assertTrue(w.light and w.dense)
                    self.assertEqual(w.accent, "Malva")
                    self.assertTrue(settings.value("appearance/light", type=bool))
                    self.assertFalse(w.grab().isNull())
                    self.assertEqual(w.cover.width(), 600)
                finally:
                    w.close()

    def test_folder_art(self):
        with tempfile.TemporaryDirectory() as tmp:
            track = Path(tmp)/"faixa.mp3"
            track.touch()
            art = Path(tmp)/"Capa.png"
            image = QPixmap(30, 20)
            image.fill(Qt.GlobalColor.blue)
            image.save(str(art))
            self.assertEqual(read_cover(track), art.read_bytes())
