# 04a — Catálogo de Endpoints (gerado do código)

> **Gerado automaticamente** a partir do OpenAPI da aplicação (`backend.main:app`) em 2026-10-16. Arquivo completo em [anexos/openapi-v1.json](anexos/openapi-v1.json). Não editar à mão: regenerar quando as rotas mudarem.

- Total de operações em `/api/v1`: **51** (as mesmas rotas também respondem sem o prefixo, por compatibilidade; ver [04](04-arquitetura-software.md)).
- Operações **sem autenticação** no código atual: **6** (ver [07 — Segurança](07-seguranca.md)).

Legenda: `*` = obrigatório. Coluna *Autenticação (atual)* reflete o que o código exige hoje, não o alvo.


## Sem grupo

| Método | Caminho | Descrição | Parâmetros | Corpo | Autenticação (atual) |
|---|---|---|---|---|---|
| GET | `/api/v1/diagnostic` | Diagnostic | — | — | Bearer JWT |
| GET | `/api/v1/health` | Healthcheck | — | — | **Nenhuma** |
| GET | `/api/v1/health/live` | Liveness probe do Kubernetes: verifica se o processo Uvicorn/FastAPI está responsivo. | — | — | **Nenhuma** |
| GET | `/api/v1/health/ready` | Readiness probe do Kubernetes: verifica se a conexão com o PostgreSQL está ativa. | — | — | **Nenhuma** |

## Auditoria & Controle de Acessos

| Método | Caminho | Descrição | Parâmetros | Corpo | Autenticação (atual) |
|---|---|---|---|---|---|
| GET | `/api/v1/auditoria/sessoes` | List Sessoes Acesso | `page` (query), `pageSize` (query), `busca` (query), `statusFiltro` (query), `dataInicio` (query), `dataFim` (query) | — | Bearer JWT |

## Autenticação

| Método | Caminho | Descrição | Parâmetros | Corpo | Autenticação (atual) |
|---|---|---|---|---|---|
| POST | `/api/v1/auth/change-password` | Change Password | — | ChangePasswordRequest | Bearer JWT |
| POST | `/api/v1/auth/login` | Login | — | AuthRequest | **Nenhuma** |
| POST | `/api/v1/auth/session/end` | Session End | — | — | **Nenhuma** |
| POST | `/api/v1/auth/session/ping` | Session Ping | — | SessionPingRequest | Bearer JWT |
| POST | `/api/v1/auth/verificar-tecnico` | Verificar Tecnico | — | VerificarTecnicoRequest | Bearer JWT |
| POST | `/api/v1/auth/vincular-matricula` | Vincular Matricula | — | VincularMatriculaRequest | Bearer JWT |

## Campanhas & Regras

| Método | Caminho | Descrição | Parâmetros | Corpo | Autenticação (atual) |
|---|---|---|---|---|---|
| GET | `/api/v1/campanha/ativa` | Get Campanha Ativa | — | — | Bearer JWT |
| POST | `/api/v1/campanha/ativa` | Atualizar Campanha Ativa | — | AtualizarCampanhaRequest | Bearer JWT |
| POST | `/api/v1/campanha/encerrar` | Encerrar Campanha | — | application/json | Bearer JWT |
| POST | `/api/v1/campanha/nova-campanha` | Criar Nova Campanha | — | NovaCampanhaRequest | Bearer JWT |
| GET | `/api/v1/campanha/todas` | Get Todas Campanhas | — | — | Bearer JWT |
| GET | `/api/v1/regras` | Get Regras | — | — | Bearer JWT |
| DELETE | `/api/v1/regras/faixas/{id_faixa}` | Deletar Faixa | `id_faixa` (path)* | — | Bearer JWT |
| PUT | `/api/v1/regras/faixas/{id_faixa}` | Atualizar Faixa | `id_faixa` (path)* | FaixaRegraRequest | Bearer JWT |
| GET | `/api/v1/regras/{id_regra}/faixas` | Get Faixas Regra | `id_regra` (path)* | — | Bearer JWT |
| POST | `/api/v1/regras/{id_regra}/faixas` | Criar Faixa Regra | `id_regra` (path)* | FaixaRegraRequest | Bearer JWT |

## Dashboard & KPIs

