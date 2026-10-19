# 06 — Infraestrutura e Implantação

## 6.1 Ambientes

| Ambiente | Onde | Estado |
|---|---|---|
| Desenvolvimento | Máquina local, `docker-compose` (backend :8080 e frontend :3000) | Em uso; banco Supabase de teste com dados fictícios |
| QA | Kubernetes corporativo, via chamado **Primeiro Deploy QA** | A solicitar. Acesso **sempre interno** (`qa-` no primeiro rótulo da URL) |
| Produção (PRD) | Kubernetes corporativo, via chamado **Primeiro Deploy PRD** | Depende da aprovação de Arquitetura e SI. Banco de PRD nasce **vazio** |

## 6.2 Topologia no Kubernetes (proposta)

Com 2 componentes, a topologia é **mono**: **um** repositório e **um** namespace, com uma pasta autocontida e deploy independente por componente.

| Item | Valor proposto |
|---|---|
| Repositório e namespace | `ser-digitaltwin` (sigla `ser` + app `digitaltwin`; sem prefixo `ia-`, pois não há IA) |
| Componentes declarados | `app` (interface web) e `api` (backend HTTP). Não declarar banco como componente |
| URLs | A informar no formulário (URL de produção; a de QA é derivada). Preferência: **API por caminho `/api` no mesmo host** da interface, o que preserva a origem única do navegador e do SSO |
| Cluster | `kube-*` (aplicação comum), controlador de ingress `nginx` |
| Porta | 8080 nos dois componentes | Manter |

**Decisão pendente: tipo de acesso (A interno, B internet, C ambos).** Os técnicos de campo usam PWA no celular; se acessarem fora da rede corporativa, a publicação deixa de ser só interna e o padrão exige **WAF Cloudflare** (domínio `positivotecnologia.com.br`) e Kong ([07](07-seguranca.md)). A decisão cabe ao dono do produto com a SI e define o formulário do primeiro deploy.

## 6.3 Containerização

| Aspecto | Hoje | Padrão / alvo |
|---|---|---|
| Imagem do backend | `ubi9/python-312` (UBI 9, Python 3.12), UID 1001 | Atende |
| Imagem do frontend | *Multi-stage*: build em `ubi9/nodejs-20` e execução em `ubi9/nginx-124` (UID 1001), com `nginx.conf` autocontido (`pid` e temporários em `/tmp`, logs em stdout) | Atende |
| Usuário | Backend e frontend não-root (UID 1001) | Manter; sem `useradd` nas imagens `sclorg`, que já trazem o UID |
| Porta | Backend 8080; frontend 3000 | 8080 nos dois componentes |
| Escrita em disco | Livre | Apenas `/tmp` |
| Workers | `--workers 2` no Uvicorn | Revisar junto com o estado em memória ([09](09-escalabilidade-performance-finops.md)) |
| Dependências | Versões fixas (`==`) no backend; `pytest` e `httpx` ainda na imagem de produção | Versões fixas; dependências de teste em arquivo separado |
| Tags | Sem versionamento | `vMAJOR.MINOR.PATCH-qa` e `vMAJOR.MINOR.PATCH`; nunca `latest` em produção |
| Varredura | Não existe | `trivy` no CI (CRITICAL e HIGH) |

## 6.4 Manifestos (`k8s/`)

Estrutura exigida: `deployment.yaml`, `service.yaml`, `ingress.yaml` e `configmap.yaml` por componente. Valores iniciais **propostos** (a calibrar com teste de carga):

| Item | API | Interface (nginx) |
|---|---|---|
| Réplicas | 2 (mínimo para *rolling update* sem indisponibilidade) | 2 |
| `requests` | CPU 250m, memória 512Mi | CPU 50m, memória 64Mi |
| `limits` | CPU 1, memória 1Gi | CPU 200m, memória 128Mi |
| Probes | `readiness` em `/health/ready` (verifica o banco); `liveness` em `/health/live` | `/` |
| HPA | CPU 70%, de 2 a 4 réplicas | — |
| Rollout | `maxSurge: 1`, `maxUnavailable: 0` | idem |
| Ingress | `spec.ingressClassName: ${INGRESS_CLASS}`; **sem** bloco `tls:` (o HAProxy de borda termina o TLS); anotações `ssl-redirect: "false"` | idem; caminho `/api` aponta para a API |
| NetworkPolicy | *default-deny*; permitir entrada do controlador de ingress e saída para PostgreSQL (5432), Databricks (443) e collector OpenTelemetry (4317) | permitir entrada do ingress |
| Imagem | `${REGISTRY_INTERNAL}/${CI_PROJECT_PATH}:${APP_VERSION}` (não usar `$CI_REGISTRY_IMAGE` no deployment) | idem |
| Labels FinOps | `Environment`, `Team`, `Product`, `CostCenter` | idem |

