"""Validadores e sanitizadores de entrada do usuário."""

from __future__ import annotations

import re

_EMAIL_RE = re.compile(
    r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$"
)
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]+")
_MULTI_SPACE_RE = re.compile(r"\s+")
_UPPER_RE = re.compile(r"[A-ZÁÉÍÓÚÂÊÔÃÕÇ]")
_LOWER_RE = re.compile(r"[a-záéíóúâêôãõç]")
_DIGIT_RE = re.compile(r"\d")
_SPECIAL_RE = re.compile(r"[^A-Za-z0-9ÁÉÍÓÚÂÊÔÃÕÇáéíóúâêôãõç\s]")


def sanitizar_texto(raw: str | None, max_len: int = 300) -> str:
    """Remove caracteres de controle, normaliza espaços e limita o tamanho."""
    if not raw:
        return ""
    limpo = _CONTROL_CHARS_RE.sub("", str(raw))
    limpo = _MULTI_SPACE_RE.sub(" ", limpo).strip()
    return limpo[:max_len]


def validar_nome(raw: str | None) -> str:
    """Valida e normaliza nome completo (3 a 120 caracteres)."""
    nome = sanitizar_texto(raw, max_len=121)
    if len(nome) < 3:
        raise ValueError("Informe seu nome completo (mínimo de 3 caracteres).")
    if len(nome) > 120:
        raise ValueError("O nome completo deve ter no máximo 120 caracteres.")
    return nome


def validar_email(raw: str | None) -> str:
    """Valida e normaliza endereço de e-mail para letras minúsculas."""
    email = sanitizar_texto(raw, max_len=181).lower()
    if not email or len(email) > 180 or not _EMAIL_RE.match(email):
        raise ValueError("Informe um endereço de e-mail válido.")
    return email


def normalizar_telefone_whatsapp(raw: str | None) -> str:
    """Valida e formata número de celular/WhatsApp brasileiro como `(XX) 9XXXX-XXXX`.

    Aceita entrada com pontuação, espaços e prefixo internacional `+55`.
    """
    if not raw:
        raise ValueError("Informe o número de telefone/WhatsApp com DDD.")

    digitos = re.sub(r"\D", "", str(raw))

    # Remove prefixo de país (+55) quando presente com celular brasileiro completo.
    if len(digitos) == 13 and digitos.startswith("55"):
        digitos = digitos[2:]

    if len(digitos) != 11:
        raise ValueError(
            "O WhatsApp deve conter DDD + 9 dígitos no formato (XX) 9XXXX-XXXX."
        )

    ddd = int(digitos[:2])
    if not (11 <= ddd <= 99):
        raise ValueError("Informe um DDD brasileiro válido (11 a 99).")

    if digitos[2] != "9":
        raise ValueError("O número de celular/WhatsApp deve iniciar com o dígito 9.")

    return f"({digitos[:2]}) {digitos[2:7]}-{digitos[7:]}"


def telefone_para_e164_br(telefone_formatado: str) -> str:
    """Converte telefone brasileiro formatado para o padrão E.164 (`+55XXXXXXXXXXX`)."""
    digitos = re.sub(r"\D", "", telefone_formatado or "")
    if len(digitos) == 11:
        return f"+55{digitos}"
    if len(digitos) == 13 and digitos.startswith("55"):
        return f"+{digitos}"
    return f"+55{digitos}"


def validar_senha_forte(senha: str | None) -> None:
    """Garante política mínima de senha forte e limite seguro para bcrypt."""
    if not senha or not isinstance(senha, str):
        raise ValueError("Informe uma senha.")
    if len(senha) < 8:
        raise ValueError("A senha deve ter pelo menos 8 caracteres.")
    if len(senha.encode("utf-8")) > 72:
        raise ValueError("A senha não pode ultrapassar 72 bytes.")
    if not _UPPER_RE.search(senha):
        raise ValueError("A senha deve conter pelo menos uma letra maiúscula.")
    if not _LOWER_RE.search(senha):
        raise ValueError("A senha deve conter pelo menos uma letra minúscula.")
    if not _DIGIT_RE.search(senha):
        raise ValueError("A senha deve conter pelo menos um número.")
    if not _SPECIAL_RE.search(senha):
        raise ValueError("A senha deve conter pelo menos um caractere especial.")
