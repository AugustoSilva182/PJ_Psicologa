"""Serviço de notificações bilaterais (e-mail SMTP e WhatsApp Twilio/Evolution/mock)."""

from __future__ import annotations

import logging
import re
import smtplib
import threading
from concurrent.futures import ThreadPoolExecutor
from email.message import EmailMessage
from typing import Any, Mapping
from urllib.parse import urlparse

import requests
from flask import current_app

from app.security import mascarar_email, mascarar_telefone
from app.services.validators import telefone_para_e164_br

logger = logging.getLogger(__name__)
_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_\-]+$")
_CRLF_RE = re.compile(r"[\r\n]+")

_CONFIG_KEYS = (
    "PSICOLOGA_NOME",
    "PSICOLOGA_EMAIL",
    "PSICOLOGA_WHATSAPP",
    "EMAIL_MODE",
    "EMAIL_HOST",
    "EMAIL_PORT",
    "EMAIL_USER",
    "EMAIL_PASS",
    "EMAIL_USE_TLS",
    "EMAIL_USE_SSL",
    "EMAIL_FROM",
    "WHATSAPP_PROVIDER",
    "TWILIO_ACCOUNT_SID",
    "TWILIO_AUTH_TOKEN",
    "TWILIO_WHATSAPP_FROM",
    "EVOLUTION_API_URL",
    "EVOLUTION_API_KEY",
    "EVOLUTION_INSTANCE",
    "NOTIFICATIONS_ASYNC",
)


