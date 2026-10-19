"""
Suíte unificada de testes de regressão da API Digital Twin (Brilha+).
Cobre:
1. Autenticação e primeiro acesso
2. Normalização de senhas padrão
3. Validação de matrícula duplicada
4. Criação, ping e encerramento de sessão
5. Restrição de acesso à auditoria para não-moderadores
"""

import os
import sys
import pytest
from fastapi.testclient import TestClient

# Adiciona o caminho raiz ao sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend.main import app
from backend.core.security import create_access_token


client = TestClient(app)

def check_db_connection() -> bool:
    """Verifica se há conectividade ativa com o banco PostgreSQL no ambiente atual."""
    try:
        from backend.core.database import get_db_cursor
        with get_db_cursor() as cur:
            cur.execute("SELECT 1;")
            return True
    except Exception:
        return False

HAS_DB = check_db_connection()
requires_db = pytest.mark.skipif(not HAS_DB, reason="Banco de dados indisponível (isolamento unitário CI/CD)")


@requires_db
def test_auth_login_tecnico_primeiro_acesso(supervisor_ficticio):
    """Valida login com primeiro acesso pendente (supervisor fictício criado pelo teste)."""
    resp = client.post("/api/v1/auth/login", json={
        "matricula": supervisor_ficticio["matricula"],
        "senha": supervisor_ficticio["senha"]
    })
    assert resp.status_code == 200, f"Falha no login: {resp.text}"
    data = resp.json()
    assert data["primeiroAcesso"] is True
    assert "nome" in data and len(data["nome"]) > 0
    assert "accessToken" in data


@requires_db
def test_cadastro_senha_padrao_e_duplicidade(supervisor_ficticio):
    """Valida cadastro de colaborador, normalização de senha e bloqueio de matrícula duplicada."""
    # Login para obter token
    login_resp = client.post("/api/v1/auth/login", json={
        "matricula": supervisor_ficticio["matricula"],
        "senha": supervisor_ficticio["senha"]
    })
    token = login_resp.json()["accessToken"]
    headers = {"Authorization": f"Bearer {token}"}

    import random
    test_mat = f"TEST{random.randint(10000, 99999)}"

    # Cadastro inicial com base ATP autorizada do supervisor
    create_resp = client.post("/api/v1/tecnicos", json={
        "matricula": test_mat,
        "nomeCompleto": "Técnico Teste Automatizado",
        "codigoBaseAtp": supervisor_ficticio["base"],
        "senha": "brilha123",
        "cargo": "Técnico de Testes",
        "role": "PADRAO"
    }, headers=headers)
    assert create_resp.status_code == 200, f"Erro ao cadastrar: {create_resp.text}"

    # Duplicidade
    dup_resp = client.post("/api/v1/tecnicos", json={
        "matricula": test_mat,
        "nomeCompleto": "Outro Técnico Duplicado",
        "codigoBaseAtp": supervisor_ficticio["base"],
        "senha": "Brilha@123"
    }, headers=headers)
    assert dup_resp.status_code == 400
    assert "Já existe um colaborador cadastrado com a matrícula" in dup_resp.json()["detail"]

    # Valida que supervisor não pode deletar (apenas moderador tem permissão de delete)
    test_id = create_resp.json().get("idTecnico")
    if test_id:
        del_resp = client.delete(f"/api/v1/tecnicos/{test_id}", headers=headers)
        assert del_resp.status_code == 403


