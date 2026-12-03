# SUP-02 — Simplificação do Menu Dashboard na Sidebar

## Objetivo
Substituir o popover flutuante (`Escopo do Dashboard`) por uma lista vertical inline simples dentro da própria `DesktopSidebar` (exclusiva para `ADMINISTRADOR` Supervisor), com `- Visão geral` (tooltip `"Consolidação de todas as bases"`) e lista vertical das cidades/bases.

## Arquivos Impactados
- `frontend_react/src/store/supervisorScopeStore.ts`
- `frontend_react/src/components/layout/DesktopSidebar.tsx`
- `frontend_react/src/components/layout/BaseAtpSelectorPopover.tsx` (apenas fallback mobile enxuto `lg:hidden`)

## Tarefas
1. Atualizar `supervisorScopeStore.ts` com estado de expansão inline e seleção atômica `(ctCodigo, cidade)`.
2. Implementar submenu vertical inline sob `Dashboard` em `DesktopSidebar.tsx`:
   - Item `Visão geral` com tooltip `"Consolidação de todas as bases"` no hover.
   - Lista vertical limpa das cidades/bases (sem código CT, sem badges de torre, sem cabeçalho extra).
3. Simplificar `BaseAtpSelectorPopover.tsx` para mobile (`lg:hidden`) com a mesma lista vertical sem cabeçalho `Escopo do Dashboard`.
4. Preservar `MODERADOR`, `COORDENADOR` e `PADRAO` intactos.

## Verificação
- `cd frontend_react; npx tsc --noEmit && npm run build` -> exit code `0`.
