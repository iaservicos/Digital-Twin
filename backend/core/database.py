import logging
from contextlib import contextmanager
import psycopg2
from psycopg2 import pool
from psycopg2.extras import RealDictCursor
from backend.core import config

logger = logging.getLogger(__name__)

_pool = None


def _build_conn_opts(port: int) -> dict:
    return {
        "minconn": 1,
        "maxconn": 10,
        "host": config.POSTGRES_HOST,
        "port": port,
        "dbname": config.POSTGRES_DB,
        "user": config.POSTGRES_USER,
        "password": config.POSTGRES_PASSWORD,
        "sslmode": config.DB_SSLMODE,
        "connect_timeout": config.DB_CONNECT_TIMEOUT,
        "keepalives": 1,
        "keepalives_idle": 10,
        "keepalives_interval": 5,
        "keepalives_count": 2,
        "tcp_user_timeout": 10000,
        "options": "-c statement_timeout=25000 -c search_path=public",
    }


def get_connection_pool():
    global _pool
    if _pool is None or _pool.closed:
        if not config.POSTGRES_HOST or not config.POSTGRES_USER:
            raise RuntimeError(
                "Credenciais de banco não configuradas (DB_HOST/DB_USER ou POSTGRES_HOST/POSTGRES_USER)."
            )
        port = config.POSTGRES_PORT or 5432
        try:
            _pool = pool.ThreadedConnectionPool(**_build_conn_opts(port))
            logger.info("Pool de conexões PostgreSQL inicializado na porta %s.", port)
        except Exception as e:
            if port == 6543:
                logger.warning("Falha na porta 6543 (%s); tentando 5432.", e)
                _pool = pool.ThreadedConnectionPool(**_build_conn_opts(5432))
                logger.info("Pool de conexões PostgreSQL inicializado na porta 5432.")
            else:
                logger.error("Erro ao inicializar pool PostgreSQL na porta %s: %s", port, e)
                raise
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
    """Context manager retornando linhas como dicionário (RealDictCursor)."""
    with get_db_connection() as conn:
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        try:
            yield cursor
            if commit:
                conn.commit()
            elif not conn.closed:
                conn.rollback()
        except Exception:
            if not conn.closed:
                conn.rollback()
            raise
        finally:
            cursor.close()


def check_db_ready() -> bool:
    """Verifica conectividade real ao PostgreSQL (para /health/ready)."""
    try:
        with get_db_cursor() as cur:
            cur.execute("SELECT 1 AS ok;")
            row = cur.fetchone()
            return bool(row and row.get("ok") == 1)
    except Exception as exc:
        logger.warning("Readiness check do banco falhou: %s", exc)
        return False