@requires_db
def test_sessao_e_auditoria(supervisor_ficticio):
    """Valida ciclo completo de sessão e restrição de acesso a não-moderadores."""
    # 1. Login e sessão
    resp_login = client.post("/api/v1/auth/login", json={
        "matricula": supervisor_ficticio["matricula"],
        "senha": supervisor_ficticio["senha"]
    }, headers={"User-Agent": "Pytest/TestRunner"})
    assert resp_login.status_code == 200
    id_sessao = resp_login.json().get("idSessao")
    user_token = resp_login.json().get("accessToken")
    assert id_sessao is not None

    # 2. Ping com autenticação
    resp_ping = client.post(
        "/api/v1/auth/session/ping", 
        json={"idSessao": id_sessao},
        headers={"Authorization": f"Bearer {user_token}"}
    )
    assert resp_ping.status_code == 200
    assert resp_ping.json().get("ok") is True

    # 3. Não-moderador bloqueado com 403
    resp_forbidden = client.get("/api/v1/auditoria/sessoes", headers={"Authorization": f"Bearer {user_token}"})
    assert resp_forbidden.status_code == 403

    # 4. Moderador com permissão (MOD00001)
    moderador_token = create_access_token({
        "sub": "MOD00001",
        "nome": "Moderador Ficticio",
        "cargo": "Moderador",
        "role": "MODERADOR"
    })
    resp_audit = client.get("/api/v1/auditoria/sessoes", headers={"Authorization": f"Bearer {moderador_token}"})
    assert resp_audit.status_code == 200
    audit_data = resp_audit.json()
    assert audit_data["kpis"]["usuariosOnlineAgora"] >= 1

    # 5. Encerramento de sessão
    resp_end = client.post("/api/v1/auth/session/end", json={"idSessao": id_sessao})
    assert resp_end.status_code == 200


def test_diagnostic_protegido_e_sanitizado():
    """Valida que /api/v1/diagnostic exige moderador e não vaza credenciais."""
    # 1. Sem autenticação deve retornar 401 ou 403
    resp_anon = client.get("/api/v1/diagnostic")
    assert resp_anon.status_code in (401, 403)

    # 2. Usuário padrão (não moderador) deve retornar 403
    normal_token = create_access_token({
        "sub": "TEC_TEST_001",
        "nome": "Técnico Teste QA",
        "cargo": "Técnico",
        "role": "PADRAO"
    })
    resp_normal = client.get("/api/v1/diagnostic", headers={"Authorization": f"Bearer {normal_token}"})
    assert resp_normal.status_code == 403

    # 3. Moderador fictício (MOD00001) deve acessar com sucesso
    moderador_token = create_access_token({
        "sub": "MOD00001",
        "nome": "Moderador Ficticio",
        "cargo": "Moderador",
        "role": "MODERADOR"
    })
    resp_mod = client.get("/api/v1/diagnostic", headers={"Authorization": f"Bearer {moderador_token}"})
    assert resp_mod.status_code == 200
    diag_data = resp_mod.json()
    assert "status" in diag_data
    assert "postgres" in diag_data
    # Garante que não há vazamento de credenciais na resposta sanitizada
    resp_text = resp_mod.text.lower()
    assert "password" not in resp_text
    assert "senha" not in resp_text
    assert "dapi" not in resp_text  # Não vaza token Databricks


def test_rotas_ingestao_autenticacao_e_rbac():
    """Valida que rotas de ingestão (/sync/status, /sync, etc.) exigem MODERADOR ou X-API-Key."""
    # 1. Sem autenticação -> 401 ou 403
    resp_anon_status = client.get("/api/v1/sync/status")
    assert resp_anon_status.status_code in (401, 403)

    # 2. Usuário padrão -> 403
    normal_token = create_access_token({
        "sub": "TEC_TEST_001",
        "nome": "Técnico Teste QA",
        "cargo": "Técnico",
        "role": "PADRAO"
    })
    resp_forbidden = client.get("/api/v1/sync/status", headers={"Authorization": f"Bearer {normal_token}"})
    assert resp_forbidden.status_code == 403

    # 3. Moderador tem permissão -> 200
    moderador_token = create_access_token({
        "sub": "MOD00001",
        "nome": "Moderador Ficticio",
        "cargo": "Moderador",
        "role": "MODERADOR"
    })
    resp_mod = client.get("/api/v1/sync/status", headers={"Authorization": f"Bearer {moderador_token}"})
    assert resp_mod.status_code == 200
    assert "status" in resp_mod.json()

    # 4. Chave de serviço X-API-Key (quando configurada)
    try:
        import backend.core.config as config
    except ImportError:
        import core.config as config
    original_key = config.DATA_INGEST_API_KEY
    try:
        config.DATA_INGEST_API_KEY = "test-secret-key-999"
        # Chave errada -> 401 ou 403
        resp_bad_key = client.get("/api/v1/sync/status", headers={"X-API-Key": "wrong-key"})
        assert resp_bad_key.status_code in (401, 403)

        # Chave correta -> 200
        resp_good_key = client.get("/api/v1/sync/status", headers={"X-API-Key": "test-secret-key-999"})
        assert resp_good_key.status_code == 200
        assert "status" in resp_good_key.json()
    finally:
        config.DATA_INGEST_API_KEY = original_key


