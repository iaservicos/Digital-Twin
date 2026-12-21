# Adequação à TI Positivo — Digital Twin (Brilha+)

**Iniciativa (InovaTrack):** Digital Twin (módulo em lançamento: **Brilha+**) — *já cadastrada e autorizada*
**Área dona:** Serviços (sigla oficial: `ser`) · **Centro de Custo:** `1145300` *(confirmado)*
**Owner / Resp. Técnico:** Marcio da Silva Eduardo (`marcioe@positivo.com.br`) · **Aprovadora Zeev:** Mikaela Nogueira (`mikaelan@positivo.com.br`)
**Nome técnico alvo (repo / namespace / `APP_NAME`):** `ser-digitaltwin` (topologia *mono*: `app` + `api`, módulo Brilha+ em `/brilha-mais/`)
**Acesso alvo em PRD:** **B — Internet pública** *(QA permanece exclusivamente interno/VPN)*
**Tier classificado:** **Tier 2 🟠 (Geral, não-IA)**
**Data de revisão:** `2026-12-21` (atualizado após conclusão das Etapas 2 e 3; regras `positivo-skills-ti` v`1.41.1`)
**Status atual:** Branch `feat/etapa-3-k8s-gitlab-ci` (originada de `qa` / `feat-backend-python-vercel`; produção atual no Vercel/Render permanece intocada)

---

## Etapa 1 — Classificação de Tier e Gate da Esteira

### Gate InovaTrack (Escopo × Stack)

* **Escopo:** Compartilhado · **Stack:** Web/API próprio (React + Python/FastAPI + PostgreSQL + Databricks).
* **Precisa da esteira?** **Sim.** Submissão obrigatória no **Zeev** (Arquitetura + SI), **Esteira de SI** (`projetos.si@positivo.com.br`) e provisionamento via **Cervello** (`PRIMEIRO DEPLOY QA` → `PRIMEIRO DEPLOY PRD`).

### Resumo do projeto

O **Digital Twin** (primeiro módulo: **Brilha+**) é uma aplicação web/PWA interna e de campo da área de **Serviços** para apuração de desempenho, ranking, gestão de metas e acompanhamento de SLA/reincidência/peças/perdas de cerca de **300 colaboradores** (técnicos de campo, supervisores, gerentes e moderadores). O sistema consome dados já autorizados do Data Lake corporativo (**Databricks**, `datalake_prod.indicadores_servicos`), recebe uploads operacionais (`.xlsx`) pela moderação e persiste os indicadores em **PostgreSQL**. Não utiliza IA/LLM, RAG ou agentes autônomos.

### Respostas às perguntas-guia (Geral, não-IA)

| Pergunta | Resposta | Justificativa (conferida no código) |
|---|---|---|
| 1. Arquitetura distribuída / várias partes pela rede? | **Sim** | Frontend React/PWA, API FastAPI (alvo: backend unificado integrando `DataIngest`), PostgreSQL e Databricks SQL Warehouse. |
| 2. Parada de 1h em horário comercial é crítica (SLA ≥ 99,9%)? | **Não** | Ferramenta de consulta de indicadores e apuração mensal; indisponibilidade breve é tolerável. |
| 3. Depende de 3+ sistemas internos Positivo? | **Não** | Único sistema interno integrado: **Databricks** (Data Lake). Demais insumos entram via upload de planilhas. |
| 4. Volume crítico (> 1.000 usuários/dia ou clientes externos)? | **Não** *(limítrofe)* | Até ~300 usuários internos (técnicos, supervisores, gerentes e moderadores). |
| 5. Dados sensíveis de clientes em larga escala? | **Não** | Clientes/detentores de chamados são **PJ** (sem CPF/e-mail/telefone de cliente). Porém armazena **dados pessoais de colaboradores** (`tb_colaborador`, `tb_sessao_acesso.ip_address`) — cobertos por LGPD (`protecao-dados-positivo`). |

* **Projetos de IA:** **Não aplicável** (zero chamadas a LLM, RAG, embeddings ou agentes).

### Tier escolhido e diagramas obrigatórios

