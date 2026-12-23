"""Endpoint de verificação de saúde da aplicação (health check)."""

from __future__ import annotations

from datetime import datetime, timezone

from flask import Blueprint, Response, jsonify
from sqlalchemy import text

from app.models import db

health_bp = Blueprint("health", __name__)


@health_bp.get("/health")
def health_check() -> tuple[Response, int]:
    """Verifica disponibilidade do banco sem expor detalhes internos."""
    timestamp = datetime.now(timezone.utc).isoformat()
    try:
        db.session.execute(text("SELECT 1"))
        return (
            jsonify(
                {
                    "status": "ok",
                    "database": "ok",
                    "timestamp": timestamp,
                }
            ),
            200,
        )
    except Exception:
        return (
            jsonify(
                {
                    "status": "degraded",
                    "database": "error",
                    "timestamp": timestamp,
                }
            ),
            503,
        )
