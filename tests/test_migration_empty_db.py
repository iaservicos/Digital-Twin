"""
Validação automatizada de integridade das migrações SQL em schema isolado zerado.
Garante que o banco de dados inicializa perfeitamente a partir do zero no Primeiro Deploy QA.
"""

import os
import sys
import glob
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend.database.migrate import get_connection, parse_version_key


def test_migrations_sorting_order():
    """Valida que a ordenação de migrações é numérica natural e não quebra em V100."""
    sample_files = [
        "V100__Centenario.sql",
        "V1__Init.sql",
        "V78__Evolucao.sql",
        "V81__Pecas.sql",
        "V80__Base.sql",
        "V79__Regras.sql"
    ]
    sorted_files = sorted(sample_files, key=parse_version_key)
    versions = [os.path.basename(f).split("__")[0] for f in sorted_files]
    assert versions == ["V1", "V78", "V79", "V80", "V81", "V100"], f"Ordenação incorreta: {versions}"


@pytest.mark.skipif(
    not os.getenv("RUN_EMPTY_DB_TEST"),
    reason="Defina RUN_EMPTY_DB_TEST=1 para executar migrações DDL em schema isolado no PostgreSQL"
)
def test_migrations_from_scratch_isolated_schema():
    """Executa V001 até V81 em um schema PostgreSQL temporário vazio e valida que sobe sem erro."""
    conn = get_connection()
    test_schema = "test_empty_db_isolated"
    
    with conn.cursor() as cur:
        cur.execute(f"DROP SCHEMA IF EXISTS {test_schema} CASCADE;")
        cur.execute(f"CREATE SCHEMA {test_schema};")
        cur.execute(f"SET search_path TO {test_schema};")
    conn.commit()

    migrations_dir = os.path.abspath("database/migrations")
    sql_files = glob.glob(os.path.join(migrations_dir, "V*.sql"))
    sql_files.sort(key=parse_version_key)

    executed = 0
    try:
        for fpath in sql_files:
            with open(fpath, "r", encoding="utf-8") as f:
                sql_content = f.read()
            with conn.cursor() as cur:
                cur.execute(f"SET search_path TO {test_schema};")
                cur.execute("SET statement_timeout = 600000;")
                cur.execute(sql_content)
            conn.commit()
            executed += 1
        assert executed == len(sql_files)
    finally:
        with conn.cursor() as cur:
            cur.execute(f"DROP SCHEMA IF EXISTS {test_schema} CASCADE;")
        conn.commit()
        conn.close()