> **Tier:** **Tier 2 🟠 (Geral, não-IA)** — 1 resposta "Sim" (mesmo que a pergunta 4 fosse contada como "Sim", seriam 2 → ainda Tier 2).
> **Obrigatório:** **2 diagramas consolidados** (notação C4, fonte + renderizado `.svg`/`.png` em `docs/diagramas/`) + **documentação técnica de 10 seções** em `docs/arquitetura/`.

- [x] `01-arquitetura-consolidada-digitaltwin.puml` (C4 híbrido: contexto + contêineres — fonte + `.svg`/`.png` renderizados)
- [x] `02-fluxos-criticos-digitaltwin.puml` (Fluxos críticos, falhas e SLAs — fonte + `.svg`/`.png` renderizados)

---

## Etapa 2 — Gap Analysis Real (10 Dimensões)

Legenda: `✅` conforme · `⚠️` parcial · `❌` gap / não conforme · `N/A` não aplicável (justificado).
*Conferido contra o código pós-Etapas 2 e 3 (`frontend_react/`, `backend/`, `database/`, `k8s/`, `.gitlab-ci.yml`, `docker-compose*.yml`).*

### Dimensão 1 — Nomenclatura (`nomenclatura-positivo`)

| Item | Status | Evidência / Ação |
|---|---|---|
| Repo segue `[dept]-[app]` (mono) ou `[dept]-[app]-[tipo]` (single) | ⚠️ | No GitHub chama-se `Digital-Twin`. No GitLab Positivolabs será provisionado como **`ser-digitaltwin`** (mono: `app` + `api`, sem prefixo `ia-`). |
| `[dept]` na lista oficial do Primeiro Deploy (sem hífen) | ✅ | `ser` (Serviços) — lista oficial confirmada. |
| Namespace K8s = nome do repo (`APP_NAME`) | ❌ | Será criado pelo chamado `PRIMEIRO DEPLOY QA` como `ser-digitaltwin`. |
| DNS no padrão (`qa-X...` / `X...`) | ⚠️ | Hoje em Vercel / `onrender.com`. Alvo PRD (internet) confirmado: `digitaltwin.positivotecnologia.com.br`; QA (interno): `qa-digitaltwin.positivotecnologia.com.br`. Provisionado no `PRIMEIRO DEPLOY QA`/`PRD`. |
| Tags Docker `vMAJOR.MINOR.PATCH(-qa)` | ⚠️ | Regras *tag-driven* configuradas em `.gitlab-ci.yml` (Etapa 3); primeira tag será gerada no GitLab Positivolabs. |
| `OTEL_SERVICE_NAME` = `<nome>-<versão-major>` | ✅ | `digitaltwin-api-v1` configurado em `backend/core/config.py` e `k8s/configmap.yaml`. |

### Dimensão 2 — Stack Tecnológica (`stack-positivo`)

| Item | Status | Evidência / Ação |
|---|---|---|
| Runtime / Cloud dentro da lista aprovada | ❌ | Hoje usa **Vercel**, **Render** e **Supabase** (todos fora da stack). Alvo: Kubernetes corporativo + PostgreSQL corporativo (Exceção `E01`). |
| Frontend React 18+ + Vite | ✅ | `react@^18.2.0`, `vite@^5.1.4`, TypeScript `^5.2.2`. *(Nota: usa `@tailwindcss/vite` + `tailwind.config.js` como SSOT local — mantido por convenção do repositório).* |
| Backend Python FastAPI | ✅ | `backend/` unificado (`DataIngest/` incorporado e `frontend_react/api/` removido na Etapa 2); `requirements.txt` fixado com `==`. |
| Sem GPL em dependências críticas (`license-scan`) | ⚠️ | Job `pip-licenses --fail-on="GPL"` configurado em `.gitlab-ci.yml` (executa no pipeline GitLab). |
| Dois drivers PostgreSQL (`psycopg2-binary` e `psycopg` 3) | ✅ | Consolidado em `psycopg2-binary==2.9.10` na Etapa 2. |
| Imagem base Docker = Red Hat UBI 9 | ✅ | `backend/Dockerfile` (`ubi9/python-312`) e `frontend_react/Dockerfile` (`ubi9/nodejs-20` → `ubi9/nginx-124`) validados em Docker local na Etapa 3 (`E03` encerrada). |
| Componentes de IA (Qdrant / pgvector / LiteLLM) | N/A | Sistema não utiliza IA/LLM, RAG ou busca vetorial. |

