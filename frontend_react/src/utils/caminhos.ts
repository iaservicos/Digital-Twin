/**
 * O app é servido em um caminho de módulo (Vite `base`, hoje `/brilha-mais/`). Arquivos de `public/` e
 * redirecionamentos feitos fora do React Router precisam do prefixo; as rotas do React Router não, porque o
 * `BrowserRouter` usa `basename`.
 */
const BASE = import.meta.env.BASE_URL;

/** Caminho de um arquivo de `public/` (ex.: `asset('Logo/positivo_tecnologia.png')`). */
export const asset = (caminho: string): string => `${BASE}${caminho.replace(/^\//, '')}`;

/** Basename do roteador, sem a barra final (`/brilha-mais`). */
export const BASENAME = BASE.replace(/\/$/, '');

/** Caminho completo de uma rota da aplicação, para uso fora do React Router (ex.: `window.location`). */
export const rota = (caminho: string): string => `${BASENAME}/${caminho.replace(/^\//, '')}`;
