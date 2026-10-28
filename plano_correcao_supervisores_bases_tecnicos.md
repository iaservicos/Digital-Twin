# Plano de Correção e Alinhamento: Supervisores, Bases ATP e Técnicos

> [!IMPORTANT]
> **Status:** Proposta de Plano de Ação Estrutural elaborada aguardando aprovação do usuário antes de qualquer execução no banco de dados PostgreSQL.

---

## 1. Diagnóstico Executivo da Situação Atual

Após auditoria detalhada nas tabelas [`tb_supervisor`](file:///c:/Users/marci/Documents/Positivo/Projetos/DigitalTwin-Vercel/Digital-Twin/backend_python/routes/dashboard.py), [`tb_base_atp`](file:///c:/Users/marci/Documents/Positivo/Projetos/DigitalTwin-Vercel/Digital-Twin/backend_python/routes/dashboard.py), [`tb_tecnico`](file:///c:/Users/marci/Documents/Positivo/Projetos/DigitalTwin-Vercel/Digital-Twin/backend_python/routes/dashboard.py) e [`tb_chamado`](file:///c:/Users/marci/Documents/Positivo/Projetos/DigitalTwin-Vercel/Digital-Twin/backend_python/routes/dashboard.py), cruzando com a aba oficial `BASE ATPs` da planilha do Rone (`IND_SLA_GERAL_GOV_CORP - OUT_2026 DL.xlsx`), foram identificados **5 problemas estruturais principais**:

```mermaid
graph TD
    subgraph Inconsistencias Identificadas
        A[Problema A: Supervisores Ativos Inativados] -->|Adriano Pompeo 2.407 ch | Inativo1[Status: Inativo no BD]
        A -->|Nina Aguilar 744 ch | Inativo2[Status: Inativo no BD]
        B[Problema B: Supervisora sem Base] -->|Joyce Rodrigues 1.444 ch e 40 tecs | SemBase[0 Bases em tb_base_atp]
        C[Problema C: Chave Estrangeira Quebrada] -->|22 tecs da Bahia com id_supervisor=692 | Orfaos[Maroe Kao ID 4 fica com 0 tecs]
        D[Problema D: Bases com id_supervisor NULL] -->|Cabedelo, Natal, Porto Velho | NullSup[SupTexto=Deyvson mas id=NULL]
        D -->|CT 23013 Positivo N1 SP | SemSupTexto[SupTexto=NULL e id=NULL]
        E[Problema E: Supervisores Fantasmas / Sistema] -->|Admin Master, Testes, Inativos Históricos | Poluicao[Aparecem no Dropdown]
    end
```

---

## 2. Raio-X Completo dos Supervisores (`tb_supervisor`)

Abaixo está o estado real de cada um dos 20 registros cadastrados no PostgreSQL:

| ID | Nome do Supervisor | Status BD | Bases ATP | Técnicos Totais (Ativos) | Volume Outubro | Diagnóstico / Situação Real |
| :---: | :--- | :---: | :---: | :---: | :---: | :--- |
| **1** | **Lucas De Lara Gaem** | **Ativo** | 8 bases | 69 (37 ativos) | 869 chamados | **Operacional Válido** (PR, SC, RS, TO). |
| **2** | **Nina Carla Bitencourt Aguilar** | <span style="color:red">**Inativo**</span> | 3 bases | 62 (40 ativos) | 744 chamados | **ERRO:** Marcada inativa indevidamente. É a supervisora ativa de MG, DF e GO. |
| **3** | **Adriano Luiz Cherubini Pompeo** | <span style="color:red">**Inativo**</span> | 1 base | 87 (56 ativos) | 2.407 chamados | **ERRO:** Marcado inativo indevidamente. É o maior supervisor da campanha (Filial SP). |
| **4** | **Maroe Kao Da Silva** | **Ativo** | 1 base | 1 (0 ativos) | 0 chamados | **ERRO FK:** Seus 22 técnicos (16 ativos, 223 chamados) estão com `id_supervisor = 692` (seu id de colaborador). |
| **5** | **Deyvson Leopoldino Da Silva** | **Ativo** | 9 bases | 45 (43 ativos) | 1.104 chamados | **Operacional Válido**, mas 3 de suas bases próprias estão com `id_supervisor IS NULL`. |
| **11** | **Joyce Gomes Rodrigues** | **Ativo** | <span style="color:red">**0 bases**</span> | 47 (40 ativos) | 1.444 chamados | **ERRO:** Supervisora ativa de SP (Filial SP), possui 40 técnicos e 1.444 chamados, mas 0 bases em `tb_base_atp`. |
| **16** | **Robson Luiz Da Silva Leal** | **Ativo** | 2 bases | 29 (29 ativos) | 171 chamados | **Operacional Válido** (RJ). |
| **34** | **Luciano Almeida De Oliveira** | <span style="color:red">**Inativo**</span> | 0 bases | 0 (0 ativos) | - | Supervisor do `CT 23013` (Positivo N1 SP) na planilha do Rone. |
| **13** | **Cleandro De Souza Rocha** | <span style="color:red">**Inativo**</span> | 0 bases | 8 (8 ativos) | - | Supervisor da operação Varejo (`CT 2700000`) na planilha do Rone. |
| **30** | **Danilo Morais De Azevedo** | Inativo | 0 bases | 0 | - | Gestor de Terceiras SP (HFW, Tec House, Positec, etc.) no Rone. |
| **31** | **José Eduardo** | Ativo | 0 bases | 0 | - | Gestor de Terceiras Norte/Nordeste (TrueTec, Digital, etc.) no Rone. |
| **32** | **Leonardo** | Ativo | 0 bases | 0 | - | Gestor de Terceiras RJ/GO/DF/MT (IT2B, Cerb, Josenaldo) no Rone. |
| **33** | **Anne Francielle Sales Luglio** | Inativo | 0 bases | 0 | - | Gestora de Terceiras Sul/CO (Wyntech, Chipset, Sakai) no Rone. |
| **15** | **Administrador Master** | Ativo | 0 bases | 0 | - | **Conta de Sistema/TI**. Não deve aparecer como supervisor operacional. |
| **17** | **MARCIO DA SILVA EDUARDO** | Ativo | 0 bases | 0 | - | **Conta de Testes/Admin**. Não deve aparecer como supervisor operacional. |
| **6** | **Alessandro Detrano Da Silva** | Inativo | 0 bases | 11 (1 ativo) | - | Supervisor histórico/desligado. |
| **9** | **Antonio Carlos Sant'anna** | Ativo | 0 bases | 15 (0 ativos) | - | Coordenador Operacional Geral (não supervisor de campo direto). |
| **10** | **Thiago Cardoso Da Silva** | Inativo | 0 bases | 1 (0 ativos) | - | Supervisor histórico/desligado. |
| **12** | **Cristiane Aparecida De Almeida** | Inativo | 0 bases | 5 (0 ativos) | - | Supervisora histórica/desligada. |
| **14** | **Renato Da Silva Sucupira** | Inativo | 0 bases | 4 (3 ativos) | - | Supervisor histórico/desligado. |

---

## 3. Detalhamento das Bases ATP com Inconsistência (`tb_base_atp`)

Atualmente existem 4 bases próprias da campanha com pendências cadastrais em `tb_base_atp`:

1. **CT 89000381 (Cabedelo / PB - Própria Sem SP):**
   - `supervisor = 'DEYVSON LEOPOLDINO DA SILVA'`
   - `id_supervisor = NULL` -> **Correção:** Atualizar para `id_supervisor = 5`.
2. **CT 89000601 (Natal / RN - Própria Sem SP):**
   - `supervisor = 'DEYVSON LEOPOLDINO DA SILVA'`
   - `id_supervisor = NULL` -> **Correção:** Atualizar para `id_supervisor = 5`.
3. **CT 89001401 (Porto Velho / RO - Própria Sem SP):**
   - `supervisor = 'DEYVSON LEOPOLDINO DA SILVA'`
   - `id_supervisor = NULL` -> **Correção:** Atualizar para `id_supervisor = 5`.
4. **CT 23013 (São Paulo / SP - Filial SP - Positivo N1):**
   - `supervisor = NULL`
   - `id_supervisor = NULL` -> **Correção:** Definir `supervisor = 'ADRIANO / JOYCE'` e `id_supervisor = 3` (ou associar à supervisão de SP conforme Rone).
5. **CT 2791040 (Barueri / SP - Filial SP):**
   - Atualmente vinculado apenas a `id_supervisor = 3` (Adriano).
   - A supervisora **Joyce Gomes Rodrigues** (ID 11) tem 40 técnicos ativos trabalhando neste mesmo CT 2791040. Deve ser formalizada a co-supervisão da base ou criada a entrada correspondente para que Joyce possua base vinculada no painel.

---

## 4. Detalhamento dos Técnicos Órfãos de Supervisor (`tb_tecnico`)

Dos 36 técnicos ativos com pendência de supervisor:

1. **22 Técnicos da Bahia (16 ativos com produção em Outubro):**
   - Estão com `id_supervisor = 692` (ex: Luísa Dias, Gledson Augusto, Cleiton Araújo, Rosenildo Menezes, Noel Oliveira, Carlos Alberto Campinho, Apolo Santos, Patrick Alves).
   - O ID 692 é a chave de Maroe Kao Da Silva na tabela `tb_colaborador`, mas na tabela `tb_supervisor` o ID correto de Maroe é **4**.
   - **Correção:** Executar `UPDATE tb_tecnico SET id_supervisor = 4 WHERE id_supervisor = 692;`.
2. **3 Técnicos sem supervisor com base identificada:**
   - **Igor Henrique Martins Araújo** (ID 814, Mat 271174, base 2791005 / chamados em TO) -> **Correção:** `id_supervisor = 1` (Lucas Gaem).
   - **Luiz Felipe Da Silva Moura** (ID 861, Mat 271609, base 2791005) -> **Correção:** `id_supervisor = 1` (Lucas Gaem).
   - **Denilson Camilo Lima** (ID 867, Mat 271646, base 2791005 / chamados em RO) -> **Correção:** `id_supervisor = 5` (Deyvson).
3. **Contas de Supervisores duplicadas como técnicos:**
   - Registros de técnicos como `ID 985 (Sant'anna)`, `ID 984 (Márcio)`, `ID 983 (Admin)`, `ID 931 (Lucas Gaem)`, `ID 748 (Joyce)`, `ID 730 (Deyvson)` -> Sinalizar ou unificar no cadastro de colaboradores.

---

## 5. Plano de Ação Passo a Passo

### Passo 1: Reativação dos Supervisores Operacionais Ativos
Atualizar o status em `tb_supervisor` para que os supervisores reais da campanha apareçam ativos no sistema:
```sql
UPDATE tb_supervisor 
SET ativo = true, status_supervisor = 'Ativo' 
WHERE id_supervisor IN (2, 3); -- Nina Carla Aguilar e Adriano Pompeo
```

### Passo 2: Correção da Chave Estrangeira de Maroe Kao Da Silva
Vincular os 22 técnicos da regional Bahia ao supervisor Maroe Kao Da Silva (ID 4):
```sql
UPDATE tb_tecnico 
SET id_supervisor = 4 
WHERE id_supervisor = 692;

UPDATE tb_colaborador 
SET id_gestor = 4 
WHERE id_gestor = 692;
```

### Passo 3: Regularização dos Supervisores das Bases ATP
Associar os IDs corretos de supervisor nas bases que estão com texto mas sem chave:
```sql
-- Bases do Deyvson
UPDATE tb_base_atp 
SET id_supervisor = 5 
WHERE ct_codigo IN ('89000381', '89000601', '89001401');

-- Base Filial SP Positivo N1
UPDATE tb_base_atp 
SET supervisor = 'ADRIANO / JOYCE', id_supervisor = 3 
WHERE ct_codigo = '23013';
```

### Passo 4: Vinculação da Supervisora Joyce Gomes Rodrigues
Garantir que a supervisora Joyce (ID 11) possua vínculo formal com a base de SP (CT 2791040), refletindo tanto na visualização de bases quanto no cálculo de equipe:
- Inserir/associar Joyce ao CT 2791040 em `tb_base_atp` (ou tabela associativa de supervisores de base).

### Passo 5: Vinculação dos Técnicos Órfãos Restantes
Atualizar técnicos ativos identificados para seus supervisores regionais:
```sql
UPDATE tb_tecnico SET id_supervisor = 1 WHERE id_tecnico IN (814, 861); -- Lucas Gaem
UPDATE tb_tecnico SET id_supervisor = 5 WHERE id_tecnico = 867;         -- Deyvson Leopoldino
```

### Passo 6: Sinalização de Contas Administrativas / Sistema
Marcar contas de sistema e administrativas em `tb_supervisor` para que não apareçam no filtro de supervisores de campo operacionais:
- `id_supervisor = 15` (Administrador Master): `role = 'ADMIN'`, `status_supervisor = 'Sistema'`.
- `id_supervisor = 17` (Márcio Silva): `role = 'ADMIN'`, `status_supervisor = 'Sistema'`.
- Ajustar a query do endpoint `/supervisores` para filtrar `WHERE ativo = true AND role NOT IN ('ADMIN', 'SISTEMA')`.

---

## 6. Resultados Esperados após a Execução

1. **Supervisores Operacionais no Dropdown:**
   - O seletor de supervisores passará a exibir com clareza a equipe oficial da operação:
     - **Adriano Luiz Cherubini Pompeo** (Filial SP)
     - **Joyce Gomes Rodrigues** (Filial SP)
     - **Lucas De Lara Gaem** (Regional Sul / Centro-Oeste)
     - **Deyvson Leopoldino Da Silva** (Regional Norte / Nordeste)
     - **Nina Carla Bitencourt Aguilar** (Regional MG / DF / GO)
     - **Robson Luiz Da Silva Leal** (Regional RJ)
     - **Maroe Kao Da Silva** (Regional BA)
2. **Zero Técnicos da Campanha Desamparados:**
   - Todos os técnicos ativos com produção em Outubro terão supervisor atribuído e base consolidada.
3. **Consistência Total nos Filtros do Dashboard:**
   - Ao selecionar qualquer supervisor no dashboard executivo (`idSupervisor`), os cards de SLA, Perdas, Reincidências e Peças carregarão imediatamente todos os dados da respectiva equipe sem lacunas.

---

> [!NOTE]
> Aguardando aprovação para executar os scripts de atualização no banco de dados PostgreSQL.
