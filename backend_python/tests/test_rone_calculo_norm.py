"""
Testes unitários (padrão AAA) para normalização de nomes (critério Rone),
consolidação de chamados/peças/SLA sem sobrescrita por acentuação e filtro
temporal/orçamento do endpoint get_tecnico_pecas.
"""

import os
import sys
from contextlib import contextmanager
from datetime import date, datetime
from typing import Any
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from backend_python.routes.dashboard import get_tecnico_pecas
from backend_python.services.calculo_pontuacao import CalculoPontuacaoService


class _FakeCursor:
    """Cursor fake em memória que despacha resultados conforme a query SQL executada."""

    def __init__(self, resolver):
        self._resolver = resolver
        self._rows: list[dict[str, Any]] = []
        self.executed: list[tuple[str, Any]] = []
        self.executemany_calls: list[tuple[str, list[Any]]] = []
        self.closed = False

    def execute(self, sql: str, params: Any = None) -> None:
        self.executed.append((sql, params))
        res = self._resolver(sql, params)
        self._rows = list(res) if res is not None else []

    def executemany(self, sql: str, seq_of_params: list[Any]) -> None:
        self.executemany_calls.append((sql, list(seq_of_params)))
        self._rows = []

    def fetchone(self) -> dict[str, Any] | None:
        return self._rows[0] if self._rows else None

    def fetchall(self) -> list[dict[str, Any]]:
        return list(self._rows)

    def close(self) -> None:
        self.closed = True


class _FakeConnection:
    def __init__(self, cursor: _FakeCursor):
        self._cursor = cursor
        self.committed = False
        self.closed = False

    def cursor(self, **kwargs) -> _FakeCursor:
        return self._cursor

    def commit(self) -> None:
        self.committed = True

    def close(self) -> None:
        self.closed = True


class _FakePgClient:
    def __init__(self, conn: _FakeConnection):
        self._conn = conn

    def _get_connection(self) -> _FakeConnection:
        return self._conn


def _build_geral_resolver(
    *,
    chamados_sla_rows: list[dict[str, Any]] | None = None,
    tb_chamado_rows: list[dict[str, Any]] | None = None,
    tb_encerrados_rrc_rows: list[dict[str, Any]] | None = None,
    tecnicos_rows: list[dict[str, Any]] | None = None,
):
    """Cria resolver determinístico para todas as queries de calcular_pontuacao_geral."""
    chamados_sla_rows = chamados_sla_rows or []
    tb_chamado_rows = tb_chamado_rows or []
    tb_encerrados_rrc_rows = tb_encerrados_rrc_rows or []
    tecnicos_rows = tecnicos_rows or []

    def _resolve(sql: str, _params: Any) -> list[dict[str, Any]]:
        s = " ".join(sql.split())

        if "SELECT COUNT(*) AS total FROM chamados_sla" in s:
            return [{"total": 0}]
        if "SELECT COUNT(*) AS total FROM tb_chamado WHERE TO_CHAR(ft, 'YYYY-MM')" in s and "sla_status IS NOT NULL" in s:
            return [{"total": 0}]
        if "SELECT COUNT(*) AS total FROM tb_chamado WHERE TO_CHAR(ft, 'YYYY-MM')" in s:
            return [{"total": 0}]
        if "SELECT COUNT(*) AS total FROM tb_encerrados_rrc" in s:
            return [{"total": 0}]
        if "SELECT COUNT(*) AS total FROM reincidentes" in s:
            return [{"total": 0}]
        if "SELECT COUNT(*) AS total FROM tb_consumo_peca" in s:
            return [{"total": 0}]

        if "ARRAY_AGG(DISTINCT UPPER(TRIM(tecnico_nome))) AS raw_nomes" in s:
            if "FROM chamados_sla" in s:
                return chamados_sla_rows
            if "FROM tb_chamado" in s:
                return tb_chamado_rows
            if "FROM tb_encerrados_rrc" in s:
                return tb_encerrados_rrc_rows

        if "SELECT UPPER(TRIM(COALESCE(nome_completo, ''))) AS nome_up FROM tb_colaborador" in s:
            return [{"nome_up": t["nome_completo"].strip().upper()} for t in tecnicos_rows]

        if "FROM tb_colaborador c LEFT JOIN tb_base_atp b" in s:
            return tecnicos_rows

        if "SELECT DISTINCT ON (ct_codigo) ct_codigo, atp_resumidas, uf, cidade FROM tb_base_atp" in s:
            return [{"ct_codigo": "2791007", "atp_resumidas": "PR", "uf": "PR", "cidade": "CURITIBA"}]

        return []

    return _resolve


