# 07 — Segurança e Proteção de Dados

> Seção 7 de 10 (`padroes-arquitetura`). Alinhada às políticas de SI (`positivo-skills-ti` v`1.41.1`: PDOCs 29012, 30272, 68067, 68303 e 68068).

## 7.1 Autenticação, SSO Microsoft e Sessão

* **Decisão confirmada (`2026-12-18`):** O Digital Twin utilizará **SSO Microsoft Entra ID (OAuth 2.0 / OIDC + MFA)** com **MSAL.js + Authorization Code Flow + PKCE** no frontend (sem client secret no navegador).
  * **Pré-requisito (Cervello — IAM):** abrir solicitação de **App Registration plataforma `Single-page application (SPA)`** (não `Web` — evita erro `AADSTS9002326`), com grupos do AD atribuídos a **App Roles** (claim `roles`), não `groups claim`.
  * **Backend:** valida tokens `RS256` contra o JWKS do Entra ID (`issuer`, `audience`, `exp`, `roles`).
* **Estado atual (Exceção transitória `E02`):** login local por matrícula/senha, JWT `HS384`, `bcrypt` cost `10`, `refreshToken == accessToken` e `SENHA_PADRAO_SISTEMA` hardcoded (valor redigido). Enquanto `E02` vigorar em QA, elevar `bcrypt` para cost `12` e bloquear autenticação local antes de publicar PRD na internet.
* **Sessão e tokens:**
  * Frontend armazena sessão em **`window.sessionStorage`** (`secureStore.ts`), limpando chaves legadas do `localStorage`.
  * Expiração por inatividade já implementada em **15 minutos** (`auditoria.py:80,225` e `useInactivityTimeout.ts:6`), aderente a `DevSeg 6.7-8`.
  * **Pendência:** impedir **sessões simultâneas** para o mesmo usuário (`DevSeg 6.3 / 6.7-6`) e garantir novo ID de sessão a cada login.

## 7.2 Matriz de Acesso (RBAC Atualizado — `c1f19cd`)

| Recurso | `PADRAO` (Técnico) | `SUPERVISOR` | `GERENTE` | `MODERADOR` |
|---|---|---|---|---|
| Ranking e painel individual | Próprio | Própria equipe / bases | **Operação global (leitura)** | Todos |
| Dashboard de Supervisão | — | Próprias bases ATP | **Todas as operações (leitura)** | Todas |
| Gestão de Usuários / Técnicos | — | Própria equipe (edição) | **Global (somente leitura)** | Todos (edição / exclusão / reset) |
| Campanhas e regras | Leitura | Leitura | Leitura | Leitura e escrita |
| Sync Databricks / Uploads `.xlsx` | — | — | — | Somente Moderador |
| Auditoria de sessões e chamados sem técnico | — | — | — | Somente Moderador |
| Foto de perfil | Própria | Própria | Própria | Qualquer |

## 7.3 Achados Críticos Atuais no Código (Correção Obrigatória — Etapa 2)

| Achado | Evidência no código atual | Risco | Correção |
|---|---|---|---|
| **API key hardcoded no frontend e configs** | `syncStore.ts:88-93`, `DataIngest/src/config.py:18-21`, `docker-compose.yml:46`, `render.yaml:51,91` | Crítico | Remover valor literal hardcoded, rotacionar chave e mediar sync/upload pelo backend autenticado (`MODERADOR`). |
| **Endpoint `/diagnostic` público + `traceback`** | `frontend_react/api/index.py:46-123` | Crítico | Descontinuar `frontend_react/api/`; nunca devolver stack trace nem `str(exc)` (`DevSeg 6.4-1/2`). |
| **Rotas abertas sem `get_current_user`** | `auth.py` (`vincular-matricula`, `verificar-tecnico`, `session/ping`, `session/end`), `dashboard.py` (`ranking`, `export/ranking/xlsx`, `tecnico/{id}/*`, `chamados-sem-tecnico`), `perfil.py`, `ingest.py` | Crítico | Aplicar `Depends(get_current_user)` + validação estrita de papel/escopo em **100%** das rotas (exceto `/health/*`). |
| **IDOR em `change-password`** | `auth.py:349` aceita `request.matricula` do body | Alto | Ignorar `matricula` do body para não-moderadores (ou exigir SSO). |
| **SQL Databricks via f-string** | `DataIngest/src/api/routes.py:264-290,351-368,419-440` | Alto | Validar formatos (datas/enums) e usar parâmetros bindados no conector Databricks. |
| **CORS aberto (`*`) com `credentials=True`** | `api/index.py:26-32`, `DataIngest/src/api/app.py:32-38` | Médio | Restringir às origens explícitas do ambiente (e origem única `/api` no Ingress). |

## 7.4 Proteção de Borda (Acesso B — Internet Pública em PRD)