def test_matricula_sem_role_nao_tem_privilegio_automatico():
    """Valida que privilégio de moderador decorre estritamente da role/cargo, não da matrícula fixa no código."""
    # 1. Token com sub MOD00001 mas SEM role de moderador DEVE SER BLOQUEADO (403)
    fake_mod_token = create_access_token({
        "sub": "MOD00001",
        "nome": "Moderador Ficticio",
        "cargo": "Técnico de Campo",
        "role": "PADRAO"
    })
    resp_diag = client.get("/api/v1/diagnostic", headers={"Authorization": f"Bearer {fake_mod_token}"})
    assert resp_diag.status_code == 403, "Sem role/cargo de MODERADOR, a matrícula MOD00001 não deve ter privilégio automático"

    resp_audit = client.get("/api/v1/auditoria/sessoes", headers={"Authorization": f"Bearer {fake_mod_token}"})
    assert resp_audit.status_code == 403

    # 2. Token com role MODERADOR oficial DEVE ACESSAR (200)
    real_mod_token = create_access_token({
        "sub": "MOD00001",
        "nome": "Moderador Ficticio",
        "cargo": "Moderador",
        "role": "MODERADOR"
    })
    resp_diag_ok = client.get("/api/v1/diagnostic", headers={"Authorization": f"Bearer {real_mod_token}"})
    assert resp_diag_ok.status_code == 200


def test_sync_abort_endpoint():
    """Valida que o endpoint POST /api/v1/sync/status/abort reseta o tracker com autenticação."""
    # 1. Sem autenticação -> 401 ou 403
    resp_anon = client.post("/api/v1/sync/status/abort", json={"error": "Cancelado"})
    assert resp_anon.status_code in (401, 403)

    # 2. Moderador -> 200 e status aborted
    moderador_token = create_access_token({
        "sub": "MOD00001",
        "nome": "Moderador Ficticio",
        "cargo": "Moderador",
        "role": "MODERADOR"
    })
    resp_mod = client.post(
        "/api/v1/sync/status/abort",
        json={"error": "Erro simulado no frontend"},
        headers={"Authorization": f"Bearer {moderador_token}"}
    )
    assert resp_mod.status_code == 200
    data = resp_mod.json()
    assert data["status"] == "aborted"
    assert data["tracker"]["status"] == "idle"


