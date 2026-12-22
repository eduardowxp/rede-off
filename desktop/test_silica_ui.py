"""Testes que também rodam no pacote portátil."""
import os
import unittest
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton

import silica_ui as ui
from silica_demo import Demo


class SilicaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def render(self, draw):
        image = QImage(100, 100, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        with QPainter(image) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            pen, brush, matrix = p.pen(), p.brush(), p.transform()
            draw(p)
            self.assertEqual((p.pen(), p.brush(), p.transform()), (pen, brush, matrix))
        return image

    def test_glass(self):
        for blur in (True, False):
            def frame(dense):
                return self.render(lambda p: ui.glass(p, QRectF(15, 15, 70, 70), 22,
                                                       dense=dense, blurred=blur))
            self.assertEqual(frame(True).pixelColor(0, 0).alpha(), 0)
            self.assertGreater(frame(True).pixelColor(50, 50).alpha(),
                               frame(False).pixelColor(50, 50).alpha())

    def test_controls(self):
        for playing in (False, True):
            image = self.render(lambda p: ui.draw_play_pause(p, QPointF(50, 50), playing))
            self.assertEqual(image.pixelColor(70, 50).alpha(), 0)
            self.assertEqual(image.pixelColor(50, 50).alpha(), 0 if playing else 255)
        self.render(lambda p: ui.draw_skip(p, 50, 50, -1))
        self.render(lambda p: ui.slider(p, 10, 90, 50, .5))

    def test_demo(self):
        w = Demo()
        self.addCleanup(w.close)
        w.show()
        self.app.processEvents()
        self.assertIsInstance(w.play, ui.CrystalButton)
        QTest.keyClick(w.play, Qt.Key.Key_Space)
        self.assertEqual(w.play.accessibleName(), "Pausar")
        self.assertTrue(w.clock.isActive())
        w.play.click()
        self.assertFalse(w.clock.isActive())
        w.findChild(QPushButton, "mode").click()
        self.assertTrue(w.dense)
        self.assertFalse(w.grab().isNull())


if __name__ == "__main__":
    unittest.main()
