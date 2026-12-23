#!/bin/sh
# =============================================================================
# PJ_Psicologa — Git Pre-Commit Hook (Proteção de Segredos e Dados Sensíveis)
# =============================================================================
# Instalação:
#   cp scripts/pre-commit-hook.sh .git/hooks/pre-commit
#   chmod +x .git/hooks/pre-commit
# (No Windows com Git Bash, o mesmo comando funciona no terminal do Git.)
# =============================================================================

set -eu

STAGED_FILES="$(git diff --cached --name-only --diff-filter=ACM)"
if [ -z "$STAGED_FILES" ]; then
    exit 0
fi

BLOCKED=0

# 1. Bloqueio por nome/extensão de arquivo proibido (.env, bancos, chaves)
for file in $STAGED_FILES; do
    base="$(basename "$file")"
    case "$base" in
        .env.example)
            ;;
        .env|.env.*)
            echo "[SECOPS BLOQUEADO] Arquivo de ambiente proibido no commit: $file" >&2
            BLOCKED=1
            ;;
        *.db|*.sqlite|*.sqlite3|*.db-wal|*.db-shm|*.pem|*.key|*.crt|*.p12|*.pfx)
            echo "[SECOPS BLOQUEADO] Arquivo sensível (banco/chave/certificado): $file" >&2
            BLOCKED=1
            ;;
    esac
    case "$file" in
        instance/*|secrets/*|.secrets/*)
            echo "[SECOPS BLOQUEADO] Diretório protegido no commit: $file" >&2
            BLOCKED=1
            ;;
    esac
done

# 2. Varredura de conteúdo staged por padrões comuns de segredos e chaves
SECRET_REGEX='(-----BEGIN (RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35}|ghp_[A-Za-z0-9]{36}|gho_[A-Za-z0-9]{36}|sk-[A-Za-z0-9]{20,}|xox[baprs]-[0-9A-Za-z-]{10,}|AC[0-9a-fA-F]{32}|(SECRET_KEY|EMAIL_PASS|TWILIO_AUTH_TOKEN|EVOLUTION_API_KEY|ADMIN_PASSWORD|API_KEY|AWS_SECRET_ACCESS_KEY)[[:space:]]*=[[:space:]]*["'\'']?[^[:space:]"'\''#]{8,})'

for file in $STAGED_FILES; do
    case "$file" in
        .env.example|scripts/pre-commit-hook.sh|scripts/security_check.py|*.pdf)
            continue
            ;;
    esac
    if git show ":$file" 2>/dev/null | grep -Eq "$SECRET_REGEX"; then
        echo "[SECOPS BLOQUEADO] Possível segredo/chave detectado em: $file" >&2
        BLOCKED=1
    fi
done

if [ "$BLOCKED" -ne 0 ]; then
    echo "" >&2
    echo "Commit abortado pelo hook SecOps do PJ_Psicologa." >&2
    echo "Remova os arquivos/segredos sensíveis com 'git reset HEAD <arquivo>' e tente novamente." >&2
    exit 1
fi

exit 0
