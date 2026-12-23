"""Inicializa as tabelas do banco de dados e, opcionalmente, a conta da profissional.

Uso:
    python scripts/init_db.py

Para criar ou atualizar a conta da profissional, defina as variáveis de ambiente:
    ADMIN_EMAIL, ADMIN_PASSWORD (forte), ADMIN_NOME (opcional), ADMIN_WHATSAPP (opcional).
Nenhuma senha padrão fica gravada neste script.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app import create_app
from app.models import Usuario, db
from app.security import hash_password
from app.services.validators import (
    normalizar_telefone_whatsapp,
    validar_email,
    validar_nome,
    validar_senha_forte,
)


def inicializar_banco() -> None:
    """Cria as tabelas ORM e opcionalmente provisiona a conta profissional."""
    app = create_app(os.getenv("FLASK_ENV"))
    with app.app_context():
        db.create_all()
        print("Banco de dados inicializado com sucesso.")

        admin_email_raw = os.getenv("ADMIN_EMAIL", "").strip()
        admin_password = os.getenv("ADMIN_PASSWORD", "")

        if not admin_email_raw and not admin_password:
            print(
                "ADMIN_EMAIL/ADMIN_PASSWORD não definidos; "
                "nenhuma conta profissional foi criada ou alterada."
            )
            return

        if not admin_email_raw or not admin_password:
            raise SystemExit(
                "Erro: defina ambas as variáveis ADMIN_EMAIL e ADMIN_PASSWORD."
            )

        try:
            admin_email = validar_email(admin_email_raw)
            validar_senha_forte(admin_password)
            admin_nome = validar_nome(
                os.getenv("ADMIN_NOME")
                or app.config.get("PSICOLOGA_NOME")
                or "Psicóloga"
            )
            whatsapp_raw = (
                os.getenv("ADMIN_WHATSAPP")
                or app.config.get("PSICOLOGA_WHATSAPP")
                or ""
            ).strip()
            admin_whatsapp = (
                normalizar_telefone_whatsapp(whatsapp_raw)
                if whatsapp_raw
                else "(11) 99999-0000"
            )
        except ValueError as exc:
            raise SystemExit(f"Erro de validação: {exc}") from exc

        rounds = int(app.config.get("BCRYPT_ROUNDS", 12))
        existente = Usuario.query.filter_by(email=admin_email).first()
        if existente is None:
            profissional = Usuario(
                nome=admin_nome,
                email=admin_email,
                telefone=admin_whatsapp,
                senha_hash=hash_password(admin_password, rounds=rounds),
                tipo_usuario="profissional",
                ativo=True,
            )
            db.session.add(profissional)
            db.session.commit()
            print(f"Conta profissional criada para: {admin_email}")
        else:
            existente.nome = admin_nome
            existente.telefone = admin_whatsapp
            existente.senha_hash = hash_password(admin_password, rounds=rounds)
            existente.tipo_usuario = "profissional"
            existente.ativo = True
            db.session.commit()
            print(f"Conta profissional atualizada para: {admin_email}")


if __name__ == "__main__":
    inicializar_banco()
