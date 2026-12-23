# =============================================================================
# PJ_Psicologa — Dockerfile endurecido (produção)
# =============================================================================
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    TMPDIR=/tmp \
    FLASK_ENV=production

# Cria grupo e usuário não-root dedicados
RUN groupadd --gid 10001 appgroup \
    && useradd --uid 10001 --gid appgroup --home-dir /app --shell /usr/sbin/nologin appuser

WORKDIR /app

# Instala apenas dependências de produção
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Copia código da aplicação e script de inicialização do banco
COPY --chown=appuser:appgroup run.py ./
COPY --chown=appuser:appgroup app/ ./app/
COPY --chown=appuser:appgroup scripts/init_db.py ./scripts/init_db.py

# Prepara diretório persistente para SQLite (quando não usar PostgreSQL)
RUN mkdir -p /app/instance && chown -R appuser:appgroup /app/instance && chmod 700 /app/instance

USER appuser

EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request, sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:5000/health', timeout=4).status == 200 else 1)"

CMD ["gunicorn", \
     "--bind", "0.0.0.0:5000", \
     "--workers", "2", \
     "--threads", "4", \
     "--worker-class", "gthread", \
     "--worker-tmp-dir", "/tmp", \
     "--timeout", "30", \
     "--graceful-timeout", "15", \
     "--keep-alive", "5", \
     "--max-requests", "1000", \
     "--max-requests-jitter", "100", \
     "--access-logfile", "-", \
     "--error-logfile", "-", \
     "run:app"]
