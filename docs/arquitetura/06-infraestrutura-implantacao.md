# 06 — Infraestrutura e Implantação

> Seção 6 de 10 (`padroes-arquitetura`). Alinhado a `k8s-positivo`, `gitlab-cicd-positivo`, `seguranca-positivo` e `positivo-skills-ti` v`1.41.1`.

## 6.1 Ambientes

| Ambiente | Onde | Acesso | Banco / Segredos |
|---|---|---|---|
| **Desenvolvimento (Local)** | Máquina local via `docker-compose.dev.yml` (`frontend :3001`, `backend :8081`, `data_ingest :8001` → unificado na Etapa 2) | Localhost | `.env` local (fora do Git); migrar de Supabase para PG local/mascarado |
| **QA** | **Kubernetes corporativo** (`kube-*`), namespace `ser-digitaltwin` | **A — Somente rede interna / VPN** (`qa-digitaltwin.positivotecnologia.com.br`) — **nunca publicado na internet** (`Perímetro 6.3.1-5`) | PostgreSQL QA (Primeiro Deploy) + `APP_SECRETS` escopo `qa` (via **VaultSecrets**) |
| **Produção (PRD)** | **Kubernetes corporativo** (`kube-*`), namespace `ser-digitaltwin` | **B — Internet pública** (`digitaltwin.positivotecnologia.com.br`) via **Cloudflare WAF** + Ingress nginx | PostgreSQL PRD (nasce **vazio**!) + `APP_SECRETS` escopo `prd` (via **VaultSecrets**) |

## 6.2 Topologia no Kubernetes (Mono: `ser-digitaltwin`)

* **Repositório GitLab e namespace K8s:** **`ser-digitaltwin`** (grupo `positivo-corp`, sem prefixo `ia-`).
* **Componentes declarados no Primeiro Deploy (`[componentes]`):**
  * `app` — Frontend React/PWA (build estático em `ubi9/nginx-124`, UID `1001`, porta `8080`, logs em `stdout`/`stderr`, `pid` e temporários em `/tmp`).
  * `api` — Backend FastAPI unificado (`ubi9/python-312`, UID `1001`, porta `8080`, `/health/live` e `/health/ready`).
* **Roteamento (Ingress `INGRESS_CLASS=nginx`):** mesma origem/host — `/api` e `/health` encaminhados ao Service `api:8080`; `/` ao Service `app:8080`, que serve o módulo atual em **`/brilha-mais/`** (permitindo adicionar futuros módulos do Digital Twin sob `/<modulo>/` sem novo DNS/WAF/App Registration).
* **Redirect URI SSO Entra ID:** `https://qa-digitaltwin.positivotecnologia.com.br/brilha-mais/` (QA) e `https://digitaltwin.positivotecnologia.com.br/brilha-mais/` (PRD).
* **Recursos e resiliência:** `resources.requests` e `resources.limits` explícitos em todos os containers, `readinessProbe` + `livenessProbe`, HPA (`2–4` réplicas em PRD), `NetworkPolicy` *default-deny* e labels FinOps.
* **Banco PostgreSQL:** provisionado **no mesmo chamado** de `PRIMEIRO DEPLOY QA` (6 chaves `DB_*` injetadas em `APP_SECRETS`, sem chamado separado com DBA). Todas as tabelas ficam no **schema `public`**, criadas via `initContainer` / Job de migration antes do rollout (`ROLLOUT_TIMEOUT` ajustado se necessário).

## 6.3 Mapeamento de Comunicações (`DevSeg 6.1.ii` — Obrigatório para Acesso B Internet)

| Origem | Destino | Protocolo / Porta | Finalidade | Ambiente |
|---|---|---|---|---|
| Navegador / PWA (Internet) | Cloudflare WAF | HTTPS / TLS ≥ 1.2 (443) | Borda pública PRD (OWASP, DDoS, rate limit 100/min em auth) | PRD |
| Cloudflare WAF | Ingress nginx (K8s Positivo) | HTTPS / TLS *Full strict* (443) | Encaminhamento para `app` (`/`) e `api` (`/api`) | PRD |
| Rede Interna / VPN | Ingress nginx (K8s QA) | HTTPS / TLS ≥ 1.2 (443) | Acesso exclusivo de homologação/testes | QA |
| Navegador / SPA | `login.microsoftonline.com` | HTTPS (443) | Autenticação SSO Entra ID (Authorization Code + PKCE) | QA / PRD |
| Pod `api` | `login.microsoftonline.com` | HTTPS (443) | Download de chaves públicas JWKS para validar tokens `RS256` | QA / PRD |
| Pod `api` | PostgreSQL corporativo (`DB_HOST`) | TCP 5432 (TLS) | Leitura/escrita de dados, sessões e migrations no schema `public` | QA / PRD |
| Pod `api` | Databricks SQL Warehouse (`datalake_prod`) | HTTPS (443) | Extração de `indicadores_servicos` (acesso autorizado) | QA / PRD |
| Pod `api` | `grpc-collector-cjb-otel.positivo.corp` | OTLP gRPC (4317) | Traces, métricas e logs estruturados | QA / PRD |

> **Atenção a Firewall (`Perímetro 6.3.4-D`):** regras de firewall (ex.: saída do pod para Databricks, Entra ID ou banco) têm **janela própria** (pedido até segunda 16h → terça; até quarta 16h → quinta, com GMUD), separada da janela de deploy!

## 6.4 CI/CD GitLab (Tag-Driven) e VaultSecrets

* **Branching:** `qa` (integração, protegida) e `main` (produção). Push em branch **não** faz deploy.
* **Tags:** `vX.Y.Z-qa` → build (sem sufixo `-qa`), test, **SAST**, `license-scan`, `trivy` scan e deploy automático em QA; `vX.Y.Z` → promove a **mesma imagem** já validada em QA para PRD (`when: manual`, **sem rebuild**).
* **Registry:** `registry.positivolabs.com.br:5000` (Secret `regcred`).
* **Segredos (`APP_SECRETS`):** preenchidos **exclusivamente** via **`https://vaultsecrets.positivo.corp`** (mín. 16 chars com maiúscula, minúscula, número e especial; **nunca** em chamados ou no chat). Valores-sentinela `troque-aqui` bloqueiam propositalmente o deploy (especialmente em PRD).
* **Janela e Governança de PRD:** segunda a quinta, **14h às 16h** (chamado Cervello `Deploy Em Produção - Ci/Cd` + **RFC no Zeev** para mudanças após o go-live; abertos até 12h do dia útil anterior; aprovação do gestor até 12h do dia). Na promoção inicial (`PRIMEIRO DEPLOY PRD`), a Infra aprova o MR `qa → main` e cria a tag `vX.Y.Z`.
