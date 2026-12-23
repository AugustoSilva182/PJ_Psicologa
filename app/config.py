"""Configurações da aplicação Flask organizadas por ambiente.

As variáveis sensíveis devem ser fornecidas via ambiente ou arquivo `.env`
(carregado automaticamente com `python-dotenv`), nunca fixadas no código.
"""

from __future__ import annotations

import logging
import os
import secrets
from datetime import timedelta
from pathlib import Path
from typing import Type

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
INSTANCE_DIR = BASE_DIR / "instance"

# Carrega variáveis do arquivo .env se existir, sem sobrescrever variáveis já exportadas.
load_dotenv(BASE_DIR / ".env")

logger = logging.getLogger(__name__)

_CHAVES_INSEGURAS = {
    "dev",
    "secret",
    "changeme",
    "change-me",
    "sua-chave-secreta",
    "substitua-por-uma-chave-forte",
    "default",
    "123456",
}


def _env_bool(nome: str, padrao: bool = False) -> bool:
    """Converte variável de ambiente textual em booleano."""
    valor = os.getenv(nome)
    if valor is None:
        return padrao
    return valor.strip().lower() in {"1", "true", "yes", "sim", "on"}


def _env_int(nome: str, padrao: int) -> int:
    """Converte variável de ambiente textual em inteiro com fallback seguro."""
    valor = os.getenv(nome)
    if valor is None or not valor.strip():
        return padrao
    try:
        return int(valor.strip())
    except ValueError:
        logger.warning("Valor inválido para %s; usando padrão %s.", nome, padrao)
        return padrao


def _env_work_days(padrao: tuple[int, ...] = (0, 1, 2, 3, 4)) -> tuple[int, ...]:
    """Lê dias úteis da semana (0=segunda .. 6=domingo) separados por vírgula."""
    bruto = os.getenv("WORK_DAYS", "")
    if not bruto.strip():
        return padrao
    dias: list[int] = []
    for item in bruto.split(","):
        item = item.strip()
        if item.isdigit():
            dia = int(item)
            if 0 <= dia <= 6 and dia not in dias:
                dias.append(dia)
    return tuple(sorted(dias)) if dias else padrao


def _default_sqlite_uri() -> str:
    """Retorna URI padrão SQLite dentro de `instance/agendamento.db`."""
    db_path = (INSTANCE_DIR / "agendamento.db").resolve()
    return f"sqlite:///{db_path.as_posix()}"


def _normalizar_database_uri(uri: str) -> str:
    """Normaliza prefixos legados `postgres://` para `postgresql://`."""
    if uri.startswith("postgres://"):
        return "postgresql://" + uri[len("postgres://") :]
    return uri


class BaseConfig:
    """Configurações comuns a todos os ambientes."""

    ENV_NAME: str = "base"
    DEBUG: bool = False
    TESTING: bool = False

    SECRET_KEY: str = os.getenv("SECRET_KEY", "")

    SQLALCHEMY_DATABASE_URI: str = _normalizar_database_uri(
        os.getenv("DATABASE_URL") or _default_sqlite_uri()
    )
    SQLALCHEMY_TRACK_MODIFICATIONS: bool = False
    SQLALCHEMY_ENGINE_OPTIONS: dict[str, object] = {
        "pool_pre_ping": True,
    }

    # Segurança de sessão e requisições
    SESSION_COOKIE_HTTPONLY: bool = True
    SESSION_COOKIE_SAMESITE: str = "Lax"
    SESSION_COOKIE_SECURE: bool = _env_bool("SESSION_COOKIE_SECURE", False)
    SESSION_COOKIE_NAME: str = os.getenv("SESSION_COOKIE_NAME", "pj_psicologa_session")
    PERMANENT_SESSION_LIFETIME: timedelta = timedelta(hours=8)
    MAX_CONTENT_LENGTH: int = 1024 * 1024  # 1 MiB

    BCRYPT_ROUNDS: int = _env_int("BCRYPT_ROUNDS", 12)
    RATE_LIMIT_ENABLED: bool = _env_bool("RATE_LIMIT_ENABLED", True)
    TRUST_PROXY_HEADERS: bool = _env_bool("TRUST_PROXY_HEADERS", False)

    # Regras da agenda clínica
    WORK_DAYS: tuple[int, ...] = _env_work_days((0, 1, 2, 3, 4))
    WORK_START_HOUR: int = _env_int("WORK_START_HOUR", 8)
    WORK_END_HOUR: int = _env_int("WORK_END_HOUR", 18)
    SLOT_DURATION_MINUTES: int = _env_int("SLOT_DURATION_MINUTES", 60)

    # Dados institucionais da profissional
    PSICOLOGA_NOME: str = os.getenv("PSICOLOGA_NOME", "Dra. Helena Martins")
    PSICOLOGA_EMAIL: str = os.getenv("PSICOLOGA_EMAIL", "")
    PSICOLOGA_WHATSAPP: str = os.getenv("PSICOLOGA_WHATSAPP", "")

    # Configuração de envio de e-mail
    EMAIL_MODE: str = os.getenv("EMAIL_MODE", "auto").strip().lower()
    EMAIL_HOST: str = os.getenv("EMAIL_HOST", "").strip()
    EMAIL_PORT: int = _env_int("EMAIL_PORT", 587)
    EMAIL_USER: str = os.getenv("EMAIL_USER", "").strip()
    EMAIL_PASS: str = os.getenv("EMAIL_PASS", "")
    EMAIL_USE_TLS: bool = _env_bool("EMAIL_USE_TLS", True)
    EMAIL_USE_SSL: bool = _env_bool("EMAIL_USE_SSL", False)
    EMAIL_FROM: str = os.getenv("EMAIL_FROM", "").strip()

    # Configuração de envio de WhatsApp
    WHATSAPP_PROVIDER: str = os.getenv("WHATSAPP_PROVIDER", "mock").strip().lower()
    TWILIO_ACCOUNT_SID: str = os.getenv("TWILIO_ACCOUNT_SID", "").strip()
    TWILIO_AUTH_TOKEN: str = os.getenv("TWILIO_AUTH_TOKEN", "")
    TWILIO_WHATSAPP_FROM: str = os.getenv("TWILIO_WHATSAPP_FROM", "").strip()
    EVOLUTION_API_URL: str = os.getenv("EVOLUTION_API_URL", "").strip()
    EVOLUTION_API_KEY: str = os.getenv("EVOLUTION_API_KEY", "")
    EVOLUTION_INSTANCE: str = os.getenv("EVOLUTION_INSTANCE", "").strip()

    # Disparo síncrono (padrão) ou assíncrono em background
    NOTIFICATIONS_ASYNC: bool = _env_bool("NOTIFICATIONS_ASYNC", False)

    @classmethod
    def validar(cls) -> None:
        """Valida invariantes da configuração ao inicializar a aplicação."""
        if not (0 <= cls.WORK_START_HOUR < cls.WORK_END_HOUR <= 24):
            raise ValueError(
                "WORK_START_HOUR e WORK_END_HOUR devem satisfazer 0 <= início < fim <= 24."
            )
        if cls.SLOT_DURATION_MINUTES <= 0 or cls.SLOT_DURATION_MINUTES > 240:
            raise ValueError("SLOT_DURATION_MINUTES deve estar entre 1 e 240 minutos.")
        if not (4 <= cls.BCRYPT_ROUNDS <= 16):
            raise ValueError("BCRYPT_ROUNDS deve estar entre 4 e 16.")