### Dimensão 3 — Documentação Técnica (`aprovacao-previa-positivo`)

| Item | Status | Evidência / Ação |
|---|---|---|
| `docs/arquitetura/` existe no repo | ✅ | Criada nesta Etapa 1 (com separação `docs/` oficial vs `docsMarcio/` local). |
| 10 seções do template preenchidas | ✅ | `01-informacoes-projeto.md` até `10-evolucao-governanca.md` + `00-excecoes.md`. |
| Tier classificado e justificado | ✅ | Tier 2 (geral, não-IA). |
| Componentes "Não Aplicáveis" justificados | ✅ | Declarados em `01-informacoes-projeto.md` (Fora do Escopo). |
| Trade-offs / ADRs documentados | ✅ | `10-evolucao-governanca.md` (`ADR-001` a `ADR-010`). |
| Conferido contra o código (e divergências com README) | ✅ | Divergências mapeadas em `04-arquitetura-software.md`. Falta atualizar `README.md` na Etapa 2. |

### Dimensão 4 — Diagramas (`aprovacao-previa-positivo`)

| Item | Status | Evidência / Ação |
|---|---|---|
| Quantidade correta pro Tier 2 (2 consolidados) | ✅ | 2 diagramas em `docs/diagramas/` (C4 Consolidado + Fluxos Críticos). |
| Notação C4 Model + ferramentas aprovadas | ✅ | C4-PlantUML e PlantUML. |
| Arquivo fonte (`.puml`) + renderizado (`.svg`/`.png`) | ✅ | Fontes `.puml` atualizados (incluindo `/brilha-mais/`) e renderizados em `.svg` e `.png` em `docs/diagramas/`. |
| Nomeação `[N]-[tipo]-[descrição].[ext]` em `docs/diagramas/` | ✅ | `01-arquitetura-consolidada-digitaltwin.puml` e `02-fluxos-criticos-digitaltwin.puml`. |

### Dimensão 5 — CI/CD GitLab (`gitlab-cicd-positivo`)

| Item | Status | Evidência / Ação |
|---|---|---|
| `.gitlab-ci.yml` com stages padrão (`build`/`test`/`deploy`/`logging`) | ✅ | Criado na Etapa 3 (`lint`, `test`, `build`, `scan`, `deploy`, `logging`), sem `oc delete -f k8s/`. |
| **SAST** no stage `test` (`DevSeg 6.10.2`) | ⚠️ | Job `sast` criado em `.gitlab-ci.yml`; plugar ferramenta oficial homologada pela SI. |
| Workflow rules por tag (`vX.Y.Z-qa` e `vX.Y.Z`) | ✅ | Configurado em `.gitlab-ci.yml` (Etapa 3), incluindo `verify_prd_tag_on_main`. |
| PRD via Merge Request `qa → main` + revisão Tech Lead + tag pela INFRA | ⚠️ | Habilitar regras de proteção no repositório formal do GitLab (`DevSeg 6.10.2.1`). |
| Variável de secrets = `APP_SECRETS` (preenchida via **VaultSecrets**) | ✅ | `secrets.yaml.example` criado e guarda anti-`troque-aqui` ativa no `.gitlab-ci.yml`. |
| Registry corporativo `registry.positivolabs.com.br:5000` | ✅ | Configurado em `.gitlab-ci.yml` (Etapa 3). |
| Stages IA (`eval` 85%) | N/A | Sistema não utiliza IA/LLM. |

### Dimensão 6 — Kubernetes / Infra (`k8s-positivo`)

