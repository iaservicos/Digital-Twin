"""
Testes da observabilidade: logs JSON com trace_id e ativação condicional do OpenTelemetry.
Não dependem de banco nem de collector.
"""

import json
import logging
import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.core import observability


def _registro(msg="evento de teste"):
    return logging.LogRecord("teste", logging.INFO, __file__, 10, msg, None, None)


def test_log_json_tem_campos_basicos_mesmo_sem_span():
    linha = observability.JsonFormatter().format(_registro("olá, mundo"))
    dados = json.loads(linha)
    assert dados["level"] == "INFO"
    assert dados["msg"] == "olá, mundo"
    assert dados["logger"] == "teste"
    assert dados["trace_id"] is None and dados["span_id"] is None


def test_log_json_inclui_traceback():
    try:
        raise ValueError("falha controlada")
    except ValueError:
        import sys as _sys
        rec = logging.LogRecord("teste", logging.ERROR, __file__, 10, "erro", None, _sys.exc_info())
    dados = json.loads(observability.JsonFormatter().format(rec))
    assert "ValueError: falha controlada" in dados["exc"]


def test_log_json_correlaciona_trace_id_do_span_ativo():
    sdk_trace = pytest.importorskip("opentelemetry.sdk.trace")
    tracer = sdk_trace.TracerProvider().get_tracer("teste")
    with tracer.start_as_current_span("operacao") as span:
        dados = json.loads(observability.JsonFormatter().format(_registro()))
        esperado = format(span.get_span_context().trace_id, "032x")
        assert dados["trace_id"] == esperado
        assert observability.current_trace_id() == esperado
    assert observability.current_trace_id() is None


def test_opentelemetry_so_liga_com_endpoint(monkeypatch):
    monkeypatch.delenv("OTEL_EXPORTER_OTLP_ENDPOINT", raising=False)
    assert observability.otel_ativo() is False
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://collector:4317")
    assert observability.otel_ativo() is True
    monkeypatch.setenv("OTEL_SDK_DISABLED", "true")
    assert observability.otel_ativo() is False


def test_setup_sem_endpoint_nao_ativa_telemetria(monkeypatch):
    monkeypatch.delenv("OTEL_EXPORTER_OTLP_ENDPOINT", raising=False)
    assert observability.setup_observability(app=object()) is False


def test_falha_na_telemetria_nao_derruba_a_aplicacao(monkeypatch):
    """Com endpoint definido e um app inválido, a configuração falha, mas apenas registra aviso."""
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://collector-inexistente:4317")
    resultado = observability.setup_observability(app=object())
    assert resultado is False


def test_erro_nao_tratado_devolve_json_estruturado_com_trace_id():
    """Um erro inesperado vira 500 estruturado ({error, code, trace_id}) em vez de texto puro, e é registrado."""
    from fastapi.testclient import TestClient
    from backend.main import app

    def _rota_com_defeito():
        raise RuntimeError("defeito simulado")

    app.add_api_route("/__teste_erro_nao_tratado", _rota_com_defeito)
    resp = TestClient(app, raise_server_exceptions=False).get("/__teste_erro_nao_tratado")
    assert resp.status_code == 500
    corpo = resp.json()
    assert corpo["code"] == "ERR_INTERNAL"
    assert corpo["error"] == "Erro interno do servidor"
    assert "trace_id" in corpo
    assert "defeito simulado" not in resp.text  # nenhum detalhe interno vaza para o cliente
