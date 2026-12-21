/**
 * Helpers de caminho para arquitetura multi-módulo do Digital Twin.
 * O Vite define `import.meta.env.BASE_URL` (atualmente `/brilha-mais/`).
 * Assets em `public/` e redirecionamentos fora do React Router usam este prefixo;
 * a API permanece em `/api/v1` na raiz do mesmo host.
 */
const BASE = import.meta.env.BASE_URL || '/';

/** Caminho público de arquivo em `public/` (ex.: `asset('Logo/positivo_tecnologia.png')`). */
export const asset = (caminho: string): string => `${BASE}${caminho.replace(/^\//, '')}`;

/** Basename do BrowserRouter sem barra final (ex.: `/brilha-mais`). */
export const BASENAME = BASE.replace(/\/$/, '');

/** Caminho completo de rota da aplicação para uso fora do React Router (ex.: `window.location.href`). */
export const rota = (caminho: string): string => `${BASENAME}/${caminho.replace(/^\//, '')}`;
