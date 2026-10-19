# 07 — Segurança

Modelo de segurança em camadas conforme o padrão Positivo (`seguranca-positivo`). Cada tema traz o **alvo** e o **estado atual**, verificado no código em 2026-10-15. As lacunas abertas estão em 7.8 e precisam estar fechadas **antes da submissão**.

## 7.1 Princípios

1. Segredos fora do repositório (`APP_SECRETS`); nunca `.env` versionado.
2. Autenticação pelo padrão corporativo (SSO Microsoft); sem autenticação local própria.
3. Autorização em **toda** rota, por perfil e por escopo.
4. Criptografia em trânsito e em repouso.
5. OWASP Top 10 mitigado e documentado.
6. Publicação interna por padrão; externa só com WAF.
7. Mínimo de dados pessoais, com retenção definida (LGPD).

## 7.2 Autenticação e autorização

**Alvo:**

| Tema | Decisão |
|---|---|
| Provedor de identidade | **Microsoft Entra ID (Azure AD)**, com SSO. Restrição ao tenant da Positivo |
| Fluxo | SPA com **MSAL.js**, *Authorization Code* + **PKCE**; **sem client secret** no navegador |
| App Registration | Plataforma **Single-page application** (não "Web"); *Redirect URIs* sem barra final, um por ambiente (`https://qa-<host>` e `https://<host>`); pedida por chamado no Cervello (SSO – Azure Active Directory), com o texto explícito de que é SPA |
| Perfis | **App Roles** (`MODERADOR`, `SUPERVISOR`, `PADRAO`) atribuídas a grupos do AD; a API autoriza pelo claim `roles`, **sem** *groups claim* |
| Validação na API | Validar o token do Entra ID (assinatura RS256 via JWKS, emissor, audiência e expiração) |
| Escopo de dados | Supervisor limitado às suas bases ATP; técnico vê os próprios dados; moderador vê tudo |
| Senhas locais | Eliminadas. Se algum login local subsistir na transição: bcrypt custo ≥ 12 e mensagem única de erro |
| Conta administrativa e senha padrão por variável | Eliminadas com o SSO (`ADMIN_*` e `DEFAULT_USER_PASSWORD`) |

**Estado atual:** login local por **matrícula e senha**, JWT **HS384** (simétrico, via PyJWT), hash bcrypt com **custo 10**, senha padrão de primeiro acesso vinda de variável de ambiente. Já existe limitador de tentativas de login (chaves por matrícula e por IP, **em memória**) e a autorização por escopo no painel (técnico só o próprio; supervisor só a sua equipe; moderador e coordenador, tudo). A migração para SSO é a exceção [E02](00-excecoes.md), com prazo antes da produção.

## 7.3 Matriz de acesso

O **moderador** é o perfil de manutenção e supervisão do sistema: gere usuários e campanhas, não atende chamados, não é supervisor nem gerente e **não conta como participante** das campanhas. Regra definida pelo dono do produto para o **gerente**: vê toda a operação, somente em leitura. Implementada em `has_full_visibility` (`core/security.py`) e na interface (`utils/perfil.ts`), e coberta por testes, inclusive de ponta a ponta com banco real.

| Recurso | Técnico | Supervisor | Gerente | Moderador |
|---|---|---|---|---|
| Ranking | Só a própria linha | Lista completa | Lista completa | Lista completa |
| Painel e chamados de um técnico | Só os próprios | Técnicos da sua equipe | **Toda a operação (leitura)** | Todos |
| Listas de técnicos e de bases | Só o próprio cadastro | Só a sua equipe | **Toda a operação (leitura)** | Todos |
| Lista de supervisores | — | Sim, sem CPF | Sim, sem CPF | Sim, com CPF |
| CPF de técnicos | Só o próprio | Da sua equipe | **Não** | Sim |
| Cadastro de técnicos (criar e alterar) | — | Só a sua equipe | **— (somente leitura)** | Todos |
| Excluir técnico e redefinir senha | — | — | — | Sim |
| Campanhas e regras (leitura) | Leitura | Leitura | Leitura | Leitura |
| Campanhas e regras (escrita) | — | — | — | Sim |
| Sincronização, recálculo e upload | — | — | — | Sim (e chave de serviço para rotinas agendadas) |
| Auditoria de sessões e diagnóstico | — | — | — | Sim |
| Foto de perfil | Só a própria | Só a própria | Só a própria | Qualquer uma |
| Telas | Dashboard e Perfil | Dashboard, Supervisão, Ranking, Configurações | Dashboard, **Supervisão e Ranking**, Perfil (sem Configurações) | Todas |

