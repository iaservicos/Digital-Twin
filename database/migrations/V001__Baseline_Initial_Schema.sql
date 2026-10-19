-- ============================================================================
-- V001: Baseline Initial Schema - Digital Twin de Servicos (Brilha Mais)
-- Escopo oficial da aplicacao:
--   - Identidade, Acesso e Estrutura Hierarquica (Usuarios, Tecnicos, Supervisores, Coordenadores, Gerentes, Bases)
--   - Dados Operacionais e Ingestao (Chamados, Pecas, Reincidencias, SLA)
--   - Motor de Regras e Gamificacao (Campanhas, Regras KPI, Faixas, Apuracao Mensal)
--   - 6 Views Analiticas Oficiais
-- ============================================================================

-- ----------------------------------------------------------------------------
-- Tipos Customizados (ENUMS)
-- ----------------------------------------------------------------------------
DO $$ BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_type t 
        JOIN pg_namespace n ON t.typnamespace = n.oid 
        WHERE t.typname = 'enum_nivel_organizacional' AND n.nspname = current_schema()
    ) THEN
        CREATE TYPE enum_nivel_organizacional AS ENUM ('TECNICO', 'SUPERVISOR', 'GERENTE', 'TI');
    END IF;
END $$;

DO $$ BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_type t 
        JOIN pg_namespace n ON t.typnamespace = n.oid 
        WHERE t.typname = 'enum_perfil_acesso' AND n.nspname = current_schema()
    ) THEN
        CREATE TYPE enum_perfil_acesso AS ENUM ('PADRAO', 'ADMINISTRADOR', 'MODERADOR');
    END IF;
END $$;

-- ----------------------------------------------------------------------------
-- Tabela: tb_usuario
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tb_usuario (
    "id_usuario" SERIAL NOT NULL,
    "matricula" VARCHAR(30) NOT NULL,
    "senha_hash" VARCHAR(255) NOT NULL,
    "nome_completo" VARCHAR(150) NOT NULL,
    "primeiro_nome" VARCHAR(60),
    "sobrenome" VARCHAR(90),
    "email" VARCHAR(120),
    "perfil_acesso" enum_perfil_acesso DEFAULT 'PADRAO'::enum_perfil_acesso NOT NULL,
    "nivel_organizacional" enum_nivel_organizacional DEFAULT 'TECNICO'::enum_nivel_organizacional NOT NULL,
    "ativo" BOOLEAN DEFAULT true NOT NULL,
    "is_primeiro_acesso" BOOLEAN DEFAULT true NOT NULL,
    "created_at" TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    "updated_at" TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT "pk_tb_usuario" PRIMARY KEY ("id_usuario")
);

CREATE UNIQUE INDEX IF NOT EXISTS tb_usuario_matricula_key ON tb_usuario USING btree (matricula);
CREATE INDEX IF NOT EXISTS idx_usuario_matricula ON tb_usuario USING btree (matricula);
CREATE INDEX IF NOT EXISTS idx_usuario_perfil ON tb_usuario USING btree (perfil_acesso, nivel_organizacional);

-- ----------------------------------------------------------------------------
-- Tabela: tb_coordenador
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tb_coordenador (
    "id_coordenador" SERIAL NOT NULL,
    "id_gerente" INTEGER,
    "nome_completo" VARCHAR(150) NOT NULL,
    "email" VARCHAR(150),
    "ativo" BOOLEAN DEFAULT true,
    "matricula" VARCHAR(50),
    "cpf" VARCHAR(20),
    CONSTRAINT "pk_tb_coordenador" PRIMARY KEY ("id_coordenador")
);

CREATE UNIQUE INDEX IF NOT EXISTS tb_coordenador_email_key ON tb_coordenador USING btree (email);

-- ----------------------------------------------------------------------------
-- Tabela: tb_supervisor
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tb_supervisor (
    "id_supervisor" SERIAL NOT NULL,
    "matricula" VARCHAR(20),
    "nome_completo" VARCHAR(150) NOT NULL,
    "senha" VARCHAR(255),
    "role" VARCHAR(50) DEFAULT 'ADMINISTRADOR'::character varying,
    "ativo" BOOLEAN DEFAULT true,
    "is_primeiro_acesso" BOOLEAN DEFAULT true,
    "email" VARCHAR(150),
    "id_coordenador" INTEGER,
    "celular_corporativo" VARCHAR(50),
    "primeiro_nome" VARCHAR(100),
    "sobrenome" VARCHAR(150),
    "status_supervisor" VARCHAR(30) DEFAULT 'ATIVO'::character varying,
    "cpf" VARCHAR(20),
    "id_usuario" INTEGER,
    CONSTRAINT "pk_tb_supervisor" PRIMARY KEY ("id_supervisor")
);

CREATE INDEX IF NOT EXISTS idx_tb_supervisor_ativo ON tb_supervisor USING btree (ativo);
CREATE UNIQUE INDEX IF NOT EXISTS tb_supervisor_matricula_key ON tb_supervisor USING btree (matricula);
CREATE UNIQUE INDEX IF NOT EXISTS tb_supervisor_email_key ON tb_supervisor USING btree (email);

-- ----------------------------------------------------------------------------
-- Tabela: tb_gerente
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tb_gerente (
    "id_gerente" SERIAL NOT NULL,
    "nome_completo" VARCHAR(150) NOT NULL,
    "email" VARCHAR(150),
    "ativo" BOOLEAN DEFAULT true,
    CONSTRAINT "pk_tb_gerente" PRIMARY KEY ("id_gerente")
);

