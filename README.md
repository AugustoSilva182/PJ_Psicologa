# PJ_Psicologa — Sistema de Agendamento Web para Psicóloga

Aplicação web responsiva, segura e **100% self-hosted** para agendamento online de consultas psicológicas, construída em **Python (Flask + SQLAlchemy)** com HTML5/CSS/JS locais (sem CDNs externos), bloqueio automático de feriados nacionais, notificações bilaterais (e-mail SMTP e WhatsApp), trilha de auditoria e conformidade com a **LGPD (Lei nº 13.709/2018)**.

---

## Documentação Oficial

| Documento | Descrição |
| :--- | :--- |
| [Documentacao_Sistema_Agendamento_Psicologa.pdf](docs/Documentacao_Sistema_Agendamento_Psicologa.pdf) | Documentação técnica completa em PDF (arquitetura, diagramas ER/fluxos, segurança, instalação e roadmap). |
| [docs/SECOPS_DEVOPS_POLICY.md](docs/SECOPS_DEVOPS_POLICY.md) | Política operacional SecOps/DevOps, rotação de segredos, backups criptografados, monitoramento e resposta a incidentes. |
| [SECURITY.md](SECURITY.md) | Política de segurança, controles AppSec implementados, conformidade LGPD e divulgação responsável de vulnerabilidades. |
| [projeto_sistema_agendamento_psicologa.md](projeto_sistema_agendamento_psicologa.md) | Especificação funcional original de referência. |

---

## Funcionalidades Atendidas

- **Autenticação e Perfil (`/login`, `/cadastro`, `/logout`, `/perfil`):**
  - Cadastro de pacientes com nome completo, e-mail único, telefone/WhatsApp validado com máscara `(XX) 9XXXX-XXXX` (compatível com E.164 `+55DD9XXXXXXXX`) e política de senha forte com hash **bcrypt**.
  - Mitigação anti-enumeração por timing no login (verificação bcrypt dummy em tempo equivalente).
  - Logout exclusivo via `POST` protegido por CSRF e atualização segura de nome/WhatsApp em `/perfil`.
- **Agenda Responsiva (`/`, `/agenda`, `/agendar`, `/agendamentos/<id>/cancelar`):**
  - Visualização **semanal** e **diária** com apenas 2 consultas SQL por período (sem N+1).
  - Diferenciação visual clara entre horários disponíveis, ocupados, encerrados e bloqueados (sem expor dados de outros pacientes).
  - Bloqueio automático de **feriados nacionais brasileiros** (biblioteca `holidays` com cálculo nativo offline e `lru_cache`) e folgas manuais — datas bloqueadas aparecem como **100% ocupadas**.
  - Proteção atômica contra *double-booking* via índice único parcial (`uq_agendamentos_slot_confirmado`) para `status = 'confirmado'`.
- **Notificações Bilaterais (`app/services/notifications.py`):**
  - Disparo paralelo via `ThreadPoolExecutor` (síncrono por padrão ou assíncrono com `NOTIFICATIONS_ASYNC=true`) **somente após** o `commit` no banco.
  - Envio de e-mail via **SMTP (STARTTLS/SSL)** ou modo `mock` e WhatsApp via **Twilio**, **Evolution API** ou modo `mock`.
  - O campo opcional `observacoes` **não é enviado** por e-mail nem WhatsApp (minimização LGPD).
- **Painel da Profissional (`/painel`, `/painel/bloqueios`, `/painel/bloqueios/<id>/remover`):**
  - Acesso restrito por RBAC (`@profissional_required`).
  - Indicadores operacionais, listagem de consultas confirmadas com nome e WhatsApp do paciente, cancelamento administrativo, gestão de bloqueios/folgas, próximos feriados nacionais e últimos 30 eventos de `audit_logs`.
- **Observabilidade (`/health`):**
  - Health check leve (`SELECT 1`) retornando `200 OK` ou `503` sem expor segredos ou stack traces.

---

## Arquitetura Técnica

