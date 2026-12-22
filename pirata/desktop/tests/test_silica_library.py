"""Exercita o painel sem abrir o acervo pessoal nem emitir som."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import QPoint, QPointF, QRect, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from api_client import PirataClient, PirataError
from silica import SilicaPlayer


class SilicaLibraryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.client = Mock(spec=PirataClient)
        self.client.artists.return_value = [{"id": "a", "name": "Clara", "albums": 1}]
        self.client.artist.return_value = {"name": "Clara", "albums": [
            {"id": "b", "name": "Horizonte", "tracks": 1}]}
        self.track = {"id": "t", "title": "Maré", "artist": "Clara"}
        self.client.album.return_value = {"name": "Horizonte", "tracks": [self.track]}
        with patch("silica.MpvAudioEngine") as engine:
            self.win = SilicaPlayer(client=self.client)
            self.audio = engine.return_value
        self.audio.mpv.pause = True
        self.audio.mpv.metadata = {}
        self.audio.mpv.volume = 50
        self.audio.mpv.duration = 0
        self.win.show()
        self.addCleanup(self.win.close)
        self.lib = self.win.library

    def settle(self):
        for _ in range(100):
            QTest.qWait(10)
            if not self.lib.pending:
                return
        self.fail("A consulta não terminou")

    def first(self):
        self.lib.activate(self.lib.list.item(0))
        self.settle()

    def test_album_queue_and_capsule(self):
        self.win.toggle_library()
        self.settle()
        self.assertEqual(self.lib.rows[0]["subtitle"], "1 álbum")
        self.first()
        self.first()
        self.first()
        self.client.stream_url.assert_called_once_with("t")
        self.win.enqueue(dict(self.track, id="t2"))
        self.lib.root("queue")
        self.assertEqual(len(self.lib.rows), 2)
        self.win.switch_mode()
        self.assertFalse(self.lib.isVisible())
        self.win.switch_mode()
        self.assertTrue(self.lib.isVisible())
        self.audio.play_url.assert_called_once()

    def test_vault_discards_private_queue_and_late_results(self):
        self.lib.vault.click()
        dialog = self.app.activeModalWidget()
        dialog.pin.setText("1234")
        QTest.keyClick(dialog.pin, Qt.Key.Key_Return)
        self.settle()
        self.client.unlock.assert_called_once_with("1234")
        self.assertTrue(self.lib.vault_open)
        self.win.set_queue([self.track], 0)
        self.lib.cache["private"] = object()
        self.lib.pending[-1] = late = Mock()
        self.lib.vault.click()
        self.settle()
        self.client.lock.assert_called_once()
        self.lib.receive(-1, "old", "")
        late.assert_not_called()
        self.assertFalse(self.lib.vault_open)
        self.assertFalse(self.win.queue)
        self.assertFalse(self.lib.cache)
        self.assertTrue(self.win.cover.isNull())
        self.audio.stop.assert_called_once()

    def test_vault_retry_cancel(self):
        self.client.unlock.side_effect = PirataError("PIN incorreto")
        self.lib.vault.click()
        dialog = self.app.activeModalWidget()
        self.assertEqual(dialog.light, self.win.light)
        dialog.pin.setText("0123")
        dialog.submit.click()
        self.settle()
        self.assertTrue(dialog.error.isVisible())
        self.assertFalse(dialog.pin.text())
        self.assertFalse(self.lib.vault_open)
        QTest.keyClick(dialog.pin, Qt.Key.Key_Escape)
        self.assertFalse(dialog.isVisible())
        self.client.unlock.assert_called_once_with("0123")

    def test_offline_queue(self):
        self.client.artists.side_effect = PirataError("offline")
        self.win.toggle_library()
        self.settle()
        self.assertIn("Ctrl+O", self.lib.message.text())
        self.lib.root("queue")
        self.win.set_queue([{"path": Path("local.mp3"), "title": "Local"}], 0)
        self.assertEqual(self.lib.rows[0]["title"], "Local")
        self.audio.play_url.assert_called_once_with("local.mp3")

    def test_search_does_not_trigger_player_shortcuts(self):
        self.client.search.return_value = {"tracks": [self.track]}
        self.win.focus_search()
        self.settle()
        QTest.keyClicks(self.lib.search, "clara m")
        QTest.keyClick(self.lib.search, Qt.Key.Key_Return)
        self.settle()
        self.assertEqual(self.lib.page, ("search", "clara m"))
        self.assertFalse(self.win.compact)
        self.audio.toggle_mute.assert_not_called()
        self.assertEqual(self.lib.rows[0]["title"], "Maré")

    def test_x11_drawer_preserves_native_window(self):
        w = self.win
        self.lib.root("queue")
        area = w.screen().availableGeometry()
        screen = w.screen()
        if QApplication.platformName() != "xcb":
            area = QRect(0, 0, 1920, 1080)
            screen = Mock()
            screen.availableGeometry.return_value = area
        with patch.object(QApplication, "platformName", return_value="xcb"), \
                patch.object(w, "screen", return_value=screen), \
                patch.object(QApplication, "screenAt", return_value=screen):
            w.resize_mode()
            self.assertTrue(w.reserved)
            width = w.visible_geometry().width()
            for x in (area.left()+12, area.right()+1-width-12):
                w.move_visible(QPoint(x, area.top()+5))
                canvas = w.geometry()
                collapsed = w.mask()
                self.assertEqual(collapsed.boundingRect().width(), width)
                for opening in (True, False):
                    w.toggle_library()
                    for percent in (0, 25, 70, 100):
                        w.drawer.setCurrentTime(w.drawer.duration()*percent//100)
                        self.app.processEvents()
                        self.assertEqual(w.geometry(), canvas)
                        self.assertEqual(w.x()+w.player_offset, x)
                    self.assertEqual(self.lib.isVisible(), opening)
                self.assertEqual(w.mask(), collapsed)
            w.switch_mode()
            self.assertTrue(w.mask().isEmpty())

    def test_player_stays_at_either_edge(self):
        w = self.win
        screen = Mock()
        screen.availableGeometry.return_value = QRect(0, 0, 1600, 960)
        self.lib.root("queue")
        with patch.object(w, "screen", return_value=screen):
            w.resize_mode()
            for x, on_right in ((0, False), (1600-w.width(), True)):
                w.move(x, 90)
                start = w.pos()
                def check_first_frame(rect):
                    self.assertEqual(rect.x()+w.player_offset, start.x())
                    self.assertFalse(self.lib.mask().isEmpty())
                    self.assertFalse(self.lib.mask().intersects(self.lib.rect()))
                    original(rect)

                original = w.set_canvas
                with patch.object(w, "set_canvas", side_effect=check_first_frame):
                    w.toggle_library()
                canvas = w.geometry()
                masks = []
                for percent in (35, 50, 65):
                    w.drawer.setCurrentTime(w.drawer.duration()*percent//100)
                    self.assertEqual(w.geometry(), canvas)
                    self.assertEqual(w.x()+w.player_offset, start.x())
                    mask = self.lib.mask().boundingRect()
                    masks.append(mask.width())
                    if on_right:
                        self.assertEqual(mask.right(), self.lib.width()-1)
                    else:
                        self.assertEqual(mask.left(), 0)
                self.assertTrue(0 < masks[0] < masks[1] < masks[2])
                w.drawer.setCurrentTime(w.drawer.duration())
                self.assertEqual(w.library_left, on_right)
                self.assertEqual(w.x()+w.player_offset, start.x())
                self.assertEqual(w.y(), start.y())
                self.assertEqual(w.hit(QPointF(w.player_offset+231, 612)), "play")
                w.scrub(QPointF(w.player_offset+231, 556))
                self.assertAlmostEqual(w.progress, .5)
                w.press = "volume"
                w.scrub(QPointF(w.player_offset+223, 720))
                self.audio.set_volume.assert_called_with(50)
                w.toggle_library()
                w.drawer.setCurrentTime(w.drawer.duration()//2)
                self.assertEqual(w.geometry(), canvas)
                self.assertEqual(w.x()+w.player_offset, start.x())
                self.assertEqual(self.lib.mask().boundingRect().width(), masks[1])
                w.drawer.setCurrentTime(w.drawer.duration())
                self.assertEqual(w.pos(), start)

    def test_bars_use_current_frequencies_and_clear_on_pause(self):
        self.win.ended = False
        self.audio.mpv.pause = False
        for band in (2, 8, 14):
            self.audio.spectrum_levels.return_value = [float(i == band) for i in range(17)]
            self.win.sample()
            self.assertEqual(self.win.levels.index(max(self.win.levels)), band*4)
        self.audio.mpv.pause = True
        self.win.sample()
        self.assertFalse(any(self.win.levels))

    def test_spectrum_repaints_all_bars(self):
        w = self.win
        w.ended = False
        self.audio.mpv.pause = False
        self.audio.spectrum_levels.return_value = [1.] * 17
        for scale, offset in ((1., 0), (.73, 310), (1.25, 0)):
            with patch.object(w, "scale", scale), patch.object(w, "player_offset", offset), patch.object(w, "update") as update:
                w.sample()
                region = update.call_args.args[0]
                for x in (87, 375):
                    for y in (421, 445):
                        self.assertTrue(region.contains(QPoint(offset + round(x*scale), round(y*scale))))

    def test_title_motion_and_tint(self):
        w = self.win
        w.title = "Um nome de música muito longo " * 3
        w.grab()
        w.marquee.motion.setCurrentTime(2500)
        self.assertGreater(w.marquee.offset, 0)
        w.title = "Curto"
        w.grab()
        self.assertEqual(w.marquee.offset, 0)
        from PySide6.QtGui import QColor
        red = QColor(255, 0, 0, 135)
        w.fade_tints([red, red])
        w.tint_motion.setCurrentTime(360)
        self.assertAlmostEqual(w.tints[0].alpha(), 68, delta=1)
        w.tint_motion.setCurrentTime(720)
        self.assertEqual(w.tints[0], red)

    def test_blur_excludes_shadow_and_corners(self):
        from PySide6.QtCore import QRectF
        from silica3.glass import blur_rectangles
        values = blur_rectangles(QRectF(16, 15, 516, 116), 58, 1.5)
        rects = [QRect(*values[i:i+4]) for i in range(0, len(values), 4)]
        self.assertFalse(any(r.contains(24, 23) for r in rects))
        self.assertTrue(any(r.contains(400, 110) for r in rects))
        self.assertTrue(all(r.left() >= 24 and r.right() < 798 for r in rects))
