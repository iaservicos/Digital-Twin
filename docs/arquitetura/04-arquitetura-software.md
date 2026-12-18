# 04 — Arquitetura de Software

> Seção 4 de 10 (`padroes-arquitetura`). **Conferida diretamente contra o código atual (`c1f19cd`).**

## 4.1 Estrutura Atual do Repositório vs. Estrutura Alvo

| Pasta Atual | Papel Hoje | Destino na Etapa 2 (Alvo `ser-digitaltwin`) |
|---|---|---|
| `frontend_react/` | SPA/PWA React 18 + Vite + TS + Tailwind (`tailwind.config.js` SSOT) | Mantida como componente **`app`** (`Dockerfile` UBI 9 + nginx porta `8080`) |
| `frontend_react/api/` | Espelho serverless parcial para Vercel (com divergências e `/diagnostic` público) | **Removido** (código consolidado no backend único) |
| `backend_python/` | API FastAPI (`auth`, `dashboard`, `tecnicos`, `campanhas`, `perfil`, `auditoria`, `alertas`, `ingest`) | Consolidado como componente **`api`** unificado (FastAPI porta `8080`) |
| `DataIngest/` | API/ETL FastAPI + Polars + PyArrow + Databricks + APScheduler (`X-API-Key` hardcoded) | **Incorporado ao backend único** (sem chamada direta do browser e sem `X-API-Key` client-side) |
| `database/migrations/` | `V1` a `V7` (schema `public`; `V78–V81`, `V89–V93` em `migrations_archive/`) | Executor único de migrations (`initContainer` / Job com lock) incluindo tabelas hoje criadas em runtime |
| `tests/` e `backend_python/tests/` | 6 arquivos Python (1 em `tests/`, 5 em `backend_python/tests/`) | Suíte unificada e executável no CI (separando unitários vs integração com PG descartável) |
| `render.yaml` / `vercel.json` | Configs provisórias Render/Vercel | Mantidas apenas em `feat-backend-python-vercel`; substituídas por `k8s/` + `.gitlab-ci.yml` na Etapa 3 |

## 4.2 Dependências Principais Reais

* **Frontend (`frontend_react/package.json`):** `react@^18.2.0`, `react-dom@^18.2.0`, `vite@^5.1.4`, `typescript@^5.2.2`, `vite-plugin-pwa@^0.19.2`, `@tailwindcss/vite@^4.3.3`, `tailwindcss@^4.3.3`, `axios@^1.6.7`, `zustand@^4.5.0`, `react-router-dom@^6.22.0`, `recharts@^3.8.1`, `jspdf@^4.2.1`, `jspdf-autotable@^5.0.9`, `date-fns@^4.4.0`, `jwt-decode@^4.0.0`, `lucide-react@^0.344.0`, `react-hot-toast@^2.6.0`.
* **Backend (`backend_python/requirements.txt`):** `fastapi>=0.110.0`, `uvicorn>=0.28.0`, `pydantic>=2.6.0`, `psycopg2-binary>=2.9.9`, `bcrypt>=4.1.0`, `PyJWT>=2.8.0`, `python-dotenv>=1.0.0`, `python-multipart>=0.0.9`, `databricks-sql-connector>=3.0.0`, `openpyxl>=3.1.2`, `Pillow>=10.0.0`.
* **DataIngest (`DataIngest/requirements.txt`):** `databricks-sql-connector>=3.0.0`, `polars>=0.20.0`, `pyarrow>=15.0.0`, `psycopg[binary]>=3.1.0`, `sqlalchemy>=2.0.0`, `pydantic-settings>=2.2.0`, `apscheduler>=3.10.0`, `pandas>=2.2.0`, `openpyxl>=3.1.2` (+ deps de teste/lint no mesmo arquivo — separar na Etapa 2).

> **Ação Etapa 2:** travar todas as versões com `==`, unificar driver PostgreSQL (evitar manter `psycopg2-binary` e `psycopg` 3 sem necessidade) e separar dependências de dev/teste (`pytest`, `mypy`, `black`, `httpx`).

## 4.3 Módulos / Endpoints Principais (`/api/v1`)