**Hoje:** a pasta `k8s/` tem `backend-deployment`, `backend-service`, `frontend-deployment`, `frontend-service`, `configmap`, `ingress`, `hpa` (backend de 2 a 4 réplicas e frontend de 2 a 3, por CPU a 70%) e `networkpolicy` (*default-deny*, **aplicada só com `APPLY_NETWORK_POLICY=true`**, depois de a Infra confirmar o namespace do controlador de ingress e os CIDRs). `k8s/infra/resourcequota.yaml` é **referência para pedir à Infra** (o pipeline não a aplica). Todos os objetos levam as labels FinOps `Environment`, `Team` (`servicos`), `Product` (`digitaltwin`) e `CostCenter` (`1145300`, definido como padrão no `.gitlab-ci.yml`; uma variável `COST_CENTER` do projeto prevalece). O backend tem `/health/live` e `/health/ready`.

> **Importante:** para uma aplicação nova, o repositório do **Primeiro Deploy QA** já vem com `k8s/`, `.gitlab-ci.yml`, `Dockerfile`, `AGENTS.md`, `secrets.yaml.example` e as variáveis de CI. Os arquivos atuais são **rascunho de referência**. O trabalho útil é encaixar o código no skeleton: porta 8080, usuário não-root, leitura de `DB_*`, migração como `initContainer` e leitura do `AGENTS.md`.

### 6.4.1 Revisão dos manifestos e do pipeline atuais (2026-10-16, 3ª rodada)

**Corrigido nesta rodada** (e verificado, ver "Como foi validado"):

| # | Correção | Como ficou |
|---|---|---|
| 1 | **Secret** | `k8s/secrets.example.yaml` agora é um modelo válido: `metadata.name: digitaltwin-credentials` (RFC 1123), igual ao `secretRef` dos dois contêineres do backend; obrigatórios com o sentinela `troque-aqui`, opcionais com valor vazio. O pipeline aplica `kubectl apply -f $APP_SECRETS` e **reprova** se houver o sentinela em um valor (comentários do modelo não contam) |
| 2 | **Registry** | A imagem vem de `${REGISTRY_INTERNAL}/${CI_PROJECT_PATH}/{backend,frontend}:vX.Y.Z`, com `imagePullSecrets: regcred` (recriado a cada deploy com `CI_DEPLOY_USER` e `CI_DEPLOY_PASSWORD`) |
| 3 | **Promoção sem rebuild** | Build e Trivy só na tag `vX.Y.Z-qa` (publica `:vX.Y.Z`); a tag `vX.Y.Z` (manual, ambiente `prd`) implanta a **mesma** imagem |
| 4 | **Variáveis do padrão** | `KUBE_CONFIG`, `K8S_CLUSTER`, `K8S_NAMESPACE`, `APP_SECRETS`, `APP_URL_INT`, `INGRESS_CLASS`, `IMG_KUBE_BASE_TAG` (padrão `alpine/k8s`, substituído pela variável do projeto) e `ROLLOUT_TIMEOUT`; manifestos com marcadores `__BACKEND_IMAGE__`, `__FRONTEND_IMAGE__`, `__INGRESS_HOST__` e `__INGRESS_CLASS__`, trocados por `sed` |
| 5 | **Testes no CI** | Os dois testes de limitação de login passaram a usar `@requires_db`; o tempo de conexão é configurável (`DB_CONNECT_TIMEOUT`, 2 s no CI). Simulação sem banco: **10 aprovados, 8 ignorados, 0 falhas** (antes: 3 falhas) |
| 6 | **`.dockerignore`** | Na raiz (lista de permissão: só `backend` e `database/migrations`) e em `frontend_react/` (`node_modules`, `dist`, `.env*`) |
| 7 | **Cabeçalhos de segurança do nginx** | Descoberto na validação: o `add_header` de cada `location` descartava os cabeçalhos do `server`, e **a CSP não chegava ao navegador**. Agora o arquivo `nginx-security-headers.conf` é incluído no `server` e em cada `location`; confirmado com `curl` na página e em um asset (`Content-Security-Policy`, `X-Frame-Options`, `X-Content-Type-Options`) |

