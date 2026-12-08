import os
import time
import queue
import logging
import threading
import psycopg2
from psycopg2.extras import RealDictCursor
from contextlib import contextmanager
try:
    from core import config
except ImportError:
    try:
        from api.core import config
    except ImportError:
        import config

logger = logging.getLogger(__name__)

_CONNECT_TIMEOUT_SEC = 5
_MAX_POOL_SIZE = 8
_MAX_IDLE_SEC = 45.0
_PING_AFTER_IDLE_SEC = 10.0

_pool: "queue.LifoQueue[tuple[psycopg2.extensions.connection, float]]" = queue.LifoQueue(maxsize=_MAX_POOL_SIZE)
_port_lock = threading.Lock()
_preferred_port = None


def _get_ports_order(host: str, configured_port: int):
    """Prioriza PgBouncer Transaction Pooler (6543) para hosts Supabase Pooler em serverless."""
    with _port_lock:
        cached = _preferred_port
    is_supabase_pooler = ".pooler.supabase.com" in host.lower()
    primary = 6543 if is_supabase_pooler else configured_port
    alt = 5432 if primary == 6543 else 6543
    ports = [primary, alt]
    if configured_port not in ports:
        ports.append(configured_port)
    if cached and cached in ports:
        ports = [cached] + [p for p in ports if p != cached]
    return ports


def _connect_port(host: str, port: int, dbname: str, user: str, password: str):
    base_kwargs = {
        "host": host,
        "port": port,
        "dbname": dbname,
        "user": user,
        "password": password,
        "sslmode": "require",
        "connect_timeout": _CONNECT_TIMEOUT_SEC,
        "keepalives": 1,
        "keepalives_idle": 10,
        "keepalives_interval": 5,
        "keepalives_count": 2,
    }
    try:
        return psycopg2.connect(
            **base_kwargs,
            tcp_user_timeout=10000,
            options="-c statement_timeout=25000",
        )
    except (TypeError, psycopg2.OperationalError) as opt_err:
        msg = str(opt_err).lower()
        if "timeout" in msg and "tcp_user_timeout" not in msg and "options" not in msg and "statement_timeout" not in msg:
            raise
        return psycopg2.connect(**base_kwargs)


def _create_connection():
    """Cria conexão resiliente com pooler PgBouncer (6543 -> 5432), keepalives e statement_timeout."""
    global _preferred_port
    host = (config.POSTGRES_HOST or os.getenv("POSTGRES_HOST", "")).strip()
    configured_port = int(str(config.POSTGRES_PORT or os.getenv("POSTGRES_PORT", "6543")).strip())
    user = (config.POSTGRES_USER or os.getenv("POSTGRES_USER", "")).strip()
    password = (config.POSTGRES_PASSWORD or os.getenv("POSTGRES_PASSWORD", "")).strip()
    dbname = (config.POSTGRES_DB or os.getenv("POSTGRES_DB", "postgres")).strip()

    if not host or not user:
        raise RuntimeError("POSTGRES_HOST e POSTGRES_USER devem ser configurados via variáveis de ambiente.")

    last_err = None
    for port in _get_ports_order(host, configured_port):
        try:
            conn = _connect_port(host, port, dbname, user, password)
            with _port_lock:
                _preferred_port = port
            return conn
        except Exception as err:
            last_err = err
            logger.warning(f"Falha ao conectar em {host}:{port} ({err}). Tentando próxima porta...")

    raise last_err


def _safe_close(conn) -> None:
    if conn is None:
        return
    try:
        if not conn.closed:
            conn.close()
    except Exception:
        pass


def _acquire_connection():
    """Obtém uma conexão saudável do pool thread-safe descartando sockets zumbis de containers congelados."""
    while True:
        try:
            conn, last_used = _pool.get_nowait()
        except queue.Empty:
            return _create_connection()

        if conn is None or conn.closed:
            continue

        idle_for = time.monotonic() - last_used
        if idle_for > _MAX_IDLE_SEC:
            _safe_close(conn)
            continue

        if idle_for > _PING_AFTER_IDLE_SEC:
            try:
                with conn.cursor() as test_cur:
                    test_cur.execute("SELECT 1;")
                conn.rollback()
            except Exception:
                _safe_close(conn)
                continue

        return conn


def _release_connection(conn, broken: bool = False) -> None:
    if conn is None:
        return
    if broken or conn.closed:
        _safe_close(conn)
        return
    try:
        _pool.put_nowait((conn, time.monotonic()))
    except queue.Full:
        _safe_close(conn)


@contextmanager
def get_db_cursor(commit: bool = False):
    """Context manager thread-safe e resiliente para serverless com pool limitado e liberação imediata."""
    conn = _acquire_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    broken = False
    try:
        yield cursor
        if commit:
            conn.commit()
        elif not conn.closed:
            conn.rollback()
    except Exception as e:
        if isinstance(e, (psycopg2.OperationalError, psycopg2.InterfaceError)):
            broken = True
        if not broken and not conn.closed:
            try:
                conn.rollback()
            except Exception:
                broken = True
        raise e
    finally:
        try:
            cursor.close()
        except Exception:
            broken = True
        _release_connection(conn, broken=broken)
