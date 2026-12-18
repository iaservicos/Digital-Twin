# 05 — Qualidade de Código e Princípios de Design

> Seção 5 de 10 (`padroes-arquitetura`).

## 5.1 Padrões de Projeto Adotados

* **Frontend:** separação por camadas em `frontend_react/src/` (`screens/`, `components/`, `store/` Zustand, `services/` Axios, `hooks/`, `utils/`). Estilização centralizada no SSOT `frontend_react/tailwind.config.js` (convenção local do repositório).
* **Backend:** separação em `core/` (config, db, security), `connectors/` (Databricks, Postgres), `services/` (`calculo_pontuacao.py`, ETL, planilhas) e `routes/` (FastAPI routers + Pydantic schemas).
* **Clean Code / Regras:** tipagem TypeScript e Pydantic, variáveis/funções em inglês, comunicação/comentários de negócio em português, regras de cálculo de KPI centralizadas no motor `calculo_pontuacao.py`.

## 5.2 Estratégia de Testes Atual

Hoje existem **6 arquivos de teste Python** e **0 testes automatizados de frontend** (Vitest/Playwright):

| Arquivo | Cobertura Atual |
|---|---|
| `tests/test_api.py` | Integração contra banco real (usa matrículas/bases fixas — **precisa ser isolado/parametrizado com dados sintéticos para CI**) |
| `backend_python/tests/test_chamados_sem_tecnico_audit.py` | Regras de auditoria e correção de chamados sem técnico |
| `backend_python/tests/test_multi_uf_atp_split.py` | Separação multi-UF de bases ATP |
| `backend_python/tests/test_role_gerente.py` | Regras do perfil `GERENTE` |
| `backend_python/tests/test_rone_calculo_norm.py` | Regras normalizadas de cálculo |
| `backend_python/tests/test_vercel_api_imports.py` | Paridade/imports do espelho Vercel (a remover após unificação) |

## 5.3 Gates de Qualidade na Esteira GitLab (`DevSeg 6.10.2` + `gitlab-cicd-positivo`)

Na Etapa 3, o `.gitlab-ci.yml` deve impor:

1. **Lint:** `ruff check` + `ruff format --check` (versão fixada, regras em `ruff.toml`) e `npm run build` / checagem TypeScript no frontend.
2. **Testes:** unitários isolados (sem banco) + integração com PostgreSQL 15 descartável (`service:` do GitLab), incluindo aplicação das migrations a partir de banco vazio e verificação de idempotência.
3. **Licenças:** `pip-licenses --fail-on="GPL"` (dependências críticas sem GPL).
4. **SAST obrigatório (`DevSeg 6.10.2-1 / 6.10.2-2`):** job no stage `test` bloqueando o pipeline em achados críticos/altos *(ferramenta exata a confirmar com a SI)*.
5. **Scan de Imagem:** `trivy image --severity CRITICAL,HIGH` no stage `scan` **após** o build (falhar em achados bloqueantes; sem `--exit-code 0` em produção).
6. **Revisão de MR (`DevSeg 6.10.2.1`):** todo merge na branch `qa` ou `main` exige revisão registrada de **Tech Lead** e mínimo **1 aprovador** (autor **não** aprova o próprio MR).
