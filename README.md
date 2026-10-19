# 🌟 Plataforma Digital Twin - Programa Brilha+

> **Sistema Corporativo de Gestão de Desempenho Técnico, Gamificação e Ingestão de Dados Databricks**  
> *Positivo Tecnologia — Operações de Campo e Assistência Técnica (ATP)*  
> *Branch Oficial de Validação de Comitê & QA:* `ser-digitaltwin-positivo`

---

## 📌 Visão Geral

O **Digital Twin - Brilha+** é uma solução corporativa desenvolvida para monitorar, gamificar e otimizar o desempenho operacional das equipes técnicas de campo (atendimentos *On-Site*) e das Bases ATP (Assistência Técnica Positivo).

A plataforma consolida ordens de serviço, reincidências e consumo de peças diretamente do **Databricks SQL Warehouse (Data Lake)** e planilhas operacionais, calcula automaticamente indicadores de qualidade (SLA, Perdas, Reincidências, Peças e NPS) e entrega uma interface web gamificada com rankings nacionais e regionais, apuração de pontos, histórico de atendimentos e painel de supervisão e auditoria em tempo real.

---

## 🏛️ Arquitetura Unificada 100% Dockerizada

Na branch `ser-digitaltwin-positivo`, a infraestrutura foi simplificada e unificada para execução integral em **containers Docker**, eliminando dependências externas dispersas (Vercel e Render) e centralizando a esteira de validação:

