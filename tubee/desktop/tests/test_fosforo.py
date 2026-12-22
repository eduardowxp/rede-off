"""Verifica o Sílica sem acessar o acervo ou as preferências reais."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import QPoint, QSettings, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from main_window import MainWindow
from silica3.glass import SILVER, cover_tints
from widgets import MediaCard


def contrast(a, b):
    def luminance(color):
        channels = QColor(color).getRgbF()[:3]
        linear = [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in channels]
        return sum(c * k for c, k in zip(linear, (.2126, .7152, .0722)))
    dark, bright = sorted((luminance(a), luminance(b)))
    return (bright + .05) / (dark + .05)


class AppearanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = str(Path(tmp.name) / "settings.ini")
        settings = patch("main_window.QSettings", side_effect=lambda *_: self.settings())
        settings.start()
        self.addCleanup(settings.stop)
        self.addCleanup(self.app.setPalette, self.app.palette())
        self.addCleanup(self.app.setStyleSheet, self.app.styleSheet())

    def settings(self):
        return QSettings(self.path, QSettings.Format.IniFormat)

    def window(self):
        win = MainWindow(None, load_library=False)
        self.addCleanup(win.close)
        win.resize(680, 660)
        win.show()
        self.app.processEvents()
        return win

    def test_resize_cursor_stays_on_frame(self):
        win = self.window()
        frame = win.centralWidget()
        QTest.mouseMove(frame.windowHandle(), QPoint(100, 4))
        self.assertEqual(frame.cursor().shape(), Qt.CursorShape.SizeVerCursor)
        QTest.mouseMove(frame.windowHandle(), win.main_panel.mapTo(win, QPoint(50, 50)))
        self.assertEqual(frame.cursor().shape(), Qt.CursorShape.ArrowCursor)
        QTest.mouseMove(frame.windowHandle(), QPoint(4, 4))
        self.assertEqual(frame.cursor().shape(), Qt.CursorShape.SizeFDiagCursor)
        QTest.mouseMove(frame.windowHandle(), win.btn_brand.mapTo(win, QPoint(10, 10)))
        self.assertEqual(frame.cursor().shape(), Qt.CursorShape.ArrowCursor)

    def test_silica_default_and_transport(self):
        from silica3.glass import CrystalButton
        from player_widget import set_symbol
        win = self.window()
        self.assertEqual(win.palette().highlight().color(), SILVER)
        play = win.player.btn_play
        self.assertIsInstance(play, CrystalButton)
        self.assertFalse(play.playing)
        set_symbol(play, "pause", "Pausar")
        self.assertTrue(play.playing)
        self.assertEqual(play.accessibleName(), "Pausar")
        self.assertFalse(play.grab().isNull())
        set_symbol(play, "play", "Tocar")
        self.assertFalse(play.playing)

    def test_legacy_preferences_do_not_tint_controls(self):
        from PySide6.QtWidgets import QPushButton
        settings = self.settings()
        settings.setValue("fosforo.aparencia.v1", '{"cor":"Lavanda","brilho":100}')
        settings.sync()
        win = self.window()
        card = MediaCard("Pasta", "2 vídeos", is_folder=True)
        win.browse_layout.addWidget(card)
        for widget in (win, card, win.player.slider_pos):
            self.assertEqual(widget.palette().highlight().color(), SILVER)
        for button in win.findChildren(QPushButton):
            self.assertNotIn("Aparência", button.text() + button.toolTip())
        self.assertGreaterEqual(contrast(SILVER, "#393a3e"), 4.5)

    def test_poster_light_follows_art_and_clears(self):
        from PySide6.QtGui import QImage
        win = self.window()
        panel = win.main_panel
        panel.setMinimumHeight(240)
        self.app.processEvents()
        art = QImage(32, 32, QImage.Format.Format_RGB32)
        for color in ("red", "blue"):
            art.fill(QColor(color))
            panel.tints = cover_tints(art)
            pixel = panel.grab().toImage().pixelColor(150, 200)
            self.assertEqual(pixel.red() > pixel.blue(), color == "red")
            self.assertGreaterEqual(contrast(pixel, "#b3b3b6"), 4.5)
        win._clear_browse()
        self.assertIsNone(panel.tints)

    def test_offline_primary_action_in_silver(self):
        from PySide6.QtWidgets import QPushButton
        win = self.window()
        win._render_offline("Serviço indisponível")
        QTest.qWait(60)
        button = win.main_panel.findChild(QPushButton, "btnGold")
        image = button.grab().toImage()
        background = image.pixelColor(round(12 * image.devicePixelRatio()), image.height() // 2)
        self.assertGreaterEqual(contrast(background, "#111315"), 4.5)
        self.assertGreaterEqual(contrast(background, "#1c1d20"), 3)

    def test_fullscreen_restores_frame_and_queue(self):
        win = self.window()
        win.stack.setCurrentIndex(1)
        win.queue_panel.hide()
        win.showMaximized()
        self.app.processEvents()
        win._toggle_fullscreen()
        self.app.processEvents()
        self.assertEqual(win.size(), win.stack.size())
        win._exit_fullscreen()
        self.app.processEvents()
        self.assertTrue(win.isMaximized())
        self.assertTrue(win.queue_panel.isHidden())
        win.showNormal()
        self.app.processEvents()
        self.assertEqual(win.grab().toImage().pixelColor(0, 0).alpha(), 0)

    def test_drag_preserves_grab_point_in_header_and_video(self):
        win = self.window()
        win.move(110, 90)
        start = win.pos()
        point = QPoint(280, 28)
        delta = QPoint(65, 42)
        QTest.mousePress(win.topbar, Qt.MouseButton.LeftButton, pos=point)
        QTest.mouseMove(win.topbar, point + QPoint(1, 1))
        self.assertEqual(win.pos(), start)
        QTest.mouseMove(win.topbar, point + delta)
        self.assertEqual(win.pos(), start + delta)
        QTest.mouseRelease(win.topbar, Qt.MouseButton.LeftButton, pos=point)
        self.assertIsNone(win.centralWidget()._anchor)

        win.stack.setCurrentIndex(1)
        win._toggle_window_video()
        self.app.processEvents()
        start = win.pos()
        with patch("player_widget.QCursor.pos", return_value=win.mapToGlobal(point)):
            win.player._native_press("d")
        self.assertEqual(win.pos(), start)
        win.centralWidget().drag_to(win.mapToGlobal(point + delta))
        self.assertEqual(win.pos(), start + delta)
        win.player._native_press("u")
        win.centralWidget().drag_to(QPoint(0, 0))
        self.assertEqual(win.pos(), start + delta)
        self.assertFalse(win.player.surface._click_timer.isActive())

    def test_window_corners_follow_display_mode(self):
        win = self.window()
        win.stack.setCurrentIndex(1)
        win._toggle_window_video()
        for width in (680, 920):
            win.resize(width, 660)
            self.app.processEvents()
            self.assertEqual(win.mask().boundingRect(), win.rect())
            self.assertFalse(win.mask().contains(win.rect().topLeft()))
            self.assertFalse(win.mask().contains(win.rect().bottomRight()))
        enter = win.showFullScreen

        def check_before_fullscreen():
            self.assertTrue(win.mask().isEmpty())
            enter()

        with patch.object(win, "showFullScreen", side_effect=check_before_fullscreen) as request:
            win._toggle_fullscreen()
            request.assert_called_once()
        self.assertTrue(win.mask().isEmpty())
        win._exit_fullscreen()
        self.assertFalse(win.mask().isEmpty())
        win._toggle_window_video()
        self.assertTrue(win.mask().isEmpty())
        win.showMaximized()
        self.app.processEvents()
        self.assertFalse(win.mask().isEmpty())

    def test_vertical_navigation_and_window_overlay(self):
        win = self.window()
        win.stack.setCurrentIndex(1)
        player = win.player
        player._stage.set_video_aspect(9 / 16)
        self.app.processEvents()
        self.assertTrue(win.queue_panel.isHidden())
        self.assertTrue(player._rail.isVisible())
        with patch.object(win, "_play_neighbor") as neighbor:
            QTest.keyClick(win, Qt.Key.Key_Down)
            neighbor.assert_called_once_with(1)
        player.btn_window.click()
        self.app.processEvents()
        self.assertEqual(player.size(), win.size())
        self.assertFalse(win.isFullScreen())
        player._idle.stop()
        player.controls.setAttribute(Qt.WidgetAttribute.WA_UnderMouse, False)
        player._rail.setAttribute(Qt.WidgetAttribute.WA_UnderMouse, False)
        player._hide_controls()
        self.assertTrue(player.controls.isHidden())
        player._reveal_controls()
        self.assertTrue(player.controls.isVisible())
        win._toggle_fullscreen()
        win._exit_fullscreen()
        self.assertTrue(win.topbar.isHidden())
        player._stage.set_video_aspect(16 / 9)
        win._exit_fullscreen()
        self.assertTrue(win.topbar.isVisible())
        self.assertTrue(win.queue_panel.isVisible())
        self.assertTrue(player._rail.isHidden())

    def test_open_button_focus_after_cancel(self):
        win = self.window()
        with patch("main_window.QFileDialog.getOpenFileNames", return_value=([], "")) as choose:
            QTest.mouseClick(win.btn_open, Qt.MouseButton.LeftButton)
            self.app.processEvents()
            choose.assert_called_once()
            self.assertFalse(win.btn_open.hasFocus())
            win.btn_brand.setFocus()
            QTest.keyClick(win.btn_brand, Qt.Key.Key_Tab)
            self.assertTrue(win.btn_open.hasFocus())
            QTest.mouseClick(win.btn_open, Qt.MouseButton.LeftButton)
            self.assertFalse(win.btn_open.hasFocus())
