# Adequação do Digital Twin (Brilha+) à TI Positivo

> Documento de trabalho da adequação. Gerado a partir do playbook `adequacao-app-positivo`.
> Fonte de verdade: o **código** (conferido em 2026-10-14). README e demais `.md` foram usados só como ponto de partida.
> As recomendações abaixo seguem o texto do playbook. Os detalhes de cada padrão ainda precisam ser confirmados nas skills dedicadas (`k8s-positivo`, `seguranca-positivo`, `gitlab-cicd-positivo`, `observabilidade-positivo`, `stack-positivo`, `nomenclatura-positivo`, `finops-positivo`, `dr-backup-positivo`, `governanca-dados-positivo`).

## 0. Contexto e premissas

| Item | Valor |
|---|---|
| Iniciativa (InovaTrack) | Nome no InovaTrack: **Digital Twin**, com o módulo **Brilha+** em fase de lançamento (o nome anterior, "Portal de Performance Técnico", era um apelido e foi substituído) · Escopo **compartilhado** · Stack **Outros** (app próprio em Python/FastAPI + React; o InovaTrack não tem opção específica) |
| Esteira de Arquitetura + SI | Aplica-se (compartilhado × Outros não está entre as exceções do playbook) |
| Estado atual | Ambiente de **teste**, com **dados fictícios**. Nenhum acesso real ao Data Lake até aqui. |
| Objetivo da adequação | Assegurar boas práticas e padrões da Positivo para seguir para **testes em produção** |
| Cenário-alvo | Carga real do Data Lake (Databricks) com dados de clientes, persistida em PostgreSQL |
| Usuários previstos | ~300 (técnicos, supervisores, gerentes e moderadores); de 0 a 300 acessando por dia |
| Escopo desta submissão | O app Digital Twin com seu primeiro módulo, o Brilha+ (indicadores, ranking, apuração mensal, supervisão e auditoria) |
| Nome técnico (`[app]`) | `digitaltwin` → repositório e namespace `ser-digitaltwin` (alinhado ao nome no InovaTrack) |
| Evolução prevista | A análise de moderadores e supervisores vai crescer com outros KPIs. Cada evolução relevante abrirá **nova requisição à esteira de TI**; este documento deve ser reavaliado (Tier, diagramas, SI) a cada uma. |

> Toda classificação e todo parecer valem para o **cenário-alvo**, não para o estado de teste de hoje.

## 1. Etapa 1 — Classificação de Tier

| # | Pergunta | Resposta | Origem / justificativa |
|---|---|---|---|
| 1 | Várias partes conversando pela rede? | **Sim** | Frontend, API de negócio, DataIngest e banco são componentes separados |
| 2 | Parada de 1h em horário comercial é crítica? | Não | Informado pelo responsável; app de consulta e apuração mensal |
| 3 | Depende de 3+ sistemas internos? | Não | Único sistema interno integrado: Data Lake (Databricks); o restante são planilhas |
| 4 | Volume de usuários | Não *(limítrofe)* | Teto de 300 usuários internos, abaixo do limiar de 1.000 ativos/dia; sem clientes externos |
| 5 | Dados sensíveis de clientes | Não *(revisada)* | Clientes e detentores são sempre pessoas jurídicas, e CPF/CNPJ, e-mail e telefone de clientes não são gravados. Os dados pessoais do app são de colaboradores (técnicos). Primeira resposta era "Sim", antes de confirmar que os clientes são PJ |

**Resultado: Tier 2 🟠 (geral, não-IA)** → 2 diagramas consolidados + documentação essencial.

Observação: com só a pergunta 1 como "Sim", o Tier 2 é firme. Mesmo que a TI classifique a pergunta 4 como "Sim" (300 acessos diários = "centenas de pessoas"), seriam 2 "Sim", ainda Tier 2. O Tier 1 só aparece com 3 ou mais.

## 2. Etapa 2 — Gap analysis (10 dimensões)

> As evidências desta tabela são da **análise inicial**. Os caminhos `backend_python/`, `DataIngest/` e `frontend_react/api/` não existem mais. O estado atual está na **seção 8**.

Legenda: 🔴 não atende · 🟡 atende parcialmente · ⬜ não verificado · ✅ atende

### Dimensão 1 — Nomenclatura
| Item | Status | Evidência |
|---|---|---|
| Repo `[dept]-[projeto]-[tipo]` | 🔴 | Repo `DigitalTwin`, sem sigla de departamento; alvo: `ser-digitaltwin` (com 3 componentes, topologia mono) |
| Sigla `[dept]` da lista oficial | ✅ | `ser` (Serviços), confirmada pelo responsável; permanente |
| Namespace K8s = nome do repo / DNS `qa-X.positivo.corp` | 🔴 | Não existe; hoje as URLs são `onrender.com` e Vercel |
| Tags Docker `vMAJOR.MINOR.PATCH(-qa)` | 🔴 | Sem versionamento de imagem |
| `OTEL_SERVICE_NAME` | 🔴 | Sem OpenTelemetry |

### Dimensão 2 — Stack tecnológica
| Item | Status | Evidência |
|---|---|---|
| Libs e serviços na lista aprovada | 🔴 | Render, Vercel e Supabase fora do stack aprovado |
| Dependências com versão travada | 🔴 | Todos os `requirements.txt` usam `>=` |
| Imagem base UBI | 🔴 | `python:3.12-slim` nos Dockerfiles |
| Sem GPL em deps críticas (license-scan) | ⬜ | Não executado |
| Dois drivers PostgreSQL | 🟡 | `psycopg2-binary` na API, `psycopg` 3 no DataIngest |

### Dimensão 3 — Documentação técnica
| Item | Status | Evidência |
|---|---|---|
| `docs/arquitetura/` | 🔴 | Não existe |
| Tier classificado e justificado | 🟡 | Seção 1 deste documento; falta virar `01-informacoes-projeto.md` |
| Arquitetura conferida contra o código | 🟡 | Feito nesta análise; README tem divergências (ver seção 5) |
| `CLAUDE.md` curto | 🔴 | Não existe |

### Dimensão 4 — Diagramas
| Item | Status | Evidência |
|---|---|---|
| 2 diagramas consolidados (Tier 2) | 🔴 | Só há o diagrama ASCII do README |
| C4 em draw.io / C4-PlantUML, fonte + renderizado em `docs/diagramas/` | 🔴 | Não existe |

### Dimensão 5 — CI/CD GitLab
| Item | Status | Evidência |
|---|---|---|
| `.gitlab-ci.yml` com stages padrão | 🔴 | Não existe |
| Tags `vX.Y.Z-qa` / `vX.Y.Z`, `APP_SECRETS`, registry corporativo | 🔴 | Não existe (deploy hoje é por `render.yaml` e Vercel) |

### Dimensão 6 — K8s / Infra
| Item | Status | Evidência |
|---|---|---|
| Diretório `k8s/` (deployment, service, ingress, configmap) | 🔴 | Não existe |
| Dockerfile não-root (UID 1001) | 🔴 | Nenhum dos 3 Dockerfiles tem `USER` |
| Porta 8080 em `0.0.0.0` | 🟡 | `backend_python` já usa 8080; `DataIngest` usa 8000 |
| Frontend em imagem de produção | 🔴 | `frontend_react/dockerfile` roda o Vite em modo dev |
| `resources`, probes, HPA, NetworkPolicy | 🔴 | Não existe |
| Rotas `/health` | 🟡 | Existe em `backend_python/main.py`; falta separar liveness e readiness |

