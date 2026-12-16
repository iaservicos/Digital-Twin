"""
Testes unitários (AAA) para separação estrita de Bases ATP multi-UF (PE/AL, AM/AP, RO/AC)
e suporte ao CT real 89009780 sem criação do CT sintético 89009781.
"""

import os
import sys
from typing import Any

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from backend_python.routes.dashboard_helpers import (
    construir_filtro_cts_chamado_multi_uf,
    construir_filtro_reincidente_cts_multi_uf,
    resolver_cts_equipe,
    sql_ct_efetivo_expr,
)
from backend_python.services.calculo_pontuacao import CalculoPontuacaoService


class _StubCursor:
    def __init__(self, resolver):
        self._resolver = resolver
        self._rows: list[dict[str, Any]] = []

    def execute(self, sql: str, params: Any = None) -> None:
        self._rows = list(self._resolver(sql, params) or [])

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)


def test_normalizar_base_nao_mescla_estados_pareados():
    assert CalculoPontuacaoService._normalizar_base("PE", "PE") == "PE"
    assert CalculoPontuacaoService._normalizar_base("AL", "AL") == "AL"
    assert CalculoPontuacaoService._normalizar_base("AM", "AM") == "AM"
    assert CalculoPontuacaoService._normalizar_base("AP", "AP") == "AP"
    assert CalculoPontuacaoService._normalizar_base("RO", "RO") == "RO"
    assert CalculoPontuacaoService._normalizar_base("AC", "AC") == "AC"


def test_sql_base_atp_expr_separa_pares_multi_uf():
    expr = CalculoPontuacaoService._sql_base_atp_expr("c.ct", "c.detentor_uf", base_alias="b")

    assert "IN ('89009780', '89007090') AND UPPER(TRIM(COALESCE(c.detentor_uf, ''))) = 'AL') THEN 'AL'" in expr
    assert "WHEN TRIM(COALESCE(c.ct, '')) IN ('89009780', '89007090') THEN 'PE'" in expr
    assert "89000650" in expr and "'AP'" in expr and "'AM'" in expr
    assert "89001910" in expr and "'AC'" in expr and "'RO'" in expr


def test_aplicar_aliases_equipe_sincroniza_cts_e_bases_independentes():
    resultado = {
        "PE": {"perc_sla": 91.0, "pontos_sla": 30.0},
        "AL": {"perc_sla": 100.0, "pontos_sla": 35.0},
        "AM": {"perc_sla": 88.0, "pontos_sla": 0.0},
        "AP": {"perc_sla": 100.0, "pontos_sla": 35.0},
        "RO": {"perc_sla": 95.0, "pontos_sla": 30.0},
        "AC": {"perc_sla": 75.0, "pontos_sla": 0.0},
    }

    CalculoPontuacaoService._aplicar_aliases_equipe(resultado)

    assert resultado["89009780"]["pontos_sla"] == 30.0
    assert resultado["89007090"]["pontos_sla"] == 30.0
    assert resultado["89007091"]["pontos_sla"] == 35.0
    assert resultado["89000650"]["pontos_sla"] == 0.0
    assert resultado["89000651"]["pontos_sla"] == 35.0
    assert resultado["89001910"]["pontos_sla"] == 30.0
    assert resultado["89001911"]["pontos_sla"] == 0.0


def test_construir_filtro_cts_chamado_multi_uf_e_reincidentes():
    eff = sql_ct_efetivo_expr("c.assistencia_centro_trabalho", "c.detentor_uf")
    assert "'89009780', '89007090'" in eff and "'89007091'" in eff

    sql_al, params_al = construir_filtro_cts_chamado_multi_uf(["89007091"], alias_c="c")
    assert "= ANY(%s)" in sql_al
    assert "WHEN TRIM(COALESCE(c.assistencia_centro_trabalho, '')) IN ('89009780', '89007090')" in sql_al
    assert params_al == [["89007091"]]

    sql_sp, params_sp = construir_filtro_cts_chamado_multi_uf(["2791005"], alias_c="c")
    assert sql_sp == "TRIM(COALESCE(c.assistencia_centro_trabalho, '')) = %s"
    assert params_sp == ["2791005"]

    sql_reinc, params_reinc = construir_filtro_reincidente_cts_multi_uf(["89009780"], alias_r="r")
    assert "tc_uf.detentor_uf" in sql_reinc
    assert "ch_uf.detentor_uf" in sql_reinc
    assert params_reinc == [["89009780"]]


def test_resolver_cts_equipe_nao_mescla_pe_com_al():
    def _resolver(sql: str, params: Any):
        s = " ".join(sql.split())
        if "SELECT ct_codigo, atp_resumidas, uf FROM tb_base_atp" in s:
            if params == ("89009780",):
                return [{"ct_codigo": "89009780", "atp_resumidas": "PE", "uf": "PE"}]
            if params == ("89007091",):
                return [{"ct_codigo": "89007091", "atp_resumidas": "AL", "uf": "AL"}]
        if "UPPER(TRIM(atp_resumidas)) = UPPER(TRIM(%s))" in s:
            if params == ("PE",):
                return [{"ct_codigo": "89007090"}, {"ct_codigo": "89009780"}]
            if params == ("AL",):
                return [{"ct_codigo": "89007091"}]
        return []

    cur = _StubCursor(_resolver)

    assert resolver_cts_equipe(cur, "89009780") == ["89007090", "89009780"]
    assert resolver_cts_equipe(cur, "89007091") == ["89007091"]
