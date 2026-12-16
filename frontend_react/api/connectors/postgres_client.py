"""
Cliente de persistência PostgreSQL resiliente para execução no Vercel Serverless e local.
Compatível com psycopg e psycopg2 com pooler Supabase.
"""

import os
import re
import logging
from contextlib import contextmanager

try:
    from core import config
    POSTGRES_HOST = config.POSTGRES_HOST
    POSTGRES_PORT = config.POSTGRES_PORT
    POSTGRES_DB = config.POSTGRES_DB
    POSTGRES_USER = config.POSTGRES_USER
    POSTGRES_PASSWORD = config.POSTGRES_PASSWORD
    POSTGRES_SCHEMA = config.POSTGRES_SCHEMA
except ImportError:
    try:
        from api.core import config
        POSTGRES_HOST = config.POSTGRES_HOST
        POSTGRES_PORT = config.POSTGRES_PORT
        POSTGRES_DB = config.POSTGRES_DB
        POSTGRES_USER = config.POSTGRES_USER
        POSTGRES_PASSWORD = config.POSTGRES_PASSWORD
        POSTGRES_SCHEMA = config.POSTGRES_SCHEMA
    except ImportError:
        try:
            from backend_python.core import config
            POSTGRES_HOST = config.POSTGRES_HOST
            POSTGRES_PORT = config.POSTGRES_PORT
            POSTGRES_DB = config.POSTGRES_DB
            POSTGRES_USER = config.POSTGRES_USER
            POSTGRES_PASSWORD = config.POSTGRES_PASSWORD
            POSTGRES_SCHEMA = config.POSTGRES_SCHEMA
        except ImportError:
            POSTGRES_HOST = os.getenv("POSTGRES_HOST", "").strip()
            POSTGRES_PORT = int(str(os.getenv("POSTGRES_PORT", "6543")).strip())
            POSTGRES_DB = os.getenv("POSTGRES_DB", "postgres").strip()
            POSTGRES_USER = os.getenv("POSTGRES_USER", "").strip()
            POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "").strip()
            POSTGRES_SCHEMA = os.getenv("POSTGRES_SCHEMA", "public").strip()

logger = logging.getLogger(__name__)


