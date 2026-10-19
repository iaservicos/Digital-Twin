# Backlog de Conformidade Técnica, Segurança e QA

> **Projeto:** Digital Twin — módulo Brilha+
> **Branch de validação:** `ser-digitaltwin-positivo`
> **Escopo:** itens de arquitetura, segurança e governança para chegar a QA e produção no padrão Positivo.
> **Revisão 2026-10-19 (10ª):** lint do backend corrigido (ruff fixado) e validação de upload implementada; **9ª:** sem matrícula privilegiada por código (proteção da `72916` removida; moderador fora do cálculo de campanhas por perfil; primeiro moderador criado por script); limitador de login pelo IP do último proxy confiável; job `integration_tests` com PostgreSQL real; testes sem pessoa real. ✅ = resolvido no código. Exceções em [00-excecoes.md](00-excecoes.md); infraestrutura em [06](06-infraestrutura-implantacao.md), seção 6.4.1.

Prioridade: **P0** bloqueia a submissão · **P1** exigida antes do deploy em QA · **P2** antes de PRD · **P3** melhoria.

## 1. Segurança, autenticação e criptografia

| Item | Situação atual | Meta | Prio |
| :--- | :--- | :--- | :---: |
| ✅ Autenticação nas rotas | 45 de 51 operações exigem Bearer; públicas: login, `health`, `health/live`, `health/ready`, `version` e `session/end` | Manter; cobrir com testes de 401 e 403 | — |
| ✅ Autorização por escopo | Técnico só o próprio; supervisor só a equipe; gerente, coordenador, administrador e moderador leem toda a operação | Manter | — |
| ✅ **Escrita em cadastros** | `POST/PUT /tecnicos` só para moderador ou supervisor identificado. Antes, qualquer autenticado criava contas e podia sobrescrever senhas | Manter; **conferir nos dados** se houve criação ou alteração indevida | — |
| ✅ **Regra do gerente** | Leitura de toda a operação (painel, listas, bases, ranking completo), **sem escrita**; testes cobrem leitura e bloqueio de escrita | Manter | — |
| ✅ Secret, CSP, esquema base, defaults Databricks | Secret válido e aplicado; CSP entregue; `V001` com 24 tabelas; sem defaults de infraestrutura | Manter | — |
| **Chave de serviço no histórico do git** | Removida do código; segue em commits antigos | **Rotacionar**; apagar o arquivo local `docs/variaveis_ambiente_deploy.md` | **P0** |
| ✅ `GET /supervisores` e CPF | Restrito a moderador, gerente, coordenador, administrador e supervisor identificado; CPF só para o moderador. CPF de técnicos oculto para gerente, coordenador e administrador | Manter | — |
| **Tela do gerente** | Implementada (17 arquivos, helper `utils/perfil.ts`); compila; Configurações segue restrita; **sem validação visual** | Validar com um usuário gerente | **P1** |
| ✅ Cadastro de gerente pela tela | `V89` inclui `GERENTE` no enum; a tela oferece o perfil; validado com banco real | Manter | — |
| Limitador de login | ✅ IP do último proxy confiável (`TRUSTED_PROXY_HOPS`, padrão 1); entradas forjadas do `X-Forwarded-For` e o `X-Real-IP` do cliente são ignorados (9 testes). **Segue em memória, por processo** (2 workers × 2 réplicas elevam o limite efetivo) | Limite também no ingress ou no banco; confirmar com a Infra que o ingress acrescenta o `X-Forwarded-For` | P2 |
| CORS | Só `localhost`, fixo no código | Origens do ambiente por configuração (com `/api` no mesmo host, pode ser dispensável) | P1 |
| Roteadores duplicados | 44 caminhos fora de `/api/v1` | Somente `/api/v1` | P1 |
| ✅ Validação de upload | `/ingestion/upload` confere a extensão (`.xlsx`, `.xls`, `.csv`), lê em blocos com limite de tamanho (`UPLOAD_MAX_MB`, padrão 25 MB; 413 acima), confere a assinatura do arquivo, sanitiza o nome e não devolve o texto das exceções internas. A rota segue exigindo moderador ou chave de serviço. 18 testes | Manter | — |
| `POST /auth/session/end` público | Aceita qualquer `idSessao` | Documentar a decisão e garantir identificador imprevisível | P2 |
| ✅ Matrícula fixa em regras e testes | Nenhuma matrícula é mais privilegiada ou protegida por código: removidos o bloqueio de inativar e excluir (backend e tela), a promoção da `V78` e a matrícula real dos testes. O moderador não atende chamados e não é participante: a exclusão dele do cálculo de campanhas agora é **por perfil** (`role` `MODERADOR`), não por matrícula (coberto por teste com banco real). O **primeiro moderador** de um banco novo é criado por `python -m backend.database.criar_moderador` (senha em `MODERADOR_SENHA`; recusa matrícula existente; troca de senha no primeiro acesso). A tela segue impedindo excluir conta com perfil `MODERADOR`, por perfil | Rodar o script uma vez no primeiro deploy; avaliar a regra "não excluir o último moderador ativo" | P3 |
| **JWT** | HS384 (simétrico), PyJWT | RS256 ou EdDSA; `python-jose` ou validação via JWKS | P2 |
| **Hash de senha** | bcrypt custo 10 | Custo ≥ 12 (enquanto houver senha local) | P2 |
| **Provedor de identidade** | Login local por matrícula e senha | **SSO Microsoft (Entra ID)**: SPA, MSAL.js, PKCE, App Roles; eliminar `ADMIN_*` e `DEFAULT_USER_PASSWORD` | P2 (QA com SSO) |

