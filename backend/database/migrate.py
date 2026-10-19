"""
Executor autônomo e idempotente de migrações SQL para o Digital Twin.
Ideal para execução em:
  - initContainers do Kubernetes com proteção de concorrência (pg_advisory_lock)
  - entrypoint.sh de containers Docker
  - Jobs de CI/CD (GitLab / GitHub Actions)
  - Execução manual via CLI: python -m backend.database.migrate
"""

import os
import sys
import glob
import time
import re
import logging
import psycopg2

try:
    from backend.core import config
except ImportError:
    try:
        from core import config
    except ImportError:
        config = None

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("db_migrate")

# ID de 64 bits para o PostgreSQL Advisory Lock (evita colisão de réplicas simultâneas)
MIGRATION_LOCK_ID = 84920491823091


def parse_version_key(fpath: str) -> tuple:
    """Extrai chave de ordenação numérica natural (ex: V1 < V78 < V81 < V100)."""
    fname = os.path.basename(fpath)
    match = re.match(r"^V(\d+)", fname, re.IGNORECASE)
    if match:
        return (int(match.group(1)), fname)
    return (999999, fname)


def get_connection():
    """Obtém conexão PostgreSQL direta utilizando as variáveis DB_* / POSTGRES_* do config."""
    if config:
        host = config.POSTGRES_HOST
        port = config.POSTGRES_PORT or 5432
        dbname = config.POSTGRES_DB
        user = config.POSTGRES_USER
        password = config.POSTGRES_PASSWORD
        sslmode = getattr(config, "POSTGRES_SSLMODE", "prefer")
    else:
        host = os.getenv("DB_HOST", os.getenv("POSTGRES_HOST", "localhost")).strip()
        port = int(os.getenv("DB_PORT", os.getenv("POSTGRES_PORT", "5432")).strip())
        dbname = os.getenv("DB_NAME", os.getenv("POSTGRES_DB", "postgres")).strip()
        user = os.getenv("DB_USER", os.getenv("POSTGRES_USER", "postgres")).strip()
        password = os.getenv("DB_PASSWORD", os.getenv("POSTGRES_PASSWORD", "")).strip()
        sslmode = os.getenv("DB_SSLMODE", os.getenv("POSTGRES_SSLMODE", "prefer")).strip()

    alt_port = 5432 if port == 6543 else 6543
    try:
        conn = psycopg2.connect(
            host=host, port=port, dbname=dbname, user=user, password=password, sslmode=sslmode, connect_timeout=15
        )
    except Exception as e:
        logger.warning(f"Falha ao conectar na porta {port} ({e}). Tentando porta alternativa {alt_port}...")
        conn = psycopg2.connect(
            host=host, port=alt_port, dbname=dbname, user=user, password=password, sslmode=sslmode, connect_timeout=15
        )

    return conn


def acquire_advisory_lock(conn):
    """Bloqueio consultivo exclusivo do PostgreSQL para evitar concorrência entre pods."""
    logger.info("Adquirindo pg_advisory_lock exclusivo para migrações...")
    with conn.cursor() as cur:
        cur.execute("SELECT pg_advisory_lock(%s);", (MIGRATION_LOCK_ID,))
    conn.commit()
    logger.info("pg_advisory_lock adquirido com sucesso.")


def release_advisory_lock(conn):
    """Libera o bloqueio consultivo exclusivo do PostgreSQL."""
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_unlock(%s);", (MIGRATION_LOCK_ID,))
        conn.commit()
        logger.info("pg_advisory_lock liberado com sucesso.")
    except Exception as e:
        logger.warning(f"Aviso ao liberar pg_advisory_lock: {e}")


