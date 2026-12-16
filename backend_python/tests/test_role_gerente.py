"""
Testes unitários (AAA) de RBAC e paridade para a role GERENTE:
- Visão global no Painel de Supervisão (contexto sem restrição de supervisor + auditoria por idSupervisor)
- Escopo global de leitura em Gestão de Usuários, porém bloqueio (403) em mutações/criação/edição/reset
- Bloqueio (403) em rotas exclusivas de Moderador (Auditoria de Acessos e Gestão de Campanhas)
"""

import os
import sys
from typing import Any
import pytest
from fastapi import HTTPException

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from backend_python.routes.auditoria import check_moderador_permission
from backend_python.routes.campanhas import _require_moderador
from backend_python.routes.dashboard import _resolver_contexto_auditoria_supervisor
from backend_python.routes.dashboard_helpers import obter_contexto_supervisor_detalhado
from backend_python.routes.tecnicos import (
    TecnicoCreateRequest,
    _resolve_nivel_organizacional,
    _validar_escopo_supervisor_tecnico,
    create_tecnico,
    obter_contexto_supervisor,
)


class _StubCursor:
    def __init__(self, rows=None):
        self._rows = list(rows or [])

    def execute(self, sql: str, params: Any = None) -> None:
        self._last_sql = sql

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)


def test_gerente_obtem_contexto_supervisao_global():
    cur = _StubCursor([
        {"ct_codigo": "89009780", "nome_base": "POSITIVO PE", "tipo_atp": "PRÓPRIA SEM SP", "cidade": "RECIFE", "uf": "PE"},
        {"ct_codigo": "2791005", "nome_base": "CURITIBA", "tipo_atp": "FILIAL PR", "cidade": "CURITIBA", "uf": "PR"},
    ])
    user = {"role": "GERENTE", "cargo": "Gerente de Operações", "sub": "99900", "id": 999}

    ctx = obter_contexto_supervisor_detalhado(cur, user)
    assert ctx["isGerente"] is True
    assert ctx["isModerador"] is False
    assert ctx["isSupervisor"] is False
    assert ctx["idSupervisor"] is None

    ctx_global = _resolver_contexto_auditoria_supervisor(cur, user, None)
    assert ctx_global["isGerente"] is True
    assert len(ctx_global["bases"]) == 2

    is_sup, sup_id, bases = obter_contexto_supervisor(cur, user)
    assert (is_sup, sup_id, bases) == (False, None, [])


def test_gerente_somente_leitura_em_gestao_de_usuarios():
    cur = _StubCursor()
    user_gerente = {"role": "GERENTE", "cargo": "Gerente de Operações", "sub": "99900", "id": 999}

    with pytest.raises(HTTPException) as exc_edit:
        _validar_escopo_supervisor_tecnico(cur, user_gerente, 10, "PADRAO")
    assert exc_edit.value.status_code == 403
    assert "somente leitura" in exc_edit.value.detail.lower()

    req = TecnicoCreateRequest(matricula="12345", nomeCompleto="Tecnico Teste")
    with pytest.raises(HTTPException) as exc_create:
        create_tecnico(req, current_user=user_gerente)
    assert exc_create.value.status_code == 403


def test_gerente_bloqueado_em_auditoria_e_campanhas():
    user_gerente = {"role": "GERENTE", "cargo": "Gerente de Operações", "sub": "99900", "id": 999}

    with pytest.raises(HTTPException) as exc_aud:
        check_moderador_permission(user_gerente)
    assert exc_aud.value.status_code == 403

    with pytest.raises(HTTPException) as exc_camp:
        _require_moderador(user_gerente)
    assert exc_camp.value.status_code == 403


def test_nivel_organizacional_mapeado_corretamente():
    assert _resolve_nivel_organizacional("GERENTE") == "GERENTE"
    assert _resolve_nivel_organizacional("MODERADOR") == "TI"
    assert _resolve_nivel_organizacional("ADMINISTRADOR") == "SUPERVISOR"
    assert _resolve_nivel_organizacional("PADRAO", "Tecnico On-site") == "TECNICO"
