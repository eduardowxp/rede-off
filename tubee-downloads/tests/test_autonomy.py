import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import jobs, updates


class AutonomyTests(unittest.TestCase):
    def test_interval_and_cancel(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(jobs.dl, "DATA", Path(tmp)), \
                patch.object(jobs, "DB", Path(tmp) / "jobs.db"), patch.object(jobs, "_pool"), \
                patch.object(jobs, "_last_end", None), patch.object(jobs.dl, "download") as download:
            jobs.init()
            self.assertEqual(jobs.interval(), 10)
            self.assertEqual(jobs._remaining(), 0)
            jobs.set_interval(20)
            jobs.init()
            self.assertEqual(jobs.interval(), 20)
            params = dict(url="https://example.org/video", title="Teste", thumb=None,
                          kind="video", height=720, lang="pt", subs=[], lib="videos", rel="")
            key = jobs.submit(params)["id"]
            self.assertTrue(jobs.busy())
            jobs._last_end = 100

            def cancel_during_wait(_):
                self.assertEqual(jobs.get(key)["wait"], 15)
                jobs.cancel(key)

            with patch("app.jobs.time.monotonic", return_value=105), \
                    patch("app.jobs.time.sleep", side_effect=cancel_during_wait):
                jobs._run(key)
            download.assert_not_called()
            self.assertEqual(jobs.get(key)["status"], "cancelado")
            self.assertFalse(jobs.busy())

    def test_version_comparison(self):
        self.assertEqual(updates.number("2026.1.2"), updates.number("2026.01.02"))
        self.assertGreater(updates.number("2026.10.1"), updates.number("2026.9.30"))
        with self.assertRaises(ValueError):
            updates.number("../2026.12.12")

    def test_failed_install_keeps_previous_release(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(updates, "ROOT", Path(tmp)), \
                patch("app.updates.subprocess.run", side_effect=[None, OSError("falha")]):
            (Path(tmp) / "active").write_text("2026.12.06")
            with self.assertRaises(OSError):
                updates.install("2026.12.12")
            self.assertEqual(updates.selected(), "2026.12.06")