def test_rotas_fechadas_sem_autenticacao_401():
    """Valida que todas as rotas operacionais e analíticas exigem token (401) e apenas health e version são públicas."""
    # 1. Rotas públicas permitidas
    assert client.get("/health").status_code == 200
    assert client.get("/api/v1/health").status_code == 200
    assert client.get("/dashboard/version").status_code == 200
    assert client.get("/api/v1/dashboard/version").status_code == 200

    # 2. Rotas analíticas e de negócio protegidas (devem retornar 401 sem token)
    rotas_protegidas = [
        "/api/v1/dashboard/ranking",
        "/api/v1/dashboard/tecnico/1/pecas",
        "/api/v1/dashboard/tecnico/1/sla-perdidos",
        "/api/v1/dashboard/tecnico/1/sla-segmentos",
        "/api/v1/dashboard/tecnico/1/perdas",
        "/api/v1/dashboard/tecnico/1/perdas-semanais",
        "/api/v1/dashboard/tecnico/1/reincidentes-semanais",
        "/api/v1/dashboard/tecnico/1/pecas-distribuicao",
        "/api/v1/dashboard/tecnico/1/reincidentes",
        "/api/v1/dashboard/tecnico/1/chamados",
        "/api/v1/dashboard/chamados-sem-tecnico",
        "/api/v1/campanha/ativa",
        "/api/v1/campanha/todas",
        "/api/v1/regras",
        "/api/v1/regras/1/faixas",
        "/api/v1/supervisores",
        "/api/v1/bases",
        "/api/v1/foto-perfil/75942",
        "/api/v1/auth/session/ping",
        "/api/v1/auth/verificar-tecnico",
        "/api/v1/auth/vincular-matricula"
    ]
    for r in rotas_protegidas:
        res = client.get(r) if "auth" not in r else client.post(r, json={})
        assert res.status_code in (401, 403), f"Rota {r} deveria exigir autenticação, mas retornou {res.status_code}"


@requires_db
def test_idor_protecao_tecnico_403():
    """Valida que técnico PADRAO só pode consultar seus próprios indicadores (IDOR bloqueado com 403)."""
    # Token de técnico de testes sintético
    tec_token = create_access_token({
        "sub": "TEC_TEST_001",
        "id": 10,
        "nome": "Técnico Teste QA",
        "cargo": "Técnico de Campo",
        "role": "PADRAO"
    })
    headers_tec = {"Authorization": f"Bearer {tec_token}"}

    # Tentativa de IDOR: técnico 10 consultando dados do técnico 99 -> 403 FORBIDDEN
    resp_idor = client.get("/api/v1/dashboard/tecnico/99/pecas", headers=headers_tec)
    assert resp_idor.status_code == 403, f"Deveria bloquear IDOR com 403, retornou: {resp_idor.status_code}"
    assert "você não tem permissão para visualizar indicadores de outro técnico" in resp_idor.json()["detail"]

    # Consulta ao seu próprio ID (10) -> permitido
    resp_proprio = client.get("/api/v1/dashboard/tecnico/10/pecas", headers=headers_tec)
    assert resp_proprio.status_code == 200

    # Moderador tem visão global -> permitido para qualquer técnico
    mod_token = create_access_token({
        "sub": "MOD00001",
        "id": 1,
        "nome": "Moderador Ficticio",
        "cargo": "Moderador",
        "role": "MODERADOR"
    })
    resp_mod = client.get("/api/v1/dashboard/tecnico/99/pecas", headers={"Authorization": f"Bearer {mod_token}"})
    assert resp_mod.status_code == 200


def test_foto_perfil_escrita_anonima_e_idor():
    """Valida que escrita em foto de perfil exige token (401) e impede que técnico altere foto de outrem (403)."""
    # 1. Anônimo -> 401
    resp_anon = client.put("/api/v1/foto-perfil/75942", json={"foto": "data:image/png;base64,abc"})
    assert resp_anon.status_code == 401

    # 2. Técnico de testes tentando alterar foto do moderador (MOD00001) -> 403
    tec_token = create_access_token({
        "sub": "TEC_TEST_001",
        "id": 10,
        "nome": "Técnico Teste QA",
        "cargo": "Técnico de Campo",
        "role": "PADRAO"
    })
    resp_idor = client.put(
        "/api/v1/foto-perfil/MOD00001", 
        json={"foto": "data:image/png;base64,hack"},
        headers={"Authorization": f"Bearer {tec_token}"}
    )
    assert resp_idor.status_code == 403
    assert "você não tem permissão para alterar a foto de outro usuário" in resp_idor.json()["detail"]


