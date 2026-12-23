"""Utilitários de segurança: senhas bcrypt, CSRF, rate limit, RBAC, headers e auditoria."""

from __future__ import annotations

import hmac
import logging
import re
import secrets
import threading
import time
from collections import deque
from functools import wraps
from typing import Any, Callable
from urllib.parse import urlparse

import bcrypt
from flask import (
    Response,
    abort,
    current_app,
    g,
    jsonify,
    redirect,
    request,
    session,
    url_for,
)

from app.models import AuditLog, Usuario, db

logger = logging.getLogger(__name__)

_MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]+")
_SENSITIVE_PATTERNS = re.compile(
    r"(senha|password|email_pass|token|secret|apikey|api_key|twilio_auth_token|"
    r"evolution_api_key|authorization|bearer|cpf)\s*[=:]\s*\S+",
    re.IGNORECASE,
)


def mascarar_email(email: str | None) -> str:
    """Mascara endereço de e-mail para logs (minimização LGPD)."""
    bruto = (email or "").strip().lower()
    if "@" not in bruto:
        return "***"
    local, dominio = bruto.split("@", 1)
    prefixo = local[:1] if local else ""
    return f"{prefixo}***@{dominio[:60]}"


def mascarar_telefone(telefone: str | None) -> str:
    """Mascara telefone mantendo apenas os 4 últimos dígitos (minimização LGPD)."""
    digitos = re.sub(r"\D", "", telefone or "")
    if len(digitos) < 4:
        return "***"
    return f"***-{digitos[-4:]}"


# ---------------------------------------------------------------------------
# Hash e verificação de senhas
# ---------------------------------------------------------------------------


def hash_password(password: str, rounds: int = 12) -> str:
    """Gera hash seguro bcrypt para a senha informada."""
    if not isinstance(password, str) or not password:
        raise ValueError("Senha inválida para geração de hash.")
    senha_bytes = password.encode("utf-8")
    if len(senha_bytes) > 72:
        raise ValueError("A senha não pode ultrapassar 72 bytes.")
    salt = bcrypt.gensalt(rounds=max(4, min(int(rounds), 16)))
    return bcrypt.hashpw(senha_bytes, salt).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Verifica senha em texto plano contra hash bcrypt em tempo constante."""
    if not password or not password_hash:
        return False
    try:
        return bcrypt.checkpw(
            password.encode("utf-8"),
            password_hash.encode("utf-8"),
        )
    except (ValueError, TypeError):
        return False


# ---------------------------------------------------------------------------
# CSRF
# ---------------------------------------------------------------------------


def get_csrf_token() -> str:
    """Obtém ou gera o token CSRF armazenado na sessão do usuário."""
    token = session.get("_csrf_token")
    if not token or not isinstance(token, str):
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


def validate_csrf_request() -> None:
    """Valida token CSRF em requisições mutáveis (POST, PUT, PATCH, DELETE)."""
    if request.method not in _MUTATING_METHODS:
        return

    token_sessao = session.get("_csrf_token")
    if not token_sessao or not isinstance(token_sessao, str):
        log_audit("csrf_invalido", detalhes="Token de sessão ausente.")
        abort(403, description="Sessão inválida ou expirada. Recarregue a página.")

    token_enviado: str | None = (
        request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
    )
    if not token_enviado and request.is_json:
        payload = request.get_json(silent=True)
        if isinstance(payload, dict):
            valor_json = payload.get("csrf_token")
            if isinstance(valor_json, str):
                token_enviado = valor_json

    if not token_enviado or not hmac.compare_digest(token_sessao, token_enviado):
        log_audit("csrf_invalido", detalhes=f"Rota: {request.path}")
        abort(403, description="Token de segurança CSRF inválido. Recarregue a página.")


# ---------------------------------------------------------------------------
# Rate Limiting em memória (thread-safe, sliding window)
# ---------------------------------------------------------------------------


class RateLimiter:
    """Limitador de taxa em memória por janela deslizante."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = {}

    def is_allowed(
        self, key: str, limit: int, window_seconds: int
    ) -> tuple[bool, int]:
        """Verifica se a requisição está dentro do limite.

        Retorna `(permitido, retry_after_segundos)`.
        """
        agora = time.monotonic()
        limite_inicio = agora - window_seconds

        with self._lock:
            fila = self._buckets.get(key)
            if fila is None:
                fila = deque()
                self._buckets[key] = fila

            while fila and fila[0] <= limite_inicio:
                fila.popleft()

            if len(fila) >= limit:
                retry_after = max(1, int(window_seconds - (agora - fila[0])) + 1)
                return False, retry_after

            fila.append(agora)

            # Limpeza oportunista de buckets antigos para evitar crescimento ilimitado.
            if len(self._buckets) > 5000:
                chaves_vazias = [
                    k for k, v in self._buckets.items() if not v or v[-1] <= limite_inicio
                ]
                for k in chaves_vazias:
                    self._buckets.pop(k, None)

            return True, 0

    def reset(self) -> None:
        """Limpa todos os contadores (útil em testes automatizados)."""
        with self._lock:
            self._buckets.clear()