def _extract_persisted_chamados_by_id(cursor: _FakeCursor) -> dict[int, int]:
    """Extrai {id_tecnico: total_chamados} do INSERT em lote na tb_apuracao_mensal."""
    for sql, records in cursor.executemany_calls:
        if "INSERT INTO tb_apuracao_mensal" in sql:
            return {int(rec[0]): int(rec[12]) for rec in records}
    return {}


def test_consolidacao_tec_chamados_ricardo_daniel_sem_sobrescrita():
    # Arrange
    tecnicos = [
        {
            "id_tecnico": 101,
            "nome_completo": "RICARDO DANIEL GIARDELLI GONZALEZ",
            "nome_databricks": None,
            "matricula": "101",
            "status_colaborador": "Ativo",
            "tipo_contrato": "proprio",
            "data_inicio_ferias": None,
            "data_fim_ferias": None,
            "ct_codigo_base": "2791007",
            "ct_codigo_emprestimo": None,
            "ct_codigo": "2791007",
            "atp_resumidas": "PR",
            "uf": "PR",
        }
    ]
    tb_chamado_rows = [
        {
            "tecnico_nome": "RICARDO DANIEL GIARDELLI GONZALEZ",
            "raw_nomes": ["RICARDO DANIEL GIARDELLI GONZALEZ"],
            "total_chamados": 20,
            "chamados_computacionais": 20,
        }
    ]
    tb_encerrados_rrc_rows = [
        {
            "tecnico_nome": "RICARDO DANIEL GIARDELLI GONZALEZ",
            "raw_nomes": ["RICARDO DANIEL GIARDELLI GONZALEZ"],
            "total_chamados": 1,
        },
        {
            "tecnico_nome": "RICARDO DANIEL GIARDELLI GONZÁLEZ",
            "raw_nomes": ["RICARDO DANIEL GIARDELLI GONZÁLEZ"],
            "total_chamados": 17,
        },
    ]
    cur = _FakeCursor(
        _build_geral_resolver(
            tb_chamado_rows=tb_chamado_rows,
            tb_encerrados_rrc_rows=tb_encerrados_rrc_rows,
            tecnicos_rows=tecnicos,
        )
    )
    service = CalculoPontuacaoService(postgres_client=_FakePgClient(_FakeConnection(cur)))

    # Act
    resultado = service.calcular_pontuacao_geral(12, 2026)
    persisted = _extract_persisted_chamados_by_id(cur)

    # Assert
    assert resultado["tecnicos_processados"] == 1
    assert persisted[101] == 20


