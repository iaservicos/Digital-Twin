# Plano de Execução Atualizado: Reset do Flyway, Baseline V1 e Clean Architecture
*(Exclusão Total do Domínio de Frotas e Consolidação Exclusiva do Brilha Mais / Digital Twin)*

**Projeto:** Digital Twin - Brilha Mais  
**Documento de Planejamento:** `plano_reset_flyway_baseline_e_clean_architecture.md`  
**Data:** 27 de Outubro de 2026  
**Decisão do Usuário:** *"Vamos excluir tudo referente a frota e manter o que faz parte do brilha mais e digital twin"*  
**Status:** ⏳ **Aguardando Aprovação Final para Execução**

---

## 1. Visão Geral e Nova Diretriz Arquitetural

Conforme sua diretriz explícita, **o Sistema de Frotas e o convênio Valecard serão completamente removidos deste banco de dados**. O banco será purificado para conter **única e exclusivamente** os dados e a inteligência do **Brilha Mais e do Digital Twin**.

### Resumo Quantitativo da Transformação:
* **Tabelas Físicas:** Redução de **50 tabelas** para **18 tabelas canônicas** (32 tabelas eliminadas: 21 de frota + 11 mortas).
* **Views do Banco:** Redução de **14 views** para **9 views** (5 views de frota eliminadas).
* **Flyway Migrations:** Redução de **83 versões fragmentadas** para **1 Migration Baseline Mestre (`V1`)**, reiniciando o histórico com Rank 1.
* **Volume Preservado:** 100% dos dados reais do Brilha Mais (**1.35M de peças, 57k chamados brutos, 10k chamados limpos, 656 colaboradores, 537 usuários e apurações**) permanecerão perfeitamente intactos.

---

## 2. Mapa de Destino de Cada Tabela

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                              SITUAÇÃO ATUAL: 50 TABELAS                                │
├──────────────────────────────┬─────────────────────────────┬───────────────────────────┤
│   MANTER (BRILHA MAIS)       │   EXCLUIR (FROTAS/VALECARD) │   EXCLUIR (TABELAS MORTAS)│
│   18 Tabelas Canônicas       │   21 Tabelas a Dropar       │   11 Tabelas a Dropar     │
├──────────────────────────────┼─────────────────────────────┼───────────────────────────┤
│ 1. pecas (1.35M linhas)      │ 1. tb_frota_multas          │ 1. tb_tecnico_legacy      │
│ 2. chamados (57k linhas)     │ 2. tb_frota_veiculos        │ 2. tb_tecnico_base_legacy │
│ 3. tb_chamado (10k linhas)   │ 3. tb_frota_manutencoes     │ 3. tb_supervisor_legacy   │
│ 4. reincidentes (3.6k linhas)│ 4. tb_frota_custodias       │ 4. tb_coordenador         │
│ 5. tb_encerrados_rrc (5.4k)  │ 5. tb_frota_locadoras       │ 5. tb_gerente             │
│ 6. tb_apuracao_mensal        │ 6. tb_frota_sinistros       │ 6. chamados_sla (0 linhas)│
│ 7. tb_colaborador (Master)   │ 7. tb_frota_alertas_combust │ 7. reincidencia (0 linhas)│
│ 8. tb_colaborador_base       │ 8. tb_frota_oficinas        │ 8. encerrados_rrc (0 lin) │
│ 9. tb_base_atp (28 bases)    │ 9. tb_frota_telemetria      │ 9. tb_consumo_peca (0 lin)│
│ 10. tb_base_atp_municipios   │ 10. tb_frota_orgaos_autuado │ 10. tb_backup_senhas_migr │
│ 11. tb_usuario (RBAC / Auth) │ 11. tb_valecard_cartoes     │ 11. tb_schema_migrations  │
│ 12. tb_sessao_acesso         │ 12. tb_valecard_motoristas  │                           │
│ 13. tb_foto_perfil           │ 13. tb_valecard_transacoes  │                           │
│ 14. tb_regra_kpi             │ 14. tb_valecard_responsaveis│                           │
│ 15. tb_faixa_pontuacao       │ 15. tb_valecard_veiculos    │                           │
│ 16. tb_campanha              │ 16. tb_valecard_vinculos    │                           │
│ 17. tb_sync_status           │ 17. tb_valecard_alter_limite│                           │
│ 18. flyway_schema_history    │ 18. tb_valecard_estornos    │                           │
│                              │ 19. tb_valecard_faturamento │                           │
│                              │ 20. tb_valecard_fat_itens   │                           │
│                              │ 21. tb_valecard_solic_cartao│                           │
└──────────────────────────────┴─────────────────────────────┴───────────────────────────┘
```

### Views que serão Eliminadas (5 views de frota):
* `DROP VIEW IF EXISTS vw_frota_painel_geral CASCADE;`
* `DROP VIEW IF EXISTS vw_frota_multas_pendentes_indicacao CASCADE;`
* `DROP VIEW IF EXISTS vw_frota_alertas_manutencao CASCADE;`
* `DROP VIEW IF EXISTS vw_frota_alerta_condutor_inativo CASCADE;`
* `DROP VIEW IF EXISTS vw_frota_brilha_mais_integrado CASCADE;`

### Views que serão Mantidas (9 views exclusivas do Brilha Mais):
* `tb_tecnico` (View com resolução de gestores e bases)
* `tb_supervisor` (View com gatilho INSTEAD OF de escrita transparente)
* `tb_tecnico_base` (View de vínculos N:N com bases ATP)
* `vw_chamados_por_tecnico`
* `vw_indicadores_tecnico`
* `vw_sla_por_tecnico`
* `vw_apuracao_pontos`
* `vw_eficiencia_pecas`
* `vw_ranking_mensal`

---

## 3. O que Acontece com as Chaves Estrangeiras?

As 13 Foreign Keys das tabelas de frotas que apontavam para `tb_colaborador` (`tb_frota_multas.id_tecnico`, `tb_valecard_*.id_tecnico`, `tb_frota_custodias.id_tecnico`, etc.) e a FK de `tb_frota_veiculos.id_base -> tb_base_atp` serão **automaticamente e limpidamente destruídas** no momento do `DROP ... CASCADE` dessas tabelas.

As tabelas centrais `tb_colaborador`, `tb_usuario` e `tb_base_atp` ficarão **completamente desoneradas de qualquer dependência externa**.

---

## 4. Plano Passo a Passo de Execução

### Fase 0: Salvaguarda e Auditoria Prévia
1. Executar verificação volumétrica das 18 tabelas que serão preservadas, gravando contagens de controle.
2. Encerrar conexões `idle in transaction` para evitar bloqueios de lock durante a execução do DDL.

### Fase 1: Expurgo Completo do Domínio de Frotas e Valecard (32 Tabelas + 5 Views)
Executar script em transação segura:
```sql
BEGIN;

