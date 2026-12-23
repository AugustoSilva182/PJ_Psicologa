# Política de SecOps e DevOps — PJ_Psicologa

Normas operacionais de segurança da informação, governança de dados sensíveis (LGPD), gestão de segredos, rotinas de operação, deploy endurecido e resposta a incidentes do sistema **PJ_Psicologa**.

---

## 1. Classificação de Dados (LGPD — Art. 5º, II e Art. 11)

| Classe | Exemplos no sistema | Nível | Requisitos de proteção |
| :--- | :--- | :--- | :--- |
| **Segredos e Credenciais** | `SECRET_KEY`, `DATABASE_URL`, `EMAIL_PASS`, `TWILIO_AUTH_TOKEN`, `EVOLUTION_API_KEY`, `ADMIN_PASSWORD` | Crítico | Nunca versionar; apenas `.env` local ou cofre gerenciado; rotação periódica |
| **Dados Pessoais Sensíveis (Saúde)** | Vínculo paciente ↔ consulta psicológica, campo `observacoes` | Alto | TLS em trânsito, disco/backup criptografado, RBAC estrito, nunca trafegar `observacoes` por e-mail/WhatsApp/logs |
| **Dados Pessoais Cadastrais** | Nome, e-mail, telefone/WhatsApp, `ip_origem` em `audit_logs` | Médio | Minimização em logs (mascaramento), acesso autenticado, retenção controlada |
| **Dados Públicos / Operacionais** | Feriados nacionais, grade padrão de horários, status de `/health` | Baixo | Disponibilidade e integridade |

---

## 2. Gestão e Rotação de Segredos (`.env`)

1. O arquivo `.env` **nunca** deve ser versionado, enviado por e-mail ou compartilhado em mensageiros. Apenas `.env.example` (sem segredos) permanece no repositório.
2. Proteções ativas no repositório:
   - `.gitignore` bloqueia `.env`, `.env.*` (exceto `.env.example`), `instance/`, `*.db`, `*.key`, `*.pem`, `*.crt`, `secrets/`.
   - `scripts/pre-commit-hook.sh` impede commits contendo arquivos proibidos ou padrões de chaves/senhas.
   - `scripts/security_check.py` executa auditoria estática local e no CI (`.github/workflows/ci-secops.yml`).
3. Geração de `SECRET_KEY`:
   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```
4. **Calendário de rotação recomendada:**
   - `SECRET_KEY`: a cada **180 dias** ou imediatamente após suspeita de exposição (rotacionar invalida sessões ativas).
   - `EMAIL_PASS` (senha de app SMTP): a cada **180 dias**.
   - `TWILIO_AUTH_TOKEN` / `EVOLUTION_API_KEY`: a cada **90 dias** ou na saída de qualquer colaborador/fornecedor.
   - `ADMIN_PASSWORD`: a cada **90 dias** (mínimo 12+ caracteres recomendados, com MFA no provedor de e-mail associado).
5. **Provisionamento inicial:** após executar `scripts/init_db.py`, remova `ADMIN_PASSWORD` do ambiente de runtime se não for mais necessária.

---

## 3. Rotinas Operacionais de Segurança

### Diária
- Verificar disponibilidade do endpoint `/health` (`status: ok`, `database: ok`).
- Conferir no painel administrativo (`/painel`) eventos anômalos em `audit_logs`: picos de `login_falha`, `rate_limit_excedido`, `csrf_invalido`, `acesso_negado_admin` ou `cancelamento_negado`.
- Confirmar execução bem-sucedida do backup automatizado do banco de dados.

### Semanal
- Revisar falhas de envio de notificações (SMTP/WhatsApp) nos logs do servidor.
- Conferir alertas do GitHub Actions (`CI SecOps`) em todas as branches ativas.
- Verificar espaço em disco e integridade do volume persistente (`/app/instance`).

### Mensal
- Auditar dependências Python quanto a vulnerabilidades conhecidas (`pip-audit` ou equivalente) e atualizar pacotes com segurança.
- Executar teste de restauração do backup em ambiente isolado (nunca sobre produção).
- Revisar usuários ativos com `tipo_usuario = 'profissional'` e remover contas desativadas/desnecessárias.
- Avaliar retenção e descarte seguro de logs antigos e registros de auditoria conforme política interna/LGPD.

---

## 4. Backup Criptografado do Banco de Dados

### SQLite (ambientes pequenos)
Use o comando `.backup` nativo do SQLite (consistente com modo WAL, evitando cópia corrompida de arquivos `-wal`/`-shm`) e criptografe imediatamente o artefato antes de enviá-lo para armazenamento externo:

```bash
# 1. Snapshot consistente
sqlite3 /app/instance/agendamento.db ".backup '/tmp/agendamento_$(date +%Y%m%d).db'"

# 2. Compactação + criptografia simétrica AES-256 (ex.: age ou gpg)
gpg --symmetric --cipher-algo AES256 --output "/backups/agendamento_$(date +%Y%m%d).db.gpg" "/tmp/agendamento_$(date +%Y%m%d).db"

