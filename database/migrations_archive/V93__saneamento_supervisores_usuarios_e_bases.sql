-- ==============================================================================
-- Migration V93: Saneamento de Supervisores, Vínculos de Usuários e Bases ATP
-- ==============================================================================
-- Contexto e Objetivos:
-- 1. Na unificação Clean Enterprise (V91/V92), a tabela canônica tb_colaborador
--    centralizou os dados, e tb_supervisor/tb_tecnico foram transformadas em views.
-- 2. Entretanto, as views careciam de suporte completo para operações de escrita:
--    - tb_supervisor (por conter DISTINCT ON) bloqueava updates, impedindo troca de
--      senha e atualizações de perfil via aplicação.
--    - trg_tb_tecnico_instead_of não propagava senha_hash, is_primeiro_acesso e id_usuario.
-- 3. Supervisores ativos da operação (Adriano Pompeo id 3 e Nina Aguilar id 2) estavam
--    com status 'Inativo' em tb_colaborador.
-- 4. Joyce Gomes Rodrigues (id 11) estava vinculada ao id_usuario legada inativa (330)
--    em vez do seu usuário administrador ativo oficial (7).
-- 5. Os técnicos da Bahia estavam subordinados ao colaborador legado 692 (inativo)
--    em vez do gestor ativo de Maroe Kao da Silva (932), deixando Maroe com 0 técnicos.
-- 6. Bases próprias em tb_base_atp possuíam id_supervisor nulo (Porto Velho, Cabedelo,
--    Natal e filial SP N1).
-- 7. 32 colaboradores ativos com matrícula não possuíam conta em tb_usuario.
-- ==============================================================================

BEGIN;

-- 1. Limpeza de id_supervisor_legado remanescente em colaboradores de perfil técnico (role = 'PADRAO')
UPDATE tb_colaborador
SET id_supervisor_legado = NULL
WHERE role = 'PADRAO' AND id_supervisor_legado IS NOT NULL;

-- 2. Triggers INSTEAD OF para garantir escrita transparente e sincronização automática
-- 2.1 Trigger para tb_supervisor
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

-- 2.2 Trigger para tb_tecnico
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

-- 3. Saneamento dos Supervisores Operacionais Ativos
-- 3.1 Adriano Cherubini Pompeo (id_supervisor_legado = 3, id_colaborador = 674)
UPDATE tb_colaborador
SET status_colaborador = 'Ativo',
    ativo = true
WHERE id_colaborador = 674;

UPDATE tb_usuario
SET ativo = true,
    perfil_acesso = 'ADMINISTRADOR',
    nivel_organizacional = 'SUPERVISOR'
WHERE id_usuario = 226 OR UPPER(TRIM(matricula)) = '59814';

-- 3.2 Nina Carla Bitencourt Aguilar (id_supervisor_legado = 2, id_colaborador = 761)
UPDATE tb_colaborador
SET status_colaborador = 'Ativo',
    ativo = true
WHERE id_colaborador = 761;

UPDATE tb_usuario
SET ativo = true,
    perfil_acesso = 'ADMINISTRADOR',
    nivel_organizacional = 'SUPERVISOR'
WHERE id_usuario = 4 OR UPPER(TRIM(matricula)) = '75224';

-- 3.3 Joyce Gomes Rodrigues (id_supervisor_legado = 11, id_colaborador = 748)
UPDATE tb_colaborador
SET id_usuario = 7
WHERE id_colaborador = 748;

-- 4. Regularização da Equipe da Bahia para Maroe Kao Da Silva (id_colaborador = 932)
UPDATE tb_colaborador
SET id_gestor = 932
WHERE id_gestor = 692;

-- 5. Saneamento e Atribuição de Supervisores em Bases ATP (tb_base_atp)
UPDATE tb_base_atp
SET id_supervisor = 5
WHERE ct_codigo IN ('89000381', '89000601', '89001401');

UPDATE tb_base_atp
SET id_supervisor = 3,
    supervisor = 'ADRIANO / JOYCE'
WHERE ct_codigo = '23013';

UPDATE tb_base_atp
SET supervisor = 'ADRIANO / JOYCE'
WHERE ct_codigo = '2791040';

-- 6. Atribuição de Gestor para Técnicos com Base Reconhecida
UPDATE tb_colaborador
SET id_gestor = 931
WHERE id_colaborador IN (814, 861); -- Lucas Gaem (Supervisor 1)

UPDATE tb_colaborador
SET id_gestor = 730
WHERE id_colaborador = 867;         -- Deyvson (Supervisor 5)

-- 7. Criação e Sincronização de Contas em tb_usuario para Colaboradores Ativos
INSERT INTO tb_usuario (
    matricula, senha_hash, nome_completo, primeiro_nome, sobrenome, email,
    perfil_acesso, nivel_organizacional, ativo, is_primeiro_acesso
)
SELECT 
    TRIM(c.matricula),
    COALESCE(c.senha_hash, '$2b$10$UE2lBW/xzn9KyUU2Bsp1m.bFS53RiWeGboDRHvNbioYfMzC4KzcOG'),
    c.nome_completo, c.primeiro_nome, c.sobrenome, c.email,
    CASE 
        WHEN c.role = 'MODERADOR' THEN 'MODERADOR'::enum_perfil_acesso
        WHEN c.role = 'ADMINISTRADOR' THEN 'ADMINISTRADOR'::enum_perfil_acesso
        ELSE 'PADRAO'::enum_perfil_acesso
    END,
    CASE 
        WHEN c.role IN ('ADMINISTRADOR', 'SUPERVISOR') THEN 'SUPERVISOR'::enum_nivel_organizacional
        WHEN c.role = 'MODERADOR' THEN 'TI'::enum_nivel_organizacional
        ELSE 'TECNICO'::enum_nivel_organizacional
    END,
    true,
    COALESCE(c.is_primeiro_acesso, true)
FROM tb_colaborador c
WHERE c.ativo = true 
  AND c.matricula IS NOT NULL 
  AND TRIM(c.matricula) <> ''
  AND c.id_usuario IS NULL
ON CONFLICT (matricula) DO UPDATE SET
    ativo = EXCLUDED.ativo,
    perfil_acesso = EXCLUDED.perfil_acesso,
    nivel_organizacional = EXCLUDED.nivel_organizacional;

-- 8. Vincular id_usuario gerado de volta na tabela canônica tb_colaborador
UPDATE tb_colaborador c
SET id_usuario = u.id_usuario
FROM tb_usuario u
WHERE UPPER(TRIM(u.matricula)) = UPPER(TRIM(c.matricula))
  AND c.id_usuario IS NULL;

COMMIT;
