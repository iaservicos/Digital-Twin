-- V91__unificacao_colaboradores_clean_enterprise.sql
-- Arquitetura Canônica Clean Enterprise para Colaboradores e Bases ATP

BEGIN;

-- 1. Criação da Tabela Canônica tb_colaborador
CREATE TABLE IF NOT EXISTS tb_colaborador (
    id_colaborador INTEGER PRIMARY KEY,
    matricula VARCHAR(50) UNIQUE,
    nome_completo VARCHAR(255) NOT NULL,
    primeiro_nome VARCHAR(100),
    sobrenome VARCHAR(150),
    cargo VARCHAR(100),
    status_colaborador VARCHAR(50) DEFAULT 'Ativo' NOT NULL,
    ativo BOOLEAN DEFAULT true NOT NULL,
    ct_codigo_base VARCHAR(50) REFERENCES tb_base_atp(ct_codigo) ON UPDATE CASCADE ON DELETE RESTRICT,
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
    data_admissao DATE,
    data_demissao DATE,
    cnh_numero VARCHAR(50),
    cnh_categoria VARCHAR(10),
    cnh_vencimento DATE,
    cnh_pontuacao INTEGER DEFAULT 0,
    rg VARCHAR(50),
    data_nascimento DATE,
    codigo_sap_fornecedor VARCHAR(50),
    id_externo_supabase INTEGER,
    regiao VARCHAR(50),
    orgao_emissor VARCHAR(50),
    endereco_atual TEXT,
    cidade_uf VARCHAR(100),
    tipo_contrato VARCHAR(50) DEFAULT 'proprio',
    nome_databricks VARCHAR(100),
    email_logistica VARCHAR(255),
    dia_inventario VARCHAR(50),
    horario_inventario TIME WITHOUT TIME ZONE,
    nome_base_origem VARCHAR(100),
    afastado BOOLEAN DEFAULT false,
    id_supervisor_legado INTEGER,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_colaborador_status CHECK (status_colaborador IN ('Ativo', 'Emprestado', 'Férias', 'Afastado', 'Inativo')),
    CONSTRAINT chk_colaborador_ativo_status CHECK (
        (status_colaborador IN ('Ativo', 'Emprestado') AND ativo = true) OR 
        (status_colaborador NOT IN ('Ativo', 'Emprestado') AND ativo = false)
    )
);

CREATE INDEX IF NOT EXISTS idx_colaborador_matricula ON tb_colaborador(matricula);
CREATE INDEX IF NOT EXISTS idx_colaborador_base ON tb_colaborador(ct_codigo_base);
CREATE INDEX IF NOT EXISTS idx_colaborador_gestor ON tb_colaborador(id_gestor);
CREATE INDEX IF NOT EXISTS idx_colaborador_status ON tb_colaborador(status_colaborador);
CREATE INDEX IF NOT EXISTS idx_colaborador_role ON tb_colaborador(role);

-- 2. População Inicial de tb_colaborador a partir de tb_tecnico
INSERT INTO tb_colaborador (
    id_colaborador, matricula, nome_completo, primeiro_nome, sobrenome,
    cargo, status_colaborador, ativo, ct_codigo_base, centro_custo,
    id_supervisor_legado, ct_codigo_emprestimo, role, email, cpf,
    celular_corporativo, senha_hash, is_primeiro_acesso, id_usuario,
    data_admissao, data_demissao, cnh_numero, cnh_categoria, cnh_vencimento,
    cnh_pontuacao, rg, data_nascimento, codigo_sap_fornecedor, id_externo_supabase,
    regiao, orgao_emissor, endereco_atual, cidade_uf, tipo_contrato,
    nome_databricks, email_logistica, dia_inventario, horario_inventario,
    nome_base_origem, afastado, created_at, updated_at
)
SELECT
    t.id_tecnico, t.matricula, t.nome_completo, t.primeiro_nome, t.sobrenome,
    t.cargo, 
    CASE 
        WHEN t.status_colaborador IN ('Ativo', 'Emprestado', 'Férias', 'Afastado', 'Inativo') THEN t.status_colaborador
        WHEN UPPER(t.status_colaborador) = 'ATIVO' THEN 'Ativo'
        WHEN UPPER(t.status_colaborador) = 'EMPRESTADO' THEN 'Emprestado'
        WHEN UPPER(t.status_colaborador) = 'INATIVO' THEN 'Inativo'
        ELSE 'Ativo'
    END,
    CASE WHEN t.status_colaborador IN ('Ativo', 'Emprestado', 'ATIVO', 'EMPRESTADO') THEN true ELSE false END,
    t.codigo_base_atp, t.centro_custo, t.id_supervisor, t.codigo_base_atp_emprestimo,
    COALESCE(t.role, 'PADRAO'), t.email, t.cpf, t.celular_corporativo, t.senha,
    COALESCE(t.is_primeiro_acesso, true), t.id_usuario, t.data_admissao, t.data_demissao,
    t.cnh_numero, t.cnh_categoria, t.cnh_vencimento, COALESCE(t.cnh_pontuacao, 0),
    t.rg, t.data_nascimento, t.codigo_sap_fornecedor, t.id_externo_supabase,
    t.regiao, t.orgao_emissor, t.endereco_atual, t.cidade_uf, COALESCE(t.tipo_contrato, 'proprio'),
    t.nome_databricks, t.email_logistica, t.dia_inventario, t.horario_inventario,
    t.nome_base_origem, COALESCE(t.afastado, false), COALESCE(t.created_at, NOW()), COALESCE(t.updated_at, NOW())