### Dimensão 7 — Observabilidade
| Item | Status | Evidência |
|---|---|---|
| OpenTelemetry instrumentado | 🔴 | Nenhuma dependência `opentelemetry` |
| Logs JSON com `trace_id` | 🔴 | Logging simples; só o header `X-Process-Time-Ms` |
| Métricas RED/USE, dashboards, alertas | 🔴 | Não existe |

### Dimensão 8 — Segurança
| Item | Status | Evidência |
|---|---|---|
| Nenhum secret em texto plano no repo | 🔴 | `render.yaml` linhas 51 e 89: valor literal de `DATA_INGEST_API_KEY` (já no histórico do git → **rotacionar**) |
| `.env` fora do git | ✅ | `.env` no `.gitignore`, não rastreado |
| Autenticação via AD/Azure AD | 🔴 | Login local por matrícula + senha (`backend_python/routes/auth.py`) |
| JWT RS256 | 🔴 | `HS384` (`backend_python/core/config.py:23`) |
| bcrypt cost ≥ 12 | 🔴 | `rounds=10` (`backend_python/core/security.py`) |
| CORS restrito | 🔴 | `frontend_react/api/index.py`: `allow_origins=["*"]` com `allow_credentials=True` |
| Senha padrão fora do repo | 🔴 | Migration V78 embute hash bcrypt de senha padrão |
| Comparação de chave em tempo constante | 🔴 | `DataIngest/src/api/app.py:73` usa `==` |
| Rate limiting / WAF | ⬜ | Não verificado; WAF só se exposto à internet |
| Dados pessoais (técnicos) e dados de clientes: proteção | 🔴 | Clientes são sempre PJ e as colunas ficam como estão (seção 7). O dado pessoal do app é dos colaboradores: CPF dos técnicos em `tb_tecnico` (V66). Faltam retenção, controle de acesso e banco corporativo; banco hoje fora da Positivo (Supabase) |
| Logs de auditoria com retenção de 5 anos | 🟡 | Existe `tb_sessao_acesso` e rota de auditoria; retenção não definida |
| README expõe dado pessoal | 🟡 | A seção de segurança do README cita a matrícula de uma pessoa |

### Dimensão 9 — FinOps
| Item | Status | Evidência |
|---|---|---|
| Tags `Environment`/`Team`/`Product`/`CostCenter` | 🔴 | Não existe |
| Budget e alertas 80% / 100% | 🔴 | Não existe; serviços do Render em `plan: free` |

### Dimensão 10 — DR e Backup
| Item | Status | Evidência |
|---|---|---|
| RPO/RTO documentado, CronJob de backup, PITR, runbook de restore | 🔴 | Não existe; banco em Supabase |

## 3. Etapa 3 — Priorização

| Esforço \ Impacto | Bloqueador | Importante | Nice to have |
|---|---|---|---|
| **Baixo** (< 1 dia) | 🚨 **FAZER JÁ:** rotacionar e remover a `DATA_INGEST_API_KEY` do `render.yaml`; fechar CORS; tirar a matrícula do README; comparação de chave em tempo constante | ✅ Travar versões nos `requirements.txt`; bcrypt ≥ 12 | CLAUDE.md curto |
| **Médio** (1–5 dias) | 🚨 Dockerfiles não-root em UBI na porta 8080; `k8s/`; `.gitlab-ci.yml`; OpenTelemetry; definir sigla e nomenclatura | ⚠️ Remover hash de senha padrão da migration; logs JSON | Tags FinOps |
| **Alto** (> 5 dias) | ⚠️ Documentação `docs/arquitetura/` + 2 diagramas C4; migrar Supabase → PostgreSQL corporativo; SSO Azure AD + JWT RS256; consolidar as duas APIs | 📅 DR/backup com teste trimestral | Dashboards Grafana |

## 4. Etapa 4 — Plano de adaptação (sprints)

### Sprint 0 — Decisões (1–2 dias)
- [x] Sigla `[dept]` = `ser` (Serviços), confirmada.
- [x] Nome curto `[app]` = `digitaltwin` (11 caracteres), alinhado ao nome da iniciativa no InovaTrack. Repositório e namespace: `ser-digitaltwin`.
- [x] Fonte de verdade da API: `backend/` (backend unificado: negócio + ingestão), definida nos ajustes de 2026-10-14.
- [ ] Definir os componentes do primeiro deploy (frontend, API de negócio, DataIngest) e a topologia.
- [ ] Confirmar a remoção do `render.yaml` (órfão: aponta para pastas que não existem mais).
- [ ] Runtime: Kubernetes corporativo; banco: PostgreSQL corporativo (Supabase fica só como ambiente de teste provisório).
- [ ] Definir a minimização de dados de clientes: o que persistir, por quanto tempo e quem acessa.

### Sprint 1 — Bloqueadores duros (1 semana)
- [ ] Rotacionar a `DATA_INGEST_API_KEY`; remover do `render.yaml`; secrets só por variável de ambiente.
- [ ] Dockerfiles: UBI, `USER` não-root, porta 8080, imagem de produção do frontend.
- [ ] Estrutura `k8s/` (deployment, service, ingress, configmap) com `resources`, probes e `NetworkPolicy`.
- [ ] CORS restrito às origens do ambiente; chave de serviço com comparação em tempo constante.
- [ ] Travar versões das dependências; rodar license-scan.

### Sprint 2 — Documentação e diagramas (1–2 semanas)
- [ ] `docs/arquitetura/` com as 10 seções (Tier 2 = documentação essencial).
- [ ] 2 diagramas consolidados C4 em `docs/diagramas/` (fonte + renderizado).
- [ ] Questionário da SI respondido de antemão (dados pessoais de clientes e de técnicos; medidas de proteção).

### Sprint 3 — Observabilidade e segurança (1 semana)
- [ ] OpenTelemetry no `backend_python` e no `DataIngest`; logs JSON com `trace_id`.
- [ ] Autenticação Azure AD (SSO) como plataforma "Single-page application"; JWT RS256; bcrypt ≥ 12 para o que restar de senha local.
- [ ] Retirar o hash de senha padrão da migration.

### Sprint 4 — CI/CD e FinOps (3–5 dias)
- [ ] `.gitlab-ci.yml` no padrão Positivo (stages, regras por tag `-qa`/sem sufixo).
- [ ] Tags FinOps e budget com alertas.

### Sprint 5 — DR e polimento (2–3 dias)
- [ ] RPO/RTO por componente, backup do PostgreSQL com PITR, runbook de restore.
- [ ] `CLAUDE.md` com menos de 60 linhas e `agent_docs/`.

## 5. Divergências README × código (pendentes de decisão)

Reavaliado em 2026-10-14 após os ajustes (ver seção 8):

