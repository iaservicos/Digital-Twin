# 01 — Informações do Projeto e Escopo

> Documento técnico de arquitetura do **Digital Twin**, seção 1 de 10 (template `padroes-arquitetura`). Versão 0.1 — 2026-10-15.
> Fonte de verdade: o **código** do repositório. O README e demais `.md` foram usados só como ponto de partida e conferidos contra o código.

## 1.1 Identificação

| Item | Valor |
|---|---|
| Sistema | **Digital Twin** (nome oficial no InovaTrack) |
| Módulo em lançamento | **Brilha+** (programa de gamificação e apuração de desempenho técnico) |
| Área dona | **Serviços** (sigla `ser`), Operações de Campo e Assistência Técnica Positivo (ATP) |
| Nome técnico alvo | `ser-digitaltwin` (repositório e namespace; topologia *mono* com 2 componentes: `app` e `api`) |
| Branch de validação | `ser-digitaltwin-positivo` |
| InovaTrack | Escopo **compartilhado** · Stack **Outros** → a esteira de Arquitetura + SI se aplica (stack não catalogada segue para a esteira) |
| Estado do ambiente | **Teste, com dados fictícios.** Nenhuma carga real do Data Lake foi feita. O objetivo desta adequação é seguir para **testes em produção** dentro dos padrões da Positivo |
| Plataforma alvo | Kubernetes corporativo, com banco PostgreSQL provisionado pelo primeiro deploy |

## 1.2 Classificação de complexidade: **Tier 2 🟠** (geral, não-IA)

| # | Pergunta do questionário de Tier | Resposta | Justificativa |
|---|---|---|---|
| 1 | Várias partes conversando pela rede? | **Sim** | Interface web, API e banco são componentes separados; a API consome o Data Lake |
| 2 | Parada de 1 hora em horário comercial é crítica? | Não | App de consulta e de apuração mensal; indisponibilidade de 1 hora é tolerável |
| 3 | Depende de 3 ou mais sistemas internos? | Não | Único sistema interno integrado: Data Lake (Databricks). O restante entra por planilhas |
| 4 | Volume de usuários | Não *(limítrofe)* | Teto de ~300 usuários internos (técnicos, supervisores, gerentes e moderadores), abaixo do limiar de 1.000 ativos por dia; sem clientes externos |
| 5 | Dados sensíveis de clientes? | Não | Clientes e detentores dos chamados são sempre **pessoas jurídicas**; CPF/CNPJ, e-mail e telefone de clientes não são gravados. Os dados pessoais do app são de **colaboradores** (técnicos) |

Resultado: **1 resposta "Sim" → Tier 2** (1 a 2 "Sim"). O Tier 2 é estável: mesmo que a TI trate a pergunta 4 como "Sim" (até 300 acessos diários), seriam 2 "Sim", ainda Tier 2. Exige **2 diagramas consolidados** e documentação essencial ([diagramas](../diagramas/README.md)).

**Quando reavaliar o Tier:** a cada nova requisição de evolução (novos KPIs, novas fontes de dados, novos tipos de dado pessoal, novas integrações ou aumento relevante de usuários).

## 1.3 Componentes e tecnologias FORA do escopo desta aprovação

Declarado de forma explícita para não deixar cobertura implícita:

| Fora do escopo | Observação |
|---|---|
| Novos KPIs e análises ampliadas para moderadores e supervisores | Previstos para o futuro; cada evolução abrirá **nova requisição à esteira de TI** |
| Pipelines internos do Data Lake (ingestão S3/Databricks, camadas Bronze/Silver/Gold) | Responsabilidade da Governança de Dados; o app é **consumidor** |
| Integrações com SAP, ERP, CRM ou outros sistemas | Não existem. As referências a "SAP" e "ERP" no código são nomes de colunas dos dados |
| Inteligência artificial (LLM, RAG, agentes) | O app **não usa IA**. Não se aplicam observabilidade LLM, OPA para agentes nem MLOps |
| Aplicativo móvel nativo | A experiência móvel é via **PWA** |
| Power BI / Metabase e demais BI | Fora do app. Se houver consumo por BI, será pedido no primeiro deploy (usuário só leitura) |
| Kong API Gateway e WAF Cloudflare | Dependem da decisão de **acesso** (interno ou internet), registrada em [06](06-infraestrutura-implantacao.md) |
| Hospedagens Render, Vercel e Supabase | Usadas apenas no histórico de testes. O Supabase permanece como banco **provisório** de teste ([exceção E01](00-excecoes.md)) |

## 1.4 Dentro do escopo

- Interface web / PWA (React) para técnicos, supervisores, gerentes e moderadores.
- API de negócio e ingestão (FastAPI): autenticação, painéis, ranking, campanhas e regras, técnicos, perfil, auditoria de sessões.
- Ingestão e cálculo: sincronização com o Data Lake (Databricks), upload de planilhas operacionais e motor de apuração de pontuação.
- Banco PostgreSQL com o modelo de dados do programa.
- Esteira de entrega (GitLab CI/CD), observabilidade (OpenTelemetry) e continuidade (backup/DR) no padrão Positivo.

## 1.5 Partes interessadas e perfis

| Parte | Papel |
|---|---|
| Área de Serviços (Operações de Campo / ATP) | Dona do produto e do programa Brilha+ |
| Moderadores | Administram campanhas, regras, técnicos; disparam sincronização; auditam sessões |
| Supervisores e gerentes | Acompanham as equipes das bases ATP sob sua responsabilidade |
| Técnicos de campo | Consultam notas, ranking, chamados e histórico |
| Arquitetura e Segurança da Informação | Aprovação no fluxo do Zeev |
| Infraestrutura | Primeiro deploy, variáveis de CI, janela de produção |
| DBA | Servidor PostgreSQL provisionado; mudanças fora do primeiro deploy |
| Governança de Dados | Acesso ao Data Lake (nível de acesso, mascaramento, autenticação do app) |

**Perfis de acesso** (`role` ou `cargo` no token): `PADRAO` (técnico), `SUPERVISOR`, `GERENTE` e `MODERADOR` (também `COORDENADOR` e `ADMIN`). **Regra do dono do produto:** o **gerente enxerga toda a operação, somente em leitura** (todos os técnicos, equipes, bases e o ranking completo, sem nenhuma escrita). Escrita em cadastros: moderador (todos) e supervisor (a própria equipe). O gerente é reconhecido pelo `role` `GERENTE` ou pela palavra `Gerente` no `cargo` (o cadastro com o perfil `GERENTE` pela tela é habilitado pela migração `V89`).

## 1.6 Responsáveis

| Função | Nome |
|---|---|
| Dono do produto (Serviços) | *a preencher* |
| Responsável técnico | *a preencher* |
| Aprovador no Zeev (gestor da aplicação) | *a preencher* |
