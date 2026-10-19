# 02 — Visão Geral do Sistema

## 2.1 Propósito e escopo

O **Digital Twin** é uma plataforma corporativa para **monitorar, gamificar e otimizar o desempenho** das equipes técnicas de campo (atendimentos *on-site*) e das Bases ATP (Assistência Técnica Positivo). O primeiro módulo, **Brilha+**, consolida ordens de serviço, reincidências e consumo de peças vindos do **Data Lake (Databricks)** e de **planilhas operacionais**, calcula indicadores de qualidade e entrega rankings, apuração mensal de pontos e painéis de supervisão.

A proposta do produto é identificar **onde** o técnico realizou o atendimento e **para quem**, ligando o desempenho individual e de equipe aos chamados que o originaram.

## 2.2 Contexto de negócio

O programa Brilha+ apura mensalmente até **100 pontos** por técnico, em 6 indicadores. Os pesos abaixo são os **vigentes do programa** (conforme o README); as faixas de pontuação são **parametrizáveis** por campanha e regra (rotas `/regras` e `/campanha`).

| Indicador | Escopo | Peso |
|---|---|---|
| SLA da Equipe | Base ATP | 32,5 |
| Perdas da Equipe | Base ATP | 20,0 |
| Reincidência da Equipe | Base ATP | 15,0 |
| Reincidência Individual | Técnico | 15,0 |
| Consumo de Peças (exclui urnas eletrônicas) | Técnico | 12,5 |
| NPS da Equipe | Geral | 5,0 |

**Critério de elegibilidade:** nota final ≥ 70 pontos e volume de atendimentos no mês > 0.

## 2.3 Visão arquitetural

Arquitetura em **três camadas**, com um **backend único** (monólito modular) que concentra regras de negócio e ingestão:

1. **Interface** — SPA/PWA em React (Vite, TypeScript).
2. **API de negócio e ingestão** — FastAPI (Python 3.12), com serviços de ETL e de cálculo de pontuação.
3. **Dados** — PostgreSQL (modelo relacional do programa).

Fontes externas: Data Lake (Databricks SQL Warehouse) e planilhas operacionais (Excel/CSV) enviadas pelo moderador. O diagrama consolidado está em [01-arquitetura-consolidada-digitaltwin.puml](../diagramas/01-arquitetura-consolidada-digitaltwin.puml) e os fluxos críticos em [02-fluxos-criticos-digitaltwin.puml](../diagramas/02-fluxos-criticos-digitaltwin.puml).

## 2.4 Decisões e trade-offs principais

| Decisão | Alternativa descartada | Trade-off |
|---|---|---|
| **Backend único** (negócio + ingestão), consolidado em 2026-10 | Serviços separados (`DataIngest` no Render e API serverless na Vercel) | Menos componentes, um só deploy e uma só base de código; em contrapartida a carga pesada de ETL compete com o atendimento de requisições no mesmo processo (ver [09](09-escalabilidade-performance-finops.md)) |
| **Sincronização sob demanda**, disparada por moderador, sem agendador interno | Agendador próprio (APScheduler) | Simplicidade e controle; exige rotina externa (CronJob) se for necessária carga periódica |
| **PostgreSQL relacional** | NoSQL | Modelo fortemente relacional (técnicos, chamados, campanhas, regras); alinhado à stack corporativa |
| **JWT stateless** emitido pela API (hoje) | Sessão em servidor | Escala horizontal simples; alvo é substituir por SSO Microsoft com App Roles ([07](07-seguranca.md)) |
| **PWA** | App nativo | Uma só base de código para web e celular; sem custo de lojas |
| **Polars e PyArrow** no ETL | pandas puro | Leitura em lote do Databricks com menor memória e maior velocidade |

As decisões formais estão em [10](10-evolucao-governanca.md) (ADRs).

## 2.5 Principais características técnicas

- API REST versionada no path (`/api/v1`), com documentação OpenAPI gerada pelo FastAPI ([catálogo](04a-catalogo-endpoints.md)).
- Ingestão incremental, completa e por período a partir do Databricks, e upload de 4 tipos de planilha (`BaseDL`, `Parts`, `Reincidencia`, `EncerradosRRC`).
- Cálculo de apuração mensal por campanha, com regras e faixas parametrizáveis.
- Auditoria de sessões de acesso (ping de atividade, encerramento automático por inatividade).
- Frontend instalável (PWA), com tema claro e escuro.
- Contêineres Docker (backend na porta 8080) e `docker-compose` para desenvolvimento.
