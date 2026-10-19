"""Validação do upload de planilhas: extensão, tamanho, assinatura do arquivo e nome seguro."""

import pytest
from fastapi.testclient import TestClient

from backend.core.security import create_access_token
from backend.main import app
from backend.routes import ingest

client = TestClient(app)
URL = "/api/v1/ingestion/upload?type=BaseDL"


class _ServicoFalso:
    chamadas = []

    def process_base_dl(self, task_id, contents):
        _ServicoFalso.chamadas.append((task_id, len(contents)))


@pytest.fixture(autouse=True)
def _servico_falso(monkeypatch):
    _ServicoFalso.chamadas = []
    monkeypatch.setattr(ingest, "SpreadsheetIngestService", _ServicoFalso)


def _headers(role="MODERADOR"):
    cargo = "Moderador" if role == "MODERADOR" else "Tecnico de Campo"
    token = create_access_token({"sub": "MOD00001", "nome": "Pessoa Ficticia", "cargo": cargo, "role": role})
    return {"Authorization": f"Bearer {token}"}


def _enviar(nome, conteudo, role="MODERADOR"):
    return client.post(URL, headers=_headers(role), files={"file": (nome, conteudo, "application/octet-stream")})


def test_csv_valido_e_aceito():
    r = _enviar("base.csv", b"a;b\n1;2\n")
    assert r.status_code == 200, r.text
    assert len(_ServicoFalso.chamadas) == 1


def test_xlsx_com_assinatura_de_zip_e_aceito():
    assert _enviar("base.xlsx", b"PK\x03\x04" + b"0" * 50).status_code == 200


def test_xls_com_assinatura_ole2_e_aceito():
    assert _enviar("base.xls", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"0" * 50).status_code == 200


@pytest.mark.parametrize("nome", ["malware.exe", "pagina.html", "dados.xlsm", "semextensao", "dados.csv.exe"])
def test_extensao_nao_permitida_e_recusada(nome):
    r = _enviar(nome, b"a;b\n1;2\n")
    assert r.status_code == 400
    assert not _ServicoFalso.chamadas


def test_xlsx_falso_e_recusado():
    assert _enviar("base.xlsx", b"isto nao e um zip").status_code == 400
    assert not _ServicoFalso.chamadas


def test_xls_falso_e_recusado():
    assert _enviar("base.xls", b"texto qualquer").status_code == 400


def test_csv_binario_e_recusado():
    assert _enviar("base.csv", b"a;b\x00\x01\x02").status_code == 400


def test_arquivo_vazio_e_recusado():
    assert _enviar("base.csv", b"").status_code == 400


def test_arquivo_acima_do_limite_e_recusado_com_413(monkeypatch):
    monkeypatch.setenv("UPLOAD_MAX_MB", "1")
    r = _enviar("grande.csv", b"a;b\n" + b"1;2\n" * (400 * 1024))
    assert r.status_code == 413
    assert not _ServicoFalso.chamadas


def test_arquivo_no_limite_e_aceito(monkeypatch):
    monkeypatch.setenv("UPLOAD_MAX_MB", "1")
    assert _enviar("limite.csv", b"x" * (1024 * 1024)).status_code == 200


def test_nome_do_arquivo_e_sanitizado_na_resposta():
    r = _enviar("../../etc/passwd\r\nINJECT.csv", b"a;b\n1;2\n")
    assert r.status_code == 200
    nome = r.json()["filename"]
    assert "/" not in nome and "\n" not in nome and "\r" not in nome and ".." not in nome


def test_valor_invalido_de_limite_usa_o_padrao(monkeypatch):
    monkeypatch.setenv("UPLOAD_MAX_MB", "abc")
    assert ingest._limite_upload_bytes() == 25 * 1024 * 1024


def test_sem_credencial_recebe_403():
    """A rota exige moderador ou chave de serviço; sem credencial a resposta é 403 (require_moderador_or_service_key)."""
    r = client.post(URL, files={"file": ("base.csv", b"a;b\n", "text/csv")})
    assert r.status_code == 403
    assert not _ServicoFalso.chamadas


def test_tecnico_nao_envia_planilha():
    assert _enviar("base.csv", b"a;b\n1;2\n", role="PADRAO").status_code == 403
