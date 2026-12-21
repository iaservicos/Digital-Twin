# 01 — Informações do Projeto e Escopo

> Seção 1 de 10 (`padroes-arquitetura`). Revisado em `2026-12-18` contra o código atual (`c1f19cd`).

## 1.1 Identificação

| Item | Valor |
|---|---|
| **Sistema** | **Digital Twin** (cadastrado e autorizado no InovaTrack) |
| **Módulo em lançamento** | **Brilha+** (gamificação, acompanhamento de KPIs e desempenho técnico) |
| **Área dona** | **Serviços** — sigla oficial **`ser`** (Operações de Campo / ATP) |
| **Centro de Custo** | `1145300` *(confirmado)* |
| **Slug técnico (repo / namespace / `APP_NAME`)** | **`ser-digitaltwin`** (topologia **mono**: 2 componentes, `app` e `api`) |
| **Acesso em PRD** | **B — Internet pública** (técnicos em campo via PWA fora da VPN; exige WAF Cloudflare + análise de risco SI) |
| **Acesso em QA / DEV** | **A — Somente rede interna / VPN corporativa** (`DevSeg 6.1.v`, `Perímetro 6.3.1-5`) |
| **Plataforma alvo** | Kubernetes corporativo (`kube-*`, `INGRESS_CLASS=nginx`) + PostgreSQL corporativo (Primeiro Deploy) |
| **Data Lake** | Databricks (`datalake_prod.indicadores_servicos`) — **acesso e autorização já obtidos** |

## 1.2 Classificação de Complexidade: **Tier 2 🟠** (Geral, não-IA)

| # | Pergunta | Resposta | Justificativa |
|---|---|---|---|
| 1 | Várias partes conversando pela rede? | **Sim** | Frontend PWA, API backend unificada, PostgreSQL e Databricks SQL Warehouse. |
| 2 | Parada de 1h em horário comercial é crítica? | **Não** | Ferramenta de consulta e apuração mensal; tolera indisponibilidade breve. |
| 3 | Depende de 3+ sistemas internos? | **Não** | Apenas 1 sistema interno integrado (**Databricks**). Planilhas entram via upload. |
| 4 | Volume > 1.000 usuários/dia ou clientes externos? | **Não** *(limítrofe)* | Até ~300 colaboradores internos (técnicos, supervisores, gerentes e moderadores). |
| 5 | Dados sensíveis de clientes? | **Não** | Clientes dos chamados são **PJ** (sem CPF/e-mail/telefone de cliente). Há dados pessoais de **colaboradores** (tratados em LGPD, seção `07`). |

**Resultado:** **1 resposta "Sim" → Tier 2 🟠** (exige **2 diagramas consolidados** + documentação essencial nas 10 seções).

## 1.3 Componentes e Tecnologias FORA do Escopo

Declarado explicitamente para delimitar a aprovação:

* **IA / LLM / RAG / Agentes autônomos:** o sistema **não usa IA** (não se aplicam Langfuse, OpenLIT, OPA sidecar, MLOps nem `eval`).
* **Pipelines internos do Data Lake (Bronze/Silver/Gold):** responsabilidade da Governança de Dados; o Digital Twin atua apenas como **consumidor** do esquema `indicadores_servicos`.
* **Integrações ERP/SAP/CRM/Zeev:** não existem no código (eventuais menções a "SAP"/"ERP" são nomes de colunas vindas do Databricks/planilhas).
* **Aplicativo mobile nativo (iOS/Android):** entrega mobile via **PWA** (React/Vite).
* **Power BI / Metabase:** fora do escopo da aplicação *(usuário só-leitura no PostgreSQL **solicitado** no formulário de Primeiro Deploy para consumo pelo Power BI)*.
* **Ambientes provisórios Vercel / Render / Supabase:** apenas histórico de desenvolvimento/testes (Exceção `E01`), fora da arquitetura alvo Positivo.

## 1.4 Dentro do Escopo

* **Interface Web / PWA (`app`):** Dashboard do Técnico, Ranking, Supervisão, Visão Gerencial, Gestão de Acessos/Usuários, Configurações/Campanhas, Central de Ajuda/Onboarding, Alertas e Perfil.
* **API Unificada (`api`):** negócio, autenticação (alvo: SSO Entra ID), RBAC, ingestão Databricks (`DataIngest` incorporado na Etapa 2), upload de planilhas operacionais (`.xlsx`), motor de pontuação/regras, exportações `.xlsx` e auditoria de sessões.
* **Banco PostgreSQL corporativo (schema `public`)** + migrations versionadas.
* **Observabilidade (OpenTelemetry)**, **CI/CD GitLab com SAST**, **Cloudflare WAF** (PRD) e **DR/Backup**.

## 1.5 Partes Interessadas e Perfis de Acesso

| Perfil no sistema (`role`) | Responsabilidade / Visão |
|---|---|
| `PADRAO` (Técnico de campo) | Consulta próprios indicadores, ranking (própria linha), chamados, ajuda e perfil. |
| `SUPERVISOR` / `ADMINISTRADOR` | Acompanha e gerencia técnicos das **bases ATP sob sua responsabilidade**; ranking completo. |
| `GERENTE` | Acessa Dashboard de Supervisão com **visão global de todas as operações** e Gestão de Usuários (**somente leitura**). |
| `MODERADOR` / `SUPER_ADMIN` | Administra campanhas, regras, técnicos, bases, sincronização Databricks, uploads `.xlsx`, auditoria de sessões e chamados sem técnico. |
| **Responsáveis** | Dono do produto (Serviços): **Marcio da Silva Eduardo** (`marcioe@positivo.com.br`) · Responsável técnico: **Marcio da Silva Eduardo** (`marcioe@positivo.com.br`) · Tech Lead revisor de MR (`DevSeg 6.10.2.1`): **Marcio da Silva Eduardo** (`marcioe@positivo.com.br`) *(atenção: autor não pode aprovar o próprio MR — prever 2º revisor/par no GitLab)* · Gestor aprovador Zeev: **Mikaela Nogueira** (`mikaelan@positivo.com.br`). |
