# Plano de Execução: Arquitetura "Clean Enterprise" para Colaboradores e Bases ATP

> [!IMPORTANT]
> **Regra Estrita de Pontuação da Campanha:**
> * **Pontuam na Campanha:** Exclusivamente colaboradores com status `'Ativo'` e `'Emprestado'`.
> * **NÃO Pontuam:** Demais status (`'Férias'`, `'Afastado'`, `'Inativo'`) não entram na contabilização de metas e não pontuam no ranking.
> * **Status Único e Canônico:** A flag `fl_validado` foi **eliminada**. A elegibilidade é 100% controlada por `status_colaborador IN ('Ativo', 'Emprestado')`.

---

## 1. Visão Geral da Arquitetura Alvo

### 1.1 Modelo Entidade-Relacionamento Unificado

```mermaid
erDiagram
    tb_base_atp ||--o{ tb_colaborador : "lotacao principal oficial (ct_codigo_base FK)"
    tb_colaborador ||--o{ tb_colaborador : "gestor direto (id_gestor FK auto-relacionamento)"
    tb_colaborador ||--o{ tb_colaborador_base : "polos adicionais autorizados (1:N)"
    tb_base_atp ||--o{ tb_colaborador_base : "centro de trabalho autorizado (FK)"
    tb_usuario ||--o| tb_colaborador : "conta de acesso ao sistema (1:1)"

    tb_colaborador {
        int id_colaborador PK
        string matricula UK
        string nome_completo
        string email
        string cargo
        string status_colaborador "Ativo, Emprestado, Férias, Afastado, Inativo"
        boolean ativo "true se Ativo ou Emprestado"
        string ct_codigo_base FK "Base Oficial de Lotação (Obrigatória)"
        string centro_custo
        int id_gestor FK "Aponta para o gestor na mesma tabela"
        int id_gestor_emprestimo FK "Gestor temporário se emprestado"
        string ct_codigo_emprestimo FK "Base temporária se emprestado"
        string role "PADRAO, SUPERVISOR, ADMINISTRADOR, MODERADOR"
        string senha_hash
        boolean is_primeiro_acesso
    }

    tb_base_atp {
        string ct_codigo PK
        string nome_atp
        string cidade
        string uf
        string regiao
        int id_responsavel FK "Supervisor da Base"
        boolean ativa
        string status_base
    }

    tb_colaborador_base {
        int id_colaborador FK
        string ct_codigo FK
        string tipo_vinculo "SECUNDARIO, VOLANTE"
    }
```

---

## 2. Matriz Funcional de Status e Pontuação

| Status Colaborador | Descrição Operacional | Pontua na Campanha? | Exibido no Ranking? | Pode Acessar Sistema? |
| :--- | :--- | :---: | :---: | :---: |
| **`Ativo`** | Operando normalmente na base de origem | **SIM** | **SIM** | Sim |
| **`Emprestado`** | Operando em outra base ou supervisor | **SIM** | **SIM** (na base destino) | Sim |
| **`Férias`** | Descanso regulamentar | **NÃO** | Oculto / Congelado | Sim (consulta) |
| **`Afastado`** | Licença saúde / médica / INSS | **NÃO** | Não | Bloqueado / Consulta |
| **`Inativo`** | Desligado da empresa | **NÃO** | Não | Bloqueado |

### Regra de Consulta no Motor Analítico e Ranking:
```sql
-- Critério único e canônico de elegibilidade para pontuação:
WHERE status_colaborador IN ('Ativo', 'Emprestado')
```

---