1. ~~`render.yaml` x README~~ → o código agora é um backend único em `backend/`; o `render.yaml` ficou órfão (aponta para `backend_python/` e `DataIngest/`, que não existem mais) e deve ser removido.
2. ~~Duas cópias da API~~ → resolvido: `backend_python/`, `DataIngest/` e `frontend_react/api/` foram removidos; `backend/` é a fonte de verdade.
3. O README continua descrevendo a arquitetura antiga (Render, Vercel, `backend_python`, `DataIngest`) e precisa ser reescrito.

## 6. Questionário de SI — rascunho (a confirmar)

1. **Sistema, área e finalidade:** gamificação e apuração de desempenho técnico (ATP / Operações de Campo), com rastreio de onde cada técnico atendeu e para quem.
2. **Tipo de informação:** confidencial (dados pessoais de clientes e de colaboradores) — a confirmar.
3. **Criticidade:** apoio sem impacto direto na operação (parada de 1h tolerável).
4. **Dados pessoais:** sim — ver inventário na seção 7. Clientes (sempre pessoas jurídicas, fora do conceito de dado pessoal): nome, código e endereço do atendimento; CPF/CNPJ, e-mail e telefone **não** são gravados; pode haver nome de pessoa de contato em texto livre. Colaboradores: CPF, matrícula, nome e e-mail dos técnicos. Nenhuma rota ou tela devolve nome ou endereço de cliente hoje. Nenhum dado é enviado a LLM (o app não usa IA). Medidas a definir: restrição de acesso por perfil e retenção.
5. **Upload de arquivos:** sim — planilhas operacionais processadas no `DataIngest`; descrever validação.
6. **Acesso externo:** não (apenas colaboradores).
7. **Integrações:** Data Lake (Databricks) e planilhas; hoje o banco de teste é Supabase e o destino é o PostgreSQL corporativo.

## 7. Inventário de dados pessoais

Conferido no código em 2026-10-14, por busca de texto no repositório. A definição (DDL) das colunas de cliente de `tb_consumo_peca` não está nos SQLs versionados, e views criadas direto no banco de teste não foram vistas. **Decisão do responsável: manter as colunas de cliente como estão.**

### 7.1 Dados de clientes gravados no banco

| Dado | Tabela | Entrada | Lido pela API ou frontend? |
|---|---|---|---|
| `cliente_codigo`, `cliente_nome` | `tb_consumo_peca`; estrutura também em `chamados_sla` (V79) | Upload de planilha (`spreadsheet_service`) | Não, só gravação |
| `cliente_nome_rrc` | `reincidentes` | Upload de planilha | Não |
| `escritorio_vendas`, `grupo_economico`, `os_cliente` | `tb_consumo_peca` | Upload de planilha | Não |
| `detentor_nome`, `detentor_cep`, `detentor_uf`, `detentor_cidade`, `detentor_bairro`, `detentor_logradouro` | `tb_consumo_peca` | Upload de planilha | Não |
| `cliente_uf`, `cliente_cidade` (e `_rrc`) | `tb_consumo_peca`, `reincidentes` | Upload de planilha | Sim, só como apoio: UF no cálculo de região (`calculo_pontuacao.py`) e cidade do atendimento no detalhe de peças (`dashboard.py`) |

O `etl_service` (carga do Databricks) não referencia nenhuma coluna de cliente. Os dados de cliente entram pelo upload de planilha.

### 7.2 Dados de clientes que existem na fonte e NÃO são gravados

`cliente_cpf_cnpj`, `cliente_email`, `detentor_email`, `detentor_celular`, `detentor_cnpj` (constam no relatório de colunas do Databricks, sem nenhuma ocorrência no código de ingestão).

### 7.3 Dados pessoais de colaboradores

- `tb_usuario`: matrícula, nome completo, e-mail, hash de senha.
- `tb_tecnico`: nome, matrícula e **CPF** (migration V66).
- `tb_sessao_acesso`: dispositivo, navegador e IP (segundo o README), duração.

### 7.4 Pontos de atenção

- **Texto livre:** `texto_abertura`, `texto_breve`, `texto_encerrado`, `causa`, `acao` e `sintoma` são gravados. `texto_encerrado` é devolvido pela API no detalhe de peças e pode conter dados pessoais digitados pelo técnico.
- **Endereço detalhado** (`detentor_logradouro`, `detentor_bairro`, `detentor_cep`) é o item de maior sensibilidade e hoje não é lido por nenhuma rota. Mantido por decisão; reavaliar se a SI pedir minimização.
- **DDL não versionada** das colunas de cliente: recomendado versionar antes do primeiro deploy.
- **Confirmado pelo responsável:** clientes e detentores são sempre pessoas jurídicas. Dado de pessoa jurídica não é dado pessoal pela LGPD. O que ainda pode ser dado pessoal é o nome de uma pessoa de contato ou de um empresário individual digitado nos campos de texto livre (primeiro ponto acima) ou em `detentor_nome`. Enquadramento final a validar com a SI.

## 8. Reavaliação após os ajustes (2026-10-14)

Código reanalisado na branch `ser-digitaltwin-positivo`. O backend foi unificado em `backend/` (API de negócio + ingestão/ETL), o serverless da Vercel saiu e o `docker-compose` passou a ter 2 serviços (backend e frontend).

### 8.1 Resolvido

| Item | Estado |
|---|---|
| Fonte de verdade da API | ✅ `backend/` único; as duas cópias foram eliminadas |
| Serviço DataIngest separado | ✅ incorporado ao `backend/` (`services/etl_service.py`, `spreadsheet_service.py`) |
| CORS irrestrito na Vercel | 🟡 o `"*"` saiu; `backend/main.py` aceita só origens `localhost`. Falta incluir a origem de produção quando existir |
| Import do backend e testes | ✅ `backend.main` importa (99 rotas); `tests/test_api.py` aponta para `backend` |

### 8.2 Novos achados (introduzidos ou revelados pela unificação)

| Achado | Gravidade | Detalhe |
|---|---|---|
| **Rotas de ingestão sem autenticação** | 🚨 Bloqueador | `backend/routes/ingest.py`: `POST /sync`, `/sync/campanha/incremental`, `/sync/campanha/completa`, `/calculo/campanha`, `/ingestion/upload` e `GET /sync/status` não têm `Depends`, token nem checagem de perfil. No `DataIngest` antigo o roteador exigia `verify_api_key`. Qualquer um que alcance o backend pode disparar sincronização, recálculo e upload de planilhas. |
| **`GET /api/v1/diagnostic` sem autenticação** | 🚨 Bloqueador | `backend/main.py:54` devolve usuário e versão do banco, host, catálogo e schema do Databricks |
| **Chave de serviço ainda em texto plano** | 🚨 Bloqueador | Valor literal em `render.yaml` (linhas 51 e 89), como default em `backend/core/config.py:36` e como fallback no frontend (`frontend_react/src/store/syncStore.ts:47`, enviada no header `X-API-Key` pelo navegador). Chave no frontend reprova na SI. O backend não valida mais essa chave |
| **Segredos em arquivo local** | ⚠️ | `docs/variaveis_ambiente_deploy.md` contém `JWT_SECRET` e token do Databricks em texto plano. O arquivo está no `.gitignore` e nunca foi commitado, mas trate como exposto se os valores forem reais |
| **Identificadores de infraestrutura como default em código** | ⚠️ | `backend/core/config.py:30-31`: hostname do Databricks e caminho do SQL warehouse |
| **`docs/` ignorada pelo git** | 🚨 Bloqueador | `.gitignore:99` ignora `docs/` inteira. `docs/arquitetura/`, `docs/diagramas/` e este documento **não são versionados**. A esteira exige a documentação no repositório |
| **`render.yaml` órfão** | ⚠️ | Aponta para `backend_python/` e `DataIngest/`, inexistentes |
| **README desatualizado** | ⚠️ | Ainda descreve Render, Vercel, `backend_python` e `DataIngest` |

