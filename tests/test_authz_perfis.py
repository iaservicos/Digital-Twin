"""
Testes de autorização por perfil, SEM banco de dados (o cursor é substituído por um dublê).

Regra de negócio validada:
- Gerente (e coordenador, administrador, moderador) enxerga TODA a operação, somente em leitura.
- Escrita em cadastros: somente MODERADOR (todos) ou SUPERVISOR identificado (a própria equipe).
- Técnico comum não cria contas nem altera cadastros.
"""

import os
import sys
from contextlib import contextmanager

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.main import app
from backend.core.security import create_access_token, has_full_visibility
from backend.routes import dashboard as dashboard_routes
from backend.routes import tecnicos as tecnicos_routes

client = TestClient(app)


class FakeCursor:
    """Dublê de cursor: registra o SQL executado e nunca devolve linhas."""

    def __init__(self):
        self.sql = []

    def execute(self, sql, params=None):
        self.sql.append(" ".join(str(sql).split()))

    def fetchone(self):
        return None

    def fetchall(self):
        return []


@pytest.fixture
def fake_cursor(monkeypatch):
    cur = FakeCursor()

    @contextmanager
    def _fake_get_db_cursor(commit=False):
        yield cur

    monkeypatch.setattr(tecnicos_routes, "get_db_cursor", _fake_get_db_cursor)
    monkeypatch.setattr(dashboard_routes, "get_db_cursor", _fake_get_db_cursor)
    return cur


def _headers(role, cargo="Cargo de Teste", user_id=900, sub="TESTE900"):
    token = create_access_token({"sub": sub, "id": user_id, "role": role, "cargo": cargo, "nome": "Usuario Teste"})
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.parametrize(
    "role,cargo,esperado",
    [
        ("MODERADOR", "", True),
        ("GERENTE", "", True),
        ("COORDENADOR", "", True),
        ("ADMIN", "", True),
        ("PADRAO", "Gerente Regional", True),
        ("PADRAO", "Coordenador de Campo", True),
        ("PADRAO", "Assistente Administrativo", False),
        ("SUPERVISOR", "Supervisor de Campo", False),
        ("PADRAO", "Tecnico de Campo", False),
        ("", "", False),
    ],
)
def test_visao_total_por_role_e_cargo(role, cargo, esperado):
    assert has_full_visibility({"role": role, "cargo": cargo}) is esperado


def test_gerente_le_todos_os_tecnicos_sem_filtro_de_equipe(fake_cursor):
    resp = client.get("/api/v1/tecnicos", headers=_headers("GERENTE", "Gerente de Operacoes"))
    assert resp.status_code == 200
    sql = fake_cursor.sql[-1]
    # Sem parâmetros (%s) = sem filtro por supervisor, base ou matrícula. O WHERE da subconsulta de bases não conta.
    assert "%s" not in sql, f"gerente deveria ver toda a operação, mas o SQL filtra: {sql}"


def test_tecnico_comum_le_apenas_o_proprio_cadastro(fake_cursor):
    resp = client.get("/api/v1/tecnicos", headers=_headers("PADRAO", "Tecnico de Campo"))
    assert resp.status_code == 200
    assert "UPPER(t.matricula) = %s" in fake_cursor.sql[-1]


def test_gerente_le_todas_as_bases(fake_cursor):
    resp = client.get("/api/v1/bases", headers=_headers("GERENTE", "Gerente de Operacoes"))
    assert resp.status_code == 200
    assert "%s" not in fake_cursor.sql[-1], "gerente deveria ver todas as bases"


def test_gerente_nao_cria_cadastros(fake_cursor):
    resp = client.post(
        "/api/v1/tecnicos",
        json={"matricula": "NOVO001", "primeiroNome": "Novo", "sobrenome": "Colaborador"},
        headers=_headers("GERENTE", "Gerente de Operacoes"),
    )
    assert resp.status_code == 403
    assert not any("INSERT" in s for s in fake_cursor.sql)


def test_tecnico_comum_nao_cria_conta_nem_define_senha(fake_cursor):
    """Antes da correção, quem não era supervisor caía no ramo 'livre' e criava contas com senha à escolha."""
    resp = client.post(
        "/api/v1/tecnicos",
        json={"matricula": "INVASOR01", "primeiroNome": "A", "sobrenome": "B", "senha": "Senha@Forte123", "idSupervisor": 1},
        headers=_headers("PADRAO", "Tecnico de Campo"),
    )
    assert resp.status_code == 403
    assert not any(("INSERT" in s) or ("UPDATE" in s) for s in fake_cursor.sql)


def test_gerente_nao_altera_nem_exclui_nem_redefine_senha(fake_cursor):
    h = _headers("GERENTE", "Gerente de Operacoes")
    assert client.put("/api/v1/tecnicos/1", json={"cargo": "Outro"}, headers=h).status_code == 403
    assert client.delete("/api/v1/tecnicos/1", headers=h).status_code == 403
    assert client.put("/api/v1/tecnicos/1/reset-senha", json={}, headers=h).status_code == 403
    assert not any(s.startswith(("UPDATE", "INSERT", "DELETE")) for s in fake_cursor.sql)