| Item | Status | Evidência / Ação |
|---|---|---|
| Estrutura `k8s/` (deployment, service, ingress, configmap) | ✅ | Criada na Etapa 3 (`deployment`, `service`, `ingress`, `configmap`, `hpa`, `networkpolicy`, `infra/resourcequota`). |
| Destino Kubernetes (sem OpenShift legado) | ✅ | Definido como K8s (`kube-*`, `INGRESS_CLASS=nginx`). |
| Dockerfile não-root (UID 1001) + UBI 9 + multi-stage | ✅ | `backend/Dockerfile` e `frontend_react/Dockerfile` validados com `UID=1001` na Etapa 3 (`E03` encerrada). |
| App escuta em `0.0.0.0:8080` | ✅ | Backend FastAPI e Frontend nginx UBI 9 validados na porta `8080` (Etapas 2 e 3). |
| `resources.requests/limits`, probes `readiness`/`liveness`, HPA, NetworkPolicy | ✅ | Configurados em `k8s/` (Etapa 3); probes `/health/live`, `/health/ready` (API) e `/health` (SPA) validados em container. |
| Migrations no schema `public` (Job/`initContainer`) sem DDL em runtime | ✅ | `initContainer` (`python -m backend.database.migrate` com `pg_advisory_lock`) e migrations `V1`–`V8` consolidadas na Etapa 2. |
| Secrets via VaultSecrets (sem `.env` / sentinela `troque-aqui`) | ✅ | `secrets.yaml` ignorado no `.gitignore`; `secrets.yaml.example` com sentinela `troque-aqui` e trava no CI. |

### Dimensão 7 — Observabilidade (`observabilidade-positivo`)

| Item | Status | Evidência / Ação |
|---|---|---|
| OpenTelemetry instrumentado (`grpc-collector-cjb-otel.positivo.corp:4317`) | ✅ | Instrumentado em `backend/core/observability.py` na Etapa 2; endpoint configurado em `k8s/configmap.yaml`. |
| Variáveis `OTEL_*` modernas + logs JSON com `trace_id` | ✅ | `JsonLogFormatter` validado em container na Etapa 3 com `trace_id`/`span_id`. |
| Métricas RED + USE / Dashboards Grafana / Alertas baseline | ❌ | Etapa 2 / Pós-QA. |
| Integração de logs de auditoria com SIEM (`DevSeg 6.4-8`) | ❌ | Etapa 2 / Alinhar com SI/Infra. |
| OpenLIT / Langfuse / `gen_ai.*` | N/A | Sistema não utiliza LLM. |

### Dimensão 8 — Segurança e Proteção de Dados (`seguranca-positivo` + `protecao-dados-positivo`)

| Item | Status | Evidência / Ação |
|---|---|---|
| Zero secrets / API keys hardcoded no código ou frontend | ✅ | `DATA_INGEST_API_KEY` e `X-API-Key` removidos na Etapa 2 *(restou apenas `SENHA_PADRAO_SISTEMA` no UX local transitório `E02`, removido ao ativar SSO)*. |
| Todas as rotas autenticadas e autorizadas (RBAC) | ✅ | Aplicado na Etapa 2 (`auth.py`, `perfil.py`, `campanhas.py`, `dashboard.py`, `auditoria.py`, `tecnicos.py`, `ingest.py`); validado com 22/22 testes de segurança. |
| SSO Microsoft Entra ID (OAuth 2.0 / MSAL.js + PKCE + App Reg SPA + MFA) | ⚠️ | Backend preparado para `RS256`/JWKS (`AUTH_MODE=sso`) na Etapa 2; aguardando App Reg SPA no IAM/Cervello (`E02`). |
| JWT `RS256` + `bcrypt` cost ≥ 12 (enquanto houver auth local) | ⚠️ | `bcrypt` cost `12` e suporte `RS256`/JWKS prontos na Etapa 2; login local transitório até SSO (`E02`). |
| Sessão expira em 15 min de inatividade + sem sessões simultâneas | ✅ | Inatividade de 15 min + bloqueio automático de sessão anterior em `tb_sessao_acesso` aplicados na Etapa 2. |
| **Internet pública (`acesso = B`):** Cloudflare WAF (Full strict, OWASP, rate limit 100/min) + Kong + análise de risco SI + mapeamento de comunicações | ❌ | Obrigatório para PRD público (`DevSeg 6.1.ii`, `Perímetro 6.3.1-4`). QA permanece estritamente interno/VPN. |
| CORS restrito + erros genéricos sem stack trace | ✅ | `CORS_ORIGINS` por env, handler HTTP 500 genérico com `trace_id` e headers nginx/CSP aplicados nas Etapas 2 e 3. |
| SQL parametrizado em 100% das queries | ✅ | Queries Databricks parametrizadas em `backend/connectors/databricks_client.py` na Etapa 2. |
| LGPD / Mascaramento (`PDOC 30272` e `68067`): Mapeamento Cervello + minimização (`tb_colaborador`, `ip_address`) + mascaramento em QA | ❌ | Obrigatório antes de dados reais em PRD/QA (`protecao-dados-positivo`). |
| IA (aprovação humana / OPA) | N/A | Não utiliza agentes de IA. |

