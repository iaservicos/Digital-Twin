# 10 — Evolução e Governança Arquitetural

> Seção 10 de 10 (`padroes-arquitetura`).

## 10.1 Roadmap de Adequação e Deploy

| Etapa / Branch | Entregas Principais | Critério de Saída |
|---|---|---|
| **Etapa 1 — `feat/etapa-1-doc-arquitetura` (atual)** | `docs/` oficial (`adequacao-app.md`, seções `00–10`, 2 `.puml`, rascunho Cervello), separação `docs/` vs `docsMarcio/` | Revisão aprovada pelo responsável e merge na branch `qa` |
| **Etapa 2 — `feat/etapa-2-codigo-seg-otel`** | Unificar `DataIngest` no backend + remover `frontend_react/api/`; eliminar `DATA_INGEST_API_KEY` hardcoded e `/diagnostic`; RBAC/auth em 100% das rotas; parametrizar SQL Databricks; CORS + erros genéricos; consolidar migrations `public`; `/health/live` e `/health/ready`; **OpenTelemetry** + logs JSON; preparar **SSO Entra ID** (MSAL.js + PKCE + JWKS); fixar `requirements.txt` (`==`); atualizar `README.md` | Build, lint, testes e **Docker local** validados |
| **Etapa 3 — `feat/etapa-3-k8s-gitlab-ci`** | Dockerfiles **UBI 9** multi-stage não-root (UID 1001, porta `8080`, nginx estático no front); manifests `k8s/` + `NetworkPolicy` + FinOps; `secrets.yaml.example`; `.gitlab-ci.yml` com **SAST**, `ruff`, `pytest`, `pip-licenses`, `trivy` | Build UBI local verde + `trivy`/`ruff` limpos |
| **Fase B — Submissão e QA GitLab** | Renderizar `.svg`/`.png`; abrir **Zeev (Arq + SI)** + **Esteira de SI** + **Mapeamento LGPD** + **App Reg SPA** + **`PRIMEIRO DEPLOY QA`** (Cervello, em paralelo); subir via MR com revisão de Tech Lead para `qa` no GitLab; preencher `APP_SECRETS` via **VaultSecrets**; validar tag `vX.Y.Z-qa` | QA funcional com **SSO** e OTel ativo; `E01`/`E02`/`E03` encaminhadas |
| **Go-Live PRD** | Parecer **Aprovado** (Arq + SI) + **Cloudflare WAF** + **mapeamento de comunicações** validado + **`PRIMEIRO DEPLOY PRD`** (Cervello) + janela **seg–qui 14h–16h** (MR `qa → main` + tag `vX.Y.Z` pela Infra) | Operação em PRD; desligar Vercel/Render/Supabase |

## 10.2 Registros de Decisão Arquitetural (ADRs)

| ID | Decisão | Status | Justificativa / Trade-off |
|---|---|---|---|
| **ADR-001** | **Unificar `DataIngest` e `backend_python` em um único backend (`api`)** | Aceita (`2026-12-18`) | Elimina segredo no navegador, código duplicado e 3º container. Cargas pesadas monitoradas via OTel; evoluir para CronJob se necessário. |
| **ADR-002** | **Descontinuar espelho Vercel (`frontend_react/api/`) na adequação** | Aceita | Elimina drift entre `main.py` e `index.py` e fecha a superfície `/diagnostic` pública. |
| **ADR-003** | **Slug `ser-digitaltwin` (topologia mono: `app` + `api`)** | Aceita (`2026-12-18`) | Aderente à `nomenatura`/`nomenclatura-positivo` (`ser` = Serviços; sem `ia-`). |
| **ADR-004** | **Acesso B — Internet pública em PRD (com Cloudflare WAF)** | Aceita (`2026-12-18`) | Técnicos de campo acessam PWA fora da VPN. QA/DEV permanecem **internos/VPN**; exige análise de risco SI e WAF. |
| **ADR-005** | **SSO Microsoft Entra ID (MSAL.js + PKCE + App Reg SPA + MFA)** | Aceita (`2026-12-18`) | Requisito obrigatório da SI (`DevSeg 6.1.xiv`); auth local permanece apenas como `E02` em QA. |
| **ADR-006** | **PostgreSQL corporativo (schema `public`)** | Aceita | Substitui Supabase (`E01`) antes de PRD; compatível com o usuário restrito do Primeiro Deploy. |
| **ADR-007** | **API em `/api` no mesmo host do frontend (`app`)** | Aceita | Origem única, menos chamados DNS/CORS e Redirect URI simples no Entra ID. |
| **ADR-008** | **Separação `docs/` (oficial Git) vs. `docsMarcio/` (local `.gitignore`)** | Aceita (`2026-12-18`) | Preserva planilhas/relatórios operacionais fora do repositório e mantém `docs/` limpo para a esteira Positivo. |
| **ADR-009** | **Tailwind CSS mantido via `tailwind.config.js` (SSOT local)** | Aceita | Convenção estabelecida no repositório; preserva identidade visual e semântica já homologadas. |
| **ADR-010** | **Branch `qa` no GitHub isolada de `feat-backend-python-vercel`** | Aceita (`2026-12-18`) | Garante zero impacto no ambiente atual do Vercel/Render durante toda a transição para o GitLab. |

## 10.3 Governança Pós-Go-Live

* **Mudanças em produção:** chamado no Cervello (`Deploy Em Produção - Ci/Cd`) **+** **RFC no Zeev** (abertos até 12h do dia útil anterior; aprovação do gestor até 12h do dia; janela **seg–qui, 14h–16h**).
* **Revisão de código:** todo merge passa por MR com **revisão registrada de Tech Lead** e sem autoaprovação (`DevSeg 6.10.2.1`).
* **Evolução:** novos KPIs, novas fontes de dados ou uso futuro de IA exigirão reavaliação do **Tier**, dos diagramas e do **questionário de SI / LGPD**.