## 3. As 5 Fases de Implementação

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                       CRONOGRAMA DE EXECUÇÃO EM FASES                       │
├─────────┬──────────────────────────┬────────────────────────────────────────┤
│ Fase 1  │ Preparação &             │ • Sincronização do Jorge na base       │
│         │ Saneamento de Dados      │   89009100 (POSITIVO PB)               │
│         │                          │ • Correção dos 13 CTs obsoletos        │
│         │                          │ • De-duplicação dos 18 supervisores    │
├─────────┼──────────────────────────┼────────────────────────────────────────┤
│ Fase 2  │ Migração Flyway `V91`    │ • Criação da tabela `tb_colaborador`   │
│         │ (Banco de Dados)         │ • Criação de FKs estritas com Bases    │
│         │                          │ • Regra de pontuação Ativo/Emprestado  │
│         │                          │ • Views de compatibilidade             │
├─────────┼──────────────────────────┼────────────────────────────────────────┤
│ Fase 3  │ Backend & Serverless     │ • Refatoração das rotas de /tecnicos,  │
│         │ (FastAPI & Next.js API)  │   /dashboard, /auth e /campanhas       │
│         │                          │ • Sincronização do motor DataIngest    │
├─────────┼──────────────────────────┼────────────────────────────────────────┤
│ Fase 4  │ Frontend & Telas         │ • Formulário unificado em Tecnicos     │
│         │                          │ • Filtro de equipe no AdminDashboard   │
│         │                          │ • Ranking consumindo base unificada    │
├─────────┼──────────────────────────┼────────────────────────────────────────┤
│ Fase 5  │ Testes & Homologação     │ • Validação cruzada dos pontuadores    │
│         │                          │ • Teste de login de todos os perfis    │
└─────────┴──────────────────────────┴────────────────────────────────────────┘
```

---

## 4. Detalhamento Técnico da Migração Flyway `V91`

Para garantir **zero downtime** (os serviços continuam rodando durante a execução):

1. **Criação da Tabela Canônica `tb_colaborador`:**
   ```sql
   CREATE TABLE tb_colaborador (
       id_colaborador SERIAL PRIMARY KEY,
       matricula VARCHAR(50) UNIQUE NOT NULL,
       nome_completo VARCHAR(255) NOT NULL,
       primeiro_nome VARCHAR(100),
       sobrenome VARCHAR(150),
       cargo VARCHAR(100),
       status_colaborador VARCHAR(50) DEFAULT 'Ativo' NOT NULL,
       ativo BOOLEAN DEFAULT true NOT NULL,
       ct_codigo_base VARCHAR(50) NOT NULL REFERENCES tb_base_atp(ct_codigo) ON UPDATE CASCADE ON DELETE RESTRICT,
       centro_custo VARCHAR(50),
       id_gestor INTEGER REFERENCES tb_colaborador(id_colaborador) ON DELETE SET NULL,
       id_gestor_emprestimo INTEGER REFERENCES tb_colaborador(id_colaborador) ON DELETE SET NULL,
       ct_codigo_emprestimo VARCHAR(50) REFERENCES tb_base_atp(ct_codigo) ON UPDATE CASCADE ON DELETE SET NULL,
       role VARCHAR(50) DEFAULT 'PADRAO' NOT NULL,
       email VARCHAR(255),
       cpf VARCHAR(20),
       celular_corporativo VARCHAR(50),
       senha_hash VARCHAR(255),
       is_primeiro_acesso BOOLEAN DEFAULT true,
       id_usuario INTEGER REFERENCES tb_usuario(id_usuario),
       created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
       updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
   );

   CREATE INDEX idx_colaborador_matricula ON tb_colaborador(matricula);
   CREATE INDEX idx_colaborador_base ON tb_colaborador(ct_codigo_base);
   CREATE INDEX idx_colaborador_gestor ON tb_colaborador(id_gestor);
   CREATE INDEX idx_colaborador_status ON tb_colaborador(status_colaborador);
   ```

2. **Criação da Tabela de Bases Adicionais (`tb_colaborador_base`):**
   ```sql
   CREATE TABLE tb_colaborador_base (
       id_colaborador INTEGER NOT NULL REFERENCES tb_colaborador(id_colaborador) ON DELETE CASCADE,
       ct_codigo VARCHAR(50) NOT NULL REFERENCES tb_base_atp(ct_codigo) ON UPDATE CASCADE ON DELETE CASCADE,
       tipo_vinculo VARCHAR(50) DEFAULT 'SECUNDARIO',
       PRIMARY KEY (id_colaborador, ct_codigo)
   );
   ```

3. **Carga e População Inicial:**
   - Migração unificada de `tb_tecnico` e consolidação de `tb_supervisor`.
   - População de `tb_colaborador_base` com os CTs adicionais de quem atende em múltiplos polos.

4. **Views de Compatibilidade Retroativa:**
   - Criação de `CREATE OR REPLACE VIEW tb_tecnico AS SELECT ... FROM tb_colaborador;`
   - Criação de `CREATE OR REPLACE VIEW tb_supervisor AS SELECT ... FROM tb_colaborador WHERE role IN ('SUPERVISOR', 'ADMINISTRADOR', 'MODERADOR');`
   - **Garantia:** Qualquer query ou script legado que ainda aponte para `tb_tecnico` ou `tb_supervisor` continuará funcionando perfeitamente sem quebras.

---

## 5. Próximo Passo

Plano atualizado com a regra estrita: **apenas colaboradores com status 'Ativo' e 'Emprestado' pontuam na campanha**. Aguardamos sua confirmação para dar início à **Fase 1 (Saneamento dos dados e preparação da migração Flyway V91)**.
