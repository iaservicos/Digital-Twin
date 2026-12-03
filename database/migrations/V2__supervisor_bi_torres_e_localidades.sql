-- ============================================================================
-- V2: Suporte ao Dashboard Operacional do Supervisor (SUP-01)
--   1. Relacionamento N:N tb_supervisor_base (suporte a Torres / Bases Compartilhadas + Base de Teste)
--   2. Tabelas auxiliares oficiais Rone: tb_bairros_sp e tb_cidade_classificacao
--   3. Colunas detentor_cidade, detentor_uf, detentor_bairro em chamados e tb_chamado
-- Idempotente: pode ser re-executada com segurança.
-- ============================================================================

-- 1. Tabela N:N Supervisor x Base ATP (suporte a Torres em bases compartilhadas)
CREATE TABLE IF NOT EXISTS public.tb_supervisor_base (
    id_supervisor_base SERIAL PRIMARY KEY,
    id_supervisor INTEGER NOT NULL,
    ct_codigo VARCHAR(50) NOT NULL,
    nome_exibicao VARCHAR(255),
    torre_label VARCHAR(120),
    tipo_atp VARCHAR(50),
    is_teste BOOLEAN NOT NULL DEFAULT FALSE,
    principal BOOLEAN NOT NULL DEFAULT FALSE,
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    CONSTRAINT uq_tb_supervisor_base UNIQUE (id_supervisor, ct_codigo)
);

CREATE INDEX IF NOT EXISTS idx_sup_base_sup_ativo ON public.tb_supervisor_base (id_supervisor, ativo);
CREATE INDEX IF NOT EXISTS idx_sup_base_ct_ativo ON public.tb_supervisor_base (ct_codigo, ativo);

-- Backfill 1A: Bases diretamente atribuídas em tb_base_atp
INSERT INTO public.tb_supervisor_base (id_supervisor, ct_codigo, nome_exibicao, torre_label, tipo_atp, is_teste, principal, ativo)
SELECT
    b.id_supervisor,
    b.ct_codigo,
    b.nome_atp,
    CASE
        WHEN b.ct_codigo = '2791040' THEN 'Torre ' || SPLIT_PART(TRIM(COALESCE(s.nome_completo, 'SP')), ' ', 1)
        ELSE NULL
    END AS torre_label,
    b.tipo_atp,
    FALSE,
    TRUE,
    COALESCE(b.ativa, TRUE)
FROM public.tb_base_atp b
JOIN public.tb_supervisor s ON s.id_supervisor = b.id_supervisor
WHERE b.id_supervisor IS NOT NULL
  AND COALESCE(b.ativa, TRUE) = TRUE
ON CONFLICT (id_supervisor, ct_codigo) DO UPDATE SET
    nome_exibicao = COALESCE(EXCLUDED.nome_exibicao, public.tb_supervisor_base.nome_exibicao),
    tipo_atp = COALESCE(EXCLUDED.tipo_atp, public.tb_supervisor_base.tipo_atp),
    ativo = TRUE,
    updated_at = NOW();

-- Backfill 1B: Bases compartilhadas por município em tb_base_atp_municipios (ex: 2791040 FILIAL SP - Adriano & Joyce)
INSERT INTO public.tb_supervisor_base (id_supervisor, ct_codigo, nome_exibicao, torre_label, tipo_atp, is_teste, principal, ativo)
SELECT DISTINCT
    m.id_supervisor,
    m.ct_codigo,
    COALESCE(b.nome_atp, m.nome_atp),
    CASE
        WHEN m.id_supervisor = 3 THEN 'Torre Adriano (Capital / RM / Litoral)'
        WHEN m.id_supervisor = 11 THEN 'Torre Joyce (Interior SP)'
        ELSE 'Torre ' || INITCAP(TRIM(COALESCE(m.supervisor, '')))
    END AS torre_label,
    COALESCE(m.tipo_atp, b.tipo_atp, 'FILIAL SP'),
    FALSE,
    FALSE,
    TRUE
FROM public.tb_base_atp_municipios m
JOIN public.tb_supervisor s ON s.id_supervisor = m.id_supervisor
LEFT JOIN public.tb_base_atp b ON b.ct_codigo = m.ct_codigo
WHERE m.id_supervisor IS NOT NULL
  AND COALESCE(m.ativa, TRUE) = TRUE
