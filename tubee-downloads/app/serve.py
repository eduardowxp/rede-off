"""Reinicia o servidor após concluir as respostas HTTP da atualização."""
import os
import sys

from . import updates


def main():
    updates.activate()
    import uvicorn
    from .main import app

    server = uvicorn.Server(uvicorn.Config(app, host="0.0.0.0", port=8000))
    app.state.server = server
    server.run()
    if app.state.restart:
        os.execv(sys.executable, [sys.executable, "-m", "app.serve"])


if __name__ == "__main__":
    main()
