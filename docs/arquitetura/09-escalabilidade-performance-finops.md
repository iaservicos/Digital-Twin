# 09 — Escalabilidade, Performance, FinOps e DR/Backup

> Seção 9 de 10 (`padroes-arquitetura`). Alinhada a `finops-positivo` e `dr-backup-positivo`.

## 9.1 Perfil de Carga

* Até **~300 usuários internos** (técnicos, supervisores, gerentes e moderadores), uso predominante de leitura (ranking, dashboards e extratos de chamados).
* Cargas esporádicas mais pesadas: sincronização incremental/completa com **Databricks** (Polars + PyArrow + `COPY`) e upload de planilhas `.xlsx` pela moderação.

## 9.2 Estratégia de Escalabilidade e Pontos de Atenção

| Camada | Estratégia |
|---|---|
| **`app` (Frontend nginx)** | Conteúdo estático UBI 9, `2` réplicas em PRD (alta disponibilidade) + **Cloudflare CDN** para estáticos. |
| **`api` (Backend FastAPI)** | Escala horizontal via **HPA por CPU** (`2–4` réplicas em PRD). Requer remover estado em memória (abaixo). |
| **PostgreSQL** | Instância corporativa gerenciada pelo DBA; otimização de índices antes de particionamento ou réplica de leitura. |

**Pontos a corrigir na Etapa 2 para suportar múltiplas réplicas:**
1. **Progresso de upload (`task_progress`)** e **rate-limit de login** em memória → persistir no PostgreSQL (ou Redis corporativo se necessário).
2. **ETL no processo web:** o `DataIngest` incorporado usa `COPY` em lote; avaliar isolar rotinas agendadas diárias em um **CronJob K8s** (`schedule` em **UTC**).
3. **Pool de conexões:** ajustar dimensionamento ao limite do PostgreSQL corporativo multiplicado pelo número de réplicas (sem depender de *pooler* do Supabase).

## 9.3 FinOps (`finops-positivo`)

| Prática | Aplicação |
|---|---|
| **Tags / Labels obrigatórias (K8s)** | `Environment` (`qa`/`production`), `Team: servicos`, `Product: digitaltwin`, `CostCenter: 1145300` *(confirmar vigência do centro de custo)* |
| **Budget e alertas** | Definir budget mensal com FinOps após dimensionamento inicial em QA (alertas em **80%** e **100%**). |
| **Scale-to-zero em QA** | Avaliar **KEDA** / CronJob fora do expediente comercial para reduzir ~60% do consumo em QA. |
| **Quotas e right-sizing** | `requests`/`limits` conservadores calibrados por teste de carga (300 usuários simultâneos, meta `p95 < 500 ms`) + `ResourceQuota` no namespace. |
| **Custos extras** | Sem custo de LLM, Power Platform ou nuvem pública após desativar Vercel/Render/Supabase (apenas cluster on-prem + PostgreSQL + Cloudflare WAF corporativo já contratado). |

## 9.4 Disaster Recovery e Backup (`dr-backup-positivo`)

| Componente | RPO Alvo | RTO Alvo | Estratégia |
|---|---|---|---|
| **PostgreSQL corporativo** | **15 min** *(confirmar com DBA)* | **2 h** *(confirmar com DBA)* | Backup automatizado + WAL archiving / PITR (solicitar/confirmar via Cervello › `BACKUP DE DADOS › Backup De Dados`) |
| **Aplicação (`app` / `api`)** | **0** (stateless) | **30 min** | Imagens versionadas no `registry.positivolabs.com.br:5000` + manifests no GitLab (rollback por tag anterior) |
| **Histórico de chamados** | Reprocessável | — | Fonte primária é o Databricks (`datalake_prod.indicadores_servicos`) — cargas utilizam upsert idempotente |

* **Procedimento de restore e teste:** validar com DBA a rotina de restore (dump lógico `pg_restore` ou PITR físico no servidor) e agendar **teste de DR trimestral** obrigatório após o go-live em PRD.
