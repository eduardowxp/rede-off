"""Fila de downloads: um de cada vez, com histórico guardado em SQLite."""
import json
import sqlite3
import time
import secrets
from concurrent.futures import ThreadPoolExecutor

from yt_dlp.utils import DownloadCancelled

from . import dl

DB = dl.DATA / "downloads.db"
_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="dl")
_last_end = None
_waiting = None
_live = {}        # id -> {"progress", "speed", "eta"}
_cancel = set()   # ids com cancelamento pedido

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS jobs (
  id TEXT PRIMARY KEY, url TEXT NOT NULL, title TEXT NOT NULL, thumb TEXT, kind TEXT NOT NULL,
  height INTEGER, lang TEXT, subs TEXT, lib TEXT NOT NULL, dest TEXT NOT NULL,
  status TEXT NOT NULL, error TEXT, filename TEXT, created_at INTEGER NOT NULL, finished_at INTEGER
);
"""
ACTIVE = ("fila", "baixando", "processando")


def _db():
    c = sqlite3.connect(DB, timeout=10)
    c.row_factory = sqlite3.Row
    return c


def init():
    (dl.DATA / "cache").mkdir(parents=True, exist_ok=True)
    with _db() as c:
        c.executescript(SCHEMA)
        # o que estava em andamento quando o serviço parou não continua sozinho
        c.execute("UPDATE jobs SET status='erro', error='Interrompido: o serviço foi reiniciado.', finished_at=? "
                  "WHERE status IN ('fila','baixando','processando')", (int(time.time()),))


def interval():
    with _db() as c:
        r = c.execute("SELECT value FROM settings WHERE name='interval'").fetchone()
    return r[0] if r else 10


def set_interval(seconds):
    with _db() as c:
        c.execute("INSERT OR REPLACE INTO settings VALUES ('interval', ?)", (seconds,))


def busy():
    with _db() as c:
        return bool(c.execute("SELECT 1 FROM jobs WHERE status IN ('fila','baixando','processando') LIMIT 1").fetchone())


def _remaining():
    if _last_end is None:
        return 0
    return max(0, _last_end + interval() - time.monotonic())


def _row(r):
    d = dict(r)
    d["subs"] = json.loads(d["subs"] or "[]")
    if d["id"] == _waiting and d["status"] == "fila":
        d["wait"] = round(_remaining())
    live = _live.get(d["id"])
    d["progress"] = (live or {}).get("progress", 1.0 if d["status"] == "pronto" else 0.0)
    d["speed"] = (live or {}).get("speed")
    d["eta"] = (live or {}).get("eta")
    return d


def list_jobs(limit=100):
    with _db() as c:
        return [_row(r) for r in c.execute("SELECT * FROM jobs ORDER BY created_at DESC, rowid DESC LIMIT ?", (limit,))]


def get(job_id):
    with _db() as c:
        r = c.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    return _row(r) if r else None


def _set(job_id, **fields):
    cols = ", ".join(f"{k} = ?" for k in fields)
    with _db() as c:
        c.execute(f"UPDATE jobs SET {cols} WHERE id = ?", (*fields.values(), job_id))


def submit(p):
    """p: dict já validado (url, title, thumb, kind, height, lang, subs, lib, rel)."""
    job_id = secrets.token_hex(5)
    with _db() as c:
        c.execute("INSERT INTO jobs (id, url, title, thumb, kind, height, lang, subs, lib, dest, status, created_at)"
                  " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                  (job_id, p["url"], p["title"][:300], p["thumb"], p["kind"], p["height"], p["lang"],
                   json.dumps(p["subs"]), p["lib"], p["rel"], "fila", int(time.time())))
    _pool.submit(_run, job_id)
    return get(job_id)


def retry(job_id):
    # A condição no UPDATE impede que dois cliques enfileirem o mesmo item.
    with _db() as c:
        changed = c.execute(
            "UPDATE jobs SET status='fila', error=NULL, finished_at=NULL, filename=NULL "
            "WHERE id=? AND status='erro'", (job_id,)
        ).rowcount
    if not changed:
        return False
    _pool.submit(_run, job_id)
    return True


def cancel(job_id):
    job = get(job_id)
    if not job or job["status"] not in ACTIVE:
        return False
    _cancel.add(job_id)
    if job["status"] == "fila":
        _set(job_id, status="cancelado", finished_at=int(time.time()))
    return True


def remove(job_id):
    with _db() as c:
        return bool(c.execute(
            "DELETE FROM jobs WHERE id=? AND status NOT IN ('fila','baixando','processando')",
            (job_id,)
        ).rowcount)


def clear_finished():
    with _db() as c:
        return c.execute("DELETE FROM jobs WHERE status NOT IN ('fila','baixando','processando')").rowcount


def _run(job_id):
    global _last_end, _waiting
    _waiting = job_id
    try:
        while job_id not in _cancel and (remaining := _remaining()) > 0:
            time.sleep(min(0.5, remaining))
    finally:
        _waiting = None
    job = get(job_id)
    if not job or job["status"] != "fila" or job_id in _cancel:
        _cancel.discard(job_id)
        return
    with _db() as c:
        if not c.execute("UPDATE jobs SET status='baixando' WHERE id=? AND status='fila'", (job_id,)).rowcount:
            _cancel.discard(job_id)
            return
    _live[job_id] = {"progress": 0.0, "speed": None, "eta": None}

    def on_progress(frac, speed, eta):
        _live[job_id] = {"progress": frac, "speed": speed, "eta": eta}

    def on_stage(stage):
        if job_id in _live:
            _live[job_id]["progress"] = max(_live[job_id]["progress"], 0.99)
        _set(job_id, status=stage)

    try:
        name = dl.download(job["url"], kind=job["kind"], height=job["height"], lang=job["lang"], subs=job["subs"],
                           lib=job["lib"], rel=job["dest"], on_progress=on_progress, on_stage=on_stage,
                           should_cancel=lambda: job_id in _cancel)
        _set(job_id, status="pronto", filename=name, finished_at=int(time.time()))
    except DownloadCancelled:
        _set(job_id, status="cancelado", finished_at=int(time.time()))
    except dl.Falha as e:
        _set(job_id, status="erro", error=str(e), finished_at=int(time.time()))
    except Exception as e:  # noqa: BLE001 - nada deve derrubar a fila
        _set(job_id, status="erro", error=f"Erro inesperado: {type(e).__name__}", finished_at=int(time.time()))
    finally:
        _last_end = time.monotonic()
        _live.pop(job_id, None)
        _cancel.discard(job_id)