def test_consolidacao_tec_chamados_multiplas_variantes_acento():
    # Arrange
    tecnicos = [
        {
            "id_tecnico": 1,
            "nome_completo": "JOSE HENRIQUE",
            "nome_databricks": None,
            "matricula": "1",
            "status_colaborador": "Ativo",
            "tipo_contrato": "proprio",
            "data_inicio_ferias": None,
            "data_fim_ferias": None,
            "ct_codigo_base": "2791007",
            "ct_codigo_emprestimo": None,
            "ct_codigo": "2791007",
            "atp_resumidas": "PR",
            "uf": "PR",
        },
        {
            "id_tecnico": 2,
            "nome_completo": "JOAO AURELIO",
            "nome_databricks": None,
            "matricula": "2",
            "status_colaborador": "Ativo",
            "tipo_contrato": "proprio",
            "data_inicio_ferias": None,
            "data_fim_ferias": None,
            "ct_codigo_base": "2791007",
            "ct_codigo_emprestimo": None,
            "ct_codigo": "2791007",
            "atp_resumidas": "PR",
            "uf": "PR",
        },
        {
            "id_tecnico": 3,
            "nome_completo": "MARCO ANTONIO",
            "nome_databricks": None,
            "matricula": "3",
            "status_colaborador": "Ativo",
            "tipo_contrato": "proprio",
            "data_inicio_ferias": None,
            "data_fim_ferias": None,
            "ct_codigo_base": "2791007",
            "ct_codigo_emprestimo": None,
            "ct_codigo": "2791007",
            "atp_resumidas": "PR",
            "uf": "PR",
        },
        {
            "id_tecnico": 4,
            "nome_completo": "WANDERSON",
            "nome_databricks": None,
            "matricula": "4",
            "status_colaborador": "Ativo",
            "tipo_contrato": "proprio",
            "data_inicio_ferias": None,
            "data_fim_ferias": None,
            "ct_codigo_base": "2791007",
            "ct_codigo_emprestimo": None,
            "ct_codigo": "2791007",
            "atp_resumidas": "PR",
            "uf": "PR",
        },
    ]
    tb_chamado_rows = [
        {"tecnico_nome": "JOSE HENRIQUE", "raw_nomes": ["JOSE HENRIQUE"], "total_chamados": 18, "chamados_computacionais": 18},
        {"tecnico_nome": "JOAO AURELIO", "raw_nomes": ["JOAO AURELIO"], "total_chamados": 10, "chamados_computacionais": 10},
        {"tecnico_nome": "JOÃO AURÉLIO", "raw_nomes": ["JOÃO AURÉLIO"], "total_chamados": 6, "chamados_computacionais": 6},
        {"tecnico_nome": "MARCO ANTONIO", "raw_nomes": ["MARCO ANTONIO"], "total_chamados": 15, "chamados_computacionais": 15},
        {"tecnico_nome": "WANDERSON", "raw_nomes": ["WANDERSON"], "total_chamados": 30, "chamados_computacionais": 30},
        {"tecnico_nome": "WÁNDERSON", "raw_nomes": ["WÁNDERSON"], "total_chamados": 3, "chamados_computacionais": 3},
    ]
    tb_encerrados_rrc_rows = [
        {"tecnico_nome": "JOSE HENRIQUE", "raw_nomes": ["JOSE HENRIQUE"], "total_chamados": 5},
        {"tecnico_nome": "JOSÉ HENRIQUE", "raw_nomes": ["JOSÉ HENRIQUE"], "total_chamados": 7},
        {"tecnico_nome": "JOÃO AURELIO", "raw_nomes": ["JOÃO AURELIO"], "total_chamados": 14},
        {"tecnico_nome": "MARCO ANTÔNIO", "raw_nomes": ["MARCO ANTÔNIO"], "total_chamados": 11},
        {"tecnico_nome": "WANDERSON", "raw_nomes": ["WANDERSON"], "total_chamados": 28},
    ]
    cur = _FakeCursor(
        _build_geral_resolver(
            tb_chamado_rows=tb_chamado_rows,
            tb_encerrados_rrc_rows=tb_encerrados_rrc_rows,
            tecnicos_rows=tecnicos,
        )
    )
    service = CalculoPontuacaoService(postgres_client=_FakePgClient(_FakeConnection(cur)))

    # Act
    service.calcular_pontuacao_geral(12, 2026)
    persisted = _extract_persisted_chamados_by_id(cur)

    # Assert
    assert persisted == {
        1: 18,
        2: 16,
        3: 15,
        4: 33,
    }


def test_consumo_pecas_individual_soma_variantes_acento():
    # Arrange
    def _resolver(sql: str, _params: Any) -> list[dict[str, Any]]:
        if "SELECT COUNT(*) AS total FROM tb_consumo_peca" in sql:
            return [{"total": 2}]
        return [
            {"tecnico_nome": "JOSE HENRIQUE", "total_pecas_consumidas": 2},
            {"tecnico_nome": "JOSÉ HENRIQUE", "total_pecas_consumidas": 1},
        ]

    cur = _FakeCursor(_resolver)
    service = CalculoPontuacaoService(postgres_client=_FakePgClient(_FakeConnection(cur)))
    tec_chamados = {"JOSE HENRIQUE": 18}

    # Act
    resultado, fonte = service._calcular_consumo_pecas_individual(cur, "2026-12", tec_chamados)
    pecas_sql = cur.executed[1][0]

    # Assert
    assert fonte == "PLANILHA_BI"
    assert resultado["JOSE HENRIQUE"]["total_chamados_com_peca"] == 3
    assert resultado["JOSE HENRIQUE"]["perc_pecas_indiv"] == 16.67
    assert resultado["JOSE HENRIQUE"]["pontos_pecas_indiv"] == 15.0
    assert "TRANSLATE(UPPER(TRIM(COALESCE(p.tecnico_nome" in pecas_sql
    assert "'ORCAMENTO'" in pecas_sql and "'ORÇAMENTO'" in pecas_sql