-- 1. Excluir Views de Frotas
DROP VIEW IF EXISTS vw_frota_painel_geral CASCADE;
DROP VIEW IF EXISTS vw_frota_multas_pendentes_indicacao CASCADE;
DROP VIEW IF EXISTS vw_frota_alertas_manutencao CASCADE;
DROP VIEW IF EXISTS vw_frota_alerta_condutor_inativo CASCADE;
DROP VIEW IF EXISTS vw_frota_brilha_mais_integrado CASCADE;

-- 2. Excluir as 21 Tabelas de Frota e Valecard
DROP TABLE IF EXISTS tb_valecard_solicitacoes_cartao CASCADE;
DROP TABLE IF EXISTS tb_valecard_faturamento_itens CASCADE;
DROP TABLE IF EXISTS tb_valecard_faturamento CASCADE;
DROP TABLE IF EXISTS tb_valecard_estornos CASCADE;
DROP TABLE IF EXISTS tb_valecard_alteracoes_limite CASCADE;
DROP TABLE IF EXISTS tb_valecard_vinculos CASCADE;
DROP TABLE IF EXISTS tb_valecard_veiculos CASCADE;
DROP TABLE IF EXISTS tb_valecard_responsaveis CASCADE;
DROP TABLE IF EXISTS tb_valecard_transacoes CASCADE;
DROP TABLE IF EXISTS tb_valecard_motoristas CASCADE;
DROP TABLE IF EXISTS tb_valecard_cartoes CASCADE;
DROP TABLE IF EXISTS tb_frota_alertas_combustivel CASCADE;
DROP TABLE IF EXISTS tb_frota_telemetria CASCADE;
DROP TABLE IF EXISTS tb_frota_sinistros CASCADE;
DROP TABLE IF EXISTS tb_frota_multas CASCADE;
DROP TABLE IF EXISTS tb_frota_manutencoes CASCADE;
DROP TABLE IF EXISTS tb_frota_custodias CASCADE;
DROP TABLE IF EXISTS tb_frota_veiculos CASCADE;
DROP TABLE IF EXISTS tb_frota_locadoras CASCADE;
DROP TABLE IF EXISTS tb_frota_oficinas CASCADE;
DROP TABLE IF EXISTS tb_frota_orgaos_autuadores CASCADE;

