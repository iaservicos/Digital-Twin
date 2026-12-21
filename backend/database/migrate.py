"""
Executor idempotente de migrations PostgreSQL (schema public) para Job / initContainer.
- Usa pg_advisory_lock para impedir execução concorrente entre réplicas.
- Ordena numericamente arquivos V{N}__*.sql em database/migrations/.
- Executa cada migration em transação própria (evita rollback cascata).
"""

import logging
import os
import re
import sys
from pathlib import Path
import psycopg2
from backend.core import config

logger = logging.getLogger(__name__)
MIGRATION_LOCK_KEY = 2026121801
VERSION_RE = re.compile(r"^V(\d+)__.+\.sql$")


def _get_migrations_dir() -> Path:
    root = Path(__file__).resolve().parents[2]
    return root / "database" / "migrations"


def _connect():
    return psycopg2.connect(
        host=config.POSTGRES_HOST,
        port=config.POSTGRES_PORT,
        dbname=config.POSTGRES_DB,
        user=config.POSTGRES_USER,
        password=config.POSTGRES_PASSWORD,
        sslmode=config.DB_SSLMODE,
        connect_timeout=config.DB_CONNECT_TIMEOUT,
        options="-c search_path=public -c statement_timeout=120000",
    )


def _list_migrations(migrations_dir: Path):
    items = []
    if not migrations_dir.is_dir():
        raise FileNotFoundError(f"Diretório de migrations não encontrado: {migrations_dir}")
    for entry in migrations_dir.iterdir():
        match = VERSION_RE.match(entry.name)
        if match and entry.is_file():
            items.append((int(match.group(1)), entry.name, entry))
    items.sort(key=lambda t: (t[0], t[1]))
    return items


def run_migrations() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    migrations_dir = _get_migrations_dir()
    migrations = _list_migrations(migrations_dir)
    if not migrations:
        logger.info("Nenhuma migration encontrada em %s", migrations_dir)
        return 0

    conn = _connect()
    conn.autocommit = False
    applied_count = 0
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_lock(%s);", (MIGRATION_LOCK_KEY,))
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS public.tb_schema_migrations (
                    version INT PRIMARY KEY,
                    filename VARCHAR(255) NOT NULL,
                    applied_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                );
                """
            )
            conn.commit()

            cur.execute("SELECT version FROM public.tb_schema_migrations;")
            already_applied = {row[0] for row in cur.fetchall()}

            for version, filename, path in migrations:
                if version in already_applied:
                    logger.info("Migration já aplicada: %s", filename)
                    continue
                sql_text = path.read_text(encoding="utf-8")
                logger.info("Aplicando migration: %s", filename)
                cur.execute(sql_text)
                cur.execute(
                    "INSERT INTO public.tb_schema_migrations (version, filename) VALUES (%s, %s);",
                    (version, filename),
                )
                conn.commit()
                applied_count += 1
                logger.info("Migration aplicada com sucesso: %s", filename)

        logger.info("Migrations concluídas. Novas aplicadas: %d.", applied_count)
        return applied_count
    except Exception:
        conn.rollback()
        logger.exception("Erro ao aplicar migrations.")
        raise
    finally:
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT pg_advisory_unlock(%s);", (MIGRATION_LOCK_KEY,))
            conn.commit()
        except Exception:
            pass
        conn.close()


if __name__ == "__main__":
    if not os.getenv("DB_HOST") and not config.POSTGRES_HOST:
        print("ERRO: DB_HOST/POSTGRES_HOST não configurado.", file=sys.stderr)
        sys.exit(1)
    run_migrations()
