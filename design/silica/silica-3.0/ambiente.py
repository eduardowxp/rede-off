"""Seleciona o ambiente local ao executar os scripts diretamente."""
import os
import sys
from importlib.util import find_spec
from pathlib import Path


def iniciar():
    if find_spec("PySide6") is not None:
        return
    local = Path(__file__).resolve().parent / ".venv"
    python = local / "bin" / "python"
    if python.is_file() and Path(sys.prefix).resolve() != local:
        os.execv(python, [str(python), *sys.argv])
    sys.exit("Instale o Sílica nesta pasta com python3 -m venv .venv && "
             ".venv/bin/python -m pip install -e .")
