# 00 — Exceções Formais e Pendências de Conformidade

Registro de desvios temporários frente ao padrão corporativo da Positivo Tecnologia (`positivo-skills-ti` v`1.41.1`), cada um com justificativa, mitigação, plano e gatilho de encerramento. Revisado em `2026-12-18`.

| ID | Exceção | Gatilho de encerramento |
|---|---|---|
| **E01** | PostgreSQL hospedado no Supabase (e frontend/backend de teste em Vercel/Render) | Antes de qualquer carga de dados reais em PRD e antes do go-live no Kubernetes corporativo |
| **E02** | Autenticação local transitória (matrícula/senha + JWT) enquanto o App Registration SSO Entra ID é provisionado | Antes do deploy em **PRD** (meta: SSO ativo e validado em **QA**) |
| **E03** | ~~Imagens Docker fora do padrão UBI 9 / rodando como `root`~~ — **encerrada na Etapa 3** | Encerrada em `feat/etapa-3-k8s-gitlab-ci` (build UBI 9 validado) |

## E01 — Ambientes Provisórios Fora da Stack (Supabase, Vercel e Render)

* **Descrição:** O ambiente atual de validação (`feat-backend-python-vercel`) utiliza Vercel (frontend + serverless mirror `frontend_react/api/`), Render (`backend_python` e `DataIngest`) e PostgreSQL no Supabase (pooler externo em nuvem).
* **Risco:** Serviços fora da stack aprovada e hospedagem fora do Brasil (transferência internacional — `Proteção 6.11`).
* **Mitigação:** A branch `feat-backend-python-vercel` fica congelada; a adequação Positivo ocorre em branches separadas (`qa` / `feat/etapa-*`) visando migração completa para o Kubernetes corporativo + PostgreSQL provisionado pelo `PRIMEIRO DEPLOY QA`.
* **Plano:** Encerrar no go-live da Etapa 3/Fase B (desligando Vercel, Render e Supabase após validação em PRD na Positivo).

## E02 — Autenticação Local Transitória (JWT) até Entrega do SSO Entra ID

* **Descrição:** Hoje o login usa matrícula e senha (`SENHA_PADRAO_SISTEMA` em `core/security.py`), **JWT `HS384`** (`PyJWT`), **`bcrypt` cost 10** e `refreshToken == accessToken`.
* **Decisão confirmada (`2026-12-18`):** O sistema adotará **SSO Microsoft Entra ID (OAuth 2.0 + MSAL.js + PKCE + App Registration SPA + App Roles + MFA)**.
* **Risco:** Enquanto o SSO não estiver ativo, login local + `HS384` + `bcrypt < 12` geram apontamento automático da SI (agravado por **acesso B — Internet pública** em PRD).
* **Mitigação imediata (Etapa 2):** Elevar `bcrypt` para cost `12` (ou desabilitar auth local em PRD), fechar todas as rotas sem autenticação, bloquear sessões simultâneas, manter expiração de 15 min de inatividade e **não expor PRD à internet sem SSO ativo + aprovação da SI**.
* **Plano:** Abrir chamado de **App Registration SPA** no Cervello (`GOVERNANÇA DE IDENTIDADE (IAM)`), integrar MSAL.js + validação JWKS (`RS256`) na API e encerrar E02 antes da virada para PRD.

## E03 — Dockerfiles Fora do Padrão UBI 9 / Root (ENCERRADA na Etapa 3)

* **Resolução:** `backend/Dockerfile` (`registry.access.redhat.com/ubi9/python-312`) e `frontend_react/Dockerfile` (multi-stage `ubi9/nodejs-20` → `ubi9/nginx-124`, servindo módulo em `/brilha-mais/`) atualizados para **UID `1001` não-root** na porta **`8080`**, com `nginx.conf` self-contained, `/tmp` gravável e cabeçalhos de segurança + CSP para Entra ID.

## Correções Obrigatórias (Sem Exceção — Etapa 2)

Não admitem exceção formal e **precisam ser corrigidas antes de subir para QA**:

1. Remover `DATA_INGEST_API_KEY` hardcoded (valor literal redigido) do frontend (`syncStore.ts`), `DataIngest/src/config.py`, `docker-compose.yml` e `render.yaml` (e rotacionar a chave no ambiente de origem).
2. Descontinuar o espelho `frontend_react/api/` (que expõe `GET /api/v1/diagnostic` sem auth, `allow_origins=["*"]` e `traceback.format_exc()` em respostas HTTP 500).
3. Exigir `Depends(get_current_user)` + validação RBAC em **todas** as rotas de `dashboard.py`, `perfil.py`, `ingest.py` e `auth.py` (especialmente `POST /auth/vincular-matricula`, `verificar-tecnico`, `export/ranking/xlsx` e validação de `matricula` em `change-password`).
4. Parametrizar as queries Databricks em `DataIngest/src/api/routes.py` (remover f-string com `.replace("'", "''")`).
5. Remover exposição de `str(exc)` em respostas HTTP 500 e restringir `CORSMiddleware` às origens do ambiente.
6. Remover DDL em runtime (`alertas.py` e `postgres_client.py`), consolidando todas as tabelas em migrations versionadas no schema `public`.

## Pendências a Confirmar com Áreas Corporativas

| Pendência | Área |
|---|---|
| Confirmação do **Centro de Custo `1145300`** e demais responsáveis (owner: `marcioe@positivo.com.br`) | ~~Confirmado~~ (`1145300` vigente; aprovadora Zeev: `mikaelan@positivo.com.br`) |
| Confirmação do domínio PRD (`digitaltwin.positivotecnologia.com.br`) + **WAF Cloudflare** | ~~Domínio confirmado~~ · **WAF Cloudflare** pendente (Infra / SI / Perímetro) |
| **Mapeamento de Dados (LGPD)** + base legal (`tb_colaborador`, `ip_address`) e regra de **mascaramento em QA** | Privacidade / DPO / Jurídico |
| **App Registration SPA** no Entra ID + grupos AD para App Roles (`PADRAO`, `SUPERVISOR`, `GERENTE`, `MODERADOR`) | SI / IAM |
| Definição da **ferramenta SAST** homologada no GitLab CI (`DevSeg 6.10.2`) e se o app entra como "alto valor" (pentest) | SI (`projetos.si@positivo.com.br`) |
| TLS no **collector OpenTelemetry** (`grpc-collector-cjb-otel.positivo.corp:4317`) e retenção oficial de logs/SIEM | Infra / SI |
| **RPO/RTO** garantidos e política de backup/PITR do PostgreSQL corporativo | DBA / Infra |
| **CA interna `.pem`** (se necessário TLS para hosts `*.positivo.corp`) | Infra |