### 8.3 Sem mudança (continuam abertos)

JWT `HS384` e bcrypt `rounds=10` (`backend/core/security.py`); login local, sem Azure AD; Dockerfile em `python:3.12-slim`, sem `USER` não-root e com `--workers 2`; frontend em imagem de desenvolvimento (Vite); dependências com `>=`, agora juntas num só `requirements.txt` (com `pytest` e `httpx` e com os dois drivers `psycopg2` e `psycopg`); sem `k8s/`, `.gitlab-ci.yml`, OpenTelemetry, `docs/arquitetura/`, diagramas, `CLAUDE.md`, FinOps e DR.

### 8.4 Segunda reavaliação (2026-10-14, após novos ajustes)

**Corrigidos**

| Achado anterior | Estado |
|---|---|
| Rotas de ingestão sem autenticação | ✅ `APIRouter(dependencies=[Depends(require_moderador_or_service_key)])` em `backend/routes/ingest.py`: exige JWT de moderador ou chave de serviço |
| `GET /api/v1/diagnostic` aberto | ✅ agora exige moderador (`get_current_moderador`) |
| Chave de serviço em texto plano | ✅ removida do default em `config.py`, do frontend (`syncStore.ts`), do `.env.example` e do `render.yaml` (`sync: false`). **Continua no histórico do git** (5 commits): rotacionar |
| `docs/` ignorada pelo git | ✅ o `.gitignore` agora ignora só `docs/variaveis_ambiente_deploy.md`, `docs/*secret*` e `docs/*.local.md`. Planilhas (`Tecnicos*.xlsx`, `Rone/`, `Planilhas Posiview/`) e `Project_Docs/` seguem ignoradas |
| README desatualizado | ✅ reescrito para o backend unificado em Docker |

**Novos achados**

| Achado | Gravidade | Detalhe |
|---|---|---|
| Sincronização do Databricks pelo frontend aparenta estar quebrada | ⚠️ Funcional | `syncStore.ts:146/174/202/226` chamam `POST /api/v1/sync/step/{chamados,reincidentes,pecas,consolidar}` e `:262` chama `/sync/status/abort`. Essas rotas não existem no `backend/` (eram do `DataIngest` antigo). As chamadas usam `axios` direto, sem JWT. Resultado esperado: 404. O botão de sincronização em `SettingsScreen.tsx` (`triggerSync`) deve falhar. Verificação feita só por leitura do código |
| Widget de sync consulta rota exclusiva de moderador para todos os perfis | 🟡 | `DatabricksSyncFloatingWidget` é renderizado no `MainLayout` para qualquer usuário e chama `/sync/status`; técnicos recebem 403, silenciado por `.catch` |
| Autorização por matrícula fixa | ⚠️ Importante | `backend/core/security.py:124` e `backend/routes/auditoria.py:22` liberam o perfil Moderador para `sub == "72916"` independentemente do perfil; a matrícula também está em `campanhas.py` e `tecnicos.py`. Preferir o perfil vindo do banco |
| Chave de serviço comparada com `==` e sem uso | 🟡 | `require_moderador_or_service_key` compara com `==` (usar `secrets.compare_digest`). Nenhum cliente envia mais essa chave: remover o caminho ou usá-lo de verdade |
| `render.yaml` ainda órfão | ⚠️ | Só a chave foi alterada; `rootDir` continua `backend_python` e `DataIngest` |
| `git add docs/` traria muito material de trabalho | 🟡 | 29 `.excalidraw`, 3 `.pptx`, 1 `.docx`, 1 `.pdf`, imagens e relatórios de "Wakthrough". Varredura de segredos nos `.md`, `.txt` e `.excalidraw`: nada encontrado; `.pptx`, `.docx`, `.pdf` e imagens não foram inspecionados. Versionar só `docs/arquitetura/`, `docs/diagramas/` e `docs/adequacao-app.md` |

**Sem mudança:** JWT `HS384`; bcrypt `rounds=10`; login local; Dockerfile `slim`, root, `--workers 2`; frontend em imagem dev; `requirements.txt` com `>=` (inclui `pytest`, `httpx` e os dois drivers `psycopg2`/`psycopg`); hostname e SQL warehouse do Databricks como default em `config.py:30-31`; CORS só `localhost`; sem OpenTelemetry, `k8s/`, `.gitlab-ci.yml`, `docs/arquitetura/`, diagramas e `CLAUDE.md`.

### 8.5 Terceira reavaliação (2026-10-14): o código está conforme?

**Resolvido desde a 8.4:** `render.yaml` removido; sincronização do frontend refeita sobre `api` (JWT) e rotas existentes (`/sync`, `/sync/campanha/*`, `/sync/status/abort`, `/calculo/campanha`); widget de sync só para moderador; matrícula `72916` retirada da autorização (`security.py`, `auditoria.py`); chave de serviço comparada com `secrets.compare_digest`; `docs/arquitetura/` e `docs/diagramas/` criadas; backend importa (101 rotas).

**Resta como regra de negócio com matrícula fixa:** `campanhas.py:65,78` (exclusão do ranking), `tecnicos.py:491-528` (proteção da conta) e `TecnicosManager.tsx:195,705`. Preferir o perfil `MODERADOR` ao invés da matrícula.

**Documentação (o que a esteira avalia)**

| Item exigido (Tier 2) | Estado |
|---|---|
| Documento de arquitetura com as 10 seções e Tier justificado | 🔴 Só existe `backlog_conformidade_qa.md` (backlog) e um `README.md` de índice |
| 2 diagramas consolidados C4 (fonte + renderizado) | 🔴 `docs/diagramas/` só tem um `README.md`, sem nenhum diagrama |
| "Componentes fora do escopo" declarado no topo | 🔴 Não existe |
| Aderência ao código | 🟡 O backlog afirma "logs estruturados locais" e "suporta execução dev e build dist"; o código usa `logging` simples (sem JSON) e o `Dockerfile` do frontend só roda o Vite em modo dev (sem estágio de build nem Nginx) |
| Lacunas não listadas no backlog | Supabase → PostgreSQL corporativo, nomenclatura `ser-digitaltwin`, dados pessoais dos técnicos (CPF) e retenção, UBI, `resources`/probes/NetworkPolicy, FinOps (tags/budget), DR/backup, license-scan |

