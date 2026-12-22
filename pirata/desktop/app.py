#!/usr/bin/env python3
"""Ponto de entrada da Rádio Pirata Desktop (PySide6 + libmpv)."""
from __future__ import annotations

import locale
import sys
from pathlib import Path

# Obrigatório antes de carregar o libmpv em sistemas pt_BR
locale.setlocale(locale.LC_NUMERIC, "C")

from PySide6.QtGui import QIcon  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from api_client import PirataClient  # noqa: E402
from silica import SilicaPlayer  # noqa: E402


def main() -> int:
    files = sys.argv[1:]
    options = set()
    while files and files[0] in ("--capsula", "--biblioteca", "--", "--classico"):
        flag = files.pop(0)
        if flag == "--":
            break
        options.add(flag)
    app = QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    locale.setlocale(locale.LC_NUMERIC, "C")
    app.setApplicationName("Rádio Pirata")
    app.setDesktopFileName("radio-pirata")
    icon_path = Path(__file__).resolve().parent.parent / "app" / "static" / "icons" / "icon-512.png"
    if icon_path.is_file():
        app.setWindowIcon(QIcon(str(icon_path)))

    client = PirataClient()
    if "--classico" in options:
        from main_window import MainWindow
        win = MainWindow(client, load_library=not files)
        win.show()
        if files:
            win.open_local_files(files)
        return app.exec()
    win = SilicaPlayer(compact="--capsula" in options, client=client)
    win.show()
    if files:
        win.open_files(files)
    if "--biblioteca" in options:
        win.toggle_library()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
