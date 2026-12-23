"""Ponto de entrada WSGI e servidor local de desenvolvimento."""

from __future__ import annotations

import os

from app import create_app


def _env_bool(nome: str, padrao: bool = False) -> bool:
    valor = os.getenv(nome)
    if valor is None:
        return padrao
    return valor.strip().lower() in {"1", "true", "yes", "sim", "on"}


app = create_app(os.getenv("FLASK_ENV"))

if __name__ == "__main__":
    env_nome = (os.getenv("FLASK_ENV") or "development").strip().lower()
    host = os.getenv("FLASK_HOST", "127.0.0.1")
    port = int(os.getenv("FLASK_PORT", "5000"))
    # Nunca permite ativar o debugger interativo Werkzeug em produção.
    debug = _env_bool("FLASK_DEBUG", False) and env_nome not in {"production", "prod"}
    app.run(host=host, port=port, debug=debug)
