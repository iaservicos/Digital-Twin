# Documentação Oficial — Digital Twin (Brilha+)

Documentação oficial de arquitetura, segurança, adequação e submissão do **Digital Twin** (módulo **Brilha+**) à esteira de TI da Positivo Tecnologia (**InovaTrack → Zeev (Arq + SI) → Cervello (Primeiro Deploy QA/PRD)**).

> **Separação de pastas:**
> * **`docs/`** (esta pasta, versionada no Git): apenas documentação oficial da esteira Positivo (adequação, arquitetura, diagramas C4 e rascunhos de chamados).
> * **`docsMarcio/`** (local, ignorada no `.gitignore`): planilhas, relatórios operacionais, planos internos e acervo de contexto — nunca vai para o repositório.

## Mapa dos Arquivos

| Caminho | Conteúdo |
|---|---|
| [`adequacao-app.md`](./adequacao-app.md) | Playbook de adequação (Tier, gap analysis nas 10 dimensões, priorização, plano de etapas e checklist de submissão Zeev/SI/Cervello) |
| [`arquitetura/`](./arquitetura/README.md) | Documento técnico completo nas 10 seções obrigatórias (`01` a `10`) + registro formal de exceções (`00-excecoes.md`) |
| [`diagramas/`](./diagramas/README.md) | Os 2 diagramas consolidados exigidos para **Tier 2** (C4-PlantUML + sequências críticas) |
| [`chamados/primeiro-deploy-qa-rascunho.md`](./chamados/primeiro-deploy-qa-rascunho.md) | Rascunho preenchido das 14 perguntas do formulário oficial `PRIMEIRO DEPLOY QA` no Cervello |

## Convenções e Fontes

* **Fonte de verdade arquitetural:** o **código-fonte atual** da branch `feat/etapa-1-doc-arquitetura` (base `feat-backend-python-vercel`, `c1f19cd`). O `README.md` da raiz contém divergências já listadas em [`arquitetura/04-arquitetura-software.md`](./arquitetura/04-arquitetura-software.md).
* **Padrões aplicados:** `positivo-skills-ti` v`1.41.1` (PDOCs 29012, 30272, 68067, 68303 e 68068).
* **Decisões confirmadas (`2026-12-18`):** slug `ser-digitaltwin` (topologia *mono*: `app` + `api` unificada); acesso **B (Internet pública)** em PRD (QA permanece interno); iniciativa **autorizada no InovaTrack** e **acesso ao Databricks autorizado**; autenticação alvo **SSO Microsoft Entra ID**.