# 3. Remoção imediata do snapshot em texto claro
rm -f "/tmp/agendamento_$(date +%Y%m%d).db"
```

### PostgreSQL (produção recomendada)
```bash
pg_dump --format=custom --no-owner "$DATABASE_URL" | gpg --symmetric --cipher-algo AES256 --output "/backups/pj_psicologa_$(date +%Y%m%d).dump.gpg"
```

### Política de retenção (regra 3-2-1)
- **3 cópias** dos dados (produção + backup local + backup externo/off-site em região separada).
- Retenção mínima operacional: **30 dias diários + 12 meses mensais** (avaliar exigências legais/CFP).
- A senha/chave de decriptação dos backups deve ser armazenada em cofre separado do destino dos arquivos.

---

## 5. Monitoramento de `AuditLog`

Eventos registrados na tabela `audit_logs` e respectivos sinais de alerta:

| Evento | Limiar de investigação | Ação sugerida |
| :--- | :--- | :--- |
| `login_falha` | > 10 tentativas em 5 min (mesmo IP) | Verificar força bruta; considerar bloqueio temporário no proxy/WAF |
| `rate_limit_excedido` | Recorrente pelo mesmo IP | Auditar tráfego e ajustar regras no Nginx/Cloudflare |
| `csrf_invalido` | Repetitivo em `/login`, `/agendar` ou `/painel*` | Checar sessão expirada vs. tentativa de CSRF |
| `acesso_negado_admin` | Qualquer ocorrência por paciente | Investigar possível tentativa de escalação de privilégio |
| `cancelamento_negado` | Qualquer ocorrência | Investigar possível tentativa de IDOR |

> **Nota de arquitetura:** o limitador de taxa interno (`RateLimiter`) é em memória por worker. Em produção com múltiplos workers Gunicorn, configure também rate limiting na borda (Nginx `limit_req` / Cloudflare / WAF) ou backend compartilhado (Redis).

---

## 6. Checklist de Deploy em Produção (Docker + HTTPS)

- [ ] `FLASK_ENV=production` e `FLASK_DEBUG=false`.
- [ ] `SECRET_KEY` única com ≥ 64 caracteres hexadecimais (gerada via `secrets.token_hex(32)`).
- [ ] `.env` presente apenas no host de produção com permissão restrita (`chmod 600 .env`) e fora do Git.
- [ ] Proxy reverso (Nginx/Caddy/Traefik) encerrando **TLS 1.2/1.3** válido, redirecionando HTTP → HTTPS e sobrescrevendo `X-Forwarded-For` com o IP real (`TRUST_PROXY_HEADERS=true`).
- [ ] `SESSION_COOKIE_SECURE=true` (forçado automaticamente por `ProductionConfig`); avaliar uso de `SESSION_COOKIE_NAME=__Host-pj_psicologa_session`.
- [ ] Banco de dados persistente (`agendamento_data` volume ou PostgreSQL com `?sslmode=require`) e backup criptografado ativo.
- [ ] `EVOLUTION_API_URL` utilizando `https://` (nunca `http://` em produção).
- [ ] `EMAIL_USE_TLS=true` (porta 587) **ou** `EMAIL_USE_SSL=true` (porta 465), nunca ambos.
- [ ] Container rodando como usuário não-root (`appuser`), `read_only: true`, `cap_drop: [ALL]` e `no-new-privileges:true`.
- [ ] Porta `5000` exposta apenas em `127.0.0.1` (acesso externo exclusivamente via proxy reverso HTTPS).
- [ ] `python scripts/security_check.py` e suíte de testes passando com exit code `0`.

---

## 7. Plano de Resposta a Incidentes

1. **Detecção e Triagem (0–1h):** confirmar a natureza do incidente (ex.: vazamento de `.env`, acesso indevido ao painel, comprometimento de backup ou API externa) e classificar severidade (Baixa / Média / Alta / Crítica).
2. **Contenção (1–2h):**
   - Revogar e rotacionar imediatamente `SECRET_KEY`, senhas SMTP, tokens Twilio/Evolution e `ADMIN_PASSWORD`.
   - Bloquear IPs maliciosos no firewall/proxy reverso.
   - Se necessário, interromper o serviço (`docker compose down`) preservando logs e estado do banco para análise forense.
3. **Erradicação e Recuperação:**
   - Corrigir a causa raiz (código, configuração ou dependência), executar `scripts/security_check.py` e testes.
   - Se houve exposição no Git, reescrever histórico (ex.: `git filter-repo`) e considerar todos os segredos expostos como comprometidos.
   - Restaurar serviço com novas credenciais e monitorar `audit_logs` continuamente por 72h.
4. **Comunicação e LGPD (Art. 48):**
   - Em caso de incidente de segurança envolvendo dados pessoais com risco ou dano relevante aos titulares, avaliar e realizar comunicação à **ANPD** e aos titulares afetados em prazo razoável (conforme diretriz vigente da ANPD, referência de até 3 dias úteis).
5. **Pós-incidente:** registrar relatório de lições aprendidas e atualizar controles preventivos, testes e políticas.
