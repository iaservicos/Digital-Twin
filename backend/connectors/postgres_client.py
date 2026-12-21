"""
Cliente PostgreSQL unificado para ingestão (Polars/PyArrow) e estado persistido
(tb_sync_status, tb_upload_progress). Schema sempre 'public' (sem CREATE TABLE em runtime).
"""

import io
import json
import logging
import re
from typing import Any, Dict, List, Optional
import psycopg2
from psycopg2 import extras
from backend.core import config

logger = logging.getLogger(__name__)

_IDENT_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")


def _safe_ident(name: str) -> str:
    clean = (name or "").strip()
    if not clean or len(clean) > 63 or not _IDENT_RE.match(clean):
        raise ValueError(f"Identificador SQL inválido: {name!r}")
    return f'"{clean}"'


class PostgreSQLClient:
    def __init__(self) -> None:
        self.host = config.POSTGRES_HOST
        self.port = int(config.POSTGRES_PORT or 5432)
        self.dbname = config.POSTGRES_DB
        self.user = config.POSTGRES_USER
        self.password = config.POSTGRES_PASSWORD
        raw_schema = (config.POSTGRES_SCHEMA or "public").strip()
        self.schema = raw_schema if (len(raw_schema) <= 32 and _IDENT_RE.match(raw_schema)) else "public"
        self.sslmode = config.DB_SSLMODE

    def _get_connection(self):
        if not self.host or not self.user:
            raise RuntimeError(
                "Credenciais de banco não configuradas (DB_HOST/DB_USER ou POSTGRES_HOST/POSTGRES_USER)."
            )
        ports = [self.port, 5432] if self.port == 6543 else [self.port]
        last_error = None
        for p in ports:
            try:
                conn = psycopg2.connect(
                    host=self.host,
                    port=p,
                    dbname=self.dbname,
                    user=self.user,
                    password=self.password,
                    sslmode=self.sslmode,
                    connect_timeout=config.DB_CONNECT_TIMEOUT,
                    options=f"-c search_path={self.schema}",
                )
                return conn
            except Exception as exc:
                last_error = exc
                logger.warning("Falha ao conectar em %s:%s (%s).", self.host, p, exc)
        raise last_error

    def execute_query(self, query: str, params: Optional[tuple] = None) -> None:
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute(query, params) if params is not None else cur.execute(query)
            conn.commit()
        finally:
            conn.close()

    def fetch_all(self, query: str, params: Optional[tuple] = None) -> List[Dict[str, Any]]:
        conn = self._get_connection()
        try:
            with conn.cursor(cursor_factory=extras.RealDictCursor) as cur:
                cur.execute(query, params) if params is not None else cur.execute(query)
                return [dict(r) for r in cur.fetchall()]
        finally:
            conn.close()

    def delete_pecas_by_chamados(self, chamados: list) -> None:
        """Remove registros anteriores de pecas para os chamados informados (espelho 1:1)."""
        clean = [str(c).strip() for c in chamados if c is not None and str(c).strip()]
        if not clean:
            return
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    f"DELETE FROM {_safe_ident(self.schema)}.pecas WHERE chamado = ANY(%s);",
                    (clean,),
                )
            conn.commit()
        finally:
            conn.close()

    def write_tuples_batch(
        self, columns: list, rows: list, table_name: str, conflict_column: Optional[str] = None
    ) -> int:
        if not rows:
            return 0
        target = f"{_safe_ident(self.schema)}.{_safe_ident(table_name)}"
        staging = f"temp_staging_{table_name}"
        cols_quoted = ", ".join(_safe_ident(c) for c in columns)
        conflict_cols = (
            [c.strip() for c in conflict_column.split(",") if c.strip()]
            if isinstance(conflict_column, str)
            else list(conflict_column or [])
        )

        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute(f"CREATE TEMP TABLE IF NOT EXISTS {_safe_ident(staging)} (LIKE {target} INCLUDING DEFAULTS);")
                cur.execute(f"TRUNCATE TABLE {_safe_ident(staging)};")
                placeholders = ", ".join(["%s"] * len(columns))
                extras.execute_batch(
                    cur,
                    f"INSERT INTO {_safe_ident(staging)} ({cols_quoted}) VALUES ({placeholders})",
                    rows,
                    page_size=1000,
                )
                if table_name == "pecas":
                    cur.execute(
                        f"""
                        INSERT INTO {target} ({cols_quoted})
                        SELECT DISTINCT ON ("chamado", "cod_aplic_desc", "acao", "ft") {cols_quoted}
                        FROM {_safe_ident(staging)}
                        ORDER BY "chamado", "cod_aplic_desc", "acao", "ft"
                        ON CONFLICT ("chamado", "cod_aplic_desc", "acao", "ft") DO NOTHING;
                        """
                    )
                elif conflict_cols and all(c in columns for c in conflict_cols):
                    conflict_sql = ", ".join(_safe_ident(c) for c in conflict_cols)
                    non_conflict = [c for c in columns if c not in conflict_cols]
                    on_conflict = (
                        "DO UPDATE SET " + ", ".join(f"{_safe_ident(c)} = EXCLUDED.{_safe_ident(c)}" for c in non_conflict)
                        if non_conflict
                        else "DO NOTHING"
                    )
                    cur.execute(
                        f"""
                        INSERT INTO {target} ({cols_quoted})
                        SELECT DISTINCT ON ({conflict_sql}) {cols_quoted}
                        FROM {_safe_ident(staging)}
                        ORDER BY {conflict_sql}
                        ON CONFLICT ({conflict_sql}) {on_conflict};
                        """
                    )
                else:
                    cur.execute(f"INSERT INTO {target} ({cols_quoted}) SELECT {cols_quoted} FROM {_safe_ident(staging)};")
            conn.commit()
            return len(rows)
        finally:
            conn.close()

    def write_polars_df(self, df, table_name: str, conflict_column: Optional[str] = None) -> int:
        """Persiste Polars DataFrame usando COPY em staging table + ON CONFLICT (tabela já deve existir via migration)."""
        if df is None or df.is_empty():
            return 0
        import polars as pl

        formatted_df = df
        for col, dtype in zip(df.columns, df.dtypes):
            if dtype == pl.Datetime:
                formatted_df = formatted_df.with_columns(pl.col(col).dt.to_string("%Y-%m-%d %H:%M:%S").alias(col))
            elif dtype == pl.Date:
                formatted_df = formatted_df.with_columns(pl.col(col).dt.to_string("%Y-%m-%d").alias(col))

        conflict_cols = (
            [c.strip() for c in conflict_column.split(",") if c.strip()]
            if isinstance(conflict_column, str)
            else list(conflict_column or [])
        )
        if conflict_cols and all(c in formatted_df.columns for c in conflict_cols):
            formatted_df = formatted_df.unique(subset=conflict_cols, keep="last")
        elif table_name == "pecas":
            pecas_cols = [c for c in ["chamado", "cod_aplic_desc", "acao", "ft"] if c in formatted_df.columns]
            if pecas_cols:
                formatted_df = formatted_df.unique(subset=pecas_cols, keep="first")

        rows_count = len(formatted_df)
        target = f"{_safe_ident(self.schema)}.{_safe_ident(table_name)}"
        staging = f"temp_staging_{table_name}"
        cols_quoted = ", ".join(_safe_ident(c) for c in formatted_df.columns)

        buffer = io.BytesIO()
        conn = self._get_connection()
        try:
            formatted_df.write_csv(buffer)
            buffer.seek(0)
            with conn.cursor() as cur:
                if not conflict_cols and table_name != "pecas":
                    copy_sql = f"COPY {target} ({cols_quoted}) FROM STDIN WITH (FORMAT csv, HEADER true, NULL '')"
                    cur.copy_expert(copy_sql, buffer)
                else:
                    cur.execute(
                        f"CREATE TEMP TABLE IF NOT EXISTS {_safe_ident(staging)} (LIKE {target} INCLUDING DEFAULTS);"
                    )
                    cur.execute(f"TRUNCATE TABLE {_safe_ident(staging)};")
                    copy_sql = f"COPY {_safe_ident(staging)} ({cols_quoted}) FROM STDIN WITH (FORMAT csv, HEADER true, NULL '')"
                    cur.copy_expert(copy_sql, buffer)

                    if table_name == "pecas":
                        cur.execute(
                            f"""
                            INSERT INTO {target} ({cols_quoted})
                            SELECT DISTINCT ON ("chamado", "cod_aplic_desc", "acao", "ft") {cols_quoted}
                            FROM {_safe_ident(staging)}
                            ORDER BY "chamado", "cod_aplic_desc", "acao", "ft"
                            ON CONFLICT ("chamado", "cod_aplic_desc", "acao", "ft") DO NOTHING;
                            """
                        )
                    else:
                        conflict_sql = ", ".join(_safe_ident(c) for c in conflict_cols)
                        non_conflict = [c for c in formatted_df.columns if c not in conflict_cols]
                        on_conflict = (
                            "DO UPDATE SET "
                            + ", ".join(f"{_safe_ident(c)} = EXCLUDED.{_safe_ident(c)}" for c in non_conflict)
                            if non_conflict
                            else "DO NOTHING"
                        )
                        cur.execute(
                            f"""
                            INSERT INTO {target} ({cols_quoted})
                            SELECT DISTINCT ON ({conflict_sql}) {cols_quoted}
                            FROM {_safe_ident(staging)}
                            ORDER BY {conflict_sql}
                            ON CONFLICT ({conflict_sql}) {on_conflict};
                            """
                        )
            conn.commit()
            logger.info("Gravados/atualizados %d registros em %s.", rows_count, target)
            return rows_count
        finally:
            buffer.close()
            conn.close()

    def get_sync_status(self) -> Optional[Dict[str, Any]]:
        try:
            conn = self._get_connection()
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        SELECT status, progresso, etapa, tabela_atual, total_linhas,
                               tempo_segundos, estimated_seconds_remaining, erro, detalhes
                        FROM public.tb_sync_status
                        WHERE id_sync = 1;
                        """
                    )
                    row = cur.fetchone()
                    if not row:
                        return None
                    detalhes = row[8] if isinstance(row[8], dict) else (json.loads(row[8]) if row[8] else {})
                    return {
                        "status": row[0],
                        "progress": row[1],
                        "step": row[2],
                        "current_table": row[3],
                        "total_rows": row[4] or 0,
                        "elapsed_seconds": float(row[5] or 0),
                        "estimated_seconds_remaining": row[6] or 0,
                        "error": row[7],
                        "tables": detalhes.get("tables", {}),
                        "periodo": detalhes.get("periodo", {}),
                    }
            finally:
                conn.close()
        except Exception as exc:
            logger.warning("Erro ao consultar tb_sync_status: %s", exc)
            return None

    def save_sync_status(self, tracker: dict) -> None:
        try:
            detalhes_json = json.dumps(
                {"tables": tracker.get("tables", {}), "periodo": tracker.get("periodo", {})}
            )
            conn = self._get_connection()
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        """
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
                        """,
                        (
                            tracker.get("status", "idle"),
                            tracker.get("progress", 0),
                            tracker.get("step", ""),
                            tracker.get("current_table"),
                            tracker.get("total_rows", 0),
                            tracker.get("elapsed_seconds", 0),
                            tracker.get("estimated_seconds_remaining", 0),
                            tracker.get("error"),
                            detalhes_json,
                        ),
                    )
                conn.commit()
            finally:
                conn.close()
        except Exception as exc:
            logger.warning("Erro ao persistir tb_sync_status: %s", exc)

    def abort_sync_status(self, error_msg: str = "Sincronização abortada.") -> None:
        try:
            conn = self._get_connection()
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        UPDATE public.tb_sync_status
                        SET status = 'failed',
                            progresso = 0,
                            etapa = 'Falha na sincronização',
                            erro = %s,
                            updated_at = NOW()
                        WHERE id_sync = 1;
                        """,
                        (error_msg,),
                    )
                conn.commit()
            finally:
                conn.close()
        except Exception as exc:
            logger.warning("Erro ao abortar tb_sync_status: %s", exc)

    def save_upload_progress(
        self,
        task_id: str,
        status: str,
        progress: int,
        message: str,
        tipo_planilha: Optional[str] = None,
        filename: Optional[str] = None,
        criado_por: Optional[str] = None,
        detalhes: Optional[Dict[str, Any]] = None,
    ) -> None:
        try:
            conn = self._get_connection()
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO public.tb_upload_progress (
                            task_id, status, progress, message, tipo_planilha, filename, criado_por, detalhes, updated_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, CURRENT_TIMESTAMP)
                        ON CONFLICT (task_id) DO UPDATE SET
                            status = EXCLUDED.status,
                            progress = EXCLUDED.progress,
                            message = EXCLUDED.message,
                            detalhes = EXCLUDED.detalhes,
                            updated_at = CURRENT_TIMESTAMP;
                        """,
                        (
                            task_id,
                            status,
                            progress,
                            message,
                            tipo_planilha,
                            filename,
                            criado_por,
                            json.dumps(detalhes or {}),
                        ),
                    )
                conn.commit()
            finally:
                conn.close()
        except Exception as exc:
            logger.warning("Erro ao persistir tb_upload_progress (%s): %s", task_id, exc)

    def get_upload_progress(self, task_id: str) -> Optional[Dict[str, Any]]:
        try:
            conn = self._get_connection()
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        SELECT task_id, status, progress, message, tipo_planilha, filename, detalhes, updated_at
                        FROM public.tb_upload_progress
                        WHERE task_id = %s;
                        """,
                        (task_id,),
                    )
                    row = cur.fetchone()
                    if not row:
                        return None
                    detalhes = row[6] if isinstance(row[6], dict) else (json.loads(row[6]) if row[6] else {})
                    return {
                        "task_id": row[0],
                        "status": row[1],
                        "progress": row[2],
                        "message": row[3],
                        "type": row[4],
                        "filename": row[5],
                        "details": detalhes,
                        "timestamp": row[7].isoformat() if row[7] else None,
                    }
            finally:
                conn.close()
        except Exception as exc:
            logger.warning("Erro ao ler tb_upload_progress (%s): %s", task_id, exc)
            return None


PostgresClient = PostgreSQLClient
