# Diagramas de Arquitetura — Digital Twin (Brilha+)

Tier 2 exige **2 diagramas consolidados**, em notação **C4**, com **arquivo fonte e arquivo renderizado** no repositório (`aprovacao-previa-positivo`).

## Inventário

| Nº | Diagrama | Tipo (padrão) | Ferramenta | Fonte | Renderizado |
|---|---|---|---|---|---|
| 01 | Arquitetura consolidada (C4: contexto e contêineres) | 🔵 Arquitetura de Sistema Consolidada | **C4-PlantUML** (ferramenta primária) | [01-arquitetura-consolidada-digitaltwin.puml](01-arquitetura-consolidada-digitaltwin.puml) | **Pendente** (`.svg` e `.png`) |
| 02 | Fluxos críticos de negócio, pontos de falha e SLAs | ⚡ Fluxos Críticos | **PlantUML** (ferramenta primária para sequências) | [02-fluxos-criticos-digitaltwin.puml](02-fluxos-criticos-digitaltwin.puml) | **Pendente** (`.svg` e `.png`) |

O padrão cita como segundo diagrama mais comum o de **FinOps**. Aqui foi escolhido o de **fluxos críticos**, que o padrão também admite ("pode variar conforme o projeto"), porque ainda não há estimativa de custo para um diagrama de FinOps ([09](../arquitetura/09-escalabilidade-performance-finops.md)). Se a Arquitetura preferir o de FinOps ou o de infraestrutura, ele entra como diagrama adicional.

## Como renderizar

1. **VS Code:** extensão *PlantUML* (requer Java e Graphviz). Abrir o `.puml` e exportar em SVG e PNG.
2. **Linha de comando:** `java -jar plantuml.jar -tsvg -tpng Project_Docs/diagramas/*.puml` (o `!include <C4/C4_Container>` usa a biblioteca padrão do PlantUML e não precisa de rede).
3. Salvar os arquivos gerados **nesta pasta**, com o mesmo nome base do `.puml` (`01-arquitetura-consolidada-digitaltwin.svg` e `.png`; `02-fluxos-criticos-digitaltwin.svg` e `.png`).
4. Conferir se os textos em português (acentos) saíram corretos e se o diagrama cabe na página.

## Regras seguidas

- Nomeação `[número]-[tipo]-[descrição].[extensão]`.
- Notação C4, paleta corporativa e consistência visual entre diagramas.
- Armazenados no repositório, junto da documentação, com fonte e renderizado.
- **Excalidraw não é ferramenta aprovada.** Os `.excalidraw` da pasta de histórico `docs/` não valem para a esteira.