- **Backend:** Python 3.11+, Flask 3, Flask-SQLAlchemy, SQLAlchemy 2, bcrypt, python-dotenv, requests, holidays, Gunicorn.
- **Banco de Dados:** SQLite com `PRAGMA foreign_keys=ON`, `PRAGMA busy_timeout=5000`, `PRAGMA journal_mode=WAL` e `PRAGMA synchronous=NORMAL` (padrão local em `instance/agendamento.db`) ou PostgreSQL (produção via `DATABASE_URL`).
- **Frontend:** Templates Jinja2 com autoescape, HTML5 semântico, CSS e JavaScript **100% self-hosted** (`app/static/`), compatíveis com **CSP estrito** (`script-src 'self'; style-src 'self'`), zero scripts/estilos/handlers inline.
- **Segurança em camadas:** `app/security.py` centraliza bcrypt, CSRF global via `before_request`, rate limiting thread-safe (sliding window), RBAC, validação contra open redirect, cabeçalhos HTTP defensivos e auditoria sanitizada com mascaramento de e-mail/telefone.

---

## Estrutura de Diretórios

```text
PJ_Psicologa/
|-- .github/
|   `-- workflows/
|       `-- ci-secops.yml              # Pipeline CI: compileall, security_check e testes
|-- app/
|   |-- __init__.py                    # Application factory, SQLite WAL/pragmas e error handlers
|   |-- config.py                      # Configurações dev/test/prod carregadas via ambiente/.env
|   |-- models.py                      # ORM: Usuario, Agendamento, Bloqueio, AuditLog + índices
|   |-- security.py                    # bcrypt, CSRF, RateLimiter, RBAC, headers CSP e auditoria
|   |-- routes/
|   |   |-- __init__.py
|   |   |-- health.py                  # GET /health
|   |   |-- auth.py                    # /login, /cadastro, /logout, /perfil
|   |   |-- agenda.py                  # /, /agenda, /agendar, /agendamentos/<id>/cancelar
|   |   `-- admin.py                   # /painel, /painel/bloqueios, /painel/bloqueios/<id>/remover
|   |-- services/
|   |   |-- __init__.py
|   |   |-- holidays_br.py             # Feriados nacionais BR (holidays + fallback nativo + lru_cache)
|   |   |-- validators.py              # Sanitização, nome, e-mail, WhatsApp BR e senha forte
|   |   |-- schedule.py                # Regras de slots, bloqueios, reserva atômica e cancelamento
|   |   `-- notifications.py           # Disparo bilateral SMTP/Twilio/Evolution/mock (timeout 10s)
|   |-- templates/
|   |   |-- base.html
|   |   |-- auth/                      # login.html, cadastro.html, perfil.html
|   |   |-- agenda/                    # index.html
|   |   |-- admin/                     # painel.html
|   |   `-- errors/                    # error.html
|   `-- static/
|       |-- css/styles.css             # Estilos self-hosted responsivos
|       `-- js/app.js                  # Máscara WhatsApp, modal acessível, confirmações e flashes
|-- docs/
|   |-- Documentacao_Sistema_Agendamento_Psicologa.pdf
|   `-- SECOPS_DEVOPS_POLICY.md
|-- scripts/
|   |-- init_db.py                     # Inicializa tabelas e provisiona conta profissional opcional
|   |-- security_check.py              # Scanner SecOps estático (stdlib, 7 verificações)
|   |-- pre-commit-hook.sh             # Hook Git local contra vazamento de segredos/bancos
|   `-- generate_docs_pdf.py           # Gerador da documentação técnica em PDF (ReportLab)
|-- .dockerignore
|-- .env.example                       # Modelo de variáveis de ambiente (sem segredos)
|-- .gitattributes
|-- .gitignore
|-- Dockerfile                         # python:3.11-slim, appuser (UID 10001), gunicorn, HEALTHCHECK
|-- docker-compose.yml                 # read_only, cap_drop ALL, no-new-privileges, tmpfs, volume
|-- projeto_sistema_agendamento_psicologa.md
|-- requirements.txt                   # Dependências de produção
|-- requirements-dev.txt               # Dependências extras para geração/validação do PDF
|-- run.py                             # Ponto de entrada WSGI e servidor local
`-- SECURITY.md
```

