import logging
import os
from psycopg2 import pool
from psycopg2.extras import RealDictCursor
from contextlib import contextmanager

try:
    from backend.core import config
except ImportError:
    from core import config


logger = logging.getLogger(__name__)

# Tempo máximo (segundos) para abrir conexão com o PostgreSQL; reduzível em testes e no CI sem banco
CONNECT_TIMEOUT = int(os.getenv("DB_CONNECT_TIMEOUT", "15"))

# Connection pool singleton
_pool = None


def get_connection_pool():
    global _pool
    if _pool is None or _pool.closed:
        port = config.POSTGRES_PORT or 5432
        alt_port = 5432 if port == 6543 else 6543
        sslmode = getattr(config, "POSTGRES_SSLMODE", "prefer")
        try:
            _pool = pool.ThreadedConnectionPool(
                minconn=1,
                maxconn=10,
                host=config.POSTGRES_HOST,
                port=port,
                dbname=config.POSTGRES_DB,
                user=config.POSTGRES_USER,
                password=config.POSTGRES_PASSWORD,
                sslmode=sslmode,
                connect_timeout=CONNECT_TIMEOUT,
            )
            logger.info(f"Pool de conexões PostgreSQL inicializado com sucesso na porta {port} (sslmode={sslmode}).")
        except Exception as e:
            logger.warning(f"Erro ao inicializar pool na porta {port} ({e}). Tentando fallback na porta {alt_port}...")
            try:
                _pool = pool.ThreadedConnectionPool(
                    minconn=1,
                    maxconn=10,
                    host=config.POSTGRES_HOST,
                    port=alt_port,
                    dbname=config.POSTGRES_DB,
                    user=config.POSTGRES_USER,
                    password=config.POSTGRES_PASSWORD,
                    sslmode=sslmode,
                    connect_timeout=CONNECT_TIMEOUT,
                )
                logger.info(
                    f"Pool de conexões inicializado com sucesso na porta de fallback {alt_port} (sslmode={sslmode})."
                )
            except Exception as e_alt:
                logger.error(f"Erro ao inicializar pool de conexões em ambas as portas: {e_alt}")
                raise e_alt
    return _pool


@contextmanager
def get_db_connection():
    """Obtém uma conexão do pool e devolve ao finalizar."""
    p = get_connection_pool()
    conn = p.getconn()
    try:
        yield conn
    finally:
        p.putconn(conn)


@contextmanager
def get_db_cursor(commit: bool = False):
    """Context manager para executar queries retornando resultados como dicionário (RealDictCursor)."""
    with get_db_connection() as conn:
        if commit:
            try:
                conn.set_session(readonly=False)
            except Exception:
                pass
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        try:
            yield cursor
            if commit:
                conn.commit()
        except Exception as e:
            if commit:
                conn.rollback()
            raise e
        finally:
            cursor.close()
