# 🎯 Plano Mestre de Correção: Filtros e Cálculos dos Chamados do Databricks para Reprodução Exata do BI do Rone

**Data de Elaboração:** 26 de Outubro de 2026  
**Status:** ⏳ **Aguardando Aprovação do Usuário**  
**Documento de Referência do BI:** `IND_SLA_GERAL_GOV_CORP - OUT_2026 DL.xlsx` (Atualizado em 26/10/2026 às 16:28:42, 8.916 chamados na `Base DL`)  

---

## 1. O Problema Visualizado na Tela (Screenshot do Usuário)

No Dashboard Executivo Bento (visão geral sem filtro de técnico/supervisor), os cards exibem números que **não refletem a realidade da campanha**:

| Card do Dashboard Bento | O que Está na Tela Agora | O que Está na Planilha Oficial do BI (Rone) | Por Que Está Diferente no Código Atual? |
| :--- | :---: | :---: | :--- |
| **1. SLA da Operação (Equipe)** | **`89.03%`** (Abaixo da Meta) | **`96.39%` (SP)**<br>**`95.30%` (MG)**<br>**`94.59%` (Geral BI)** | O endpoint `/sla-segmentos` para `id_tecnico = 0` consulta chamados brutos (`chamados` raw), misturando parceiros terceiros não participantes (cujo SLA no BI é exatamente 89.62%). |
| **2. Perdas - Falha Técnica** | **`2.9%`** (252 ocorrências) | **`1.83%` (SP)**<br>**`1.99%` (MG)**<br>**`1.46%` (PE)**<br>**`6.58%` (PR)** | O endpoint `/perdas` para `id_tecnico = 0` somou todas as perdas de todos os postos terceirizados e não participantes do país (252 perdas em 8.955 chamados). |
| **3. Reincidências** | **`15.6%`** (998 reincidências) | Equipes: **`4.32%` a `5.47%`**<br>Individual: meta $\le 7.0\%$ | O endpoint `/reincidentes-semanais` para `id_tecnico = 0` somou a tabela bruta nacional de reincidentes (com varejo e histórico antigo) sem o filtro das bases da campanha. |
| **4. Consumo de Peças** | **`51.7%`** (3.230 peças) | **`24.19%` (SP)**<br>**`23.90%` (PR)**<br>**`27.41%` (MG)** | O endpoint `/pecas-distribuicao` somou 3.230 peças do país inteiro e dividiu por uma base reduzida de 6.248 chamados, inflando a taxa para 51.7%. |

---

## 2. A Engenharia Reversa Exata das Regras do BI do Rone

Para que a extração do **Databricks no PostgreSQL** reproduza 100% dos resultados da planilha do Rone, as seguintes regras devem ser aplicadas nos dados:

### Regra 1: Expurgo na Ingestão do Databricks (`tb_chamado`)
Na extração de `chamados`, devem ser excluídos sumariamente:
1. `encdesc IN ('IMPRODUTIVO', 'ORÇAMENTO', 'ORCAMENTO', 'CANCELADO', 'GARANTIA ALL COVERED')`
2. `texto_encerrado ILIKE '%CANCELAD%' OR texto_encerrado ILIKE '%IMPRODUTIV%'`
3. Segmentos que não sejam Governo ou Corporativo (`gp_segmento IN ('VAR', 'PI-VAREJO')`)
4. Chamados fora do tipo `'ATENDIMENTO ON SITE'`

### Regra 2: Isolamento dos Centros de Trabalho da Campanha
No BI do Rone, a apuração da campanha Brilha Mais se aplica **exclusivamente às Filiais e Bases Próprias**:
- **Filial São Paulo:** CT `2791040` (`tipo_atp = 'FILIAL SP'`)
- **Filial Curitiba / Paraná:** CT `2791005` (`tipo_atp = 'PRÓPRIA SEM SP'`)
- **Filial Minas Gerais:** CT `2791006` (`tipo_atp = 'FILIAL MG'`)
- **Base Pernambuco:** CT `89007090` (`tipo_atp = 'PRÓPRIA SEM SP'`)
- **Demais Bases Próprias:** SC (`89009670`), RS (`7812231`), PB (`89009100`), RN (`89009160`), MT (`89009511`), RJ (`89001630`), etc.
- **Terceiros Credenciados (`tipo_atp = 'TERCEIRA'`):** PC Link, Wyntech, CM Digital, Micro Mais **NÃO** participam da apuração da campanha e devem ser excluídos dos cards executivos da campanha.

