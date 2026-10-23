-- ==============================================================================
-- Migration V92: Ajuste de Supervisores e Remoção de Duplicidades em Técnicos
-- ==============================================================================
-- Contexto:
-- 1. Na unificação Clean Enterprise (V91), 4 registros geraram colisão de IDs na view
--    tb_supervisor (Cherubini/Thiago id 3, Maroe 4, Alberto/Deyvson 5, Alessandro/Marcio 6).
-- 2. As consultas em /tecnicos e /supervisores realizavam LEFT JOIN com tb_supervisor
--    gerando produto cartesiano (825 registros ao invés de 656 técnicos).
-- 3. Alberto Rodrigo Menezes de Brito (id_colaborador 822) é Técnico de Informática (PADRAO)
--    e estava indevidamente como ADMINISTRADOR com id_supervisor_legado = 5 (seu gestor).
-- 4. Thiago Cardoso da Silva (id_colaborador 731) tinha id_supervisor_legado = 3
--    quando seu ID oficial de supervisor era 10 (matricula 74260-SUP).
-- 5. Maroe Kao da Silva tinha dois registros (692 inativo e 932 ativo). O ativo permanece como supervisor 4.
-- 6. Técnicos operacionais (role = 'PADRAO') não devem ter id_supervisor_legado populado,
--    pois sua subordinação hierárquica já reside em id_gestor.
-- ==============================================================================

-- 1. Sanitizar dados em tb_colaborador
-- 1.1 Ajustar perfil e supervisor legado de Alberto Rodrigo (Técnico de Informática)
UPDATE tb_colaborador
SET role = 'PADRAO',
    id_supervisor_legado = NULL
WHERE id_colaborador = 822;

-- 1.2 Ajustar id_supervisor_legado oficial de Thiago Cardoso (Supervisor 10)
UPDATE tb_colaborador
SET id_supervisor_legado = 10
WHERE id_colaborador = 731;

-- 1.3 Ajustar registro inativo legado de Maroe Kao da Silva (692)
UPDATE tb_colaborador
SET role = 'PADRAO',
    id_supervisor_legado = NULL
WHERE id_colaborador = 692;

-- 1.4 Limpar id_supervisor_legado dos colaboradores operacionais (role = 'PADRAO')
UPDATE tb_colaborador
SET id_supervisor_legado = NULL
WHERE role = 'PADRAO' AND id_supervisor_legado IS NOT NULL;

-- 2. Recriar View tb_supervisor garantindo unicidade estrita (1 linha por id_supervisor)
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

-- 3. Recriar View tb_tecnico assegurando resolução limpa de id_supervisor via gestor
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
