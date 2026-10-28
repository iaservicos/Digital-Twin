# Relatório de Auditoria Arquitetural do Banco de Dados
**Projeto:** Digital Twin - Brilha Mais & Sistema de Frotas  
**Data:** 27 de Outubro de 2026  
**Ambiente:** PostgreSQL (Supabase Pooler AWS US-East-1)  
**Status da Ação:** Somente Leitura (Nenhuma alteração aplicada sem aprovação)

---

## 1. Sumário Executivo

Após a auditoria detalhada de todas as relações físicas, views, volumes e restrições de chave estrangeira (FK), a resposta direta é: **O banco de dados NÃO está com uma arquitetura Clean e unificada.**

Atualmente, o banco funciona como um **monólito relacional compartilhado**, onde três universos conceituais completamente distintos coabitam desordenadamente no schema padrão `public`:

1. **Core Brilha Mais (18 Tabelas + 9 Views | ~768 MB):** Ingestão Databricks, apuração mensal de KPIs, gamificação, ranking técnico, autenticação e estrutura canônica de colaboradores.
2. **Sistema de Frotas & Valecard (21 Tabelas + 5 Views | ~1.7 MB):** Veículos, multas, custódias, manutenções, telemetria, postos, cartões e faturamento Valecard. **Este ecossistema inteiro não é utilizado por nenhuma rota ou tela do Brilha Mais.**
3. **Tabelas Mortas, Legadas e Duplicadas (11 Tabelas | ~1.3 MB):** Sobras de migrações antigas, tabelas com `0 linhas` duplicando tabelas oficiais e tabelas legadas renomeadas após a V91.

> [!IMPORTANT]
> **Total Atual:** **50 Tabelas Físicas (BASE TABLE)** + **14 Views**.  
> O sistema Brilha Mais necessita de apenas **18 tabelas ativas**. As outras 32 tabelas pertencem a Frotas (21 tabelas) ou são lixo histórico/redundante (11 tabelas).

---

## 2. Inventário Completo das 50 Tabelas Físicas

Abaixo está o mapeamento exato de todas as tabelas físicas do banco, ordenadas por volume e categorizadas por domínio de negócio:

### 2.1. Tabelas Ativas do Brilha Mais (18 Tabelas | 768.4 MB)

| Tabela | Linhas | Tamanho | Finalidade no Brilha Mais |
| :--- | :---: | :---: | :--- |
| `pecas` | 1.357.212 | 696.36 MB | Tabela analítica bruta com consumo de peças extraído do Databricks. |
| `chamados` | 57.071 | 44.59 MB | Chamados brutos extraídos do Databricks (Base DL completa). |
| `tb_chamado` | 10.040 | 9.05 MB | Chamados operacionais limpos e validados do mês em apuração. |
| `reincidentes` | 3.679 | 7.59 MB | Chamados reincidentes brutos extraídos do Databricks. |
| `tb_encerrados_rrc` | 5.462 | 5.55 MB | Encerramentos de RRC utilizados no cálculo oficial de reincidência. |
| `tb_apuracao_mensal` | 586 | 2.73 MB | Apuração mensal consolidada de pontuação, faixas e ranking técnico. |
| `tb_foto_perfil` | 8 | 1.89 MB | Fotos de perfil dos técnicos e supervisores em base64. |
| `tb_colaborador` | 656 | 0.56 MB | **Entidade Canônica Master:** dados cadastrais, cargo, status e liderança (`id_gestor`). |
| `tb_sessao_acesso` | 599 | 0.39 MB | Auditoria de acessos, dispositivos, IP e pings de sessão ativa. |
| `tb_base_atp` | 28 | 0.36 MB | Cadastro das 28 bases operacionais da Positivo e seus supervisores titulares. |
| `tb_usuario` | 537 | 0.30 MB | **Camada de Autenticação & RBAC:** senhas hash, perfis (`PADRAO`, `ADMIN`, `MODERADOR`). |
| `tb_base_atp_municipios`| 1.044 | 0.17 MB | Mapeamento geográfico de municípios atendidos por cada base ATP. |
| `tb_colaborador_base` | 360 | 0.10 MB | Associação N:N entre colaboradores e bases ATP (principal e secundárias). |
| `flyway_schema_history`| 83 | 0.08 MB | Tabela oficial de versionamento e governança de migrações do Flyway. |
| `tb_sync_status` | 1 | 0.06 MB | Status e timestamps da sincronização automática com o Databricks. |
| `tb_campanha` | 1 | 0.05 MB | Parâmetros e vigência da campanha atual do Brilha Mais. |
| `tb_regra_kpi` | 6 | 0.03 MB | Definição das regras de negócio dos 4 KPIs operacionais (SLA, Perdas, Reincidência, Peças). |
| `tb_faixa_pontuacao` | 10 | 0.02 MB | Faixas de corte de pontuação (Ouro, Prata, Bronze, etc.). |

