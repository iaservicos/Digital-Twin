# 05 — Qualidade de Código e Princípios de Design

## 5.1 Princípios e padrões adotados

| Princípio | Como aparece no código | Observação |
|---|---|---|
| **Separação de responsabilidades (SRP)** | Camadas `routes` → `services` → `connectors` → `core`; funções auxiliares do painel em `routes/dashboard_helpers.py` | O arquivo `routes/dashboard.py` ainda concentra muitas consultas; continuar a extração |
| **Validação na borda** | Modelos Pydantic nos corpos de requisição | Estender aos parâmetros críticos (datas, `mesAno`, tipos de planilha) |
| **Consultas parametrizadas** | Uso de `%s` em todas as consultas, sem concatenar entrada do usuário | Manter; incluir verificação automática (SAST) no CI |
| **Configuração por ambiente** | `core/config.py` lê variáveis de ambiente | Remover os valores padrão de infraestrutura (hostname e *warehouse* do Databricks) |
| **Tratamento de erros** | `HTTPException` com códigos semânticos e `logger.error` | Padronizar o corpo de erro com `code` e `trace_id` ([04](04-arquitetura-software.md)) |

## 5.2 Pontos de melhoria identificados

| Ponto | Evidência | Ação |
|---|---|---|
| Duplicação de caminho de importação | `try: from backend.x ... except ImportError: from x ...` em `main.py` e em `routes/*` | Um único caminho de importação (o pacote `backend`), herança do período de execução serverless |
| Roteadores expostos duas vezes | `main.py` inclui cada roteador na raiz e em `/api/v1` | Expor só `/api/v1` |
| Comentários e textos desatualizados | `routes/ingest.py` ainda cita "Python Serverless no Vercel" | Atualizar |
| Dois drivers PostgreSQL | `psycopg2-binary` e `psycopg[binary]` no mesmo `requirements.txt` | Padronizar em um driver |
| `pytest` e `httpx` na imagem de produção | `requirements.txt` único | Separar dependências de desenvolvimento |
| Dependência vetada | `PyJWT` consta na lista de tecnologias sob restrição do padrão (alternativa: `python-jose`) | Resolver junto com a migração para RS256 ([07](07-seguranca.md)) |
| Estado em memória | Progresso de upload em dicionário do módulo | Persistir ([09](09-escalabilidade-performance-finops.md)) |

## 5.3 Estratégia de testes

| Nível | Hoje | Alvo |
|---|---|---|
| Unitário (regras de cálculo, validações) | Não há suíte dedicada | Cobrir `calculo_pontuacao` e os validadores (faixas de pontuação, elegibilidade) |
| Integração da API | `tests/test_api.py` (usa supervisor fictício criado pela fixture `supervisor_ficticio`), `tests/test_authz_perfis.py` (sem banco, com cursor simulado), `tests/test_limitador_ip.py` (IP do limitador) e **`tests/test_integracao_perfis.py`** (ponta a ponta com PostgreSQL real: moderador, gerente e técnico, incluindo a tentativa de sobrescrever a senha do moderador). No CI, o job `integration_tests` sobe um `postgres:15-alpine`, aplica as migrações duas vezes e roda tudo com `RUN_INTEGRATION_DB=1` e `RUN_EMPTY_DB_TEST=1`; o `unit_tests` roda sem banco | Comparar o OpenAPI no CI para detectar quebra de contrato; rodar no GitLab real |
| Contrato | OpenAPI gerado do código ([anexos/openapi-v1.json](anexos/openapi-v1.json)) | Comparar o OpenAPI no CI para detectar quebra de contrato |
| Carga | Não realizado | Cenário de 300 usuários e sincronização concorrente ([09](09-escalabilidade-performance-finops.md)) |

**Pirâmide alvo:** muitos testes unitários sobre as regras de negócio, testes de integração sobre os fluxos críticos e poucos testes ponta a ponta.

## 5.4 Qualidade automatizada no CI (padrão Positivo)

- `ruff check backend/` e `ruff format --check backend/` rodados localmente **antes de criar a tag** (achados antigos travam a primeira execução). O repositório traz `ruff.toml` (regras `E4`, `E7`, `E9`, `F`) e o CI fixa `ruff==0.17.1`; a versão só muda de propósito, para que os padrões do `ruff` não alterem o resultado sozinhos.
- `pytest` no estágio `test` (só em QA).
- `pip-licenses --fail-on="GPL"` (*license-scan*).
- `trivy image --severity CRITICAL,HIGH` na imagem publicada.
- SonarQube Community como análise estática complementar, quando disponível.
