# 04 — Arquitetura de Software

## 4.1 Estilo arquitetural

- **Monólito modular em camadas** para a API: `routes` (HTTP) → `services` (regras e ETL) → `connectors` (Databricks e PostgreSQL) → `core` (configuração, banco, segurança).
- **SPA/PWA** desacoplada, que fala com a API por HTTPS/JSON.
- **Processamento em segundo plano** (`BackgroundTasks` do FastAPI) para sincronização e upload de planilhas.
- Um único backend concentra negócio e ingestão (consolidado em 2026-10, ver ADR-001 em [10](10-evolucao-governanca.md)).

Diagrama consolidado: [01-arquitetura-consolidada-digitaltwin.puml](../diagramas/01-arquitetura-consolidada-digitaltwin.puml). Fluxos críticos: [02-fluxos-criticos-digitaltwin.puml](../diagramas/02-fluxos-criticos-digitaltwin.puml).

## 4.2 Estrutura modular (conferida no repositório)

```
DigitalTwin/
├── backend/                     # API de negócio e ingestão (FastAPI, Python 3.12)
│   ├── main.py                  # app, CORS, health, diagnóstico, inclusão dos roteadores
│   ├── core/                    # config.py, database.py (pool), security.py (JWT, bcrypt, permissões)
│   ├── routes/                  # auth, dashboard (+ dashboard_helpers), campanhas, tecnicos,
│   │                            # perfil, auditoria, ingest
│   ├── services/                # calculo_pontuacao, etl_service, spreadsheet_service
│   ├── connectors/              # databricks_client, postgres_client
│   ├── Dockerfile / Dockerfile.dev
│   └── requirements.txt
├── frontend_react/              # SPA/PWA (React 18, Vite, TypeScript, Tailwind)
│   └── src/                     # components, screens, store (Zustand), services (axios)
├── database/migrations/         # V78–V81 (SQL)
├── db_scripts/migrations/       # V66–V67 (SQL)
├── tests/                       # test_api.py
├── docker-compose.yml           # 2 serviços: backend (8080) e frontend (3000)
└── Project_Docs/                # documentação oficial do projeto
```

Telas do frontend: Login, Onboarding, Dashboard, Ranking, Perfil, Configurações, Painel do Administrador (moderador).

## 4.3 Componentes da solução

| Componente | Tecnologia | Responsabilidade |
|---|---|---|
| Interface Web / PWA | React 18, TypeScript, Vite, Tailwind, Zustand, Recharts, axios | Experiência dos 4 perfis; envia o JWT em cada chamada |
| API (`routes`) | FastAPI, Pydantic | Contratos HTTP, validação de entrada, autenticação e autorização |
| Serviço de cálculo (`calculo_pontuacao`) | Python, SQL | Apuração mensal por campanha, com regras e faixas parametrizáveis |
| Serviço de ETL (`etl_service`) | Python, Polars, PyArrow, psycopg | Extração do Databricks e carga em lote no PostgreSQL |
| Serviço de planilhas (`spreadsheet_service`) | Python, pandas, openpyxl | Leitura e carga de `BaseDL`, `Parts`, `Reincidencia`, `EncerradosRRC` |
| Conectores | `databricks-sql-connector`, `psycopg2` e `psycopg` | Acesso às fontes e ao banco |
| Segurança (`core/security`) | PyJWT, bcrypt | JWT (HS384 hoje), hash de senha, permissão de moderador |
| Banco | PostgreSQL | Persistência do programa |

## 4.4 Interfaces e APIs

- **Estilo:** REST/JSON, prefixo `/api/v1` (versão no path). Documentação interativa e especificação gerados pelo FastAPI.
- **Catálogo completo (51 operações), gerado do código:** [04a-catalogo-endpoints.md](04a-catalogo-endpoints.md); especificação em [anexos/openapi-v1.json](anexos/openapi-v1.json).
- **Grupos:** Autenticação (6), Dashboard e KPIs (13), Campanhas e Regras (10), Técnicos e Equipes (7), Ingestão e Sincronização (8), Auditoria (1), Perfil (2), Saúde e diagnóstico (4).

### Exemplos no formato canônico de especificação

```
Endpoint: POST /api/v1/auth/login
Descrição: Autentica o usuário por matrícula e senha e abre uma sessão
Headers: Content-Type: application/json
Corpo: { "matricula": "string", "senha": "string" }
Respostas:
200 OK: { "accessToken", "refreshToken", "primeiroAcesso", "nome", "cargo", "localEquipe", "role", "idSessao" }
401 Unauthorized: credenciais inválidas (mensagem única, sem revelar se a matrícula existe)
429 Too Many Requests: limite de tentativas excedido (alvo; ainda não implementado)
Rate Limiting: alvo 100 requisições/minuto nos endpoints de autenticação (Kong/Cloudflare)
Cache: não se aplica
```