**Postura "backlog para depois do comitê":** o playbook lista como causas clássicas de reprovação container como root, ausência de OpenTelemetry, ausência de diagramas C4, documentação incompleta e `resources`/limits ausentes. Esses itens estão no backlog como "meta para QA/Produção" e continuam abertos no código: `Dockerfile` sem `USER`, sem OpenTelemetry, sem `k8s/`, sem `.gitlab-ci.yml`, `requirements.txt` com `>=`, JWT `HS384`, bcrypt `rounds=10`, login local, defaults do Databricks em `config.py:30-31`, CORS só `localhost`.

**Conclusão:** ainda **não está de acordo** com o padrão Positivo para submissão. A parte de segurança funcional foi resolvida; faltam a documentação exigida e os itens de infraestrutura (container, k8s, CI, observabilidade).

## 9. Documentação oficial criada (2026-10-15)

**Pasta oficial:** `Project_Docs/` (a `docs/` é histórico, ignorada pelo git). Este documento foi movido de `docs/` para cá.

**Entregue em `Project_Docs/`:**

| Item | Arquivo |
|---|---|
| Índice | `README.md` |
| Documentação técnica (template de 10 seções) | `arquitetura/01` a `10`, mais `00-excecoes.md` |
| Catálogo de endpoints gerado do OpenAPI | `arquitetura/04a-catalogo-endpoints.md` e `arquitetura/anexos/openapi-v1.json` |
| Backlog de conformidade (revisado) | `arquitetura/backlog_conformidade_qa.md` |
| Diagramas (2 consolidados, Tier 2) | `diagramas/01-arquitetura-consolidada-digitaltwin.puml` e `02-fluxos-criticos-digitaltwin.puml` |

**Pendente nesta frente:** renderizar os diagramas em `.svg` e `.png`; preencher responsáveis; decidir o tipo de acesso (interno, internet ou ambos).

### 9.1 Novos achados de segurança (varredura do OpenAPI gerado) — resolvidos em grande parte, ver seção 10

| Achado | Gravidade |
|---|---|
| **26 de 49 operações sem autenticação.** Apenas login, health e version deveriam ser públicas. Abertas: 13 rotas de `/dashboard/*`, `/campanha/ativa`, `/campanha/todas`, `/regras`, `/regras/{id}/faixas` (leitura), `/supervisores`, `/auth/session/ping`, `/auth/session/end`, `/auth/verificar-tecnico`, `/auth/vincular-matricula`, `/foto-perfil/{identificador}` (GET e PUT) | 🚨 Bloqueador |
| Consultas por `id_tecnico` sem autorização por escopo (identificador numérico sequencial) | 🚨 Bloqueador |
| `PUT /foto-perfil/{identificador}` e `POST /auth/vincular-matricula` escrevem sem autenticação | 🚨 Bloqueador |
| Sem limitação de tentativas de login | ⚠️ |
| Esquema base do banco não versionado (só `V66`, `V67`, `V78`–`V81`): um banco vazio não sobe | ⚠️ Bloqueia o primeiro deploy |
| Código lê `POSTGRES_*` (porta padrão 6543, *fallback* do Supabase); o primeiro deploy entrega `DB_*` | ⚠️ |

### 9.2 Estado de conformidade

Ainda **não está pronto para submissão**: a documentação agora existe, mas as lacunas de segurança do item 9.1 e os itens de infraestrutura (Dockerfile não-root em UBI, `k8s/`, `.gitlab-ci.yml`, OpenTelemetry, versões fixas, esquema base) seguem abertos no código. Detalhe e prioridades no backlog.

## 10. Reavaliação após novos ajustes no código (2026-10-15)

**Resolvido desde a seção 9** (conferido no código e no OpenAPI): autenticação em 45 de 49 operações (públicas: login, health, version e `session/end`); autorização por escopo no painel (`validate_tecnico_access`, que previne acesso direto a objeto de outro técnico); escrita de foto restrita ao dono ou moderador; `vincular-matricula` restrito a moderador; limitador de tentativas de login; defaults de infraestrutura do Databricks removidos; variáveis `DB_*` aceitas (porta padrão 5432); esquema base `V001__Baseline_Initial_Schema.sql` criado.

**Novos achados**

| Achado | Gravidade |
|---|---|
| **O `V001` cria 21 tabelas dos módulos Frota e Valecard, que o código não usa**, incluindo `tb_valecard_motoristas` (CPF, RG, CNH, data de nascimento, telefone, e-mail) e `tb_frota_multas` (multas, desconto em folha), além de `tb_backup_senhas_migracao` (campo `senha_anterior`). Levar isso ao banco corporativo cria dado pessoal sensível fora do escopo declarado e do questionário de SI | 🚨 Bloqueador |
| Limitador de login em memória: por processo, sem teto de tamanho, confia em `X-Forwarded-For` e permite travar a conta de outra pessoa por 15 minutos (chave por matrícula) | ⚠️ |
| Gerentes não têm regra de escopo (caem na regra do técnico); existe `tb_gerente` | ⚠️ Definir |
| `V001` cria `uuid-ossp` e `pgcrypto`; o formulário do primeiro deploy cita só `vector` e `timescaledb` (extensão ausente = *CrashLoop*) | ⚠️ |
| Não existe executor de migrações | ⚠️ |

**Sem mudança:** `Dockerfile` como root em `python:3.12-slim` e frontend rodando o Vite em modo dev; `requirements.txt` com `>=`; JWT HS384 e bcrypt custo 10; CORS só `localhost`; `/health` único; sem OpenTelemetry, `k8s/`, `.gitlab-ci.yml` e `CLAUDE.md`.

**Observação:** os testes foram apenas coletados (13 testes, incluindo limitação de login e variáveis `DB_*`); não os executei porque podem acessar o banco de teste.

**Conclusão:** a segurança funcional melhorou muito, mas ainda **não está pronto para submissão**. O ponto mais urgente é limpar o esquema base; depois vêm os itens de infraestrutura (contêiner, `k8s/`, CI, OpenTelemetry).

## 11. Reavaliação após novos ajustes (2026-10-16)

**Resolvido** (conferido no código e no OpenAPI): 45 de 51 operações com autenticação (públicas: login, `health`, `health/live`, `health/ready`, `version`, `session/end`); esquema base `V001` enxuto (24 tabelas; **sem** Frota, Valecard nem backup de senhas; sem extensões); executor de migrações `backend/database/migrate.py` como `initContainer`; Dockerfile do backend não-root (UID 1000); dependências com versão fixa; frontend em *multi-stage* com nginx; `/health/live` e `/health/ready`; escopo de gerente tratado; `k8s/` e `.gitlab-ci.yml` criados; limitador de login com teto de chaves e validação de IP.

**Novos achados** (detalhe em `arquitetura/06`, seção 6.4.1, e `arquitetura/07`, seção 7.8)

