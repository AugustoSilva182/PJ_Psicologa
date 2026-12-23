"""Testes de segurança: CSRF, RBAC, headers CSP, XSS, SQLi, Open Redirect e Auditoria."""

from __future__ import annotations

import os
import re
from datetime import timedelta
from unittest.mock import patch

from app.config import ProductionConfig
from app.models import Agendamento, AuditLog, Bloqueio, db
from tests.base import BaseAppTestCase

_SCRIPT_TAG_RE = re.compile(
    r"<script\b([^>]*)>(.*?)</script>", re.IGNORECASE | re.DOTALL
)
_INLINE_STYLE_RE = re.compile(r"""\sstyle\s*=\s*["']""", re.IGNORECASE)
_INLINE_HANDLER_RE = re.compile(r"""\son[a-z]+\s*=\s*["']""", re.IGNORECASE)


class TestSecurity(BaseAppTestCase):
    """Valida controles defensivos obrigatórios da aplicação."""

    def test_post_sem_csrf_retorna_403_em_rotas_criticas(self) -> None:
        paciente = self.criar_paciente()
        slot = self.proximo_slot_util(hora=10)
        ag = Agendamento(usuario_id=paciente.id, data_hora=slot, status="confirmado")
        db.session.add(ag)
        db.session.commit()
        ag_id = ag.id

        self.login(paciente.email)
        rotas = [
            ("/agendar", {"data_hora": slot.strftime("%Y-%m-%dT%H:%M")}),
            ("/logout", {}),
            ("/painel/bloqueios", {"data": slot.date().isoformat(), "motivo": "Teste"}),
            (f"/agendamentos/{ag_id}/cancelar", {}),
        ]
        for rota, payload in rotas:
            with self.subTest(rota=rota):
                resp = self.client.post(rota, data=payload, follow_redirects=False)
                self.assertEqual(resp.status_code, 403)

    def test_rbac_paciente_negado_e_profissional_acessa_painel(self) -> None:
        paciente = self.criar_paciente(
            nome="Patrícia Souza",
            email="patricia@exemplo.test",
            telefone="(11) 97654-3210",
        )
        profissional = self.criar_profissional()
        slot = self.proximo_slot_util(hora=11)
        ag = Agendamento(usuario_id=paciente.id, data_hora=slot, status="confirmado")
        bloqueio = Bloqueio(
            data=self.proximo_dia_util(min_dias=10), motivo="Recesso de teste"
        )
        db.session.add_all([ag, bloqueio])
        db.session.commit()
        bloqueio_id = bloqueio.id

        # Paciente bloqueado no painel e nas rotas de bloqueio
        self.login(paciente.email)
        resp_painel = self.client.get("/painel", follow_redirects=False)
        self.assertEqual(resp_painel.status_code, 403)

        csrf_pac = self.obter_csrf_token("/agenda")
        resp_add = self.client.post(
            "/painel/bloqueios",
            data={
                "csrf_token": csrf_pac,
                "data": (slot.date() + timedelta(days=5)).isoformat(),
                "motivo": "Tentativa indevida",
            },
            follow_redirects=False,
        )
        self.assertEqual(resp_add.status_code, 403)

        resp_rem = self.client.post(
            f"/painel/bloqueios/{bloqueio_id}/remover",
            data={"csrf_token": csrf_pac},
            follow_redirects=False,
        )
        self.assertEqual(resp_rem.status_code, 403)
        self.assertIsNotNone(db.session.get(Bloqueio, bloqueio_id))
        self.logout()

        # Profissional acessa /painel e vê nome e WhatsApp da paciente
        self.login(profissional.email)
        resp_ok = self.client.get("/painel", follow_redirects=False)
        self.assertEqual(resp_ok.status_code, 200)
        html = resp_ok.get_data(as_text=True)
        self.assertIn("Patrícia Souza", html)
        self.assertIn("(11) 97654-3210", html)

    def test_headers_de_seguranca_e_csp_sem_unsafe(self) -> None:
        paciente = self.criar_paciente()
        rotas_publicas = ["/login", "/cadastro", "/health"]
        for rota in rotas_publicas:
            with self.subTest(rota=rota):
                resp = self.client.get(rota)
                csp = resp.headers.get("Content-Security-Policy", "")
                self.assertIn("default-src 'self'", csp)
                self.assertNotIn("unsafe-inline", csp)
                self.assertNotIn("unsafe-eval", csp)
                self.assertEqual(resp.headers.get("X-Content-Type-Options"), "nosniff")
                self.assertEqual(resp.headers.get("X-Frame-Options"), "DENY")
                self.assertTrue(resp.headers.get("Referrer-Policy"))
                self.assertTrue(resp.headers.get("Permissions-Policy"))
                self.assertEqual(resp.headers.get("Cross-Origin-Opener-Policy"), "same-origin")
                self.assertEqual(resp.headers.get("Cross-Origin-Resource-Policy"), "same-origin")
                if rota != "/health":
                    self.assertIn("no-store", resp.headers.get("Cache-Control", ""))

        self.login(paciente.email)
        resp_agenda = self.client.get("/agenda")
        self.assertEqual(resp_agenda.status_code, 200)
        self.assertIn("no-store", resp_agenda.headers.get("Cache-Control", ""))

    def test_templates_renderizados_sem_inline_script_style_ou_handlers(self) -> None:
        profissional = self.criar_profissional()
        paciente = self.criar_paciente()
        slot = self.proximo_slot_util(hora=10)
        db.session.add(
            Agendamento(usuario_id=paciente.id, data_hora=slot, status="confirmado")
        )
        db.session.commit()

        paginas = []
        paginas.append(("/login", self.client.get("/login").get_data(as_text=True)))
        paginas.append(("/cadastro", self.client.get("/cadastro").get_data(as_text=True)))

        self.login(profissional.email)
        for path in ("/agenda", "/perfil", "/painel"):
            paginas.append((path, self.client.get(path).get_data(as_text=True)))

        for path, html in paginas:
            with self.subTest(path=path):
                for match in _SCRIPT_TAG_RE.finditer(html):
                    self.assertEqual(
                        match.group(2).strip(),
                        "",
                        f"<script> inline encontrado em {path}",
                    )
                self.assertIsNone(
                    _INLINE_STYLE_RE.search(html),
                    f"Atributo style= encontrado em {path}",
                )
                self.assertIsNone(
                    _INLINE_HANDLER_RE.search(html),
                    f"Handler inline on*= encontrado em {path}",
                )

    def test_escape_xss_em_nome_paciente_e_motivo_bloqueio(self) -> None:
        xss_nome = "<script>alert('xss_nome')</script>"
        xss_motivo = "<img src=x onerror=alert('xss_motivo')>"
        paciente = self.criar_paciente(nome=xss_nome, email="xss@exemplo.test")
        profissional = self.criar_profissional()
        slot = self.proximo_slot_util(hora=14)
        db.session.add(
            Agendamento(usuario_id=paciente.id, data_hora=slot, status="confirmado")
        )
        db.session.add(
            Bloqueio(data=self.proximo_dia_util(min_dias=6), motivo=xss_motivo)
        )
        db.session.commit()

        self.login(profissional.email)
        html_painel = self.client.get("/painel").get_data(as_text=True)
        self.assertNotIn(xss_nome, html_painel)
        self.assertIn("&lt;script&gt;alert(&#39;xss_nome&#39;)&lt;/script&gt;", html_painel)
        self.assertNotIn(xss_motivo, html_painel)
        self.assertIn("&lt;img src=x onerror=alert(&#39;xss_motivo&#39;)&gt;", html_painel)

    def test_payloads_sql_injection_inofensivos(self) -> None:
        paciente = self.criar_paciente(email="seguro@exemplo.test")
        payload_sqli = "' OR '1'='1' --"

        resp_login = self.login(payload_sqli, senha="x")
        self.assertEqual(resp_login.status_code, 401)

        csrf_cad = self.obter_csrf_token("/cadastro")
        resp_cad = self.client.post(
            "/cadastro",
            data={
                "csrf_token": csrf_cad,
                "nome": "Usuario SQLi",
                "email": payload_sqli,
                "telefone": "(11) 98765-4321",
                "senha": self.SENHA_PADRAO,
                "confirmar_senha": self.SENHA_PADRAO,
            },
        )
        self.assertEqual(resp_cad.status_code, 400)

        self.login(paciente.email)
        resp_agenda = self.client.get(f"/agenda?data={payload_sqli}&visao=dia")
        self.assertEqual(resp_agenda.status_code, 200)
        self.assertIsNotNone(db.session.get(type(paciente), paciente.id))

    def test_open_redirect_bloqueado_no_login(self) -> None:
        paciente = self.criar_paciente()
        for destino in ("https://evil.com", "//evil.com/phish", "javascript:alert(1)"):
            with self.subTest(destino=destino):
                resp = self.login(paciente.email, next_url=destino, follow_redirects=False)
                self.assertEqual(resp.status_code, 302)
                location = resp.headers["Location"]
                self.assertTrue(location.endswith("/agenda"))
                self.assertNotIn("evil.com", location)
                self.logout()

    def test_production_config_exige_secret_key_forte(self) -> None:
        chaves_invalidas = ["", "curta", "dev", "changeme", "x" * 20]
        for chave in chaves_invalidas:
            with self.subTest(chave_len=len(chave)):
                with patch.dict(os.environ, {"SECRET_KEY": chave}, clear=False):
                    with self.assertRaises(ValueError):
                        ProductionConfig()

        chave_valida = os.urandom(24).hex()
        with patch.dict(os.environ, {"SECRET_KEY": chave_valida}, clear=False):
            cfg = ProductionConfig()
            self.assertEqual(cfg.SECRET_KEY, chave_valida)
            self.assertTrue(cfg.SESSION_COOKIE_SECURE)

    def test_health_endpoint_retorna_json_ok(self) -> None:
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.mimetype, "application/json")
        dados = resp.get_json()
        self.assertIsInstance(dados, dict)
        self.assertEqual(dados["status"], "ok")
        self.assertEqual(dados["database"], "ok")
        self.assertIn("timestamp", dados)

    def test_audit_log_registra_eventos_sem_vazar_credenciais(self) -> None:
        email_alvo = "sigiloso.paciente@exemplo.test"
        senha_secreta = "SegredoSuper#2026!"
        self.criar_paciente(email=email_alvo, senha=senha_secreta)

        # Login com falha
        self.login(email_alvo, senha="SenhaErrada#999")
        # Login com sucesso
        self.login(email_alvo, senha=senha_secreta)

        falha = AuditLog.query.filter_by(evento="login_falha").first()
        sucesso = AuditLog.query.filter_by(evento="login_sucesso").first()
        self.assertIsNotNone(falha)
        self.assertIsNotNone(sucesso)
        assert falha is not None
        self.assertNotIn(email_alvo, falha.detalhes)
        self.assertNotIn(senha_secreta, falha.detalhes)
        self.assertNotIn("SenhaErrada#999", falha.detalhes)
        self.assertIn("***@", falha.detalhes)

        # Garante que nenhum registro de auditoria vaza senhas ou tokens
        for registro in AuditLog.query.all():
            self.assertNotIn(senha_secreta, registro.detalhes)
            self.assertNotIn("csrf_token", registro.detalhes.lower())