class PostgreSQLClient:
    def __init__(self) -> None:
        self.host = (POSTGRES_HOST or os.getenv("POSTGRES_HOST", "")).strip()
        self.port = int(str(POSTGRES_PORT or os.getenv("POSTGRES_PORT", "6543")).strip())
        self.dbname = (POSTGRES_DB or os.getenv("POSTGRES_DB", "postgres")).strip()
        self.user = (POSTGRES_USER or os.getenv("POSTGRES_USER", "")).strip()
        self.password = (POSTGRES_PASSWORD or os.getenv("POSTGRES_PASSWORD", "")).strip()
        
        # Sanitização defensiva: valida se o schema é um identificador SQL válido (ex: 'public').
        # Rejeita qualquer token, hash longo ou lixo acidental e força 'public'.
        raw_schema = (POSTGRES_SCHEMA or os.getenv("POSTGRES_SCHEMA", "public")).strip()
        if raw_schema and len(raw_schema) <= 32 and re.match(r"^[a-zA-Z_][a-zA-Z0-9_]*$", raw_schema):
            self.schema = raw_schema
        else:
            self.schema = "public"

    def _get_connection(self):
        """
        Abre conexão com fallback automático bidirecional (porta 6543 Transaction Pooler <-> 5432).
        Tenta psycopg e psycopg2 com timeout de 15s.
        """
        if not self.host or not self.user:
            raise RuntimeError("Configurações do banco de dados (POSTGRES_HOST, POSTGRES_USER) não configuradas nas variáveis de ambiente.")
        is_supabase_pooler = ".pooler.supabase.com" in self.host.lower()
        primary_port = 6543 if is_supabase_pooler else self.port
        alt_port = 5432 if primary_port == 6543 else 6543
        ports_to_try = [primary_port, alt_port]

        last_error = None
        for p in ports_to_try:
            try:
                import psycopg
                conn_info = (
                    f"host={self.host} port={p} dbname={self.dbname} "
                    f"user={self.user} password={self.password} sslmode=require "
                    f"connect_timeout=5"
                )
                conn = psycopg.connect(conn_info, autocommit=True, prepare_threshold=None)
                with conn.cursor() as cur:
                    cur.execute("SET default_transaction_read_only = off;")
                logger.info(f"Conexão psycopg estabelecida com sucesso na porta {p}.")
                return conn
            except Exception as e_psy3:
                try:
                    import psycopg2
                    conn = psycopg2.connect(
                        host=self.host, port=p, dbname=self.dbname,
                        user=self.user, password=self.password, sslmode="require",
                        connect_timeout=5, keepalives=1, keepalives_idle=10,
                        keepalives_interval=5, keepalives_count=2
                    )
                    logger.info(f"Conexão psycopg2 estabelecida com sucesso na porta {p}.")
                    return conn
                except Exception as e_psy2:
                    last_error = e_psy2
                    logger.warning(f"Falha ao conectar no host {self.host}:{p} ({e_psy2}). Tentando próxima porta...")

        logger.error(f"Falha em todas as portas {ports_to_try} para o host {self.host}: {last_error}")
        raise last_error

    def execute_query(self, query: str) -> None:
        """Executa query DML com commit automático."""
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute(query)
            if hasattr(conn, 'commit') and not getattr(conn, 'autocommit', False):
                conn.commit()
        finally:
            conn.close()

    def write_tuples_batch(self, columns: list, rows: list, table_name: str, conflict_column: str = None) -> int:
        """
        Persiste um lote de tuplas diretamente na tabela de destino com inserção/upsert nativo em lote,
        sem DDL (sem tabelas staging) para total compatibilidade com o pooler PgBouncer do Supabase.
        """
        if not rows or len(rows) == 0:
            return 0

        safe_schema = self.schema
        target_table_escaped = f'"{safe_schema}"."{table_name}"'
        rows_count = len(rows)

        cols_str = ", ".join(columns)
        placeholders = ", ".join(["%s"] * len(columns))

        if conflict_column and conflict_column in columns:
            update_cols = [c for c in columns if c != conflict_column]
            update_stmt = ", ".join([f"{col} = EXCLUDED.{col}" for col in update_cols])
            conn = self._get_connection()
            try:
                with conn.cursor() as cur:
                    # Inserção em lotes multi-row (chunks de 500 tuplas): reduz 5.000 round-trips para ~10 queries
                    chunk_size = 500
                    single_row_ph = f"({placeholders})"
                    for i in range(0, len(rows), chunk_size):
                        chunk = rows[i:i + chunk_size]
                        chunk_ph = ", ".join([single_row_ph] * len(chunk))
                        flat_params = [val for r in chunk for val in r]
                        chunk_sql = f"""
                            INSERT INTO {target_table_escaped} ({cols_str})
                            VALUES {chunk_ph}
                            ON CONFLICT ({conflict_column}) DO UPDATE SET {update_stmt};
                        """
                        cur.execute(chunk_sql, flat_params)
                if hasattr(conn, 'commit') and not getattr(conn, 'autocommit', False):
                    conn.commit()
                return rows_count
            finally:
                conn.close()
        elif table_name == "pecas":
            conn = self._get_connection()
            try:
                with conn.cursor() as cur:
                    chunk_size = 500
                    single_row_ph = f"({placeholders})"
                    for i in range(0, len(rows), chunk_size):
                        chunk = rows[i:i + chunk_size]
                        chunk_ph = ", ".join([single_row_ph] * len(chunk))
                        flat_params = [val for r in chunk for val in r]
                        chunk_sql = f"""
                            INSERT INTO {target_table_escaped} ({cols_str})
                            VALUES {chunk_ph}
                            ON CONFLICT (chamado, cod_aplic_desc, acao, ft) DO NOTHING;
                        """
                        cur.execute(chunk_sql, flat_params)
                if hasattr(conn, 'commit') and not getattr(conn, 'autocommit', False):
                    conn.commit()
                return rows_count
            finally:
                conn.close()
        else:
            conn = self._get_connection()
            try:
                with conn.cursor() as cur:
                    if hasattr(cur, 'copy'):
                        # Alta Performance via COPY (psycopg 3): 10.000 linhas em ~1.5s
                        copy_sql = f"COPY {target_table_escaped} ({cols_str}) FROM STDIN"
                        with cur.copy(copy_sql) as copy:
                            for row in rows:
                                copy.write_row(row)
                    else:
                        # Fallback de alta performance multi-row (psycopg2)
                        chunk_size = 500
                        single_row_ph = f"({placeholders})"
                        for i in range(0, len(rows), chunk_size):
                            chunk = rows[i:i + chunk_size]
                            chunk_sql = " ".join(["INSERT INTO", target_table_escaped, f"({cols_str})", "VALUES", chunk_ph + ";"])
                            cur.execute(chunk_sql, flat_params)
                if hasattr(conn, 'commit') and not getattr(conn, 'autocommit', False):
                    conn.commit()
                return rows_count
            finally:
                conn.close()

    def get_sync_status(self) -> dict:
        """Lê o status da sincronização persistido no PostgreSQL e detecta processos zumbi."""
        import datetime
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT status, progresso, etapa, tabela_atual, total_linhas, tempo_segundos, 
                           estimated_seconds_remaining, erro, detalhes, updated_at
                    FROM public.tb_sync_status
                    WHERE id_sync = 1;
                """)
                row = cur.fetchone()
                if not row:
                    return {
                        "status": "idle",
                        "progress": 0,
                        "step": "Pronto para iniciar",
                        "current_table": None,
                        "tables": {
                            "chamados": {"status": "pending", "rows": 0, "seconds": 0},
                            "reincidentes": {"status": "pending", "rows": 0, "seconds": 0},
                            "pecas": {"status": "pending", "rows": 0, "seconds": 0}
                        },
                        "estimated_seconds_remaining": 0,
                        "elapsed_seconds": 0,
                        "total_rows": 0,
                        "error": None
                    }

                detalhes = row[8] if isinstance(row[8], dict) else {}
                tables_info = detalhes.get("tables", {
                    "chamados": {"status": "pending", "rows": 0, "seconds": 0},
                    "reincidentes": {"status": "pending", "rows": 0, "seconds": 0},
                    "pecas": {"status": "pending", "rows": 0, "seconds": 0}
                })
                periodo_info = detalhes.get("periodo", {"data_inicio": None, "data_fim": None})

                status_val = row[0]
                progresso_val = row[1]
                etapa_val = row[2]
                erro_val = row[7]

                # Detector de Processo Zumbi: se status estiver 'processing' mas sem atualização há mais de 180s, marca falha
                if status_val == "processing" and row[9]:
                    try:
                        now_utc = datetime.datetime.now(datetime.timezone.utc)
                        upd = row[9]
                        if upd.tzinfo is None:
                            upd = upd.replace(tzinfo=datetime.timezone.utc)
                        diff_sec = (now_utc - upd).total_seconds()
                        if diff_sec > 180:
                            status_val = "failed"
                            progresso_val = 0
                            etapa_val = "Sessão expirada. O servidor serverless encerrou a requisição anterior."
                            erro_val = "Timeout na requisição serverless. O processo foi abortado com segurança."
                    except Exception:
                        pass

                return {
                    "status": status_val,
                    "progress": progresso_val,
                    "step": etapa_val,
                    "current_table": row[3],
                    "tables": tables_info,
                    "estimated_seconds_remaining": row[6] or 0,
                    "elapsed_seconds": float(row[5] or 0),
                    "total_rows": row[4] or 0,
                    "error": erro_val,
                    "periodo": periodo_info,
                    "updated_at": str(row[9]) if row[9] else None
                }
        except Exception as e:
            logger.warning(f"Erro ao ler status de sync do banco: {e}")
            return None

    def abort_sync_status(self, error_msg: str = "Sincronização abortada") -> None:
        """Marca o status no banco imediatamente como falho, evitando loops infinitos no frontend."""
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE public.tb_sync_status
                    SET status = 'failed',
                        progresso = 0,
                        etapa = 'Falha na sincronização',
                        erro = %s,
                        updated_at = NOW()
                    WHERE id_sync = 1;
                """, (error_msg,))
            if hasattr(conn, 'commit') and not getattr(conn, 'autocommit', False):
                conn.commit()
        except Exception as e:
            logger.warning(f"Erro ao abortar status no banco: {e}")
        finally:
            conn.close()

    def save_sync_status(self, tracker: dict) -> None:
        """Persiste o tracker de sincronização no PostgreSQL para sincronização multi-container."""
        import json
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS public.tb_sync_status (
                        id_sync INT PRIMARY KEY,
                        status VARCHAR(50) NOT NULL DEFAULT 'idle',
                        progresso INT NOT NULL DEFAULT 0,
                        etapa VARCHAR(255) NOT NULL DEFAULT '',
                        tabela_atual VARCHAR(100),
                        total_linhas INT DEFAULT 0,
                        tempo_segundos NUMERIC DEFAULT 0,
                        estimated_seconds_remaining INT DEFAULT 0,
                        erro TEXT,
                        detalhes JSONB DEFAULT '{}'::jsonb,
                        updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                    );
                """)
                detalhes_json = json.dumps({
                    "tables": tracker.get("tables", {}),
                    "periodo": tracker.get("periodo", {})
                })
                cur.execute("""
                    INSERT INTO public.tb_sync_status (
                        id_sync, status, progresso, etapa, tabela_atual, total_linhas,
                        tempo_segundos, estimated_seconds_remaining, erro, detalhes, updated_at
                    ) VALUES (
                        1, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, CURRENT_TIMESTAMP
                    )
                    ON CONFLICT (id_sync) DO UPDATE SET
                        status = EXCLUDED.status,
                        progresso = EXCLUDED.progresso,
                        etapa = EXCLUDED.etapa,
                        tabela_atual = EXCLUDED.tabela_atual,
                        total_linhas = EXCLUDED.total_linhas,
                        tempo_segundos = EXCLUDED.tempo_segundos,
                        estimated_seconds_remaining = EXCLUDED.estimated_seconds_remaining,
                        erro = EXCLUDED.erro,
                        detalhes = EXCLUDED.detalhes,
                        updated_at = CURRENT_TIMESTAMP;
                """, (
                    tracker.get("status", "idle"),
                    tracker.get("progress", 0),
                    tracker.get("step", ""),
                    tracker.get("current_table"),
                    tracker.get("total_rows", 0),
                    tracker.get("elapsed_seconds", 0),
                    tracker.get("estimated_seconds_remaining", 0),
                    tracker.get("error"),
                    detalhes_json
                ))
            if hasattr(conn, 'commit') and not getattr(conn, 'autocommit', False):
                conn.commit()
        except Exception as e:
            logger.warning(f"Erro ao persistir status de sync no banco: {e}")
        finally:
            conn.close()

    def write_polars_df(self, df, table_name: str, conflict_column: str = None) -> int:
        """Persiste um DataFrame na tabela de destino (mantido para retrocompatibilidade)."""
        if df is None or len(df) == 0:
            return 0
        columns = list(df.columns)
        try:
            records = df.to_dicts()
            tuples = [tuple(r.get(c) for c in columns) for r in records]
        except Exception:
            tuples = [tuple(row) for row in df.iter_rows()]
        return self.write_tuples_batch(columns=columns, rows=tuples, table_name=table_name, conflict_column=conflict_column)

