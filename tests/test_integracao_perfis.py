"""
Teste de integração ponta a ponta dos perfis, com PostgreSQL REAL e logins reais.

NÃO roda por padrão (nem no CI). Para executar, aponte para um PostgreSQL LOCAL e descartável, com as migrações
aplicadas (`python -m backend.database.migrate`), e defina RUN_INTEGRATION_DB=1:

    DB_HOST=127.0.0.1 DB_PORT=15432 DB_NAME=dt DB_USER=postgres DB_PASSWORD=... RUN_INTEGRATION_DB=1 pytest tests/test_integracao_perfis.py

Por segurança, o teste se recusa a rodar contra um host que não seja local.
"""

import os
import sys
import time

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.core import config
from backend.core.database import get_db_cursor
from backend.core.security import hash_password
from backend.main import app

# Só roda contra banco descartável: local, ou o host do serviço do CI informado de forma explícita.
_LOCAL = config.POSTGRES_HOST in ("localhost", "127.0.0.1", "::1") or (
    bool(os.getenv("INTEGRATION_DB_ALLOW_HOST"))
    and config.POSTGRES_HOST == os.getenv("INTEGRATION_DB_ALLOW_HOST")
)

pytestmark = pytest.mark.skipif(
    not (os.getenv("RUN_INTEGRATION_DB") == "1" and _LOCAL),
    reason="Defina RUN_INTEGRATION_DB=1 e aponte para um PostgreSQL local e descartável (ou INTEGRATION_DB_ALLOW_HOST).",
)

client = TestClient(app)
SENHA = "Senha@Forte123"


def _login(matricula, senha=SENHA):
    resp = client.post("/api/v1/auth/login", json={"matricula": matricula, "senha": senha})
    assert resp.status_code == 200, f"login de {matricula} falhou: {resp.status_code} {resp.text}"
    corpo = resp.json()
    return {"Authorization": f"Bearer {corpo['accessToken']}"}, corpo


def test_perfis_ponta_a_ponta_com_banco_real():
    suf = str(int(time.time()))
    mat_mod, mat_tec, mat_ger = f"M{suf}", f"T{suf}", f"G{suf}"
    criados = [mat_mod, mat_tec, mat_ger]
    try:
        # moderador semeado direto no banco (como o de produção, em tb_usuario)
        with get_db_cursor(commit=True) as cur:
            cur.execute(
                """INSERT INTO tb_usuario (matricula, senha_hash, nome_completo, perfil_acesso, nivel_organizacional, ativo, is_primeiro_acesso)
                   VALUES (%s, %s, 'Moderador Teste', 'MODERADOR'::enum_perfil_acesso, 'TECNICO'::enum_nivel_organizacional, true, false)""",
                (mat_mod, hash_password(SENHA)),
            )
        h_mod, login_mod = _login(mat_mod)
        assert login_mod["role"] == "MODERADOR"

        # o moderador cadastra um técnico e um gerente (perfil GERENTE passa pelo enum da V89)
        r = client.post("/api/v1/tecnicos", headers=h_mod, json={
            "matricula": mat_tec, "primeiroNome": "Tecnico", "sobrenome": "Teste", "cargo": "Tecnico de Campo",
            "role": "PADRAO", "cpf": "123.456.789-00", "senha": SENHA})
        assert r.status_code == 200, r.text
        id_tec = r.json()["idTecnico"]
        r = client.post("/api/v1/tecnicos", headers=h_mod, json={
            "matricula": mat_ger, "primeiroNome": "Gerente", "sobrenome": "Teste", "cargo": "Gerente de Operacoes",
            "role": "GERENTE", "senha": SENHA})
        assert r.status_code == 200, r.text
        id_ger = r.json()["idTecnico"]

        h_ger, login_ger = _login(mat_ger)
        h_tec, login_tec = _login(mat_tec)
        assert login_ger["role"] == "GERENTE"
        assert login_tec["role"] == "PADRAO"

        # --- gerente: vê toda a operação, sem CPF ---
        lista_ger = client.get("/api/v1/tecnicos", headers=h_ger).json()
        mats = {t["matricula"] for t in lista_ger}
        assert {mat_tec, mat_ger} <= mats, "gerente deveria ver todos os colaboradores"
        assert all(t["cpf"] is None for t in lista_ger), "gerente não deve receber CPF"
        lista_mod = client.get("/api/v1/tecnicos", headers=h_mod).json()
        assert next(t for t in lista_mod if t["matricula"] == mat_tec)["cpf"] == "123.456.789-00"
        assert client.get("/api/v1/bases", headers=h_ger).status_code == 200
        assert client.get("/api/v1/supervisores", headers=h_ger).status_code == 200
        assert client.get(f"/api/v1/dashboard/tecnico/{id_tec}/pecas", headers=h_ger).status_code not in (401, 403)

        # --- gerente: nenhuma escrita ---
        tentativa = f"X{suf}"
        criados.append(tentativa)
        assert client.post("/api/v1/tecnicos", headers=h_ger, json={"matricula": tentativa, "primeiroNome": "A", "sobrenome": "B"}).status_code == 403
        assert client.put(f"/api/v1/tecnicos/{id_tec}", headers=h_ger, json={"cargo": "Outro"}).status_code == 403
        assert client.delete(f"/api/v1/tecnicos/{id_tec}", headers=h_ger).status_code == 403
        assert client.put(f"/api/v1/tecnicos/{id_tec}/reset-senha", headers=h_ger, json={}).status_code == 403
        assert client.post("/api/v1/sync", headers=h_ger).status_code == 403
        with get_db_cursor() as cur:
            cur.execute("SELECT 1 FROM tb_tecnico WHERE matricula = %s", (tentativa,))
            assert cur.fetchone() is None, "o gerente não pode ter criado cadastro"

        # --- técnico comum: ataque de sobrescrita da senha do moderador (a falha crítica corrigida) ---
        r = client.post("/api/v1/tecnicos", headers=h_tec, json={
            "matricula": mat_mod, "primeiroNome": "Invasor", "sobrenome": "X", "senha": "Hacker@1234", "idSupervisor": 1})
        assert r.status_code == 403
        _login(mat_mod)  # o moderador continua entrando com a senha ORIGINAL
        assert client.post("/api/v1/auth/login", json={"matricula": mat_mod, "senha": "Hacker@1234"}).status_code == 401

        # --- técnico comum: sem acesso à lista de supervisores nem aos dados de outro técnico ---
        assert client.get("/api/v1/supervisores", headers=h_tec).status_code == 403
        assert client.get(f"/api/v1/dashboard/tecnico/{id_ger}/pecas", headers=h_tec).status_code == 403
        assert client.get(f"/api/v1/dashboard/tecnico/{id_tec}/pecas", headers=h_tec).status_code not in (401, 403)
    finally:
        with get_db_cursor(commit=True) as cur:
            cur.execute("DELETE FROM tb_tecnico WHERE matricula = ANY(%s)", (criados,))
            cur.execute("DELETE FROM tb_usuario WHERE matricula = ANY(%s)", (criados,))


