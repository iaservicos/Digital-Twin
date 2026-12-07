-- V3: Validação da Supervisão, Histórico de Férias e Memória Financeira no Extrato Mensal

ALTER TABLE public.tb_colaborador
    ADD COLUMN IF NOT EXISTS data_inicio_ferias DATE,
    ADD COLUMN IF NOT EXISTS data_fim_ferias DATE;

CREATE TABLE IF NOT EXISTS public.tb_colaborador_ferias (
    id_ferias SERIAL PRIMARY KEY,
    id_colaborador INTEGER NOT NULL REFERENCES public.tb_colaborador(id_colaborador) ON DELETE CASCADE,
    data_inicio DATE NOT NULL,
    data_fim DATE NOT NULL,
    observacao TEXT,
    criado_por VARCHAR(80),
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_tb_colaborador_ferias_colab_datas
    ON public.tb_colaborador_ferias (id_colaborador, data_inicio, data_fim)
    WHERE ativo = TRUE;

CREATE TABLE IF NOT EXISTS public.tb_validacao_supervisao (
    id_validacao SERIAL PRIMARY KEY,
    mes_ano DATE NOT NULL,
    id_tecnico INTEGER NOT NULL REFERENCES public.tb_colaborador(id_colaborador) ON DELETE CASCADE,
    parecer VARCHAR(60) NOT NULL DEFAULT 'OK_DE_ACORDO',
    pagavel BOOLEAN NOT NULL DEFAULT TRUE,
    ferias_inicio DATE,
    ferias_fim DATE,
    dias_trabalhados INTEGER,
    dias_totais_ciclo INTEGER,
    fator_proporcional NUMERIC(6,4),
    justificativa TEXT,
    observacao TEXT,
    validado_por_matricula VARCHAR(80),
    validado_por_nome VARCHAR(160),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_tb_validacao_supervisao_mes_tec UNIQUE (mes_ano, id_tecnico)
);

CREATE INDEX IF NOT EXISTS idx_tb_validacao_supervisao_mes
    ON public.tb_validacao_supervisao (mes_ano, id_tecnico);

ALTER TABLE public.tb_apuracao_mensal
    ADD COLUMN IF NOT EXISTS premio_integral NUMERIC(10,2),
    ADD COLUMN IF NOT EXISTS premio_calculado NUMERIC(10,2),
    ADD COLUMN IF NOT EXISTS fator_proporcional NUMERIC(6,4) DEFAULT 1.0,
    ADD COLUMN IF NOT EXISTS justificativa_premio TEXT;
