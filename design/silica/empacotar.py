"""Gera o kit portátil a partir da implementação compartilhada e das prévias."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
DESKTOP = HERE.parents[1] / "desktop"


def build():
    destination = HERE / "silica-2.0.zip"
    files = [DESKTOP / name for name in ("silica_ui.py", "silica_demo.py", "test_silica_ui.py")]
    with ZipFile(destination, "w") as archive:
        for path in files + [HERE / name for name in ("README.md", "silica-2.png", "grafite.png")]:
            content = path.read_bytes()
            if path.name == "README.md":
                content = content.replace(b"../../desktop/", b"")
            archive.writestr(ZipInfo("silica-2.0/" + path.name), content, compress_type=ZIP_DEFLATED)
    return destination


if __name__ == "__main__":
    print(build())