```
Endpoint: GET /api/v1/dashboard/ranking
Descrição: Ranking de técnicos por campanha e mês
Parâmetros:
- mesAno (query): mês de referência [opcional]
- campanhaId (query): campanha [opcional]
- segmento (query): filtro de segmento [opcional]
Headers: Authorization: Bearer {token} [obrigatório no alvo]
Respostas: 200 OK (lista de técnicos com pontuação) · 401 · 403
Rate Limiting: alvo 100 requisições/minuto por usuário
Cache: a avaliar (consulta de leitura, mesma resposta para todos os perfis no mesmo filtro)
```

```
Endpoint: POST /api/v1/sync
Descrição: Dispara sincronização sob demanda do Databricks para o PostgreSQL
Parâmetros (query ou corpo): data_inicio, data_fim (YYYY-MM-DD), limit_per_table [opcionais]
Headers: Authorization: Bearer {token de Moderador} ou X-API-Key {chave de serviço} [obrigatório]
Respostas: 200 OK (aceito; processamento em segundo plano; acompanhar em GET /sync/status) · 401/403
Rate Limiting: apenas moderador; uma sincronização por vez
Cache: não se aplica
```

### Conformidade com o padrão de API (`api-design-positivo`)

| Requisito do padrão | Estado | Ação |
|---|---|---|
| Versão no path (`/api/v1`) | Atende | Manter semver; documentar a política de suporte de versões |
| Rotas **também** expostas sem o prefixo (`/auth/login`, `/dashboard/...`) | Diverge: duplica a superfície de ataque e a documentação | Expor **somente** `/api/v1` |
| `trace_id` em todas as respostas e erros | Parcial: `X-Trace-Id` nas respostas e `trace_id` no corpo dos erros 500, **quando o OpenTelemetry está ativo** | Ativar o OpenTelemetry no cluster ([08](08-observabilidade.md)) |
| Erro estruturado `{error, code, field, trace_id}` | Parcial: erros 500 inesperados já saem como `{error, code, trace_id}`; os demais seguem o `{"detail": ...}` do FastAPI | Padronizar o manipulador dos erros 4xx |
| Rate limiting (Kong: `key-auth`, `rate-limiting`, `prometheus`) | Parcial: limitador **em memória** só no login (5 falhas por minuto; bloqueio de 15 min após 10) | Aplicar no gateway/ingress conforme a decisão de acesso ([06](06-infraestrutura-implantacao.md)) e não depender de estado em memória |
| Documentação no formato canônico para cada endpoint | Parcial: catálogo gerado; exemplos canônicos para 3 endpoints | Completar a descrição dos endpoints (hoje muitas vêm do nome da função) |
| Timeout e *retry* nas chamadas externas | Parcial (timeout de 15 s na conexão com o banco) | Definir timeout e *retry* com *backoff* para o Databricks |

## 4.5 Gestão de dados

**Modelo (tabelas identificadas no código e nas migrações):**

| Grupo | Tabelas |
|---|---|
| Identidade e equipes | `tb_usuario`, `tb_tecnico`, `tb_supervisor`, `tb_base_atp`, `tb_tecnico_base`, `tb_foto_perfil`, `tb_sessao_acesso` |
| Chamados e peças | `tb_chamado`, `chamados`, `chamados_sla`, `tb_consumo_peca`, `pecas`, `tb_encerrados_rrc`, `encerrados_rrc` |
| Reincidência | `reincidentes`, `reincidencia` |
| Programa | `tb_campanha`, `tb_regra_kpi`, `tb_faixa_pontuacao`, `tb_apuracao_mensal` |
| Operação da ingestão | `tb_sync_status` (status persistido da sincronização) |

**Fluxo de dados:**

