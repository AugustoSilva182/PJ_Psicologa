"""Testes de autenticação, cadastro, validações, perfil e rate limiting."""

from __future__ import annotations

from app.models import Usuario, db
from app.security import verify_password
from tests.base import BaseAppTestCase


class TestAuth(BaseAppTestCase):
    """Valida fluxos de cadastro, login, logout, perfil e rate limit."""

    def _cadastrar(
        self,
        nome: str = "Ana Beatriz Souza",
        email: str = "ana.souza@exemplo.test",
        telefone: str = "(11) 98765-4321",
        senha: str = "SenhaForte@2026!",
        confirmar_senha: str | None = None,
        extra: dict[str, str] | None = None,
    ):
        csrf_token = self.obter_csrf_token("/cadastro")
        payload = {
            "csrf_token": csrf_token,
            "nome": nome,
            "email": email,
            "telefone": telefone,
            "senha": senha,
            "confirmar_senha": senha if confirmar_senha is None else confirmar_senha,
        }
        if extra:
            payload.update(extra)
        return self.client.post("/cadastro", data=payload, follow_redirects=False)

    def test_cadastro_valido_telefone_formatado_e_nao_formatado(self) -> None:
        resp1 = self._cadastrar(
            email="ana.formatado@exemplo.test",
            telefone="(21) 99876-5432",
        )
        self.assertEqual(resp1.status_code, 302)
        self.assertIn("/agenda", resp1.headers["Location"])
        usuario1 = Usuario.query.filter_by(email="ana.formatado@exemplo.test").first()
        self.assertIsNotNone(usuario1)
        assert usuario1 is not None
        self.assertEqual(usuario1.telefone, "(21) 99876-5432")
        self.assertEqual(usuario1.tipo_usuario, "paciente")

        # Encerra sessão para cadastrar outro usuário
        self.logout()

        resp2 = self._cadastrar(
            email="ana.limpo@exemplo.test",
            telefone="11912345678",
        )
        self.assertEqual(resp2.status_code, 302)
        usuario2 = Usuario.query.filter_by(email="ana.limpo@exemplo.test").first()
        self.assertIsNotNone(usuario2)
        assert usuario2 is not None
        self.assertEqual(usuario2.telefone, "(11) 91234-5678")

        self.logout()

        # Aceita também com prefixo +55
        resp3 = self._cadastrar(
            email="ana.e164@exemplo.test",
            telefone="+55 31 99988-7766",
        )
        self.assertEqual(resp3.status_code, 302)
        usuario3 = Usuario.query.filter_by(email="ana.e164@exemplo.test").first()
        self.assertIsNotNone(usuario3)
        assert usuario3 is not None
        self.assertEqual(usuario3.telefone, "(31) 99988-7766")

    def test_rejeita_telefone_invalido(self) -> None:
        telefones_invalidos = [
            "(11) 3344-5566",  # telefone fixo (10 dígitos)
            "(11) 88765-4321",  # celular sem dígito 9
            "(09) 98765-4321",  # DDD inválido (< 11)
            "(11) 9876-543",    # poucos dígitos
            "telefone-invalido",
        ]
        for idx, telefone in enumerate(telefones_invalidos):
            with self.subTest(telefone=telefone):
                resp = self._cadastrar(
                    email=f"tel.invalido.{idx}@exemplo.test",
                    telefone=telefone,
                )
                self.assertEqual(resp.status_code, 400)
                self.assertIsNone(
                    Usuario.query.filter_by(
                        email=f"tel.invalido.{idx}@exemplo.test"
                    ).first()
                )

    def test_rejeita_email_duplicado_e_invalido(self) -> None:
        self.criar_paciente(email="duplicado@exemplo.test")
        resp_dup = self._cadastrar(email="DUPLICADO@EXEMPLO.TEST")
        self.assertEqual(resp_dup.status_code, 409)
        self.assertEqual(
            Usuario.query.filter_by(email="duplicado@exemplo.test").count(), 1
        )

        for idx, email_ruim in enumerate(["sem-arroba", "a@b", "@exemplo.com", "a b@c.com"]):
            with self.subTest(email=email_ruim):
                resp_inv = self._cadastrar(email=email_ruim)
                self.assertEqual(resp_inv.status_code, 400)

    def test_rejeita_senha_fraca_e_confirmacao_divergente(self) -> None:
        senhas_fracas = [
            "Ab1@x",          # curta (< 8)
            "senha123@forte", # sem maiúscula
            "SENHA123@FORTE", # sem minúscula
            "SenhaForte@!",   # sem número
            "SenhaForte123",  # sem caractere especial
        ]
        for idx, senha in enumerate(senhas_fracas):
            with self.subTest(senha=senha):
                resp = self._cadastrar(
                    email=f"fraca.{idx}@exemplo.test",
                    senha=senha,
                )
                self.assertEqual(resp.status_code, 400)

        resp_div = self._cadastrar(
            email="divergente@exemplo.test",
            senha=self.SENHA_PADRAO,
            confirmar_senha="OutraSenha@2026!",
        )
        self.assertEqual(resp_div.status_code, 400)

    def test_senha_armazenada_com_hash_bcrypt(self) -> None:
        senha_teste = "MinhaSenha#Segura99"
        resp = self._cadastrar(email="bcrypt@exemplo.test", senha=senha_teste)
        self.assertEqual(resp.status_code, 302)
        usuario = Usuario.query.filter_by(email="bcrypt@exemplo.test").first()
        self.assertIsNotNone(usuario)
        assert usuario is not None
        self.assertNotEqual(usuario.senha_hash, senha_teste)
        self.assertNotIn(senha_teste, usuario.senha_hash)
        self.assertTrue(usuario.senha_hash.startswith("$2"))
        self.assertTrue(verify_password(senha_teste, usuario.senha_hash))
        self.assertFalse(verify_password("SenhaErrada@1", usuario.senha_hash))

    def test_cadastro_impede_privilege_escalation_tipo_usuario(self) -> None:
        resp = self._cadastrar(
            email="atacante@exemplo.test",
            extra={"tipo_usuario": "profissional"},
        )
        self.assertEqual(resp.status_code, 302)
        usuario = Usuario.query.filter_by(email="atacante@exemplo.test").first()
        self.assertIsNotNone(usuario)
        assert usuario is not None
        self.assertEqual(usuario.tipo_usuario, "paciente")
        self.assertFalse(usuario.is_profissional)

    def test_login_valido_invalido_rotacao_sessao_e_logout(self) -> None:
        paciente = self.criar_paciente(email="paciente.login@exemplo.test")

        # Injeta valor arbitrário e captura token CSRF anterior para checar limpeza de sessão
        with self.client.session_transaction() as sess:
            sess["lixo_fixacao"] = "valor-antigo"
            sess["_csrf_token"] = "token-sessao-antigo"

        resp_ok = self.client.post(
            "/login",
            data={
                "csrf_token": "token-sessao-antigo",
                "email": paciente.email,
                "senha": self.SENHA_PADRAO,
            },
            follow_redirects=False,
        )
        self.assertEqual(resp_ok.status_code, 302)
        self.assertIn("/agenda", resp_ok.headers["Location"])

        with self.client.session_transaction() as sess:
            self.assertNotIn("lixo_fixacao", sess)
            self.assertNotEqual(sess.get("_csrf_token"), "token-sessao-antigo")
            self.assertEqual(sess.get("user_id"), paciente.id)

        # Logout via POST + CSRF encerra a sessão
        resp_logout = self.logout(follow_redirects=False)
        self.assertEqual(resp_logout.status_code, 302)
        self.assertIn("/login", resp_logout.headers["Location"])
        with self.client.session_transaction() as sess:
            self.assertIsNone(sess.get("user_id"))

        # Login inválido: mensagem genérica idêntica para e-mail inexistente e senha errada
        resp_err_senha = self.login(paciente.email, senha="SenhaIncorreta@123")
        resp_err_email = self.login("nao.existe@exemplo.test", senha="SenhaIncorreta@123")
        self.assertEqual(resp_err_senha.status_code, 401)
        self.assertEqual(resp_err_email.status_code, 401)
        corpo_senha = resp_err_senha.get_data(as_text=True)
        corpo_email = resp_err_email.get_data(as_text=True)
        self.assertIn("E-mail ou senha inválidos.", corpo_senha)
        self.assertIn("E-mail ou senha inválidos.", corpo_email)
        self.assertNotIn("não cadastrado", corpo_email.lower())
        self.assertNotIn("usuário não encontrado", corpo_email.lower())

    def test_perfil_valida_whatsapp_e_nao_altera_tipo_ou_email(self) -> None:
        paciente = self.criar_paciente(
            nome="João Pedro",
            email="joao@exemplo.test",
            telefone="(11) 91111-2222",
        )
        self.login(paciente.email)

        # Telefone inválido rejeitado
        csrf_token = self.obter_csrf_token("/perfil")
        resp_invalido = self.client.post(
            "/perfil",
            data={
                "csrf_token": csrf_token,
                "nome": "João Pedro Atualizado",
                "telefone": "1133334444",
            },
            follow_redirects=False,
        )
        self.assertEqual(resp_invalido.status_code, 400)

        # Atualização válida ignora tentativas de alterar email e tipo_usuario
        csrf_token = self.obter_csrf_token("/perfil")
        resp_ok = self.client.post(
            "/perfil",
            data={
                "csrf_token": csrf_token,
                "nome": "João Pedro Oliveira",
                "telefone": "11977778888",
                "email": "outro@exemplo.test",
                "tipo_usuario": "profissional",
            },
            follow_redirects=False,
        )
        self.assertEqual(resp_ok.status_code, 302)
        db.session.refresh(paciente)
        self.assertEqual(paciente.nome, "João Pedro Oliveira")
        self.assertEqual(paciente.telefone, "(11) 97777-8888")
        self.assertEqual(paciente.email, "joao@exemplo.test")
        self.assertEqual(paciente.tipo_usuario, "paciente")

    def test_rate_limit_retorna_429_com_retry_after(self) -> None:
        self.app.config["RATE_LIMIT_ENABLED"] = True
        csrf_token = self.obter_csrf_token("/login")

        status_codes = []
        ultima_resp = None
        for _ in range(11):
            ultima_resp = self.client.post(
                "/login",
                data={
                    "csrf_token": csrf_token,
                    "email": "tentativa@exemplo.test",
                    "senha": "Errada@1234",
                },
                follow_redirects=False,
            )
            status_codes.append(ultima_resp.status_code)

        self.assertEqual(status_codes[:10], [401] * 10)
        self.assertEqual(status_codes[10], 429)
        assert ultima_resp is not None
        self.assertIn("Retry-After", ultima_resp.headers)
        self.assertGreaterEqual(int(ultima_resp.headers["Retry-After"]), 1)