* **`auth.py`:** `POST /auth/login`, `POST /auth/session/ping`, `POST /auth/session/end`, `POST /auth/change-password`, `POST /auth/verificar-tecnico`, `POST /auth/vincular-matricula`. *(Auditoria atual: corrigir rotas sem auth e validação de `matricula` — ver [`07-seguranca.md`](./07-seguranca.md)).*
* **`dashboard.py` + `dashboard_helpers.py`:** ranking, painel individual por técnico, `supervisao/contexto`, `supervisao/operacao`, `ranking/validacao`, `chamados-sem-tecnico` (`GET`/`PATCH`), `export/ranking/xlsx`.
* **`tecnicos.py`:** CRUD de técnicos/supervisores com escopo por supervisor, reset de senha, `relatorio-acessos` (JSON/`.xlsx`) e `relatorio-cadastros-irregulares/xlsx`.
* **`campanhas.py`:** campanha ativa, histórico, regras e faixas de pontuação.
* **`perfil.py`:** leitura e upload de foto de perfil (`tb_foto_perfil`).
* **`alertas.py`:** alertas, confirmação de leitura e tickets de comunicação com a supervisão.
* **`auditoria.py`:** `GET /auditoria/sessoes` e `GET /auditoria/dashboard-acessos` (somente `MODERADOR`).
* **`ingest.py` + `DataIngest/src/api/routes.py`:** `sync/status`, `sync/status/abort`, `sync/step/{chamados,reincidentes,pecas,consolidar}`, `sync`, `sync/campanha/{incremental,completa}`, `calculo/*`, `ingestion/upload`, `ingestion/progress/{task_id}`. *(Na Etapa 2, consolidar tudo em um único módulo protegido por RBAC `MODERADOR`, sem chamadas diretas do browser ao `DataIngest`.)*
* **Saúde:** hoje apenas `GET /health` e `GET /api/v1/health`. Na Etapa 2 adicionar `GET /health/live` e `GET /health/ready` (checagem real do PostgreSQL).

## 4.4 Modelo de Dados e Integrações

* **Schema:** exclusivamente **`public`** (sem `CREATE SCHEMA`, atendendo ao usuário restrito do Primeiro Deploy). **Nenhuma extensão PostgreSQL** (`pgvector`/`timescaledb`) é utilizada.
* **Migrations atuais (`database/migrations/`):** `V1__baseline_brilha_mais_clean_enterprise.sql` até `V7__chamado_correcao_manual.sql`. As tabelas `tb_alerta`, `tb_alerta_leitura`, `tb_comunicacao_suporte` (hoje em `alertas.py`) e `tb_sync_status` (hoje em `postgres_client.py`) **devem ser migradas para SQL versionado** na Etapa 2.
* **Principais tabelas/views:** `tb_usuario`, `tb_sessao_acesso`, `tb_colaborador` (views `tb_tecnico` e `tb_supervisor`), `tb_foto_perfil`, `chamados`, `chamados_sla`, `tb_consumo_peca`, `reincidentes`, `tb_encerrados_rrc`, `tb_chamado_correcao_log`, `tb_sync_status`, `tb_alerta*`, `tb_comunicacao_suporte`.
* **Integração Data Lake (Databricks):** `databricks-sql-connector` com streaming `fetchmany_arrow` → Polars → `COPY` em `temp_staging_*` + upsert (`ON CONFLICT`). Catálogo `datalake_prod`, schema `indicadores_servicos` (**acesso já autorizado**).
* **Agendamento:** `DataIngest/src/scheduler.py` (`APScheduler`) executa sync incremental (`dias_retroativos=3`) às `06:00` apenas quando invocado com `--scheduler`. No Kubernetes alvo, preferir `CronJob` nativo em **UTC** (ou disparo autenticado sob demanda) em vez de scheduler acoplado à réplica web.

## 4.5 Divergências Encontradas entre `README.md` e Código Atual

1. **Entrypoint DataIngest:** `README.md` cita `DataIngest.src.api.main:app`, mas o real é `DataIngest/src/api/app.py`.
2. **Timeout de sessão:** `README.md` cita **3 minutos**, mas o código expira após **15 minutos** (`auditoria.py:80,225` e `useInactivityTimeout.ts:6`).
3. **Migrations:** `README.md` cita `V78–V81`, mas `database/migrations/` hoje contém **`V1–V7`** (`V78–V81` e `V89–V93` estão em `migrations_archive/`).
4. **Espelho `frontend_react/api/`:** descrito como espelho idêntico, mas diverge de `backend_python/` em `main.py`/`index.py`, `requirements.txt`, `core/*`, `connectors/*`, `auditoria.py`, `ingest.py` e `perfil.py`.
5. **Driver PostgreSQL:** `README.md` diz "Psycopg 3 Pooler" em tudo, mas `backend_python` e `frontend_react/api` usam **`psycopg2-binary`**.
6. **"Zero SQL Injection" / Auth:** `DataIngest/src/api/routes.py` usa f-strings no SQL do Databricks (`.replace("'", "''")`) e diversas rotas de leitura/mutação ainda não exigem `get_current_user`.
7. **`.env.example`:** ainda traz variáveis legadas Spring Boot/Flyway (`SPRING_DATASOURCE_*`, `SPRING_FLYWAY_*`).