def extrair_config_notificacao(config: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Cria um snapshot imutável (dict simples) seguro para uso em threads."""
    origem = config if config is not None else current_app.config
    return {chave: origem.get(chave) for chave in _CONFIG_KEYS}


def _resolver_modo_email(cfg: Mapping[str, Any]) -> str:
    modo = str(cfg.get("EMAIL_MODE") or "auto").strip().lower()
    if modo == "auto":
        return "smtp" if cfg.get("EMAIL_HOST") else "mock"
    return modo if modo in {"mock", "smtp"} else "mock"


def enviar_email(
    destinatario: str,
    assunto: str,
    corpo_texto: str,
    corpo_html: str | None = None,
    config_snapshot: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Envia e-mail via SMTP (STARTTLS/SSL) ou modo mock seguro."""
    cfg = config_snapshot if config_snapshot is not None else extrair_config_notificacao()
    if not destinatario:
        return {
            "ok": False,
            "canal": "email",
            "modo": "indisponivel",
            "destinatario": "",
            "erro": "Destinatário de e-mail não configurado.",
        }

    modo = _resolver_modo_email(cfg)
    if modo == "mock":
        logger.info(
            "notificacao_email_mock destinatario=%s",
            mascarar_email(destinatario),
        )
        return {
            "ok": True,
            "canal": "email",
            "modo": "mock",
            "destinatario": destinatario,
        }

    host = str(cfg.get("EMAIL_HOST") or "").strip()
    port = int(cfg.get("EMAIL_PORT") or 587)
    user = str(cfg.get("EMAIL_USER") or "").strip()
    password = str(cfg.get("EMAIL_PASS") or "")
    use_tls = bool(cfg.get("EMAIL_USE_TLS", True))
    use_ssl = bool(cfg.get("EMAIL_USE_SSL", False))
    remetente = str(cfg.get("EMAIL_FROM") or user or "no-reply@clinica.local").strip()

    if not host:
        return {
            "ok": False,
            "canal": "email",
            "modo": "smtp",
            "destinatario": destinatario,
            "erro": "EMAIL_HOST não configurado.",
        }

    mensagem = EmailMessage()
    mensagem["From"] = _CRLF_RE.sub("", remetente)
    mensagem["To"] = _CRLF_RE.sub("", destinatario)
    mensagem["Subject"] = _CRLF_RE.sub(" ", assunto).strip()
    mensagem.set_content(corpo_texto)
    if corpo_html:
        mensagem.add_alternative(corpo_html, subtype="html")

    try:
        if use_ssl:
            with smtplib.SMTP_SSL(host, port, timeout=10) as smtp:
                if user and password:
                    smtp.login(user, password)
                smtp.send_message(mensagem)
        else:
            with smtplib.SMTP(host, port, timeout=10) as smtp:
                smtp.ehlo()
                if use_tls:
                    smtp.starttls()
                    smtp.ehlo()
                if user and password:
                    smtp.login(user, password)
                smtp.send_message(mensagem)

        logger.info("notificacao_email_smtp_ok destinatario=%s", mascarar_email(destinatario))
        return {
            "ok": True,
            "canal": "email",
            "modo": "smtp",
            "destinatario": destinatario,
        }
    except Exception as exc:
        logger.warning(
            "notificacao_email_falha destinatario=%s tipo_erro=%s",
            mascarar_email(destinatario),
            type(exc).__name__,
        )
        return {
            "ok": False,
            "canal": "email",
            "modo": "smtp",
            "destinatario": destinatario,
            "erro": "Falha ao enviar e-mail pelo provedor SMTP.",
        }


def enviar_whatsapp(
    telefone: str,
    mensagem: str,
    config_snapshot: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Envia mensagem de WhatsApp via `mock`, `twilio` ou `evolution`."""
    cfg = config_snapshot if config_snapshot is not None else extrair_config_notificacao()
    if not telefone:
        return {
            "ok": False,
            "canal": "whatsapp",
            "modo": "indisponivel",
            "destinatario": "",
            "erro": "Telefone/WhatsApp não configurado.",
        }

    provider = str(cfg.get("WHATSAPP_PROVIDER") or "mock").strip().lower()
    if provider == "mock":
        logger.info(
            "notificacao_whatsapp_mock destinatario=%s",
            mascarar_telefone(telefone),
        )
        return {
            "ok": True,
            "canal": "whatsapp",
            "modo": "mock",
            "destinatario": telefone,
        }

    destino_e164 = telefone_para_e164_br(telefone)

    if provider == "twilio":
        sid = str(cfg.get("TWILIO_ACCOUNT_SID") or "").strip()
        token = str(cfg.get("TWILIO_AUTH_TOKEN") or "")
        origem = str(cfg.get("TWILIO_WHATSAPP_FROM") or "").strip()
        if not (sid and token and origem):
            return {
                "ok": False,
                "canal": "whatsapp",
                "modo": "twilio",
                "destinatario": telefone,
                "erro": "Credenciais Twilio incompletas.",
            }
        if not _SAFE_ID_RE.match(sid):
            return {
                "ok": False,
                "canal": "whatsapp",
                "modo": "twilio",
                "destinatario": telefone,
                "erro": "TWILIO_ACCOUNT_SID em formato inválido.",
            }

        url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
        remetente = origem if origem.startswith("whatsapp:") else f"whatsapp:{origem}"
        try:
            resp = requests.post(
                url,
                data={
                    "From": remetente,
                    "To": f"whatsapp:{destino_e164}",
                    "Body": mensagem,
                },
                auth=(sid, token),
                timeout=10,
            )
            if 200 <= resp.status_code < 300:
                logger.info(
                    "notificacao_whatsapp_twilio_ok destinatario=%s",
                    mascarar_telefone(telefone),
                )
                return {
                    "ok": True,
                    "canal": "whatsapp",
                    "modo": "twilio",
                    "destinatario": telefone,
                }
            logger.warning(
                "notificacao_whatsapp_twilio_status=%s destinatario=%s",
                resp.status_code,
                mascarar_telefone(telefone),
            )
            return {
                "ok": False,
                "canal": "whatsapp",
                "modo": "twilio",
                "destinatario": telefone,
                "erro": f"Twilio retornou status HTTP {resp.status_code}.",
            }
        except requests.RequestException as exc:
            logger.warning(
                "notificacao_whatsapp_twilio_falha destinatario=%s tipo_erro=%s",
                mascarar_telefone(telefone),
                type(exc).__name__,
            )
            return {
                "ok": False,
                "canal": "whatsapp",
                "modo": "twilio",
                "destinatario": telefone,
                "erro": "Falha de conexão com a API Twilio.",
            }

    if provider == "evolution":
        base_url = str(cfg.get("EVOLUTION_API_URL") or "").strip().rstrip("/")
        api_key = str(cfg.get("EVOLUTION_API_KEY") or "")
        instance = str(cfg.get("EVOLUTION_INSTANCE") or "").strip()
        if not (base_url and api_key and instance):
            return {
                "ok": False,
                "canal": "whatsapp",
                "modo": "evolution",
                "destinatario": telefone,
                "erro": "Configuração Evolution API incompleta.",
            }
        parsed_url = urlparse(base_url)
        if parsed_url.scheme not in {"https", "http"} or not parsed_url.netloc:
            return {
                "ok": False,
                "canal": "whatsapp",
                "modo": "evolution",
                "destinatario": telefone,
                "erro": "EVOLUTION_API_URL inválida (use http:// ou https://).",
            }
        if not _SAFE_ID_RE.match(instance):
            return {
                "ok": False,
                "canal": "whatsapp",
                "modo": "evolution",
                "destinatario": telefone,
                "erro": "EVOLUTION_INSTANCE em formato inválido.",
            }

        url = f"{base_url}/message/sendText/{instance}"
        numero_evolution = destino_e164.lstrip("+")
        try:
            resp = requests.post(
                url,
                json={"number": numero_evolution, "text": mensagem},
                headers={"apikey": api_key, "Content-Type": "application/json"},
                timeout=10,
            )
            if 200 <= resp.status_code < 300:
                logger.info(
                    "notificacao_whatsapp_evolution_ok destinatario=%s",
                    mascarar_telefone(telefone),
                )
                return {
                    "ok": True,
                    "canal": "whatsapp",
                    "modo": "evolution",
                    "destinatario": telefone,
                }
            logger.warning(
                "notificacao_whatsapp_evolution_status=%s destinatario=%s",
                resp.status_code,
                mascarar_telefone(telefone),
            )
            return {
                "ok": False,
                "canal": "whatsapp",
                "modo": "evolution",
                "destinatario": telefone,
                "erro": f"Evolution API retornou status HTTP {resp.status_code}.",
            }
        except requests.RequestException as exc:
            logger.warning(
                "notificacao_whatsapp_evolution_falha destinatario=%s tipo_erro=%s",
                mascarar_telefone(telefone),
                type(exc).__name__,
            )
            return {
                "ok": False,
                "canal": "whatsapp",
                "modo": "evolution",
                "destinatario": telefone,
                "erro": "Falha de conexão com a Evolution API.",
            }

    return {
        "ok": False,
        "canal": "whatsapp",
        "modo": provider,
        "destinatario": telefone,
        "erro": f"Provedor de WhatsApp desconhecido: {provider}.",
    }


def _executar_disparo_bilateral(
    tarefas: dict[str, tuple[Any, tuple[Any, ...], dict[str, Any]]],
) -> dict[str, dict[str, Any]]:
    """Executa todas as notificações simultaneamente via ThreadPoolExecutor."""
    resultados: dict[str, dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=4) as executor:
        futuros = {
            chave: executor.submit(func, *args, **kwargs)
            for chave, (func, args, kwargs) in tarefas.items()
        }
        for chave, futuro in futuros.items():
            try:
                resultados[chave] = futuro.result(timeout=20)
            except Exception as exc:
                logger.exception("Erro inesperado no envio '%s': %s", chave, exc)
                resultados[chave] = {
                    "ok": False,
                    "canal": chave,
                    "erro": "Erro interno ao disparar notificação.",
                }
    return resultados


def notificar_agendamento_bilateral(
    agendamento: Any,
    paciente: Any,
    config_snapshot: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Dispara notificações simultâneas de confirmação para paciente e profissional."""
    cfg = (
        dict(config_snapshot)
        if config_snapshot is not None
        else extrair_config_notificacao()
    )

    psicologa_nome = str(cfg.get("PSICOLOGA_NOME") or "Psicóloga Responsável")
    psicologa_email = str(cfg.get("PSICOLOGA_EMAIL") or "").strip()
    psicologa_whatsapp = str(cfg.get("PSICOLOGA_WHATSAPP") or "").strip()

    data_fmt = agendamento.data_hora.strftime("%d/%m/%Y")
    hora_fmt = agendamento.data_hora.strftime("%H:%M")

    # Mensagens para o paciente
    assunto_paciente = f"Consulta confirmada — {data_fmt} às {hora_fmt}"
    texto_paciente = (
        f"Olá, {paciente.nome}!\n\n"
        f"Seu agendamento foi confirmado com sucesso.\n"
        f"Profissional: {psicologa_nome}\n"
        f"Data: {data_fmt}\n"
        f"Horário: {hora_fmt}\n\n"
        f"Caso precise reagendar ou cancelar, acesse o portal do paciente."
    )
    whatsapp_paciente = (
        f"Olá, {paciente.nome}! Sua consulta com {psicologa_nome} está confirmada "
        f"para {data_fmt} às {hora_fmt}."
    )

    # Mensagens para a profissional
    assunto_prof = f"Novo agendamento: {paciente.nome} — {data_fmt} às {hora_fmt}"
    texto_prof = (
        f"Olá, {psicologa_nome}!\n\n"
        f"Um novo agendamento foi registrado na sua agenda:\n"
        f"Paciente: {paciente.nome}\n"
        f"Data: {data_fmt}\n"
        f"Horário: {hora_fmt}\n"
        f"WhatsApp do paciente: {paciente.telefone}\n"
        f"E-mail do paciente: {paciente.email}\n"
    )
    whatsapp_prof = (
        f"Novo agendamento confirmado!\n"
        f"Paciente: {paciente.nome}\n"
        f"Data: {data_fmt} às {hora_fmt}\n"
        f"Contato WhatsApp: {paciente.telefone}"
    )

    tarefas: dict[str, tuple[Any, tuple[Any, ...], dict[str, Any]]] = {
        "paciente_email": (
            enviar_email,
            (paciente.email, assunto_paciente, texto_paciente),
            {"config_snapshot": cfg},
        ),
        "paciente_whatsapp": (
            enviar_whatsapp,
            (paciente.telefone, whatsapp_paciente),
            {"config_snapshot": cfg},
        ),
        "profissional_email": (
            enviar_email,
            (psicologa_email, assunto_prof, texto_prof),
            {"config_snapshot": cfg},
        ),
        "profissional_whatsapp": (
            enviar_whatsapp,
            (psicologa_whatsapp, whatsapp_prof),
            {"config_snapshot": cfg},
        ),
    }

    if bool(cfg.get("NOTIFICATIONS_ASYNC", False)):
        thread = threading.Thread(
            target=_executar_disparo_bilateral,
            args=(tarefas,),
            daemon=True,
            name=f"notify-agendamento-{agendamento.id}",
        )
        thread.start()
        return {
            "ok": True,
            "modo": "async",
            "disparado": True,
        }

    return _executar_disparo_bilateral(tarefas)
