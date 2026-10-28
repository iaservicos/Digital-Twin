-- =========================================================================
-- FLYWAY V89: REGULARIZAÇÃO DE VISIBILIDADE DE TÉCNICOS E DEFAULT FL_VALIDADO
-- =========================================================================

-- 1. Alterar o valor padrão para que novos técnicos já nasçam validados
ALTER TABLE public.tb_tecnico 
ALTER COLUMN fl_validado SET DEFAULT true;

-- 2. Regularizar todos os técnicos ativos atuais no banco
UPDATE public.tb_tecnico 
SET fl_validado = true 
WHERE ativo = true AND (fl_validado IS FALSE OR fl_validado IS NULL);