---

### 2.2. Tabelas do Sistema de Frotas & Valecard (21 Tabelas | 1.7 MB)

Criadas entre setembro e outubro pelas migrações Flyway `V70-V77` e `V82-V88`. **Nenhuma rota do backend do Brilha Mais acessa essas tabelas.**

| Tabela | Linhas | Tamanho | Finalidade no Sistema de Frotas |
| :--- | :---: | :---: | :--- |
| `tb_frota_multas` | 309 | 0.30 MB | Infrações de trânsito vinculadas a veículos e condutores. |
| `tb_frota_veiculos` | 222 | 0.17 MB | Cadastro da frota de veículos operacionais (placa, modelo, chassi). |
| `tb_frota_manutencoes` | 158 | 0.15 MB | Ordens de manutenção preventiva e corretiva da frota. |
| `tb_frota_custodias` | 152 | 0.13 MB | Termos de custódia e posse do veículo pelo técnico. |
| `tb_valecard_cartoes` | 1 | 0.12 MB | Cadastro de cartões de combustível Valecard atribuídos aos veículos. |
| `tb_valecard_motoristas`| 0 | 0.12 MB | Cadastro de condutores autorizados no convênio Valecard. |
| `tb_valecard_transacoes`| 0 | 0.12 MB | Transações de abastecimento registradas pela Valecard. |
| `tb_valecard_responsaveis`| 0 | 0.11 MB | Responsáveis operacionais pelos cartões Valecard. |
| `tb_valecard_veiculos` | 0 | 0.11 MB | Veículos homologados na plataforma Valecard. |
| `tb_valecard_vinculos` | 0 | 0.11 MB | Histórico de vínculo entre técnico, veículo e cartão Valecard. |
| `tb_valecard_alteracoes_limite`| 0 | 0.09 MB | Solicitações de alteração de limite de combustível. |
| `tb_valecard_estornos` | 0 | 0.09 MB | Estornos e contestações de transações de combustível. |
| `tb_valecard_faturamento`| 0 | 0.08 MB | Faturas mensais consolidadas enviadas pela Valecard. |
| `tb_valecard_faturamento_itens`| 0 | 0.08 MB | Itens detalhados de faturamento da fatura Valecard. |
| `tb_valecard_solicitacoes_cartao`| 0 | 0.06 MB | Solicitações de novas vias ou novos cartões Valecard. |
| `tb_frota_locadoras` | 1 | 0.04 MB | Locadoras de veículos parceiras (ex: Unidas, Localiza). |
| `tb_frota_sinistros` | 0 | 0.04 MB | Registro de acidentes, colisões e boletins de ocorrência. |
| `tb_frota_alertas_combustivel` | 0 | 0.03 MB | Alertas de anomalia de consumo gerados por telemetria e abastecimento. |
| `tb_frota_oficinas` | 0 | 0.02 MB | Oficinas credenciadas para manutenção mecânica e funilaria. |
| `tb_frota_telemetria` | 0 | 0.02 MB | Dados brutos de telemetria veicular (odômetro, velocidade, ignição). |
| `tb_frota_orgaos_autuadores` | 0 | 0.02 MB | Órgãos autuadores de trânsito (DETRAN, PRF, Prefeituras). |

---

### 2.3. Tabelas Mortas, Legadas ou Redundantes (11 Tabelas | 1.3 MB)

Tabelas que estão consumindo espaço, poluindo o catálogo de tabelas e que **podem ser expurgadas com segurança**:

| Tabela | Linhas | Tamanho | Motivo da Obsolescência / Redundância |
| :--- | :---: | :---: | :--- |
| `tb_tecnico_legacy` | 651 | 0.96 MB | Tabela legada renomeada na V91. Substituída 100% pela tabela canônica `tb_colaborador` e view `tb_tecnico`. |
| `tb_tecnico_base_legacy`| 281 | 0.13 MB | Substituída 100% por `tb_colaborador_base` e view `tb_tecnico_base`. |
| `tb_supervisor_legacy` | 20 | 0.12 MB | Substituída 100% por `tb_colaborador` e view `tb_supervisor`. |
| `tb_backup_senhas_migracao` | 278 | 0.08 MB | Tabela de backup temporário criada durante a migração de senhas da V60/V78. Não tem utilidade no sistema. |
| `tb_coordenador` | 4 | 0.04 MB | Estrutura hierárquica legada anterior à V78/V91. A hierarquia agora reside no campo `id_gestor` de `tb_colaborador`. |
| `tb_gerente` | 1 | 0.04 MB | Mesma situação de `tb_coordenador`. Estrutura legada obsoleta. |
| `chamados_sla` | 0 | 0.06 MB | Tabela com 0 linhas. O cálculo de SLA oficial é alimentado via `chamados` e `tb_chamado`. |
| `reincidencia` | 0 | 0.06 MB | Tabela com 0 linhas (no singular). A tabela real populada do Databricks é `reincidentes` (com 3.679 linhas). |
| `encerrados_rrc` | 0 | 0.05 MB | Tabela com 0 linhas. A tabela real é `tb_encerrados_rrc` (com 5.462 linhas). |
| `tb_consumo_peca` | 0 | 0.05 MB | Tabela com 0 linhas. A tabela real populada com 1.35 milhão de registros é `pecas`. |
| `tb_schema_migrations` | 2 | 0.02 MB | Tabela de versionamento manual anterior à adoção do Flyway (`flyway_schema_history`). |

---

## 3. Mapeamento das 14 Views do Banco

| View | Pertence a | Finalidade |
| :--- | :---: | :--- |
| `tb_tecnico` | Brilha Mais | View de compatibilidade sobre `tb_colaborador` com resolução de gestor e bases. |
| `tb_supervisor` | Brilha Mais | View de compatibilidade sobre `tb_colaborador` para roles de liderança (saneada na V93). |
| `tb_tecnico_base` | Brilha Mais | View de compatibilidade sobre `tb_colaborador_base`. |
| `vw_chamados_por_tecnico` | Brilha Mais | Agregação de chamados por técnico para relatórios rápidos. |
| `vw_indicadores_tecnico` | Brilha Mais | Indicadores consolidados de produtividade. |
| `vw_sla_por_tecnico` | Brilha Mais | Percentual de SLA atingido por técnico. |
| `vw_apuracao_pontos` | Brilha Mais | Pontuação e classificação de técnicos na campanha. |
| `vw_eficiencia_pecas` | Brilha Mais | Taxa de utilização de peças por atendimento. |
| `vw_ranking_mensal` | Brilha Mais | Ranking mensal por supervisor e filial. |
| `vw_frota_painel_geral` | Frotas | Visão agregada de veículos ativos, manutenções e multas. |
| `vw_frota_multas_pendentes_indicacao` | Frotas | Multas de trânsito aguardando indicação do condutor infrator. |
| `vw_frota_alertas_manutencao` | Frotas | Veículos com manutenção preventiva vencida ou próxima. |
| `vw_frota_alerta_condutor_inativo` | Frotas | Veículos sob custódia de técnicos inativados em `tb_colaborador`. |
| `vw_frota_brilha_mais_integrado` | **Ponte Híbrida** | View que cruzava notas do Brilha Mais com infrações de frota (atualmente inativa). |

---

## 4. O Acoplamento entre o Brilha Mais e o Sistema de Frotas

A análise das 54 Foreign Keys revelou exatamente onde os dois sistemas se tocam:

```mermaid
graph TD
    subgraph "Core Brilha Mais (public)"
        Colab["tb_colaborador (Cadastro Master)"]
        Base["tb_base_atp (Bases ATP)"]
        Chamados["tb_chamado / pecas / reincidentes"]
        Apuracao["tb_apuracao_mensal"]
    end

    subgraph "Sistema de Frotas & Valecard (public)"
        Veiculos["tb_frota_veiculos"]
        Custodia["tb_frota_custodias"]
        Multas["tb_frota_multas"]
        Sinistros["tb_frota_sinistros"]
        Combustivel["tb_frota_alertas_combustivel"]
        Valecard["tb_valecard_* (11 tabelas)"]
    end

    %% Acoplamentos (Pontes)
    Custodia -->|id_tecnico| Colab
    Multas -->|id_tecnico| Colab
    Sinistros -->|id_tecnico| Colab
    Combustivel -->|id_tecnico| Colab
    Valecard -->|id_tecnico| Colab
    Veiculos -->|id_base| Base
    Valecard -->|id_veiculo| Veiculos
    Multas -->|id_veiculo| Veiculos
    Custodia -->|id_veiculo| Veiculos
```