## 2. Infraestrutura e conteinerização

| Item | Situação atual | Meta | Prio |
| :--- | :--- | :--- | :---: |
| ✅ **Imagens UBI, não-root, porta 8080** | `ubi9/python-312`, `ubi9/nodejs-20` e `ubi9/nginx-124`, UID 1001; builds e execução validados | Manter | — |
| ✅ Dependências com versão fixa | `requirements.txt` com `==` (inclui OpenTelemetry) | Separar `pytest` e `httpx` | P3 |
| ✅ Health checks | `/health/live`, `/health/ready` | Manter | — |
| ✅ Secret, registry interno, promoção sem rebuild, variáveis do padrão | Validados com `kubectl` simulado | Confirmar os formatos com a Infra | — |
| ✅ **Labels FinOps, HPA, ConfigMap limpo** | Em todos os objetos; HPA de 2 a 4 (backend) e de 2 a 3 (frontend); ConfigMap só com chaves lidas pelo código | Centro de custo `1145300` definido | — |
| ✅ Testes sem banco no CI | `@requires_db`, `conftest.py` com `JWT_SECRET` de teste, `DB_CONNECT_TIMEOUT`; no contêiner: 35 aprovados, 8 ignorados, 0 falhas | Manter | — |
| ✅ Esquema base, executor, `.dockerignore`, banco no CI | `V001` enxuto; `migrate.py` com lock; job `integration_tests` roda migrações do zero, a 2ª execução e os testes de banco em um serviço `postgres:15-alpine` (simulado em rede Docker: 58 aprovados, 0 ignorados) | Remover o *fallback* de porta do Supabase; **rodar o pipeline no GitLab real** | P2 |
| **NetworkPolicy** | Pronta, mas aplicada só com `APPLY_NETWORK_POLICY=true`; destinos de saída abertos | Confirmar com a Infra o namespace do ingress e os CIDRs; ligar | **P1** |
| **ResourceQuota** | Referência em `k8s/infra/resourcequota.yaml` | Pedir à Infra junto do Primeiro Deploy | P1 |
| **Variáveis do cluster** | Formatos de `REGISTRY_INTERNAL`, `IMG_KUBE_BASE_TAG`, `KUBE_CONFIG` e `APP_URL_INT` assumidos | Confirmar no repositório do Primeiro Deploy | **P1** |
| **Drivers PostgreSQL** | `psycopg2-binary` e `psycopg` juntos | Um só | P3 |
| **Estado em memória** | `task_progress` do upload e limitador de login; `--workers 2` | Persistir no PostgreSQL | P2 |

