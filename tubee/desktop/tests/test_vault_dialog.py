"""Cofre simulado, sem acesso ao serviço ou ao PIN real."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QLineEdit, QWidget
from main_window import VaultDialog, TubeeError


class VaultTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.parent = QWidget()
        self.unlock = Mock()
        self.dialog = VaultDialog(self.parent, self.unlock)
        self.dialog.show()
        self.app.processEvents()
        self.addCleanup(self.dialog.close)

    def test_cancel(self):
        d = self.dialog
        self.assertTrue(d.windowFlags() & Qt.WindowType.FramelessWindowHint)
        self.assertGreaterEqual(d.width(), 420)
        self.assertEqual(d.pin.echoMode(), QLineEdit.EchoMode.Password)
        self.assertFalse(d.submit.isEnabled())
        QTest.keyClicks(d.pin, "0123")
        QTest.keyClick(d.pin, Qt.Key.Key_Escape)
        self.unlock.assert_not_called()
        self.assertFalse(d.pin.text())
        self.assertFalse(d.isVisible())

    def test_retry(self):
        d = self.dialog
        self.unlock.side_effect = [TubeeError("PIN incorreto"), {}]
        QTest.keyClicks(d.pin, "1234")
        QTest.keyClick(d.pin, Qt.Key.Key_Return)
        self.assertTrue(d.error.isVisible())
        self.assertFalse(d.pin.text())
        self.assertFalse(d.submit.isEnabled())
        QTest.keyClicks(d.pin, "0123")
        d.submit.click()
        self.unlock.assert_called_with("0123")
        self.assertEqual(d.result(), QDialog.DialogCode.Accepted)
        self.assertFalse(d.pin.text())
