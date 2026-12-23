"""Rotas de autenticação, cadastro de pacientes, logout e perfil."""

from __future__ import annotations

import secrets
import threading

from flask import (
    Blueprint,
    Response,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from sqlalchemy.exc import IntegrityError

from app.models import Usuario, db
from app.security import (
    get_current_user,
    hash_password,
    is_safe_redirect_url,
    log_audit,
    login_required,
    mascarar_email,
    rate_limit,
    verify_password,
)
from app.services.validators import (
    normalizar_telefone_whatsapp,
    validar_email,
    validar_nome,
    validar_senha_forte,
)

auth_bp = Blueprint("auth", __name__)

_DUMMY_HASHES: dict[int, str] = {}
_DUMMY_HASH_LOCK = threading.Lock()


def _get_dummy_hash(rounds: int) -> str:
    """Retorna hash bcrypt fictício em cache para mitigar enumeração por timing."""
    chave = max(4, min(int(rounds), 16))
    with _DUMMY_HASH_LOCK:
        if chave not in _DUMMY_HASHES:
            _DUMMY_HASHES[chave] = hash_password(
                secrets.token_urlsafe(24), rounds=chave
            )
        return _DUMMY_HASHES[chave]


@auth_bp.get("/login")
def login() -> Response | str:
    """Exibe o formulário de login."""
    if get_current_user() is not None:
        return redirect(url_for("agenda.index"))
    destino = request.args.get("next", "")
    next_url = destino if is_safe_redirect_url(destino) else ""
    return render_template("auth/login.html", next_url=next_url)


@auth_bp.post("/login")
@rate_limit(limit=10, window_seconds=60, key_prefix="auth_login")
def login_post() -> Response | str:
    """Autentica o usuário com bcrypt e renova a sessão."""
    next_raw = request.form.get("next") or request.args.get("next") or ""
    next_url = next_raw if is_safe_redirect_url(next_raw) else ""

    email_raw = request.form.get("email", "").strip().lower()
    senha = request.form.get("senha", "")

    if not email_raw or not senha:
        flash("Informe seu e-mail e sua senha.", "erro")
        return (
            render_template(
                "auth/login.html", email=email_raw, next_url=next_url
            ),
            400,
        )

    usuario = Usuario.query.filter_by(email=email_raw).first()
    rounds = int(current_app.config.get("BCRYPT_ROUNDS", 12))
    if usuario is None or not usuario.ativo:
        # Executa verificação dummy com mesmo custo computacional (anti-timing attack).
        verify_password(senha, _get_dummy_hash(rounds))
        credenciais_validas = False
    else:
        credenciais_validas = verify_password(senha, usuario.senha_hash)

    if not credenciais_validas or usuario is None:
        log_audit("login_falha", detalhes=f"email={mascarar_email(email_raw)}")
        flash("E-mail ou senha inválidos.", "erro")
        return (
            render_template(
                "auth/login.html", email=email_raw, next_url=next_url
            ),
            401,
        )

    # Previne session fixation limpando a sessão anterior antes de autenticar.
    session.clear()
    session.permanent = True
    session["user_id"] = usuario.id
    log_audit("login_sucesso", usuario_id=usuario.id)

    flash(f"Bem-vindo(a), {usuario.nome.split()[0]}!", "sucesso")
    if next_url:
        return redirect(next_url)
    if usuario.is_profissional:
        return redirect(url_for("admin.painel"))
    return redirect(url_for("agenda.index"))


@auth_bp.get("/cadastro")
def cadastro() -> Response | str:
    """Exibe o formulário de cadastro de paciente."""
    if get_current_user() is not None:
        return redirect(url_for("agenda.index"))
    return render_template("auth/cadastro.html")


@auth_bp.post("/cadastro")
@rate_limit(limit=8, window_seconds=60, key_prefix="auth_cadastro")
def cadastro_post() -> Response | str:
    """Registra um novo usuário sempre com perfil `paciente`."""
    nome_raw = request.form.get("nome", "")
    email_raw = request.form.get("email", "")
    telefone_raw = request.form.get("telefone", "")
    senha = request.form.get("senha", "")
    confirmar_senha = request.form.get("confirmar_senha", "")

    form_data = {
        "nome": nome_raw.strip(),
        "email": email_raw.strip().lower(),
        "telefone": telefone_raw.strip(),
    }

    try:
        nome = validar_nome(nome_raw)
        email = validar_email(email_raw)
        telefone = normalizar_telefone_whatsapp(telefone_raw)
        validar_senha_forte(senha)
        if senha != confirmar_senha:
            raise ValueError("As senhas digitadas não coincidem.")
    except ValueError as exc:
        flash(str(exc), "erro")
        return render_template("auth/cadastro.html", form=form_data), 400

    if Usuario.query.filter_by(email=email).first() is not None:
        flash("Já existe uma conta cadastrada com este e-mail.", "erro")
        return render_template("auth/cadastro.html", form=form_data), 409

    rounds = int(current_app.config.get("BCRYPT_ROUNDS", 12))
    # Nunca aceita tipo_usuario vindo do formulário (evita privilege escalation).
    novo_usuario = Usuario(
        nome=nome,
        email=email,
        telefone=telefone,
        senha_hash=hash_password(senha, rounds=rounds),
        tipo_usuario="paciente",
        ativo=True,
    )
    db.session.add(novo_usuario)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("Já existe uma conta cadastrada com este e-mail.", "erro")
        return render_template("auth/cadastro.html", form=form_data), 409

    session.clear()
    session.permanent = True
    session["user_id"] = novo_usuario.id
    log_audit(
        "cadastro_sucesso",
        usuario_id=novo_usuario.id,
        detalhes="Novo paciente cadastrado.",
    )
    flash("Cadastro realizado com sucesso! Escolha um horário disponível.", "sucesso")
    return redirect(url_for("agenda.index"))


@auth_bp.post("/logout")
def logout() -> Response:
    """Encerra a sessão atual de forma segura (POST + CSRF)."""
    usuario = get_current_user()
    if usuario is not None:
        log_audit("logout", usuario_id=usuario.id)
    session.clear()
    flash("Você saiu da sua conta com segurança.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.get("/perfil")
@login_required
def perfil() -> str:
    """Exibe os dados editáveis do perfil do usuário autenticado."""
    usuario = get_current_user()
    return render_template("auth/perfil.html", usuario=usuario)


@auth_bp.post("/perfil")
@login_required
def perfil_post() -> Response | str:
    """Atualiza somente nome e telefone do usuário autenticado."""
    usuario = get_current_user()
    assert usuario is not None

    nome_raw = request.form.get("nome", "")
    telefone_raw = request.form.get("telefone", "")

    try:
        nome = validar_nome(nome_raw)
        telefone = normalizar_telefone_whatsapp(telefone_raw)
    except ValueError as exc:
        flash(str(exc), "erro")
        return render_template("auth/perfil.html", usuario=usuario), 400

    usuario.nome = nome
    usuario.telefone = telefone
    db.session.commit()

    log_audit("perfil_atualizado", usuario_id=usuario.id)
    flash("Seus dados foram atualizados com sucesso.", "sucesso")
    return redirect(url_for("auth.perfil"))
