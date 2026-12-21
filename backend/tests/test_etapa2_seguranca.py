"""
Testes automatizados da Etapa 2 — Segurança, RBAC, Endpoints Unificados,
Config DB_* e Observabilidade JSON (sem depender de banco externo).
"""

import base64
import json
import logging
import os
import sys
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("JWT_SECRET", base64.b64encode(b"x" * 48).decode("ascii"))
os.environ.setdefault("DEFAULT_USER_PASSWORD", "TempTest@2026!")
os.environ.setdefault("AUTH_MODE", "local")
os.environ.setdefault("OTEL_EXPORTER_OTLP_ENDPOINT", "")

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from backend.core.observability import JsonLogFormatter  # noqa: E402
from backend.core.security import create_access_token, hash_password  # noqa: E402
from backend.main import app  # noqa: E402

client = TestClient(app)


def _token(role: str, sub: str = "99999") -> dict:
    tok = create_access_token({"sub": sub, "id": 1, "role": role, "cargo": role})
    return {"Authorization": f"Bearer {tok}"}


def test_health_and_liveness():
    r_h = client.get("/health")
    assert r_h.status_code == 200
    assert r_h.json()["status"] == "UP"

    r_l = client.get("/health/live")
    assert r_l.status_code == 200
    assert r_l.json()["status"] == "alive"


def test_readiness_reflects_db_check():
    with patch("backend.main.check_db_ready", return_value=True):
        assert client.get("/health/ready").status_code == 200
    with patch("backend.main.check_db_ready", return_value=False):
        assert client.get("/health/ready").status_code == 503


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/api/v1/dashboard/ranking"),
        ("GET", "/api/v1/dashboard/export/ranking/xlsx"),
        ("GET", "/api/v1/dashboard/tecnico/1/pecas"),
        ("GET", "/api/v1/dashboard/chamados-sem-tecnico"),
        ("GET", "/api/v1/foto-perfil/123"),
        ("PUT", "/api/v1/foto-perfil/123"),
        ("GET", "/api/v1/campanha/ativa"),
        ("GET", "/api/v1/regras"),
        ("GET", "/api/v1/tecnicos"),
        ("GET", "/api/v1/auditoria/sessoes"),
        ("GET", "/api/v1/sync/status"),
        ("POST", "/api/v1/calculo/campanha"),
        ("POST", "/api/v1/auth/session/ping"),
    ],
)
def test_protected_routes_require_jwt(method: str, path: str):
    resp = client.request(method, path)
    assert resp.status_code in (401, 422)
    if resp.status_code == 401:
        assert "Autenticação" in resp.json().get("detail", "")


def test_legacy_matricula_binding_removed():
    assert client.post("/api/v1/auth/verificar-tecnico", json={"nome": "A", "estado": "SP"}).status_code == 404
    assert client.post("/api/v1/auth/vincular-matricula", json={"id": 1, "matricula": "123"}).status_code == 404


def test_diagnostic_route_removed():
    assert client.get("/api/v1/diagnostic").status_code == 404


def test_rbac_blocks_non_moderador_on_admin_and_ingest():
    headers = _token("PADRAO", "10001")
    assert client.get("/api/v1/sync/status", headers=headers).status_code == 403
    assert client.post("/api/v1/calculo/campanha", headers=headers).status_code == 403
    assert client.get("/api/v1/auditoria/sessoes", headers=headers).status_code == 403


def test_change_password_blocks_idor():
    headers = _token("PADRAO", "10001")
    resp = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"novaSenha": "Strong@Password1", "matricula": "20002"},
    )
    assert resp.status_code == 403


def test_upload_rejects_invalid_extension_and_magic():
    headers = _token("MODERADOR", "90001")
    r_ext = client.post(
        "/api/v1/ingestion/upload?type=BaseDL",
        headers=headers,
        files={"file": ("malware.exe", b"MZ123", "application/octet-stream")},
    )
    assert r_ext.status_code == 400

    r_magic = client.post(
        "/api/v1/ingestion/upload?type=BaseDL",
        headers=headers,
        files={"file": ("fake.xlsx", b"not-a-zip-file", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert r_magic.status_code == 400


def test_bcrypt_cost_at_least_12():
    h = hash_password("Strong@Pass123")
    assert h.startswith("$2b$12$") or h.startswith("$2a$12$")


def test_json_log_formatter_includes_trace_fields():
    record = logging.LogRecord(
        name="backend.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="hello json",
        args=(),
        exc_info=None,
    )
    data = json.loads(JsonLogFormatter().format(record))
    assert data["message"] == "hello json"
    assert "trace_id" in data and "span_id" in data