**Como foi validado (2026-10-16):** sintaxe YAML dos manifestos e do pipeline; execução do script de deploy com `kubectl` simulado em 4 cenários (sentinela reprova antes de qualquer chamada; tag `-qa` aplica na ordem e com a imagem `:vX.Y.Z`; tag de produção usa a mesma imagem e o host de `APP_URL_INT`; falta de `REGISTRY_INTERNAL` falha com mensagem clara); **build local das duas imagens** (backend com UID 1001, contendo só `backend/`, `database/` e `requirements.txt`, sem `.env`, `.git` nem `node_modules`; API responde `/health/live`; frontend com UID 1001 na porta 8080, `/health` e `/` com 200). **Não foi executado no GitLab real** nem aplicado em cluster.

**Corrigido na 4ª rodada (2026-10-16), validado com builds locais:**

| # | Correção | Como ficou |
|---|---|---|
| 8 | **Imagens UBI** | Backend em `ubi9/python-312` e frontend em `ubi9/nodejs-20` (build) e `ubi9/nginx-124` (execução), todos UID 1001 na porta 8080. Builds confirmados; suíte de testes executada **dentro** da imagem do backend (35 aprovados, 8 ignorados, 0 falhas); frontend com `/health`, SPA, cabeçalhos de segurança e *healthcheck* saudável |
| 9 | **Labels FinOps, HPA, NetworkPolicy, ResourceQuota** | Presentes (ver "Hoje" acima). Os 11 objetos renderizados pelo pipeline têm labels válidas e os HPAs apontam para Deployments existentes |
| 10 | **ConfigMap** | Só chaves lidas pelo código; sem `CORS_ORIGINS`, `ACCESS_TOKEN_EXPIRE_MINUTES` nem `LOGIN_RATE_LIMIT_*` |
| 11 | **Cabeçalho `Cache-Control` duplicado** nos assets | Removido o `expires` |
| 12 | **OpenTelemetry e logs JSON** | Implementados ([08](08-observabilidade.md)); dependências fixadas nas versões do padrão |
| 13 | **Encaminhamento local de `/api`** | O `nginx.conf` encaminha `/api/` ao serviço `backend` só para o uso com `docker-compose`: o nome é resolvido na requisição (variável + `resolver`), então não impede o nginx de iniciar no cluster, onde o Ingress já roteia `/api` |

**Ainda pendente:**

| # | Achado | Efeito | Ação |
|---|---|---|---|
| A | O pipeline assume que `REGISTRY_INTERNAL` e `IMG_KUBE_BASE_TAG` chegam como referência completa (host e imagem), que `KUBE_CONFIG` é um arquivo em base64 e que a imagem do deploy tem `kubectl`, `sed` e `grep` | Se a Infra entregar outro formato, o deploy falha | Confirmar os valores no repositório criado pelo Primeiro Deploy |
| B | NetworkPolicy **não aplicada por padrão**; destinos de saída abertos (`0.0.0.0/0` nas portas 5432, 443, 4317 e 4318) | Sem isolamento de rede até a Infra confirmar o namespace do ingress e os CIDRs | Definir `APPLY_NETWORK_POLICY=true` e restringir por CIDR |
| C | `ResourceQuota` não é aplicada pelo pipeline | Sem cota de namespace | Pedir à Infra junto do Primeiro Deploy |
| D | Trivy com `--exit-code 0` (não bloqueia); sem `pip-licenses`; sem estágio `logging`; `ruff check` e `ruff format --check` não verificados (sem `ruff` no ambiente de análise) | Etapas de qualidade incompletas | Bloquear em CRITICAL; acrescentar *license-scan* e `logging`; rodar o `ruff` |
| E | A rede do pod até o collector OpenTelemetry (4317) e até o Entra ID/Data Lake (443) depende de liberação de firewall | Sem telemetria exportada até liberar | Chamado de firewall no Cervello (subnet de pods, não IP de pod) |
| F | O pipeline não foi executado no GitLab real e nada foi aplicado em cluster | Risco de diferença de ambiente | Primeiro deploy em QA |

