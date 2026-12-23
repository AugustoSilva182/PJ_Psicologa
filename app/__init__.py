"""Application factory Flask do sistema PJ_Psicologa."""

from __future__ import annotations

import logging
import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, render_template, request
from sqlalchemy import event
from sqlalchemy.engine import Engine
from werkzeug.exceptions import HTTPException

from app.config import get_config
from app.models import db
from app.security import (
    apply_security_headers,
    get_csrf_token,
    get_current_user,
    validate_csrf_request,
)


def _configurar_logging(app: Flask) -> None:
    """Configura logging estruturado sem expor dados sensíveis."""
    nivel = logging.INFO if not app.testing else logging.WARNING
    if not app.logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
            )
        )
        app.logger.addHandler(handler)
    app.logger.setLevel(nivel)


@event.listens_for(Engine, "connect")
def _configurar_sqlite_pragmas(dbapi_connection: Any, _connection_record: Any) -> None:
    """Aplica pragmas de integridade e concorrência para conexões SQLite."""
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.execute("PRAGMA busy_timeout=5000;")
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA synchronous=NORMAL;")
        except sqlite3.DatabaseError:
            # Em bancos em memória WAL pode não ser aplicável; segue seguro.
            pass
        finally:
            cursor.close()


def _garantir_diretorio_sqlite(uri: str) -> None:
    """Cria o diretório pai do banco SQLite em arquivo, se necessário."""
    if not uri.startswith("sqlite:///"):
        return
    caminho_str = uri[len("sqlite:///") :].split("?", 1)[0]
    if not caminho_str or caminho_str == ":memory:":
        return
    Path(caminho_str).parent.mkdir(parents=True, exist_ok=True)


def _registrar_error_handlers(app: Flask) -> None:
    """Registra páginas de erro amigáveis sem vazar stack trace."""
    mensagens = {
        400: ("Requisição inválida", "Os dados enviados não puderam ser processados."),
        403: ("Acesso negado", "Você não tem permissão para realizar esta ação."),
        404: ("Página não encontrada", "O endereço solicitado não existe ou foi movido."),
        405: ("Método não permitido", "O método HTTP utilizado não é permitido nesta rota."),
        413: ("Requisição muito grande", "O volume de dados enviado excedeu o limite permitido."),
        429: (
            "Limite de tentativas excedido",
            "Muitas tentativas em sequência. Aguarde alguns instantes.",
        ),
        500: (
            "Erro interno",
            "Ocorreu um erro inesperado. Tente novamente em alguns instantes.",
        ),
    }

    def _render_erro(exc: Exception, status_fixo: int | None = None) -> tuple[Any, int]:
        codigo = status_fixo
        descricao = None
        if isinstance(exc, HTTPException):
            codigo = codigo or exc.code or 500
            descricao = exc.description
        else:
            codigo = codigo or 500
            app.logger.exception("Erro interno não tratado: %s", exc)

        titulo, msg_padrao = mensagens.get(
            codigo, ("Erro", "Não foi possível concluir a solicitação.")
        )
        mensagem = descricao if codigo != 500 and descricao else msg_padrao

        if request.accept_mimetypes.best == "application/json":
            return jsonify({"erro": titulo, "mensagem": mensagem, "status": codigo}), codigo

        return (
            render_template(
                "errors/error.html",
                codigo=codigo,
                titulo=titulo,
                mensagem=mensagem,
            ),
            codigo,
        )

    for status_code in (400, 403, 404, 405, 413, 429):
        app.register_error_handler(status_code, _render_erro)

    app.register_error_handler(500, lambda exc: _render_erro(exc, 500))


def create_app(config_name: str | None = None) -> Flask:
    """Cria e configura uma instância da aplicação Flask."""
    app = Flask(__name__)
    config_obj = get_config(config_name)
    app.config.from_object(config_obj)

    _configurar_logging(app)
    _garantir_diretorio_sqlite(str(app.config.get("SQLALCHEMY_DATABASE_URI", "")))

    db.init_app(app)

    # Blueprints
    from app.routes.admin import admin_bp
    from app.routes.agenda import agenda_bp
    from app.routes.auth import auth_bp
    from app.routes.health import health_bp

    app.register_blueprint(health_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(agenda_bp)
    app.register_blueprint(admin_bp)

    # Contexto global para templates Jinja2
    @app.context_processor
    def _injetar_contexto() -> dict[str, Any]:
        return {
            "csrf_token": get_csrf_token,
            "current_user": get_current_user(),
            "psicologa_nome": app.config.get("PSICOLOGA_NOME", "Psicóloga"),
            "ano_atual": date.today().year,
        }

    # Proteções globais de requisição e resposta
    app.before_request(validate_csrf_request)
    app.after_request(apply_security_headers)

    _registrar_error_handlers(app)

    return app