FROM tb_tecnico t
ON CONFLICT (id_colaborador) DO NOTHING;

-- 3. Atualizar supervisores existentes com seu role e id_supervisor_legado
UPDATE tb_colaborador c
SET id_supervisor_legado = s.id_supervisor,
    role = COALESCE(s.role, 'ADMINISTRADOR')
FROM tb_supervisor s
WHERE (c.matricula = s.matricula AND c.matricula IS NOT NULL AND c.matricula <> '')
   OR LOWER(c.nome_completo) = LOWER(s.nome_completo);

-- 4. Inserir supervisores puros que não constavam em tb_tecnico
DO $$
DECLARE
    r RECORD;
    v_new_id INTEGER;
BEGIN
    FOR r IN 
        SELECT s.id_supervisor, s.matricula, s.nome_completo, s.role, s.id_usuario, 
               s.email, s.celular_corporativo, s.cpf, s.senha
        FROM tb_supervisor s
        WHERE s.matricula NOT IN (SELECT matricula FROM tb_colaborador WHERE matricula IS NOT NULL)
          AND LOWER(s.nome_completo) NOT IN (SELECT LOWER(nome_completo) FROM tb_colaborador)
    LOOP
        SELECT COALESCE(MAX(id_colaborador), 1000) + 1 INTO v_new_id FROM tb_colaborador;
        INSERT INTO tb_colaborador (
            id_colaborador, matricula, nome_completo, role, id_usuario, email,
            celular_corporativo, cpf, senha_hash, id_supervisor_legado, ct_codigo_base,
            status_colaborador, ativo
        ) VALUES (
            v_new_id, r.matricula, r.nome_completo, r.role, r.id_usuario, r.email,
            r.celular_corporativo, r.cpf, r.senha, r.id_supervisor, '2791005',
            'Ativo', true
        );
    END LOOP;
END $$;

-- 5. Vincular id_gestor apontando para o id_colaborador do supervisor direto
UPDATE tb_colaborador c
SET id_gestor = sup.id_colaborador
FROM tb_colaborador sup
WHERE sup.id_supervisor_legado = c.id_supervisor_legado
  AND sup.id_colaborador <> c.id_colaborador
  AND c.id_supervisor_legado IS NOT NULL;

-- 6. Configurar sequence para novos colaboradores
CREATE SEQUENCE IF NOT EXISTS tb_colaborador_id_colaborador_seq;
SELECT setval('tb_colaborador_id_colaborador_seq', (SELECT MAX(id_colaborador) FROM tb_colaborador));
ALTER TABLE tb_colaborador ALTER COLUMN id_colaborador SET DEFAULT nextval('tb_colaborador_id_colaborador_seq');

-- 7. Criação da Tabela de Bases Adicionais tb_colaborador_base
CREATE TABLE IF NOT EXISTS tb_colaborador_base (
    id_colaborador INTEGER NOT NULL REFERENCES tb_colaborador(id_colaborador) ON DELETE CASCADE,
    ct_codigo VARCHAR(50) NOT NULL REFERENCES tb_base_atp(ct_codigo) ON UPDATE CASCADE ON DELETE CASCADE,
    tipo_vinculo VARCHAR(50) DEFAULT 'SECUNDARIO',
    PRIMARY KEY (id_colaborador, ct_codigo)
);

