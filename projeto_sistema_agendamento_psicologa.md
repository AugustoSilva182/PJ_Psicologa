# Sistema de Agendamento Web para Psicóloga

Documentação consolidada de requisitos, arquitetura e diretrizes técnicas para o desenvolvimento de uma aplicação web de agendamento de consultas em Python, com foco em usabilidade, segurança e notificações automáticas.

---

## 1. Visão Geral do Projeto
* **Objetivo:** Desenvolver uma aplicação web amigável, limpa e responsiva para que pacientes possam consultar horários disponíveis e agendar sessões com a psicóloga.
* **Público-alvo:** Pacientes (de diversas idades) e a profissional de saúde.
* **Linguagem Principal:** Python.

---

## 2. Requisitos Funcionais

### 2.1. Autenticação e Cadastro de Usuários
* Sistema seguro de login e senha para acesso à agenda.
* **Campos obrigatórios no cadastro:** Nome completo, e-mail, senha (armazenada com hash criptográfico) e **Número de Telefone/WhatsApp** (com máscara de formatação, ex: `(XX) 9XXXX-XXXX`).

### 2.2. Visualização de Agenda
* Interface intuitiva (estilo calendário ou lista diária) acessível após o login.
* Exibição clara dos dias da semana, diferenciando horários **disponíveis** e **ocupados**.

### 2.3. Regra de Feriados e Folgas
* Bloqueio automático de feriados nacionais (e datas específicas configuradas pela profissional).
* Datas bloqueadas devem aparecer como **100% ocupadas** para impedir agendamentos e garantir os dias de folga.

### 2.4. Notificações Automáticas Bilaterais
Assim que um agendamento for confirmado e salvo no banco de dados, o sistema deve disparar duas ações simultâneas:
* **Para o Cliente (Paciente):**
  * **E-mail e WhatsApp** confirmando a data, o horário e o nome da profissional.
* **Para a Profissional (Psicóloga):**
  * **E-mail e WhatsApp** notificando o novo agendamento, contendo o nome do paciente, a data, o horário e o número de telefone dele para contato.

---

## 3. Requisitos Técnicos e Arquitetura Sugerida

* **Backend / Frontend Web:**
  * *Opção Rápida (MVP/Protótipo):* **Streamlit** (interface moderna em Python puro).
  * *Opção Customizável (Produção):* **Flask** ou **FastAPI** combinado com HTML/Tailwind CSS.
* **Banco de Dados:**
  * **SQLite** (para início rápido/testes) ou **PostgreSQL** (para produção), utilizando **SQLAlchemy** como ORM.
* **Segurança:**
  * Criptografia de senhas (ex: `bcrypt` ou `passlib`) em conformidade com boas práticas e LGPD.
  * Uso de **variáveis de ambiente** (`.env`) para proteger credenciais de e-mail, chaves de API e conexão com o banco.

---

## 4. Modelagem do Banco de Dados

Estrutura base sugerida para as tabelas:

### Tabela `Usuarios`
| Campo | Tipo | Descrição |
| :--- | :--- | :--- |
| `id` | Integer (PK) | Identificador único do usuário |
| `nome` | String | Nome completo |
| `email` | String (Unique) | E-mail para login e notificações |
| `telefone` | String | Número de WhatsApp formatado |
| `senha_hash` | String | Senha criptografada |
| `tipo_usuario` | String | `'paciente'` ou `'profissional'` |

### Tabela `Agendamentos`
| Campo | Tipo | Descrição |
| :--- | :--- | :--- |
| `id` | Integer (PK) | Identificador único do agendamento |
| `usuario_id` | Integer (FK) | Referência ao paciente (`Usuarios.id`) |
| `data_hora` | DateTime | Data e horário da sessão |
| `status` | String | `'confirmado'`, `'cancelado'`, etc. |
| `criado_em` | DateTime | Data/hora do registro |

### Tabela `Bloqueios`
| Campo | Tipo | Descrição |
| :--- | :--- | :--- |
| `id` | Integer (PK) | Identificador único do bloqueio |
| `data` | Date | Data bloqueada (ex: feriado ou folga) |
| `motivo` | String | Descrição (ex: "Natal", "Folga") |

---

## 5. Integrações de Notificação

### 5.1. Envio de E-mail
* Utilizar bibliotecas nativas do Python (`smtplib` e `email.mime`) ou serviços dedicados como **SendGrid** / **Mailgun**.
* Credenciais SMTP devem ser carregadas via variáveis de ambiente (`EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USER`, `EMAIL_PASS`).

### 5.2. Envio de WhatsApp
* **Para Produção:** Integração via API oficial do WhatsApp Business utilizando **Twilio** ou **Evolution API**.
* **Para Testes/MVP:** Bibliotecas de automação ou sandboxes de API.

---

## 6. Roadmap de Implementação

1. **Configuração do Ambiente:** Criar ambiente virtual (`venv`), instalar dependências e configurar o arquivo `.env`.
2. **Banco de Dados:** Criar os modelos (`Usuarios` já com o campo `telefone`, `Agendamentos`, `Bloqueios`) e script de inicialização.
3. **Autenticação:** Implementar telas/rotas de cadastro (com máscara de telefone) e login seguro.
4. **Lógica de Agenda e Feriados:** Desenvolver a listagem de horários cruzando `Agendamentos` e `Bloqueios` (pode-se usar a biblioteca `holidays` do Python para feriados nacionais do Brasil).
5. **Módulo de Notificações:** Criar funções isoladas `enviar_email()` e `enviar_whatsapp()`.
6. **Integração Final:** Chamar o disparo das notificações bilaterais imediatamente após a confirmação de um agendamento bem-sucedido no banco de dados.
7. **Testes e Interface:** Validar a experiência do usuário em dispositivos móveis e desktops.