### Dimensão 9 — FinOps (`finops-positivo`)

| Item | Status | Evidência / Ação |
|---|---|---|
| Tags obrigatórias (`Environment`, `Team`, `Product`, `CostCenter`) | ✅ | Aplicadas em todos os manifests `k8s/` na Etapa 3 (`CostCenter=1145300` confirmado). |
| Budget mensal + alertas 80% / 100% | ❌ | Definir com FinOps após dimensionamento em QA. |
| Scale-to-zero em QA fora do expediente (KEDA) | ❌ | Avaliar na Etapa 3 / Pós-QA. |
| FinOps de IA / Power Platform | N/A | Não usa LLM nem Power Platform. |

### Dimensão 10 — DR e Backup (`dr-backup-positivo`)

| Item | Status | Evidência / Ação |
|---|---|---|
| RPO/RTO documentado por componente | ⚠️ | Documentado em `09-escalabilidade-performance-finops.md` (meta PG: RPO 15min / RTO 2h — confirmar com DBA). |
| Backup automatizado / PITR no PostgreSQL corporativo | ❌ | Confirmar/solicitar via DBA / Cervello (`Backup De Dados`). |
| Runbook de restore + teste trimestral agendado | ❌ | Definir antes do go-live PRD. |

---

## Etapa 3 — Priorização (Impacto × Esforço)

| Prioridade | Esforço | Ações |
|---|---|---|
| 🚨 **P0 — Fazer JÁ (Etapa 2, Bloqueadores SI)** | Baixo–Médio | Remover valor literal hardcoded de `DATA_INGEST_API_KEY` do frontend/configs; remover `/diagnostic` e `traceback`/`str(exc)` de respostas; proteger **todas** as rotas com JWT + RBAC (`vincular-matricula`, `dashboard/*`, `export`, `perfil`, `ingest`, `change-password`); corrigir CORS e SQL do Databricks; unificar `DataIngest` + `backend_python` (fim de `frontend_react/api/`). |
| 🚨 **P1 — Etapa 2 (Observabilidade + DB + Auth)** | Médio | Instrumentar OpenTelemetry (`grpc-collector-cjb-otel.positivo.corp:4317`) + logs JSON com `trace_id`; consolidar DDL de runtime (`alertas.py`, `tb_sync_status`) em migrations no schema `public` com `initContainer`; `/health/live` e `/health/ready`; persistir progresso de upload no PostgreSQL; fixar `requirements.txt` (`==`); preparar integração **SSO Entra ID** (MSAL.js + PKCE + JWKS) e elevar `bcrypt` para `12` no interino. |
| 🚨 **P2 — Etapa 3 (Containers, K8s e GitLab CI)** | Médio | Dockerfiles UBI 9 multi-stage não-root (UID 1001, porta `8080`, nginx estático no front); manifests `k8s/` + `ResourceQuota` + `NetworkPolicy` + labels FinOps; `.gitlab-ci.yml` com **SAST**, `ruff`, `pytest`, `pip-licenses`, `trivy`, tags `vX.Y.Z-qa`/`vX.Y.Z`, `APP_SECRETS`. |
| ⚠️ **P3 — Governança e Terceiros (Paralelo)** | Depende de SI/IAM/Infra | ~~Renderizar `.svg`/`.png` dos 2 `.puml`~~ *(feito)*; abrir **Esteira de SI** (`projetos.si@positivo.com.br`), **Zeev (Arq + SI)**, **Mapeamento de Dados (LGPD/Privacidade)**, **App Registration SPA (Entra ID)** e **Cloudflare WAF** (PRD) + **`PRIMEIRO DEPLOY QA`** (Cervello). |