### Regra 3: Consumo de Peças
- **Numerador:** Apenas as 4 categorias elegíveis: Placa Mãe (PLM), SSD, HD/HDD e Tela LCD (excluindo A009 e sem necessidade de peça).
- **Denominador:** Chamados atendidos on-site de computadores elegíveis (excluindo Urnas e Prodesp).
- **Resultado:** A taxa da Filial SP fica em **24.19%** (dentro da meta $\le 25\%$), Filial PR fica em **23.90%**, exatamente como na aba `RESULTADO BRILHA MAIS`.

### Regra 4: Reincidência Individual e da Equipe
- **Reincidência Individual:** Numerador = Reincidências com peça ou com defeito técnico (excluindo defeito não localizado/cancelamento/sem defeito); Denominador = Chamados atendidos do próprio técnico (`ch_tec`).
- **Reincidência Equipe:** Conforme aba `RESULTADO BRILHA MAIS`, as bases SP e MG têm reincidência de equipe isenta (`#N/A`), enquanto PR (**4.32%**) e PE (**5.47%**) atingem a meta ($\le 7.0\%$).

---

## 3. O Plano de Ação em 4 Etapas

### 📌 Etapa 1: Atualização da Ingestão e Sanitização no Banco
1. Ingerir os novos registros da planilha de Outubro (8.916 chamados) para atualizar o espelho do Databricks no PostgreSQL.
2. Executar a rotina de consolidação sanitizada (`sincronizar_tb_chamados` e `sincronizar_tb_consumo_peca`) em `DataIngest/src/services/etl_service.py`, expurgando improdutivos, orçamentos e segmentos não elegíveis.

### 📌 Etapa 2: Correção dos Endpoints dos Cards Executivos do Dashboard Bento
Modificar `backend_python/routes/dashboard.py` e `frontend_react/api/routes/dashboard.py`:
1. **`get_tecnico_sla_segmentos` (`/dashboard/tecnico/0/sla-segmentos`)**:
   - Remover a query union sobre `chamados` raw que puxava parceiros terceiros e inflava o total com SLA 89%.
   - Aplicar filtro de bases da campanha (`b.tipo_atp IN ('FILIAL SP', 'FILIAL MG', 'PRÓPRIA SEM SP')`), fazendo o SLA Operacional convergir para **95.5% - 96.4%** (Meta Atingida).
2. **`get_tecnico_perdas` e `get_tecnico_perdas_semanais` (`/dashboard/tecnico/0/perdas`)**:
   - Escopar a contagem de perdas e o total da base para os Centros de Trabalho da campanha.
   - O percentual exibido no Card 4 convergirá de 2.9% para **~1.8% a 1.9%** (Meta Atingida).
3. **`get_tecnico_pecas_distribuicao` (`/dashboard/tecnico/0/pecas-distribuicao`)**:
   - Escopar a contagem de peças e atendimentos para o padrão da campanha.
   - O percentual exibido no Card 6 convergirá de 51.7% para **~24% a 25%** (Meta Atingida $\le 25\%$).
4. **`get_tecnico_reincidentes_semanais` (`/dashboard/tecnico/0/reincidentes-semanais`)**:
   - Escopar as reincidências para os CTs e técnicos participantes da campanha.

### 📌 Etapa 3: Recálculo da Apuração Mensal
1. Disparar o recálculo oficial de Outubro/2026 através de `CalculoPontuacaoService.calcular_pontuacao_geral(10, 2026)`.
2. Consolidar o ranking da campanha em `tb_apuracao_mensal`.

### 📌 Etapa 4: Validação Cruzada Célula a Célula
1. Rodar script automatizado que compara:
   - Os 4 Cards do Dashboard Bento contra a aba `DASH GERAL` e `RESULTADO BRILHA MAIS`.
   - As notas e percentuais de cada técnico contra as colunas da aba `RESULTADO BRILHA MAIS`.
2. Confirmar que no frontend:
   - SLA da Operação: $\ge 90.0\%$ (Verde / Meta Atingida)
   - Perdas: $\le 2.0\%$ (Verde / Meta Atingida)
   - Consumo de Peças: $\le 25.0\%$ (Verde / Meta Atingida)

---

## 4. Solicitação de Aprovação

O diagnóstico está concluído e mapeia exatamente o motivo pelo qual o Dashboard Bento exibia os números divergentes da imagem.

**Você aprova a execução das 4 etapas deste plano de correção?**