def init_migrations_table(conn):
    """Cria a tabela de histórico de migrações se não existir."""
    with conn.cursor() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS public.tb_schema_migrations (
                version VARCHAR(100) PRIMARY KEY,
                script_name VARCHAR(255) NOT NULL,
                applied_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
                execution_time_ms INTEGER DEFAULT 0
            );
        """)
    conn.commit()


def get_applied_versions(conn) -> set:
    """Retorna conjunto de versões já aplicadas no banco."""
    with conn.cursor() as cur:
        # Verifica na tabela nativa tb_schema_migrations
        cur.execute("SELECT version FROM public.tb_schema_migrations;")
        applied = {r[0] for r in cur.fetchall()}

        # Também respeita histórico existente do Flyway (flyway_schema_history) se presente
        try:
            cur.execute("""
                SELECT table_name FROM information_schema.tables 
                WHERE table_schema = 'public' AND table_name = 'flyway_schema_history';
            """)
            if cur.fetchone():
                cur.execute("SELECT version FROM public.flyway_schema_history WHERE success = true;")
                for r in cur.fetchall():
                    if r[0]:
                        applied.add(f"V{r[0]}")
                        applied.add(r[0])
        except Exception:
            pass

    return applied


def run_migrations():
    logger.info("Iniciando processo de migração do banco de dados Digital Twin...")
    start_total = time.time()

    migrations_dirs = [
        os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "database", "migrations")),
        os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "database", "migrations")),
        os.path.abspath("database/migrations"),
        os.path.abspath("/app/database/migrations"),
    ]

    migrations_dir = None
    for d in migrations_dirs:
        if os.path.exists(d):
            migrations_dir = d
            break

    if not migrations_dir:
        logger.error("Diretório database/migrations não encontrado.")
        sys.exit(1)

    try:
        conn = get_connection()
        logger.info("Conexão com PostgreSQL estabelecida com sucesso.")
    except Exception as e:
        logger.error(f"Erro fatal ao conectar ao banco de dados: {e}")
        sys.exit(1)

    lock_acquired = False
    try:
        acquire_advisory_lock(conn)
        lock_acquired = True

        init_migrations_table(conn)
        applied = get_applied_versions(conn)
        logger.info(f"Total de migrações já registradas no banco: {len(applied)}")

        # Busca scripts SQL ordenados numericamente (V1 < V78 < V81 < V100)
        sql_files = glob.glob(os.path.join(migrations_dir, "V*.sql"))
        sql_files.sort(key=parse_version_key)
        logger.info(f"Arquivos de migração encontrados em {migrations_dir}: {len(sql_files)}")

        executed_count = 0
        for fpath in sql_files:
            fname = os.path.basename(fpath)
            # Extrai a versão antes dos dois underlines (ex: 'V001' de 'V001__Baseline_Initial_Schema.sql')
            version_tag = fname.split("__")[0]

            if version_tag in applied or fname in applied:
                logger.debug(f"Migração {fname} já aplicada anteriormente. Ignorando.")
                continue

            logger.info(f"Executando migração: {fname}...")
            start_script = time.time()
            with open(fpath, "r", encoding="utf-8") as f:
                sql_content = f.read()

            try:
                with conn.cursor() as cur:
                    # Configura timeout de 10 minutos para migrações DDL e backfills na transação ativa
                    cur.execute("SET statement_timeout = 600000;")
                    cur.execute(sql_content)
                    elapsed_ms = int((time.time() - start_script) * 1000)
                    cur.execute(
                        """
                        INSERT INTO public.tb_schema_migrations (version, script_name, execution_time_ms)
                        VALUES (%s, %s, %s)
                        ON CONFLICT (version) DO NOTHING;
                    """,
                        (version_tag, fname, elapsed_ms),
                    )
                conn.commit()
                executed_count += 1
                logger.info(f"-> {fname} executado com sucesso em {elapsed_ms}ms.")
            except Exception as ex_script:
                conn.rollback()
                logger.error(f"FALHA na execução de {fname}: {ex_script}")
                raise ex_script

        total_elapsed = round(time.time() - start_total, 2)
        logger.info(
            f"Processo de migrações finalizado. {executed_count} novo(s) script(s) aplicado(s) em {total_elapsed}s."
        )
    except Exception as e:
        logger.error(f"Erro no pipeline de migrações: {e}", exc_info=True)
        sys.exit(1)
    finally:
        if lock_acquired:
            release_advisory_lock(conn)
        conn.close()


if __name__ == "__main__":
    run_migrations()
