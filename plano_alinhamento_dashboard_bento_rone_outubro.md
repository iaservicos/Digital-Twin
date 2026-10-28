# 📋 Plano de Alinhamento: Métricas do Dashboard Bento vs. Nova Planilha do Rone (Outubro/2026)

**Data de Criação:** 26 de Outubro de 2026  
**Arquivo Analisado:** `docs/Rone/Outubro/IND_SLA_GERAL_GOV_CORP - OUT_2026 DL.xlsx` (Atualizado em 26/10/2026 às 16:28:42)  
**Tamanho da Nova Base:** 8.916 linhas na aba `Base DL`  
**Problema Reportado:** Os cards do Dashboard Executivo Bento (Visão Geral da Operação) estão exibindo valores muito divergentes do BI:
- **SLA da Operação:** Exibe `89.03%` (no BI: SP é `96.39%`, GERAL com urnas é `94.59%`)
- **Perdas - Falha Técnica:** Exibe `2.9% (252 ocorrências)` (no BI: SP é `1.83%`, PR é `6.58%`, PE é `1.46%`)
- **Reincidências:** Exibe `15.6% (998 reincidências)` (no BI: individual das equipes varia entre `4%` e `10%`)
- **Consumo de Peças:** Exibe `51.7% (3.230 peças)` (no BI: meta é `<= 25%`, SP é `24.19%`, PR é `23.90%`)

---

## 1. Diagnóstico das Causas Raízes

### Causa 1: Discrepância nos Cards Executivos (`id_tecnico == 0`)
Quando o usuário acessa o dashboard administrativo sem filtrar um técnico ou supervisor específico, o frontend envia `id_tecnico = 0` para os endpoints:
1. `GET /api/v1/dashboard/tecnico/0/sla-segmentos`
2. `GET /api/v1/dashboard/tecnico/0/perdas`
3. `GET /api/v1/dashboard/tecnico/0/reincidentes-semanais`
4. `GET /api/v1/dashboard/tecnico/0/pecas-distribuicao`

No backend ([`backend_python/routes/dashboard.py`](file:///c:/Users/marci/Documents/Positivo/Projetos/DigitalTwin-Vercel/Digital-Twin/backend_python/routes/dashboard.py)):
- **SLA:** Quando `id_tecnico == 0`, o backend executa `_calc_segmentos` sobre `chamados ch WHERE chamado NOT IN tb_chamado`, incluindo **parceiros terceirizados e chamados não homologados** da base raw do Databricks (22.495 registros), puxando o SLA para **89.03%** (que coincide com os 89.62% dos Parceiros/Terceiros no BI).
- **Perdas:** Conta **todas** as perdas de todos os centros de trabalho cadastrados em `tb_chamado` (252 perdas sobre 8.955 chamados = 2.81% arredondado para 2.9%), em vez de filtrar apenas as bases elegíveis da campanha Brilha Mais (`FILIAL SP`, `FILIAL MG`, `PRÓPRIA SEM SP`).
- **Peças:** Soma 3.230 peças elegíveis do Brasil inteiro e divide por 6.248 chamados computacionais = **51.7%**! Na campanha oficial, o consumo de peças é avaliado individualmente ou por base operacional (SP = 24.19%, PR = 23.90%).

### Causa 2: Atualização dos Números na Nova Planilha do Rone
A nova planilha possui 8.916 chamados na `Base DL`. Os números consolidados na aba `RESULTADO BRILHA MAIS` desta nova planilha são:
- **São Paulo:** SLA = **96.39%** | Perdas = **1.83%** | Peças Equipe = **24.19%**
- **Minas Gerais:** SLA = **95.30%** | Perdas = **1.99%** | Peças Equipe = **27.41%**
- **Paraná:** SLA = **87.62%** | Perdas = **6.58%** | Peças Equipe = **23.90%**
- **Pernambuco + Alagoas:** SLA = **95.63%** | Perdas = **1.46%** | Peças Equipe = **27.78%**

---

## 2. Plano de Ação em 3 Fases

### Fase 1: Ingestão e Sincronização dos Novos Dados
1. Importar os 8.916 registros da nova `Base DL` para a tabela `chamados_sla` e atualizar `tb_chamado` garantindo a exclusão de improdutivos e cancelados.
2. Atualizar as abas `Consumo Peças` e `EncerradosRRC` conforme o novo arquivo.

### Fase 2: Correção dos Endpoints do Dashboard Executivo (`id_tecnico == 0`)
Ajustar [`backend_python/routes/dashboard.py`](file:///c:/Users/marci/Documents/Positivo/Projetos/DigitalTwin-Vercel/Digital-Twin/backend_python/routes/dashboard.py) e [`frontend_react/api/routes/dashboard.py`](file:///c:/Users/marci/Documents/Positivo/Projetos/DigitalTwin-Vercel/Digital-Twin/frontend_react/api/routes/dashboard.py):
1. **`get_tecnico_sla_segmentos`**:
   - Quando `id_tecnico == 0` e nenhuma equipe for selecionada, filtrar apenas os chamados de centros de trabalho pertencentes às filiais e bases próprias da campanha (`tipo_atp IN ('FILIAL SP', 'FILIAL MG', 'PRÓPRIA SEM SP')`), eliminando parceiros terceiros não participantes.
2. **`get_tecnico_perdas` e `get_tecnico_perdas_semanais`**:
   - Escopar o total de perdas e denominador estritamente para as bases próprias participantes da campanha.
3. **`get_tecnico_pecas_distribuicao`**:
   - Alinhar o denominador com a regra homologada de chamados de atendimento on-site elegíveis das bases participantes.
4. **`get_tecnico_reincidentes_semanais`**:
   - Escopar as reincidências para chamados das bases próprias participantes.

### Fase 3: Validação dos Cards do Dashboard Bento
Executar testes automatizados verificando que os valores retornados para o Dashboard Bento convergem para os valores do BI do Rone:
- SLA Operação no card geral: alinhado à média ponderada das operações próprias do BI (~95%).
- Perdas no card geral: alinhado a ~1.8% - 2.0%.
- Consumo de peças: alinhado a ~24% - 26%.

---

## 3. Checklist de Verificação e Entrega

- [ ] Nova planilha lida e processada sem perda de dados
- [ ] Endpoints `/dashboard/tecnico/0/*` corrigidos para escopo da campanha
- [ ] Código sincronizado entre `backend_python` e `frontend_react/api`
- [ ] Teste de carga e validação dos 4 cards do Bento Dashboard
- [ ] Relatório final com comparativo antes/depois das porcentagens dos cards
