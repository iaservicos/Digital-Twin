-- V6__add_role_gerente.sql
-- Adiciona o perfil GERENTE ao enum_perfil_acesso (nivel_organizacional ja contem GERENTE desde a V1)

ALTER TYPE public.enum_perfil_acesso ADD VALUE IF NOT EXISTS 'GERENTE';
