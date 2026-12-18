"""
Testes unitários (AAA) da auditoria e ajuste de chamados sem técnico / dados faltantes:
- Detecção de campos ausentes ou 'NÃO DEFINIDO' (calcular_campos_faltantes_chamado)
- RBAC do endpoint PATCH /dashboard/chamados-sem-tecnico/{chamado} (somente MODERADOR)
- Validação de chamado inválido e persistência via aplicar_ajuste_manual_chamado
"""

import datetime
import os
import sys
from contextlib import contextmanager
from unittest.mock import patch

import pytest
from fastapi import HTTPException

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from backend_python.routes.dashboard import (
    ChamadoSemTecnicoPatchRequest,
    get_chamados_sem_tecnico,
    patch_chamado_sem_tecnico,
)
from backend_python.routes.dashboard_helpers import calcular_campos_faltantes_chamado


def test_calcular_campos_faltantes_identifica_nao_definido_e_nulos():
    row = {
        "id_tecnico": None,
        "tecnico_nome": "NÃO DEFINIDO",
        "ct_codigo": "89009670",
        "equipamento": "NÃO DEFINIDO",
        "projeto": "H3-04207",
        "sla_status": "FORA",
        "texto_encerrado": "NÃO DEFINIDO",
        "uf": "SC",
        "cidade": "SÃO JOSÉ",
    }

    faltantes = calcular_campos_faltantes_chamado(row)

    assert "tecnico" in faltantes
    assert "equipamento" in faltantes
    assert "textoEncerramento" in faltantes
    assert "base" not in faltantes
    assert "slaStatus" not in faltantes


def test_calcular_campos_faltantes_retorna_vazio_quando_completo():
    row = {
        "id_tecnico": 168,
        "tecnico_nome": "BRUNO DE ANHAIA MILER",
        "ct_codigo": "89009670",
        "equipamento": "SMARTPHONE",
        "projeto": "H3-04207",
        "sla_status": "FORA",
        "texto_encerrado": "Entrega de unidade backup realizada ao contato.",
        "uf": "SC",
        "cidade": "SÃO JOSÉ",
    }

    assert calcular_campos_faltantes_chamado(row) == []


@pytest.mark.parametrize(
    "user",
    [
        {"role": "GERENTE", "cargo": "Gerente", "sub": "900", "id": 900},
        {"role": "ADMINISTRADOR", "cargo": "Supervisor", "sub": "901", "id": 901},
        {"role": "PADRAO", "cargo": "Técnico", "sub": "902", "id": 902},
    ],
)
def test_patch_chamado_sem_tecnico_bloqueia_perfis_nao_moderador(user):
    req = ChamadoSemTecnicoPatchRequest(idTecnico=168)

    with pytest.raises(HTTPException) as exc:
        patch_chamado_sem_tecnico("60006574323", req, current_user=user)

    assert exc.value.status_code == 403


def test_patch_chamado_sem_tecnico_rejeita_numero_invalido():
    mod_user = {"role": "MODERADOR", "cargo": "Moderador", "sub": "ADMIN", "id": 1}
    req = ChamadoSemTecnicoPatchRequest(idTecnico=168)

    with pytest.raises(HTTPException) as exc:
        patch_chamado_sem_tecnico("ABC-123", req, current_user=mod_user)

    assert exc.value.status_code == 400


def test_get_chamados_sem_tecnico_popula_chamados_e_regioes():
    class _FakeCur:
        def __init__(self):
            self._mode = ""

        def execute(self, sql, params=None):
            if "FROM tb_campanha" in sql:
                self._mode = "camp"
            elif "GROUP BY 1, 2, 3" in sql:
                self._mode = "reg"
            elif "FROM tb_chamado c" in sql:
                self._mode = "ch"
            else:
                self._mode = "other"

        def fetchone(self):
            if self._mode == "camp":
                return {
                    "id_campanha": 13,
                    "data_inicio": datetime.date(2026, 12, 1),
                    "data_fim": datetime.date(2026, 12, 31),
                }
            return None

        def fetchall(self):
            if self._mode == "reg":
                return [
                    {
                        "uf": "SC",
                        "atp_nome": "POSITIVO SC - (FLORIANOPOLIS)",
                        "ct_codigo": "89009670",
                        "total_chamados": 2,
                        "dentro_sla": 0,
                        "fora_sla": 2,
                        "perc_sla": 0.0,
                    }
                ]
            if self._mode == "ch":
                return [
                    {
                        "chamado": "60006574353",
                        "ft": datetime.datetime(2026, 12, 16, 11, 6, 17),
                        "encerramento": datetime.datetime(2026, 12, 16, 11, 6, 17),
                        "id_tecnico": None,
                        "tecnico_nome": "NÃO DEFINIDO",
                        "ct_codigo": "89009670",
                        "atp_nome": "POSITIVO SC - (FLORIANOPOLIS)",
                        "assistencia_nome": "SUITESERVICE TECNOLOGIA DA INFORMAC",
                        "uf": "SC",
                        "cidade": "SÃO JOSÉ",
                        "bairro": "NOSSA SENHORA DO ROSÁRIO",
                        "equipamento": "SMART2CHIP",
                        "projeto": "H3-04207",
                        "serie": "5A5148L54",
                        "gp_segmento": "GOV",
                        "gp_desc": "PI GOVERNO",
                        "material_descricao": "SMARTPHONE RANGER 2 H3-04207 CORREIOS",
                        "sla_status": "FORA",
                        "classifica_chamado": "PERFORMANCE FALHA GESTAO",
                        "encdesc": "ENCERRAMENTO COM NEGOCIAÇÃO",
                        "ocorrencia_chamado": "NÃO DEFINIDO",
                        "texto_encerrado": "NÃO DEFINIDO",
                        "ajuste_manual": False,
                        "motivo_ajuste": None,
                    }
                ]
            return []

    @contextmanager
    def _fake_cursor(commit=False):
        yield _FakeCur()

    with patch("backend_python.routes.dashboard.get_db_cursor", _fake_cursor):
        res = get_chamados_sem_tecnico(
            mesAno=None,
            dataInicio=None,
            dataFim=None,
            campanhaId=13,
            idSupervisor=None,
            resumoOnly=False,
            includeCatalogs=False,
        )

    assert res["totalGeral"] == 2
    assert res["regioes"][0]["atpNome"] == "POSITIVO SC - (FLORIANOPOLIS)"
    assert len(res["chamados"]) == 1
    assert res["chamados"][0]["chamado"] == "60006574353"
    assert "tecnico" in res["chamados"][0]["camposFaltantes"]
    assert "textoEncerramento" in res["chamados"][0]["camposFaltantes"]
