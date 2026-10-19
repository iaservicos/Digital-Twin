-- V89: perfil GERENTE (visão de toda a operação, somente leitura).
--
-- tb_tecnico.role e tb_supervisor.role são VARCHAR e já aceitam 'GERENTE'. Só o enum de
-- tb_usuario.perfil_acesso precisava do valor: sem ele, cadastrar um colaborador com perfil GERENTE
-- falhava ao sincronizar com tb_usuario. Requer PostgreSQL 12 ou superior (ADD VALUE em transação).
ALTER TYPE enum_perfil_acesso ADD VALUE IF NOT EXISTS 'GERENTE';
