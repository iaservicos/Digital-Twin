-- ==============================================================================
-- FLYWAY MIGRATION V1: BASELINE BRILHA MAIS & DIGITAL TWIN CLEAN ENTERPRISE
-- ==============================================================================
-- Arquitetura Canônica Oficial Consolidada
-- Escopo Exclusivo: Brilha Mais & Digital Twin (18 Tabelas Canônicas + Views)
-- Versão Baseline Estabelecida: V1.0 (Reset Arquitetural Limpo)
-- ==============================================================================

BEGIN;

-- 1. TIPOS ENUMERADOS (RBAC & GOVERNANÇA)
DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'enum_perfil_acesso') THEN
        CREATE TYPE enum_perfil_acesso AS ENUM ('PADRAO', 'ADMINISTRADOR', 'MODERADOR');
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'enum_nivel_organizacional') THEN
        CREATE TYPE enum_nivel_organizacional AS ENUM ('TECNICO', 'SUPERVISOR', 'GERENTE', 'TI');
    END IF;
END $$;

-- 2. CAMADA DE AUTENTICAÇÃO E ACESSO (tb_usuario & tb_sessao_acesso)
CREATE TABLE IF NOT EXISTS tb_usuario (
    id_usuario SERIAL PRIMARY KEY,
    matricula VARCHAR(50) UNIQUE NOT NULL,
    senha_hash VARCHAR(255) NOT NULL,
    nome_completo VARCHAR(150) NOT NULL,
    primeiro_nome VARCHAR(60),
    sobrenome VARCHAR(90),
    email VARCHAR(120),
    perfil_acesso enum_perfil_acesso NOT NULL DEFAULT 'PADRAO',
    nivel_organizacional enum_nivel_organizacional NOT NULL DEFAULT 'TECNICO',
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    is_primeiro_acesso BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_usuario_matricula ON tb_usuario(matricula);
CREATE INDEX IF NOT EXISTS idx_usuario_perfil ON tb_usuario(perfil_acesso, nivel_organizacional);

CREATE TABLE IF NOT EXISTS tb_sessao_acesso (
    id_sessao UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    matricula VARCHAR(50) NOT NULL,
    nome_completo VARCHAR(255),
    cargo VARCHAR(100),
    role VARCHAR(50),
    ip_address VARCHAR(50),
    user_agent TEXT,
    dispositivo VARCHAR(50),
    navegador VARCHAR(50),
    login_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ultimo_ping_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    logout_at TIMESTAMPTZ,
    duracao_segundos INTEGER DEFAULT 0,
    status VARCHAR(50) DEFAULT 'ATIVA'
);

CREATE INDEX IF NOT EXISTS idx_sessao_matricula ON tb_sessao_acesso(matricula);
CREATE INDEX IF NOT EXISTS idx_sessao_status ON tb_sessao_acesso(status);

-- 3. ESTRUTURA ORGANIZACIONAL (tb_base_atp & tb_base_atp_municipios)
CREATE TABLE IF NOT EXISTS tb_base_atp (
    ct_codigo VARCHAR(50) PRIMARY KEY,
    nome_atp VARCHAR(255) NOT NULL,
    tipo_atp VARCHAR(50),
    cidade VARCHAR(100),
    uf VARCHAR(10),
    regiao VARCHAR(50),
    supervisor VARCHAR(100),
    responsavel VARCHAR(100),
    atp VARCHAR(100),
    tipo VARCHAR(50),
    atp_resumidas VARCHAR(255),
    cc_ct_cidade VARCHAR(100),
    id_supervisor INTEGER,
    id_base SERIAL UNIQUE,
    ativa BOOLEAN DEFAULT TRUE,
    opera_frota BOOLEAN DEFAULT FALSE,
    status_base VARCHAR(50) DEFAULT 'ATIVA'
);

CREATE INDEX IF NOT EXISTS idx_base_atp_ct ON tb_base_atp(ct_codigo);
CREATE INDEX IF NOT EXISTS idx_base_atp_sup ON tb_base_atp(id_supervisor);

CREATE TABLE IF NOT EXISTS tb_base_atp_municipios (
    id SERIAL PRIMARY KEY,
    ct_codigo VARCHAR(50) REFERENCES tb_base_atp(ct_codigo) ON UPDATE CASCADE ON DELETE CASCADE,
    nome_atp VARCHAR(255),
    tipo_atp VARCHAR(50),
    cidade VARCHAR(100),
    uf VARCHAR(10),
    regiao VARCHAR(50),
    supervisor VARCHAR(100),
    responsavel VARCHAR(100),
    atp VARCHAR(100),
    tipo VARCHAR(50),
    atp_resumidas VARCHAR(255),
    cc_ct_cidade VARCHAR(100),
    id_supervisor INTEGER,
    id_base INTEGER,
    ativa BOOLEAN DEFAULT TRUE,
    opera_frota BOOLEAN DEFAULT FALSE,
    status_base VARCHAR(50) DEFAULT 'ATIVA'
);

-- 4. TABELA CANÔNICA DE COLABORADORES (tb_colaborador & tb_colaborador_base)
CREATE TABLE IF NOT EXISTS tb_colaborador (
    id_colaborador SERIAL PRIMARY KEY,
    matricula VARCHAR(50) UNIQUE,
    nome_completo VARCHAR(255) NOT NULL,
    primeiro_nome VARCHAR(100),
    sobrenome VARCHAR(150),
    cargo VARCHAR(100),
    status_colaborador VARCHAR(50) DEFAULT 'Ativo' NOT NULL,
    ativo BOOLEAN DEFAULT TRUE NOT NULL,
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
    is_primeiro_acesso BOOLEAN DEFAULT TRUE,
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
    afastado BOOLEAN DEFAULT FALSE,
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

CREATE TABLE IF NOT EXISTS tb_colaborador_base (
    id_colaborador INTEGER NOT NULL REFERENCES tb_colaborador(id_colaborador) ON DELETE CASCADE,
    ct_codigo VARCHAR(50) NOT NULL REFERENCES tb_base_atp(ct_codigo) ON UPDATE CASCADE ON DELETE CASCADE,
    tipo_vinculo VARCHAR(50) DEFAULT 'SECUNDARIO',
    PRIMARY KEY (id_colaborador, ct_codigo)
);

CREATE INDEX IF NOT EXISTS idx_colaborador_base_ct ON tb_colaborador_base(ct_codigo);

CREATE TABLE IF NOT EXISTS tb_foto_perfil (
    id_foto SERIAL PRIMARY KEY,
    id_tecnico INTEGER NOT NULL,
    foto_base64 TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_foto_perfil_tec ON tb_foto_perfil(id_tecnico);

-- 5. REGRAS DE GAMIFICAÇÃO & CAMPANHA (tb_campanha, tb_regra_kpi, tb_faixa_pontuacao)
CREATE TABLE IF NOT EXISTS tb_campanha (
    id_campanha SERIAL PRIMARY KEY,
    data_inicio DATE NOT NULL,
    data_fim DATE NOT NULL,
    ativa BOOLEAN DEFAULT TRUE,
    atualizado_em TIMESTAMP WITHOUT TIME ZONE DEFAULT NOW(),
    duracao_meses INTEGER DEFAULT 3
);

CREATE TABLE IF NOT EXISTS tb_regra_kpi (
    id_regra SERIAL PRIMARY KEY,
    nome_indicador VARCHAR(100) NOT NULL,
    descricao TEXT,
    classe VARCHAR(50),
    is_gatilho BOOLEAN DEFAULT FALSE,
    peso_percentual NUMERIC(5,2),
    meta_percentual NUMERIC(5,2)
);

CREATE TABLE IF NOT EXISTS tb_faixa_pontuacao (
    id_faixa SERIAL PRIMARY KEY,
    id_regra INTEGER REFERENCES tb_regra_kpi(id_regra) ON DELETE CASCADE,
    valor_minimo NUMERIC(10,2),
    valor_maximo NUMERIC(10,2),
    pontos_obtidos NUMERIC(10,2)
);

CREATE TABLE IF NOT EXISTS tb_sync_status (
    id_sync SERIAL PRIMARY KEY,
    tipo VARCHAR(50),
    status VARCHAR(50),
    progresso INTEGER DEFAULT 0,
    etapa TEXT,
    tabela_atual TEXT,
    total_linhas INTEGER DEFAULT 0,
    erro TEXT,
    tempo_segundos NUMERIC(10,2),
    estimated_seconds_remaining INTEGER,
    detalhes JSONB,
    updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT NOW()
);

-- 6. DADOS ANALÍTICOS E OPERACIONAIS DE CHAMADOS & PEÇAS
CREATE TABLE IF NOT EXISTS chamados (
    chamado VARCHAR(50),
    abertura TIMESTAMP WITHOUT TIME ZONE,
    serie VARCHAR(100),
    sku VARCHAR(100),
    descricao_material VARCHAR(255),
    equipamento VARCHAR(100),
    barebone VARCHAR(100),
    marca VARCHAR(100),
    segmento VARCHAR(100),
    tipo VARCHAR(100),
    projeto VARCHAR(100),
    assistencia_codigo VARCHAR(50),
    assistencia_nome VARCHAR(255),
    assistencia_tipo VARCHAR(100),
    assistencia_uf VARCHAR(10),
    assistencia_cidade VARCHAR(100),
    assistencia_centro_trabalho VARCHAR(50),
    sla_status VARCHAR(50),
    sla_prazo_data TIMESTAMP WITHOUT TIME ZONE,
    sla_inicio TIMESTAMP WITHOUT TIME ZONE,
    sla_fim TIMESTAMP WITHOUT TIME ZONE,
    ft TIMESTAMP WITHOUT TIME ZONE,
    encerramento TIMESTAMP WITHOUT TIME ZONE,
    encerramento_desc VARCHAR(255),
    cliente_codigo VARCHAR(50),
    cliente_nome VARCHAR(255),
    cliente_uf VARCHAR(10),
    cliente_cidade VARCHAR(100),
    tecnico_codigo VARCHAR(50),
    tecnico_nome VARCHAR(255),
    texto_abertura TEXT,
    texto_encerrado TEXT,
    ocorrencia_chamado VARCHAR(100),
    reincidente VARCHAR(50),
    prioritario VARCHAR(50),
    classifica_chamado VARCHAR(100),
    created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_chamados_ct ON chamados(assistencia_centro_trabalho);
CREATE INDEX IF NOT EXISTS idx_chamados_ft ON chamados(ft);
CREATE INDEX IF NOT EXISTS idx_chamados_tec ON chamados(tecnico_nome);

CREATE TABLE IF NOT EXISTS tb_chamado (
    chamado BIGINT PRIMARY KEY,
    id_tecnico INTEGER REFERENCES tb_colaborador(id_colaborador),
    assistencia_centro_trabalho VARCHAR(50),
    ft TIMESTAMP WITHOUT TIME ZONE,
    equipamento VARCHAR(100),
    projeto VARCHAR(100),
    sla_status VARCHAR(50),
    classifica_chamado VARCHAR(100),
    material_descricao VARCHAR(255),
    comercial VARCHAR(100),
    texto_encerrado TEXT,
    reincidente VARCHAR(50),
    assistencia_nome VARCHAR(255),
    tecnico_nome VARCHAR(255),
    is_urna BOOLEAN DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS idx_tb_chamado_tec ON tb_chamado(id_tecnico);
CREATE INDEX IF NOT EXISTS idx_tb_chamado_ft ON tb_chamado(ft);
CREATE INDEX IF NOT EXISTS idx_tb_chamado_ct ON tb_chamado(assistencia_centro_trabalho);

CREATE TABLE IF NOT EXISTS chamados_sla (
    chamado VARCHAR(50) PRIMARY KEY,
    ct_codigo VARCHAR(30),
    atp_nome VARCHAR(150),
    abertura TIMESTAMP WITH TIME ZONE,
    ft TIMESTAMP WITH TIME ZONE NOT NULL,
    encerramento TIMESTAMP WITH TIME ZONE,
    segmento VARCHAR(50) NOT NULL,
    tipo VARCHAR(80) NOT NULL,
    texto_abertura TEXT,
    texto_breve TEXT,
    encdesc VARCHAR(100),
    texto_encerrado TEXT,
    projeto VARCHAR(50),
    cliente_codigo VARCHAR(50),
    cliente_nome VARCHAR(200),
    cliente_uf VARCHAR(5),
    cliente_cidade VARCHAR(120),
    serie VARCHAR(80),
    sku VARCHAR(80),
    marca VARCHAR(80),
    equipamento VARCHAR(80),
    ocorrencia_chamado VARCHAR(150),
    classifica_chamado VARCHAR(150),
    tecnico_nome VARCHAR(150),
    sla_status VARCHAR(20) NOT NULL,
    fonte_carga VARCHAR(30) DEFAULT 'DATABRICKS',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_chamados_sla_ft ON chamados_sla(ft);
CREATE INDEX IF NOT EXISTS idx_chamados_sla_tecnico ON chamados_sla(tecnico_nome);
CREATE INDEX IF NOT EXISTS idx_chamados_sla_ct ON chamados_sla(ct_codigo);
CREATE INDEX IF NOT EXISTS idx_chamados_sla_status ON chamados_sla(sla_status);
CREATE INDEX IF NOT EXISTS idx_chamados_sla_segmento ON chamados_sla(segmento, tipo);
CREATE INDEX IF NOT EXISTS idx_chamados_sla_ocorrencia ON chamados_sla(ocorrencia_chamado);

CREATE TABLE IF NOT EXISTS pecas (
    chamado VARCHAR(50),
    tipo_equipamento VARCHAR(100),
    ft TIMESTAMP WITHOUT TIME ZONE,
    acao VARCHAR(255),
    cod_solic_desc VARCHAR(255),
    cod_aplic_desc VARCHAR(255),
    tecnico_nome VARCHAR(255),
    grupo_mercadoria VARCHAR(100),
    grupo_mercadoria_desc VARCHAR(255),
    ct_codigo VARCHAR(50),
    atp_nome VARCHAR(255),
    subgrupo VARCHAR(100),
    codigo_solicitado VARCHAR(50),
    codigo_solicitado_desc VARCHAR(255),
    codigo_aplicado VARCHAR(50),
    codigo_aplicado_desc VARCHAR(255),
    is_peca_critica BOOLEAN DEFAULT FALSE,
    fonte_carga VARCHAR(50),
    created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_pecas_chamado ON pecas(chamado);
CREATE INDEX IF NOT EXISTS idx_pecas_ft ON pecas(ft);
CREATE INDEX IF NOT EXISTS idx_pecas_ct ON pecas(ct_codigo);
CREATE INDEX IF NOT EXISTS idx_pecas_tec ON pecas(tecnico_nome);

CREATE TABLE IF NOT EXISTS tb_consumo_peca (
    id SERIAL PRIMARY KEY,
    chamado VARCHAR(50),
    ct VARCHAR(50),
    atp VARCHAR(150),
    abertura TIMESTAMP WITH TIME ZONE,
    ft TIMESTAMP WITH TIME ZONE,
    encerramento TIMESTAMP WITH TIME ZONE,
    segmento VARCHAR(50),
    tipo VARCHAR(80),
    texto_abertura TEXT,
    texto_breve TEXT,
    encdesc VARCHAR(100),
    texto_encerrado TEXT,
    projeto VARCHAR(50),
    cliente_codigo VARCHAR(50),
    cliente_nome VARCHAR(200),
    escritorio_vendas VARCHAR(100),
    cliente_uf VARCHAR(10),
    cliente_cidade VARCHAR(120),
    detentor_nome VARCHAR(200),
    detentor_cep VARCHAR(20),
    detentor_uf VARCHAR(10),
    detentor_cidade VARCHAR(120),
    detentor_bairro VARCHAR(100),
    detentor_logradouro VARCHAR(255),
    serie VARCHAR(80),
    sku VARCHAR(80),
    marca VARCHAR(80),
    equipamento VARCHAR(80),
    barebone VARCHAR(80),
    utiliza_peca VARCHAR(50),
    utiliza_peca_eng VARCHAR(50),
    hass VARCHAR(50),
    sintoma VARCHAR(150),
    ocorrencia_chamado VARCHAR(150),
    tempo_falha_meses VARCHAR(50),
    tecnico_nome VARCHAR(150),
    grupo_economico VARCHAR(100),
    os_cliente VARCHAR(100),
    idade_parque VARCHAR(50),
    idade_parque_falha VARCHAR(50),
    sintoma_eng VARCHAR(150),
    divisao_eng VARCHAR(100),
    varejo VARCHAR(50),
    subgrupo VARCHAR(100),
    codigo_solicitado VARCHAR(50),
    codigo_solicitado_desc VARCHAR(255),
    codigo_aplicado VARCHAR(50),
    codigo_aplicado_desc VARCHAR(255),
    causa VARCHAR(150),
    acao VARCHAR(255),
    serial_ant VARCHAR(100),
    serial_nov VARCHAR(100),
    data_inicio_garantia TIMESTAMP WITH TIME ZONE,
    data_ativacao TIMESTAMP WITH TIME ZONE,
    grupo_mercadoria VARCHAR(100),
    grupo_mercadoria_desc VARCHAR(255),
    tipo_posicionado VARCHAR(100),
    peca_control VARCHAR(100),
    status_chamado VARCHAR(100),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_tb_consumo_peca_chamado ON tb_consumo_peca(chamado);
CREATE INDEX IF NOT EXISTS idx_tb_consumo_peca_ft ON tb_consumo_peca(ft);
CREATE INDEX IF NOT EXISTS idx_tb_consumo_peca_ct ON tb_consumo_peca(ct);
CREATE INDEX IF NOT EXISTS idx_tb_consumo_peca_tec ON tb_consumo_peca(tecnico_nome);

CREATE TABLE IF NOT EXISTS reincidentes (
    chamado_rrc VARCHAR(50),
    ft_rrc TIMESTAMP WITHOUT TIME ZONE,
    encerrado_rrc TIMESTAMP WITHOUT TIME ZONE,
    tecnico_nome_rrc VARCHAR(255),
    assistencia_nome_rrc VARCHAR(255),
    assistencia_centro_trabalho_rrc VARCHAR(50),
    chamado_anterior VARCHAR(50),
    ft_anterior TIMESTAMP WITHOUT TIME ZONE,
    encerrado_anterior TIMESTAMP WITHOUT TIME ZONE,
    dias_reincidencia INTEGER,
    tecnico_nome_anterior VARCHAR(255),
    assistencia_nome_anterior VARCHAR(255),
    assistencia_centro_trabalho_anterior VARCHAR(50),
    projeto_rrc VARCHAR(100),
    classificacao VARCHAR(100),
    material_descricao_rrc VARCHAR(255),
    serie VARCHAR(100),
    segmento_rrc VARCHAR(100),
    tipo_rrc VARCHAR(100),
    tipo_anterior VARCHAR(100),
    encdesc_rrc VARCHAR(255),
    encdesc_anterio VARCHAR(255),
    material_rrc VARCHAR(100),
    equipamento VARCHAR(100),
    barebone VARCHAR(100),
    marca VARCHAR(100),
    cliente_nome_rrc VARCHAR(255),
    cliente_uf_rrc VARCHAR(10),
    cliente_cidade_rrc VARCHAR(100),
    prioritario VARCHAR(50)
);

CREATE INDEX IF NOT EXISTS idx_reinc_rrc ON reincidentes(chamado_rrc);
CREATE INDEX IF NOT EXISTS idx_reinc_ant ON reincidentes(chamado_anterior);
CREATE INDEX IF NOT EXISTS idx_reinc_tec_ant ON reincidentes(tecnico_nome_anterior);
CREATE INDEX IF NOT EXISTS idx_reinc_ft_rrc ON reincidentes(ft_rrc);

CREATE TABLE IF NOT EXISTS tb_encerrados_rrc (
    chamado VARCHAR(50) PRIMARY KEY,
    abertura TIMESTAMP WITHOUT TIME ZONE,
    serie VARCHAR(100),
    sku VARCHAR(100),
    descricao_material VARCHAR(255),
    equipamento VARCHAR(100),
    barebone VARCHAR(100),
    marca VARCHAR(100),
    segmento VARCHAR(100),
    tipo VARCHAR(100),
    projeto VARCHAR(100),
    assistencia_codigo VARCHAR(50),
    assistencia_nome VARCHAR(255),
    assistencia_tipo VARCHAR(100),
    assistencia_uf VARCHAR(10),
    assistencia_cidade VARCHAR(100),
    ft TIMESTAMP WITHOUT TIME ZONE,
    encerramento TIMESTAMP WITHOUT TIME ZONE,
    encerramento_desc VARCHAR(255),
    cliente_codigo VARCHAR(50),
    cliente_nome VARCHAR(255),
    cliente_uf VARCHAR(10),
    cliente_cidade VARCHAR(100),
    tecnico_nome VARCHAR(255),
    texto_abertura TEXT,
    texto_encerrado TEXT,
    ocorrencia_chamado VARCHAR(100),
    reincidente VARCHAR(50),
    prioritario VARCHAR(50),
    created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_enc_rrc_ft ON tb_encerrados_rrc(ft);
CREATE INDEX IF NOT EXISTS idx_enc_rrc_tec ON tb_encerrados_rrc(tecnico_nome);

CREATE TABLE IF NOT EXISTS tb_apuracao_mensal (
    id_apuracao SERIAL PRIMARY KEY,
    id_tecnico INTEGER REFERENCES tb_colaborador(id_colaborador),
    mes_ano DATE NOT NULL,
    atingimento_sla NUMERIC(5,2),
    pontos_sla NUMERIC(10,2),
    atingimento_reincidencia NUMERIC(5,2),
    pontos_reincidencia NUMERIC(10,2),
    atingimento_pecas NUMERIC(5,2),
    pontos_pecas NUMERIC(10,2),
    pontuacao_total NUMERIC(10,2),
    status_elegibilidade BOOLEAN DEFAULT TRUE,
    motivo_inelegibilidade VARCHAR(255),
    data_calculo TIMESTAMP WITHOUT TIME ZONE DEFAULT NOW(),
    total_chamados INTEGER DEFAULT 0,
    atingimento_perdidos NUMERIC(5,2),
    pontos_perdidos DOUBLE PRECISION DEFAULT 0.0,
    atingimento_reincidencia_equipe NUMERIC(5,2),
    pontos_reincidencia_equipe DOUBLE PRECISION DEFAULT 0.0,
    fonte_rrc_denominador VARCHAR(50) DEFAULT 'DATABRICKS_CHAMADOS',
    fonte_reincidencia VARCHAR(50) DEFAULT 'DATABRICKS_REINCIDENTES',
    fonte_pecas VARCHAR(50) DEFAULT 'DATABRICKS_PECAS',
    data_sincronizacao TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_apuracao_tecnico_mes UNIQUE (id_tecnico, mes_ano)
);

CREATE INDEX IF NOT EXISTS idx_apuracao_mes ON tb_apuracao_mensal(mes_ano);
CREATE INDEX IF NOT EXISTS idx_apuracao_tecnico ON tb_apuracao_mensal(id_tecnico);

-- 7. VIEWS DE COMPATIBILIDADE RETROATIVA
CREATE OR REPLACE VIEW tb_tecnico_base AS
SELECT id_colaborador AS id_tecnico, ct_codigo
FROM tb_colaborador_base;

CREATE OR REPLACE VIEW tb_supervisor AS
SELECT DISTINCT ON (COALESCE(c.id_supervisor_legado, c.id_colaborador))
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
WHERE c.role IN ('SUPERVISOR', 'ADMINISTRADOR', 'MODERADOR')
  AND c.id_colaborador <> 6
ORDER BY 
    COALESCE(c.id_supervisor_legado, c.id_colaborador),
    (c.status_colaborador = 'Ativo') DESC,
    (c.id_supervisor_legado IS NOT NULL) DESC,
    c.id_colaborador DESC;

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
    COALESCE(gestor.id_supervisor_legado, c.id_gestor) AS id_supervisor,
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
    COALESCE(gestor_emp.id_supervisor_legado, c.id_gestor_emprestimo) AS id_supervisor_emprestimo,
    c.ct_codigo_emprestimo AS codigo_base_atp_emprestimo,
    (c.status_colaborador = ANY (ARRAY['Ativo'::character varying, 'Emprestado'::character varying])) AS fl_validado
FROM tb_colaborador c
LEFT JOIN tb_colaborador gestor ON c.id_gestor = gestor.id_colaborador
LEFT JOIN tb_colaborador gestor_emp ON c.id_gestor_emprestimo = gestor_emp.id_colaborador;

-- 8. TRIGGERS INSTEAD OF TRANSPARENTES PARA AS VIEWS
CREATE OR REPLACE FUNCTION trg_tb_supervisor_instead_of()
RETURNS TRIGGER AS $$
DECLARE
    v_colab_id INTEGER;
BEGIN
    IF TG_OP = 'UPDATE' THEN
        SELECT id_colaborador INTO v_colab_id
        FROM tb_colaborador
        WHERE (id_supervisor_legado = OLD.id_supervisor OR id_colaborador = OLD.id_supervisor)
          AND role IN ('SUPERVISOR', 'ADMINISTRADOR', 'MODERADOR')
        ORDER BY (status_colaborador = 'Ativo') DESC, (id_supervisor_legado IS NOT NULL) DESC, id_colaborador DESC
        LIMIT 1;

        IF v_colab_id IS NOT NULL THEN
            UPDATE tb_colaborador
            SET 
                matricula = COALESCE(NEW.matricula, matricula),
                nome_completo = COALESCE(NEW.nome_completo, nome_completo),
                primeiro_nome = COALESCE(NEW.primeiro_nome, primeiro_nome),
                sobrenome = COALESCE(NEW.sobrenome, sobrenome),
                role = COALESCE(NEW.role, role),
                ativo = COALESCE(NEW.ativo, ativo),
                status_colaborador = CASE 
                    WHEN NEW.status_supervisor IS NOT NULL THEN NEW.status_supervisor 
                    WHEN NEW.ativo IS NOT NULL THEN (CASE WHEN NEW.ativo THEN 'Ativo' ELSE 'Inativo' END)
                    ELSE status_colaborador 
                END,
                email = COALESCE(NEW.email, email),
                celular_corporativo = COALESCE(NEW.celular_corporativo, celular_corporativo),
                cpf = COALESCE(NEW.cpf, cpf),
                senha_hash = COALESCE(NEW.senha, senha_hash),
                is_primeiro_acesso = COALESCE(NEW.is_primeiro_acesso, is_primeiro_acesso),
                id_usuario = COALESCE(NEW.id_usuario, id_usuario),
                id_gestor = COALESCE(NEW.id_coordenador, id_gestor),
                updated_at = NOW()
            WHERE id_colaborador = v_colab_id;

            UPDATE tb_usuario
            SET 
                senha_hash = COALESCE(NEW.senha, senha_hash),
                is_primeiro_acesso = COALESCE(NEW.is_primeiro_acesso, is_primeiro_acesso),
                ativo = COALESCE(NEW.ativo, ativo),
                email = COALESCE(NEW.email, email),
                nome_completo = COALESCE(NEW.nome_completo, nome_completo),
                perfil_acesso = CASE 
                    WHEN UPPER(COALESCE(NEW.role, '')) = 'MODERADOR' THEN 'MODERADOR'::enum_perfil_acesso
                    ELSE 'ADMINISTRADOR'::enum_perfil_acesso
                END,
                nivel_organizacional = 'SUPERVISOR'::enum_nivel_organizacional,
                updated_at = NOW()
            WHERE id_usuario = (SELECT id_usuario FROM tb_colaborador WHERE id_colaborador = v_colab_id)
               OR UPPER(TRIM(matricula)) = UPPER(TRIM(COALESCE(NEW.matricula, OLD.matricula)));
        END IF;

        RETURN NEW;

    ELSIF TG_OP = 'INSERT' THEN
        INSERT INTO tb_colaborador (
            matricula, nome_completo, primeiro_nome, sobrenome,
            role, ativo, status_colaborador, email, celular_corporativo,
            cpf, senha_hash, is_primeiro_acesso, id_supervisor_legado, id_gestor,
            ct_codigo_base
        ) VALUES (
            NEW.matricula, NEW.nome_completo, NEW.primeiro_nome, NEW.sobrenome,
            COALESCE(NEW.role, 'SUPERVISOR'),
            COALESCE(NEW.ativo, true),
            COALESCE(NEW.status_supervisor, 'Ativo'),
            NEW.email, NEW.celular_corporativo, NEW.cpf,
            NEW.senha, COALESCE(NEW.is_primeiro_acesso, true),
            NEW.id_supervisor, NEW.id_coordenador,
            '2791005'
        ) RETURNING COALESCE(id_supervisor_legado, id_colaborador) INTO NEW.id_supervisor;

        IF NEW.matricula IS NOT NULL AND TRIM(NEW.matricula) <> '' THEN
            INSERT INTO tb_usuario (
                matricula, senha_hash, nome_completo, primeiro_nome, sobrenome, email,
                perfil_acesso, nivel_organizacional, ativo, is_primeiro_acesso
            ) VALUES (
                TRIM(NEW.matricula),
                COALESCE(NEW.senha, '$2b$10$UE2lBW/xzn9KyUU2Bsp1m.bFS53RiWeGboDRHvNbioYfMzC4KzcOG'),
                NEW.nome_completo, NEW.primeiro_nome, NEW.sobrenome, NEW.email,
                'ADMINISTRADOR'::enum_perfil_acesso, 'SUPERVISOR'::enum_nivel_organizacional,
                COALESCE(NEW.ativo, true), COALESCE(NEW.is_primeiro_acesso, true)
            ) ON CONFLICT (matricula) DO UPDATE SET
                senha_hash = EXCLUDED.senha_hash,
                ativo = EXCLUDED.ativo,
                perfil_acesso = EXCLUDED.perfil_acesso;

            UPDATE tb_colaborador c
            SET id_usuario = u.id_usuario
            FROM tb_usuario u
            WHERE UPPER(TRIM(u.matricula)) = UPPER(TRIM(c.matricula))
              AND c.id_supervisor_legado = NEW.id_supervisor;
        END IF;

        RETURN NEW;

    ELSIF TG_OP = 'DELETE' THEN
        UPDATE tb_colaborador
        SET status_colaborador = 'Inativo', ativo = false
        WHERE (id_supervisor_legado = OLD.id_supervisor OR id_colaborador = OLD.id_supervisor)
          AND role IN ('SUPERVISOR', 'ADMINISTRADOR', 'MODERADOR');
        RETURN OLD;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_tb_supervisor_io ON tb_supervisor;
CREATE TRIGGER trg_tb_supervisor_io
INSTEAD OF INSERT OR UPDATE OR DELETE ON tb_supervisor
FOR EACH ROW EXECUTE FUNCTION trg_tb_supervisor_instead_of();

CREATE OR REPLACE FUNCTION trg_tb_tecnico_instead_of()
RETURNS TRIGGER AS $$
DECLARE
    v_gestor_id INTEGER;
    v_gestor_emp_id INTEGER;
BEGIN
    IF TG_OP = 'UPDATE' THEN
        IF NEW.id_supervisor IS NOT NULL THEN
            SELECT id_colaborador INTO v_gestor_id
            FROM tb_colaborador
            WHERE id_supervisor_legado = NEW.id_supervisor
               OR (id_colaborador = NEW.id_supervisor AND role IN ('SUPERVISOR', 'ADMINISTRADOR', 'MODERADOR'))
            ORDER BY (status_colaborador = 'Ativo') DESC
            LIMIT 1;
        ELSE
            v_gestor_id := NULL;
        END IF;

        IF NEW.id_supervisor_emprestimo IS NOT NULL THEN
            SELECT id_colaborador INTO v_gestor_emp_id
            FROM tb_colaborador
            WHERE id_supervisor_legado = NEW.id_supervisor_emprestimo
               OR (id_colaborador = NEW.id_supervisor_emprestimo AND role IN ('SUPERVISOR', 'ADMINISTRADOR', 'MODERADOR'))
            ORDER BY (status_colaborador = 'Ativo') DESC
            LIMIT 1;
        ELSE
            v_gestor_emp_id := NULL;
        END IF;

        UPDATE tb_colaborador
        SET 
            matricula = COALESCE(NEW.matricula, matricula),
            nome_completo = COALESCE(NEW.nome_completo, nome_completo),
            primeiro_nome = COALESCE(NEW.primeiro_nome, primeiro_nome),
            sobrenome = COALESCE(NEW.sobrenome, sobrenome),
            cargo = COALESCE(NEW.cargo, cargo),
            status_colaborador = COALESCE(NEW.status_colaborador, status_colaborador),
            ativo = (COALESCE(NEW.status_colaborador, status_colaborador) IN ('Ativo', 'Emprestado')),
            ct_codigo_base = COALESCE(NEW.codigo_base_atp, ct_codigo_base),
            centro_custo = COALESCE(NEW.centro_custo, centro_custo),
            id_gestor = COALESCE(v_gestor_id, id_gestor),
            id_gestor_emprestimo = v_gestor_emp_id,
            ct_codigo_emprestimo = NEW.codigo_base_atp_emprestimo,
            email = COALESCE(NEW.email, email),
            cpf = COALESCE(NEW.cpf, cpf),
            celular_corporativo = COALESCE(NEW.celular_corporativo, celular_corporativo),
            senha_hash = COALESCE(NEW.senha, senha_hash),
            is_primeiro_acesso = COALESCE(NEW.is_primeiro_acesso, is_primeiro_acesso),
            id_usuario = COALESCE(NEW.id_usuario, id_usuario),
            role = COALESCE(NEW.role, role),
            updated_at = NOW()
        WHERE id_colaborador = OLD.id_tecnico;

        IF NEW.matricula IS NOT NULL AND TRIM(NEW.matricula) <> '' THEN
            UPDATE tb_usuario
            SET 
                senha_hash = COALESCE(NEW.senha, senha_hash),
                is_primeiro_acesso = COALESCE(NEW.is_primeiro_acesso, is_primeiro_acesso),
                ativo = (COALESCE(NEW.status_colaborador, 'Ativo') IN ('Ativo', 'Emprestado')),
                email = COALESCE(NEW.email, email),
                nome_completo = COALESCE(NEW.nome_completo, nome_completo),
                updated_at = NOW()
            WHERE id_usuario = COALESCE(NEW.id_usuario, OLD.id_usuario)
               OR UPPER(TRIM(matricula)) = UPPER(TRIM(NEW.matricula));
        END IF;

        RETURN NEW;

    ELSIF TG_OP = 'INSERT' THEN
        IF NEW.id_supervisor IS NOT NULL THEN
            SELECT id_colaborador INTO v_gestor_id
            FROM tb_colaborador
            WHERE id_supervisor_legado = NEW.id_supervisor
               OR (id_colaborador = NEW.id_supervisor AND role IN ('SUPERVISOR', 'ADMINISTRADOR', 'MODERADOR'))
            ORDER BY (status_colaborador = 'Ativo') DESC
            LIMIT 1;
        ELSE
            v_gestor_id := NULL;
        END IF;

        IF NEW.id_supervisor_emprestimo IS NOT NULL THEN
            SELECT id_colaborador INTO v_gestor_emp_id
            FROM tb_colaborador
            WHERE id_supervisor_legado = NEW.id_supervisor_emprestimo
               OR (id_colaborador = NEW.id_supervisor_emprestimo AND role IN ('SUPERVISOR', 'ADMINISTRADOR', 'MODERADOR'))
            ORDER BY (status_colaborador = 'Ativo') DESC
            LIMIT 1;
        ELSE
            v_gestor_emp_id := NULL;
        END IF;

        INSERT INTO tb_colaborador (
            matricula, nome_completo, primeiro_nome, sobrenome, cargo,
            status_colaborador, ativo, ct_codigo_base, centro_custo,
            id_gestor, id_gestor_emprestimo, ct_codigo_emprestimo,
            email, cpf, celular_corporativo, role, is_primeiro_acesso,
            senha_hash, id_usuario
        ) VALUES (
            NEW.matricula, NEW.nome_completo, NEW.primeiro_nome, NEW.sobrenome, NEW.cargo,
            COALESCE(NEW.status_colaborador, 'Ativo'),
            (COALESCE(NEW.status_colaborador, 'Ativo') IN ('Ativo', 'Emprestado')),
            NEW.codigo_base_atp, NEW.centro_custo,
            v_gestor_id, v_gestor_emp_id, NEW.codigo_base_atp_emprestimo,
            NEW.email, NEW.cpf, NEW.celular_corporativo,
            COALESCE(NEW.role, 'PADRAO'), COALESCE(NEW.is_primeiro_acesso, true),
            NEW.senha, NEW.id_usuario
        ) RETURNING id_colaborador INTO NEW.id_tecnico;

        IF NEW.matricula IS NOT NULL AND TRIM(NEW.matricula) <> '' THEN
            INSERT INTO tb_usuario (
                matricula, senha_hash, nome_completo, primeiro_nome, sobrenome, email,
                perfil_acesso, nivel_organizacional, ativo, is_primeiro_acesso
            ) VALUES (
                TRIM(NEW.matricula),
                COALESCE(NEW.senha, '$2b$10$UE2lBW/xzn9KyUU2Bsp1m.bFS53RiWeGboDRHvNbioYfMzC4KzcOG'),
                NEW.nome_completo, NEW.primeiro_nome, NEW.sobrenome, NEW.email,
                'PADRAO'::enum_perfil_acesso, 'TECNICO'::enum_nivel_organizacional,
                (COALESCE(NEW.status_colaborador, 'Ativo') IN ('Ativo', 'Emprestado')),
                COALESCE(NEW.is_primeiro_acesso, true)
            ) ON CONFLICT (matricula) DO UPDATE SET
                senha_hash = EXCLUDED.senha_hash,
                ativo = EXCLUDED.ativo;

            UPDATE tb_colaborador
            SET id_usuario = (SELECT id_usuario FROM tb_usuario WHERE UPPER(TRIM(matricula)) = UPPER(TRIM(NEW.matricula)) LIMIT 1)
            WHERE id_colaborador = NEW.id_tecnico AND id_usuario IS NULL;
        END IF;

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

-- 9. VIEWS ANALÍTICAS DE INDICADORES & PERFORMANCE
CREATE OR REPLACE VIEW vw_chamados_por_tecnico AS
SELECT 
    c.id_tecnico,
    col.nome_completo AS tecnico_nome,
    COUNT(c.chamado) AS total_chamados,
    COUNT(c.chamado) FILTER (WHERE c.sla_status = 'NO PRAZO') AS chamados_no_prazo,
    ROUND((COUNT(c.chamado) FILTER (WHERE c.sla_status = 'NO PRAZO')::NUMERIC / NULLIF(COUNT(c.chamado), 0)::NUMERIC) * 100, 2) AS percentual_sla
FROM tb_chamado c
JOIN tb_colaborador col ON col.id_colaborador = c.id_tecnico
GROUP BY c.id_tecnico, col.nome_completo;

CREATE OR REPLACE VIEW vw_indicadores_tecnico AS
SELECT 
    a.id_tecnico,
    c.matricula,
    c.nome_completo,
    a.mes_ano,
    a.atingimento_sla,
    a.pontos_sla,
    a.atingimento_perdidos,
    a.pontos_perdidos,
    a.atingimento_reincidencia,
    a.pontos_reincidencia,
    a.atingimento_reincidencia_equipe,
    a.pontos_reincidencia_equipe,
    a.atingimento_pecas,
    a.pontos_pecas,
    a.pontuacao_total,
    a.status_elegibilidade
FROM tb_apuracao_mensal a
JOIN tb_colaborador c ON c.id_colaborador = a.id_tecnico;

CREATE OR REPLACE VIEW vw_sla_por_tecnico AS
SELECT 
    c.id_tecnico,
    c.tecnico_nome,
    COUNT(*) AS total,
    COUNT(*) FILTER (WHERE c.sla_status = 'NO PRAZO') AS no_prazo,
    COUNT(*) FILTER (WHERE c.sla_status = 'FORA DO PRAZO') AS fora_prazo,
    ROUND(COUNT(*) FILTER (WHERE c.sla_status = 'NO PRAZO')::NUMERIC / NULLIF(COUNT(*), 0) * 100, 2) AS sla_atingido
FROM tb_chamado c
WHERE c.sla_status IN ('NO PRAZO', 'FORA DO PRAZO')
GROUP BY c.id_tecnico, c.tecnico_nome;

CREATE OR REPLACE VIEW vw_apuracao_pontos AS
SELECT 
    id_apuracao,
    id_tecnico,
    mes_ano,
    atingimento_sla,
    pontos_sla,
    atingimento_reincidencia,
    pontos_reincidencia,
    atingimento_pecas,
    pontos_pecas,
    pontuacao_total,
    status_elegibilidade
FROM tb_apuracao_mensal;

CREATE OR REPLACE VIEW vw_eficiencia_pecas AS
SELECT 
    p.ct_codigo,
    p.atp_nome AS assistencia_nome,
    COUNT(*) AS total_pecas,
    COUNT(DISTINCT p.chamado) AS chamados_com_pecas
FROM pecas p
GROUP BY p.ct_codigo, p.atp_nome;

CREATE OR REPLACE VIEW vw_ranking_mensal AS
SELECT 
    a.mes_ano,
    a.id_tecnico,
    c.nome_completo,
    c.matricula,
    c.ct_codigo_base,
    b.nome_atp AS base_nome,
    a.pontuacao_total,
    DENSE_RANK() OVER (PARTITION BY a.mes_ano ORDER BY a.pontuacao_total DESC NULLS LAST) AS posicao_geral
FROM tb_apuracao_mensal a
JOIN tb_colaborador c ON c.id_colaborador = a.id_tecnico
LEFT JOIN tb_base_atp b ON b.ct_codigo = c.ct_codigo_base
WHERE a.status_elegibilidade = TRUE;

COMMIT;
