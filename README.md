# Plataforma Digital Twin — Programa Brilha+

> **Gestão de Desempenho Técnico, Gamificação e Ingestão de Dados Databricks**
> *Positivo Tecnologia — Serviços / Operações de Campo e Assistência Técnica (ATP)*

---

## Visão Geral

O **Digital Twin (Brilha+)** consolida ordens de serviço, consumo de peças, reincidências e perdas vindos do **Databricks SQL Warehouse** (`datalake_prod.indicadores_servicos`) e de planilhas operacionais (`.xlsx`/`.csv`), apurando mensalmente os indicadores e o ranking de cerca de **300 colaboradores** (técnicos de campo, supervisores, gerentes e moderadores).

> **Documentação oficial Positivo:** veja [`docs/README.md`](./docs/README.md) (`adequacao-app.md`, `arquitetura/00..10`, `diagramas/` e rascunho de chamado `PRIMEIRO DEPLOY QA`).

---

## Arquitetura Unificada (`ser-digitaltwin`)

Na branch de adequação Positivo (`qa` / `feat/etapa-*`), o antigo `DataIngest/` e o espelho Vercel (`frontend_react/api/`) foram **consolidados em um único backend FastAPI** (`backend/`):

```text
Navegador / PWA (frontend_react :3000)
          │
          ▼  /api/v1/* (Bearer JWT)
Backend Unificado (backend/ — FastAPI :8080)
  ├── Negócio, RBAC, Auditoria, Alertas, Perfil
  ├── Sincronização Databricks (Polars / PyArrow / COPY)
  ├── Upload validado de planilhas (.xlsx / .xls / .csv)
  └── Motor de Pontuação (calculo_pontuacao.py)
          │
          ├──► PostgreSQL (schema public, migrations V1–V8)
          ├──► Databricks SQL Warehouse (datalake_prod.indicadores_servicos)
          └──► OpenTelemetry Collector (OTLP gRPC :4317)
```

---

## Estrutura do Repositório

```text
Digital-Twin/
├── backend/                 # API FastAPI unificada (porta 8080)
│   ├── connectors/          # Databricks SQL e PostgreSQL (COPY/upsert, status persistido)
│   ├── core/                # config (DB_*, AUTH_MODE, OTEL_*), database, security, observability
│   ├── database/            # migrate.py (executor idempotente com advisory lock)
│   ├── routes/              # auth, dashboard, campanhas, tecnicos, perfil, auditoria, ingest, alertas
│   ├── services/            # calculo_pontuacao.py, etl_service.py, spreadsheet_service.py
│   ├── tests/               # Testes Python (segurança/RBAC, regras, multi-UF, gerente, auditoria)
│   ├── requirements.txt     # Dependências de runtime com versões fixadas (==)
│   └── requirements-dev.txt # Dependências de desenvolvimento (pytest, httpx, ruff)
├── database/
│   ├── migrations/          # V1 a V8 (schema public; sem DDL em runtime)
│   └── migrations_archive/  # Histórico arquivado
├── frontend_react/          # SPA/PWA React 18 + TypeScript + Vite + Tailwind (tailwind.config.js SSOT)
├── docs/                    # Documentação oficial da esteira Positivo (versionada)
├── tests/                   # Testes de integração da API
├── docker-compose.dev.yml   # Ambiente local de desenvolvimento (2 serviços)
├── docker-compose.yml       # Stack unificada local (2 serviços)
├── ruff.toml                # Configuração oficial de lint/format Python
└── .env.example             # Modelo de variáveis de ambiente (sem segredos)
```

*(A pasta local `docsMarcio/` é ignorada pelo Git e armazena apenas planilhas e relatórios operacionais internos.)*

---

## Segurança e Observabilidade (Etapa 2)

* **RBAC em 100% das rotas:** routers `dashboard`, `tecnicos`, `campanhas`, `perfil` e `alertas` exigem JWT válido; `auditoria` e `ingest` exigem perfil **`MODERADOR`**.
* **Sem `X-API-Key` no frontend:** sincronização e uploads passam pelo mesmo backend `/api/v1` via `Authorization: Bearer`.
* **SSO Microsoft Entra ID:** suportado via `AUTH_MODE=sso` (validação `RS256` / JWKS + App Roles). O modo `AUTH_MODE=local` (`bcrypt` cost 12, expiração de **15 minutos** e encerramento de sessão anterior em novo login) existe apenas como exceção transitória (`E02`).
* **Migrations sem DDL em runtime:** todas as tabelas residem em `public` (`V1`–`V8`), aplicadas via:
  ```bash
  python -m backend.database.migrate
  ```
* **OpenTelemetry & Logs JSON:** configurados via `OTEL_EXPORTER_OTLP_ENDPOINT` e `OTEL_SERVICE_NAME=digitaltwin-api-v1`; logs emitidos em JSON com `trace_id` e `span_id`.
* **Probes:** `GET /health`, `GET /health/live` e `GET /health/ready` (checa `SELECT 1` no PostgreSQL).

---

## Como Executar Localmente (Docker)

1. Copie `.env.example` para `.env` e preencha apenas as variáveis locais necessárias (nunca commite `.env`).
2. Suba o ambiente de desenvolvimento:
   ```bash
   docker compose -f docker-compose.dev.yml up --build
   ```
   * **Frontend:** `http://localhost:3001`
   * **Backend API:** `http://localhost:8081` (`/health/live`, `/health/ready`, `/api/v1/docs`)

## Validações

```bash
# Backend: lint e testes
ruff check backend/
python -m pytest backend/tests/test_etapa2_seguranca.py -v

# Frontend: tipagem e build
npm --prefix frontend_react run build
```