def test_criar_primeiro_moderador_pelo_script():
    from backend.database.criar_moderador import ModeradorJaExiste, criar_moderador, main

    mat = f"PM{int(time.time())}"
    try:
        criar_moderador(mat, "Primeiro Moderador Teste", SENHA)
        _, corpo = _login(mat, SENHA)
        assert corpo["role"] == "MODERADOR"
        assert corpo["primeiroAcesso"] is True
        with pytest.raises(ModeradorJaExiste):
            criar_moderador(mat, "Outro Nome", "Outra@Senha123")
        _login(mat, SENHA)  # a senha original segue valendo
        with pytest.raises(Exception):
            criar_moderador(f"{mat}x", "Senha Fraca", "fraca")
        os.environ.pop("MODERADOR_SENHA", None)
        assert main(["--matricula", f"{mat}y", "--nome", "Sem Senha"]) == 2
    finally:
        with get_db_cursor(commit=True) as cur:
            cur.execute("DELETE FROM tb_usuario WHERE matricula LIKE %s", (f"{mat}%",))


def test_moderador_nao_conta_como_participante_da_campanha():
    """O moderador faz a gestão do sistema e não atende chamados: fica fora do total de participantes."""
    suf = str(int(time.time()))
    mat_mod, mat_tec = f"CM{suf}", f"CT{suf}"
    id_camp = None
    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute("UPDATE tb_campanha SET ativa = false WHERE ativa = true")
            cur.execute(
                "INSERT INTO tb_campanha (data_inicio, data_fim, ativa, duracao_meses) "
                "VALUES (CURRENT_DATE - 1, CURRENT_DATE + 10, true, 1) RETURNING id_campanha"
            )
            id_camp = cur.fetchone()["id_campanha"]
            cur.execute(
                """INSERT INTO tb_usuario (matricula, senha_hash, nome_completo, perfil_acesso, nivel_organizacional, ativo, is_primeiro_acesso)
                   VALUES (%s, %s, 'Moderador Teste', 'MODERADOR'::enum_perfil_acesso, 'TI'::enum_nivel_organizacional, true, false)""",
                (mat_mod, hash_password(SENHA)),
            )
        h_mod, _ = _login(mat_mod)
        for mat, role in ((mat_mod, "MODERADOR"), (mat_tec, "PADRAO")):
            r = client.post("/api/v1/tecnicos", headers=h_mod, json={
                "matricula": mat, "primeiroNome": "Pessoa", "sobrenome": mat, "cargo": "Teste", "role": role, "senha": SENHA})
            assert r.status_code == 200, r.text
        with get_db_cursor(commit=True) as cur:
            cur.execute("UPDATE tb_tecnico SET fl_validado = true WHERE matricula = ANY(%s)", ([mat_mod, mat_tec],))
            cur.execute("SELECT count(*) AS n FROM tb_tecnico WHERE fl_validado = true AND UPPER(COALESCE(role,'')) <> 'MODERADOR'")
            esperado = cur.fetchone()["n"]
        resp = client.get("/api/v1/campanha/ativa", headers=h_mod)
        assert resp.status_code == 200, resp.text
        assert resp.json()["totalParticipantes"] == esperado
        with get_db_cursor() as cur:
            cur.execute("SELECT count(*) AS n FROM tb_tecnico WHERE fl_validado = true")
            assert cur.fetchone()["n"] == esperado + 1, "o moderador validado existe, mas fica fora da contagem"
    finally:
        with get_db_cursor(commit=True) as cur:
            if id_camp:
                cur.execute("DELETE FROM tb_campanha WHERE id_campanha = %s", (id_camp,))
            cur.execute("DELETE FROM tb_tecnico WHERE matricula = ANY(%s)", ([mat_mod, mat_tec],))
            cur.execute("DELETE FROM tb_usuario WHERE matricula = ANY(%s)", ([mat_mod, mat_tec],))
