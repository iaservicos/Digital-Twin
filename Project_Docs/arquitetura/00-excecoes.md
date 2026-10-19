# 00 — Exceções Formais e Pendências de Conformidade

Registro das situações em que o projeto **ainda não segue o padrão** Positivo, com justificativa, mitigação, plano e prazo. Cada exceção deve ser **encerrada antes** do marco indicado. Versão 0.1 — 2026-10-15.

| ID | Exceção | Gatilho de encerramento |
|---|---|---|
| E01 | PostgreSQL no Supabase (fora do stack) | Antes da carga com dados reais e do deploy em PRD |
| E02 | Autenticação local, JWT HS384 e PyJWT | Antes do deploy em PRD (meta: QA com SSO) |
| E03 | ~~Imagens de contêiner fora do padrão UBI~~ — **encerrada** | Encerrada em 2026-10-16 |

## E01 — PostgreSQL no Supabase

| Campo | Conteúdo |
|---|---|
| Descrição | O banco do ambiente de desenvolvimento é um PostgreSQL hospedado no Supabase (fora do stack aprovado), com *pooler* na porta 6543 |
| Justificativa | Ambiente de **teste com dados fictícios**; não há carga real do Data Lake |
| Risco | Dados pessoais de colaboradores e informações de desempenho **não podem** ir para fora da Positivo. Hoje isso não ocorre, porque os dados são fictícios |
| Mitigação | Nenhum dado real é carregado enquanto a exceção existir; planilhas reais fora do repositório (`.gitignore`) |
| Plano de migração | Usar o PostgreSQL entregue pelo **Primeiro Deploy QA** (chaves `DB_*`); mapear a configuração; versionar o esquema base e rodar as migrações como Job ou `initContainer`; remover o *fallback* de porta e o código específico do Supabase |
| Prazo | Antes de qualquer carga real do Data Lake e do deploy em PRD *(data a definir com o responsável)* |
| Responsável | *a preencher* |

## E02 — Autenticação local, JWT HS384 e PyJWT

| Campo | Conteúdo |
|---|---|
| Descrição | Login por matrícula e senha com JWT **HS384** (simétrico) emitido pela API com PyJWT; bcrypt com custo 10; conta administrativa e senha padrão por variável de ambiente |
| Justificativa | Herança do backend anterior; permite testar o programa em ambiente fechado com dados fictícios |
| Risco | Contraria três regras do padrão: SSO Microsoft obrigatório desde o início, JWT RS256 (HS256 rejeitado) e bcrypt custo ≥ 12. É um alerta automático da SI |
| Mitigação | Uso restrito a QA com dados fictícios e acesso interno; **toda rota autenticada e autorizada** (ver [07](07-seguranca.md), item 7.8); limitação de tentativas de login |
| Plano de migração | App Registration SPA no Entra ID (chamado no Cervello); MSAL.js com PKCE; App Roles atribuídas a grupos do AD; API valida o token (RS256 via JWKS); remover `JWT_SECRET`, `ADMIN_*` e `DEFAULT_USER_PASSWORD`; trocar PyJWT por `python-jose` ou validar via biblioteca compatível com JWKS |
| Prazo | SSO ativo em QA antes do deploy em PRD |
| Responsável | *a preencher* |

## E03 — Imagens de contêiner fora do padrão UBI (ENCERRADA em 2026-10-16)

Backend em `ubi9/python-312` e frontend em `ubi9/nodejs-20` (build) e `ubi9/nginx-124` (execução), todos UID 1001 na porta 8080. Builds confirmados localmente, com a suíte de testes executada dentro da imagem do backend e o frontend servindo a aplicação com os cabeçalhos de segurança.

## Itens sem exceção, tratados como correção obrigatória

Não são exceções, porque não há justificativa que os sustente. Devem ser corrigidos antes da submissão: rotacionar a chave de serviço do histórico do git, corrigir o Secret e o pipeline de deploy ([06](06-infraestrutura-implantacao.md), seção 6.4.1), definir o escopo de gerentes, tornar o limitador de login independente de memória do processo e fechar os demais pontos de [07](07-seguranca.md), seção 7.8. Já resolvidos: autenticação das rotas, esquema base sem tabelas fora do escopo, contêineres não-root, CSP restrita e executor de migrações com *lock*.

## Pendências a confirmar com terceiros (não assumidas)

| Pendência | Com quem |
|---|---|
| Como o app se autentica no Data Lake de forma programática | Governança de Dados e SI |
| Nível de acesso ao Data Lake (completa, mascarada ou filtrada) | Governança de Dados |
| Política de retenção e expurgo | Governança de Dados, SI e dono do produto |
| Tipo de acesso: interno, internet ou ambos | Dono do produto e SI |
| Garantias de backup e DR do servidor PostgreSQL | DBA |
| Tratamento de gerentes por perfil ou por cargo | Dono do produto |