| Achado | Gravidade |
|---|---|
| Deployments referenciam `digitaltwin-*:latest`, mas o CI publica por SHA: `ImagePullBackOff` | 🚨 Impede o deploy |
| Secret `digitaltwin-secrets` referenciado e nunca definido nem aplicado: `CreateContainerConfigError` | 🚨 Impede o deploy |
| `nginx.conf` faz `proxy_pass http://backend:8080`; no cluster o Service é `digitaltwin-backend`: o nginx não inicia e o frontend entra em *CrashLoop* | 🚨 Impede o deploy |
| ConfigMap declara `JWT_ALGORITHM: HS256` (rejeitado pelo padrão e divergente do código, HS384); nenhum valor do ConfigMap, exceto `DB_*`, é lido pelo código | ⚠️ |
| ConfigMap com `DB_PORT` e `DB_NAME` (nome inventado); o padrão entrega o banco só em `APP_SECRETS` | ⚠️ |
| Ingress com anotação de classe obsoleta, `ssl-redirect: "true"` e host fixo | ⚠️ |
| CSP permissiva; frontend como root na porta 3000; nenhuma imagem UBI | ⚠️ |
| Pipeline por branch, sem tags `vX.Y.Z-qa`/`vX.Y.Z`, sem kubeconfig, `APP_SECRETS`, `rollout status`, `ruff`, `pip-licenses` e `trivy` | ⚠️ |
| Testes usam o banco real (sem *mocks*) e o CI não tem banco: o `backend_test` deve falhar; testes citam matrículas de pessoas reais | ⚠️ |
| Executor de migrações: sem *lock* (réplicas disputam), `statement_timeout` nunca aplicado, ordenação alfabética, cópia duplicada das migrações, nunca testado a partir de banco vazio | ⚠️ |
| Gerente tratado como moderador (vê todos os técnicos): confirmar a regra | ⚠️ |

**Observação importante:** para uma aplicação nova, o repositório do **Primeiro Deploy QA** já vem com `k8s/`, `.gitlab-ci.yml`, `Dockerfile`, `AGENTS.md` e variáveis. Os arquivos atuais servem de referência; o esforço útil é encaixar o código no skeleton.

**Sem mudança:** JWT HS384 e PyJWT; bcrypt custo 10; CORS só `localhost`; sem OpenTelemetry e `CLAUDE.md`; diagramas ainda sem renderização.

**Não verificado:** não executei os testes (usam o banco de teste), nem rodei as migrações a partir de um banco vazio.

**Conclusão:** a segurança das rotas e o esquema base foram resolvidos. A aplicação **ainda não está pronta para submissão**, principalmente porque os manifestos e o pipeline atuais não fariam um deploy funcionar e porque faltam OpenTelemetry e imagens UBI.

## 12. Reavaliação após novos ajustes (2026-10-16, 2ª rodada)

**Resolvido** (conferido no código): imagem dos Deployments por variável (`${BACKEND_IMAGE}`, `${FRONTEND_IMAGE}`); `nginx.conf` sem o `proxy_pass` para `backend`, na porta 8080 e com CSP restrita; frontend e backend não-root (UID 1001) na porta 8080; Ingress com `ingressClassName` e host por variável, sem `ssl-redirect`; ConfigMap sem `DB_*` nem `JWT_ALGORITHM`; **pipeline por tag** (`vX.Y.Z-qa` e `vX.Y.Z`) com `ruff`, Trivy, QA automático, PRD manual e `rollout status`; executor de migrações com `pg_advisory_lock`, ordenação numérica e uma só pasta de migrações; teste de migração a partir de banco vazio (manual).

**Ainda impede ou compromete o deploy** (detalhe em `arquitetura/06`, seção 6.4.1)

| Achado | Gravidade |
|---|---|
| `k8s/secrets.example.yaml` usa `metadata.name: APP_SECRETS` (nome inválido no Kubernetes) e o pipeline **nunca aplica um Secret** | 🚨 Impede o deploy |
| Imagem em `$CI_REGISTRY_IMAGE` (registry externo), sem `imagePullSecrets` | 🚨 Pull anônimo falha (403) |
| `unit_tests` roda sem banco: **3 falhas, 9 aprovados, 6 ignorados** em 2 min 13 s (simulação com banco inválido; nada gravado). Duas falhas por falta de banco (`test_login_rate_limiting_429`, `test_rate_limiter_anti_dos_por_ip`) e uma asserção (`test_dual_db_env_vars_and_sslmode`), possivelmente efeito do ambiente simulado | 🚨 O pipeline reprova no teste |
| PRD reconstrói a imagem (build também na tag `vX.Y.Z`) e as imagens são marcadas por SHA | ⚠️ |
| Variáveis do cluster divergentes (`KUBECONFIG_*`, `alpine/k8s`; o padrão entrega `KUBE_CONFIG`, `K8S_CLUSTER`, `K8S_NAMESPACE`, `APP_SECRETS`, `INGRESS_CLASS`, `IMG_KUBE_BASE_TAG`) | ⚠️ |
| Sem `.dockerignore` com o contexto de build na raiz do repositório (envia `.git`, `node_modules` e `.env` ao daemon) | ⚠️ |
| ConfigMap ainda com `CORS_ORIGINS`, `ACCESS_TOKEN_EXPIRE_MINUTES` e `LOGIN_RATE_LIMIT_*`, que o código não lê | ⚠️ |
| Sem labels FinOps, HPA, NetworkPolicy, ResourceQuota; imagens não UBI; Trivy não bloqueia; sem *license-scan* | ⚠️ |
| Gerente tratado como moderador; limitador de login em memória | ⚠️ |

**Sem mudança:** JWT HS384 e PyJWT; bcrypt custo 10; CORS só `localhost`; sem OpenTelemetry e `CLAUDE.md`; diagramas sem renderização; chave antiga no histórico do git.

**Não verificado:** `ruff check` e `ruff format --check` (o `ruff` não estava instalado no ambiente de análise); migrações a partir de banco vazio (o teste exige `RUN_EMPTY_DB_TEST=1` e um PostgreSQL); os testes de integração com banco.

**Conclusão:** houve avanço claro e a maior parte dos defeitos de deploy da rodada anterior foi corrigida. Ainda **não está pronto para submissão**, principalmente por causa do Secret, do registry, do job de teste do CI, e porque faltam OpenTelemetry e imagens UBI.

## 13. Correções aplicadas e validadas (2026-10-16, 3ª rodada)

**Aplicado a pedido** (arquivos alterados: `k8s/*.yaml`, `.gitlab-ci.yml`, `.dockerignore`, `frontend_react/.dockerignore`, `frontend_react/nginx.conf`, `frontend_react/nginx-security-headers.conf`, `frontend_react/dockerfile`, `backend/core/database.py`, `tests/test_api.py`, `.gitignore`):

| Correção | Resultado |
|---|---|
| Secret: nome válido (`digitaltwin-credentials`), igual ao `secretRef`; aplicado pelo pipeline por `APP_SECRETS`; deploy reprova com o sentinela `troque-aqui` | ✅ |
| Registry interno (`${REGISTRY_INTERNAL}`) e `imagePullSecrets: regcred` | ✅ |
| Promoção sem rebuild: build e Trivy só na tag `-qa`; a tag `vX.Y.Z` implanta a mesma imagem | ✅ |
| Variáveis do padrão no CI (`KUBE_CONFIG`, `K8S_CLUSTER`, `K8S_NAMESPACE`, `APP_SECRETS`, `APP_URL_INT`, `INGRESS_CLASS`, `IMG_KUBE_BASE_TAG`, `ROLLOUT_TIMEOUT`) | ✅ |
| Testes sem banco: `@requires_db` e `DB_CONNECT_TIMEOUT` | ✅ 10 aprovados, 8 ignorados, 0 falhas (antes: 3 falhas) |
| `.dockerignore` na raiz e em `frontend_react/`; `secrets.yaml` no `.gitignore` | ✅ |
| **Achado extra:** a CSP e os demais cabeçalhos de segurança do nginx não chegavam ao navegador (o `add_header` de cada `location` descartava os do `server`); corrigido com `include` do snippet em cada `location` | ✅ confirmado por `curl` na página e em um asset |

