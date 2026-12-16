import hashlib
import os
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend_python.core.security import hash_password
from backend_python.main import app as backend_app


REPO_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = REPO_ROOT / "frontend_react"
BACKEND_ROUTES = REPO_ROOT / "backend_python" / "routes"
VERCEL_ROUTES = FRONTEND_DIR / "api" / "routes"


def test_vercel_api_imports_without_backend_python():
    """Simula o runtime serverless da Vercel (cwd=frontend_react/, sem backend_python no sys.path)."""
    script = (
        "import sys; "
        "sys.path = [p for p in sys.path if 'Digital-Twin' not in p or 'frontend_react' in p]; "
        "sys.path.insert(0, 'api'); "
        "import index; "
        "from routes import tecnicos; "
        "helper = tecnicos._import_cadastros_export_helper(); "
        "assert helper is not None; "
        "paths = [r.path for r in index.app.routes]; "
        "assert '/api/v1/auth/login' in paths; "
        "print('VERCEL_IMPORT_OK', len(paths))"
    )
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(FRONTEND_DIR),
        env={**os.environ, "PYTHONPATH": ""},
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"Vercel import failed:\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}"
    assert "VERCEL_IMPORT_OK" in proc.stdout


def test_synced_routes_parity_sha256():
    """Garante paridade exata entre rotas espelhadas de backend_python e frontend_react/api."""
    synced_files = [
        "auth.py",
        "campanhas.py",
        "tecnicos.py",
        "alertas.py",
        "dashboard.py",
        "dashboard_helpers.py",
        "export_ranking_helper.py",
        "cadastros_irregulares_export_helper.py",
    ]
    for filename in synced_files:
        src_hash = hashlib.sha256((BACKEND_ROUTES / filename).read_bytes()).hexdigest()
        dst_hash = hashlib.sha256((VERCEL_ROUTES / filename).read_bytes()).hexdigest()
        assert src_hash == dst_hash, f"Divergência de paridade em {filename}: {src_hash} != {dst_hash}"


def test_login_endpoint_returns_200_with_mock_db_user():
    """Valida que /api/v1/auth/login autentica um colaborador válido sem erro 500."""
    pwd_hash = hash_password("Teste@123")

    class _FakeCursor:
        def __init__(self):
            self._rows = []

        def execute(self, sql, params=None):
            if "FROM tb_tecnico" in sql:
                self._rows = [
                    {
                        "id_tecnico": 1,
                        "matricula": "TEC999",
                        "nome_completo": "TECNICO TESTE",
                        "cargo": "Técnico de Campo",
                        "role": "PADRAO",
                        "senha": pwd_hash,
                        "is_primeiro_acesso": False,
                        "ativo": True,
                        "ct_bases": [],
                    }
                ]
            elif "INSERT INTO tb_sessao_acesso" in sql:
                self._rows = [{"id_sessao": "00000000-0000-0000-0000-000000000001"}]
            else:
                self._rows = []

        def fetchone(self):
            return self._rows[0] if self._rows else None

    @contextmanager
    def _fake_cursor(commit=False):
        yield _FakeCursor()

    with patch("backend_python.routes.auth.get_db_cursor", _fake_cursor), patch(
        "backend_python.core.config.JWT_SECRET", "dGVzdGVfc2VjcmV0X2NoYXZlX2Jhc2U2NF9wYXJhX3Rlc3Rlc19kZV9hdXRoX2hzMzg0"
    ):
        client = TestClient(backend_app)
        resp = client.post("/api/v1/auth/login", json={"matricula": "TEC999", "senha": "Teste@123"})

    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["role"] == "PADRAO"
    assert body["accessToken"]