### Conclusão do Acoplamento:
1. **O Brilha Mais NÃO depende da Frota:** O código do Digital Twin não lê nenhuma tabela de veículos, multas ou Valecard.
2. **A Frota depende apenas de 2 tabelas do Brilha Mais:**
   - `tb_colaborador`: para saber quem é o condutor do veículo ou portador do cartão.
   - `tb_base_atp`: para saber em qual base o veículo está alocado.
3. **Não há acoplamento transacional:** Nenhuma tabela de chamados, peças ou pontos do Brilha Mais é referenciada pela Frota.

---

## 5. Proposta Arquitetural: Opções para Separação

Para atender ao seu pedido de uma arquitetura limpa e separação definitiva entre o Brilha Mais e o Sistema de Frotas, apresentamos duas alternativas:

### Opção 1: Separação Lógica em Schemas no Mesmo PostgreSQL (Altamente Recomendada)

Em vez de deixar todas as 50 tabelas misturadas no schema `public`, utilizamos os namespaces nativos do PostgreSQL:

1. **Schema `public` (ou `brilha_mais`):**
   - Mantém as 18 tabelas exclusivas do Brilha Mais.
   - Remove as 11 tabelas mortas.
   - Fica 100% limpo, leve e sem poluição visual.
2. **Novo Schema `frotas`:**
   - Movemos as 21 tabelas de frotas e 5 views para dentro do schema `frotas` (ex: `frotas.tb_veiculos`, `frotas.tb_multas`, `frotas.tb_valecard_*`).
   - O projeto `SistemaFrotas` configura o `search_path = frotas, public;` e continua funcionando normalmente.
   - As Foreign Keys para `public.tb_colaborador` continuam funcionando perfeitamente sem duplicar cadastros de motoristas!
3. **Vantagens:**
   - **Custo zero:** Não requer contratar outro banco de dados no Supabase/AWS.
   - **Zero duplicidade:** O cadastro de colaboradores permanece único.
   - **Transição em minutos:** Executado via simples comandos `ALTER TABLE ... SET SCHEMA frotas;`.

---

### Opção 2: Separação Física em Banco de Dados Separado (Isolamento 100%)

Criar um segundo banco de dados no Supabase/PostgreSQL exclusivo para o `SistemaFrotas`:

1. Exportar (dump) as 21 tabelas de frotas e suas 5 views para o novo banco.
2. Dropar as 21 tabelas de frotas do banco atual do Brilha Mais.
3. No novo banco da Frota, criar uma tabela própria de motoristas/colaboradores ou configurar sincronização via API.
4. **Vantagens:** Isolamento físico completo; falhas ou cargas na frota não afetam o Brilha Mais.
5. **Desvantagens:** Custo adicional de outra instância de banco e necessidade de manter a sincronização de colaboradores entre os dois bancos.

---

### Ação Prévia Recomendada: Faxina das 11 Tabelas Mortas (Saneamento Imediato)

Independentemente da opção escolhida para a Frota, o banco atual possui 11 tabelas que comprovadamente não agregam valor e estão vazias ou obsoletas:
- `tb_tecnico_legacy`, `tb_tecnico_base_legacy`, `tb_supervisor_legacy`
- `tb_coordenador`, `tb_gerente`
- `reincidencia`, `encerrados_rrc`, `tb_consumo_peca`, `chamados_sla`
- `tb_backup_senhas_migracao`, `tb_schema_migrations`

> [!TIP]
> A remoção dessas 11 tabelas pode ser feita via uma nova migração Flyway `V94__limpeza_tabelas_legadas_e_redundantes.sql`, reduzindo imediatamente a complexidade do banco de 50 para 39 tabelas.

---

## 6. Plano de Ação para Aprovação

Para prosseguirmos de forma segura e controlada, solicitamos sua decisão sobre qual caminho seguir:

1. **Aprovar a Fase 1 (Saneamento Imediato):** Criar e aplicar a migração Flyway `V94` para dropar com segurança as 11 tabelas mortas/redundantes?
2. **Qual estratégia de separação da Frota você prefere?**
   - **Opção 1 (Schema `frotas` no mesmo banco):** Rápida, sem custos e mantendo o vínculo limpo de colaboradores.
   - **Opção 2 (Banco de dados separado para Frota):** Criação de um banco dedicado exclusivamente ao projeto `SistemaFrotas`.
