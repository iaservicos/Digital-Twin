"""
Observabilidade corporativa Positivo Tecnologia:
- Logs estruturados em JSON com correlação trace_id / span_id (compatível com Loki/SIEM).
- Instrumentação OpenTelemetry (OTLP gRPC/HTTP opcional quando OTEL_EXPORTER_OTLP_ENDPOINT vazio em dev local).
"""

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Dict
from backend.core import config

logger = logging.getLogger(__name__)
_OTEL_INITIALIZED = False


def get_current_trace_context() -> Dict[str, str]:
    """Retorna trace_id e span_id ativos (zeros se sem span)."""
    try:
        from opentelemetry import trace

        span = trace.get_current_span()
        ctx = span.get_span_context() if span else None
        if ctx and ctx.is_valid:
            return {
                "trace_id": format(ctx.trace_id, "032x"),
                "span_id": format(ctx.span_id, "016x"),
            }
    except Exception:
        pass
    return {"trace_id": "", "span_id": ""}


class JsonLogFormatter(logging.Formatter):
    """Formatter JSON estruturado sem expor segredos ou stack trace fora do log."""

    def format(self, record: logging.LogRecord) -> str:
        trace_ctx = get_current_trace_context()
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "service": config.OTEL_SERVICE_NAME,
            "environment": config.ENVIRONMENT,
            "logger": record.name,
            "message": record.getMessage(),
            "trace_id": trace_ctx["trace_id"],
            "span_id": trace_ctx["span_id"],
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def configure_json_logging() -> None:
    """Configura handler JSON único no root logger (stdout)."""
    root = logging.getLogger()
    root.setLevel(getattr(logging, config.LOG_LEVEL, logging.INFO))
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonLogFormatter())
    root.handlers = [handler]


def _parse_resource_attributes(raw: str) -> Dict[str, str]:
    attrs: Dict[str, str] = {}
    for item in (raw or "").split(","):
        if "=" in item:
            k, v = item.split("=", 1)
            if k.strip():
                attrs[k.strip()] = v.strip()
    return attrs


def setup_opentelemetry(app=None) -> bool:
    """Inicializa TracerProvider + OTLP exporter e instrumenta FastAPI/psycopg2 quando configurado."""
    global _OTEL_INITIALIZED
    configure_json_logging()

    if _OTEL_INITIALIZED:
        return True

    endpoint = config.OTEL_EXPORTER_OTLP_ENDPOINT
    if not endpoint:
        logger.info("OpenTelemetry em modo local (OTEL_EXPORTER_OTLP_ENDPOINT não definido).")
        _OTEL_INITIALIZED = True
        return False

    try:
        from opentelemetry import trace
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        attrs = {
            "service.name": config.OTEL_SERVICE_NAME,
            "deployment.environment": config.ENVIRONMENT,
        }
        attrs.update(_parse_resource_attributes(config.OTEL_RESOURCE_ATTRIBUTES))

        provider = TracerProvider(resource=Resource.create(attrs))

        if config.OTEL_EXPORTER_OTLP_PROTOCOL == "http/protobuf" or config.OTEL_EXPORTER_OTLP_PROTOCOL == "http":
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

            exporter = OTLPSpanExporter(endpoint=endpoint)
        else:
            from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter

            exporter = OTLPSpanExporter(endpoint=endpoint, insecure=endpoint.startswith("http://"))

        provider.add_span_processor(BatchSpanProcessor(exporter))
        trace.set_tracer_provider(provider)

        if app is not None:
            from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

            FastAPIInstrumentor.instrument_app(app, excluded_urls="health,health/live,health/ready")

        try:
            from opentelemetry.instrumentation.psycopg2 import Psycopg2Instrumentor

            Psycopg2Instrumentor().instrument()
        except Exception:
            pass

        try:
            from opentelemetry.instrumentation.requests import RequestsInstrumentor

            RequestsInstrumentor().instrument()
        except Exception:
            pass

        logger.info(
            "OpenTelemetry ativo: service=%s endpoint=%s protocol=%s",
            config.OTEL_SERVICE_NAME,
            endpoint,
            config.OTEL_EXPORTER_OTLP_PROTOCOL,
        )
        _OTEL_INITIALIZED = True
        return True
    except Exception as exc:
        logger.warning("Falha ao inicializar OpenTelemetry (seguindo sem exportador): %s", exc)
        _OTEL_INITIALIZED = True
        return False
