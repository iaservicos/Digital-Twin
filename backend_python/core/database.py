import logging
import psycopg2
from psycopg2 import pool
from psycopg2.extras import RealDictCursor
from contextlib import contextmanager
from backend_python.core import config

logger = logging.getLogger(__name__)

# Connection pool singleton
_pool = None

def get_connection_pool():
    global _pool
    if _pool is None or _pool.closed:
        port = config.POSTGRES_PORT or 6543
        alt_port = 5432 if port == 6543 else 6543
        conn_opts = dict(
            minconn=1,
            maxconn=10,
            host=config.POSTGRES_HOST,
            dbname=config.POSTGRES_DB,
            user=config.POSTGRES_USER,
            password=config.POSTGRES_PASSWORD,
            sslmode="require",
            connect_timeout=5,
            keepalives=1,
            keepalives_idle=10,
            keepalives_interval=5,
            keepalives_count=2,
            tcp_user_timeout=10000,
            options="-c statement_timeout=25000",
        )
        try:
            _pool = pool.ThreadedConnectionPool(port=port, **conn_opts)
            logger.info(f"Pool de conexões PostgreSQL/Supabase inicializado com sucesso na porta {port}.")
        except Exception as e:
            logger.warning(f"Erro ao inicializar pool na porta {port} ({e}). Tentando fallback na porta {alt_port}...")
            try:
                _pool = pool.ThreadedConnectionPool(port=alt_port, **conn_opts)
                logger.info(f"Pool de conexões inicializado com sucesso na porta de fallback {alt_port}.")
            except Exception as e_alt:
                logger.error(f"Erro ao inicializar pool de conexões em ambas as portas: {e_alt}")
                raise e_alt
    return _pool

@contextmanager
def get_db_connection():
    """Obtém uma conexão do pool e devolve ao finalizar."""
    p = get_connection_pool()
    conn = p.getconn()
    broken = False
    try:
        yield conn
    except (psycopg2.OperationalError, psycopg2.InterfaceError):
        broken = True
        raise
    finally:
        p.putconn(conn, close=broken or bool(conn.closed))

@contextmanager
def get_db_cursor(commit: bool = False):
    """Context manager para executar queries retornando resultados como dicionário (RealDictCursor)."""
    with get_db_connection() as conn:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        try:
            yield cursor
            if commit:
                conn.commit()
            elif not conn.closed:
                conn.rollback()
        except Exception as e:
            if not conn.closed:
                conn.rollback()
            raise e
        finally:
            cursor.close()