O **coordenador** e o **administrador** têm a mesma visão total de leitura do gerente. Na interface, o painel de Supervisão do gerente usa o escopo geral (seletor de supervisor, "Operação Geral"), mas não exibe os controles exclusivos da moderação (alerta e modal de chamados sem técnico).

## 7.4 Segurança em camadas

| Camada | Medida alvo | Estado atual |
|---|---|---|
| **Aplicação** | Validação Pydantic; consultas parametrizadas; autorização por rota; mensagens de erro sem vazamento | Consultas parametrizadas (`%s`); validação parcial; autorização incompleta (7.8) |
| **API** | Rate limiting (Kong ou ingress), validação de esquema, CORS restrito às origens do ambiente | CORS só `localhost`; limitador só no login |
| **Dados** | TLS em trânsito; criptografia em repouso no servidor do DBA; backups protegidos | A confirmar com a DBA; banco de teste fora da Positivo (Supabase) |
| **Infraestrutura** | NetworkPolicy *default-deny*; contêiner não-root; imagens varridas (`trivy`); segredos em `APP_SECRETS` | Backend e frontend não-root em UBI; NetworkPolicy pronta, aplicada só quando ligada (6.4.1) |
| **Borda** | Interno por padrão. Se houver acesso pela internet: Cloudflare WAF (SSL *Full strict*, regras OWASP, 100 req/min nos endpoints de autenticação) e Kong | Decisão de acesso pendente ([06](06-infraestrutura-implantacao.md)) |

## 7.5 OWASP Top 10

| Risco | Mitigação alvo | Estado |
|---|---|---|
| A01 Controle de acesso quebrado | Autorização por perfil e escopo em todas as rotas | Parcial: 45 de 51 rotas autenticadas; escopo validado no painel e no perfil; pendências em 7.8 |
| A02 Falhas criptográficas | RS256, bcrypt ≥ 12, TLS | Aberto (HS384, custo 10) |
| A03 Injeção | Consultas parametrizadas | Atende; automatizar verificação (SAST) |
| A04 Design inseguro | Revisão de arquitetura pela esteira | Em andamento |
| A05 Configuração insegura | Sem valores de infraestrutura em código; CORS restrito; sem rotas duplicadas | Aberto |
| A06 Componentes vulneráveis | `trivy` e *license-scan* no CI; versões fixas | Aberto |
| A07 Falhas de autenticação | SSO, MFA corporativo, limitação de tentativas | Parcial: limitação de tentativas em memória; sem SSO nem MFA |
| A08 Integridade de dados | Validação de upload (tipo, tamanho, conteúdo); assinatura em webhooks (não há) | Validação de upload a verificar |
| A09 Falhas de log e monitoramento | OpenTelemetry com `trace_id`; auditoria de acessos | Aberto ([08](08-observabilidade.md)) |
| A10 SSRF | Sem chamadas a URLs informadas pelo usuário | Não aplicável hoje; manter |

## 7.6 Dados pessoais e LGPD

- **Clientes e detentores são sempre pessoas jurídicas;** CPF/CNPJ, e-mail e telefone de clientes não são gravados. Os dados pessoais do app são de **colaboradores**: matrícula, nome, e-mail, hash de senha, **CPF dos técnicos**, foto de perfil (em `tb_foto_perfil`), e dados de sessão (dispositivo, navegador e IP). Inventário completo em [adequacao-app.md](../adequacao-app.md) (seção 7).
- **Pode haver dado pessoal incidental** em campos de texto livre dos chamados (nome de contato digitado pelo técnico).
- **Classificação da informação:** confidencial.
- **Medidas alvo:** acesso por perfil e escopo; CPF mantido somente se for necessário e, nesse caso, protegido; **política de retenção e purga** por tipo de dado (a definir com o dono do produto e a SI); atendimento a direito de acesso e exclusão; **solicitar ao Data Lake a versão mascarada ou filtrada** dos campos de cliente que o app não usa.
- **Retenção de logs de auditoria:** política a definir com a SI (o padrão de 5 anos é exigido para decisões de IA, que não se aplicam aqui).

## 7.7 Segredos

