# Diagramas de Arquitetura — Digital Twin (Brilha+)

Para **Tier 2 🟠**, o padrão Positivo (`aprovacao-previa-positivo`) exige **2 diagramas consolidados**, notação **C4**, com **arquivo fonte (`.puml`) e arquivo renderizado (`.svg` / `.png`)** versionados neste diretório.

## Inventário

| Nº | Diagrama | Tipo | Ferramenta | Fonte | Renderizado |
|---|---|---|---|---|---|
| 01 | Arquitetura Consolidada (C4: contexto e contêineres) | Arquitetura de Sistema Consolidada | C4-PlantUML | [`01-arquitetura-consolidada-digitaltwin.puml`](./01-arquitetura-consolidada-digitaltwin.puml) | **Pendente** (`.svg` / `.png`) |
| 02 | Fluxos Críticos, Pontos de Falha e SLAs | Fluxos Críticos de Negócio | PlantUML (sequência) | [`02-fluxos-criticos-digitaltwin.puml`](./02-fluxos-criticos-digitaltwin.puml) | **Pendente** (`.svg` / `.png`) |

## Como renderizar localmente

1. **VS Code:** extensão *PlantUML* (usa o Java já instalado na máquina + Graphviz) → exportar cada `.puml` como `.svg` e `.png` nesta mesma pasta (`docs/diagramas/`).
2. **Linha de comando:**
   ```bash
   java -jar plantuml.jar -tsvg -tpng docs/diagramas/*.puml
   ```
3. Conferir acentuação em português e legibilidade antes da submissão no Zeev / Esteira de SI.