@requires_db
def test_login_rate_limiting_429():
    """Valida rate limiting de 5 tentativas por minuto no endpoint /auth/login."""
    import time
    fake_mat = f"RATE_TEST_{int(time.time())}"
    
    # 5 tentativas erradas permitidas (retornam 401)
    for _ in range(5):
        resp = client.post("/api/v1/auth/login", json={"matricula": fake_mat, "senha": "WrongPassword!"})
        assert resp.status_code == 401

    # A 6ª tentativa consecutiva deve ser bloqueada com 429 Too Many Requests
    resp_blocked = client.post("/api/v1/auth/login", json={"matricula": fake_mat, "senha": "WrongPassword!"})
    assert resp_blocked.status_code == 429
    assert "Muitas tentativas" in resp_blocked.json()["detail"]
    assert "Retry-After" in resp_blocked.headers


def test_dual_db_env_vars_and_sslmode():
    """Valida que config.py suporta variáveis corporativas DB_* e POSTGRES_* intercambiáveis."""
    from backend.core import config
    assert hasattr(config, "POSTGRES_HOST")
    assert hasattr(config, "POSTGRES_PORT")
    assert hasattr(config, "POSTGRES_DB")
    assert hasattr(config, "POSTGRES_USER")
    assert hasattr(config, "POSTGRES_PASSWORD")
    assert hasattr(config, "POSTGRES_SSLMODE")
    assert config.POSTGRES_PORT in (5432, 6543)


def test_kubernetes_health_probes():
    """Valida probes de liveness e readiness do Kubernetes."""
    # Liveness Probes
    resp_live = client.get("/health/live")
    assert resp_live.status_code == 200
    assert resp_live.json()["check"] == "liveness"

    resp_v1_live = client.get("/api/v1/health/live")
    assert resp_v1_live.status_code == 200
    assert resp_v1_live.json()["check"] == "liveness"

    # Readiness Probes (verifica conexão com banco)
    resp_ready = client.get("/health/ready")
    assert resp_ready.status_code in (200, 503)
    assert resp_ready.json()["check"] == "readiness"

    resp_v1_ready = client.get("/api/v1/health/ready")
    assert resp_v1_ready.status_code in (200, 503)
    assert resp_v1_ready.json()["check"] == "readiness"


@requires_db
def test_escopo_gerente_acesso_dashboard():
    """Valida que perfil GERENTE possui escopo executivo amplo no dashboard sem bloqueio de IDOR."""
    gerente_token = create_access_token({
        "sub": "88888",
        "id": 999,
        "nome": "Gerente Geral",
        "cargo": "Gerente de Operações",
        "role": "GERENTE"
    })
    headers = {"Authorization": f"Bearer {gerente_token}"}

    # Gerente pode acessar indicadores de qualquer técnico sem sofrer 403
    resp = client.get("/api/v1/dashboard/tecnico/10/pecas", headers=headers)
    assert resp.status_code == 200


@requires_db
def test_rate_limiter_anti_dos_por_ip():
    """Valida que falhas vindas de um IP atacante não travam a conta de um usuário legítimo vindo de outro IP."""
    import time
    mat_vitima = f"VITIMA_{int(time.time())}"

    # Atacante no IP 198.51.100.1 tenta errar 5 vezes a senha da vítima
    headers_atacante = {"X-Forwarded-For": "198.51.100.1"}
    for _ in range(5):
        resp = client.post("/api/v1/auth/login", json={"matricula": mat_vitima, "senha": "SenhaErrada"}, headers=headers_atacante)
        assert resp.status_code == 401

    # O IP do atacante agora é bloqueado com 429
    resp_atacante_bloqueado = client.post("/api/v1/auth/login", json={"matricula": mat_vitima, "senha": "SenhaErrada"}, headers=headers_atacante)
    assert resp_atacante_bloqueado.status_code == 429

    # Porém, a vítima acessando de seu próprio IP (203.0.113.5) NÃO ESTÁ BLOQUEADA (não recebe 429)
    headers_vitima = {"X-Forwarded-For": "203.0.113.5"}
    resp_vitima = client.post("/api/v1/auth/login", json={"matricula": mat_vitima, "senha": "SenhaErrada"}, headers=headers_vitima)
    assert resp_vitima.status_code == 401  # Retorna 401 (senha errada), mas NÃO 429 (não está travada)!



