"""Testes que também rodam no pacote portátil."""
if __name__ == "__main__":
    from ambiente import iniciar
    iniciar()

import os
import unittest
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton

from silica3 import glass as ui, application
from exemplo import Gallery


class SilicaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = application()

    def render(self, draw):
        image = QImage(100, 100, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        with QPainter(image) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            pen, brush, matrix = p.pen(), p.brush(), p.transform()
            draw(p)
            self.assertEqual((p.pen(), p.brush(), p.transform()), (pen, brush, matrix))
        return image

    def test_frost(self):
        from unittest.mock import patch
        from PySide6.QtCore import QSettings
        import tempfile
        with tempfile.TemporaryDirectory() as d, patch("silica3.glass.QSettings",
                side_effect=lambda *args: QSettings(d+"/effects.ini",QSettings.IniFormat)):
            w = self.gallery()
            w.set_dense(False)
            w.blur.choose("frost")
            w.grab()
            self.assertEqual(w.blur.mode, "glass")
            image = QImage(32,18,QImage.Format_RGB32)
            image.fill(Qt.red)
            w.blur.bus.image = image
            for light in (True,False):
                w.set_light(light)
                pixel = w.grab().toImage().pixelColor(40,350)
                self.assertEqual(w.blur.mode,"frost")
                self.assertEqual(pixel.alpha(),255)
                self.assertGreater(pixel.red(),pixel.blue())
            w.set_dense(True)
            w.grab()
            self.assertEqual(w.blur.mode,"solid")
            w.blur.choose("auto")
            self.assertTrue(w.blur.bus.image.isNull())
            w.close()

    def test_crystal_release(self):
        from unittest.mock import Mock
        from silica3.glass import Blur
        w = self.gallery()
        blur = Blur()
        blur.lib = Mock()
        blur.change = Mock()
        blur.display = 1
        blur.supported = 123
        blur.choice = "crystal"
        area = QRectF(12,12,200,150)
        blur.apply(w,area,24)
        blur.apply(w,area,24)
        blur.change.assert_called_once()
        blur.choice = "glass"
        blur.apply(w,area,24)
        blur.lib.XDeleteProperty.assert_called_once()
        self.assertEqual(blur.atom,0)
        w.close()

    def test_effects(self):
        from silica3.glass import effective_mode, EFFECTS
        for key in EFFECTS:
            self.assertEqual(effective_mode(key,True,True),"solid")
            self.assertEqual(effective_mode(key,False),"solid" if key=="solid" else "glass")
        for key in ("auto","crystal"):
            self.assertEqual(effective_mode(key,True),"crystal")
        self.assertEqual(effective_mode("glass",True),"glass")

    def test_effect_selector(self):
        import tempfile
        from PySide6.QtCore import QSettings
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d, patch("silica3.glass.QSettings",
                side_effect=lambda *args: QSettings(d+"/test.ini",QSettings.IniFormat)):
            w=self.gallery()
            w.select(5)
            w.set_dense(False)
            w.effects.select(3)
            w.grab()
            self.assertEqual(w.blur.mode,"solid")
            other=self.gallery()
            self.assertEqual(other.effects.index,3)
            other.effects.select(2)
            w.grab()
            self.assertEqual(w.effects.index,2)
            self.assertEqual(w.blur.mode,"glass")
            w.set_dense(True)
            w.grab()
            self.assertEqual(w.blur.mode,"solid")
            w.close()
            other.close()

    def test_glass(self):
        for blur in (True, False):
            def frame(dense):
                return self.render(lambda p: ui.glass(p, QRectF(15, 15, 70, 70), 22,
                                                       dense=dense, blurred=blur))
            self.assertEqual(frame(True).pixelColor(0, 0).alpha(), 0)
            self.assertGreater(frame(True).pixelColor(50, 50).alpha(),
                               frame(False).pixelColor(50, 50).alpha())

    def test_opacity(self):
        for light in (False, True):
            for blur in (False, True):
                for dense in (False, True):
                    image = self.render(lambda p: ui.glass(
                        p, QRectF(15, 15, 70, 70), 22,
                        light=light, blurred=blur, dense=dense))
                    self.assertEqual(image.pixelColor(50, 50).alpha() == 255, dense)
                    for x in (28, 50, 72):
                        self.assertGreaterEqual(image.pixelColor(x, x).alpha(), 242 if blur else 250)
                    self.assertEqual(image.pixelColor(0, 0).alpha(), 0)
        w = self.gallery()
        w.density.click()
        w.theme_button.click()
        w.select(2)
        self.assertTrue(w.dense)
        w.density.click()
        w.select(1)
        self.assertFalse(w.dense)

    def test_controls(self):
        for playing in (False, True):
            image = self.render(lambda p: ui.draw_play_pause(p, QPointF(50, 50), playing))
            self.assertEqual(image.pixelColor(70, 50).alpha(), 0)
            self.assertEqual(image.pixelColor(50, 50).alpha(), 0 if playing else 255)
        self.render(lambda p: ui.draw_skip(p, 50, 50, -1))
        self.render(lambda p: ui.slider(p, 10, 90, 50, .5))

    def gallery(self):
        w = Gallery(app_id=None)
        self.addCleanup(w.close)
        w.show()
        self.app.processEvents()
        return w

    def test_frame(self):
        w = self.gallery()
        self.assertTrue(w.windowFlags() & Qt.WindowType.FramelessWindowHint)
        corner = w.rect().topLeft()
        self.assertEqual(w.edges(corner), Qt.Edge.LeftEdge | Qt.Edge.TopEdge)
        w.maximize_button.click()
        self.app.processEvents()
        self.assertTrue(w.isMaximized())
        self.assertFalse(w.edges(corner))
        self.assertEqual(w.maximize_button.accessibleName(), "Restaurar")
        QTest.mouseDClick(w, Qt.MouseButton.LeftButton, pos=w.titlebar.geometry().center())
        self.assertFalse(w.isMaximized())
        w.minimize_button.click()
        self.assertTrue(w.isMinimized())
        w.showNormal()
        w.close_button.click()
        self.assertFalse(w.isVisible())

    def test_compact(self):
        from silica3 import Window
        w = Window("Compacto", minimize=False, maximize=False)
        self.addCleanup(w.close)
        w.show()
        self.assertIsNone(w.theme_button)
        self.assertTrue(w.close_button.isVisible())
        self.assertFalse(w.minimize_button.isVisible())
        self.assertFalse(w.maximize_button.isVisible())
        w.toggle_size()
        self.assertFalse(w.isMaximized())

    def test_services(self):
        w = self.gallery()
        self.assertEqual(w.count.text(), "2 de 6 ligados")
        for row in w.rows:
            if row.toggle.isChecked():
                row.toggle.click()
        self.assertEqual(w.count.text(), "0 de 6 ligados")
        for row in w.rows:
            row.toggle.click()
        self.assertEqual(w.count.text(), "6 de 6 ligados")

    def test_editor(self):
        w = self.gallery()
        w.group.button(1).click()
        self.assertTrue(w.dense)
        w.density.click()
        self.assertFalse(w.dense)
        w.note.setPlainText("Rascunho")
        w.select(0)
        w.select(1)
        self.assertEqual(w.note.toPlainText(), "Rascunho")

    def test_player(self):
        w = self.gallery()
        w.group.button(2).click()
        QTest.keyClick(w.play, Qt.Key.Key_Space)
        self.assertTrue(w.clock.isActive())
        self.assertEqual(w.play.accessibleName(), "Pausar")
        w.play.click()
        self.assertFalse(w.clock.isActive())

    def test_preferences(self):
        import subprocess
        import sys
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            env = dict(os.environ, XDG_CONFIG_HOME=folder, QT_QPA_PLATFORM="offscreen")
            for code in [
                "w=Gallery(); w.set_accent('Malva'); w.select(1); w.theme_button.click(); w.select(0); w.density.click()",
                "w=Gallery(); assert w.light and w.dense and w.accent=='Malva'; other=Gallery('outro'); "
                "assert not other.light and not other.dense and other.accent=='Ardósia'; w.theme_button.click(); w.density.click()",
                "w=Gallery(); w.select(1); assert not w.light and not w.dense",
            ]:
                subprocess.run([sys.executable, "-c", "from exemplo import Gallery, application; "
                                "app=application(); " + code], env=env, check=True,
                               cwd=Path(__file__).parent)

    def test_theme(self):
        w = self.gallery()
        other = self.gallery()
        w.rows[0].toggle.click()
        w.select(1)
        w.note.setPlainText("Minha nota")
        w.theme_button.click()
        self.app.processEvents()
        self.assertTrue(w.light)
        self.assertFalse(other.light)
        self.assertTrue(w.dense)
        self.assertEqual(w.pages.currentIndex(), 1)
        self.assertEqual(w.note.toPlainText(), "Minha nota")
        self.assertFalse(w.rows[0].toggle.isChecked())
        self.assertLess(w.caption.palette().windowText().color().lightness(), 100)
        w.theme_button.click()
        self.assertFalse(w.light)
        self.assertGreater(w.caption.palette().windowText().color().lightness(), 180)

    def test_search_navigation(self):
        w = self.gallery()
        w.search.setText("RÁDIO")
        self.assertEqual(sum(row.isVisible() for row in w.rows), 1)
        w.search.setText("nenhum")
        self.assertTrue(w.empty.isVisible())
        w.search.clear()
        self.assertFalse(w.empty.isVisible())
        w.resize(540, 520)
        self.app.processEvents()
        self.assertTrue(w.compact.isVisible())
        w.compact.options.actions()[3].trigger()
        self.assertEqual(w.pages.currentIndex(), 3)
        w.resize(820, 580)
        self.app.processEvents()
        self.assertTrue(w.nav.isVisible())
        self.assertEqual(w.group.checkedId(), 3)

    def test_form(self):
        w = self.gallery()
        w.select(3)
        w.apply.click()
        self.assertEqual(w.form_notice.objectName(), "failure")
        w.library.setText("Acervo")
        w.volume.setValue(81)
        self.assertEqual(w.level.text(), "81%")
        w.order.options.actions()[2].trigger()
        w.apply.click()
        self.assertEqual(w.library_title.text(), "Acervo")
        self.assertEqual(w.form_notice.objectName(), "success")
        w.reset.click()
        QTest.keyClick(w.dialog, Qt.Key.Key_Escape)
        self.assertEqual(w.library.text(), "Acervo")
        w.reset.click()
        w.dialog.confirm.click()
        self.assertEqual(w.order.index, 0)
        self.assertEqual(w.volume.value(), 65)
        self.assertFalse(w.library.text())

    def test_transfer(self):
        w = self.gallery()
        w.select(4)
        w.start.click()
        self.assertEqual(w.progress.maximum(), 0)
        self.assertTrue(w.transfer_timer.isActive())
        w.fail.click()
        self.assertFalse(w.transfer_timer.isActive())
        self.assertEqual(w.status.objectName(), "failure")
        w.start.click()
        for _ in range(110):
            w.advance()
        self.assertEqual(w.progress.value(), 100)
        self.assertEqual(w.status.objectName(), "success")
        self.assertFalse(w.transfer_timer.isActive())

    def test_accents(self):
        from silica3 import ACCENTS
        w = self.gallery()
        w.select(5)
        for i, name in enumerate(ACCENTS):
            w.colors.select(i)
            for light in (True, False):
                w.set_light(light)
                self.app.processEvents()
                self.assertEqual(w.accent, name)
                self.assertIn(ACCENTS[name][0 if light else 1], w.styleSheet())
                self.assertFalse(w.grab().isNull())

    def test_sizes(self):
        from pathlib import Path
        output = os.getenv("SILICA_CAPTURAS")
        if output:
            Path(output).mkdir(parents=True, exist_ok=True)
        w = self.gallery()
        for light, suffix in [(False, ""), (True, "-claro")]:
            w.set_light(light)
            for opaque in (False, True):
                w.set_dense(opaque)
                mode = "-opaco" if opaque else ""
                for width, height in [(540, 520), (820, 580)]:
                    w.resize(width, height)
                    for i, name in enumerate(["servicos", "editor", "player", "formulario", "transferencia", "aparencia"]):
                        w.select(i)
                        self.app.processEvents()
                        self.assertEqual((w.width(), w.height()), (width, height))
                        self.assertTrue(w.pages.widget(i).isVisible())
                        for button in w.findChildren(QPushButton):
                            if button.isVisible() and button.text():
                                self.assertGreaterEqual(button.width(), button.minimumSizeHint().width())
                        shot = w.grab()
                        self.assertFalse(shot.isNull())
                        if output:
                            self.assertTrue(shot.save(str(Path(output) / f"{name}-{width}{suffix}{mode}.png")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
