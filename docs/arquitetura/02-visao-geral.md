# 02 — Visão Geral do Sistema

> Seção 2 de 10 (`padroes-arquitetura`).

## 2.1 Propósito e Contexto de Negócio

O **Digital Twin** (primeiro módulo: **Brilha+**) centraliza a apuração mensal e o acompanhamento contínuo de desempenho dos técnicos de campo da **Assistência Técnica Positivo (Serviços — `ser`)**. Ele transforma dados brutos de atendimentos, peças, reincidências e perdas em indicadores claros e gamificados:

* **Transparência para o técnico:** acompanhamento individual de metas (SLA, Consumo de Peças, Reincidência, Perdas), pontuação (até 100 pts) e extratos detalhados de chamados.
* **Gestão para supervisores e gerentes:** visão consolidada por base ATP / UF / cidade, identificação de gargalos, férias, validação de ranking e gestão de equipes.
* **Governança para a moderação:** configuração parametrizada de campanhas e faixas de pontuação, sincronização com o Databricks, upload de planilhas operacionais, correção auditada de chamados sem técnico e auditoria de acessos.

## 2.2 Visão Arquitetural (Atual vs. Alvo Positivo)

| Camada | Estado Atual (branch `feat-backend-python-vercel` / Vercel) | Arquitetura Alvo (`ser-digitaltwin` no Kubernetes Positivo) |
|---|---|---|
| **Frontend (`app`)** | React 18 + Vite + TypeScript + Tailwind (`vite dev` no Docker; static no Vercel) | SPA/PWA compilado (*multi-stage*), servido por **nginx UBI 9** (UID 1001, porta `8080`) |
| **Backend (`api`)** | Dividido entre `backend_python/`, `DataIngest/` e espelho parcial `frontend_react/api/` | **Backend único FastAPI** (Python 3.12, **UBI 9**, UID 1001, porta `8080`), incorporando `DataIngest` e eliminando o espelho Vercel |
| **Banco de Dados** | PostgreSQL no Supabase (pooler externo em nuvem) — Exceção `E01` | **PostgreSQL corporativo** (Primeiro Deploy), schema `public`, migrations via `initContainer` |
| **Data Lake** | Databricks SQL Warehouse (`datalake_prod.indicadores_servicos`) — acesso já autorizado | Mesmo Databricks, com credenciais protegidas via **VaultSecrets** (`APP_SECRETS`) e queries parametrizadas |
| **Autenticação** | Login local + JWT `HS384` + `bcrypt` cost 10 (Exceção `E02`) | **SSO Microsoft Entra ID** (OAuth 2.0 / MSAL.js + PKCE + App Reg SPA + App Roles + MFA) |
| **Borda / Rede** | Vercel público + Render público | **PRD:** Internet pública (`acesso = B`) atrás de **Cloudflare WAF** + **Ingress nginx** (e avaliação Kong) · **QA:** interno/VPN |
| **Observabilidade** | Sem OTel (logs de console / header `X-Process-Time-Ms`) | **OpenTelemetry** → collector corporativo (`grpc-collector-cjb-otel.positivo.corp:4317`) + logs JSON com `trace_id` |

## 2.3 Principais Decisões e Trade-offs

* **Unificação do backend (2 componentes em vez de 3):** reduz custo operacional, elimina `DATA_INGEST_API_KEY` no navegador e simplifica o deploy *mono* (`app` + `api`). Trade-off: cargas de sincronização Databricks competem temporariamente com requests HTTP (mitigado por streaming PyArrow/Polars + `COPY` em lote; futuro `CronJob`/worker se a carga crescer).
* **API sob `/api` no mesmo host do frontend:** mantém origem única no navegador, simplifica CORS e preserva o *Redirect URI* único do SSO Entra ID.
* **PWA em vez de app nativo:** atende técnicos de campo em smartphones com uma única base de código React/TypeScript, exigindo atenção especial à proteção de sessão e WAF por operar via internet em PRD.
* **Tailwind CSS como SSOT local:** mantido via `frontend_react/tailwind.config.js` conforme convenção do repositório (`project-conventions.md`).