CREATE UNIQUE INDEX IF NOT EXISTS tb_gerente_email_key ON tb_gerente USING btree (email);

-- ----------------------------------------------------------------------------
-- Tabela: tb_base_atp
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tb_base_atp (
    "ct_codigo" VARCHAR(20) NOT NULL,
    "nome_atp" VARCHAR(150) NOT NULL,
    "tipo_atp" VARCHAR(50),
    "cidade" VARCHAR(100),
    "uf" CHARACTER,
    "regiao" VARCHAR(50),
    "supervisor" VARCHAR(100),
    "responsavel" VARCHAR(100),
    "atp" VARCHAR(255),
    "tipo" VARCHAR(50),
    "atp_resumidas" VARCHAR(100),
    "cc_ct_cidade" VARCHAR(255),
    "id_supervisor" INTEGER,
    "id_base" SERIAL NOT NULL,
    "ativa" BOOLEAN DEFAULT true,
    "opera_frota" BOOLEAN DEFAULT false,
    "status_base" VARCHAR(30) DEFAULT 'OPERACIONAL'::character varying,
    CONSTRAINT "pk_tb_base_atp" PRIMARY KEY ("id_base")
);

CREATE INDEX IF NOT EXISTS idx_tb_base_atp_opera_frota ON tb_base_atp USING btree (opera_frota);
CREATE INDEX IF NOT EXISTS idx_tb_base_atp_ativa ON tb_base_atp USING btree (ativa);
CREATE UNIQUE INDEX IF NOT EXISTS tb_base_atp_ct_codigo_unique ON tb_base_atp USING btree (ct_codigo);

-- ----------------------------------------------------------------------------
-- Tabela: tb_base_atp_municipios
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tb_base_atp_municipios (
    "ct_codigo" VARCHAR(20),
    "nome_atp" VARCHAR(150),
    "tipo_atp" VARCHAR(50),
    "cidade" VARCHAR(100),
    "uf" CHARACTER,
    "regiao" VARCHAR(50),
    "supervisor" VARCHAR(100),
    "responsavel" VARCHAR(100),
    "atp" VARCHAR(255),
    "tipo" VARCHAR(50),
    "atp_resumidas" VARCHAR(100),
    "cc_ct_cidade" VARCHAR(255),
    "id_supervisor" INTEGER,
    "id_base" INTEGER,
    "ativa" BOOLEAN,
    "opera_frota" BOOLEAN,
    "status_base" VARCHAR(30)
);

-- ----------------------------------------------------------------------------
-- Tabela: tb_campanha
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tb_campanha (
    "id_campanha" SERIAL NOT NULL,
    "data_inicio" DATE NOT NULL,
    "data_fim" DATE NOT NULL,
    "ativa" BOOLEAN DEFAULT true,
    "atualizado_em" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    "duracao_meses" INTEGER DEFAULT 1,
    CONSTRAINT "pk_tb_campanha" PRIMARY KEY ("id_campanha")
);

-- ----------------------------------------------------------------------------
-- Tabela: tb_regra_kpi
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tb_regra_kpi (
    "id_regra" SERIAL NOT NULL,
    "nome_indicador" VARCHAR(100) NOT NULL,
    "descricao" TEXT,
    "classe" VARCHAR(20),
    "is_gatilho" BOOLEAN DEFAULT false,
    "peso_percentual" NUMERIC(5, 2),
    "meta_percentual" NUMERIC(5, 2),
    CONSTRAINT "pk_tb_regra_kpi" PRIMARY KEY ("id_regra")
);

-- ----------------------------------------------------------------------------
-- Tabela: tb_faixa_pontuacao
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tb_faixa_pontuacao (
    "id_faixa" SERIAL NOT NULL,
    "id_regra" INTEGER,
    "valor_minimo" NUMERIC(5, 4),
    "valor_maximo" NUMERIC(5, 4),
    "pontos_obtidos" NUMERIC(5, 2),
    CONSTRAINT "pk_tb_faixa_pontuacao" PRIMARY KEY ("id_faixa")
);

-- ----------------------------------------------------------------------------
-- Tabela: tb_tecnico
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tb_tecnico (
    "id_tecnico" SERIAL NOT NULL,
    "matricula" VARCHAR(20),
    "nome_completo" VARCHAR(150) NOT NULL,
    "cargo" VARCHAR(100) DEFAULT 'Técnico On-site'::character varying,
    "ativo" BOOLEAN DEFAULT true,
    "senha" VARCHAR(255),
    "is_primeiro_acesso" BOOLEAN DEFAULT true,
    "cpf" VARCHAR(20),
    "role" VARCHAR(20) DEFAULT 'PADRAO'::character varying,
    "email" VARCHAR(150),
    "celular_corporativo" VARCHAR(50),
    "id_supervisor" INTEGER,
    "primeiro_nome" VARCHAR(100),
    "sobrenome" VARCHAR(150),
    "status_colaborador" VARCHAR(30) DEFAULT 'ATIVO'::character varying,
    "data_admissao" DATE,
    "data_demissao" DATE,
    "cnh_numero" VARCHAR(30),
    "cnh_categoria" VARCHAR(10),
    "cnh_vencimento" DATE,
    "cnh_pontuacao" INTEGER DEFAULT 0,
    "rg" VARCHAR(25),
    "data_nascimento" DATE,
    "codigo_sap_fornecedor" VARCHAR(50),
    "id_externo_supabase" INTEGER,
    "regiao" VARCHAR(10),
    "orgao_emissor" VARCHAR(50),
    "endereco_atual" TEXT,
    "cidade_uf" VARCHAR(100),
    "tipo_contrato" VARCHAR(50) DEFAULT 'proprio'::character varying,
    "nome_databricks" VARCHAR(150),
    "email_logistica" VARCHAR(150),
    "dia_inventario" VARCHAR(20),
    "horario_inventario" TIME WITHOUT TIME ZONE,
    "nome_base_origem" VARCHAR(100),
    "afastado" BOOLEAN DEFAULT false,
    "created_at" TIMESTAMPTZ DEFAULT now(),
    "updated_at" TIMESTAMPTZ DEFAULT now(),
    "centro_custo" VARCHAR(50),
    "id_usuario" INTEGER,
    "codigo_base_atp" VARCHAR(50),
    "id_supervisor_emprestimo" INTEGER,
    "codigo_base_atp_emprestimo" VARCHAR(50),
    "fl_validado" BOOLEAN DEFAULT false,
    CONSTRAINT "pk_tb_tecnico" PRIMARY KEY ("id_tecnico")
);

