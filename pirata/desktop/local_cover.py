"""Lê a capa em processo separado. A saída padrão contém apenas a imagem."""
import base64
from pathlib import Path
import shutil
import subprocess
import sys


def embedded(path):
    from mutagen import File
    from mutagen.flac import Picture
    audio = File(path)
    tags = getattr(audio, "tags", None) or {}
    pictures = getattr(audio, "pictures", [])
    if hasattr(tags, "getall"):
        pictures = tags.getall("APIC")
    if pictures:
        return next((p for p in pictures if p.type == 3), pictures[0]).data
    if tags.get("covr"):
        return bytes(tags["covr"][0])
    if tags.get("metadata_block_picture"):
        return Picture(base64.b64decode(tags["metadata_block_picture"][0])).data
    if tags.get("coverart"):
        return base64.b64decode(tags["coverart"][0])
    return None


def read_cover(path):
    try:
        from mutagen import MutagenError
    except ImportError:
        MutagenError = ImportError
    try:
        data = embedded(path)
        if data:
            return data
    except (MutagenError, ImportError, OSError, ValueError, TypeError, IndexError, KeyError):
        pass
    for name in ("cover", "folder", "front", "capa", "album"):
        for stem in (name, name.title(), name.upper()):
            for ext in ("jpg", "png", "jpeg", "webp", "JPG", "PNG"):
                image = path.with_name(f"{stem}.{ext}")
                try:
                    if image.is_file() and image.stat().st_size <= 24 * 1024**2:
                        return image.read_bytes()
                except OSError:
                    continue
    if shutil.which("ffmpeg"):
        return subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path),
            "-map", "0:v:0", "-frames:v", "1", "-vf",
            "scale=800:800:force_original_aspect_ratio=decrease",
            "-f", "image2pipe", "-vcodec", "png", "-"], stdout=subprocess.PIPE,
            timeout=10).stdout
    return b""


if __name__ == "__main__":
    sys.stdout.buffer.write(read_cover(Path(sys.argv[1])))
