-- V5__atp_89009780_e_split_multi_uf.sql
-- Etapa 1 do ajuste de Bases ATP multi-UF (Opção A: CT real do Databricks sem CT sintético 89009781):
-- 1) Cadastra CT real 89009780 (ELETROTEC / PE) e vincula ao supervisor Deyvson (id_supervisor = 5)
-- 2) Preenche metadados faltantes de 89000651 (AP) e 89001911 (AC)
-- 3) Ativa colaborador 917 (Raphael Albrechete Siqueira) que possui chamados ativos no período

DO $$
DECLARE
    v_sup_nome TEXT;
BEGIN
    SELECT nome_completo INTO v_sup_nome
    FROM public.tb_supervisor
    WHERE id_supervisor = 5
    LIMIT 1;

    v_sup_nome := COALESCE(NULLIF(TRIM(v_sup_nome), ''), 'DEYVSON LEOPOLDINO DA SILVA');

    INSERT INTO public.tb_base_atp
        (ct_codigo, nome_atp, cidade, uf, regiao, atp_resumidas, cc_ct_cidade, tipo_atp, id_supervisor, supervisor, ativa, status_base)
    VALUES
        ('89009780', 'POSITIVO PE (ELETROTEC)', 'RECIFE', 'PE', 'NORDESTE', 'PE', '89009780RECIFE', 'PRÓPRIA SEM SP', 5, v_sup_nome, TRUE, 'OPERACIONAL')
    ON CONFLICT (ct_codigo) DO UPDATE
    SET uf = 'PE',
        regiao = 'NORDESTE',
        atp_resumidas = 'PE',
        cc_ct_cidade = COALESCE(NULLIF(TRIM(public.tb_base_atp.cc_ct_cidade), ''), '89009780RECIFE'),
        tipo_atp = 'PRÓPRIA SEM SP',
        id_supervisor = 5,
        supervisor = v_sup_nome,
        ativa = TRUE,
        status_base = 'OPERACIONAL';

    INSERT INTO public.tb_supervisor_base
        (id_supervisor, ct_codigo, nome_exibicao, tipo_atp, is_teste, ativo)
    VALUES
        (5, '89009780', 'POSITIVO PE (ELETROTEC)', 'PRÓPRIA SEM SP', FALSE, TRUE)
    ON CONFLICT (id_supervisor, ct_codigo) DO UPDATE
    SET ativo = TRUE,
        is_teste = FALSE,
        tipo_atp = 'PRÓPRIA SEM SP';
END $$;

UPDATE public.tb_base_atp
SET atp_resumidas = 'AP',
    cc_ct_cidade = '89000651MACAPA'
WHERE ct_codigo = '89000651';

UPDATE public.tb_base_atp
SET atp_resumidas = 'AC',
    cc_ct_cidade = '89001911RIOBRANCO'
WHERE ct_codigo = '89001911';

UPDATE public.tb_colaborador
SET status_colaborador = 'Ativo',
    ativo = TRUE
WHERE id_colaborador = 917;
