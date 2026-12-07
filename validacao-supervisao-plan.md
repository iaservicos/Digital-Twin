# Plano — Validação da Supervisão, Férias Proporcionais e Emprestados

## Objetivo
Atualizar relatórios (XLSX e PDF), extrato mensal e motor de apuração contemplando coluna `Validação da Supervisão`, cálculo proporcional de férias com justificativa no extrato e regra completa para técnicos `Emprestado`.

## Fases
1. **Banco (`V3`):** `tb_colaborador_ferias` (`data_inicio`, `data_fim`), `tb_validacao_supervisao` (`mes_ano`, `id_tecnico`, `parecer`) e campos de memória financeira em `tb_apuracao_mensal`.
2. **Motor (`calculo_pontuacao.py`):**
   - Férias: incluir atendimentos no ciclo, calcular fator proporcional (`dias_trabalhados / dias_mes`) e salvar `justificativa_premio`.
   - Emprestados: contabilizar 100% dos atendimentos no KPI individual e vincular KPI de equipe à equipe do atendimento (`COALESCE(ct_codigo_emprestimo, ct_predominante_mes, ct_codigo_base)`).
3. **APIs & Relatório Excel:** endpoints `/dashboard/ranking/validacao`, coluna `Validação da Supervisão`, valor proporcional e justificativa em `export_ranking_helper.py` + `frontend_react/api/`.
4. **Frontend & PDF:** datas de férias em `TecnicosManager.tsx`, justificativa no extrato (`ModalDetalhesPontuacao.tsx` / `ModalElegivel.tsx`) e validação + PDF em `ModalExportacaoRanking.tsx`.
5. **Verificação:** `TestClient` (férias, emprestados, RBAC, XLSX) e `tsc && vite build`.