> **Importante:** para uma aplicação nova, o repositório do **Primeiro Deploy QA** já vem com `k8s/`, `.gitlab-ci.yml`, `Dockerfile`, `AGENTS.md`, `secrets.yaml.example` e as variáveis de CI. Os arquivos atuais são **rascunho de referência**; o trabalho útil é encaixar o código no skeleton (porta 8080, não-root, leitura de `DB_*`, migração como `initContainer`) e ler o `AGENTS.md`.

## 6.5 Banco de dados

- **Provisionamento:** o PostgreSQL vem no chamado do primeiro deploy (pergunta de banco). O nome do banco, do usuário e do servidor derivam da sigla e do app; só PostgreSQL. **Extensões:** nenhuma é necessária (não há vetores).
- **Conexão:** 6 chaves em `APP_SECRETS`: `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` e `DB_CONNECTION_STRING` (derivada, senha com percent-encoding). Fonte de verdade: as 5 primeiras. `DB_HOST` é sempre o CNAME `{ambiente}-cwb-postgres-{banco}.positivo.corp`.
- **Configuração no código:** `core/config.py` já aceita `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` (e `DB_SSLMODE`), com *fallback* para `POSTGRES_*` e para uma URL de conexão; a porta padrão é 5432. Restam trechos específicos do Supabase (porta 6543 e `sslmode=require` quando o host contém `supabase`, e o *fallback* de porta em `connectors/postgres_client.py`) a remover em QA.
- **Migrações:** o executor `backend/database/migrate.py` (idempotente; registra em `tb_schema_migrations`; respeita o histórico do Flyway) roda como `initContainer`, com `pg_advisory_lock`, ordenação numérica (`V1 < V78 < V100`), `statement_timeout` de 10 minutos e uma única pasta de migrações (copiada para a imagem). O esquema base `V001` está enxuto (24 tabelas) e a `V89` inclui o perfil `GERENTE`. **Validado em 2026-10-16:** PostgreSQL 15 vazio, V001 a V89 em 0,3 s, 2ª execução sem nada a aplicar, executor rodando de dentro da imagem UBI, e a API com `/health/ready` conectado. **Pendências:** (1) o *fallback* de porta 6543/5432 do Supabase continua; (2) os testes de banco vazio e de integração rodam no CI pelo job `integration_tests` (serviço `postgres:15-alpine`; simulado localmente em rede Docker com 58 testes aprovados), **mas o pipeline ainda não foi executado no GitLab real**; (3) migração pesada exige aumentar `ROLLOUT_TIMEOUT` (padrão 300 s). **Numeração:** o histórico do Flyway do banco de teste atual (Supabase) vai até a versão 88 e o executor trata essas versões como já aplicadas; por isso o perfil `GERENTE` está na `V89` (a primeira livre) e as próximas migrações devem usar `V90` ou mais. **Primeiro moderador:** banco novo não tem nenhum; crie com `MODERADOR_SENHA='...' python -m backend.database.criar_moderador --matricula <matrícula> --nome "<nome>"` (uma vez, via `kubectl exec` ou Job; a senha não vai por argumento).
- **QA e PRD** são bancos separados; os dados de QA não migram para PRD.

## 6.6 Segredos e configuração

**Segredos (nomes das chaves, em `APP_SECRETS`; valores só pela Infra):**

| Chave | Uso |
|---|---|
| `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_CONNECTION_STRING` | Banco (entregues pelo agente) |
| `JWT_SECRET` | Assinatura do JWT atual (HS384). Sai com a migração para SSO/RS256 |
| `DATABRICKS_SERVER_HOSTNAME`, `DATABRICKS_HTTP_PATH`, `DATABRICKS_ACCESS_TOKEN` | Acesso ao Data Lake |
| `ADMIN_MATRICULA`, `ADMIN_PASSWORD` | Conta administrativa inicial (a eliminar com o SSO) |
| `DEFAULT_USER_PASSWORD` | Senha padrão do primeiro acesso (a eliminar com o SSO) |
| `DATA_INGEST_API_KEY` | Chave de serviço para rotinas agendadas, se o CronJob usar HTTP (opcional) |