CREATE UNIQUE INDEX IF NOT EXISTS tb_tecnico_matricula_cpf_key ON tb_tecnico USING btree (matricula);
CREATE UNIQUE INDEX IF NOT EXISTS tb_tecnico_cpf_key ON tb_tecnico USING btree (cpf);
CREATE INDEX IF NOT EXISTS idx_tb_tecnico_ativo ON tb_tecnico USING btree (ativo);
CREATE INDEX IF NOT EXISTS idx_tb_tecnico_status ON tb_tecnico USING btree (status_colaborador);
CREATE INDEX IF NOT EXISTS idx_tb_tecnico_cnh_vencimento ON tb_tecnico USING btree (cnh_vencimento);
CREATE INDEX IF NOT EXISTS idx_tecnico_cpf ON tb_tecnico USING btree (cpf);
CREATE INDEX IF NOT EXISTS idx_tecnico_matricula ON tb_tecnico USING btree (matricula);
CREATE INDEX IF NOT EXISTS idx_tecnico_ativo ON tb_tecnico USING btree (ativo);
CREATE INDEX IF NOT EXISTS idx_tecnico_nome_databricks ON tb_tecnico USING btree (nome_databricks);
CREATE INDEX IF NOT EXISTS idx_tecnico_centro_custo ON tb_tecnico USING btree (centro_custo);
CREATE INDEX IF NOT EXISTS idx_tb_tecnico_fl_validado ON tb_tecnico USING btree (fl_validado);

-- ----------------------------------------------------------------------------
-- Tabela: tb_tecnico_base
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tb_tecnico_base (
    "id_tecnico" INTEGER NOT NULL,
    "ct_codigo" VARCHAR(20) NOT NULL,
    CONSTRAINT "pk_tb_tecnico_base" PRIMARY KEY ("id_tecnico", "ct_codigo")
);

-- ----------------------------------------------------------------------------
-- Tabela: tb_foto_perfil
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tb_foto_perfil (
    "id_foto" SERIAL NOT NULL,
    "id_tecnico" INTEGER NOT NULL,
    "foto_base64" TEXT NOT NULL,
    CONSTRAINT "pk_tb_foto_perfil" PRIMARY KEY ("id_foto")
);

CREATE UNIQUE INDEX IF NOT EXISTS tb_foto_perfil_id_tecnico_key ON tb_foto_perfil USING btree (id_tecnico);

-- ----------------------------------------------------------------------------
-- Tabela: tb_sessao_acesso
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tb_sessao_acesso (
    "id_sessao" UUID DEFAULT gen_random_uuid() NOT NULL,
    "matricula" VARCHAR(30) NOT NULL,
    "nome_completo" VARCHAR(150),
    "cargo" VARCHAR(100),
    "role" VARCHAR(50),
    "ip_address" VARCHAR(45),
    "user_agent" TEXT,
    "dispositivo" VARCHAR(50),
    "navegador" VARCHAR(50),
    "login_at" TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    "ultimo_ping_at" TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP NOT NULL,
    "logout_at" TIMESTAMPTZ,
    "duracao_segundos" INTEGER DEFAULT 0,
    "status" VARCHAR(30) DEFAULT 'ATIVA'::character varying,
    CONSTRAINT "pk_tb_sessao_acesso" PRIMARY KEY ("id_sessao")
);

CREATE INDEX IF NOT EXISTS idx_sessao_matricula ON tb_sessao_acesso USING btree (matricula);
CREATE INDEX IF NOT EXISTS idx_sessao_login_at ON tb_sessao_acesso USING btree (login_at DESC);
CREATE INDEX IF NOT EXISTS idx_sessao_status ON tb_sessao_acesso USING btree (status);
CREATE INDEX IF NOT EXISTS idx_sessao_ultimo_ping ON tb_sessao_acesso USING btree (ultimo_ping_at DESC);

-- ----------------------------------------------------------------------------
-- Tabela: tb_sync_status
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tb_sync_status (
    "id_sync" SERIAL NOT NULL,
    "tipo" VARCHAR(50) DEFAULT 'DATABRICKS'::character varying,
    "status" VARCHAR(30) DEFAULT 'idle'::character varying,
    "progresso" INTEGER DEFAULT 0,
    "etapa" TEXT,
    "tabela_atual" TEXT,
    "total_linhas" INTEGER DEFAULT 0,
    "erro" TEXT,
    "tempo_segundos" NUMERIC(8, 2) DEFAULT 0,
    "estimated_seconds_remaining" INTEGER DEFAULT 0,
    "detalhes" JSONB DEFAULT '{}'::jsonb,
    "updated_at" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT "pk_tb_sync_status" PRIMARY KEY ("id_sync")
);