---

## Guia de Instalação e Execução

### Pré-requisitos

- **Python 3.11+** (ou **Docker** + **Docker Compose** para execução conteinerizada).
- Para usar **PostgreSQL** em produção, instale também um driver compatível (ex.: `pip install psycopg2-binary`) e configure `DATABASE_URL` com TLS (`?sslmode=require`).

### 1. Windows PowerShell (5.1+)

> No PowerShell 5.1, encadeie comandos com `;` (nunca `&&`).

```powershell
# 1. Criar e ativar ambiente virtual
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Instalar dependências
python -m pip install --upgrade pip; pip install -r requirements.txt

# 3. Criar .env a partir do modelo (NUNCA versione o arquivo .env)
Copy-Item .env.example .env

# 4. Gerar SECRET_KEY forte (64 hex chars / 32 bytes) e colar em SECRET_KEY no .env
python -c "import secrets; print(secrets.token_hex(32))"

# 5. Inicializar o banco de dados (SQLite padrão em instance/agendamento.db)
python scripts/init_db.py

# 5b. (Opcional) Provisionar ou atualizar a conta da profissional
$env:ADMIN_EMAIL="dra.helena@exemplo.com"
$env:ADMIN_PASSWORD="TroquePorUmaSenhaForte!2026"
$env:ADMIN_NOME="Dra. Helena Martins"
$env:ADMIN_WHATSAPP="(11) 99999-0000"
python scripts/init_db.py
Remove-Item Env:ADMIN_PASSWORD

# 6. Executar localmente (acessível em http://127.0.0.1:5000)
python run.py
```

### 2. Linux / macOS

```bash
# 1. Criar e ativar ambiente virtual
python3 -m venv .venv
source .venv/bin/activate

# 2. Instalar dependências
python -m pip install --upgrade pip && pip install -r requirements.txt

# 3. Criar .env a partir do modelo (restrito ao usuário atual)
cp .env.example .env
chmod 600 .env

# 4. Gerar SECRET_KEY forte e preencher no .env
python -c "import secrets; print(secrets.token_hex(32))"

# 5. Inicializar o banco de dados
python scripts/init_db.py

# 5b. (Opcional) Provisionar ou atualizar a conta da profissional
ADMIN_EMAIL="dra.helena@exemplo.com" \
ADMIN_PASSWORD="TroquePorUmaSenhaForte!2026" \
ADMIN_NOME="Dra. Helena Martins" \
ADMIN_WHATSAPP="(11) 99999-0000" \
python scripts/init_db.py

# 6. Executar localmente (acessível em http://127.0.0.1:5000)
python run.py
```

> **Atenção:** nenhuma senha padrão fica gravada no código ou em `scripts/init_db.py`. A conta da profissional só é criada/atualizada quando `ADMIN_EMAIL` e `ADMIN_PASSWORD` (forte) são fornecidas no momento da execução. Em desenvolvimento, se `EMAIL_MODE=mock` e `WHATSAPP_PROVIDER=mock`, as notificações são registradas de forma mascarada no log sem chamadas externas.

### 3. Execução via Docker Compose (Produção Endurecida)

1. Garanta que o arquivo `.env` exista localmente com `FLASK_ENV=production` e uma `SECRET_KEY` forte (≥ 32 caracteres aleatórios).
2. Suba o serviço e inicialize o banco:

```bash
docker compose build
docker compose up -d
docker compose exec web python scripts/init_db.py
docker compose ps
docker compose logs -f web
```

Para provisionar a conta da profissional via container sem manter `ADMIN_PASSWORD` no `.env`:

```bash
docker compose exec \
  -e ADMIN_EMAIL="dra.helena@exemplo.com" \
  -e ADMIN_PASSWORD="TroquePorUmaSenhaForte!2026" \
  web python scripts/init_db.py
```

