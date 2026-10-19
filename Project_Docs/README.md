# Project_Docs — Documentação oficial do Digital Twin

Esta é a pasta **oficial** de documentação do projeto. A pasta `docs/` guarda apenas o histórico do que foi feito e **não é oficial** (é ignorada pelo git).

| Conteúdo | Onde |
|---|---|
| Análise de adequação à TI Positivo (Tier, lacunas, plano de sprints, reavaliações) | [adequacao-app.md](adequacao-app.md) |
| Documentação técnica de arquitetura (template de 10 seções) | [arquitetura/](arquitetura/README.md) |
| Diagramas C4 (fonte `.puml`; renderizados pendentes) | [diagramas/](diagramas/README.md) |
| Exceções e pendências de conformidade | [arquitetura/00-excecoes.md](arquitetura/00-excecoes.md) |
| Backlog de conformidade | [arquitetura/backlog_conformidade_qa.md](arquitetura/backlog_conformidade_qa.md) |

## Estado (2026-10-15)

| Item | Estado |
|---|---|
| Documentação técnica (seções 1 a 10) | Rascunho completo (v0.1); campos de responsáveis e decisões a preencher |
| Diagramas (2 consolidados, Tier 2) | Fontes prontas; **renderização (`.svg` e `.png`) pendente** |
| Catálogo de endpoints | Gerado do código (51 operações, 6 públicas) |
| Prontidão para submissão | **Ainda não pronto, mas bem mais perto:** regra do gerente (backend e interface), correção crítica de autorização, `GET /supervisores` restrito, migrações validadas em banco vazio, imagens UBI, `k8s/` e OpenTelemetry estão feitos e verificados. Faltam rotacionar a chave antiga, validar a tela do gerente, confirmar as variáveis com a Infra, liberar a rede até o collector, rodar o pipeline no GitLab real e renderizar os diagramas ([backlog](arquitetura/backlog_conformidade_qa.md)) |
