# 08 — Observabilidade

> Seção 8 de 10 (`padroes-arquitetura`). Alinhada a `observabilidade-positivo` e `DevSeg 6.4`.

## 8.1 Estado Atual vs. Alvo Obrigatório

* **Hoje:** o backend adiciona apenas o header `X-Process-Time-Ms` (`main.py:33-39`) e registra logs simples no stdout, sem **OpenTelemetry** e sem correlação `trace_id`.
* **Alvo (Etapa 2 — obrigatório para aprovação):** instrumentação completa com **OpenTelemetry** exportando para o collector corporativo da Positivo (**sem credencial — apontamento por DNS interno**):
  * **gRPC (preferencial):** `grpc-collector-cjb-otel.positivo.corp:4317`
  * **HTTP (fallback):** `http-collector-cjb-otel.positivo.corp:4318`
  * **Stack de destino:** Collector central → **Loki** (logs), **Tempo** (traces), **Prometheus** (métricas) → **Grafana**.

## 8.2 Variáveis OTel (Convenção Moderna)

```yaml
OTEL_EXPORTER_OTLP_ENDPOINT: "http://grpc-collector-cjb-otel.positivo.corp:4317"
OTEL_EXPORTER_OTLP_PROTOCOL: "grpc"
OTEL_SERVICE_NAME: "digitaltwin-api-v1"
OTEL_RESOURCE_ATTRIBUTES: "deployment.environment=production,service.namespace=ser-digitaltwin"
```

*(Lacuna a confirmar com Infra/SI: verificar suporte a TLS no collector corporativo conforme `DevSeg 6.1.vii`, pois os exemplos oficiais ainda usam `http://` / `insecure=True`.)*

## 8.3 Sinais Instrumentados

* **Tracing (FastAPI + psycopg/requests):** `trace_id` e `span_id` em toda requisição, cobrindo banco PostgreSQL, Databricks e chamadas ao JWKS do Entra ID. **Nunca** registrar `Authorization`, cookies, senhas ou parâmetros pessoais em `db.statement`/atributos (`DevSeg 6.4-6`).
* **Métricas RED + USE:** taxa de requisições, taxa de erros (4xx/5xx), duração (`p50`, `p95`, `p99`), CPU/memória/pool de conexões Postgres e métricas de negócio (ex.: duração e status de sincronizações Databricks).
* **Logs JSON estruturados (`structlog` ou formatter JSON):** correlacionados com `trace_id`/`span_id`, enviados para `stdout`/`stderr` (capturados pelo cluster → Loki), compatíveis com integração ao **SIEM corporativo** (`DevSeg 6.4-8`).
  * **Privacidade de IP (`Proteção, seção 1`):** `ip_address` é dado pessoal; reter apenas o mínimo necessário em logs/sessões e seguir a política de descarte corporativa *(prazo oficial de retenção a confirmar com SI/Infra)*.
* **Erros ao usuário:** mensagens genéricas em respostas HTTP 4xx/5xx com `trace_id` para suporte — nunca retornar stack trace ou `str(exc)` (`DevSeg 6.4-1/2`).

## 8.4 Health Checks e Alertas Baseline

* **Probes (Etapa 2):**
  * `GET /health/live` — processo ativo (HTTP 200).
  * `GET /health/ready` — conectividade real ao PostgreSQL (200 ou 503).
* **Alertas Grafana recomendados:** taxa de erro HTTP `5xx > 5%`, latência `p95 > 500 ms`, uso de `CPU > 85%` por 10 min, falha em sincronização Databricks e `CrashLoopBackOff` / readiness falhando.