-- ----------------------------------------------------------------------------
-- Tabela: chamados
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS chamados (
    "chamado" TEXT NOT NULL,
    "tipo_equipamento" TEXT,
    "projeto" TEXT,
    "ft" TIMESTAMP,
    "gp_desc" TEXT,
    "gp_segmento" TEXT,
    "tipo" TEXT,
    "texto_encerrado" TEXT,
    "ocorrencia_chamado" TEXT,
    "assistencia_centro_trabalho" TEXT,
    "assistencia_razao_social" TEXT,
    "tecnico_nome" TEXT,
    "descricao_material" TEXT,
    "sla_status" TEXT,
    "encerramento" TIMESTAMP,
    "encdesc" TEXT,
    "serie" TEXT,
    "material" TEXT,
    CONSTRAINT "pk_chamados" PRIMARY KEY ("chamado")
);

CREATE INDEX IF NOT EXISTS idx_chamados_ft ON chamados USING btree (ft);
CREATE INDEX IF NOT EXISTS idx_chamados_tecnico ON chamados USING btree (tecnico_nome);
CREATE INDEX IF NOT EXISTS idx_chamados_ct ON chamados USING btree (assistencia_centro_trabalho);

-- ----------------------------------------------------------------------------
-- Tabela: chamados_sla
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS chamados_sla (
    "chamado" VARCHAR(50) NOT NULL,
    "ct_codigo" VARCHAR(30),
    "atp_nome" VARCHAR(150),
    "abertura" TIMESTAMPTZ,
    "ft" TIMESTAMPTZ NOT NULL,
    "encerramento" TIMESTAMPTZ,
    "segmento" VARCHAR(50) NOT NULL,
    "tipo" VARCHAR(80) NOT NULL,
    "texto_abertura" TEXT,
    "texto_breve" TEXT,
    "encdesc" VARCHAR(100),
    "texto_encerrado" TEXT,
    "projeto" VARCHAR(50),
    "cliente_codigo" VARCHAR(50),
    "cliente_nome" VARCHAR(200),
    "cliente_uf" VARCHAR(5),
    "cliente_cidade" VARCHAR(120),
    "serie" VARCHAR(80),
    "sku" VARCHAR(80),
    "marca" VARCHAR(80),
    "equipamento" VARCHAR(80),
    "ocorrencia_chamado" VARCHAR(150),
    "classifica_chamado" VARCHAR(150),
    "tecnico_nome" VARCHAR(150),
    "sla_status" VARCHAR(20) NOT NULL,
    "fonte_carga" VARCHAR(30) DEFAULT 'DATABRICKS'::character varying,
    "created_at" TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT "pk_chamados_sla" PRIMARY KEY ("chamado")
);

CREATE INDEX IF NOT EXISTS idx_chamados_sla_ft ON chamados_sla USING btree (ft);
CREATE INDEX IF NOT EXISTS idx_chamados_sla_tecnico ON chamados_sla USING btree (tecnico_nome);
CREATE INDEX IF NOT EXISTS idx_chamados_sla_ct ON chamados_sla USING btree (ct_codigo);
CREATE INDEX IF NOT EXISTS idx_chamados_sla_status ON chamados_sla USING btree (sla_status);
CREATE INDEX IF NOT EXISTS idx_chamados_sla_segmento ON chamados_sla USING btree (segmento, tipo);
CREATE INDEX IF NOT EXISTS idx_chamados_sla_ocorrencia ON chamados_sla USING btree (ocorrencia_chamado);

-- ----------------------------------------------------------------------------
-- Tabela: encerrados_rrc
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS encerrados_rrc (
    "chamado" VARCHAR(50) NOT NULL,
    "abertura" TIMESTAMPTZ,
    "ft" TIMESTAMPTZ,
    "encerramento" TIMESTAMPTZ NOT NULL,
    "encerramento_desc" VARCHAR(100),
    "segmento" VARCHAR(50) NOT NULL,
    "tipo" VARCHAR(80) NOT NULL,
    "projeto" VARCHAR(50),
    "assistencia_codigo" VARCHAR(30),
    "assistencia_nome" VARCHAR(150),
    "assistencia_uf" VARCHAR(5),
    "assistencia_cidade" VARCHAR(120),
    "tecnico_nome" VARCHAR(150),
    "serie" VARCHAR(80),
    "sku" VARCHAR(80),
    "descricao_material" VARCHAR(200),
    "equipamento" VARCHAR(80),
    "ocorrencia_chamado" VARCHAR(150),
    "reincidente" VARCHAR(20),
    "atp_resumida" VARCHAR(50),
    "fonte_carga" VARCHAR(30) DEFAULT 'DATABRICKS'::character varying,
    "created_at" TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT "pk_encerrados_rrc" PRIMARY KEY ("chamado")
);

CREATE INDEX IF NOT EXISTS idx_encerrados_rrc_enc ON encerrados_rrc USING btree (encerramento);
CREATE INDEX IF NOT EXISTS idx_encerrados_rrc_ct ON encerrados_rrc USING btree (assistencia_codigo);
CREATE INDEX IF NOT EXISTS idx_encerrados_rrc_tecnico ON encerrados_rrc USING btree (tecnico_nome);
CREATE INDEX IF NOT EXISTS idx_encerrados_rrc_segmento ON encerrados_rrc USING btree (segmento, tipo);