Por se tratar de publicação em **Internet pública (`acesso = B`)**, exige-se (`Perímetro 6.3.1-4`, `DevSeg 6.1.ii`):

1. **Justificativa formal + análise de risco** aprovada pela SI (técnicos de campo acessam PWA em smartphones fora da VPN).
2. **Cloudflare WAF** à frente do domínio PRD: SSL/TLS **Full strict**, regras gerenciadas OWASP, bot management, proteção DDoS e **rate limiting de 100 req/min** nos endpoints de autenticação.
3. **API Gateway Kong** *(avaliar com Infra/SI na abertura)* para `rate-limiting` e cabeçalhos padronizados.
4. **QA/DEV estritamente internos** (acesso apenas rede corporativa / VPN — nunca expostos no Cloudflare).

## 7.5 OWASP Top 10 (Resumo de Mitigação)

| Risco | Controle Alvo | Estado Atual |
|---|---|---|
| A01 Broken Access Control | RBAC/escopo em 100% das rotas + App Roles | ✅ Rotas protegidas e `X-API-Key` removida na Etapa 2 *(App Roles pendente de SSO)* |
| A02 Cryptographic Failures | TLS ≥ 1.2, RS256, bcrypt ≥ 12, VaultSecrets | ⚠️ `bcrypt` cost 12, `RS256`/JWKS prontos e `DB_SSLMODE=require`; login local ativo até SSO (`E02`) |
| A03 Injection | Consultas 100% parametrizadas (PG + Databricks) | ✅ Parametrizadas na Etapa 2 |
| A04 Insecure Design | Revisão Arq + SI no Zeev | Em andamento (docs e diagramas prontos) |
| A05 Security Misconfiguration | CORS restrito, erros genéricos, headers nginx/CSP | ✅ Aplicado nas Etapas 2 e 3 (`nginx-security-headers.conf`, CORS via env, handler 500 genérico) |
| A06 Vulnerable Components | Dependências travadas (`==`), `trivy` + `pip-licenses` | ✅ `requirements.txt` fixado (`==`); `trivy`/`license-scan` no `.gitlab-ci.yml` |
| A07 Auth Failures | SSO Entra ID + MFA + sem sessões simultâneas | ⚠️ Sessão única e suporte JWKS prontos; aguardando App Reg SPA (`E02`) |
| A08 Data Integrity | Validação rígida de uploads `.xlsx` (MIME/extensão/tamanho/conteúdo) | ✅ Aplicado na Etapa 2 (`ingest.py`) |
| A09 Logging Failures | OpenTelemetry + logs JSON com `trace_id` → SIEM | ✅ Instrumentado na Etapa 2 (`observability.py`); aguardando endpoint OTel corporativo |
| A10 SSRF | Sem chamadas a URLs fornecidas pelo usuário | ✅ Atende (manter) |

## 7.6 Proteção de Dados e LGPD (`PDOC 30272` e `PDOC 68067`)

* **Inventário real de dados pessoais no banco (`V1`):**
  * `tb_colaborador` (views `tb_tecnico`/`tb_supervisor`): `matricula`, `nome_completo`, `email`, `cpf`, `celular_corporativo`, além de colunas que **precisam de revisão/minimização** (`rg`, `cnh_numero`, `cnh_categoria`, `cnh_vencimento`, `cnh_pontuacao`, `data_nascimento`, `orgao_emissor`, `endereco_atual`). Hoje `GET /tecnicos` retorna `email`, `cpf` e `celularCorporativo`.
  * `tb_sessao_acesso`: `ip_address` (considerado **dado pessoal** por `Proteção, seção 1`), `user_agent`, `dispositivo`, `navegador`.
  * `tb_foto_perfil`: imagem do colaborador (dado pessoal).
  * Clientes/detentores de chamados: sempre **PJ** (sem CPF/e-mail/telefone de cliente).
* **Ações obrigatórias:**
  1. Abrir **Mapeamento de Dados** no Cervello (`PRIVACIDADE › MAPEAMENTO DE DADOS`) para registro de base legal pelo Jurídico e aprovação do DPO.
  2. Minimizar retorno de `cpf`/dados excessivos nas APIs (e avaliar remoção de colunas não utilizadas de `tb_colaborador`).
  3. **DEV e QA:** utilizar **dados mascarados/sintéticos** (`Mascaramento 6.2.1-2`); qualquer uso de dado real fora de PRD exige **exceção formal** com prazo e controles compensatórios.
  4. **Segurança de logs:** nunca gravar tokens, senhas, CPF ou credenciais em logs/spans OTel (`DevSeg 6.4-6`).
  5. Encaminhar eventual pedido de titular para `dpo@positivotecnologia.com.br` e suspeita de incidente para `segurancadainformacao@positivo.com.br` + categoria Cervello `Privacidade De Dados (Lgpd)`.
