# SUP-01: Dashboard Operacional do Supervisor (`role = ADMINISTRADOR`)

> **Origem:** `docs/Sketch/sup01.excalidraw` + Imagens de BI + Planilha `docs/Rone/Novembro/IND_SLA_GERAL_GOV_CORP - NOV_2026 DL.xlsx`  
> **Status:** Plano atualizado após análise das abas `BASE ATPs`, `Bairros SP`, `Cidades`, `Base DL` e `DASH GERAL` — **aguardando aprovação para iniciar a Fase 1**  
> **Escopo Estrito:** Aplicável **exclusivamente à role `ADMINISTRADOR` (Supervisores)**. Os perfis **`MODERADOR`** e **`PADRAO` (Técnicos)** permanecem **100% inalterados**.

---

## 1. Requisitos Consolidados

### 1.1 Navegação e Escopo por Perfil (`ADMINISTRADOR` apenas)
- **`MODERADOR`**: **Não será alterado** — mantém `Supervisão` e telas atuais exatamente como hoje.
- **`PADRAO` (Técnico)**: **Não será alterado** — mantém `/dashboard` individual.
- **`ADMINISTRADOR` (Supervisor — escopo exclusivo):**
  1. Remover `Supervisão` da `DesktopSidebar.tsx` e do `BottomNav.tsx`, roteando `ADMINISTRADOR` para `/dashboard`.
  2. Ao clicar em **`Dashboard`**, exibir dropdown estilizado (estilo Imagem 2 de `sup01.excalidraw`, via `createPortal` no desktop / bottom-sheet no mobile) com **`✨ Visão Geral da Operação (Todas as Bases)`** (**estado inicial padrão ao logar**) + lista de **Bases ATP / Torres** administradas pelo supervisor logado.
  3. Retirar o `<select>` `BASE ATP` redundante do cabeçalho (`AdminDashboardScreen.tsx:640-660`) e do ranking (`AdminRankingTable.tsx:203-221`).
  4. **Usuário de teste `72916-SUP` (`id_supervisor=17`):** mantido oculto de `GET /supervisores` apenas como usuário de testes, recebendo uma **base fictícia dedicada exclusivamente para testes** sem interferir nos dados operacionais reais.

### 1.2 Novo Conteúdo do Dashboard do Supervisor (Modelo BI)
1. **Bloco 1 — Matriz Operacional de SLA (Modelo BI Imagem 1 / `DASH GERAL`):**
   - `Base ATP / Torre / Cidade`, `Dentro`, `Fora`, `Total`, `SLA %`, `Qtde PP`, `% PP`, `Qtde Performance`, `% Performance`, `Qtde Transferência bases`, `% Transferência entre bases`, `Qtde PP Pago com Backup`, `% PP pago com Backup` + linha `Total`.
2. **Bloco 2 — 3 Gráficos Operacionais BI (Modelo BI Imagem 2):**
   - **`Percentual Acumulado por Dia`** (linha pontilhada acumulada);
   - **`Perdas SLA por Pedido de Peça`** (Donut por `Interior` / `Capital` / `Região Metropolitana`);
   - **`Perdas SLA por Performance`** (Donut por `Capital` / `Interior` / `Região Metropolitana`).
3. **Bloco 3 — Ranking dos Técnicos & Drill-down Individual:**
   - Abaixo dos gráficos operacionais, exibir o **Ranking** filtrado pela operação/base/torre ativa e permitir selecionar um técnico para abrir seus **KPIs individuais** (`TecnicoMetricsUI` + modais, corrigindo `Number(selectedTecnicoIdentifier)` → `selectedTecnicoObj?.idTecnico`).

---

## 2. Regras Oficiais Descobertas na Planilha do Rone (`IND_SLA_GERAL_GOV_CORP - NOV_2026 DL.xlsx`)

