"""
Configuração comum dos testes.

O pipeline de CI não tem `.env`. Sem JWT_SECRET não é possível gerar nem validar tokens, e os testes de
autorização falhariam. A chave abaixo é só de TESTE (não é segredo e não deve ser usada fora dos testes).
"""

import base64
import os

import pytest

if not os.environ.get("JWT_SECRET"):
    os.environ["JWT_SECRET"] = base64.b64encode(
        b"chave-de-teste-nao-usar-em-producao-0123456789abcdef0123456789"
    ).decode()


@pytest.fixture(autouse=True)
def _isolar_limitador_de_login():
    """
    O limitador de login guarda estado em memória, por processo, e todos os testes chegam do mesmo IP.
    Sem limpar, as falhas de um teste fazem o seguinte receber 429. Cada teste começa com o estado vazio.
    """
    try:
        from backend.routes import auth

        limitador = getattr(auth, "login_limiter", None)
    except Exception:
        limitador = None
    if limitador is not None:
        limitador.ip_failures.clear()
        limitador.matricula_failures.clear()
    yield


SENHA_SUPERVISOR_FICTICIO = "Brilha@123"


@pytest.fixture
def supervisor_ficticio():
    """
    Supervisor e base FICTÍCIOS criados no banco para o teste e removidos no fim. Os testes não dependem
    de pessoas nem de dados reais do ambiente. Só use com `requires_db` (exige banco acessível).
    """
    import time

    from backend.core.database import get_db_cursor
    from backend.core.security import hash_password

    suf = str(int(time.time() * 1000))[-9:]
    matricula, base = f"SUP{suf}", f"CT{suf}"
    with get_db_cursor(commit=True) as cur:
        cur.execute(
            """INSERT INTO tb_supervisor (matricula, nome_completo, senha, role, ativo, is_primeiro_acesso)
               VALUES (%s, 'Supervisor Ficticio', %s, 'SUPERVISOR', true, true) RETURNING id_supervisor""",
            (matricula, hash_password(SENHA_SUPERVISOR_FICTICIO)),
        )
        id_sup = cur.fetchone()["id_supervisor"]
        cur.execute(
            "INSERT INTO tb_base_atp (ct_codigo, nome_atp, id_supervisor) VALUES (%s, 'Base Ficticia', %s)",
            (base, id_sup),
        )
    try:
        yield {"matricula": matricula, "senha": SENHA_SUPERVISOR_FICTICIO, "base": base, "id": id_sup}
    finally:
        with get_db_cursor(commit=True) as cur:
            cur.execute("DELETE FROM tb_tecnico WHERE matricula LIKE 'TEST%%' AND id_tecnico IN (SELECT id_tecnico FROM tb_tecnico_base WHERE ct_codigo = %s)", (base,))
            cur.execute("DELETE FROM tb_base_atp WHERE ct_codigo = %s", (base,))
            cur.execute("DELETE FROM tb_supervisor WHERE id_supervisor = %s", (id_sup,))