---

## Etapa 4 — Plano Sequencial nas Branches

* **`feat/etapa-1-doc-arquitetura` (atual):** `docs/` oficial completo (este arquivo + `arquitetura/00..10` + `diagramas/*.puml` + `chamados/primeiro-deploy-qa-rascunho.md`). **Revisar e validar antes de mergear na `qa`.**
* **`feat/etapa-2-codigo-seg-otel`:** Unificação do backend (`DataIngest` → `backend_python` ou `backend/`), correções P0/P1 de segurança/RBAC/LGPD, OpenTelemetry, `/health/live`+`ready`, migrations `public`, preparação SSO Entra ID e validação completa em **Docker local**.
* **`feat/etapa-3-k8s-gitlab-ci`:** Dockerfiles UBI 9 não-root, `k8s/`, `secrets.yaml.example`, `.gitlab-ci.yml` (com SAST), testes em Docker e `ruff`/`trivy`/`license-scan`.
* **Fase B — GitLab Positivolabs:** após criação do repo `ser-digitaltwin` pelo `PRIMEIRO DEPLOY QA`, adicionar remote `gitlab`, integrar ao skeleton oficial via **feature branch + MR com revisão de Tech Lead** (`DevSeg 6.10.2.1`) e configurar segredos via **VaultSecrets** (`https://vaultsecrets.positivo.corp`).

---

## Etapa 5 — Checklist de Submissão e Questionário de SI

### Antes de submeter no Zeev / Cervello
- [x] `docs/arquitetura/` completo (00–10) e revisado contra o código pós-Etapas 2 e 3
- [x] 2 diagramas `.puml` **renderizados** (`.svg`/`.png`) em `docs/diagramas/`
- [x] Nenhum segredo em código, `.env` ou histórico; valores apenas via **VaultSecrets**
- [x] Mapeamento de comunicações pronto para **acesso B (Internet pública)** (`06-infraestrutura-implantacao.md`)
- [ ] Swagger/OpenAPI (`.json`/`.yaml`) + credenciais de teste para a SI (`DevSeg 6.5-3`)
- [ ] **Mapeamento de Dados (LGPD)** aberto no Cervello (Privacidade/DPO)

### Questionário de SI — Respostas Preparadas (7 blocos mapeados + 8º a confirmar no Zeev)

1. **Sistema, área e finalidade:** Digital Twin (Brilha+), Serviços (`ser`), gamificação e gestão de desempenho de ~300 técnicos/supervisores/gerentes/moderadores de campo.
2. **Classificação da informação:** **Interna / Confidencial** (métricas operacionais e dados cadastrais de colaboradores).
3. **Criticidade:** **Impacto moderado** em eficiência/processo (parada de 1h tolerável; Tier 2).
4. **Dados pessoais (mesmo indiretos):** **Sim — dados comuns de colaboradores** (`matricula`, `nome_completo`, `email`, `cpf`, `celular_corporativo`, `ip_address` em logs de sessão; além de colunas sensíveis/excessivas em `tb_colaborador` a revisar/minimizar). Clientes de chamados são **PJ**. **Não usa IA/LLM.**
5. **Upload/download de arquivos:** **Sim** — moderador envia planilhas operacionais (`.xlsx` — `BaseDL`, `Parts`, `Reincidencia`, `EncerradosRRC`) com validação de extensão/tamanho/assinatura; exportação de relatórios `.xlsx` autenticada.
6. **Pessoas de fora da organização terão acesso?** **Não** (apenas colaboradores/técnicos vinculados à operação; porém acesso **B — Internet pública** via PWA fora da VPN exige WAF Cloudflare + SSO + MFA).
7. **Integração com outros sistemas:** **Databricks** (Data Lake Positivo `datalake_prod.indicadores_servicos`, acesso já autorizado) + **Microsoft Entra ID** (SSO alvo) + **Collector OTel** corporativo. Backend temporário de teste: Supabase (Exceção `E01` → destino final: PostgreSQL corporativo do Primeiro Deploy).
8. **8º bloco:** *(confirmar texto exato na abertura do processo no Zeev).*