-- ----------------------------------------------------------------------------
-- Tabela: pecas
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS pecas (
    "chamado" TEXT,
    "tipo_equipamento" TEXT,
    "ft" TIMESTAMP,
    "acao" TEXT,
    "cod_solic_desc" TEXT,
    "cod_aplic_desc" TEXT,
    "tecnico_nome" TEXT,
    "grupo_mercadoria" TEXT,
    "grupo_mercadoria_desc" TEXT,
    "ct_codigo" VARCHAR(30),
    "atp_nome" VARCHAR(150),
    "subgrupo" VARCHAR(80),
    "codigo_solicitado" VARCHAR(50),
    "codigo_solicitado_desc" VARCHAR(200),
    "codigo_aplicado" VARCHAR(50),
    "codigo_aplicado_desc" VARCHAR(200),
    "is_peca_critica" BOOLEAN DEFAULT false,
    "fonte_carga" VARCHAR(30) DEFAULT 'DATABRICKS'::character varying,
    "created_at" TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_pecas_chamado ON pecas USING btree (chamado);
CREATE INDEX IF NOT EXISTS idx_pecas_ft ON pecas USING btree (ft);
CREATE INDEX IF NOT EXISTS idx_pecas_tecnico ON pecas USING btree (tecnico_nome);
CREATE INDEX IF NOT EXISTS idx_pecas_critica ON pecas USING btree (is_peca_critica);
CREATE INDEX IF NOT EXISTS idx_pecas_ct ON pecas USING btree (ct_codigo);
CREATE INDEX IF NOT EXISTS idx_pecas_subgrupo ON pecas USING btree (subgrupo);

-- ----------------------------------------------------------------------------
-- Tabela: reincidencia
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS reincidencia (
    "id_reincidencia" SERIAL NOT NULL,
    "chamado_rrc" VARCHAR(50) NOT NULL,
    "chamado_anterior" VARCHAR(50) NOT NULL,
    "abertura_rrc" TIMESTAMPTZ,
    "ft_rrc" TIMESTAMPTZ,
    "encerramento_rrc" TIMESTAMPTZ NOT NULL,
    "abertura_anterior" TIMESTAMPTZ,
    "ft_anterior" TIMESTAMPTZ,
    "encerramento_anterior" TIMESTAMPTZ,
    "intervalo_dias" INTEGER,
    "tecnico_nome_anterior" VARCHAR(150),
    "tecnico_nome_rrc" VARCHAR(150),
    "ct_anterior" VARCHAR(30),
    "ct_rrc" VARCHAR(30),
    "projeto_anterior" VARCHAR(50),
    "defeito_anterior" VARCHAR(150),
    "defeito_rrc" VARCHAR(150),
    "aplicado_peca_anterior" VARCHAR(50),
    "aplicado_peca_rrc" VARCHAR(50),
    "texto_encerrado_anterior" TEXT,
    "texto_encerrado_rrc" TEXT,
    "mesmo_motivo" VARCHAR(20),
    "reincidencia_auditada" VARCHAR(20),
    "is_elegivel_regra_90d" BOOLEAN DEFAULT true,
    "fonte_carga" VARCHAR(30) DEFAULT 'DATABRICKS'::character varying,
    "created_at" TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT "pk_reincidencia" PRIMARY KEY ("id_reincidencia")
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_reincidencia_par ON reincidencia USING btree (chamado_rrc, chamado_anterior);
CREATE INDEX IF NOT EXISTS idx_reincidencia_rrc ON reincidencia USING btree (chamado_rrc);
CREATE INDEX IF NOT EXISTS idx_reincidencia_ant ON reincidencia USING btree (chamado_anterior);
CREATE INDEX IF NOT EXISTS idx_reincidencia_tec_ant ON reincidencia USING btree (tecnico_nome_anterior);
CREATE INDEX IF NOT EXISTS idx_reincidencia_ct_ant ON reincidencia USING btree (ct_anterior);
CREATE INDEX IF NOT EXISTS idx_reincidencia_enc_rrc ON reincidencia USING btree (encerramento_rrc);

-- ----------------------------------------------------------------------------
-- Tabela: reincidentes
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS reincidentes (
    "chamado_anterior" TEXT,
    "chamado_rrc" TEXT,
    "projeto_rrc" TEXT,
    "projeto_anterior" TEXT,
    "ft_rrc" TIMESTAMP,
    "ft_anterior" TIMESTAMP,
    "ct_rrc" TEXT,
    "ct_anterior" TEXT,
    "ocorrencia_chamado_anterior" TEXT,
    "tecnico_nome_rrc" TEXT,
    "tecnico_nome_anterior" TEXT,
    "aplicado_peca_anterior" TEXT,
    "defeito_anterior" TEXT,
    "texto_encerrado_anterior" TEXT,
    "defeito_rrc" VARCHAR(255),
    "texto_encerrado_rrc" TEXT,
    "texto_abertura_rrc" TEXT,
    "texto_abertura_anterior" TEXT,
    "ocorrencia_chamado_rrc" VARCHAR(255),
    "aplicado_peca_rrc" VARCHAR(255),
    "trocou_plm_anterior" VARCHAR(255),
    "trocou_plm_rrc" VARCHAR(255),
    "encerramento_anterior" TIMESTAMP,
    "encerramento_rrc" TIMESTAMP,
    "abertura_anterior" TIMESTAMP,
    "abertura_rrc" TIMESTAMP,
    "meses_rrc" BIGINT,
    "classificacao" VARCHAR(255),
    "material_descricao_rrc" VARCHAR(255),
    "serie" VARCHAR(255),
    "segmento_rrc" VARCHAR(255),
    "tipo_rrc" VARCHAR(150),
    "tipo_anterior" VARCHAR(150),
    "encdesc_rrc" VARCHAR(255),
    "encdesc_anterio" VARCHAR(255),
    "material_rrc" VARCHAR(150),
    "equipamento" VARCHAR(150),
    "barebone" VARCHAR(150),
    "marca" VARCHAR(150),
    "cliente_nome_rrc" VARCHAR(255),
    "cliente_uf_rrc" VARCHAR(10),
    "cliente_cidade_rrc" VARCHAR(150),
    "prioritario" VARCHAR(50)
);

CREATE INDEX IF NOT EXISTS idx_reincidentes_chamado_ant ON reincidentes USING btree (chamado_anterior);
CREATE INDEX IF NOT EXISTS idx_reincidentes_chamado_rrc ON reincidentes USING btree (chamado_rrc);
CREATE INDEX IF NOT EXISTS idx_reincidentes_tec_ant ON reincidentes USING btree (tecnico_nome_anterior);
CREATE INDEX IF NOT EXISTS idx_reincidentes_ct_ant ON reincidentes USING btree (ct_anterior);
CREATE INDEX IF NOT EXISTS idx_reincidentes_ct_rrc ON reincidentes USING btree (ct_rrc);
CREATE INDEX IF NOT EXISTS idx_reinc_tec_upper ON reincidentes USING btree (upper(TRIM(BOTH FROM tecnico_nome_anterior)));
CREATE INDEX IF NOT EXISTS idx_reinc_ft_rrc ON reincidentes USING btree (ft_rrc);
CREATE INDEX IF NOT EXISTS idx_reincidentes_ft_rrc ON reincidentes USING btree (ft_rrc);
CREATE INDEX IF NOT EXISTS idx_reincidentes_tecnico ON reincidentes USING btree (tecnico_nome_anterior);
CREATE INDEX IF NOT EXISTS idx_reincidentes_enc_rrc ON reincidentes USING btree (encerramento_rrc);
CREATE INDEX IF NOT EXISTS idx_reincidentes_ct_anterior ON reincidentes USING btree (ct_anterior);

-- ----------------------------------------------------------------------------
-- Tabela: tb_chamado
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tb_chamado (
    "chamado" BIGINT NOT NULL,
    "id_tecnico" INTEGER,
    "assistencia_centro_trabalho" VARCHAR(20),
    "ft" TIMESTAMP,
    "equipamento" VARCHAR(50),
    "projeto" VARCHAR(50),
    "sla_status" VARCHAR(20),
    "classifica_chamado" VARCHAR(100),
    "material_descricao" VARCHAR(255),
    "comercial" VARCHAR(255),
    "texto_encerrado" TEXT,
    "reincidente" VARCHAR(50),
    "assistencia_nome" VARCHAR(255),
    "tecnico_nome" VARCHAR(255),
    "is_urna" BOOLEAN DEFAULT false,
    CONSTRAINT "pk_tb_chamado" PRIMARY KEY ("chamado")
);

CREATE INDEX IF NOT EXISTS idx_chamado_ft ON tb_chamado USING btree (ft);
CREATE INDEX IF NOT EXISTS idx_chamado_ct_sla ON tb_chamado USING btree (assistencia_centro_trabalho, sla_status, ft);
CREATE INDEX IF NOT EXISTS idx_chamado_tecnico_ft ON tb_chamado USING btree (id_tecnico, ft);
CREATE INDEX IF NOT EXISTS idx_tb_chamado_is_urna ON tb_chamado USING btree (is_urna);

-- ----------------------------------------------------------------------------
-- Tabela: tb_consumo_peca
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tb_consumo_peca (
    "id_consumo" SERIAL NOT NULL,
    "chamado" BIGINT,
    "projeto" VARCHAR(255),
    "subgrupo" VARCHAR(255),
    "acao" VARCHAR(255),
    "ct" VARCHAR(255),
    "atp" VARCHAR(255),
    "ft" TIMESTAMP,
    "segmento" VARCHAR(255),
    "equipamento" VARCHAR(255),
    "sintoma" TEXT,
    "tecnico_nome" VARCHAR(255),
    "abertura" TIMESTAMP,
    "encerramento" TIMESTAMP,
    "tipo" VARCHAR(150),
    "texto_abertura" TEXT,
    "texto_breve" TEXT,
    "encdesc" VARCHAR(150),
    "texto_encerrado" TEXT,
    "cliente_codigo" VARCHAR(100),
    "cliente_nome" VARCHAR(255),
    "escritorio_vendas" VARCHAR(100),
    "cliente_uf" VARCHAR(10),
    "cliente_cidade" VARCHAR(150),
    "detentor_nome" VARCHAR(255),
    "detentor_cep" VARCHAR(50),
    "detentor_uf" VARCHAR(10),
    "detentor_cidade" VARCHAR(150),
    "detentor_bairro" VARCHAR(150),
    "detentor_logradouro" VARCHAR(255),
    "serie" VARCHAR(150),
    "sku" VARCHAR(100),
    "marca" VARCHAR(150),
    "barebone" VARCHAR(150),
    "utiliza_peca" VARCHAR(100),
    "utiliza_peca_eng" VARCHAR(100),
    "hass" VARCHAR(50),
    "ocorrencia_chamado" VARCHAR(255),
    "tempo_falha_meses" NUMERIC(10, 2),
    "grupo_economico" VARCHAR(150),
    "os_cliente" VARCHAR(100),
    "idade_parque" NUMERIC(10, 2),
    "idade_parque_falha" NUMERIC(10, 2),
    "sintoma_eng" TEXT,
    "divisao_eng" VARCHAR(150),
    "varejo" VARCHAR(50),
    "codigo_solicitado" VARCHAR(100),
    "codigo_solicitado_desc" TEXT,
    "codigo_aplicado" VARCHAR(100),
    "codigo_aplicado_desc" TEXT,
    "causa" VARCHAR(255),
    "serial_ant" VARCHAR(150),
    "serial_nov" VARCHAR(150),
    "data_inicio_garantia" TIMESTAMP,
    "data_ativacao" TIMESTAMP,
    "grupo_mercadoria" VARCHAR(100),
    "grupo_mercadoria_desc" VARCHAR(150),
    "tipo_posicionado" VARCHAR(100),
    "peca_control" VARCHAR(50),
    "status_chamado" VARCHAR(100),
    "created_at" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT "pk_tb_consumo_peca" PRIMARY KEY ("id_consumo")
);

CREATE INDEX IF NOT EXISTS idx_consumo_peca_tecnico ON tb_consumo_peca USING btree (tecnico_nome);
CREATE INDEX IF NOT EXISTS idx_consumo_peca_ft ON tb_consumo_peca USING btree (ft);
CREATE INDEX IF NOT EXISTS idx_consumo_peca_subgrupo ON tb_consumo_peca USING btree (subgrupo);
CREATE INDEX IF NOT EXISTS idx_consumo_peca_chamado ON tb_consumo_peca USING btree (chamado);

-- ----------------------------------------------------------------------------
-- Tabela: tb_encerrados_rrc
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tb_encerrados_rrc (
    "chamado" VARCHAR(255) NOT NULL,
    "abertura" TIMESTAMP,
    "serie" VARCHAR(255),
    "sku" VARCHAR(100),
    "descricao_material" VARCHAR(255),
    "equipamento" VARCHAR(150),
    "barebone" VARCHAR(150),
    "marca" VARCHAR(150),
    "segmento" VARCHAR(150),
    "tipo" VARCHAR(150),
    "projeto" VARCHAR(150),
    "assistencia_codigo" VARCHAR(100),
    "assistencia_nome" VARCHAR(255),
    "assistencia_tipo" VARCHAR(100),
    "assistencia_uf" VARCHAR(10),
    "assistencia_cidade" VARCHAR(150),
    "ft" TIMESTAMP,
    "encerramento" TIMESTAMP,
    "encerramento_desc" VARCHAR(255),
    "cliente_codigo" VARCHAR(100),
    "cliente_nome" VARCHAR(255),
    "cliente_uf" VARCHAR(10),
    "cliente_cidade" VARCHAR(150),
    "tecnico_nome" VARCHAR(255),
    "texto_abertura" TEXT,
    "texto_encerrado" TEXT,
    "ocorrencia_chamado" VARCHAR(255),
    "reincidente" VARCHAR(50),
    "prioritario" VARCHAR(50),
    "created_at" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT "pk_tb_encerrados_rrc" PRIMARY KEY ("chamado")
);

CREATE INDEX IF NOT EXISTS idx_enc_rrc_assistencia ON tb_encerrados_rrc USING btree (assistencia_codigo);
CREATE INDEX IF NOT EXISTS idx_enc_rrc_tecnico ON tb_encerrados_rrc USING btree (tecnico_nome);
CREATE INDEX IF NOT EXISTS idx_enc_rrc_datas ON tb_encerrados_rrc USING btree (encerramento, ft);

-- ----------------------------------------------------------------------------
-- Tabela: tb_apuracao_mensal
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tb_apuracao_mensal (
    "id_apuracao" SERIAL NOT NULL,
    "id_tecnico" INTEGER,
    "mes_ano" DATE NOT NULL,
    "atingimento_sla" NUMERIC(5, 4),
    "pontos_sla" NUMERIC(6, 2),
    "atingimento_reincidencia" NUMERIC(5, 4),
    "pontos_reincidencia" NUMERIC(6, 2),
    "atingimento_pecas" NUMERIC(5, 4),
    "pontos_pecas" NUMERIC(6, 2),
    "pontuacao_total" NUMERIC(6, 2),
    "status_elegibilidade" BOOLEAN DEFAULT true,
    "motivo_inelegibilidade" VARCHAR(200),
    "data_calculo" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    "total_chamados" INTEGER DEFAULT 0,
    "atingimento_perdidos" NUMERIC(19, 4),
    "pontos_perdidos" DOUBLE PRECISION,
    "atingimento_reincidencia_equipe" NUMERIC(10, 4),
    "pontos_reincidencia_equipe" DOUBLE PRECISION,
    "fonte_rrc_denominador" VARCHAR(50) DEFAULT 'DATABRICKS_CHAMADOS'::character varying,
    "fonte_reincidencia" VARCHAR(50) DEFAULT 'DATABRICKS_REINCIDENTES'::character varying,
    "fonte_pecas" VARCHAR(50) DEFAULT 'DATABRICKS_PECAS'::character varying,
    "data_sincronizacao" TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT "pk_tb_apuracao_mensal" PRIMARY KEY ("id_apuracao")
);

CREATE UNIQUE INDEX IF NOT EXISTS unique_tecnico_mes ON tb_apuracao_mensal USING btree (id_tecnico, mes_ano);


-- ============================================================================
-- VIEWS ANALÍTICAS CORE (DIGITAL TWIN)
-- ============================================================================

-- View: vw_indicadores_tecnico
CREATE OR REPLACE VIEW vw_indicadores_tecnico AS
SELECT t.id_tecnico,
    t.nome_completo AS tecnico_nome,
    t.matricula,
    s.nome_completo AS supervisor_nome,
    count(DISTINCT c.chamado) AS total_chamados,
    sum(
        CASE
            WHEN ((lower(c.sla_status) ~~ '%dentro%'::text) OR (lower(c.sla_status) = 'no prazo'::text)) THEN 1
            ELSE 0
        END) AS chamados_no_prazo,
    sum(
        CASE
            WHEN ((lower(c.sla_status) ~~ '%fora%'::text) OR (lower(c.sla_status) = 'fora do prazo'::text)) THEN 1
            ELSE 0
        END) AS chamados_fora_prazo,
    round((((sum(
        CASE
            WHEN ((lower(c.sla_status) ~~ '%dentro%'::text) OR (lower(c.sla_status) = 'no prazo'::text)) THEN 1
            ELSE 0
        END))::numeric / (NULLIF(count(DISTINCT c.chamado), 0))::numeric) * (100)::numeric), 2) AS percentual_sla,
    count(DISTINCT r.chamado_rrc) AS total_reincidencias,
    count(DISTINCT p.chamado) AS total_pecas_consumidas
   FROM ((((tb_tecnico t
     LEFT JOIN tb_supervisor s ON ((t.id_supervisor = s.id_supervisor)))
     LEFT JOIN chamados c ON ((upper(TRIM(BOTH FROM c.tecnico_nome)) ~~ (upper(TRIM(BOTH FROM t.nome_completo)) || '%'::text))))
     LEFT JOIN reincidentes r ON ((upper(TRIM(BOTH FROM r.tecnico_nome_rrc)) ~~ (upper(TRIM(BOTH FROM t.nome_completo)) || '%'::text))))
     LEFT JOIN pecas p ON ((upper(TRIM(BOTH FROM p.tecnico_nome)) ~~ (upper(TRIM(BOTH FROM t.nome_completo)) || '%'::text))))
  GROUP BY t.id_tecnico, t.nome_completo, t.matricula, s.nome_completo;

-- View: vw_apuracao_pontos
CREATE OR REPLACE VIEW vw_apuracao_pontos AS
SELECT id_tecnico,
    tecnico_nome,
    matricula,
    supervisor_nome,
    total_chamados,
    chamados_no_prazo,
    chamados_fora_prazo,
    percentual_sla,
    total_reincidencias,
    total_pecas_consumidas,
    round((COALESCE(percentual_sla, 0.00) * (10)::numeric), 2) AS pontos_calculados_sla
   FROM vw_indicadores_tecnico;

-- View: vw_chamados_por_tecnico
CREATE OR REPLACE VIEW vw_chamados_por_tecnico AS
SELECT t.nome_completo AS "Técnico",
    b.nome_atp AS "Base",
    count(c.chamado) AS "Total de Chamados",
    min(c.ft) AS "Primeiro Chamado",
    max(c.ft) AS "Último Chamado"
   FROM (((tb_tecnico t
     JOIN tb_chamado c ON ((t.id_tecnico = c.id_tecnico)))
     LEFT JOIN tb_tecnico_base tb ON ((t.id_tecnico = tb.id_tecnico)))
     LEFT JOIN tb_base_atp b ON (((tb.ct_codigo)::text = (b.ct_codigo)::text)))
  GROUP BY t.nome_completo, b.nome_atp;

-- View: vw_eficiencia_pecas
CREATE OR REPLACE VIEW vw_eficiencia_pecas AS
SELECT t.nome_completo AS "Técnico",
    c.chamado AS "OS",
    c.equipamento AS "Equipamento",
    p.subgrupo AS "Grupo da Peça",
    p.subgrupo AS "Peça Utilizada",
    1 AS "Qtd"
   FROM ((tb_tecnico t
     JOIN tb_chamado c ON ((t.id_tecnico = c.id_tecnico)))
     JOIN tb_consumo_peca p ON ((c.chamado = p.chamado)))
  WHERE ((p.subgrupo)::text = ANY ((ARRAY['HDD'::character varying, 'SSD'::character varying, 'PLM'::character varying, 'LCD'::character varying])::text[]));

-- View: vw_ranking_mensal
CREATE OR REPLACE VIEW vw_ranking_mensal AS
SELECT rank() OVER (ORDER BY a.pontuacao_total DESC) AS "Posição",
    t.nome_completo AS "Técnico",
    a.pontuacao_total AS "Nota Final",
    (a.atingimento_sla * (100)::numeric) AS "% SLA",
    a.pontos_sla AS "Pts SLA",
    a.status_elegibilidade AS "Elegível?",
    a.motivo_inelegibilidade AS "Motivo Inelegibilidade",
    a.mes_ano AS "Mês de Referência"
   FROM (tb_apuracao_mensal a
     JOIN tb_tecnico t ON ((a.id_tecnico = t.id_tecnico)));

-- View: vw_sla_por_tecnico
CREATE OR REPLACE VIEW vw_sla_por_tecnico AS
SELECT t.nome_completo AS "Técnico",
    count(c.chamado) AS "Total Atendidos",
    sum(
        CASE
            WHEN ((c.sla_status)::text = 'DENTRO'::text) THEN 1
            ELSE 0
        END) AS "Dentro do Prazo",
    sum(
        CASE
            WHEN ((c.sla_status)::text = 'FORA'::text) THEN 1
            ELSE 0
        END) AS "Fora do Prazo",
    round((((sum(
        CASE
            WHEN ((c.sla_status)::text = 'DENTRO'::text) THEN 1
            ELSE 0
        END))::numeric * 100.0) / (NULLIF(count(c.chamado), 0))::numeric), 2) AS "% SLA Atingido"
   FROM (tb_tecnico t
     JOIN tb_chamado c ON ((t.id_tecnico = c.id_tecnico)))
  GROUP BY t.nome_completo;