Notas operacionais do container:
- Executa como usuário não-root `appuser` (`UID 10001`, `GID 10001`), com `read_only: true`, `cap_drop: [ALL]`, `no-new-privileges:true` e `tmpfs` em `/tmp` (`noexec,nosuid,nodev,size=64m`).
- O volume nomeado `agendamento_data` é montado em `/app/instance` preservando a posse `10001:10001` para SQLite em modo WAL. Se utilizar *bind mount* do host em Linux, ajuste permissões com `chown -R 10001:10001 ./instance`.
- A porta `5000` é publicada apenas em `127.0.0.1:5000:5000` para ficar atrás de proxy reverso com HTTPS (Nginx/Caddy/Traefik).

---

## Testes, Qualidade e Scanner SecOps

Execute os comandos abaixo antes de cada commit ou deploy (os mesmos passos rodam automaticamente em `.github/workflows/ci-secops.yml`):

```bash
# Verificação de sintaxe Python (byte-compile)
python -m compileall -q app run.py scripts tests

# Scanner SecOps estático (7 verificações: .env, .gitignore, segredos, padrões inseguros, CSRF, CSP, Dockerfile)
python scripts/security_check.py

# Suíte de testes automatizados (unittest)
python -m unittest discover -s tests -v
```

> **Nota:** no PowerShell, caso `tests/` ainda não esteja presente no repositório local, execute `python -m compileall -q app run.py scripts`.

Para regerar a documentação em PDF após alterações técnicas:

```bash
pip install -r requirements-dev.txt
python scripts/generate_docs_pdf.py
```

---

## Controles SecOps / DevOps e Conformidade LGPD

- **Autenticação e Sessão:** `bcrypt` (custo mínimo 12 em produção), política de senha forte, mitigação anti-timing no login, cookies `HttpOnly`, `SameSite=Lax`, `Secure` (obrigatório em produção), `session.clear()` no login/logout e expiração de 8 horas.
- **Autorização e Integridade:** CSRF global com `hmac.compare_digest` em métodos mutáveis (`POST`/`PUT`/`PATCH`/`DELETE`), RBAC em `/painel*`, verificação de ownership no cancelamento, validação anti-*open redirect* (`is_safe_redirect_url`) e índice único parcial contra *double-booking*.
- **Hardening HTTP e CSP:** `Content-Security-Policy` estrito (`default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, `Cross-Origin-Opener-Policy: same-origin`, `Cross-Origin-Resource-Policy: same-origin`, `HSTS` em HTTPS/produção e `Cache-Control: no-store` + `Pragma: no-cache` + `Expires: 0` em rotas dinâmicas.
- **Rate Limiting e Erros:** janela deslizante thread-safe em `/login`, `/cadastro` e `/agendar`; páginas genéricas para `400`, `403`, `404`, `405`, `413`, `429` e `500` sem vazamento de stack trace.
- **Minimização LGPD e Auditoria:** sem prontuário clínico; `observacoes` não sai em e-mail/WhatsApp; e-mails e telefones mascarados em logs; sanitização CRLF e ocultação automática de segredos em `audit_logs`.
- **Container & CI:** imagem `python:3.11-slim` com `appuser` não-root, `gunicorn` com `--worker-tmp-dir /tmp`, `HEALTHCHECK` em `/health`, `read_only: true`, `cap_drop: [ALL]`, `no-new-privileges:true` e workflow GitHub Actions (`CI SecOps`).

Consulte [SECURITY.md](SECURITY.md) e [docs/SECOPS_DEVOPS_POLICY.md](docs/SECOPS_DEVOPS_POLICY.md) para detalhes completos, rotação de segredos e checklist de produção.

---

## Instalação do Hook Local de Pré-Commit

Para bloquear localmente commits acidentais com `.env`, bancos (`*.db`), chaves privadas ou segredos hardcoded:

### Linux / macOS / Git Bash (Windows)

```bash
cp scripts/pre-commit-hook.sh .git/hooks/pre-commit
chmod +x .git/hooks/pre-commit
```

### Windows PowerShell (para uso com Git)

```powershell
Copy-Item scripts/pre-commit-hook.sh .git/hooks/pre-commit
```

*(O Git for Windows executa hooks shell automaticamente via Git Bash.)*
