"""Tubee Downloads: baixe vídeos e áudios para a sua biblioteca, escolhendo qualidade e faixa de áudio."""
import ipaddress
import logging
import os
import urllib.parse
from pathlib import Path

import yt_dlp
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import dl, jobs, updates

STATIC = Path(__file__).parent / "static"
EXTRA_HOSTS = {h.strip().lower() for h in os.environ.get("DL_HOSTS", "").split(",") if h.strip()}
TUBEE_URL = os.environ.get("DL_TUBEE_URL", "").strip()

app = FastAPI(title="Tubee Downloads", docs_url=None, redoc_url=None, openapi_url=None)
jobs.init()
app.state.restart = False
app.state.updating = False
app.state.writes = 0

CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data: https:; connect-src 'self'; "
       "base-uri 'none'; form-action 'self'; frame-ancestors 'none'; object-src 'none'")


def _host_ok(host_header):
    """Anti DNS-rebinding: só atende pelo próprio PC, por IP ou por nomes que você liberar."""
    host = (urllib.parse.urlsplit("//" + host_header).hostname or "").lower()
    if not host:
        return False
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        pass
    return host == "localhost" or host.endswith(".localhost") or host == "tubee-downloads" or host in EXTRA_HOSTS


@app.middleware("http")
async def guard(request: Request, call_next):
    if not _host_ok(request.headers.get("host", "")):
        return PlainTextResponse("Endereço não permitido. Veja DL_HOSTS no README.", status_code=421)
    if request.method not in ("GET", "HEAD") and request.headers.get("x-dl") != "1":
        return PlainTextResponse("Pedido recusado.", status_code=403)
    # O único loop ASGI reserva a atualização antes de delegar às threads.
    writing = request.method not in ("GET", "HEAD")
    installing = writing and request.url.path == "/api/engine/update"
    if writing:
        if app.state.updating or (installing and app.state.writes):
            return JSONResponse({"detail": "Há outra operação em andamento. Tente novamente em instantes."}, 409)
        app.state.writes += 1
        if installing:
            app.state.updating = True
    try:
        resp = await call_next(request)
    finally:
        if writing:
            app.state.writes -= 1
            if installing and not app.state.restart:
                app.state.updating = False
    resp.headers["Content-Security-Policy"] = CSP
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["X-Frame-Options"] = "DENY"
    return resp


class UrlIn(BaseModel):
    url: str = Field(min_length=4, max_length=2000)
    playlist: bool = False


class NewJob(BaseModel):
    url: str = Field(min_length=4, max_length=2000)
    title: str = Field(default="", max_length=300)
    thumb: str = Field(default="", max_length=1000)
    kind: str = Field(pattern="^(video|audio)$")
    height: int | None = Field(default=None, ge=100, le=4320)
    lang: str | None = Field(default=None, max_length=12)
    subs: list[str] = Field(default_factory=list, max_length=10)
    lib: str = Field(default="videos", pattern="^(videos|music)$")
    dest: str = Field(default="", max_length=400)


class BatchItem(BaseModel):
    url: str = Field(min_length=4, max_length=2000)
    title: str = Field(default="", max_length=300)
    thumb: str = Field(default="", max_length=1000)


class NewBatch(BaseModel):
    items: list[BatchItem] = Field(min_length=1, max_length=200)
    kind: str = Field(pattern="^(video|audio)$")
    height: int | None = Field(default=None, ge=100, le=4320)
    lang: str | None = Field(default=None, max_length=12)
    subs: list[str] = Field(default_factory=list, max_length=10)
    lib: str = Field(default="videos", pattern="^(videos|music)$")
    dest: str = Field(default="", max_length=400)


@app.get("/api/config")
def config():
    return {"music": dl.MUSIC_ENABLED, "tubee_url": TUBEE_URL if TUBEE_URL.startswith(("http://", "https://")) else "",
            "yt_dlp": yt_dlp.version.__version__, "interval": jobs.interval()}


class Interval(BaseModel):
    seconds: int = Field(ge=0, le=300, strict=True)


@app.post("/api/interval")
def change_interval(body: Interval):
    jobs.set_interval(body.seconds)
    return {"interval": body.seconds}


@app.get("/api/engine")
def engine(force: bool = False):
    current = yt_dlp.version.__version__
    try:
        latest = updates.latest(force)
        available = updates.number(latest) > updates.number(current)
    except Exception:
        logging.exception("Consulta ao PyPI falhou")
        raise HTTPException(503, "Não foi possível consultar o PyPI. Tente novamente mais tarde.")
    return {"current": current, "latest": latest, "available": available}


