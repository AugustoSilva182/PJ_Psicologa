"""Rotas da agenda do paciente e operações de agendamento/cancelamento."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from flask import (
    Blueprint,
    Response,
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from app.models import Agendamento
from app.security import get_current_user, login_required, rate_limit
from app.services.schedule import (
    AgendamentoErro,
    agora_local,
    cancelar_agendamento,
    criar_agendamento,
    obter_agenda_dia,
    obter_agenda_semana,
)

agenda_bp = Blueprint("agenda", __name__)


def _parse_data_param(valor: str | None) -> date:
    """Converte parâmetro de data YYYY-MM-DD com fallback seguro para hoje."""
    if not valor:
        return date.today()
    try:
        return date.fromisoformat(valor.strip())
    except ValueError:
        return date.today()


@agenda_bp.get("/")
def home() -> Response:
    """Redireciona para a agenda (autenticado) ou login."""
    if get_current_user() is not None:
        return redirect(url_for("agenda.index"))
    return redirect(url_for("auth.login"))


@agenda_bp.get("/agenda")
@login_required
def index() -> str:
    """Exibe a agenda semanal ou diária e os próximos agendamentos do usuário."""
    usuario = get_current_user()
    assert usuario is not None

    visao = request.args.get("visao", "semana").strip().lower()
    if visao not in {"semana", "dia"}:
        visao = "semana"

    data_ref = _parse_data_param(request.args.get("data"))

    if visao == "dia":
        dias = [obter_agenda_dia(data_ref)]
        data_anterior = (data_ref - timedelta(days=1)).isoformat()
        data_proxima = (data_ref + timedelta(days=1)).isoformat()
        titulo_periodo = data_ref.strftime("%d/%m/%Y")
    else:
        segunda = data_ref - timedelta(days=data_ref.weekday())
        domingo = segunda + timedelta(days=6)
        dias = obter_agenda_semana(segunda)
        data_anterior = (segunda - timedelta(days=7)).isoformat()
        data_proxima = (segunda + timedelta(days=7)).isoformat()
        titulo_periodo = (
            f"{segunda.strftime('%d/%m/%Y')} a {domingo.strftime('%d/%m/%Y')}"
        )

    meus_agendamentos = (
        Agendamento.query.filter(
            Agendamento.usuario_id == usuario.id,
            Agendamento.data_hora >= agora_local(),
        )
        .order_by(Agendamento.data_hora.asc())
        .all()
    )

    return render_template(
        "agenda/index.html",
        visao=visao,
        data_ref=data_ref.isoformat(),
        data_hoje=date.today().isoformat(),
        data_anterior=data_anterior,
        data_proxima=data_proxima,
        titulo_periodo=titulo_periodo,
        dias=dias,
        meus_agendamentos=meus_agendamentos,
    )


@agenda_bp.post("/agendar")
@login_required
@rate_limit(limit=20, window_seconds=60, key_prefix="agenda_agendar")
def agendar() -> Response:
    """Confirma um novo agendamento e dispara notificações bilaterais."""
    usuario = get_current_user()
    assert usuario is not None

    data_hora_raw = request.form.get("data_hora", "").strip()
    observacoes = request.form.get("observacoes", "")
    visao = request.form.get("visao", "semana").strip().lower()
    if visao not in {"semana", "dia"}:
        visao = "semana"
    data_retorno = request.form.get("data_retorno", "").strip()

    try:
        dt_agendamento = datetime.strptime(data_hora_raw, "%Y-%m-%dT%H:%M")
    except ValueError:
        flash("Data ou horário inválidos. Selecione um horário pela agenda.", "erro")
        return redirect(
            url_for("agenda.index", data=data_retorno or None, visao=visao)
        )

    try:
        novo, relatorio = criar_agendamento(
            usuario=usuario,
            data_hora=dt_agendamento,
            observacoes=observacoes,
        )
        data_fmt = novo.data_hora.strftime("%d/%m/%Y às %H:%M")
        if relatorio.get("modo") == "async":
            msg = (
                f"Consulta confirmada para {data_fmt}! "
                "As confirmações por e-mail e WhatsApp estão sendo enviadas."
            )
        else:
            ok_total = all(
                isinstance(item, dict) and item.get("ok")
                for item in relatorio.values()
            )
            if ok_total:
                msg = (
                    f"Consulta confirmada para {data_fmt}! "
                    "Notificações enviadas por e-mail e WhatsApp."
                )
            else:
                msg = (
                    f"Consulta confirmada para {data_fmt}! "
                    "Alguns canais de notificação estão pendentes de configuração."
                )
        flash(msg, "sucesso")
    except AgendamentoErro as exc:
        flash(str(exc), "erro")

    return redirect(
        url_for(
            "agenda.index",
            data=data_retorno or dt_agendamento.date().isoformat(),
            visao=visao,
        )
    )


@agenda_bp.post("/agendamentos/<int:agendamento_id>/cancelar")
@login_required
def cancelar(agendamento_id: int) -> Response:
    """Cancela um agendamento existente respeitando ownership/RBAC."""
    usuario = get_current_user()
    assert usuario is not None

    origem = request.form.get("origem", "agenda")

    try:
        agendamento = cancelar_agendamento(agendamento_id, usuario)
        flash(
            f"Agendamento de {agendamento.data_hora.strftime('%d/%m/%Y às %H:%M')} cancelado.",
            "info",
        )
    except LookupError:
        abort(404, description="Agendamento não encontrado.")
    except PermissionError:
        abort(403, description="Você não tem permissão para cancelar este agendamento.")
    except AgendamentoErro as exc:
        flash(str(exc), "erro")

    if origem == "painel" and usuario.is_profissional:
        return redirect(url_for("admin.painel"))
    return redirect(url_for("agenda.index"))