- Valores só em `APP_SECRETS`, preenchidos pela Infra a partir de chamado, **sem valores no texto do chamado**.
- O `.env` local está fora do git (`.gitignore`). O arquivo local `docs/variaveis_ambiente_deploy.md` contém segredos em texto plano: está ignorado e nunca foi commitado, mas deve ser apagado e os valores **rotacionados se forem reais**.
- A chave de serviço que esteve em texto plano em commits antigos deve ser **rotacionada** (o histórico do git não é reescrito).
- Rotação de credenciais de longa duração a cada 90 dias.

## 7.8 Lacunas (verificadas em 2026-10-16, 6ª rodada)

Verificadas por varredura do código, do OpenAPI gerado ([04a](04a-catalogo-endpoints.md)), por testes e por um teste ponta a ponta com PostgreSQL real. **Resolvidas** desde a primeira verificação: autenticação em 45 de 51 operações (públicas: login, `health`, `health/live`, `health/ready`, `version` e `session/end`); autorização por escopo no painel e no perfil; **escrita de cadastros só para moderador e supervisor identificado**; **regra do gerente**; **`GET /supervisores` restrito à gestão e sem CPF para quem não é moderador**; **CPF de técnicos oculto para gerente, coordenador e administrador**; **perfil `GERENTE` aceito pelo banco (`V89`) e incluído na interface**; Secret, CSP, esquema base, UBI; e o limitador de login, que agora tem memória limitada e atraso progressivo por matrícula, sem travar contas de terceiros.

| # | Lacuna | Gravidade |
|---|---|---|
| 1 | **Chave de serviço que esteve em texto plano em commits antigos** | 🚨 **Rotacionar** (o histórico do git não é reescrito) |
| 2 | **Falha crítica já corrigida: `POST /tecnicos` sem verificação de perfil** (qualquer autenticado criava contas e podia sobrescrever senhas). Verificado de ponta a ponta com banco real: um técnico comum que tenta recadastrar a matrícula do moderador recebe 403 e o moderador continua entrando com a senha original | ✅ Resolvida; **conferir nos dados se alguma conta foi criada ou alterada indevidamente** |
| 3 | **Limitador de login:** 5 falhas por minuto por IP e atraso progressivo por matrícula, memória limitada (5.000 chaves). O IP vem agora da entrada do `X-Forwarded-For` acrescentada pelo último proxy confiável (`TRUSTED_PROXY_HOPS`, padrão 1): o cliente não consegue mais fugir do limite trocando o cabeçalho (coberto por testes). Continua **em memória por processo** (2 *workers* e 2 réplicas elevam o limite efetivo) | ⚠️ Reduzida: limitar também no ingress ou no banco; confirmar com a Infra que o ingress acrescenta o `X-Forwarded-For` |
| 4 | **Tela do gerente:** implementada (17 arquivos; ver 7.3) e compila, mas **não foi validada visualmente** | ⚠️ Validar com um usuário gerente |
| 5 | `POST /auth/session/end` é público: aceita qualquer `idSessao`. Aceitável só se o identificador for imprevisível e se o motivo for o envio no fechamento da aba; documentar a decisão | 🟡 |
| 6 | JWT HS384 com PyJWT; bcrypt custo 10; login local | ⚠️ Importante (exceção E02) |
| 7 | Roteadores duplicados na raiz e em `/api/v1` (44 caminhos fora de `/api/v1`) | 🟡 |
| 8 | ✅ Validação de upload implementada em `routes/ingest.py`: extensão, tamanho (`UPLOAD_MAX_MB`), assinatura do arquivo e nome sanitizado; a rota exige moderador ou chave de serviço | Resolvida |
| 9 | Matrícula fixa em regras de negócio (`campanhas.py`, `tecnicos.py`, `TecnicosManager.tsx`) e nomes e matrículas de pessoas reais em testes | 🟡 Preferir o perfil `MODERADOR`; dados fictícios nos testes |
| 10 | Trivy não bloqueia (`--exit-code 0`) e não há *license-scan* no pipeline | 🟡 |

## 7.9 Resposta a incidentes

Detecção por alertas de baseline e logs de auditoria; incidente crítico (Sev1) tratado em até 15 minutos, com notificação à SI; *post-mortem* com causa raiz e ações preventivas; exposição de dados pessoais é reportada à ANPD, conforme a LGPD.

## 7.10 Questionário de SI

Rascunho das respostas em [adequacao-app.md](../adequacao-app.md) (seção 6), a ser entregue pronto quando a SI devolver o questionário no processo do Zeev.