def test_gerente_nao_dispara_sincronizacao_nem_recalculo():
    h = _headers("GERENTE", "Gerente de Operacoes")
    assert client.post("/api/v1/sync", headers=h).status_code == 403
    assert client.post("/api/v1/calculo/campanha", headers=h).status_code == 403


def test_acesso_ao_painel_de_tecnico_gerente_vs_tecnico():
    gerente = {"role": "GERENTE", "cargo": "Gerente de Operacoes", "id": 900}
    assert dashboard_routes.validate_tecnico_access(5, gerente) is gerente

    proprio = {"role": "PADRAO", "cargo": "Tecnico de Campo", "id": 5}
    assert dashboard_routes.validate_tecnico_access(5, proprio) is proprio

    outro = {"role": "PADRAO", "cargo": "Tecnico de Campo", "id": 6}
    with pytest.raises(HTTPException) as exc:
        dashboard_routes.validate_tecnico_access(5, outro)
    assert exc.value.status_code == 403


# ---------------------------------------------------------------------------
# GET /supervisores e CPF: restritos à gestão
# ---------------------------------------------------------------------------

LINHA_SUPERVISOR = {
    "id_supervisor": 7, "matricula": "S0007", "nome_completo": "Supervisor Teste", "email": "sup@teste.com",
    "celular_corporativo": "000", "ativo": True, "role": "SUPERVISOR", "cpf": "111.222.333-44", "id_coordenador": None,
}
LINHA_TECNICO = {"id_tecnico": 5, "matricula": "T0005", "nome_completo": "Tecnico Teste", "cpf": "999.888.777-66"}


class CursorComLinhas(FakeCursor):
    """Devolve um supervisor na identificação do usuário e linhas fixas nas listagens."""

    def __init__(self, supervisor_logado=None, linhas_supervisores=(), linhas_tecnicos=()):
        super().__init__()
        self.supervisor_logado = supervisor_logado
        self.linhas_supervisores = list(linhas_supervisores)
        self.linhas_tecnicos = list(linhas_tecnicos)

    def fetchone(self):
        ultimo = self.sql[-1] if self.sql else ""
        if "FROM tb_supervisor" in ultimo and "WHERE UPPER" in ultimo:
            return self.supervisor_logado
        return None

    def fetchall(self):
        ultimo = self.sql[-1] if self.sql else ""
        if "FROM tb_supervisor" in ultimo and "ORDER BY nome_completo" in ultimo:
            return self.linhas_supervisores
        if "FROM tb_tecnico t" in ultimo:
            return self.linhas_tecnicos
        return []


@pytest.fixture
def cursor_com_linhas(monkeypatch):
    def _instalar(**kwargs):
        cur = CursorComLinhas(**kwargs)

        @contextmanager
        def _fake(commit=False):
            yield cur

        monkeypatch.setattr(tecnicos_routes, "get_db_cursor", _fake)
        return cur

    return _instalar


def test_tecnico_comum_nao_lista_supervisores(cursor_com_linhas):
    cursor_com_linhas(linhas_supervisores=[LINHA_SUPERVISOR])
    resp = client.get("/api/v1/supervisores", headers=_headers("PADRAO", "Tecnico de Campo"))
    assert resp.status_code == 403


def test_gerente_lista_supervisores_sem_cpf(cursor_com_linhas):
    cursor_com_linhas(linhas_supervisores=[LINHA_SUPERVISOR])
    resp = client.get("/api/v1/supervisores", headers=_headers("GERENTE", "Gerente de Operacoes"))
    assert resp.status_code == 200
    corpo = resp.json()
    assert corpo[0]["nomeCompleto"] == "Supervisor Teste"
    assert corpo[0]["cpf"] is None


def test_moderador_lista_supervisores_com_cpf(cursor_com_linhas):
    cursor_com_linhas(linhas_supervisores=[LINHA_SUPERVISOR])
    resp = client.get("/api/v1/supervisores", headers=_headers("MODERADOR", "Moderador"))
    assert resp.status_code == 200
    assert resp.json()[0]["cpf"] == "111.222.333-44"


def test_supervisor_identificado_lista_supervisores_sem_cpf(cursor_com_linhas):
    cursor_com_linhas(
        supervisor_logado={"id_supervisor": 7, "matricula": "S0007", "nome_completo": "Supervisor Teste"},
        linhas_supervisores=[LINHA_SUPERVISOR],
    )
    resp = client.get("/api/v1/supervisores", headers=_headers("SUPERVISOR", "Supervisor de Campo", sub="S0007"))
    assert resp.status_code == 200
    assert resp.json()[0]["cpf"] is None


def test_cpf_dos_tecnicos_so_para_moderador_e_supervisor(cursor_com_linhas):
    cursor_com_linhas(linhas_tecnicos=[LINHA_TECNICO])
    gerente = client.get("/api/v1/tecnicos", headers=_headers("GERENTE", "Gerente de Operacoes")).json()
    assert gerente[0]["nomeCompleto"] == "Tecnico Teste"
    assert gerente[0]["cpf"] is None

    cursor_com_linhas(linhas_tecnicos=[LINHA_TECNICO])
    moderador = client.get("/api/v1/tecnicos", headers=_headers("MODERADOR", "Moderador")).json()
    assert moderador[0]["cpf"] == "999.888.777-66"