ON CONFLICT (id_supervisor, ct_codigo) DO UPDATE SET
    torre_label = COALESCE(EXCLUDED.torre_label, public.tb_supervisor_base.torre_label),
    tipo_atp = COALESCE(EXCLUDED.tipo_atp, public.tb_supervisor_base.tipo_atp),
    ativo = TRUE,
    updated_at = NOW();

-- Backfill 1C: Bases inferidas pelos técnicos ativos/emprestados subordinados a cada supervisor
INSERT INTO public.tb_supervisor_base (id_supervisor, ct_codigo, nome_exibicao, tipo_atp, is_teste, principal, ativo)
SELECT DISTINCT
    t.id_supervisor,
    b.ct_codigo,
    b.nome_atp,
    b.tipo_atp,
    FALSE,
    FALSE,
    TRUE
FROM public.tb_tecnico t
JOIN public.tb_supervisor s ON s.id_supervisor = t.id_supervisor
JOIN public.tb_base_atp b ON b.ct_codigo = t.codigo_base_atp
WHERE t.id_supervisor IS NOT NULL
  AND t.ativo = TRUE
  AND t.status_colaborador IN ('Ativo', 'Emprestado')
  AND COALESCE(b.ativa, TRUE) = TRUE
ON CONFLICT (id_supervisor, ct_codigo) DO NOTHING;

-- Base fictícia isolada exclusivamente para usuário de testes (72916-SUP, id_supervisor = 17)
INSERT INTO public.tb_supervisor_base (id_supervisor, ct_codigo, nome_exibicao, torre_label, tipo_atp, is_teste, principal, ativo)
SELECT
    s.id_supervisor,
    'TESTE-SUP17',
    'Base Fictícia Homologação (Testes)',
    'Torre Simulada (QA)',
    'TESTE',
    TRUE,
    TRUE,
    TRUE
FROM public.tb_supervisor s
WHERE s.id_supervisor = 17
  AND UPPER(TRIM(s.matricula)) = '72916-SUP'
ON CONFLICT (id_supervisor, ct_codigo) DO UPDATE SET
    nome_exibicao = EXCLUDED.nome_exibicao,
    torre_label = EXCLUDED.torre_label,
    tipo_atp = EXCLUDED.tipo_atp,
    is_teste = TRUE,
    ativo = TRUE,
    updated_at = NOW();

-- 2. Tabela oficial de Bairros SP (regra Rone / FILIAL SP - Capital)
CREATE TABLE IF NOT EXISTS public.tb_bairros_sp (
    id_bairro_sp SERIAL PRIMARY KEY,
    bairro_norm VARCHAR(255) NOT NULL UNIQUE,
    bairro_original VARCHAR(255) NOT NULL,
    lider VARCHAR(120) NOT NULL DEFAULT 'ADRIANO',
    id_supervisor INTEGER,
    regiao VARCHAR(100)
);

CREATE INDEX IF NOT EXISTS idx_bairros_sp_sup ON public.tb_bairros_sp (id_supervisor);

-- 3. Tabela oficial de Classificação de Cidades (Capital / Região Metropolitana / Interior)
CREATE TABLE IF NOT EXISTS public.tb_cidade_classificacao (
    id_cidade_class SERIAL PRIMARY KEY,
    cidade_norm VARCHAR(255) NOT NULL UNIQUE,
    uf VARCHAR(10),
    classificacao VARCHAR(50) NOT NULL DEFAULT 'Interior'
);

-- 4. Colunas detentor_cidade, detentor_uf, detentor_bairro em public.chamados e public.tb_chamado
ALTER TABLE public.chamados
    ADD COLUMN IF NOT EXISTS detentor_cidade TEXT,
    ADD COLUMN IF NOT EXISTS detentor_uf TEXT,
    ADD COLUMN IF NOT EXISTS detentor_bairro TEXT;

CREATE INDEX IF NOT EXISTS idx_chamados_ct_ft_det_cidade
    ON public.chamados (assistencia_centro_trabalho, ft, detentor_cidade);

ALTER TABLE public.tb_chamado
    ADD COLUMN IF NOT EXISTS detentor_cidade VARCHAR(255),
    ADD COLUMN IF NOT EXISTS detentor_uf VARCHAR(20),
    ADD COLUMN IF NOT EXISTS detentor_bairro VARCHAR(255);

CREATE INDEX IF NOT EXISTS idx_tb_chamado_ct_ft_det_cidade
    ON public.tb_chamado (assistencia_centro_trabalho, ft, detentor_cidade);