CREATE INDEX IF NOT EXISTS idx_colaborador_base_ct ON tb_colaborador_base(ct_codigo);

-- Popular tb_colaborador_base a partir de tb_tecnico_base
INSERT INTO tb_colaborador_base (id_colaborador, ct_codigo, tipo_vinculo)
SELECT tb.id_tecnico, tb.ct_codigo, 'SECUNDARIO'
FROM tb_tecnico_base tb
JOIN tb_base_atp b ON tb.ct_codigo = b.ct_codigo
ON CONFLICT (id_colaborador, ct_codigo) DO NOTHING;

-- Garantir que a base principal oficial esteja registrada
INSERT INTO tb_colaborador_base (id_colaborador, ct_codigo, tipo_vinculo)
SELECT c.id_colaborador, c.ct_codigo_base, 'PRINCIPAL'
FROM tb_colaborador c
WHERE c.ct_codigo_base IS NOT NULL
ON CONFLICT (id_colaborador, ct_codigo) DO NOTHING;

-- 8. Redirecionamento das Foreign Keys para tb_colaborador
ALTER TABLE tb_chamado DROP CONSTRAINT IF EXISTS tb_chamado_id_tecnico_fkey;
ALTER TABLE tb_chamado ADD CONSTRAINT tb_chamado_id_tecnico_fkey FOREIGN KEY (id_tecnico) REFERENCES tb_colaborador(id_colaborador) NOT VALID;
ALTER TABLE tb_chamado VALIDATE CONSTRAINT tb_chamado_id_tecnico_fkey;

ALTER TABLE tb_apuracao_mensal DROP CONSTRAINT IF EXISTS tb_apuracao_mensal_id_tecnico_fkey;
ALTER TABLE tb_apuracao_mensal ADD CONSTRAINT tb_apuracao_mensal_id_tecnico_fkey FOREIGN KEY (id_tecnico) REFERENCES tb_colaborador(id_colaborador) NOT VALID;
ALTER TABLE tb_apuracao_mensal VALIDATE CONSTRAINT tb_apuracao_mensal_id_tecnico_fkey;

ALTER TABLE tb_frota_custodias DROP CONSTRAINT IF EXISTS tb_frota_custodias_id_tecnico_fkey;
ALTER TABLE tb_frota_custodias ADD CONSTRAINT tb_frota_custodias_id_tecnico_fkey FOREIGN KEY (id_tecnico) REFERENCES tb_colaborador(id_colaborador) NOT VALID;
ALTER TABLE tb_frota_custodias VALIDATE CONSTRAINT tb_frota_custodias_id_tecnico_fkey;

ALTER TABLE tb_frota_multas DROP CONSTRAINT IF EXISTS tb_frota_multas_id_tecnico_fkey;
ALTER TABLE tb_frota_multas ADD CONSTRAINT tb_frota_multas_id_tecnico_fkey FOREIGN KEY (id_tecnico) REFERENCES tb_colaborador(id_colaborador) NOT VALID;
ALTER TABLE tb_frota_multas VALIDATE CONSTRAINT tb_frota_multas_id_tecnico_fkey;

ALTER TABLE tb_frota_sinistros DROP CONSTRAINT IF EXISTS tb_frota_sinistros_id_tecnico_fkey;
ALTER TABLE tb_frota_sinistros ADD CONSTRAINT tb_frota_sinistros_id_tecnico_fkey FOREIGN KEY (id_tecnico) REFERENCES tb_colaborador(id_colaborador) NOT VALID;
ALTER TABLE tb_frota_sinistros VALIDATE CONSTRAINT tb_frota_sinistros_id_tecnico_fkey;

ALTER TABLE tb_valecard_motoristas DROP CONSTRAINT IF EXISTS tb_valecard_motoristas_id_tecnico_fkey;
ALTER TABLE tb_valecard_motoristas ADD CONSTRAINT tb_valecard_motoristas_id_tecnico_fkey FOREIGN KEY (id_tecnico) REFERENCES tb_colaborador(id_colaborador) NOT VALID;

ALTER TABLE tb_valecard_vinculos DROP CONSTRAINT IF EXISTS tb_valecard_vinculos_id_tecnico_fkey;
ALTER TABLE tb_valecard_vinculos ADD CONSTRAINT tb_valecard_vinculos_id_tecnico_fkey FOREIGN KEY (id_tecnico) REFERENCES tb_colaborador(id_colaborador) NOT VALID;

