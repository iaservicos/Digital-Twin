# 08 — Observabilidade

**OpenTelemetry é obrigatório** (`observabilidade-positivo`). Observabilidade é pré-requisito duro de produção, e as métricas vêm do **backend instrumentado**: uma interface estática sozinha não emite nada.

## 8.1 Estado atual (2026-10-16)

| Item | Estado |
|---|---|
| OpenTelemetry | **Implementado** em `core/observability.py`: traces e métricas por OTLP (gRPC ou HTTP), instrumentação do FastAPI e do `psycopg2`, ativado **somente quando `OTEL_EXPORTER_OTLP_ENDPOINT` está definido** (no cluster vem do ConfigMap). Falha na telemetria nunca derruba a aplicação |
| Logs | JSON com `trace_id` e `span_id` quando `LOG_FORMAT=json` (padrão no cluster); texto simples localmente |
| Correlação | Cabeçalho `X-Trace-Id` nas respostas e `trace_id` no corpo dos erros 500 inesperados (`{error, code, trace_id}`), que também são registrados com o mesmo `trace_id` |
| Health checks | `/health`, `/health/live` e `/health/ready` (este último verifica o banco); não geram spans |
| Métricas | Taxa, erros e duração HTTP pela instrumentação do FastAPI; métricas de negócio ainda não |
| Dependências | `opentelemetry-api`, `-sdk` e `-exporter-otlp` em `1.26.0`; instrumentações do FastAPI e do `psycopg2` em `0.47b0`; `setuptools` `80.10.2` |
| Validação | 6 testes de observabilidade (incluindo a correlação do `trace_id` com um span real) e execução da API em contêiner com o collector apontando para um endereço inexistente: a aplicação sobe, responde, devolve `X-Trace-Id` e registra o mesmo `trace_id` nos logs |
| Pendências | Liberar a rede do pod até o collector (4317); confirmar a chegada dos dados no Grafana; criar dashboards e alertas; métricas de negócio (seção 8.3) |

## 8.2 Alvo

| Sinal | Destino | Detalhe |
|---|---|---|
| **Traces** | Collector corporativo → Tempo → Grafana | Um *span* raiz por requisição; *spans* filhos para PostgreSQL e Databricks |
| **Métricas** | Collector → Prometheus → Grafana | RED (taxa, erros, duração) e USE (utilização, saturação, erros) |
| **Logs** | Collector → Loki → Grafana | **JSON** com `trace_id` e `span_id` (`structlog`) |

**Collector corporativo (sem credencial; basta apontar o DNS):**
- gRPC: `grpc-collector-cjb-otel.positivo.corp:4317`
- HTTP: `http-collector-cjb-otel.positivo.corp:4318`

**Variáveis (convenção moderna, no ConfigMap):**

```yaml
OTEL_EXPORTER_OTLP_ENDPOINT: "http://grpc-collector-cjb-otel.positivo.corp:4317"
OTEL_EXPORTER_OTLP_PROTOCOL: "grpc"
OTEL_SERVICE_NAME: "digitaltwin-api-v1"
OTEL_RESOURCE_ATTRIBUTES: "deployment.environment=qa,service.namespace=ser-digitaltwin"
```

O nome do serviço segue `<nome>-<versão-major>`. As saídas de rede para o collector (4317) entram na liberação de firewall e na NetworkPolicy ([06](06-infraestrutura-implantacao.md)).

**Instrumentação (FastAPI):** SDK e exportador OTLP nas versões do exemplo oficial (`opentelemetry-api`, `opentelemetry-sdk` e `opentelemetry-exporter-otlp` em `1.26.0`), mais a instrumentação do FastAPI e do `psycopg2` em versão compatível *(a validar)*. Fixar as versões por `pip freeze`, pois o `poetry lock` pode travar com a árvore `opentelemetry-*`; manter `setuptools` abaixo da versão 81 enquanto a instrumentação usar `pkg_resources`.

## 8.3 Métricas de negócio e de operação

| Métrica | Finalidade |
|---|---|
| Duração e resultado de cada sincronização (incremental, completa e por período) | Saúde da ingestão |
| Linhas lidas e gravadas por tabela | Volume e anomalias de carga |
| Duração do recálculo da campanha | Janela de apuração |
| Tempo de processamento de upload por tipo de planilha | Experiência do moderador |
| Logins com falha e sessões ativas | Segurança e adoção |
| Tempo das consultas de ranking e painel | SLI de desempenho |

## 8.4 Dashboards (Grafana)

| Dashboard | Conteúdo |
|---|---|
| Visão do serviço | RED por endpoint |
| Banco de dados | *Pool* de conexões, duração de consultas, consultas lentas |
| Negócio | Métricas da seção 8.3 |
| Recursos | CPU, memória e rede (USE) |

## 8.5 Alertas de baseline

| Alerta | Condição |
|---|---|
| Taxa de erro | 5xx > 5% em 5 min |
| Latência | p95 > 500 ms em 5 min |
| CPU | > 85% por 10 min |
| Falha de sincronização | Sincronização em erro ou sem execução bem-sucedida na janela esperada |
| Falha de backup | Status do job de backup (quando aplicável) |

## 8.6 SLI, SLO e runbooks

**SLIs propostos:** disponibilidade da API, p95 das consultas de leitura e taxa de sincronizações bem-sucedidas.
**SLOs propostos (a validar com o dono do produto):** 99% de disponibilidade em horário comercial; p95 < 500 ms nas consultas de ranking e painel; sincronização diária concluída sem erro.

**Runbooks a escrever:** (1) sincronização falhou ou travou; (2) banco indisponível; (3) Data Lake indisponível ou token inválido; (4) pico de erros após deploy (reverter por nova tag).

## 8.7 Gestão de incidentes

Incidentes seguem o processo corporativo (severidade, comunicação, *post-mortem*). Pedidos de investigação de infraestrutura vão ao Cervello com o link da pipeline e o trecho de log já analisado.