**ConfigMap (não sensível):** `DB_SSLMODE`, `DATABRICKS_CATALOG`, `DATABRICKS_SCHEMA`, `BATCH_SIZE`, `LOG_FORMAT`, `LOG_LEVEL`, `TRUSTED_PROXY_HOPS` (proxies confiáveis para o limitador de login) e as variáveis `OTEL_*` ([08](08-observabilidade.md)). Só entram chaves que o código realmente lê. Credenciais nunca vão para o ConfigMap.

O fluxo de entrega dos valores é por **chamado de variáveis** no Cervello (Criar Variáveis), com os nomes das chaves e **sem valores no texto**. Enquanto o `APP_SECRETS` tiver o valor `troque-aqui`, o deploy falha de propósito; a promoção para PRD é bloqueada se o escopo `prd` ainda o tiver. A **chave de serviço que esteve em texto plano no histórico do git deve ser rotacionada**.

## 6.7 CI/CD (GitLab)

- **Disparo por tag**, nunca por *push* em branch. Branch de trabalho `qa` (protegida); `main` é produção.
- **Estágios:** `build` → `test` → `deploy` → `logging`. Regras por tag: `vX.Y.Z-qa` constrói e implanta em QA; `vX.Y.Z` implanta em PRD **sem reconstruir** a imagem (a de QA é promovida).
- **Etapas de qualidade:** `ruff`, `pytest`, `pip-licenses`, `trivy` ([05](05-qualidade-codigo.md)).
- **Produção:** Merge Request `qa` → `main`; a **tag de PRD é criada pela Infra**; o job de deploy é manual e o *environment* `prd` é protegido. **Janela de mudança em PRD: segunda a quinta, 14h às 16h**; chamado no Cervello até 12h do dia útil anterior; sistema já em produção exige também **RFC no Zeev**.
- **Sucesso do deploy** é pipeline verde, mas isso não prova que a aplicação subiu: conferir o job `Application` (logs e pods) e testar um endpoint **novo** da versão.
- **Hoje:** o `.gitlab-ci.yml` segue o modelo por tag, com `lint` (`ruff` e build do frontend), `test` (sem banco), `build` e `security` (só na tag `-qa`), `deploy_qa` (automático na tag `vX.Y.Z-qa`) e `deploy_prod` (manual na tag `vX.Y.Z`, sem rebuild). O deploy cria o `regcred`, aplica o `APP_SECRETS` (recusando o sentinela `troque-aqui`), aplica os manifestos e aguarda o `rollout status`. Pendências na seção 6.4.1.

## 6.8 Continuidade: backup e recuperação de desastres (DR)

| Componente | RPO / RTO de referência (padrão corporativo) | Estratégia |
|---|---|---|
| PostgreSQL (dados próprios: usuários, técnicos, campanhas, regras, sessões, fotos) | RPO 15 min / RTO 2 h | Backup contínuo com WAL e recuperação a um ponto no tempo, **gerenciado pelo servidor do DBA**. *A confirmar com a DBA quais garantias o servidor entrega* |
| PostgreSQL (dados derivados: chamados, peças, reincidências, apuração) | Reprocessável | Recarga a partir do Data Lake e das planilhas originais; guardar as planilhas de origem fora do banco |
| API e interface | Sem estado persistente | Reimplantação a partir da imagem e do Git (RTO de minutos) |
| Cluster | Responsabilidade da plataforma | Backup de cluster (Velero) é da Infra; *a confirmar* |

**Obrigações:** runbook de restore em `Project_Docs/arquitetura/` (a criar), teste de DR **trimestral** para o que é de responsabilidade da aplicação, e alerta para falha de backup. Hoje **nenhum** dos itens está documentado.

## 6.9 Branching e estratégia de deploy

- Fluxo: `qa` (trabalho) → tag `vX.Y.Z-qa` (deploy em QA) → MR `qa` → `main` (sem apagar a branch de origem) → tag `vX.Y.Z` pela Infra (deploy em PRD).
- Estratégia de rollout: *rolling update*, com `maxSurge: 1` e `maxUnavailable: 0`.
- Correção de manifesto: **tag nova** (`v1.0.1-qa`), nunca *Retry* do pipeline.
- Antes de PRD: verificar que a mudança não exige `ALTER` em tabela de outro dono (nesse caso é chamado de scripts à DBA, aberto **antes** do MR).
