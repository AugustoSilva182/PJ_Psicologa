"""Testes do serviço de notificações bilaterais (mock, SMTP, Twilio, Evolution)."""

from __future__ import annotations

import os
from unittest.mock import MagicMock, patch

import requests

from app.models import Agendamento
from app.services.notifications import (
    enviar_email,
    enviar_whatsapp,
    notificar_agendamento_bilateral,
)
from app.services.schedule import criar_agendamento
from tests.base import BaseAppTestCase


class TestNotifications(BaseAppTestCase):
    """Valida disparo bilateral, payloads, sanitização CRLF e resiliência a falhas."""

    def _criar_agendamento_orm(self):
        paciente = self.criar_paciente(
            nome="Carlos Eduardo Mendes",
            email="carlos.mendes@exemplo.test",
            telefone="(11) 99123-4567",
        )
        slot = self.proximo_slot_util(hora=16)
        agendamento, _ = criar_agendamento(paciente, slot)
        return paciente, agendamento

    def test_modo_mock_disparo_bilateral_sem_rede(self) -> None:
        paciente, agendamento = self._criar_agendamento_orm()
        cfg = dict(self.app.config)
        cfg["EMAIL_MODE"] = "mock"
        cfg["WHATSAPP_PROVIDER"] = "mock"

        with (
            patch("app.services.notifications.smtplib.SMTP") as mock_smtp,
            patch("app.services.notifications.requests.post") as mock_post,
        ):
            resultado = notificar_agendamento_bilateral(
                agendamento, paciente, config_snapshot=cfg
            )

        mock_smtp.assert_not_called()
        mock_post.assert_not_called()
        for chave in (
            "paciente_email",
            "paciente_whatsapp",
            "profissional_email",
            "profissional_whatsapp",
        ):
            self.assertIn(chave, resultado)
            self.assertTrue(resultado[chave]["ok"])
            self.assertEqual(resultado[chave]["modo"], "mock")

    def test_smtp_starttls_envia_email_bilateral_com_dados_corretos(self) -> None:
        paciente, agendamento = self._criar_agendamento_orm()
        cfg = {
            "PSICOLOGA_NOME": "Dra. Helena Martins",
            "PSICOLOGA_EMAIL": "helena.psicologa@exemplo.test",
            "PSICOLOGA_WHATSAPP": "(11) 98888-7777",
            "EMAIL_MODE": "smtp",
            "EMAIL_HOST": "smtp.exemplo.test",
            "EMAIL_PORT": 587,
            "EMAIL_USER": "no-reply@exemplo.test",
            "EMAIL_PASS": os.urandom(8).hex(),
            "EMAIL_USE_TLS": True,
            "EMAIL_USE_SSL": False,
            "EMAIL_FROM": "no-reply@exemplo.test",
            "WHATSAPP_PROVIDER": "mock",
            "NOTIFICATIONS_ASYNC": False,
        }

        mensagens_enviadas = []
        smtp_instance = MagicMock()
        smtp_instance.send_message.side_effect = mensagens_enviadas.append
        smtp_cm = MagicMock()
        smtp_cm.__enter__.return_value = smtp_instance
        smtp_cm.__exit__.return_value = False

        with patch("app.services.notifications.smtplib.SMTP", return_value=smtp_cm) as mock_smtp:
            resultado = notificar_agendamento_bilateral(
                agendamento, paciente, config_snapshot=cfg
            )

        self.assertTrue(resultado["paciente_email"]["ok"])
        self.assertTrue(resultado["profissional_email"]["ok"])
        self.assertEqual(mock_smtp.call_count, 2)
        self.assertEqual(smtp_instance.starttls.call_count, 2)
        self.assertEqual(smtp_instance.login.call_count, 2)
        self.assertEqual(len(mensagens_enviadas), 2)

        por_destino = {msg["To"]: msg for msg in mensagens_enviadas}
        data_fmt = agendamento.data_hora.strftime("%d/%m/%Y")
        hora_fmt = agendamento.data_hora.strftime("%H:%M")

        msg_paciente = por_destino[paciente.email]
        corpo_paciente = msg_paciente.get_content()
        self.assertIn(data_fmt, corpo_paciente)
        self.assertIn(hora_fmt, corpo_paciente)
        self.assertIn("Dra. Helena Martins", corpo_paciente)

        msg_prof = por_destino["helena.psicologa@exemplo.test"]
        corpo_prof = msg_prof.get_content()
        self.assertIn(paciente.nome, corpo_prof)
        self.assertIn(data_fmt, corpo_prof)
        self.assertIn(hora_fmt, corpo_prof)
        self.assertIn(paciente.telefone, corpo_prof)

    def test_whatsapp_twilio_e_evolution_payloads_timeout_auth_e_e164(self) -> None:
        mock_resp = MagicMock()
        mock_resp.status_code = 201

        sid_teste = "AC" + "a1b2c3d4" * 4
        token_teste = "tok_" + os.urandom(6).hex()
        cfg_twilio = {
            "WHATSAPP_PROVIDER": "twilio",
            "TWILIO_ACCOUNT_SID": sid_teste,
            "TWILIO_AUTH_TOKEN": token_teste,
            "TWILIO_WHATSAPP_FROM": "+14155238886",
        }
        with patch("app.services.notifications.requests.post", return_value=mock_resp) as mock_post:
            res_tw = enviar_whatsapp(
                "(11) 99123-4567", "Consulta confirmada", config_snapshot=cfg_twilio
            )

        self.assertTrue(res_tw["ok"])
        self.assertEqual(res_tw["modo"], "twilio")
        _, kwargs_tw = mock_post.call_args
        self.assertEqual(kwargs_tw["timeout"], 10)
        self.assertEqual(kwargs_tw["auth"], (sid_teste, token_teste))
        self.assertEqual(kwargs_tw["data"]["To"], "whatsapp:+5511991234567")
        self.assertEqual(kwargs_tw["data"]["From"], "whatsapp:+14155238886")
        self.assertEqual(kwargs_tw["data"]["Body"], "Consulta confirmada")

        # Evolution API
        api_key_teste = "evo_" + os.urandom(6).hex()
        cfg_evo = {
            "WHATSAPP_PROVIDER": "evolution",
            "EVOLUTION_API_URL": "https://evolution.exemplo.test/",
            "EVOLUTION_API_KEY": api_key_teste,
            "EVOLUTION_INSTANCE": "clinica_principal",
        }
        with patch("app.services.notifications.requests.post", return_value=mock_resp) as mock_post:
            res_evo = enviar_whatsapp(
                "(21) 98877-6655", "Lembrete de sessão", config_snapshot=cfg_evo
            )

        self.assertTrue(res_evo["ok"])
        self.assertEqual(res_evo["modo"], "evolution")
        args_evo, kwargs_evo = mock_post.call_args
        self.assertEqual(
            args_evo[0], "https://evolution.exemplo.test/message/sendText/clinica_principal"
        )
        self.assertEqual(kwargs_evo["timeout"], 10)
        self.assertEqual(kwargs_evo["headers"]["apikey"], api_key_teste)
        self.assertEqual(kwargs_evo["json"]["number"], "5521988776655")
        self.assertEqual(kwargs_evo["json"]["text"], "Lembrete de sessão")

    def test_resiliencia_quando_smtp_e_whatsapp_falham_agendamento_permanece_salvo(self) -> None:
        paciente = self.criar_paciente()
        slot = self.proximo_slot_util(hora=13)
        self.app.config["EMAIL_MODE"] = "smtp"
        self.app.config["EMAIL_HOST"] = "smtp.indisponivel.test"
        self.app.config["WHATSAPP_PROVIDER"] = "twilio"
        self.app.config["TWILIO_ACCOUNT_SID"] = "AC" + "01234567" * 4
        self.app.config["TWILIO_AUTH_TOKEN"] = "tok_" + os.urandom(6).hex()
        self.app.config["TWILIO_WHATSAPP_FROM"] = "+14155238886"

        self.login(paciente.email)
        csrf_token = self.obter_csrf_token("/agenda")

        with (
            patch(
                "app.services.notifications.smtplib.SMTP",
                side_effect=OSError("SMTP unreachable"),
            ),
            patch(
                "app.services.notifications.requests.post",
                side_effect=requests.Timeout("Gateway timeout"),
            ),
        ):
            resp = self.client.post(
                "/agendar",
                data={
                    "csrf_token": csrf_token,
                    "data_hora": slot.strftime("%Y-%m-%dT%H:%M"),
                    "visao": "dia",
                    "data_retorno": slot.date().isoformat(),
                },
                follow_redirects=False,
            )

        self.assertEqual(resp.status_code, 302)
        salvo = Agendamento.query.filter_by(data_hora=slot, status="confirmado").first()
        self.assertIsNotNone(salvo)

        # Verifica retorno estruturado com ok=False em ambos os canais
        assert salvo is not None
        with (
            patch(
                "app.services.notifications.smtplib.SMTP",
                side_effect=OSError("SMTP down"),
            ),
            patch(
                "app.services.notifications.requests.post",
                side_effect=requests.ConnectionError("No route"),
            ),
        ):
            rel = notificar_agendamento_bilateral(salvo, paciente)

        for chave in (
            "paciente_email",
            "paciente_whatsapp",
            "profissional_email",
            "profissional_whatsapp",
        ):
            self.assertFalse(rel[chave]["ok"])

    def test_sanitizacao_crlf_em_cabecalhos_smtp(self) -> None:
        cfg = {
            "EMAIL_MODE": "smtp",
            "EMAIL_HOST": "smtp.exemplo.test",
            "EMAIL_PORT": 587,
            "EMAIL_USE_TLS": True,
            "EMAIL_USE_SSL": False,
            "EMAIL_FROM": "no-reply@exemplo.test\r\nBcc: evil@atacante.test",
        }
        capturadas = []
        smtp_instance = MagicMock()
        smtp_instance.send_message.side_effect = capturadas.append
        smtp_cm = MagicMock()
        smtp_cm.__enter__.return_value = smtp_instance
        smtp_cm.__exit__.return_value = False

        with patch("app.services.notifications.smtplib.SMTP", return_value=smtp_cm):
            res = enviar_email(
                destinatario="paciente@exemplo.test\r\nBcc: outro@evil.test",
                assunto="Confirmação\r\nX-Injected: sim",
                corpo_texto="Corpo seguro",
                config_snapshot=cfg,
            )

        self.assertTrue(res["ok"])
        self.assertEqual(len(capturadas), 1)
        msg = capturadas[0]
        for header in ("From", "To", "Subject"):
            valor = str(msg[header])
            self.assertNotIn("\r", valor)
            self.assertNotIn("\n", valor)
