# Rascunho — chamado PRIMEIRO DEPLOY QA (Cervello)

> **Como usar:** abra o chamado em Cervello › `INFRAESTRUTURA DE TI › DEPLOY EM SISTEMAS › PRIMEIRO DEPLOY › PRIMEIRO DEPLOY QA`, título `PRIMEIRO DEPLOY QA - digitaltwin`.
> O formulário do Cervello vem com as perguntas e os códigos `[xxx]`: **cole cada resposta abaixo depois do `R:` correspondente, sem apagar nem reordenar nada.**
> Este rascunho foi montado com base nas regras publicadas nas skills da Positivo (confira o texto exato das perguntas no formulário). Itens marcados com ⚠️ precisam da sua decisão antes de enviar.

| Código | Resposta |
|---|---|
| `[container_247]` | Sim |
| `[ia]` | Não (não usa LLM, RAG nem embeddings) |
| `[dept]` | `ser` |
| `[app]` | `digitaltwin` |
| `[componentes]` | `app` (uma linha) e `api` (outra linha) |
| `[acesso]` | B (internet): os técnicos acessam sem VPN |
| `[url]` | `digitaltwin.positivotecnologia.com.br` (confirmado; só o host, o `/brilha-mais` fica na aplicação). A de QA vira `qa-digitaltwin.positivotecnologia.com.br`; a API recebe `-api` |
| `[ambiente]` | A (QA) |
| `[dev_emails]` | ⚠️ `marcioe@positivo.com.br` e os e-mails dos demais desenvolvedores |
| `[secrets]` | Somente os nomes: `JWT_SECRET`, `DEFAULT_USER_PASSWORD`, `DATA_INGEST_API_KEY`, `DATABRICKS_SERVER_HOSTNAME`, `DATABRICKS_HTTP_PATH`, `DATABRICKS_ACCESS_TOKEN` (as quatro últimas podem ficar vazias por enquanto). As chaves `DB_*` vêm do agente |
| `[banco]` | Sim, PostgreSQL |
| `[extensoes]` | Nenhuma (`vector` não é necessária) |
| `[powerbi]` | ⚠️ Não (confirme) |
| `[descricao]` | Ver texto abaixo |

## Texto para `[descricao]`

Digital Twin (módulo Brilha+): plataforma da área de Serviços para acompanhar a performance de técnicos de campo, usada por cerca de 300 pessoas (técnicos, supervisores, gerentes e moderadores). O backend é FastAPI (Python 3.12) e o frontend é React/Vite servido por nginx; as duas imagens são UBI 9, rodam sem root (UID 1001) na porta 8080 e expõem `/health/live` e `/health/ready`.

O banco é PostgreSQL. O esquema é criado pela própria aplicação em um `initContainer` (`python -m backend.database.migrate`, migrações V001 a V89, validadas em um PostgreSQL 15 vazio). Os dados atuais são fictícios; no futuro haverá leitura mascarada ou filtrada do Data Lake, a ser tratada em pedido próprio à Governança de Dados.

Observabilidade: OpenTelemetry apontando para o collector corporativo e logs em JSON com `trace_id`. O frontend chama a API em `/api` no mesmo host; se for possível, pedimos que o ingress roteie `/api` para o componente `api` no host do `app`, sem host separado (evita um segundo DNS e problemas de CORS). O Brilha+ é o primeiro módulo do Digital Twin e fica no caminho `/brilha-mais` do mesmo host (o roteamento por caminho é feito pela própria aplicação; outros módulos virão depois). Iniciativa no InovaTrack: Digital Twin (escopo compartilhado, stack Outros). Centro de custo 1145300.

## O que combinar antes de enviar

1. **Nome confirmado:** `ser` + `digitaltwin` com 2 componentes gera repositório e namespace `ser-digitaltwin` (topologia mono, uma pasta por componente). Depois do chamado, trocar isso exige novos chamados.
2. **Acesso B (internet):** o domínio é `.positivotecnologia.com.br`. Só em PRD entra o WAF da Cloudflare (chamado próprio `INFRAESTRUTURA DE TI › CLOUD COMPUTING › SERVIÇOS CLOUDFLARE (CDN) › Configurar Web Application Firewall`); QA continua interno. App na internet recebe mais atenção da Segurança da Informação: login local, JWT HS384 e limitador de login (exceção E02) vão pesar no parecer.
3. **Segredos:** os valores não vão no chamado de primeiro deploy. Depois de receber o repositório, abra o chamado **Criar Variáveis** (INFRAESTRUTURA DE TI › DEVOPS CI/CD › SERVIÇOS GITLAB), informando os valores só ali, e publique uma tag nova.
4. **`ADMIN_MATRICULA` e `ADMIN_PASSWORD`** não estão na lista de propósito: nenhum código as usa. O primeiro moderador é criado por `python -m backend.database.criar_moderador`.
5. **O `secretRef` do deploy** tem que ter exatamente o nome do Secret que o skeleton criar; hoje nossos manifestos usam `digitaltwin-credentials` e serão ajustados ao encaixar o código no skeleton.
