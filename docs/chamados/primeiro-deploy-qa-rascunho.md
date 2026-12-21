# Rascunho — Chamado `PRIMEIRO DEPLOY QA` (Cervello)

> **Caminho no Cervello:** `INFRAESTRUTURA DE TI › DEPLOY EM SISTEMAS › PRIMEIRO DEPLOY › PRIMEIRO DEPLOY QA`
> **Título:** `PRIMEIRO DEPLOY QA - digitaltwin`
> **Regras de preenchimento:** responda após o `R:`, **sem apagar perguntas nem os códigos `[xxx]` e sem mudar a ordem**. Todos os campos do rascunho foram confirmados em `2026-12-21`.

| # | Código | Resposta sugerida |
|---|---|---|
| 0 | `[container_247]` | Sim |
| 1 | `[ia]` | Não (não utiliza LLM, RAG nem embeddings) |
| 2 | `[dept]` | `ser` |
| 3 | `[app]` | `digitaltwin` |
| 4 | `[componentes]` | `app` (linha 1) / `api` (linha 2) *(backend unificado já incorporando ingestão Databricks)* |
| 5 | `[acesso]` | **B** (Internet pública em PRD — técnicos acessam PWA sem VPN; **QA permanece interno/VPN**) |
| 6 | `[url]` | `digitaltwin.positivotecnologia.com.br` *(QA será gerado como `qa-digitaltwin.positivotecnologia.com.br`)* |
| 7 | `[ambiente]` | A (QA) |
| 8 | `[dev_emails]` | `marcioe@positivo.com.br` *(somente Marcio da Silva Eduardo)* |
| 9 | `[secrets]` | **Somente os NOMES das chaves (nunca valores):** `DATABRICKS_SERVER_HOSTNAME`, `DATABRICKS_HTTP_PATH`, `DATABRICKS_ACCESS_TOKEN`, `JWT_SECRET` *(transitório até SSO)*, `DEFAULT_USER_PASSWORD` *(transitório até SSO)*. *(As 6 chaves `DB_*` são criadas pelo próprio agente do Primeiro Deploy).* |
| 10 | `[banco]` | Sim (PostgreSQL) |
| 11 | `[extensoes]` | Nenhuma (`vector` e `timescaledb` não são necessárias) |
| 12 | `[powerbi]` | **Sim** (criar usuário só-leitura para consumo pelo Power BI) |
| 13 | `[descricao]` | Ver texto abaixo |

## Texto sugerido para `[descricao]`

Digital Twin (módulo Brilha+): plataforma da área de Serviços (`ser`) para acompanhamento de desempenho de cerca de 300 colaboradores (técnicos de campo, supervisores, gerentes e moderadores). Iniciativa já cadastrada e autorizada no InovaTrack (escopo compartilhado). Centro de custo: `1145300`. Responsável técnico/owner: Marcio da Silva Eduardo (`marcioe@positivo.com.br`). Gestora aprovadora Zeev: Mikaela Nogueira (`mikaelan@positivo.com.br`).

Topologia mono com 2 componentes: `app` (React 18 + Vite servido por nginx UBI 9, UID 1001, porta 8080, módulo Brilha+ em `/brilha-mais/` preparado para múltiplos módulos no mesmo host) e `api` (FastAPI Python 3.12 UBI 9, UID 1001, porta 8080, consolidando negócio, ingestão Databricks já autorizada e cálculo de KPIs). O ingress roteia `/api` e `/health` para `api:8080` e `/` para `app:8080` no mesmo host.

Banco PostgreSQL (schema `public`, sem extensões), criado pela aplicação via `initContainer` de migrations (`V1` a `V7` + tabelas consolidadas na Etapa 2). Autenticação alvo: SSO Microsoft Entra ID (MSAL.js + PKCE + App Registration SPA). Observabilidade: OpenTelemetry apontando para `grpc-collector-cjb-otel.positivo.corp:4317` com logs JSON (`trace_id`). PRD terá acesso pela Internet (WAF Cloudflare a ser configurado em chamado próprio); QA permanece interno/VPN.

## Pontos obrigatórios após abrir este chamado (`v1.41.1`)

1. **Segredos apenas pelo VaultSecrets (`https://vaultsecrets.positivo.corp`):** após receber o repositório `ser-digitaltwin`, **não** abra chamado de "Criar Variáveis" com valores nem cole secrets no chat/e-mail. Peça inclusão/alteração no **VaultSecrets** (QA e, depois, PRD separado — mín. 16 chars com maiúscula, minúscula, número e especial).
2. **Chamados complementares em paralelo / antes de PRD:**
   * **Zeev (Arquitetura + SI)** + **Esteira de SI** (`projetos.si@positivo.com.br`) com os docs de `docs/` e diagramas renderizados.
   * **App Registration SPA no Entra ID** (`SERVIÇOS DE SEGURANÇA DA INFORMAÇÃO... › GOVERNANÇA DE IDENTIDADE (IAM) › SSO...`).
   * **Mapeamento de Dados (LGPD)** (`PRIVACIDADE › MAPEAMENTO DE DADOS`).
   * **Cloudflare WAF** para PRD (`INFRAESTRUTURA DE TI › CLOUD COMPUTING › SERVIÇOS CLOUDFLARE (CDN) › Configurar Web Application Firewall`).
   * **Regras de firewall** para saída dos pods (`Databricks`, `Entra ID`, `DB_HOST`) — janela própria (até seg 16h → ter; até qua 16h → qui).