rate_limiter = RateLimiter()


def get_client_ip() -> str:
    """Obtém o IP de origem de forma segura contra falsificação de header."""
    if current_app.config.get("TRUST_PROXY_HEADERS", False):
        forwarded = request.headers.get("X-Forwarded-For", "")
        if forwarded:
            ip_candidato = forwarded.split(",")[0].strip()
            if ip_candidato:
                return ip_candidato[:45]
    return (request.remote_addr or "desconhecido")[:45]


def rate_limit(
    limit: int, window_seconds: int, key_prefix: str = ""
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Decorator para limitar requisições por IP e rota."""

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            if not current_app.config.get("RATE_LIMIT_ENABLED", True):
                return func(*args, **kwargs)

            prefixo = key_prefix or request.endpoint or func.__name__
            chave = f"{prefixo}:{get_client_ip()}"
            permitido, retry_after = rate_limiter.is_allowed(
                chave, limit, window_seconds
            )
            if not permitido:
                log_audit(
                    "rate_limit_excedido",
                    detalhes=f"Rota={prefixo} RetryAfter={retry_after}s",
                )
                if request.accept_mimetypes.best == "application/json":
                    resp = jsonify(
                        {
                            "erro": "Muitas tentativas. Aguarde alguns instantes.",
                            "retry_after": retry_after,
                        }
                    )
                    resp.status_code = 429
                    resp.headers["Retry-After"] = str(retry_after)
                    return resp
                g.retry_after = retry_after
                abort(
                    429,
                    description=(
                        f"Muitas tentativas em sequência. Aguarde {retry_after} "
                        "segundo(s) e tente novamente."
                    ),
                )
            return func(*args, **kwargs)

        return wrapper

    return decorator


# ---------------------------------------------------------------------------
# Autenticação e RBAC
# ---------------------------------------------------------------------------


def get_current_user() -> Usuario | None:
    """Retorna o usuário autenticado na requisição atual (cache em `flask.g`)."""
    user_id = session.get("user_id")
    if hasattr(g, "_current_user") and getattr(g, "_current_user_id", None) == user_id:
        return g._current_user  # type: ignore[no-any-return]

    usuario: Usuario | None = None
    if isinstance(user_id, int):
        usuario = db.session.get(Usuario, user_id)
        if usuario is not None and not usuario.ativo:
            session.clear()
            usuario = None

    g._current_user_id = user_id
    g._current_user = usuario
    return usuario


def is_safe_redirect_url(target: str | None) -> bool:
    """Garante que o destino de redirecionamento é um caminho interno seguro."""
    if not target or not isinstance(target, str):
        return False
    target = target.strip()
    if not target.startswith("/") or target.startswith("//"):
        return False
    if "\\" in target or any(ord(ch) < 32 or ord(ch) == 127 for ch in target):
        return False
    parsed = urlparse(target)
    return parsed.scheme == "" and parsed.netloc == ""


def login_required(func: Callable[..., Any]) -> Callable[..., Any]:
    """Exige usuário autenticado; caso contrário redireciona para `/login`."""

    @wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        if get_current_user() is None:
            destino = request.full_path if request.query_string else request.path
            destino = destino.rstrip("?")
            if is_safe_redirect_url(destino):
                return redirect(url_for("auth.login", next=destino))
            return redirect(url_for("auth.login"))
        return func(*args, **kwargs)

    return wrapper


def profissional_required(func: Callable[..., Any]) -> Callable[..., Any]:
    """Exige usuário autenticado com perfil `profissional` (RBAC)."""

    @wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        usuario = get_current_user()
        if usuario is None:
            destino = request.full_path if request.query_string else request.path
            destino = destino.rstrip("?")
            if is_safe_redirect_url(destino):
                return redirect(url_for("auth.login", next=destino))
            return redirect(url_for("auth.login"))
        if not usuario.is_profissional:
            log_audit(
                "acesso_negado_admin",
                usuario_id=usuario.id,
                detalhes=f"Rota: {request.path}",
            )
            abort(403, description="Acesso restrito à profissional responsável.")
        return func(*args, **kwargs)

    return wrapper


# ---------------------------------------------------------------------------
# Headers de segurança e auditoria
# ---------------------------------------------------------------------------


def apply_security_headers(response: Response) -> Response:
    """Aplica cabeçalhos HTTP de endurecimento em todas as respostas."""
    csp = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self'; "
        "img-src 'self' data:; "
        "font-src 'self'; "
        "object-src 'none'; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "form-action 'self'"
    )
    response.headers.setdefault("Content-Security-Policy", csp)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault(
        "Permissions-Policy", "geolocation=(), microphone=(), camera=()"
    )
    response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
    response.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")

    if request.is_secure or current_app.config.get("ENV_NAME") == "production":
        response.headers.setdefault(
            "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
        )

    # Evita cache de páginas dinâmicas/autenticadas em navegadores compartilhados.
    endpoint = request.endpoint or ""
    if endpoint not in {"static", "health.health_check"}:
        response.headers["Cache-Control"] = (
            "no-store, no-cache, must-revalidate, max-age=0"
        )
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"

    if response.status_code == 429 and hasattr(g, "retry_after"):
        response.headers.setdefault("Retry-After", str(g.retry_after))

    return response


def sanitizar_detalhe_auditoria(detalhes: str) -> str:
    """Remove caracteres de controle/CRLF e mascara potenciais segredos."""
    texto = _CONTROL_CHARS_RE.sub(" ", detalhes or "").strip()
    texto = _SENSITIVE_PATTERNS.sub(r"\1=[OCULTO]", texto)
    return texto[:300]


def log_audit(
    evento: str,
    usuario_id: int | None = None,
    detalhes: str = "",
    commit: bool = True,
) -> None:
    """Registra evento de auditoria no banco e no logger estruturado."""
    evento_limpo = _CONTROL_CHARS_RE.sub("", evento or "evento")[:60]
    detalhes_limpos = sanitizar_detalhe_auditoria(detalhes)

    ip_origem = "sistema"
    try:
        ip_origem = get_client_ip()
    except RuntimeError:
        pass

    if usuario_id is None:
        try:
            uid = session.get("user_id")
            if isinstance(uid, int):
                usuario_id = uid
        except RuntimeError:
            pass

    logger.info(
        "audit evento=%s usuario_id=%s ip=%s detalhes=%s",
        evento_limpo,
        usuario_id,
        ip_origem,
        detalhes_limpos,
    )

    try:
        registro = AuditLog(
            evento=evento_limpo,
            usuario_id=usuario_id,
            ip_origem=ip_origem,
            detalhes=detalhes_limpos,
        )
        db.session.add(registro)
        if commit:
            db.session.commit()
    except Exception:
        logger.exception("Falha ao persistir registro de auditoria (%s).", evento_limpo)
        try:
            db.session.rollback()
        except Exception:
            pass