1. **Torres / Supervisores em Bases Compartilhadas (`BASE ATPs` + `Base DL` Cols 57, 59, 60, 61):**
   - Na aba `BASE ATPs` (`1.230` linhas, `183` CTs únicos): **`182` CTs são 1:1** (`1 CT = 1 Cidade = 1 Supervisor`), e **apenas `2791040` (`POSITIVO SP`, `Tipo ATP = FILIAL SP`)** é compartilhado (`1.047` municípios: **`JOYCE` = `947` municípios** / **`ADRIANO` = `100` municípios**, exibidos em `DASH GERAL` como `POSITIVO SP - JOYCE` e `POSITIVO SP - ADRIANO` — **Torre 1** e **Torre 2**).
   - Para rotear cada chamado à torre/supervisor correto, o Rone usa **`detentor_cidade`** e **`detentor_bairro`**:
     1. Se `Tipo ATP = 'FILIAL SP'` (`2791040`) e `detentor_cidade IN ('SÃO PAULO', 'SAO PAULO')`: consulta **`Bairros SP`** (`1.185` bairros mapeados para `ADRIANO` e zonas `SP_CENTRO`, `SP_ZONA SUL`, `SP_ZONA LESTE`, `SP_ZONA NORTE`, `SP_ZONA OESTE`);
     2. Se `Tipo ATP = 'FILIAL SP'` e outra cidade de SP: consulta **`BASE ATPs` (`tb_base_atp_municipios`)** via `CONCAT(ct_codigo, detentor_cidade)` → `ADRIANO` (`100`) ou `JOYCE` (`947`);
     3. Se `Tipo ATP <> 'FILIAL SP'`: consulta diretamente por `ct_codigo`.
   - **Cobertura validada no Databricks (`2791040`, Nov/2026):** `4.168 / 4.168` (`100%`) dos chamados `ATENDIMENTO ON SITE` possuem `detentor_cidade` e `detentor_bairro` preenchidos.
2. **Classificação `Capital` / `Região Metropolitana` / `Interior` (`Base DL` Col 65 + Aba `Cidades`):**
   - `=IFERROR(VLOOKUP(Detentor_cidade, Cidades!A:C, 3, FALSE), "Interior")` usando as **`41` cidades oficiais da aba `Cidades`**.

---

## 3. Plano de Ação Atualizado (Por Fases)

### Fase 1: Banco de Dados, Carga de Tabelas Rone & Base Fictícia
1. Criar `tb_supervisor_base` em `database/migrations/` com suporte a torres (`id_supervisor`, `ct_codigo`, `nome_exibicao`, `torre_label`, `tipo_atp`, `principal`, `ativo`) e backfill idempotente.
2. Criar e popular `tb_bairros_sp` (`1.185` bairros da aba `Bairros SP`) e `tb_cidade_classificacao` (`41` cidades da aba `Cidades`).
3. Adicionar `detentor_cidade`, `detentor_uf`, `detentor_bairro` em `public.chamados` e `tb_chamado`.
4. Criar base fictícia isolada apenas para testes vinculada a `72916-SUP` (`id_supervisor=17`), sem impactar dados reais.

### Fase 2: ETL, Backend & RBAC (Paridade `backend_python` ↔ `frontend_react/api`)
1. Atualizar `etl_service.py` para ingerir `detentor_cidade`, `detentor_uf` e `detentor_bairro` (mantendo validação pré-`DELETE`).
2. Unificar `backend_python/routes/tecnicos.py` e `frontend_react/api/routes/tecnicos.py`; expor `idSupervisor` em `/auth/login` e criar `GET /dashboard/supervisao/contexto`.
3. Criar `GET /dashboard/supervisao/operacao` em `dashboard.py` (e espelho Vercel) com Matriz SLA BI + Série `Percentual Acumulado por Dia` + Donuts PP e Performance usando `tb_cidade_classificacao` e a regra Rone de `FILIAL SP` (`detentor_cidade`/`detentor_bairro`).
4. Atualizar `GET /dashboard/ranking` (filtros `equipe`, `cidade`, `idSupervisor` + escopo `ADMINISTRADOR`) e proteger `export/ranking/xlsx` e `/dashboard/tecnico/{id_tecnico}/*` com `Depends(get_current_user)`.

### Fase 3: Frontend — Exclusivo `role === 'ADMINISTRADOR'`
1. Remover `Supervisão` da `DesktopSidebar.tsx` e `BottomNav.tsx` **somente para `ADMINISTRADOR`** (`MODERADOR` e `PADRAO` intactos); rotear `ADMINISTRADOR` para `/dashboard` e abrir dropdown estilo Imagem 2 ao clicar em `Dashboard` (padrão inicial: `✨ Visão Geral da Operação`).
2. Retirar `<select>` `BASE ATP` do header e ranking; renderizar Tabela SLA BI + 3 Gráficos BI + Ranking abaixo + drill-down técnico com correção de `idTecnico` nos modais.

### Fase 4: Verificação End-to-End
- Conferir paridade numérica contra `DASH GERAL` / `SLA Diario` de Nov/2026 (`ADRIANO` e `JOYCE`), zero alteração em `MODERADOR`/`PADRAO`, smoke tests RBAC HTTP e `npx tsc --noEmit` + `npm run build`.