**Validação executada:** sintaxe YAML; script de deploy com `kubectl` simulado (4 cenários); **build local das duas imagens**: backend com UID 1001 e só `backend/`, `database/` e `requirements.txt`, API respondendo `/health/live`; frontend com UID 1001 na porta 8080. Imagens de teste removidas.

**Não executado:** o pipeline no GitLab real; o deploy em cluster; `ruff check` e `ruff format --check` (sem `ruff` no ambiente); as migrações a partir de um banco vazio.

**Pendências** (detalhe em `arquitetura/06`, seção 6.4.1): confirmar com a Infra o formato de `REGISTRY_INTERNAL`, `IMG_KUBE_BASE_TAG`, `KUBE_CONFIG` e `APP_URL_INT`; chaves do ConfigMap que o código não lê; labels FinOps, HPA, NetworkPolicy e ResourceQuota; imagens UBI; Trivy bloqueante, *license-scan* e estágio `logging`; OpenTelemetry; JWT RS256, bcrypt 12 e SSO; regra de escopo do gerente; limitador de login em memória; diagramas sem renderização; rotação da chave antiga do histórico do git.

## 14. Regra do gerente, falha crítica de autorização, UBI, cluster e OpenTelemetry (2026-10-16, 4ª rodada)

**Decisão do dono do produto:** o gerente **vê toda a operação, somente em leitura**.

**Aplicado e validado:**

| Item | Resultado |
|---|---|
| **Regra do gerente** (`has_full_visibility` em `core/security.py`) | Leitura de toda a operação: painel por técnico, listas de técnicos e bases, ranking completo (antes o gerente recebia só a própria linha). Sem escrita. Reconhece `role` `GERENTE` ou a palavra `Gerente` no `cargo` (a regra antiga casava "ADMIN" dentro de "Administrativo", o que foi corrigido) |
| 🚨 **Falha crítica de autorização encontrada e corrigida** | `POST /tecnicos` não verificava o perfil: quem não era supervisor (um técnico comum, por exemplo) criava contas com senha e supervisor à escolha, e o `ON CONFLICT DO UPDATE` de `tb_usuario` e o `UPDATE` de `tb_supervisor` podiam **sobrescrever a senha de contas existentes**. Agora só moderador ou supervisor identificado escreve (`exigir_permissao_escrita`). Reproduzido com cursor simulado (200 sem a trava; 403 e nenhuma escrita com ela). **Convém conferir nos dados de teste se alguma conta foi criada ou alterada indevidamente** |
| Testes novos | `tests/test_authz_perfis.py` (18 testes, sem banco), `tests/test_observabilidade.py` (7) e `tests/conftest.py` (chave JWT de teste, para o CI sem `.env`). Suíte no cenário de CI: 34 aprovados, 9 ignorados, 0 falhas. **Dentro da imagem UBI do backend: 35 aprovados, 8 ignorados, 0 falhas, em 1,7 s** |
| **Imagens UBI** | `ubi9/python-312`, `ubi9/nodejs-20` e `ubi9/nginx-124`, UID 1001, porta 8080. Builds locais confirmados; frontend com `/health`, SPA, CSP e cabeçalhos, *healthcheck* saudável; nginx inicia no cluster mesmo sem o host `backend` |
| **`k8s/` completo** | Labels FinOps em todos os objetos, HPA, NetworkPolicy (aplicada só com `APPLY_NETWORK_POLICY=true`), `k8s/infra/resourcequota.yaml` (referência), ConfigMap só com chaves lidas pelo código. Os 11 objetos renderizados pelo pipeline foram validados |
| **OpenTelemetry e logs JSON** | Traces e métricas OTLP (ativados por `OTEL_EXPORTER_OTLP_ENDPOINT`), logs JSON com `trace_id`, `X-Trace-Id`, erro 500 estruturado. Validado em contêiner com o collector apontando para um endereço inexistente: a aplicação sobe, responde e correlaciona o `trace_id` nos logs |
| Compose | Healthcheck do frontend com `curl` (a imagem UBI do nginx não tem `wget`); `/api` encaminhado ao `backend` só para uso local |

**Novos pontos em aberto** (detalhe em `arquitetura/07`, seção 7.8):

| Achado | Gravidade |
|---|---|
| `GET /supervisores` entrega CPF, e-mail e celular de todos os supervisores a qualquer usuário autenticado | ⚠️ |
| A tela do gerente: o frontend decide as telas de gestão por `role`/`cargo` sem incluir o gerente (6 arquivos) | ⚠️ |
| Cadastro de gerente pela tela falha na sincronização com `tb_usuario` (enum sem `GERENTE`) | ⚠️ |
| Liberação de rede do pod até o collector (4317); NetworkPolicy e ResourceQuota dependem da Infra; formatos das variáveis do cluster ainda assumidos | ⚠️ |

**Não verificado:** o pipeline no GitLab real e o deploy em cluster; `ruff check` e `ruff format --check` (sem `ruff` no ambiente); as migrações a partir de um banco vazio; o comportamento visual da tela para o gerente.

**Sem mudança:** JWT HS384, bcrypt custo 10 e login local (exceção E02); limitador de login em memória; chave antiga no histórico do git; diagramas sem renderização.

## 15. Gerente na interface, `/supervisores`, perfil `GERENTE` no banco e migrações validadas (2026-10-16, 5ª rodada)

**Aplicado e verificado:**

| Item | Resultado |
|---|---|
| **`GET /supervisores` restrito** | Só visão total (moderador, gerente, coordenador, administrador) ou supervisor identificado; técnico recebe 403. O CPF só vai para o moderador |
| **CPF de técnicos** | Oculto para gerente, coordenador e administrador (`pode_ver_cpf`); moderador e supervisor (da própria equipe) continuam vendo |
| **Perfil `GERENTE` no banco** | Migração `V89` (`ALTER TYPE enum_perfil_acesso ADD VALUE 'GERENTE'`); a tela de cadastro oferece "Gerente (Visão da Operação)" e o selo de perfil |
| **Gerente no frontend** | Helper `utils/perfil.ts` (`ehGerente`, testado em 12 casos) e 17 arquivos ajustados: rotas e menus de **Supervisão e Ranking** (Configurações segue restrita), redirecionamento no login e no onboarding, painel de Supervisão com escopo geral ("Operação Geral", seletor de supervisor) e visão gerencial nos painéis e modais. O type-check e o build (`npm run build`) passam |
| **Migrações em PostgreSQL 15 vazio** | V001 a V89 em 0,3 s; segunda execução sem nada a aplicar; executor rodando **de dentro da imagem UBI** contra um banco novo; API com `/health/ready` conectado. Isso fecha a verificação que estava pendente |
| **Teste ponta a ponta com banco real** (`tests/test_integracao_perfis.py`) | Logins reais de moderador, gerente e técnico: o gerente vê toda a operação sem CPF e não escreve nada; o técnico não lista supervisores nem vê dados de outro técnico; **a tentativa de sobrescrever a senha do moderador recebe 403 e o moderador continua entrando com a senha original** |
| Testes | Suíte no cenário de CI: **39 passam, 10 ignorados, 0 falham**. Com PostgreSQL real: integração, banco vazio e limitador, 5 de 5. O `conftest.py` passou a limpar o estado do limitador de login entre os testes |

