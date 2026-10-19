"""
IP do cliente usado pelo limitador de login: o cliente não pode escolher o próprio IP forjando o
X-Forwarded-For. Vale a entrada acrescentada pelo último proxy confiável (a da direita).
"""

from types import SimpleNamespace

import pytest

from backend.routes import auth


def _req(xff=None, real_ip=None, host="10.0.0.9"):
    headers = {}
    if xff is not None:
        headers["x-forwarded-for"] = xff
    if real_ip is not None:
        headers["x-real-ip"] = real_ip
    return SimpleNamespace(headers=headers, client=SimpleNamespace(host=host))


@pytest.fixture(autouse=True)
def _um_proxy(monkeypatch):
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", "1")


def test_entrada_forjada_a_esquerda_e_ignorada():
    assert auth.extract_client_ip(_req(xff="1.2.3.4, 203.0.113.7")) == "203.0.113.7"


def test_trocar_o_ip_forjado_nao_muda_o_balde_do_limitador():
    a = auth.extract_client_ip(_req(xff="1.1.1.1, 203.0.113.7"))
    b = auth.extract_client_ip(_req(xff="2.2.2.2, 3.3.3.3, 203.0.113.7"))
    assert a == b == "203.0.113.7"


def test_sem_cabecalho_usa_o_endereco_da_conexao():
    assert auth.extract_client_ip(_req()) == "10.0.0.9"


def test_x_real_ip_enviado_pelo_cliente_nao_e_usado():
    assert auth.extract_client_ip(_req(xff="203.0.113.7", real_ip="9.9.9.9")) == "203.0.113.7"


def test_entrada_invalida_cai_para_a_conexao():
    assert auth.extract_client_ip(_req(xff="lixo")) == "10.0.0.9"


def test_dois_proxies_confiaveis_usam_a_segunda_da_direita(monkeypatch):
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", "2")
    assert auth.extract_client_ip(_req(xff="1.2.3.4, 203.0.113.7, 10.1.1.1")) == "203.0.113.7"


def test_zero_proxies_ignora_o_cabecalho(monkeypatch):
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", "0")
    assert auth.extract_client_ip(_req(xff="203.0.113.7")) == "10.0.0.9"


def test_ipv6_e_normalizado():
    assert auth.extract_client_ip(_req(xff="2001:DB8::1")) == "2001:db8::1"


def test_forjar_xff_nao_escapa_do_limite_de_falhas():
    """Cinco falhas do mesmo IP real bloqueiam, mesmo variando o IP forjado a cada tentativa."""
    from fastapi import HTTPException

    for i in range(5):
        ip = auth.extract_client_ip(_req(xff=f"198.51.100.{i}, 203.0.113.7"))
        auth.login_limiter.record_failure(ip, f"m{i}")
    ip = auth.extract_client_ip(_req(xff="198.51.100.99, 203.0.113.7"))
    with pytest.raises(HTTPException) as exc:
        auth.login_limiter.check_ip(ip)
    assert exc.value.status_code == 429
