# Plano de Execução: Sincronização dos Cards do Dashboard com a Campanha Vigente (Novembro 2026)

**Slug:** `sync-cards-campanha`  
**Tipo de Projeto:** FULL-STACK (React 18 + Vite + Tailwind CSS / Python FastAPI + PostgreSQL)  
**Data de Criação:** 11 de Novembro de 2026  
**Status:** CONCLUÍDO COM SUCESSO (Fases 1, 2 e 3 Executadas e Validadas)  
**Relatório de Auditoria Base:** [relatorio-auditoria-cards-campanha-vigente.md](file:///C:/Users/marci/.gemini/antigravity/brain/407a5ba5-0fa6-47e8-9219-f4c78e4f54c1/relatorio-auditoria-cards-campanha-vigente.md)

---

## 1. Visão Geral & Contexto

A auditoria técnica identificou que os cards do Dashboard (SLA, Peças, Reincidências, Perdas e Calendário de Atendimentos) estavam exibindo dados congelados em Outubro de 2026 (ex: SLA 97.91% e Peças 3.10%) mesmo com a **Campanha Novembro 2026** ativa no PostgreSQL.

O objetivo deste plano é implementar correções estruturais em **4 Fases Sequenciais**, garantindo sincronização perfeita entre o ciclo da campanha ativa, os seletores de mês, o estado global do Zustand e os endpoints da API.

---

## 2. Critérios de Sucesso

- [x] Todos os 6 cards do dashboard refletem dinamicamente o período da campanha ativa (Novembro 2026).
- [x] Eliminação completa de fallbacks hardcoded (`'Outubro'` / `'2026-10-01'`) em componentes React.
- [x] O hook `useTecnicoMetrics.ts` suporta qualquer mês dinamicamente sem listas fixas.
- [x] Os endpoints de cards (`/sla-segmentos`, `/pecas-distribuicao`, `/perdas-semanais`, `/reincidentes-semanais`) aceitam e priorizam `dataInicio`, `dataFim` e `campanhaId`.
- [x] Dados de Vandeberger (75220) validados: SLA da Operação em **100.0%** e chamados da campanha em conformidade com Novembro.
- [x] `npm run build` compilando com 100% de sucesso sem erros de tipagem TypeScript.
- [x] `security_scan.py` executado e verificado.

---

## 3. Matriz de Agentes e Especialidades (Orquestração)

| Agente | Domínio | Responsabilidade |
|---|---|---|
| `project-planner` | Planejamento | Quebra do problema, dependências e criação deste plano `{task-slug}.md` |
| `backend-specialist` | API & Backend | Atualização de `dashboard_helpers.py` e rotas do FastAPI (`backend_python` e `frontend_react/api`) |
| `frontend-specialist` | UI / React | Correção de `CampanhaAtivaCard`, `useTecnicoMetrics`, `DashboardScreen`, `AdminDashboardScreen` e `useDashboardCardsData` |
| `test-engineer` | Qualidade & Verificação | Execução de testes de endpoints, verificação de segurança (`security_scan.py`) e build do frontend |

---

## 4. Detalhamento das Fases e Tarefas

```mermaid
graph TD
    subgraph Fase 1: Backend
        T11["TASK-BE-01: Atualizar resolver_intervalo_datas"] --> T12["TASK-BE-02: Adicionar dataInicio/dataFim/campanhaId nos endpoints"]
    end
    subgraph Fase 2: Frontend
        T21["TASK-FE-01: Remover fallbacks hardcoded em CampanhaAtivaCard"] --> T23["TASK-FE-03: Sincronizar ciclo em DashboardScreen e AdminDashboardScreen"]
        T22["TASK-FE-02: Generalizar meses em useTecnicoMetrics"] --> T23
        T23 --> T24["TASK-FE-04: Repassar parâmetros completos em useDashboardCardsData"]
    end
    subgraph Fase 3: Validação & Build
        T12 --> T31["TASK-QA-01: Teste integrado dos endpoints"]
        T24 --> T32["TASK-QA-02: Build TypeScript do Frontend"]
        T31 --> T33["TASK-QA-03: Varredura de segurança & Homologação final"]
        T32 --> T33
    end
```

---

### FASE 1: Backend (FastAPI & Serverless)

#### `TASK-BE-01`: Refatoração de `resolver_intervalo_datas`
- **Agente Responsável:** `backend-specialist`
- **Habilidade:** `@python-patterns` + `@clean-code`
- **Arquivos:**
  - `backend_python/routes/dashboard_helpers.py`
  - `frontend_react/api/routes/dashboard_helpers.py`
- **Input:** Assinatura atual `resolver_intervalo_datas(cur, mesAno)`.
- **Modificação:**
  - Adicionar parâmetros opcionais: `dataInicio: Optional[str] = None`, `dataFim: Optional[str] = None`, `campanhaId: Optional[int] = None`.
  - Se `campanhaId` for fornecido: buscar `data_inicio` e `data_fim` na tabela `tb_campanha`.
  - Se `dataInicio` e `dataFim` forem fornecidos: converter para datetime `00:00:00` e `23:59:59.999999`.
  - Se `mesAno` for `'Campanha Inteira'` ou `'Média Final'` ou nulo: resolver para o período da campanha ativa (`ativa = true`).
- **Output:** Função resiliente que nunca retorna outubro se o escopo for de novembro.
- **Critério de Verificação:** Script Python chamando a função com diferentes combinações de argumentos e validando retorno de datas de 01/11 a 30/11.

#### `TASK-BE-02`: Suporte a Parâmetros de Campanha nos Endpoints dos Cards
- **Agente Responsável:** `backend-specialist`
- **Habilidade:** `@api-patterns` + `@clean-code`
- **Arquivos:**
  - `backend_python/routes/dashboard.py`
  - `frontend_react/api/routes/dashboard.py`
- **Rotas Atualizadas:**
  - `GET /dashboard/tecnico/{id}/sla-segmentos`
  - `GET /dashboard/tecnico/{id}/pecas-distribuicao`
  - `GET /dashboard/tecnico/{id}/perdas-semanais` e `/perdas`
  - `GET /dashboard/tecnico/{id}/reincidentes-semanais` e `/reincidentes`
- **Input:** Endpoints aceitavam apenas `mesAno`.
- **Modificação:** Adicionar `dataInicio: Optional[str] = Query(None)`, `dataFim: Optional[str] = Query(None)`, `campanhaId: Optional[int] = Query(None)` e repassar para `resolver_intervalo_datas`.
- **Output:** Endpoints recebem o contexto da campanha e executam SQL nas datas exatas.
- **Critério de Verificação:** Chamadas diretas nas rotas retornando SLA 100% e métricas de Novembro.

---

### FASE 2: Frontend (React & Hooks)

#### `TASK-FE-01`: Eliminação de Fallbacks Hardcoded e Race Conditions em `CampanhaAtivaCard.tsx`
- **Agente Responsável:** `frontend-specialist`
- **Habilidade:** `@frontend-architecture` + `@clean-code`
- **Arquivo:** `frontend_react/src/components/dashboard/cards/CampanhaAtivaCard.tsx`
- **Modificação:**
  - Remover `defaultMes = 'Outubro'` e `defaultRef = '2026-10-01'`.
  - Se `campanhaInfo` ainda estiver carregando, não invocar `onSelectMonth`.
  - Quando `campanhaInfo` chegar, inicializar `mesesCampanha` com base na data real da campanha ativa (Novembro) e selecionar o mês ativo.
- **Critério de Verificação:** Componente monta sem alterar `selectedMonth` para Outubro.

#### `TASK-FE-02`: Generalização Dinâmica de Meses em `useTecnicoMetrics.ts`
- **Agente Responsável:** `frontend-specialist`
- **Habilidade:** `@frontend-architecture` + `@clean-code`
- **Arquivo:** `frontend_react/src/hooks/useTecnicoMetrics.ts`
- **Modificação:**
  - Eliminar o bloco fixo de `if` com meses estáticos (julho a outubro).
  - Implementar correspondência dinâmica por nome do mês em português (Janeiro a Dezembro) e por prefixo de data `YYYY-MM`.
- **Critério de Verificação:** Busca por `'Novembro'` ou `'2026-11'` localiza os dados corretos no histórico do técnico.

#### `TASK-FE-03`: Sincronização do Ciclo Ativo em `DashboardScreen.tsx` e `AdminDashboardScreen.tsx`
- **Agente Responsável:** `frontend-specialist`
- **Habilidade:** `@frontend-architecture` + `@clean-code`
- **Arquivos:**
  - `frontend_react/src/screens/DashboardScreen.tsx`
  - `frontend_react/src/screens/AdminDashboardScreen.tsx`
- **Modificação:**
  - Validar campanha salva no LocalStorage: se inativa ou ausente, forçar a campanha ativa vinda da API (`/campanha/todas`).
  - Passar `campanhaId` explicitamente para `/dashboard/ranking?campanhaId=X`.
  - Atualizar `selectedMonth` para acompanhar o mês da campanha ativa.
- **Critério de Verificação:** Ao abrir o dashboard, `selectedMonth` inicializa como 'Novembro' (ou o mês da campanha ativa).

#### `TASK-FE-04`: Propagação Completa de Parâmetros em `useDashboardCardsData.ts`
- **Agente Responsável:** `frontend-specialist`
- **Habilidade:** `@frontend-architecture` + `@clean-code`
- **Arquivo:** `frontend_react/src/hooks/useDashboardCardsData.ts`
- **Modificação:**
  - Assegurar que `campanhaId`, `dataInicio` e `dataFim` sejam incluídos nos parâmetros das chamadas para todos os 5 endpoints de cards.
- **Critério de Verificação:** Inspecionar os parâmetros enviados nas requisições HTTP do hook.

---

### FASE 3: Validação, Segurança & Build (Phase X)

#### `TASK-QA-01`: Teste Integrado dos Endpoints Backend
- **Agente Responsável:** `test-engineer`
- **Ação:** Executar script de teste automatizado validando os dados retornados para o técnico Vandeberger (75220) em cada endpoint com os novos parâmetros.

#### `TASK-QA-02`: Compilação e Build do Frontend
- **Agente Responsável:** `test-engineer`
- **Ação:** Executar `npm run build` no diretório `frontend_react` e confirmar saída limpa com código 0.

#### `TASK-QA-03`: Auditoria de Segurança
- **Agente Responsável:** `test-engineer`
- **Ação:** Executar `.agents/skills/vulnerability-scanner/scripts/security_scan.py .` para validação de integridade.

---

## 5. Estratégia de Rollback & Segurança

- Cada arquivo editado terá backup mental e diff rastreado.
- As alterações nos endpoints mantêm compatibilidade retroativa total (os novos parâmetros são opcionais via `Query(None)`).
- Nenhum script alterará estruturas de tabelas ou dados do PostgreSQL.

