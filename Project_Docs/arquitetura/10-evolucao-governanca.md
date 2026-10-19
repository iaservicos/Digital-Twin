# 10 — Evolução e Governança Arquitetural

## 10.1 Roadmap

| Fase | Entrega | Critério de saída |
|---|---|---|
| **F0 — Correções de segurança** | Autenticação e autorização em todas as rotas; rotação da chave de serviço; remover defaults de infraestrutura | Nenhuma operação sem autenticação além de login, health e version |
| **F1 — Adequação de infraestrutura** | Dockerfiles não-root em UBI e porta 8080; frontend em nginx; `k8s/`; `.gitlab-ci.yml`; versões fixas; esquema base e executor de migrações; OpenTelemetry; health checks; `CLAUDE.md` | Pipeline verde em ambiente local de homologação |
| **F2 — Submissão** | Documentação e diagramas completos; processo no Zeev; questionário de SI; chamado **Primeiro Deploy QA** (em paralelo ao parecer) | Parecer de Arquitetura e SI: aprovado ou aprovado com ressalvas |
| **F3 — QA** | Deploy `vX.Y.Z-qa`; SSO Microsoft com App Roles; teste de carga; validação funcional | QA validado; exceções E01 e E02 encerradas |
| **F4 — Produção** | Chamado **Primeiro Deploy PRD**; janela seg–qui 14h–16h; carga real do Data Lake com acesso mascarado | Operação em produção, com observabilidade ativa |
| **F5 — Evolução** | Novos KPIs e análises para moderadores e supervisores | Cada evolução, nova requisição; Tier reavaliado |

## 10.2 Débito técnico

O débito técnico está detalhado em [backlog_conformidade_qa.md](backlog_conformidade_qa.md) e as exceções temporárias em [00-excecoes.md](00-excecoes.md). Principais itens: esquema base de banco não versionado, estado em memória no upload, roteadores duplicados, `dashboard.py` extenso, dois drivers PostgreSQL e dependências sem versão fixa.

## 10.3 Registros de decisão arquitetural (ADR)

| ID | Decisão | Contexto | Trade-off | Status |
|---|---|---|---|---|
| ADR-001 | **Backend único** (negócio e ingestão) | Havia 3 implantações (Render, Vercel e local) com código duplicado | Menos componentes e uma base de código, com a ingestão no mesmo processo da API | Aceita (2026-10) |
| ADR-002 | **PostgreSQL** como banco do programa | Dados relacionais; stack corporativa | Esquema base precisa ser versionado | Aceita |
| ADR-003 | **Sincronização sob demanda**, sem agendador interno | O `DataIngest` tinha APScheduler, removido na unificação | Simplicidade; rotinas periódicas por CronJob | Aceita; revisitar em F1 |
| ADR-004 | **SPA/PWA** em React para web e celular | Técnicos em campo, uma base de código | Dependência de navegador moderno | Aceita |
| ADR-005 | **SSO Microsoft com App Roles** no lugar de login local | Requisito da SI desde o início para ferramenta corporativa | Dependência do Entra ID | Proposta; exceção E02 até F3 |
| ADR-006 | **Supabase como banco provisório de teste** | Dados fictícios, ambiente de validação | Fora do stack; migrar antes de dados reais | Aceita como exceção E01 |
| ADR-007 | **Projeto em um repositório mono (`ser-digitaltwin`)** com `app` e `api` | Padrão do primeiro deploy para 2+ componentes | Deploys independentes por pasta | Proposta |
| ADR-008 | **`Project_Docs/` como pasta oficial de documentação**; `docs/` é histórico, ignorado pelo git | `docs/` acumula relatórios e planilhas de trabalho | Duas pastas a distinguir | Aceita |
| ADR-009 | **API por caminho `/api` no mesmo host** da interface | Mantém origem única e o *Redirect URI* do SSO; evita chamado extra de App Registration e DNS | Exige regra de caminho no ingress | Proposta |

## 10.4 Governança

- **Revisão da arquitetura:** a cada nova requisição de evolução e, no mínimo, a cada trimestre depois do go-live. O **Tier** e o questionário de SI são reavaliados na mesma ocasião.
- **Mudanças em produção:** chamado no Cervello e **RFC no Zeev** (sistema já em produção), dentro da janela de segunda a quinta, 14h às 16h, abertos até 12h do dia útil anterior, com aprovação do gestor responsável pela aplicação, do COE e da Infra.
- **Documentação viva:** o catálogo de endpoints é regenerado a partir do código; os diagramas e o backlog são atualizados a cada mudança de arquitetura.
- **Responsabilidades:** dono do produto (Serviços), responsável técnico e aprovador (gestor da aplicação), a preencher em [01](01-informacoes-projeto.md).
- **Evolução de KPIs:** o motor de pontuação deve manter regras e pesos **parametrizáveis** (tabelas de regras e faixas), para que novos KPIs exijam o mínimo de mudança de código.