-- 3. Excluir as 11 Tabelas Mortas / Legadas / Redundantes
DROP TABLE IF EXISTS tb_tecnico_legacy CASCADE;
DROP TABLE IF EXISTS tb_tecnico_base_legacy CASCADE;
DROP TABLE IF EXISTS tb_supervisor_legacy CASCADE;
DROP TABLE IF EXISTS tb_coordenador CASCADE;
DROP TABLE IF EXISTS tb_gerente CASCADE;
DROP TABLE IF EXISTS chamados_sla CASCADE;
DROP TABLE IF EXISTS reincidencia CASCADE;
DROP TABLE IF EXISTS encerrados_rrc CASCADE;
DROP TABLE IF EXISTS tb_consumo_peca CASCADE;
DROP TABLE IF EXISTS tb_backup_senhas_migracao CASCADE;
DROP TABLE IF EXISTS tb_schema_migrations CASCADE;

COMMIT;
```

### Fase 2: Geração da Migration Baseline Canônica `V1`
1. Criar o diretório `database/migrations_archive/` e mover para lá os 8 scripts legados existentes (`V78` a `V93`) para histórico de auditoria.
2. Criar a nova migration canônica definitiva:
   `database/migrations/V1__baseline_brilha_mais_clean_enterprise.sql`
   - Conterá a criação consolidada e sem fragmentação das **18 tabelas oficiais**.
   - Conterá os índices de performance, constraints, chaves estrangeiras, as 9 views ativas e os triggers `INSTEAD OF` saneados (`trg_tb_supervisor_io` e `trg_tb_tecnico_io`).
   - Todos os comandos DDL usarão `CREATE TABLE IF NOT EXISTS` e `CREATE OR REPLACE VIEW`, tornando o script 100% idempotente.

### Fase 3: Reset do Histórico do Flyway (`flyway_schema_history`)
1. Limpar os 83 registros fragmentados de `flyway_schema_history`:
   ```sql
   TRUNCATE TABLE flyway_schema_history;
   ```
2. Registrar a Baseline V1 como o ponto zero oficial do sistema:
   ```sql
   INSERT INTO flyway_schema_history (
       installed_rank, version, description, type, script,
       installed_by, installed_on, execution_time, success
   ) VALUES (
       1, '1', 'baseline brilha mais clean enterprise', 'SQL',
       'V1__baseline_brilha_mais_clean_enterprise.sql',
       'antigravity', now(), 100, true
   );
   ```

### Fase 4: Bateria de Testes e Validação Completa
1. **Verificação de Catálogo:** Confirmar que o schema `public` contém estritamente 18 tabelas e 9 views.
2. **Integridade de Dados:** Validar que 1.357.212 peças, 57.071 chamados brutos, 10.040 chamados limpos, 656 colaboradores e 537 usuários continuam exatamente intactos.
3. **Endpoints Ativos (porta 8081):**
   - `GET /supervisores` (12 líderes operacionais ativos).
   - `GET /tecnicos?idSupervisor=4` (23 técnicos da Bahia de Maroe).
   - `GET /tecnicos?idSupervisor=3` (87 técnicos de SP de Adriano).
   - `GET /bases` (28 bases ATP).
   - `GET /dashboard/resumo-kpis` (SLA 94.75%, Perdas 1.92%, Peças 22.3%).
4. **Fluxo de Escrita e Usuários:** Testar atualização de senha e persistência via views saneadas.

---

## 5. Solicitação de Aprovação Final

O plano reflete fielmente sua instrução de **excluir tudo referente à frota e manter exclusivamente o Brilha Mais e Digital Twin**.

```
✅ Plan updated: plano_reset_flyway_baseline_e_clean_architecture.md

Do you approve execution? (Y/N)
- Y: Executar a exclusão de frotas/tabelas mortas, gerar a Baseline V1 e resetar o Flyway
- N: Fazer alterações adicionais no plano
```