## 3. Observabilidade, orquestração e CI/CD

| Item | Situação atual | Meta | Prio |
| :--- | :--- | :--- | :---: |
| ✅ **OpenTelemetry e logs JSON** | Traces e métricas OTLP (ativados por `OTEL_EXPORTER_OTLP_ENDPOINT`), logs JSON com `trace_id`, `X-Trace-Id`, erro 500 estruturado; validado em contêiner | Manter | — |
| ✅ Pipeline por tag | `lint`, `test`, `build`, `security`, `deploy_qa` e `deploy_prod` | Ver itens abaixo | — |
| **Rede até o collector** | O pod precisa alcançar `grpc-collector-cjb-otel.positivo.corp:4317` | Chamado de firewall no Cervello (subnet de pods) | **P1** |
| **Dashboards, alertas e métricas de negócio** | Não criados | Dashboards RED/USE e de negócio; alertas de baseline | P2 |
| ✅ **Lint** | `ruff.toml` com as regras clássicas (`E4`, `E7`, `E9`, `F`) e `ruff==0.17.1` fixado no CI; os 35 achados foram corrigidos e os 18 arquivos reformatados. `ruff check` e `ruff format --check`: sem achados, também no contêiner Linux. A suíte completa (77 testes, banco real) confirmou que o comportamento não mudou | Manter | — |
| **Qualidade no pipeline** | Trivy com `--exit-code 0`; sem `pip-licenses` no pipeline (as dependências não têm GPL) e sem estágio `logging` | Trivy bloqueando CRITICAL; acrescentar *license-scan* e `logging` | P1 |
| **Skeleton do Primeiro Deploy** | O repo novo traz `k8s/`, CI e `AGENTS.md` próprios | Encaixar o código no skeleton; os arquivos atuais são referência | P1 |
| **Instruções para ferramentas de IA** | `.agents/` | `CLAUDE.md` curto (menos de 60 linhas) e `agent_docs/` | P3 |

## 4. Dados e governança

| Item | Situação atual | Meta | Prio |
| :--- | :--- | :--- | :---: |
| Banco do ambiente | Supabase (teste, dados fictícios) | PostgreSQL do Primeiro Deploy antes de dado real ([E01](00-excecoes.md)) | P2 |
| Acesso ao Data Lake | Token de acesso por variável; mecanismo corporativo não confirmado | Confirmar com Governança de Dados e SI; solicitar acesso **mascarado ou filtrado** | P2 |
| Retenção e expurgo | Não definidos | Política por tipo de dado (técnicos, sessões, chamados, fotos) | P2 |
| CPF dos técnicos | Persistido em `tb_tecnico` | Confirmar necessidade; se mantido, proteger e restringir acesso | P2 |
| Texto livre dos chamados | Pode conter dado pessoal incidental | Avaliar mascaramento ou limitar a exibição | P3 |

## 5. Documentação e continuidade

| Item | Situação atual | Meta | Prio |
| :--- | :--- | :--- | :---: |
| Diagramas renderizados | Fontes `.puml` prontas | Gerar `.svg` e `.png` ([diagramas](../diagramas/README.md)) | **P1** |
| Responsáveis e decisões em aberto | Campos *a preencher* | Preencher em [01](01-informacoes-projeto.md) e [00](00-excecoes.md) | P1 |
| Descrição dos endpoints | Muitas descrições vêm do nome da função | Escrever *docstrings* no formato canônico | P2 |
| RPO, RTO e runbook de restore | Não documentados | Confirmar com a DBA; escrever o runbook; agendar teste de DR trimestral | P2 |
| Teste de carga | Não realizado | 300 usuários e sincronização concorrente | P2 |
| Questionário de SI | Rascunho em [adequacao-app.md](../adequacao-app.md) | Respostas finais prontas ao abrir o processo | P1 |
