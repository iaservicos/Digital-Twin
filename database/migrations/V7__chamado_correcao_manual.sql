-- V7__chamado_correcao_manual.sql
-- Persiste correcoes manuais feitas pela Moderacao em chamados sem tecnico / com dados faltantes,
-- protegendo contra sobrescrita nas rotinas diarias/semanais do DataIngest e mantendo trilha de auditoria.

CREATE TABLE IF NOT EXISTS public.tb_chamado_correcao_manual (
    chamado BIGINT PRIMARY KEY,
    id_tecnico INTEGER REFERENCES public.tb_colaborador(id_colaborador),
    tecnico_nome VARCHAR(255),
    assistencia_centro_trabalho VARCHAR(50),
    assistencia_nome VARCHAR(255),
    equipamento VARCHAR(100),
    projeto VARCHAR(100),
    sla_status VARCHAR(50),
    classifica_chamado VARCHAR(100),
    detentor_uf VARCHAR(20),
    detentor_cidade VARCHAR(150),
    texto_encerrado TEXT,
    desconsiderar_auditoria BOOLEAN NOT NULL DEFAULT FALSE,
    campos_alterados JSONB NOT NULL DEFAULT '{}'::jsonb,
    motivo_ajuste TEXT,
    ajustado_por_id INTEGER,
    ajustado_por_nome VARCHAR(255),
    ajustado_por_matricula VARCHAR(50),
    ajustado_em TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_chamado_correcao_manual_descons
    ON public.tb_chamado_correcao_manual (desconsiderar_auditoria);

CREATE TABLE IF NOT EXISTS public.tb_chamado_correcao_log (
    id SERIAL PRIMARY KEY,
    chamado BIGINT NOT NULL,
    acao VARCHAR(40) NOT NULL,
    dados_anteriores JSONB NOT NULL DEFAULT '{}'::jsonb,
    dados_novos JSONB NOT NULL DEFAULT '{}'::jsonb,
    motivo TEXT,
    usuario_id INTEGER,
    usuario_nome VARCHAR(255),
    usuario_matricula VARCHAR(50),
    criado_em TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_chamado_correcao_log_chamado
    ON public.tb_chamado_correcao_log (chamado, criado_em DESC);