1. **Sincronização:** o `etl_service` lê o Databricks (consulta incremental, completa ou por período; `BATCH_SIZE` configurável) e grava em lote no PostgreSQL (`COPY`/*upsert* com `psycopg`).
2. **Upload de planilha:** o `spreadsheet_service` processa 4 tipos de planilha e grava nas tabelas de chamados, peças, reincidência e encerrados.
3. **Apuração:** o `calculo_pontuacao` calcula a pontuação mensal por técnico e equipe e persiste a apuração.
4. **Consulta:** a API lê direto do PostgreSQL para o painel, o ranking e os detalhes.

**Classificação da informação:** *confidencial* (dados pessoais de colaboradores e informações de desempenho). Inventário de dados pessoais em [adequacao-app.md](../adequacao-app.md) (seção 7).

**Migrações:** existem `V001__Baseline_Initial_Schema.sql` (esquema base enxuto, 24 tabelas, sem dados e sem extensões; usa `gen_random_uuid`, nativo do PostgreSQL 13 ou superior), `V66`, `V67`, `V78` a `V89` (a `V89` inclui o perfil `GERENTE` no enum de `tb_usuario`) e o executor `backend/database/migrate.py` (idempotente, com registro em `tb_schema_migrations` e `pg_advisory_lock`), chamado como `initContainer`. **Validado em 2026-10-16** em um PostgreSQL 15 vazio: V001 a V89 aplicadas em 0,3 s, segunda execução sem nada a aplicar, inclusive rodando o executor de dentro da imagem UBI. Pendências do executor em [06](06-infraestrutura-implantacao.md), seção 6.5.

## 4.6 Comunicação e integração

| Origem → Destino | Mecanismo | Observação |
|---|---|---|
| SPA → API | HTTPS/JSON síncrono, `Authorization: Bearer` | Mesma origem, caminho `/api` (previsto no ingress), na raiz do host, para servir todos os módulos |
| API → PostgreSQL | TCP 5432, `psycopg2` (pool) e `psycopg` | Timeout de conexão de 15 s |
| API → Databricks | HTTPS, SQL Warehouse | Autenticação por token de acesso (ver abaixo) |
| Moderador → API (planilhas) | `multipart/form-data` | Processamento em segundo plano com `task_id` |
| Sincronização e upload | `BackgroundTasks` no processo da API | O status de sincronização prioriza tabela persistida no PostgreSQL; o progresso de upload (`task_progress`) é mantido em memória do processo (a persistir; ver [09](09-escalabilidade-performance-finops.md)) |
| Rotinas diária e semanal | Hoje: sob demanda (`/sync/campanha/incremental` e `/completa`) | Alvo: CronJob de lote, acionando as rotinas com a chave de serviço |

**Integração com o Data Lake (`governanca-dados-positivo`).** A Governança de Dados define o nível de acesso (`completa`, `mascarada` ou `filtrada`) por solicitação, informando fonte, schema, tabela e finalidade. Pontos **a confirmar** com a Governança de Dados e a SI antes da carga real, sem assumir resposta:

1. **Como o app se autentica no lake** de forma programática (hoje a configuração aceita um token de acesso do Databricks; não está documentado qual mecanismo corporativo é o correto).
2. **Nível de acesso** necessário: o app não precisa de nome de cliente nem de endereço do atendimento para os indicadores; solicitar a versão **mascarada ou filtrada** reduz a exposição.
3. **Política de retenção e expurgo:** não publicada pela Governança.
4. Se o app **duplica** um dado que já existe no lake (etapa de validação de dados existentes).

## Módulos e caminho de acesso

O **Digital Twin** é a plataforma; o **Brilha+** é o primeiro módulo e é servido em `/brilha-mais/` (`https://digitaltwin.positivotecnologia.com.br/brilha-mais/`). Novos módulos entram como novos caminhos do mesmo host, sem novo DNS nem novo chamado de infraestrutura.

- **Frontend:** Vite com `base: '/brilha-mais/'`, `BrowserRouter` com `basename` e escopo do PWA em `/brilha-mais/` (`src/utils/caminhos.ts` centraliza o prefixo para arquivos de `public/` e redirecionamentos fora do roteador). A imagem coloca os arquivos compilados em `/opt/app-root/src/brilha-mais`.
- **nginx:** `/brilha-mais/` serve o módulo com *fallback* de SPA; `/brilha-mais` e qualquer outro caminho (raiz e links antigos como `/dashboard`) respondem 302 para o módulo, com `absolute_redirect off` para não expor a porta interna. `/health` e `/api/` ficam na raiz.
- **API:** continua em `/api/v1`, na raiz do host, comum a todos os módulos. O ingress não muda.
- **Pipeline:** o job `lint_frontend` confere que os assets compilados têm o prefixo `/brilha-mais/assets/`.
- **Validado** em contêiner: raiz e links antigos redirecionam, rotas do módulo respondem 200 com *fallback*, assets saem com o tipo correto, e o proxy `/api` funciona com o backend na rede. **Não validado visualmente no navegador.**