class DevelopmentConfig(BaseConfig):
    """Configuração de desenvolvimento local."""

    ENV_NAME: str = "development"
    DEBUG: bool = False
    BCRYPT_ROUNDS: int = _env_int("BCRYPT_ROUNDS", 12)

    def __init__(self) -> None:
        chave = os.getenv("SECRET_KEY", "").strip()
        if not chave:
            self.SECRET_KEY = secrets.token_hex(32)
            logger.warning(
                "SECRET_KEY não definida no ambiente; gerada chave efêmera "
                "para desenvolvimento. Defina SECRET_KEY no .env para manter sessões entre reinícios."
            )
        else:
            self.SECRET_KEY = chave


class TestingConfig(BaseConfig):
    """Configuração para testes automatizados isolados."""

    ENV_NAME: str = "testing"
    TESTING: bool = True
    DEBUG: bool = False
    SECRET_KEY: str = secrets.token_hex(32)
    SQLALCHEMY_DATABASE_URI: str = "sqlite:///:memory:"
    BCRYPT_ROUNDS: int = 4
    RATE_LIMIT_ENABLED: bool = False
    EMAIL_MODE: str = "mock"
    WHATSAPP_PROVIDER: str = "mock"
    NOTIFICATIONS_ASYNC: bool = False
    SESSION_COOKIE_SECURE: bool = False


class ProductionConfig(BaseConfig):
    """Configuração endurecida para produção."""

    ENV_NAME: str = "production"
    DEBUG: bool = False
    TESTING: bool = False
    SESSION_COOKIE_SECURE: bool = True
    BCRYPT_ROUNDS: int = max(_env_int("BCRYPT_ROUNDS", 12), 12)

    def __init__(self) -> None:
        chave = os.getenv("SECRET_KEY", "").strip()
        if len(chave) < 32 or chave.lower() in _CHAVES_INSEGURAS:
            raise ValueError(
                "Em produção, SECRET_KEY é obrigatória, não pode ser padrão "
                "e deve ter pelo menos 32 caracteres aleatórios."
            )
        self.SECRET_KEY = chave
        # Atualiza URI com base no ambiente atual no momento da inicialização.
        self.SQLALCHEMY_DATABASE_URI = _normalizar_database_uri(
            os.getenv("DATABASE_URL") or _default_sqlite_uri()
        )
        self.EMAIL_MODE = os.getenv("EMAIL_MODE", "auto").strip().lower()
        self.WHATSAPP_PROVIDER = os.getenv("WHATSAPP_PROVIDER", "mock").strip().lower()
        self.EVOLUTION_API_URL = os.getenv("EVOLUTION_API_URL", "").strip()
        if self.EMAIL_USE_TLS and self.EMAIL_USE_SSL:
            logger.warning(
                "EMAIL_USE_TLS e EMAIL_USE_SSL estão ambos ativos; SMTP usará SSL."
            )
        if self.EVOLUTION_API_URL and self.EVOLUTION_API_URL.lower().startswith(
            "http://"
        ):
            logger.warning(
                "EVOLUTION_API_URL usa HTTP sem criptografia em produção; prefira HTTPS."
            )


_CONFIG_MAP: dict[str, Type[BaseConfig]] = {
    "development": DevelopmentConfig,
    "dev": DevelopmentConfig,
    "testing": TestingConfig,
    "test": TestingConfig,
    "production": ProductionConfig,
    "prod": ProductionConfig,
}


def get_config(config_name: str | None = None) -> BaseConfig:
    """Resolve e instancia a classe de configuração apropriada."""
    nome = (config_name or os.getenv("FLASK_ENV") or "development").strip().lower()
    config_cls = _CONFIG_MAP.get(nome)
    if config_cls is None:
        raise ValueError(
            f"Ambiente '{nome}' inválido. Use: development, testing ou production."
        )
    instancia = config_cls()
    instancia.validar()
    return instancia
