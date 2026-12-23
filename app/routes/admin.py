"""Rotas administrativas do painel da profissional (psicóloga)."""

from __future__ import annotations

from datetime import date

from flask import Blueprint, Response, abort, flash, redirect, render_template, request, url_for
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from app.models import Agendamento, AuditLog, Bloqueio, Usuario, db
from app.security import get_current_user, log_audit, profissional_required
from app.services.holidays_br import listar_proximos_feriados
from app.services.schedule import agora_local
from app.services.validators import sanitizar_texto

admin_bp = Blueprint("admin", __name__, url_prefix="/painel")


@admin_bp.get("")
@admin_bp.get("/")
@profissional_required
def painel() -> str:
    """Exibe agendamentos, contatos WhatsApp, bloqueios, feriados e auditoria."""
    agora = agora_local()
    hoje = date.today()

    # Consulta única com joinedload para evitar N+1 ao exibir nome e WhatsApp do paciente.
    agendamentos_futuros = (
        Agendamento.query.options(joinedload(Agendamento.paciente))
        .filter(
            Agendamento.status == "confirmado",
            Agendamento.data_hora >= agora,
        )
        .order_by(Agendamento.data_hora.asc())
        .all()
    )

    agendamentos_recentes = (
        Agendamento.query.options(joinedload(Agendamento.paciente))
        .filter(Agendamento.status == "cancelado")
        .order_by(Agendamento.criado_em.desc())
        .limit(10)
        .all()
    )

    bloqueios = (
        Bloqueio.query.filter(Bloqueio.data >= hoje)
        .order_by(Bloqueio.data.asc())
        .all()
    )

    proximos_feriados = listar_proximos_feriados(a_partir_de=hoje, limite=8)
    logs_auditoria = (
        AuditLog.query.order_by(AuditLog.criado_em.desc()).limit(30).all()
    )

    total_pacientes = Usuario.query.filter_by(tipo_usuario="paciente").count()
    agendamentos_hoje = sum(
        1 for ag in agendamentos_futuros if ag.data_hora.date() == hoje
    )

    metricas = {
        "proximos_confirmados": len(agendamentos_futuros),
        "hoje": agendamentos_hoje,
        "bloqueios_ativos": len(bloqueios),
        "total_pacientes": total_pacientes,
    }

    return render_template(
        "admin/painel.html",
        agendamentos_futuros=agendamentos_futuros,
        agendamentos_recentes=agendamentos_recentes,
        bloqueios=bloqueios,
        proximos_feriados=proximos_feriados,
        logs_auditoria=logs_auditoria,
        metricas=metricas,
        data_hoje=hoje.isoformat(),
    )


@admin_bp.post("/bloqueios")
@profissional_required
def adicionar_bloqueio() -> Response:
    """Cadastra uma data específica como folga ou bloqueio integral."""
    usuario = get_current_user()
    assert usuario is not None

    data_raw = request.form.get("data", "").strip()
    motivo = sanitizar_texto(request.form.get("motivo", ""), max_len=150)

    try:
        data_bloqueio = date.fromisoformat(data_raw)
    except ValueError:
        flash("Informe uma data válida para o bloqueio.", "erro")
        return redirect(url_for("admin.painel"))

    if len(motivo) < 2:
        flash("Informe o motivo do bloqueio (ex.: Folga, Congresso, Recesso).", "erro")
        return redirect(url_for("admin.painel"))

    bloqueio = Bloqueio(data=data_bloqueio, motivo=motivo)
    db.session.add(bloqueio)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash(
            f"A data {data_bloqueio.strftime('%d/%m/%Y')} já está bloqueada.",
            "erro",
        )
        return redirect(url_for("admin.painel"))

    log_audit(
        "bloqueio_criado",
        usuario_id=usuario.id,
        detalhes=f"data={data_bloqueio.isoformat()} motivo={motivo}",
    )
    flash(
        f"Data {data_bloqueio.strftime('%d/%m/%Y')} bloqueada com sucesso ({motivo}).",
        "sucesso",
    )
    return redirect(url_for("admin.painel"))


@admin_bp.post("/bloqueios/<int:bloqueio_id>/remover")
@profissional_required
def remover_bloqueio(bloqueio_id: int) -> Response:
    """Remove um bloqueio manual previamente cadastrado."""
    usuario = get_current_user()
    assert usuario is not None

    bloqueio = db.session.get(Bloqueio, bloqueio_id)
    if bloqueio is None:
        abort(404, description="Bloqueio não encontrado.")

    data_fmt = bloqueio.data.strftime("%d/%m/%Y")
    motivo = bloqueio.motivo
    db.session.delete(bloqueio)
    db.session.commit()

    log_audit(
        "bloqueio_removido",
        usuario_id=usuario.id,
        detalhes=f"data={bloqueio.data.isoformat()} motivo={motivo}",
    )
    flash(f"Bloqueio de {data_fmt} removido.", "info")
    return redirect(url_for("admin.painel"))