def test_sla_individual_soma_variantes_acento():
    # Arrange
    def _resolver(_sql: str, _params: Any) -> list[dict[str, Any]]:
        return [
            {"tecnico_nome": "JOAO AURELIO", "total_chamados_tec": 10, "chamados_dentro": 9},
            {"tecnico_nome": "JOÃO AURÉLIO", "total_chamados_tec": 6, "chamados_dentro": 6},
        ]

    cur = _FakeCursor(_resolver)
    service = CalculoPontuacaoService(postgres_client=_FakePgClient(_FakeConnection(cur)))

    # Act
    resultado = service._calcular_sla_individual(cur, "2026-12")
    sla_sql = cur.executed[0][0]

    # Assert
    assert resultado["JOAO AURELIO"]["total_chamados_tec"] == 16
    assert resultado["JOAO AURELIO"]["chamados_dentro"] == 15
    assert resultado["JOAO AURELIO"]["perc_sla_indiv"] == 93.75
    assert "TRANSLATE(UPPER(TRIM(COALESCE(tecnico_nome" in sla_sql


def test_get_tecnico_pecas_dezembro_campanha_13_exclui_orcamento():
    # Arrange
    def _resolver(sql: str, _params: Any) -> list[dict[str, Any]]:
        if "FROM tb_campanha WHERE id_campanha = %s" in sql:
            return [{"id_campanha": 13, "data_inicio": date(2026, 11, 1), "data_fim": date(2026, 12, 31)}]
        if "SELECT nome_completo, nome_databricks FROM tb_colaborador" in " ".join(sql.split()):
            return [{"nome_completo": "RICARDO DANIEL GIARDELLI GONZÁLEZ", "nome_databricks": None}]
        if "FROM tb_consumo_peca p" in sql:
            return [
                {
                    "chamado": "99001",
                    "ft": datetime(2026, 12, 15, 10, 30, 0),
                    "tipo_equipamento": "NOTEBOOK",
                    "acao": "A001 - TROCA SSD",
                    "cod_solic_desc": "SSD 256GB",
                    "cod_aplic_desc": "SSD 256GB",
                    "subgrupo": "SSD",
                    "grupo_mercadoria": "SSD",
                    "grupo_mercadoria_desc": "SSD",
                    "tecnico_nome": "RICARDO DANIEL GIARDELLI GONZALEZ",
                    "projeto": "Corporativo",
                    "assistencia_cidade": "CURITIBA",
                    "ocorrencia_chamado": "DEFEITO HARDWARE",
                    "texto_encerrado": "TROCADO SSD",
                }
            ]
        return []

    cur = _FakeCursor(_resolver)

    @contextmanager
    def _fake_db_cursor():
        yield cur

    # Act
    with patch("backend_python.routes.dashboard.get_db_cursor", _fake_db_cursor):
        itens = get_tecnico_pecas(
            id_tecnico=42,
            mesAno="Dezembro",
            dataInicio=None,
            dataFim=None,
            campanhaId=13,
            equipe=None,
            idSupervisor=None,
            segmento=None,
        )

    sql_pecas, params_pecas = next((q, p) for q, p in cur.executed if "FROM tb_consumo_peca p" in q)

    # Assert
    assert len(itens) == 1
    assert itens[0]["chamado"] == "99001"
    assert params_pecas[0] == ["RICARDO DANIEL GIARDELLI GONZALEZ"]
    assert params_pecas[-2] == datetime(2026, 12, 1, 0, 0, 0)
    assert params_pecas[-1] == datetime(2026, 12, 31, 23, 59, 59, 999999)
    assert "ORÇAMENTO" in sql_pecas and "ORCAMENTO" in sql_pecas
    assert "p.acao, '')) NOT LIKE '%%ORCAMENTO%%'" in sql_pecas
    assert "TRANSLATE(UPPER(TRIM(COALESCE(p.tecnico_nome" in sql_pecas
