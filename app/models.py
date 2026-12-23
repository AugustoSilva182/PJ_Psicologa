"""Modelos ORM SQLAlchemy do sistema de agendamento clínico."""

from __future__ import annotations

from datetime import date, datetime, timezone

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

db = SQLAlchemy()


def utc_now_naive() -> datetime:
    """Retorna timestamp UTC atual sem tzinfo para consistência com SQLite/PostgreSQL."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Usuario(db.Model):
    """Representa um paciente ou a profissional (psicóloga)."""

    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nome: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(
        String(180), unique=True, index=True, nullable=False
    )
    telefone: Mapped[str] = mapped_column(String(20), nullable=False)
    senha_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    tipo_usuario: Mapped[str] = mapped_column(
        String(20), nullable=False, default="paciente"
    )
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utc_now_naive
    )

    agendamentos: Mapped[list[Agendamento]] = relationship(
        "Agendamento",
        back_populates="paciente",
        lazy="select",
    )

    @property
    def is_profissional(self) -> bool:
        """Indica se o usuário possui perfil de profissional/administradora."""
        return self.tipo_usuario == "profissional"

    def __repr__(self) -> str:
        return f"<Usuario id={self.id} email={self.email!r} tipo={self.tipo_usuario!r}>"


class Agendamento(db.Model):
    """Representa uma consulta agendada por um paciente."""

    __tablename__ = "agendamentos"
    __table_args__ = (
        Index("ix_agendamentos_data_status", "data_hora", "status"),
        Index("ix_agendamentos_usuario_data", "usuario_id", "data_hora"),
        # Índice único parcial impede double booking do mesmo horário quando confirmado.
        Index(
            "uq_agendamentos_slot_confirmado",
            "data_hora",
            unique=True,
            sqlite_where=text("status = 'confirmado'"),
            postgresql_where=text("status = 'confirmado'"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("usuarios.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    data_hora: Mapped[datetime] = mapped_column(
        DateTime, index=True, nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(20), index=True, nullable=False, default="confirmado"
    )
    observacoes: Mapped[str | None] = mapped_column(String(300), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utc_now_naive
    )

    paciente: Mapped[Usuario] = relationship(
        "Usuario",
        back_populates="agendamentos",
    )

    def __repr__(self) -> str:
        return (
            f"<Agendamento id={self.id} usuario_id={self.usuario_id} "
            f"data_hora={self.data_hora.isoformat()} status={self.status!r}>"
        )


class Bloqueio(db.Model):
    """Representa uma data específica bloqueada pela profissional (folga ou recesso)."""

    __tablename__ = "bloqueios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    data: Mapped[date] = mapped_column(Date, unique=True, index=True, nullable=False)
    motivo: Mapped[str] = mapped_column(String(150), nullable=False)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utc_now_naive
    )

    def __repr__(self) -> str:
        return f"<Bloqueio id={self.id} data={self.data.isoformat()} motivo={self.motivo!r}>"


class AuditLog(db.Model):
    """Registro de auditoria de ações sensíveis sem armazenar credenciais."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    evento: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    usuario_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    ip_origem: Mapped[str] = mapped_column(String(45), nullable=False)
    detalhes: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    criado_em: Mapped[datetime] = mapped_column(
        DateTime, index=True, nullable=False, default=utc_now_naive
    )

    def __repr__(self) -> str:
        return f"<AuditLog id={self.id} evento={self.evento!r} usuario_id={self.usuario_id}>"
