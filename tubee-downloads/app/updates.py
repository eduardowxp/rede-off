"""Atualizações estáveis do yt-dlp. A imagem original permanece intacta."""
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(os.getenv("DL_DATA_DIR", "/data")) / "engine"
PROXY = os.getenv("OUTBOUND_PROXY", "")
_lock = threading.Lock()
_cached = None
_checked = 0
VERSION = re.compile(r"[0-9]{4}\.[0-9]{1,2}\.[0-9]{1,2}(?:\.[0-9]+)?")


def number(version):
    if not VERSION.fullmatch(version):
        raise ValueError("Versão inválida")
    return tuple(map(int, version.split(".")))


def latest(force=False):
    global _cached, _checked
    with _lock:
        if _cached and time.monotonic() - _checked < (60 if force else 21600):
            return _cached
        client = urllib.request.build_opener(urllib.request.ProxyHandler({"https": PROXY} if PROXY else {}))
        with client.open("https://pypi.org/pypi/yt-dlp/json", timeout=10) as response:
            release = json.load(response)
        version = release["info"]["version"]
        number(version)
        if not any(not f["yanked"] and f["packagetype"] == "bdist_wheel" for f in release["urls"]):
            raise ValueError("Versão indisponível")
        _cached, _checked = version, time.monotonic()
        return version


def selected():
    try:
        version = (ROOT / "active").read_text().strip()
        number(version)
        return version
    except (OSError, ValueError):
        return None


def install(version):
    number(version)
    ROOT.mkdir(parents=True, exist_ok=True)
    target = ROOT / version
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        args = [sys.executable, "-m", "pip", "--isolated", "--disable-pip-version-check",
                "install", "--no-cache-dir", "--only-binary=:all:", "--retries", "1",
                "--index-url", "https://pypi.org/simple", "--target", temp,
                f"yt-dlp[default]=={version}"]
        if PROXY:
            args.extend(["--proxy", PROXY])
        subprocess.run(args, timeout=120, check=True)
        # Testa o pacote em outro interpretador antes de trocar a versão ativa.
        subprocess.run([sys.executable, "-c",
                        "import sys; sys.path.insert(0, sys.argv[1]); "
                        "from app import dl, jobs; import uvicorn, fastapi; "
                        "from app.updates import number; "
                        "assert number(dl.yt_dlp.version.__version__) == number(sys.argv[2]); "
                        "dl.yt_dlp.YoutubeDL({'quiet': True}).close()", temp, version],
                       timeout=20, check=True)
        if target.exists():
            shutil.rmtree(target)
        Path(temp).rename(target)
    marker = ROOT / "active.tmp"
    marker.write_text(version)
    marker.replace(ROOT / "active")


def activate():
    import importlib.metadata
    version = selected()
    if version and number(version) > number(importlib.metadata.version("yt-dlp")):
        path = ROOT / version
        if (path / "yt_dlp" / "__init__.py").is_file():
            sys.path.insert(0, str(path))
            logging.info("Motor do Tubee Downloads: %s", version)
