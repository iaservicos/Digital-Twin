# Documentação de Arquitetura — Digital Twin (Brilha+)

Documentação técnica oficial para a esteira de **Arquitetura e Segurança da Informação**, seguindo o template `padroes-arquitetura` da TI Positivo. **Tier 2.** Versão 0.1 — 2026-10-15.

## Documentos

| Seção | Documento |
|---|---|
| — | [00 — Exceções formais e pendências](00-excecoes.md) |
| 1 | [Informações do projeto e escopo](01-informacoes-projeto.md) |
| 2 | [Visão geral do sistema](02-visao-geral.md) |
| 3 | [Requisitos arquiteturais](03-requisitos-arquiteturais.md) |
| 4 | [Arquitetura de software](04-arquitetura-software.md) e [catálogo de endpoints (gerado)](04a-catalogo-endpoints.md) |
| 5 | [Qualidade de código e princípios de design](05-qualidade-codigo.md) |
| 6 | [Infraestrutura e implantação](06-infraestrutura-implantacao.md) |
| 7 | [Segurança](07-seguranca.md) |
| 8 | [Observabilidade](08-observabilidade.md) |
| 9 | [Escalabilidade, performance e FinOps](09-escalabilidade-performance-finops.md) |
| 10 | [Evolução e governança arquitetural](10-evolucao-governanca.md) |
| Anexo | [Backlog de conformidade](backlog_conformidade_qa.md) |
| Anexo | [OpenAPI (`/api/v1`)](anexos/openapi-v1.json) |

Diagramas: [../diagramas/](../diagramas/README.md). Análise de adequação e plano de sprints: [../adequacao-app.md](../adequacao-app.md).

## Regras desta documentação

- **O código é a fonte de verdade.** Onde a documentação e o código divergem, o código vale e a documentação é corrigida.
- Cada seção separa o **estado atual** do **alvo**. O que ainda não segue o padrão está em [00-excecoes.md](00-excecoes.md) e no [backlog](backlog_conformidade_qa.md).
- O catálogo de endpoints é **gerado** do OpenAPI da aplicação; regenerar a cada mudança de rotas.
- Pastas: `Project_Docs/` é a documentação **oficial**. `docs/` é apenas o histórico de trabalho, ignorado pelo git.
