import sys
import unittest
from pathlib import Path

from PySide6.QtGui import QColor, QImage

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "desktop"))
from silica3.glass import cover_tints


class GlassTests(unittest.TestCase):
    def test_neutral_or_transparent_art(self):
        image = QImage(32, 32, QImage.Format.Format_ARGB32)
        for color in ("black", "white", "gray", "#00ff0000"):
            image.fill(QColor(color))
            self.assertEqual([c.alpha() for c in cover_tints(image)], [0, 0])

    def test_colored_detail_on_gray(self):
        image = QImage(32, 32, QImage.Format.Format_RGB32)
        for color, channel in (("red", 0), ("blue", 2)):
            image.fill(QColor("gray"))
            for x in range(8):
                for y in range(32):
                    image.setPixelColor(x, y, QColor(color))
            halo, wash = cover_tints(image)
            self.assertGreater(halo.alpha(), wash.alpha())
            self.assertGreater(wash.alpha(), 0)
            for tint in (halo, wash):
                rgb = tint.getRgb()[:3]
                self.assertGreater(rgb[channel], rgb[2-channel])