```
                            ┌──────────────────────────────────────────────┐
                            │        Databricks SQL Warehouse              │
                            │  (datalake_prod.indicadores_servicos)        │
                            └──────────────────────┬───────────────────────┘
                                                   │ (PyArrow Streaming Zero-Copy)
                                                   ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                              DOCKER COMPOSE NETWORK                                    │
│                                                                                        │
│                                ┌───────────────────────────┐                           │
│                                │    PostgreSQL Database    │                           │
│                                │   (Supabase / AWS Pooler) │                           │
│                                └───────┬───────────▲───────┘                           │
│                                        │           │ (Queries Parametrizadas)          │
│                (REST API / JWT)        ▼           │                                   │
│  ┌──────────────────────────┐  ┌─────────────────────────────────────────────────┐     │
│  │     FRONTEND CONTAINER   │  │               BACKEND UNIFICADO                 │     │
│  │ (React 18 / Vite / PWA)  │  │               (Python / FastAPI)                │     │
│  │       Porta: 3000        ├──┼►               Porta: 8080                      │     │
│  │                          │  │ - Regras de Negócio e APIs Transacionais        │     │
│  │                          │  │ - Engine de Ingestão Databricks & Polars        │     │
│  └──────────────────────────┘  └─────────────────────────────────────────────────┘     │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

### 1. Backend Unificado (`backend/`)
- **Porta:** `8080` (FastAPI / Uvicorn).
- **Stack:** Python 3.12, FastAPI, Polars Engine, PyArrow Streaming, Psycopg 3, JWT (HS384).
- **Responsabilidades:**
  - **Negócio & Transacional:** Autenticação, gestão de sessões e auditoria de acessos, KPIs do dashboard, rankings, campanhas e gestão de colaboradores.
  - **Ingestão Analítica:** Extração em lote de alto desempenho via streaming do Databricks SQL Warehouse, importação de planilhas operacionais e cálculo consolidado de notas mensais.
  - **Governança de Acesso:** Proteção rigorosa de rotas críticas (`/sync`, `/calculo`, `/ingestion`) exigindo perfil `MODERADOR` ou chave de automação `X-API-Key`.

### 2. Frontend Web (`frontend_react/`)
- **Porta:** `3000` (Container Web de Produção).
- **Stack:** React 18, TypeScript, Vite, Tailwind CSS, Lucide React, Recharts, Zustand.
- **Responsabilidades:**
  - Interface do usuário gamificada (Bento Grid, cards analíticos, rankings e modais de detalhamento).
  - Gestão de sessões com heartbeat automático e auto-logout por inatividade.
  - Painel de administração para supervisores e moderadores.
  - **Segurança SI:** Comunicação estrita com o backend via Bearer JWT; nenhuma credencial de serviço ou segredo é armazenada no navegador.

---

## 🎯 Regras de Negócio e KPIs de Pontuação

A pontuação mensal é apurada em uma escala máxima de **100 pontos** distribuídos em 6 indicadores:

| Indicador | Escopo | Peso | Meta / Critérios de Pontuação |
| :--- | :---: | :---: | :--- |
| **SLA da Equipe** | Base ATP | **32.5 pts** | $\ge 100\% \rightarrow 32.5\text{ pts}$ \| $\ge 90\% \rightarrow 28.0\text{ pts}$ \| $< 90\% \rightarrow 0\text{ pts}$ (Gatilho) |
| **Perdas da Equipe** | Base ATP | **20.0 pts** | $\le 1.0\% \rightarrow 20.0\text{ pts}$ \| $\le 2.0\% \rightarrow 15.0\text{ pts}$ \| $> 2.0\% \rightarrow 0\text{ pts}$ |
| **Reincidência da Equipe** | Base ATP | **15.0 pts** | $\le 7.0\% \rightarrow 15.0\text{ pts}$ \| $\le 10.0\% \rightarrow 10.0\text{ pts}$ \| $> 10.0\% \rightarrow 0\text{ pts}$ |
| **Reincidência Individual** | Técnico | **15.0 pts** | $\le 7.0\% \rightarrow 15.0\text{ pts}$ \| $\le 10.0\% \rightarrow 10.0\text{ pts}$ \| $> 10.0\% \rightarrow 0\text{ pts}$ |
| **Consumo de Peças** | Técnico | **12.5 pts** | $\le 25.0\% \rightarrow 12.5\text{ pts}$ \| $> 25.0\% \rightarrow 0\text{ pts}$ *(Exclui Urnas Eletrônicas)* |
| **NPS da Equipe** | Geral | **5.0 pts** | Meta padrão de qualidade atendida ($100\% \rightarrow 5.0\text{ pts}$) |

> **Critério de Elegibilidade:** Nota final $\ge 70.0\text{ pontos}$ e volume de atendimentos no mês $> 0$.

---

## 🔒 Segurança da Informação (SI) e Governança

- **Proteção Completa de Ingestão e Sincronização:** Todas as rotas de recálculo, sincronização com Databricks e upload de planilhas são protegidas por autenticação dual (`require_moderador_or_service_key`): exigem token JWT de `MODERADOR` ou cabeçalho `X-API-Key` válido para chamadas M2M.
- **Diagnóstico Sanitizado e Restrito:** O endpoint `/api/v1/diagnostic` é restrito a moderadores e devolve apenas status resumido, sem expor usuários, senhas ou tokens internos.
- **Frontend Seguro (Zero Segredos no Cliente):** Nenhuma chave de API ou credencial estática trafega para o navegador. O cliente web utiliza estritamente o token JWT do usuário logado.
- **Parametrização contra SQL Injection:** 100% das consultas ao PostgreSQL utilizam queries parametrizadas com Psycopg 3.

---

## 📁 Estrutura do Repositório (Branch `ser-digitaltwin-positivo`)

```
DigitalTwin/
├── .agents/                 # Protocolos, regras de arquitetura e skills de IA
├── backend/                 # Backend Unificado (FastAPI - Negócio + Ingestão)
│   ├── core/                # Configurações de ambiente, banco e segurança RBAC
│   ├── connectors/          # Conectores Databricks SQL e PostgreSQL (Psycopg 3)
│   ├── routes/              # Rotas da API (auth, dashboard, campanhas, tecnicos, auditoria, ingest)
│   ├── services/            # Serviços de negócio, Polars ETL e cálculo de pontuação
│   ├── Dockerfile           # Imagem Docker do backend
│   └── requirements.txt
├── frontend_react/          # Frontend Web SPA (React 18 / Vite / TS / Tailwind)
│   ├── src/
│   │   ├── components/      # Bento grid, modais analíticos, cards e navegação
│   │   ├── screens/         # Dashboard, Ranking, Auditoria, Configurações, Login
│   │   ├── store/           # Gerenciamento de estado Zustand (authStore, syncStore)
│   │   └── services/        # Cliente HTTP centralizado (api.ts)
│   ├── dockerfile           # Imagem Docker do frontend
│   ├── vite.config.ts
│   └── package.json
├── database/                # Migrações versionadas do banco PostgreSQL
├── docs/                    # Documentação técnica e especificações da arquitetura
├── tests/
│   └── test_api.py          # Suíte de testes automatizados (pytest)
├── docker-compose.yml       # Orquestrador multi-container de produção
└── README.md
```

---

## 🚀 Como Executar o Projeto com Docker

### 1. Clonar a branch oficial
```bash
git checkout ser-digitaltwin-positivo
```

### 2. Configurar o arquivo de variáveis de ambiente
Crie o arquivo `.env` na raiz a partir do modelo:
```bash
cp .env.example .env
```
Preencha as variáveis corporativas (`POSTGRES_HOST`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `JWT_SECRET`, etc.).

### 3. Subir os serviços com Docker Compose
```bash
docker-compose up --build -d
```

### 4. Acessar os serviços
- **Frontend Web:** `http://localhost:3000/brilha-mais/` (o Brilha+ é um módulo do Digital Twin e é servido em `/brilha-mais/`; a raiz redireciona para ele)
- **Backend API & Swagger Docs:** `http://localhost:8080/docs`
- **Healthcheck:** `http://localhost:8080/api/v1/health`

---

## 🧪 Testes e Validação de Qualidade

### Executar Suíte de Testes (pytest)
```bash
pytest tests/test_api.py -v
```

### Validar Build do Frontend
```bash
cd frontend_react
npm run build
```

---

## 📄 Governança e Autoria

Este projeto é desenvolvido para a **Positivo Tecnologia — Operações e Assistência Técnica**.  
Todos os direitos reservados.