ALTER TABLE tb_valecard_vinculos DROP CONSTRAINT IF EXISTS tb_valecard_vinculos_solicitado_por_fkey;
ALTER TABLE tb_valecard_vinculos ADD CONSTRAINT tb_valecard_vinculos_solicitado_por_fkey FOREIGN KEY (solicitado_por) REFERENCES tb_colaborador(id_colaborador) NOT VALID;

ALTER TABLE tb_valecard_responsaveis DROP CONSTRAINT IF EXISTS tb_valecard_responsaveis_id_tecnico_fkey;
ALTER TABLE tb_valecard_responsaveis ADD CONSTRAINT tb_valecard_responsaveis_id_tecnico_fkey FOREIGN KEY (id_tecnico) REFERENCES tb_colaborador(id_colaborador) NOT VALID;

ALTER TABLE tb_valecard_transacoes DROP CONSTRAINT IF EXISTS tb_valecard_transacoes_id_tecnico_fkey;
ALTER TABLE tb_valecard_transacoes ADD CONSTRAINT tb_valecard_transacoes_id_tecnico_fkey FOREIGN KEY (id_tecnico) REFERENCES tb_colaborador(id_colaborador) NOT VALID;

ALTER TABLE tb_frota_alertas_combustivel DROP CONSTRAINT IF EXISTS tb_frota_alertas_combustivel_id_tecnico_fkey;
ALTER TABLE tb_frota_alertas_combustivel ADD CONSTRAINT tb_frota_alertas_combustivel_id_tecnico_fkey FOREIGN KEY (id_tecnico) REFERENCES tb_colaborador(id_colaborador) NOT VALID;

ALTER TABLE tb_frota_alertas_combustivel DROP CONSTRAINT IF EXISTS tb_frota_alertas_combustivel_resolvido_por_fkey;
ALTER TABLE tb_frota_alertas_combustivel ADD CONSTRAINT tb_frota_alertas_combustivel_resolvido_por_fkey FOREIGN KEY (resolvido_por) REFERENCES tb_colaborador(id_colaborador) NOT VALID;

ALTER TABLE tb_valecard_solicitacoes_cartao DROP CONSTRAINT IF EXISTS tb_valecard_solicitacoes_cartao_solicitado_por_fkey;
ALTER TABLE tb_valecard_solicitacoes_cartao ADD CONSTRAINT tb_valecard_solicitacoes_cartao_solicitado_por_fkey FOREIGN KEY (solicitado_por) REFERENCES tb_colaborador(id_colaborador) NOT VALID;

ALTER TABLE tb_valecard_alteracoes_limite DROP CONSTRAINT IF EXISTS tb_valecard_alteracoes_limite_solicitado_por_fkey;
ALTER TABLE tb_valecard_alteracoes_limite ADD CONSTRAINT tb_valecard_alteracoes_limite_solicitado_por_fkey FOREIGN KEY (solicitado_por) REFERENCES tb_colaborador(id_colaborador) NOT VALID;

-- 9. Renomear tabelas legadas e criar Views de Compatibilidade Retroativa
ALTER TABLE tb_base_atp DROP CONSTRAINT IF EXISTS fk_base_supervisor;

ALTER TABLE tb_tecnico_base RENAME TO tb_tecnico_base_legacy;
CREATE OR REPLACE VIEW tb_tecnico_base AS
SELECT id_colaborador AS id_tecnico, ct_codigo
FROM tb_colaborador_base;

ALTER TABLE tb_supervisor RENAME TO tb_supervisor_legacy;
CREATE OR REPLACE VIEW tb_supervisor AS
SELECT 
    COALESCE(c.id_supervisor_legado, c.id_colaborador) AS id_supervisor,
    c.matricula,
    c.nome_completo,
    c.senha_hash AS senha,
    c.role,
    c.ativo,
    c.is_primeiro_acesso,
    c.email,
    c.id_gestor AS id_coordenador,
    c.celular_corporativo,
    c.primeiro_nome,
    c.sobrenome,
    c.status_colaborador AS status_supervisor,
    c.cpf,
    c.id_usuario
FROM tb_colaborador c
WHERE c.role IN ('SUPERVISOR', 'ADMINISTRADOR', 'MODERADOR');

