# Política de Segurança — PJ_Psicologa

Este documento descreve a postura de segurança, os controles técnicos implementados, os princípios de conformidade com a **LGPD (Lei nº 13.709/2018)** e o canal de divulgação responsável de vulnerabilidades do sistema **PJ_Psicologa**.

---

## 1. Divulgação Responsável de Vulnerabilidades

Caso identifique uma falha de segurança, exposição indevida de dados ou risco à privacidade:

1. **Não** abra uma issue pública nem divulgue detalhes técnicos antes da correção.
2. Envie um relato confidencial ao responsável técnico / Encarregado de Dados (DPO) do consultório (e-mail configurado em `PSICOLOGA_EMAIL` ou canal institucional designado).
3. Inclua no relato:
   - Descrição objetiva do problema e impacto potencial;
   - Passos mínimos para reprodução (utilizando exclusivamente dados fictícios);
   - Versão/commit afetado, se disponível.
4. Compromisso de resposta:
   - Confirmação de recebimento: até **24 horas úteis**;
   - Avaliação inicial e classificação de severidade: até **48 horas úteis**;
   - Plano de mitigação/correção: prioridade imediata para falhas Críticas/Altas (dados de saúde).

---

## 2. Arquitetura e Controles de Segurança Implementados

| Domínio | Controle Implementado | Referência |
| :--- | :--- | :--- |
| **Autenticação** | Senhas armazenadas com **bcrypt** (custo mínimo 12 em produção) e política de senha forte | OWASP A07 / A02 |
| **Anti-enumeração** | Verificação bcrypt dummy em tempo equivalente para usuário inexistente/inativo no login | OWASP A07 |
| **Sessões** | Cookies `HttpOnly`, `SameSite=Lax`, `Secure` (obrigatório em produção), `session.clear()` no login/logout e expiração de 8h | OWASP A07 |
| **CSRF** | Token criptográfico por sessão validado globalmente via `before_request` com `hmac.compare_digest` em `POST`/`PUT`/`PATCH`/`DELETE` | OWASP A01 / A05 |
| **RBAC e IDOR** | `/painel*` protegido por `@profissional_required`; cancelamento restrito ao dono ou profissional; `/cadastro` ignora `tipo_usuario` do POST | OWASP A01 |
| **Open Redirect** | Destino `next` validado por `is_safe_redirect_url()` (bloqueia esquemas, hosts externos, `//`, `\` e caracteres de controle) | OWASP A01 |
| **XSS / CSP** | Autoescape Jinja2 sem `|safe` nem `Markup()`, sem JS/CSS/handlers inline; CSP estrito `default-src 'self'; object-src 'none'; frame-ancestors 'none'` | OWASP A03 / A05 |
| **SQL Injection** | Queries 100% parametrizadas via SQLAlchemy ORM; ausência de concatenação SQL | OWASP A03 |
| **Concorrência / Integridade** | Índice único parcial `uq_agendamentos_slot_confirmado` + `PRAGMA foreign_keys=ON` e tratamento de `IntegrityError` | OWASP A04 |
| **Rate Limiting** | Janela deslizante thread-safe em `/login`, `/cadastro` e `/agendar` | OWASP A07 / A04 |
| **Cabeçalhos HTTP** | `CSP`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `COOP`, `CORP`, `HSTS` (prod/HTTPS) e `Cache-Control: no-store` | OWASP A05 |
| **Segredos e Ambiente** | Carregamento via `.env`/variáveis de ambiente; `ProductionConfig` bloqueia `SECRET_KEY` fraca/curta; `run.py` impede `debug=True` em produção | OWASP A02 / A05 |
| **Integrações Externas** | Timeout obrigatório de 10s em SMTP e HTTP (Twilio/Evolution); sanitização CRLF em cabeçalhos de e-mail; validação de formato de `SID`/`instance`/URL | OWASP A10 |
| **Tratamento de Erros** | Páginas genéricas para `400`, `403`, `404`, `405`, `413`, `429` e `500` sem exposição de stack trace | OWASP A05 |
| **Trilha de Auditoria** | Tabela `audit_logs` com sanitização de CRLF, mascaramento de e-mail/telefone e ocultação de credenciais | OWASP A09 |

---

## 3. Privacidade e Conformidade LGPD (Dados Sensíveis de Saúde)

Como o sistema processa agendamentos vinculados a atendimento psicológico, os dados tratados são considerados **dados pessoais sensíveis referentes à saúde** (**Art. 5º, II e Art. 11 da LGPD**).

### Princípios adotados
- **Finalidade e minimização:** apenas nome, e-mail, telefone/WhatsApp, horário agendado e observações opcionais são coletados. Não há prontuário clínico no módulo de agendamento.
- **Não exposição em canais externos:** e-mails e mensagens de WhatsApp **não incluem** o campo de observações da consulta.
- **Mascaramento em logs:** e-mails e telefones são mascarados em logs de aplicação e auditoria (`m***@dominio.com`, `***-4321`).
- **Acesso restrito:** somente o próprio paciente e a profissional autenticada acessam seus respectivos agendamentos.

### Direitos dos titulares (Art. 18 da LGPD)
Os pacientes podem solicitar, mediante confirmação de identidade junto ao consultório:
1. Confirmação da existência de tratamento e acesso aos dados;
2. Correção de dados incompletos ou desatualizados (nome e WhatsApp diretamente em `/perfil`);
3. Anonimização, bloqueio ou eliminação de dados desnecessários ou excessivos;
4. Portabilidade dos dados cadastrais e histórico de agendamentos;
5. Revogação de consentimento, observadas as obrigações legais e éticas de guarda (CFP).

---

## 4. Verificação Automatizada

Antes de cada commit ou deploy, execute o scanner SecOps automatizado:

```bash
python scripts/security_check.py
```

Para instalar o hook de pré-commit localmente:

```bash
cp scripts/pre-commit-hook.sh .git/hooks/pre-commit
chmod +x .git/hooks/pre-commit
```

Consulte [docs/SECOPS_DEVOPS_POLICY.md](docs/SECOPS_DEVOPS_POLICY.md) para normas operacionais completas, rotação de segredos, backup criptografado e resposta a incidentes.
