"""
Observabilidade do backend (padrão Positivo): logs JSON com trace_id e OpenTelemetry (traces e métricas).

- Logs: com LOG_FORMAT=json (padrão no cluster) cada evento sai como uma linha JSON, com `trace_id` e `span_id`.
- OpenTelemetry: só é ativado quando OTEL_EXPORTER_OTLP_ENDPOINT está definido (collector corporativo,
  sem credencial). Localmente e nos testes não há exportação nem ruído.
- Os health checks não geram spans. Falha ao iniciar a telemetria nunca derruba a aplicação.
"""

import json
import logging
import os
import sys
from datetime import datetime, timezone
from typing import Optional, Tuple

logger = logging.getLogger(__name__)

SERVICE_NAME_PADRAO = "digitaltwin-api-v1"
URLS_SEM_TRACE = "health,health/live,health/ready"


def _current_ids() -> Tuple[Optional[str], Optional[str]]:
    """(trace_id, span_id) em hexadecimal do span ativo; (None, None) sem OpenTelemetry ou sem span ativo."""
    try:
        from opentelemetry import trace

        ctx = trace.get_current_span().get_span_context()
        if ctx is not None and ctx.is_valid:
            return format(ctx.trace_id, "032x"), format(ctx.span_id, "016x")
    except Exception:
        pass
    return None, None


def current_trace_id() -> Optional[str]:
    """trace_id do span ativo (para devolver no cabeçalho X-Trace-Id), ou None."""
    return _current_ids()[0]


class JsonFormatter(logging.Formatter):
    """Uma linha JSON por evento, com trace_id e span_id para correlacionar logs, traces e métricas."""

    def format(self, record: logging.LogRecord) -> str:
        trace_id, span_id = _current_ids()
        payload = {
            "ts": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
            "trace_id": trace_id,
            "span_id": span_id,
        }
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


def configure_logging() -> None:
    """Configura o formato dos logs (LOG_FORMAT=json|text) e o nível (LOG_LEVEL)."""
    formato = os.getenv("LOG_FORMAT", "text").strip().lower()
    root = logging.getLogger()
    if formato == "json":
        root.setLevel(os.getenv("LOG_LEVEL", "INFO").strip().upper())
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())
        root.handlers = [handler]
        for nome in ("uvicorn", "uvicorn.error", "uvicorn.access"):
            lg = logging.getLogger(nome)
            lg.handlers = [handler]
            lg.propagate = False
    elif os.getenv("LOG_LEVEL"):
        root.setLevel(os.getenv("LOG_LEVEL", "INFO").strip().upper())


def otel_ativo() -> bool:
    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "").strip()
    return bool(endpoint) and os.getenv("OTEL_SDK_DISABLED", "false").strip().lower() != "true"


def setup_observability(app) -> bool:
    """Liga logs JSON e, se houver endpoint, traces e métricas OTLP. Retorna True se o OpenTelemetry foi ativado."""
    configure_logging()
    if not otel_ativo():
        logger.info("OpenTelemetry desativado (OTEL_EXPORTER_OTLP_ENDPOINT não definido).")
        return False
    try:
        from opentelemetry import metrics, trace
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.instrumentation.psycopg2 import Psycopg2Instrumentor
        from opentelemetry.sdk.metrics import MeterProvider
        from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        if os.getenv("OTEL_EXPORTER_OTLP_PROTOCOL", "grpc").strip().lower().startswith("http"):
            from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        else:
            from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
            from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter

        # OTEL_RESOURCE_ATTRIBUTES (ambiente, namespace) é incorporado automaticamente pelo Resource
        resource = Resource.create({"service.name": os.getenv("OTEL_SERVICE_NAME", SERVICE_NAME_PADRAO)})

        tracer_provider = TracerProvider(resource=resource)
        tracer_provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
        trace.set_tracer_provider(tracer_provider)

        reader = PeriodicExportingMetricReader(OTLPMetricExporter())
        metrics.set_meter_provider(MeterProvider(resource=resource, metric_readers=[reader]))

        FastAPIInstrumentor.instrument_app(app, excluded_urls=URLS_SEM_TRACE)
        # O pacote instalado é psycopg2-binary; sem isto a verificação de dependência recusa a instrumentação
        Psycopg2Instrumentor().instrument(skip_dep_check=True)

        logger.info(
            "OpenTelemetry ativo: serviço=%s endpoint=%s",
            os.getenv("OTEL_SERVICE_NAME", SERVICE_NAME_PADRAO),
            os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"),
        )
        return True
    except Exception as exc:  # a telemetria nunca derruba a aplicação
        logger.warning("Falha ao iniciar o OpenTelemetry; seguindo sem telemetria: %s", exc)
        return False
