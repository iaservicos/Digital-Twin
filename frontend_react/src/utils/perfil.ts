/**
 * Regras de perfil da interface, alinhadas ao backend (`has_full_visibility` em backend/core/security.py).
 *
 * O GERENTE enxerga toda a operação, SOMENTE EM LEITURA: vê Supervisão e Ranking com escopo geral,
 * mas não tem acesso às telas de escrita (Configurações, gestão de colaboradores, campanhas, uploads).
 *
 * Estas funções só decidem o que a interface mostra. A autorização real é sempre do backend.
 */

export interface PerfilUsuario {
  role?: string | null;
  cargo?: string | null;
}

const papel = (usuario?: PerfilUsuario | null): string =>
  (usuario?.role || '').toUpperCase().replace(/^ROLE_/, '');

/** Palavra inteira no cargo: "Gerente Regional" conta; "Assistente Administrativo" não conta como administrador. */
const cargoTem = (usuario: PerfilUsuario | null | undefined, palavra: string): boolean =>
  new RegExp(`\\b${palavra}\\b`, 'i').test(usuario?.cargo || '');

/** Gerente: pelo `role` GERENTE ou pela palavra "Gerente" no cargo. */
export const ehGerente = (usuario?: PerfilUsuario | null): boolean =>
  papel(usuario) === 'GERENTE' || cargoTem(usuario, 'gerente');
