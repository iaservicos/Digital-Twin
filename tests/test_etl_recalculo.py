"""O recálculo que fecha a atualização da campanha precisa importar o motor de cálculo do pacote atual."""

from backend.services import calculo_pontuacao, etl_service


def test_recalculo_da_campanha_usa_o_motor_do_pacote_atual(monkeypatch):
    chamadas = {}

    def _falso_calcular(self):
        chamadas["motor"] = type(self).__module__
        return {"status": "ok"}

    monkeypatch.setattr(calculo_pontuacao.CalculoPontuacaoService, "calcular_campanha_ativa", _falso_calcular)
    # sem __init__: não abre conexão com o Databricks nem com o banco
    etl = etl_service.ETLService.__new__(etl_service.ETLService)
    etl.postgres = object()

    assert etl.recalcular_indicadores_campanha() == {"status": "ok"}
    assert chamadas["motor"] == "backend.services.calculo_pontuacao"


def test_nenhum_import_aponta_para_o_pacote_src_inexistente():
    """Regressão da reorganização das pastas: `src.` deixou de existir; só o último fallback pode citá-lo."""
    import pathlib
    import re

    for arquivo in pathlib.Path("backend").rglob("*.py"):
        for n, linha in enumerate(arquivo.read_text(encoding="utf-8").splitlines(), 1):
            if re.match(r"\s+from src\.", linha) and "postgres_client" not in linha:
                raise AssertionError(f"{arquivo}:{n} importa de `src.`: {linha.strip()}")


def test_cliente_postgres_tem_fetch_all_usado_pela_sincronizacao():
    """A sincronização sem datas infere o período da campanha ativa com `fetch_all`."""
    from backend.connectors import postgres_client

    class _Cur:
        description = [("data_inicio",), ("data_fim",)]

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, q):
            self.q = q

        def fetchall(self):
            return [("2026-10-01", "2026-10-31")]

    class _Conn:
        closed = False

        def cursor(self):
            return _Cur()

        def close(self):
            self.closed = True

    cliente = postgres_client.PostgreSQLClient.__new__(postgres_client.PostgreSQLClient)
    conn = _Conn()
    cliente._get_connection = lambda: conn
    linhas = cliente.fetch_all("select 1")
    assert linhas == [{"data_inicio": "2026-10-01", "data_fim": "2026-10-31"}]
    assert conn.closed
