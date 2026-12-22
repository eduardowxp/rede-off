import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import jobs


class RetryTests(unittest.TestCase):
    def test_retry_reuses_failed_job_and_options(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(jobs.dl, "DATA", Path(tmp)), \
                patch.object(jobs, "DB", Path(tmp) / "jobs.db"), patch.object(jobs, "_pool") as pool, \
                patch.object(jobs.dl, "download") as download:
            jobs.init()
            jobs.set_interval(0)
            options = dict(url="https://example.org/video", title="Teste", thumb=None,
                           kind="video", height=720, lang="pt", subs=["pt"], lib="videos", rel="oc")
            key = jobs.submit(options)["id"]
            download.side_effect = [jobs.dl.Falha("Falhou"), "video.mp4"]
            jobs._run(key)
            self.assertEqual(jobs.get(key)["status"], "erro")
            pool.reset_mock()
            self.assertTrue(jobs.retry(key))
            self.assertFalse(jobs.retry(key))
            self.assertFalse(jobs.remove(key))
            pool.submit.assert_called_once_with(jobs._run, key)
            queued, = jobs.list_jobs()
            self.assertEqual(queued["status"], "fila")
            self.assertIsNone(queued["error"])
            self.assertIsNone(queued["finished_at"])
            jobs._run(key)
            self.assertEqual(jobs.get(key)["status"], "pronto")
            self.assertFalse(jobs.retry(key))
            self.assertEqual(download.call_args.args, (options["url"],))
            for field in ("kind", "height", "lang", "subs", "lib", "rel"):
                self.assertEqual(download.call_args.kwargs[field], options[field])