@app.post("/api/engine/update")
def update_engine():
    if jobs.busy():
        raise HTTPException(409, "Espere a fila terminar antes de atualizar.")
    if not hasattr(app.state, "server"):
        raise HTTPException(503, "Inicie o servidor com python -m app.serve para atualizar.")
    release = engine()
    if not release["available"]:
        return release
    try:
        updates.install(release["latest"])
    except Exception:
        logging.exception("Atualização do yt-dlp falhou")
        raise HTTPException(503, "Falha ao instalar. A versão atual foi mantida.")
    app.state.restart = True
    app.state.server.should_exit = True
    return release


@app.get("/api/folders")
def folders(lib: str = "videos"):
    try:
        return {"folders": dl.list_folders(lib)}
    except dl.Falha as e:
        raise HTTPException(400, str(e))


@app.post("/api/analyze")
def analyze(body: UrlIn):
    try:
        return dl.analyze(body.url, playlist=body.playlist)
    except dl.Falha as e:
        raise HTTPException(422, str(e))


@app.post("/api/downloads", status_code=201)
def new_download(body: NewJob):
    try:
        url = dl.clean_url(body.url)
        if body.kind == "audio" and body.lib != "music":
            raise dl.Falha("Áudio vai para a pasta de músicas.")
        if body.kind == "video" and body.lib != "videos":
            raise dl.Falha("Vídeo vai para a pasta de vídeos.")
        dl.resolve_dest(body.lib, body.dest)           # valida e cria a pasta agora, para falhar cedo
        dl.format_spec(body.kind, body.height, body.lang)
    except dl.Falha as e:
        raise HTTPException(422, str(e))
    thumb = body.thumb if body.thumb.startswith("https://") else ""
    return jobs.submit({"url": url, "title": body.title.strip() or url, "thumb": thumb, "kind": body.kind,
                        "height": body.height, "lang": body.lang or None, "subs": [s for s in body.subs if dl.LANG_RE.match(s)],
                        "lib": body.lib, "rel": body.dest})


@app.post("/api/downloads/batch", status_code=201)
def new_batch_download(body: NewBatch):
    try:
        if body.kind == "audio" and body.lib != "music":
            raise dl.Falha("Áudio vai para a pasta de músicas.")
        if body.kind == "video" and body.lib != "videos":
            raise dl.Falha("Vídeo vai para a pasta de vídeos.")
        dl.resolve_dest(body.lib, body.dest)
        dl.format_spec(body.kind, body.height, body.lang)
        cleaned = []
        for item in body.items:
            u = dl.clean_url(item.url)
            thumb = item.thumb if item.thumb.startswith("https://") else ""
            cleaned.append((u, item.title.strip() or u, thumb))
    except dl.Falha as e:
        raise HTTPException(422, str(e))
    subs = [s for s in body.subs if dl.LANG_RE.match(s)]
    created = [
        jobs.submit({
            "url": u, "title": title, "thumb": thumb, "kind": body.kind,
            "height": body.height, "lang": body.lang or None, "subs": subs,
            "lib": body.lib, "rel": body.dest,
        })
        for u, title, thumb in cleaned
    ]
    return {"jobs": created, "count": len(created)}


@app.get("/api/downloads")
def list_downloads():
    return {"jobs": jobs.list_jobs()}


@app.post("/api/downloads/{job_id}/retry")
def retry_download(job_id: str):
    if not jobs.retry(job_id):
        raise HTTPException(409, "Só é possível tentar novamente um download com erro.")
    return {"ok": True}


@app.post("/api/downloads/{job_id}/cancel")
def cancel_download(job_id: str):
    if not jobs.cancel(job_id):
        raise HTTPException(404, "Não há o que cancelar.")
    return {"ok": True}


@app.delete("/api/downloads/{job_id}")
def remove_download(job_id: str):
    if not jobs.remove(job_id):
        raise HTTPException(404, "Não encontrado (ou ainda em andamento).")
    return {"ok": True}


@app.delete("/api/downloads")
def clear_downloads():
    return {"removed": jobs.clear_finished()}


@app.get("/api/downloads/{job_id}/file")
def download_job_file(job_id: str):
    job = jobs.get(job_id)
    if not job or job["status"] != "pronto" or not job.get("filename"):
        raise HTTPException(404, "Arquivo não disponível.")
    try:
        path = dl.resolve_file(job["lib"], job["dest"], job["filename"])
    except dl.Falha as e:
        raise HTTPException(404, str(e))
    return FileResponse(path, filename=path.name, media_type="application/octet-stream")


app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
