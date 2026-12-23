"""Classe base e utilitários compartilhados para testes com unittest."""

from __future__ import annotations

import re
import unittest
from datetime import date, datetime, timedelta
from typing import Any

from app import create_app
from app.models import Usuario, db
from app.security import hash_password, rate_limiter
from app.services.holidays_br import verificar_feriado_br

_CSRF_INPUT_RE = re.compile(
    r"""<input\b[^>]*name=["']csrf_token["'][^>]*value=["']([^"']+)["'][^>]*>""",
    re.IGNORECASE,
)
_CSRF_INPUT_ALT_RE = re.compile(
    r"""<input\b[^>]*value=["']([^"']+)["'][^>]*name=["']csrf_token["'][^>]*>""",
    re.IGNORECASE,
)
_CSRF_META_RE = re.compile(
    r"""<meta\b[^>]*name=["']csrf-token["'][^>]*content=["']([^"']+)["'][^>]*>""",
    re.IGNORECASE,
)


def extrair_csrf_token(html: str) -> str:
    """Extrai o valor do token CSRF de um HTML renderizado."""
    match = _CSRF_INPUT_RE.search(html) or _CSRF_INPUT_ALT_RE.search(html)
    if match:
        return match.group(1)
    meta_match = _CSRF_META_RE.search(html)
    if meta_match:
        return meta_match.group(1)
    raise AssertionError("Token CSRF não encontrado no HTML renderizado.")


class BaseAppTestCase(unittest.TestCase):
    """Base de testes Flask isolada com SQLite em memória."""

    SENHA_PADRAO = "SenhaForte@2026!"

    def setUp(self) -> None:
        super().setUp()
        rate_limiter.reset()
        self.app = create_app("testing")
        self.app.config["PSICOLOGA_NOME"] = "Dra. Helena Martins"
        self.app.config["PSICOLOGA_EMAIL"] = "helena.psicologa@exemplo.test"
        self.app.config["PSICOLOGA_WHATSAPP"] = "(11) 98888-7777"
        self.app_context = self.app.app_context()
        self.app_context.push()
        db.create_all()
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        db.session.remove()
        db.drop_all()
        self.app_context.pop()
        rate_limiter.reset()
        super().tearDown()

    def criar_usuario(
        self,
        nome: str,
        email: str,
        telefone: str,
        senha: str | None = None,
        tipo_usuario: str = "paciente",
        ativo: bool = True,
    ) -> Usuario:
        """Persiste diretamente um usuário no banco de testes."""
        senha_final = senha if senha is not None else self.SENHA_PADRAO
        rounds = int(self.app.config.get("BCRYPT_ROUNDS", 4))
        usuario = Usuario(
            nome=nome,
            email=email.strip().lower(),
            telefone=telefone,
            senha_hash=hash_password(senha_final, rounds=rounds),
            tipo_usuario=tipo_usuario,
            ativo=ativo,
        )
        db.session.add(usuario)
        db.session.commit()
        return usuario

    def criar_paciente(
        self,
        nome: str = "Maria Clara Silva",
        email: str = "maria@exemplo.test",
        telefone: str = "(11) 98765-4321",
        senha: str | None = None,
        ativo: bool = True,
    ) -> Usuario:
        """Cria um usuário com perfil `paciente`."""
        return self.criar_usuario(
            nome=nome,
            email=email,
            telefone=telefone,
            senha=senha,
            tipo_usuario="paciente",
            ativo=ativo,
        )

    def criar_profissional(
        self,
        nome: str = "Dra. Helena Martins",
        email: str = "helena.psicologa@exemplo.test",
        telefone: str = "(11) 98888-7777",
        senha: str | None = None,
    ) -> Usuario:
        """Cria um usuário com perfil `profissional`."""
        return self.criar_usuario(
            nome=nome,
            email=email,
            telefone=telefone,
            senha=senha,
            tipo_usuario="profissional",
            ativo=True,
        )

    def obter_csrf_token(self, path: str = "/login") -> str:
        """Faz GET em `path` e retorna o `csrf_token` do formulário renderizado."""
        resp = self.client.get(path, follow_redirects=True)
        html = resp.get_data(as_text=True)
        return extrair_csrf_token(html)

    def obter_csrf_da_sessao(self) -> str:
        """Obtém o CSRF token diretamente da sessão atual do client de teste."""
        with self.client.session_transaction() as sess:
            token = sess.get("_csrf_token")
        if not token or not isinstance(token, str):
            token = self.obter_csrf_token("/login")
        return token

    def login(
        self,
        email: str,
        senha: str | None = None,
        next_url: str | None = None,
        follow_redirects: bool = False,
    ) -> Any:
        """Efetua login obtendo antes um token CSRF válido."""
        senha_final = senha if senha is not None else self.SENHA_PADRAO
        csrf_token = self.obter_csrf_token("/login")
        payload: dict[str, str] = {
            "csrf_token": csrf_token,
            "email": email,
            "senha": senha_final,
        }
        if next_url is not None:
            payload["next"] = next_url
        return self.client.post(
            "/login", data=payload, follow_redirects=follow_redirects
        )

    def logout(
        self, csrf_token: str | None = None, follow_redirects: bool = False
    ) -> Any:
        """Efetua logout via POST com token CSRF."""
        token = csrf_token if csrf_token is not None else self.obter_csrf_da_sessao()
        return self.client.post(
            "/logout",
            data={"csrf_token": token},
            follow_redirects=follow_redirects,
        )

    def proximo_dia_util(
        self, a_partir_de: date | None = None, min_dias: int = 2
    ) -> date:
        """Retorna a próxima data futura útil (não fim de semana e não feriado BR)."""
        candidato = (a_partir_de or date.today()) + timedelta(days=min_dias)
        work_days = tuple(self.app.config.get("WORK_DAYS", (0, 1, 2, 3, 4)))
        for _ in range(60):
            if candidato.weekday() in work_days and verificar_feriado_br(candidato) is None:
                return candidato
            candidato += timedelta(days=1)
        raise AssertionError("Não foi possível encontrar dia útil livre nos próximos 60 dias.")

    def proximo_slot_util(
        self, hora: int = 10, min_dias: int = 2, a_partir_de: date | None = None
    ) -> datetime:
        """Retorna um datetime futuro em dia útil válido na grade de atendimento."""
        dia = self.proximo_dia_util(a_partir_de=a_partir_de, min_dias=min_dias)
        return datetime(dia.year, dia.month, dia.day, hora, 0)