ALTER TABLE tb_tecnico RENAME TO tb_tecnico_legacy;
CREATE OR REPLACE VIEW tb_tecnico AS 
SELECT 
    c.id_colaborador AS id_tecnico,
    c.matricula,
    c.nome_completo,
    c.cargo,
    c.ativo,
    c.senha_hash AS senha,
    c.is_primeiro_acesso,
    c.cpf,
    c.role,
    c.email,
    c.celular_corporativo,
    COALESCE(c.id_supervisor_legado, gestor.id_supervisor_legado, c.id_gestor) AS id_supervisor,
    c.primeiro_nome,
    c.sobrenome,
    c.status_colaborador,
    c.data_admissao,
    c.data_demissao,
    c.cnh_numero,
    c.cnh_categoria,
    c.cnh_vencimento,
    c.cnh_pontuacao,
    c.rg,
    c.data_nascimento,
    c.codigo_sap_fornecedor,
    c.id_externo_supabase,
    c.regiao,
    c.orgao_emissor,
    c.endereco_atual,
    c.cidade_uf,
    c.tipo_contrato,
    c.nome_databricks,
    c.email_logistica,
    c.dia_inventario,
    c.horario_inventario,
    c.nome_base_origem,
    c.afastado,
    c.created_at,
    c.updated_at,
    c.centro_custo,
    c.id_usuario,
    c.ct_codigo_base AS codigo_base_atp,
    c.id_gestor_emprestimo AS id_supervisor_emprestimo,
    c.ct_codigo_emprestimo AS codigo_base_atp_emprestimo,
    (c.status_colaborador IN ('Ativo', 'Emprestado')) AS fl_validado
FROM tb_colaborador c
LEFT JOIN tb_colaborador gestor ON c.id_gestor = gestor.id_colaborador;

-- 10. Triggers INSTEAD OF para garantir escrita transparente nas views legadas
CREATE OR REPLACE FUNCTION trg_tb_tecnico_instead_of()
RETURNS TRIGGER AS $$
BEGIN
    IF TG_OP = 'UPDATE' THEN
        UPDATE tb_colaborador
        SET 
            matricula = NEW.matricula,
            nome_completo = NEW.nome_completo,
            primeiro_nome = NEW.primeiro_nome,
            sobrenome = NEW.sobrenome,
            cargo = NEW.cargo,
            status_colaborador = COALESCE(NEW.status_colaborador, status_colaborador),
            ativo = (COALESCE(NEW.status_colaborador, status_colaborador) IN ('Ativo', 'Emprestado')),
            ct_codigo_base = NEW.codigo_base_atp,
            centro_custo = NEW.centro_custo,
            id_gestor = (SELECT id_colaborador FROM tb_colaborador WHERE id_supervisor_legado = NEW.id_supervisor LIMIT 1),
            id_supervisor_legado = NEW.id_supervisor,
            id_gestor_emprestimo = (SELECT id_colaborador FROM tb_colaborador WHERE id_supervisor_legado = NEW.id_supervisor_emprestimo LIMIT 1),
            ct_codigo_emprestimo = NEW.codigo_base_atp_emprestimo,
            email = NEW.email,
            cpf = NEW.cpf,
            celular_corporativo = NEW.celular_corporativo,
            updated_at = NOW()
        WHERE id_colaborador = OLD.id_tecnico;
        RETURN NEW;
    ELSIF TG_OP = 'INSERT' THEN
        INSERT INTO tb_colaborador (
            matricula, nome_completo, primeiro_nome, sobrenome, cargo,
            status_colaborador, ativo, ct_codigo_base, centro_custo,
            id_supervisor_legado, email, cpf, celular_corporativo, role, is_primeiro_acesso
        ) VALUES (
            NEW.matricula, NEW.nome_completo, NEW.primeiro_nome, NEW.sobrenome, NEW.cargo,
            COALESCE(NEW.status_colaborador, 'Ativo'),
            (COALESCE(NEW.status_colaborador, 'Ativo') IN ('Ativo', 'Emprestado')),
            NEW.codigo_base_atp, NEW.centro_custo, NEW.id_supervisor, NEW.email, NEW.cpf,
            NEW.celular_corporativo, COALESCE(NEW.role, 'PADRAO'), COALESCE(NEW.is_primeiro_acesso, true)
        ) RETURNING id_colaborador INTO NEW.id_tecnico;
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        DELETE FROM tb_colaborador WHERE id_colaborador = OLD.id_tecnico;
        RETURN OLD;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_tb_tecnico_io ON tb_tecnico;
CREATE TRIGGER trg_tb_tecnico_io
INSTEAD OF INSERT OR UPDATE OR DELETE ON tb_tecnico
FOR EACH ROW EXECUTE FUNCTION trg_tb_tecnico_instead_of();

COMMIT;