| Método | Caminho | Descrição | Parâmetros | Corpo | Autenticação (atual) |
|---|---|---|---|---|---|
| GET | `/api/v1/dashboard/chamados-sem-tecnico` | Get Chamados Sem Tecnico | `mesAno` (query), `idSupervisor` (query) | — | Bearer JWT |
| GET | `/api/v1/dashboard/ranking` | Get Ranking | `mesAno` (query), `campanhaId` (query), `segmento` (query) | — | Bearer JWT |
| GET | `/api/v1/dashboard/tecnico/{id_tecnico}/chamados` | Get Tecnico Chamados | `id_tecnico` (path)*, `mesAno` (query), `data` (query), `dataInicio` (query), `dataFim` (query), `equipe` (query), `idSupervisor` (query), `segmento` (query), `page` (query), `size` (query) | — | Bearer JWT |
| GET | `/api/v1/dashboard/tecnico/{id_tecnico}/chamados-encerrados` | Get Tecnico Chamados | `id_tecnico` (path)*, `mesAno` (query), `data` (query), `dataInicio` (query), `dataFim` (query), `equipe` (query), `idSupervisor` (query), `segmento` (query), `page` (query), `size` (query) | — | Bearer JWT |
| GET | `/api/v1/dashboard/tecnico/{id_tecnico}/pecas` | Get Tecnico Pecas | `id_tecnico` (path)*, `mesAno` (query) | — | Bearer JWT |
| GET | `/api/v1/dashboard/tecnico/{id_tecnico}/pecas-distribuicao` | Get Tecnico Pecas Distribuicao | `id_tecnico` (path)*, `mesAno` (query), `equipe` (query), `idSupervisor` (query), `segmento` (query) | — | Bearer JWT |
| GET | `/api/v1/dashboard/tecnico/{id_tecnico}/perdas` | Get Tecnico Perdas | `id_tecnico` (path)*, `mesAno` (query), `equipe` (query), `segmento` (query) | — | Bearer JWT |
| GET | `/api/v1/dashboard/tecnico/{id_tecnico}/perdas-semanais` | Get Tecnico Perdas Semanais | `id_tecnico` (path)*, `mesAno` (query), `equipe` (query), `idSupervisor` (query), `segmento` (query) | — | Bearer JWT |
| GET | `/api/v1/dashboard/tecnico/{id_tecnico}/reincidentes` | Get Tecnico Reincidentes | `id_tecnico` (path)*, `mesAno` (query), `equipe` (query), `segmento` (query), `idSupervisor` (query) | — | Bearer JWT |
| GET | `/api/v1/dashboard/tecnico/{id_tecnico}/reincidentes-semanais` | Get Tecnico Reincidentes Semanais | `id_tecnico` (path)*, `mesAno` (query), `equipe` (query), `idSupervisor` (query), `segmento` (query) | — | Bearer JWT |
| GET | `/api/v1/dashboard/tecnico/{id_tecnico}/sla-perdidos` | Get Tecnico Sla Perdidos | `id_tecnico` (path)*, `mesAno` (query), `tipo` (query), `equipe` (query), `idSupervisor` (query) | — | Bearer JWT |
| GET | `/api/v1/dashboard/tecnico/{id_tecnico}/sla-segmentos` | Get Tecnico Sla Segmentos | `id_tecnico` (path)*, `mesAno` (query), `equipe` (query), `idSupervisor` (query), `segmento` (query), `mode` (query) | — | Bearer JWT |
| GET | `/api/v1/dashboard/version` | Get Version | — | — | **Nenhuma** |

## Ingestão & Sincronização

| Método | Caminho | Descrição | Parâmetros | Corpo | Autenticação (atual) |
|---|---|---|---|---|---|
| POST | `/api/v1/calculo/campanha` | Recalcula a apuração analítica de todos os meses da campanha ativa. | — | — | Bearer (Moderador) ou X-API-Key |
| GET | `/api/v1/ingestion/progress/{task_id}` | Polling do progresso de processamento da planilha. | `task_id` (path)* | — | Bearer (Moderador) ou X-API-Key |
| POST | `/api/v1/ingestion/upload` | Endpoint principal para upload e processamento de planilhas operacionais (Excel/CSV). | `type` (query)* | Body_upload_planilha_api_v1_ingestion_upload_post | Bearer (Moderador) ou X-API-Key |
| POST | `/api/v1/sync` | Dispara a sincronização sob demanda do Databricks/PostgreSQL. | `data_inicio` (query), `data_fim` (query), `limit_per_table` (query) | application/json | Bearer (Moderador) ou X-API-Key |
| POST | `/api/v1/sync/campanha/completa` | Rotina SEMANAL: Reingestão completa de todo o período da campanha ativa no Postgres. | — | — | Bearer (Moderador) ou X-API-Key |
| POST | `/api/v1/sync/campanha/incremental` | Rotina DIÁRIA: Sincronização incremental dos chamados e peças recentes da campanha ativa. | — | — | Bearer (Moderador) ou X-API-Key |
| GET | `/api/v1/sync/status` | Retorna o progresso em tempo real, priorizando a tabela persistida no PostgreSQL. | — | — | Bearer (Moderador) ou X-API-Key |
| POST | `/api/v1/sync/status/abort` | Reseta o status de sincronização caso ocorra falha ou cancelamento. | — | application/json | Bearer (Moderador) ou X-API-Key |

## Perfil & Foto

| Método | Caminho | Descrição | Parâmetros | Corpo | Autenticação (atual) |
|---|---|---|---|---|---|
| GET | `/api/v1/foto-perfil/{identificador}` | Get Foto Perfil | `identificador` (path)* | — | Bearer JWT |
| PUT | `/api/v1/foto-perfil/{identificador}` | Update Foto Perfil | `identificador` (path)* | FotoPerfilUpdateRequest | Bearer JWT |

## Técnicos & Equipes

| Método | Caminho | Descrição | Parâmetros | Corpo | Autenticação (atual) |
|---|---|---|---|---|---|
| GET | `/api/v1/bases` | List Bases | `idSupervisor` (query) | — | Bearer JWT |
| GET | `/api/v1/supervisores` | List Supervisores | — | — | Bearer JWT |
| GET | `/api/v1/tecnicos` | List Tecnicos | `idSupervisor` (query), `codigoBaseAtp` (query), `apenasValidados` (query) | — | Bearer JWT |
| POST | `/api/v1/tecnicos` | Create Tecnico | — | TecnicoCreateRequest | Bearer JWT |
| DELETE | `/api/v1/tecnicos/{id_tecnico}` | Delete Tecnico | `id_tecnico` (path)* | — | Bearer JWT |
| PUT | `/api/v1/tecnicos/{id_tecnico}` | Update Tecnico | `id_tecnico` (path)* | TecnicoUpdateRequest | Bearer JWT |
| PUT | `/api/v1/tecnicos/{id_tecnico}/reset-senha` | Reset Senha | `id_tecnico` (path)* | application/json | Bearer JWT |