**Mudança no código que encontrei ao reler:** o limitador de login agora é o `BoundedLoginRateLimiter` (5 falhas por minuto por IP, atraso progressivo por matrícula e memória limitada a 5.000 chaves), o que elimina o travamento de contas de terceiros. Continua em memória, por processo, e usa o primeiro IP do `X-Forwarded-For`, que pode ser forjado.

**Ainda em aberto:** rotacionar a chave antiga do histórico do git; validar visualmente a tela do gerente; IP do último salto confiável no limitador; rodar os testes de banco no CI (serviço `postgres`); formatos das variáveis do cluster com a Infra; rede do pod até o collector; NetworkPolicy e ResourceQuota com a Infra; `COST_CENTER`; `ruff`; pipeline no GitLab real; diagramas sem renderização; JWT RS256, bcrypt 12 e SSO (exceção E02).

**Não verificado:** a aparência e o fluxo da tela para o gerente (só compilação, helper testado e leitura do código); o pipeline no GitLab real; `ruff check` e `ruff format --check` (sem `ruff` no ambiente).

## 16. Centro de custo definido (2026-10-16)

O centro de custo da área dona (Serviços) é **1145300**. Foi definido como padrão da variável `COST_CENTER` no `.gitlab-ci.yml` (não é segredo; o desenvolvedor não vê as variáveis de CI do GitLab, que são da Infra), então toda label FinOps `CostCenter` dos objetos do cluster sai com esse valor. Uma variável `COST_CENTER` definida no projeto GitLab continua prevalecendo, se a Infra quiser outro código. Validado no script de deploy simulado: todos os objetos renderizados têm `CostCenter=1145300`, valor aceito pelo Kubernetes.

**Contexto:** o gerente não vai acessar o sistema por enquanto. O perfil e a tela já estão implementados e só têm efeito quando alguém for cadastrado com ele; a validação visual da tela deixa de ser urgente.

## 17. Reverificação completa (2026-10-19)

Verificada no código e executando: `ruff` (versão 0.17.1, sem configuração externa), validação dos manifests, auditoria de autenticação do OpenAPI, build e execução das duas imagens, suíte de testes com PostgreSQL real e licenças das dependências.

**Conferido e conforme**

| Dimensão | Evidência |
|---|---|
| Imagens (D5/D6) | `backend` e `frontend` constroem; rodam como UID 1001 na porta 8080; `/health/live` 200 e `/health/ready` 503 sem banco (esperado); cabeçalhos CSP, `X-Frame-Options` e `X-Content-Type-Options` no nginx |
| Manifests (D6/D9) | 9 YAML e o `.gitlab-ci.yml` válidos; Secret com nome válido e todas as chaves usadas; `CostCenter=1145300` |
| Autenticação (D8) | 51 operações em `/api/v1`, 6 públicas (login, 3 `health`, `version`, `session/end`) |
| Testes (D5) | Com PostgreSQL real: 59 aprovados, 0 ignorados. Sem banco: 47 aprovados, 10 ignorados |
| Licenças (D2) | Nenhuma dependência GPL em `requirements.txt` (apenas LGPL: `psycopg`, `psycopg2-binary`); `pip-licenses --fail-on="GPL"` passaria |
| Segredos (D8) | Nenhum `.env` nem Secret preenchido versionado; sem chaves literais no código |
| Logs (D7) | JSON com `trace_id` e `span_id` |

**Achado novo e bloqueador do primeiro pipeline: o lint reprova.** O job `lint_backend` roda `ruff check backend/` e `ruff format --check backend/` com o `ruff` mais recente, sem configuração no repositório. Resultado local: **602 achados** em `check` (367 corrigíveis automaticamente) e **20 de 23 arquivos** a reformatar. Só com as regras clássicas (`E4`, `E7`, `E9`, `F`) são **35 achados**: 16 imports não usados, 11 instruções na mesma linha, 7 variáveis não usadas e 1 redefinição. Como a skill de CI alerta, achados antigos travam a primeira execução. Correção sugerida: criar `ruff.toml` com as regras clássicas, fixar a versão do `ruff` no CI, corrigir os 35 achados (21 automáticos) e rodar `ruff format` nos 20 arquivos, validando com a suíte de testes.

**Ainda em aberto (verificado agora no código)**

- Upload (`/ingestion/upload`): valida só o parâmetro `type`; **não há limite de tamanho nem de extensão/MIME**, e o arquivo é lido inteiro em memória (`await file.read()`). P1.
- CORS fixo em `localhost`; roteadores duplicados (44 caminhos fora de `/api/v1`); `POST /auth/session/end` público.
- JWT HS384 com PyJWT; bcrypt custo 10; login local (exceção E02).
- *Fallback* de porta 6543/5432 do Supabase em `database.py`, `migrate.py` e `config.py`; dois drivers PostgreSQL.
- Trivy com `--exit-code 0`; sem *license-scan* e sem estágio `logging` no pipeline.
- Sem `CLAUDE.md` (a pasta `.agents/` existe); diagramas `.puml` sem renderização `.svg`/`.png`.
- Dependem de terceiros: rotacionar a chave antiga do histórico do git; formatos das variáveis do cluster; firewall até o collector; NetworkPolicy e ResourceQuota; pipeline nunca executado no GitLab real.

**Correções aplicadas em seguida (mesmo dia):** `ruff.toml` com as regras clássicas e `ruff==0.17.1` fixado no CI; 35 achados corrigidos (imports e variáveis sem uso, `E701`); 18 arquivos reformatados com `ruff format`; validação de upload (extensão, tamanho, assinatura, nome sanitizado). Resultado: `ruff check` e `ruff format --check` limpos no Windows e no contêiner Linux; **77 testes aprovados com PostgreSQL real**; imagem do backend reconstruída e saudável (UID 1001). O lint deixa de ser bloqueador; o upload deixa de ser pendência.

**Atualização da campanha (rotina do antigo DataIngest) — verificada em 2026-10-19:** continua lendo do **Databricks** (`DatabricksClient`, catálogo `datalake_prod`, esquema `indicadores_servicos`) e gravando no PostgreSQL; o recálculo de pontuação e KPIs roda ao final, sobre o próprio banco. Dois defeitos herdados da reorganização das pastas foram corrigidos e cobertos por testes (`tests/test_etl_recalculo.py`): o recálculo importava de `src.services...` (pacote que não existe mais; a atualização terminava em falha depois de carregar os dados) e o cliente do Postgres não tinha `fetch_all` (a sincronização sem datas caía em um período fixo de outubro de 2026). A rotina **não foi executada contra o Databricks** nesta verificação.
