"""Serviço de regras de negócio da agenda clínica, feriados, bloqueios e reservas."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any, Mapping

from flask import current_app
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from app.models import Agendamento, Bloqueio, Usuario, db
from app.security import log_audit
from app.services.holidays_br import verificar_feriado_br
from app.services.notifications import (
    extrair_config_notificacao,
    notificar_agendamento_bilateral,
)
from app.services.validators import sanitizar_texto

DIAS_SEMANA_PT = (
    "Segunda-feira",
    "Terça-feira",
    "Quarta-feira",
    "Quinta-feira",
    "Sexta-feira",
    "Sábado",
    "Domingo",
)

DIAS_SEMANA_CURTO_PT = ("Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom")


class AgendamentoErro(ValueError):
    """Erro de validação de regra de negócio ao criar/gerenciar agendamento."""


def _obter_config(config: Mapping[str, Any] | None = None) -> Mapping[str, Any]:
    return config if config is not None else current_app.config


def agora_local() -> datetime:
    """Retorna data/hora local atual sem tzinfo para comparação com slots."""
    return datetime.now()


def gerar_horarios_do_dia(config: Mapping[str, Any] | None = None) -> list[time]:
    """Gera a lista ordenada de horários de atendimento para um dia padrão."""
    cfg = _obter_config(config)
    inicio_h = int(cfg.get("WORK_START_HOUR", 8))
    fim_h = int(cfg.get("WORK_END_HOUR", 18))
    duracao_min = int(cfg.get("SLOT_DURATION_MINUTES", 60))

    base = datetime(2000, 1, 1, inicio_h, 0)
    limite = datetime(2000, 1, 1, fim_h, 0)
    passo = timedelta(minutes=duracao_min)

    horarios: list[time] = []
    atual = base
    while atual + passo <= limite:
        horarios.append(atual.time())
        atual += passo
    return horarios


def _montar_dia_agenda(
    data_ref: date,
    horarios: list[time],
    work_days: tuple[int, ...],
    agendamentos_por_dt: dict[datetime, Agendamento],
    bloqueios_por_data: dict[date, str],
    referencia_agora: datetime,
) -> dict[str, Any]:
    """Constrói a estrutura de exibição de um único dia sem consultas extras ao banco."""
    feriado = verificar_feriado_br(data_ref)
    bloqueio_manual = bloqueios_por_data.get(data_ref)
    dia_util = data_ref.weekday() in work_days

    bloqueado = False
    motivo_bloqueio: str | None = None
    tipo_bloqueio: str | None = None

    if feriado:
        bloqueado = True
        motivo_bloqueio = f"Feriado: {feriado}"
        tipo_bloqueio = "feriado"
    elif bloqueio_manual:
        bloqueado = True
        motivo_bloqueio = f"Folga/Bloqueio: {bloqueio_manual}"
        tipo_bloqueio = "bloqueio"
    elif not dia_util:
        bloqueado = True
        motivo_bloqueio = "Sem atendimento"
        tipo_bloqueio = "fim_de_semana"

    slots: list[dict[str, Any]] = []
    ocupados = 0
    disponiveis = 0

    for horario in horarios:
        dt_slot = datetime.combine(data_ref, horario)
        passado = dt_slot <= referencia_agora
        agendamento = agendamentos_por_dt.get(dt_slot)

        if bloqueado:
            # Regra obrigatória: feriados/folgas aparecem 100% ocupados.
            status = "ocupado"
            motivo = motivo_bloqueio
            disponivel = False
            ocupados += 1
        elif agendamento is not None:
            status = "ocupado"
            motivo = "Horário reservado"
            disponivel = False
            ocupados += 1
        elif passado:
            status = "encerrado"
            motivo = "Horário encerrado"
            disponivel = False
            ocupados += 1
        else:
            status = "disponivel"
            motivo = "Disponível"
            disponivel = True
            disponiveis += 1

        slots.append(
            {
                "data_hora": dt_slot,
                "data_iso": dt_slot.strftime("%Y-%m-%d"),
                "hora_str": horario.strftime("%H:%M"),
                "data_hora_iso": dt_slot.strftime("%Y-%m-%dT%H:%M"),
                "data_fmt": data_ref.strftime("%d/%m/%Y"),
                "status": status,
                "disponivel": disponivel,
                "motivo": motivo,
                "passado": passado,
                "agendamento_id": agendamento.id if agendamento else None,
                "agendamento_usuario_id": (
                    agendamento.usuario_id if agendamento else None
                ),
            }
        )

    total = len(horarios)
    if bloqueado:
        ocupacao_percentual = 100
    elif total == 0:
        ocupacao_percentual = 100
    else:
        ocupacao_percentual = round((ocupados / total) * 100)

    return {
        "data": data_ref,
        "data_iso": data_ref.isoformat(),
        "data_fmt": data_ref.strftime("%d/%m"),
        "data_completa_fmt": data_ref.strftime("%d/%m/%Y"),
        "dia_semana": DIAS_SEMANA_PT[data_ref.weekday()],
        "dia_semana_curto": DIAS_SEMANA_CURTO_PT[data_ref.weekday()],
        "is_hoje": data_ref == referencia_agora.date(),
        "bloqueado": bloqueado,
        "motivo_bloqueio": motivo_bloqueio,
        "tipo_bloqueio": tipo_bloqueio,
        "ocupacao_percentual": ocupacao_percentual,
        "total_slots": total,
        "slots_ocupados": ocupados,
        "slots_disponiveis": disponiveis,
        "slots": slots,
    }


def _carregar_periodo(
    data_inicio: date, data_fim: date
) -> tuple[dict[datetime, Agendamento], dict[date, str]]:
    """Carrega agendamentos confirmados e bloqueios do intervalo em duas queries únicas."""
    inicio_dt = datetime.combine(data_inicio, time.min)
    fim_dt = datetime.combine(data_fim, time.max)

    agendamentos = (
        Agendamento.query.filter(
            Agendamento.data_hora.between(inicio_dt, fim_dt),
            Agendamento.status == "confirmado",
        ).all()
    )
    agendamentos_por_dt = {ag.data_hora: ag for ag in agendamentos}

    bloqueios = (
        Bloqueio.query.filter(Bloqueio.data.between(data_inicio, data_fim)).all()
    )
    bloqueios_por_data = {bl.data: bl.motivo for bl in bloqueios}

    return agendamentos_por_dt, bloqueios_por_data


def obter_agenda_dia(
    data_ref: date, config: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    """Retorna a disponibilidade detalhada de um único dia."""
    cfg = _obter_config(config)
    horarios = gerar_horarios_do_dia(cfg)
    work_days = tuple(cfg.get("WORK_DAYS", (0, 1, 2, 3, 4)))
    agendamentos_por_dt, bloqueios_por_data = _carregar_periodo(data_ref, data_ref)
    return _montar_dia_agenda(
        data_ref=data_ref,
        horarios=horarios,
        work_days=work_days,
        agendamentos_por_dt=agendamentos_por_dt,
        bloqueios_por_data=bloqueios_por_data,
        referencia_agora=agora_local(),
    )


def obter_agenda_semana(
    data_inicio: date, config: Mapping[str, Any] | None = None
) -> list[dict[str, Any]]:
    """Retorna a agenda de 7 dias (segunda a domingo) com apenas 2 consultas SQL."""
    cfg = _obter_config(config)
    segunda = data_inicio - timedelta(days=data_inicio.weekday())
    domingo = segunda + timedelta(days=6)

    horarios = gerar_horarios_do_dia(cfg)
    work_days = tuple(cfg.get("WORK_DAYS", (0, 1, 2, 3, 4)))
    agendamentos_por_dt, bloqueios_por_data = _carregar_periodo(segunda, domingo)
    referencia = agora_local()

    return [
        _montar_dia_agenda(
            data_ref=segunda + timedelta(days=offset),
            horarios=horarios,
            work_days=work_days,
            agendamentos_por_dt=agendamentos_por_dt,
            bloqueios_por_data=bloqueios_por_data,
            referencia_agora=referencia,
        )
        for offset in range(7)
    ]


def criar_agendamento(
    usuario: Usuario,
    data_hora: datetime,
    observacoes: str = "",
    config: Mapping[str, Any] | None = None,
) -> tuple[Agendamento, dict[str, Any]]:
    """Valida todas as regras de agenda, persiste e dispara notificações bilaterais."""
    cfg = _obter_config(config)
    data_hora_limpa = data_hora.replace(second=0, microsecond=0)
    data_ref = data_hora_limpa.date()
    horario_ref = data_hora_limpa.time()

    if data_hora_limpa <= agora_local():
        raise AgendamentoErro("Escolha uma data e horário futuros para o agendamento.")

    work_days = tuple(cfg.get("WORK_DAYS", (0, 1, 2, 3, 4)))
    if data_ref.weekday() not in work_days:
        raise AgendamentoErro("Não há atendimento neste dia da semana.")

    horarios_validos = set(gerar_horarios_do_dia(cfg))
    if horario_ref not in horarios_validos:
        raise AgendamentoErro("O horário selecionado não faz parte da grade de atendimento.")

    feriado = verificar_feriado_br(data_ref)
    if feriado:
        raise AgendamentoErro(
            f"A data {data_ref.strftime('%d/%m/%Y')} está bloqueada ({feriado})."
        )

    bloqueio = Bloqueio.query.filter_by(data=data_ref).first()
    if bloqueio:
        raise AgendamentoErro(
            f"A data {data_ref.strftime('%d/%m/%Y')} está indisponível ({bloqueio.motivo})."
        )

    existente = Agendamento.query.filter_by(
        data_hora=data_hora_limpa, status="confirmado"
    ).first()
    if existente:
        raise AgendamentoErro("Este horário acabou de ser reservado. Escolha outro.")

    obs_limpa = sanitizar_texto(observacoes, max_len=300) or None

    novo = Agendamento(
        usuario_id=usuario.id,
        data_hora=data_hora_limpa,
        status="confirmado",
        observacoes=obs_limpa,
    )
    db.session.add(novo)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise AgendamentoErro("Este horário acabou de ser reservado. Escolha outro.")

    log_audit(
        "agendamento_criado",
        usuario_id=usuario.id,
        detalhes=f"id={novo.id} data_hora={data_hora_limpa.isoformat()}",
    )

    # Disparo bilateral SOMENTE após persistência confirmada no banco.
    snapshot = extrair_config_notificacao(cfg)
    relatorio = notificar_agendamento_bilateral(novo, usuario, config_snapshot=snapshot)
    return novo, relatorio


def cancelar_agendamento(agendamento_id: int, usuario_atual: Usuario) -> Agendamento:
    """Cancela um agendamento respeitando ownership (dono ou profissional)."""
    agendamento = (
        Agendamento.query.options(joinedload(Agendamento.paciente))
        .filter_by(id=agendamento_id)
        .first()
    )
    if agendamento is None:
        raise LookupError("Agendamento não encontrado.")

    if (
        agendamento.usuario_id != usuario_atual.id
        and not usuario_atual.is_profissional
    ):
        log_audit(
            "cancelamento_negado",
            usuario_id=usuario_atual.id,
            detalhes=f"Tentativa de cancelar agendamento id={agendamento_id} de terceiro.",
        )
        raise PermissionError("Você não tem permissão para cancelar este agendamento.")

    if agendamento.status == "cancelado":
        raise AgendamentoErro("Este agendamento já está cancelado.")

    agendamento.status = "cancelado"
    db.session.commit()

    log_audit(
        "agendamento_cancelado",
        usuario_id=usuario_atual.id,
        detalhes=f"id={agendamento.id} data_hora={agendamento.data_hora.isoformat()}",
    )
    return agendamento
