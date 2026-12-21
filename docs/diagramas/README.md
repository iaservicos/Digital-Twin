# Diagramas de Arquitetura — Digital Twin (Brilha+)

Para **Tier 2 🟠**, o padrão Positivo (`aprovacao-previa-positivo`) exige **2 diagramas consolidados**, notação **C4**, com **arquivo fonte (`.puml`) e arquivo renderizado (`.svg` / `.png`)** versionados neste diretório.

## Inventário

| Nº | Diagrama | Tipo | Ferramenta | Fonte | Renderizado |
|---|---|---|---|---|---|
| 01 | Arquitetura Consolidada (C4: contexto e contêineres) | Arquitetura de Sistema Consolidada | C4-PlantUML | [`01-arquitetura-consolidada-digitaltwin.puml`](./01-arquitetura-consolidada-digitaltwin.puml) | [`.svg`](./01-arquitetura-consolidada-digitaltwin.svg) · [`.png`](./01-arquitetura-consolidada-digitaltwin.png) |
| 02 | Fluxos Críticos, Pontos de Falha e SLAs | Fluxos Críticos de Negócio | PlantUML (sequência) | [`02-fluxos-criticos-digitaltwin.puml`](./02-fluxos-criticos-digitaltwin.puml) | [`.svg`](./02-fluxos-criticos-digitaltwin.svg) · [`.png`](./02-fluxos-criticos-digitaltwin.png) |

## Como renderizar localmente

1. **Docker (método utilizado — inclui Graphviz e stdlib C4):**
   ```powershell
   docker run --rm -v "${PWD}/docs/diagramas:/data" plantuml/plantuml:latest -charset UTF-8 -tpng /data/*.puml
   docker run --rm -v "${PWD}/docs/diagramas:/data" plantuml/plantuml:latest -charset UTF-8 -tsvg /data/*.puml
   ```
2. **VS Code:** extensão *PlantUML* (usa o Java já instalado na máquina + Graphviz) → exportar cada `.puml` como `.svg` e `.png` nesta mesma pasta (`docs/diagramas/`).
3. Conferir acentuação em português e legibilidade antes da submissão no Zeev / Esteira de SI.
