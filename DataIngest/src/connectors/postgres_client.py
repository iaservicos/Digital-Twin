"""
Cliente de carregamento e persistência para o banco de dados PostgreSQL.
Utiliza psycopg v3 com suporte a inserção otimizada via COPY FROM STDIN e staging upsert.
"""

import logging
import io
import polars as pl
import psycopg
from src.config import settings

logger = logging.getLogger(__name__)


class PostgreSQLClient:
    def __init__(self) -> None:
        self.host = settings.POSTGRES_HOST
        self.port = int(settings.POSTGRES_PORT)
        self.dbname = settings.POSTGRES_DB
        self.user = settings.POSTGRES_USER
        self.password = settings.POSTGRES_PASSWORD
        self.schema = settings.POSTGRES_SCHEMA

    def _get_connection(self):
        """Abre uma conexão direta com o PostgreSQL (Supabase) usando os parâmetros do .env."""
        conn = psycopg.connect(
            host=self.host,
            port=self.port,
            dbname=self.dbname,
            user=self.user,
            password=self.password,
            sslmode="require",
            autocommit=True,
            prepare_threshold=None,
            connect_timeout=15,
        )
        with conn.cursor() as cur:
            cur.execute("SET default_transaction_read_only = off;")
        return conn

    def execute_query(self, query: str) -> None:
        """
        Executa uma query DML arbitrária (DELETE, UPDATE, INSERT) no banco de dados
        e efetua o commit automático.
        """
        with self._get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query)
                conn.commit()

    def delete_pecas_by_chamados(self, chamados: list) -> None:
        """Remove registros anteriores de pecas para os chamados informados (espelho 1:1 do Databricks)."""
        clean = [str(c).strip() for c in chamados if c is not None and str(c).strip()]
        if not clean:
            return
        with self._get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(f"DELETE FROM {self.schema}.pecas WHERE chamado = ANY(%s);", (clean,))
                conn.commit()

    def write_polars_df(
        self, 
        df: pl.DataFrame, 
        table_name: str, 
        conflict_column: str = None
    ) -> int:
        """
        Escreve um Polars DataFrame na tabela de destino no PostgreSQL utilizando COPY em staging table
        e inserção com ON CONFLICT. Se a tabela não existir no banco, cria automaticamente.
        """
        if df.is_empty():
            logger.info(f"DataFrame vazio para '{table_name}'. Nenhum registro gravado.")
            return 0

        target_table = f"{self.schema}.{table_name}"
        rows_count = len(df)

        # Tratar tipos de data/datetime para string ISO no Polars para evitar erros no COPY CSV
        formatted_df = df
        for col, dtype in zip(df.columns, df.dtypes):
            if dtype == pl.Datetime:
                formatted_df = formatted_df.with_columns(pl.col(col).dt.to_string("%Y-%m-%d %H:%M:%S").alias(col))
            elif dtype == pl.Date:
                formatted_df = formatted_df.with_columns(pl.col(col).dt.to_string("%Y-%m-%d").alias(col))

        if isinstance(conflict_column, str):
            conflict_cols = [c.strip() for c in conflict_column.split(",") if c.strip()]
        elif isinstance(conflict_column, (list, tuple)):
            conflict_cols = [str(c).strip() for c in conflict_column if str(c).strip()]
        else:
            conflict_cols = []

        if conflict_cols and all(c in formatted_df.columns for c in conflict_cols):
            formatted_df = formatted_df.unique(subset=conflict_cols, keep="last")
            rows_count = len(formatted_df)
        elif table_name == "pecas":
            pecas_unique_cols = [c for c in ["chamado", "cod_aplic_desc", "acao", "ft"] if c in formatted_df.columns]
            if pecas_unique_cols:
                formatted_df = formatted_df.unique(subset=pecas_unique_cols, keep="first")
                rows_count = len(formatted_df)

        columns_list = [f'"{c}"' for c in formatted_df.columns]
        columns_formatted = ", ".join(columns_list)

        with self._get_connection() as conn:
            with conn.cursor() as cur:
                # 1. Verificar se a tabela de destino existe; se não, criar dinamicamente
                cur.execute("""
                    SELECT EXISTS (
                        SELECT 1 FROM information_schema.tables 
                        WHERE table_schema = %s AND table_name = %s
                    );
                """, (self.schema, table_name))
                table_exists = cur.fetchone()[0]

                if not table_exists:
                    logger.info(f"Tabela '{target_table}' não encontrada. Criando dinamicamente...")
                    col_defs = []
                    for col, dtype in zip(df.columns, df.dtypes):
                        pg_type = "TEXT"
                        if dtype in (pl.Int64, pl.UInt64):
                            pg_type = "BIGINT"
                        elif dtype in (pl.Int32, pl.Int16, pl.Int8, pl.UInt32, pl.UInt16, pl.UInt8):
                            pg_type = "INT"
                        elif dtype in (pl.Float64, pl.Float32):
                            pg_type = "DOUBLE PRECISION"
                        elif dtype == pl.Boolean:
                            pg_type = "BOOLEAN"
                        elif dtype == pl.Datetime:
                            pg_type = "TIMESTAMP"
                        elif dtype == pl.Date:
                            pg_type = "DATE"

                        pk_clause = " PRIMARY KEY" if len(conflict_cols) == 1 and col == conflict_cols[0] else ""
                        col_defs.append(f'"{col}" {pg_type}{pk_clause}')

                    if len(conflict_cols) > 1 and all(c in df.columns for c in conflict_cols):
                        pk_cols_sql = ", ".join(f'"{c}"' for c in conflict_cols)
                        col_defs.append(f"PRIMARY KEY ({pk_cols_sql})")

                    create_table_sql = f"CREATE TABLE IF NOT EXISTS {target_table} ({', '.join(col_defs)});"
                    cur.execute(create_table_sql)
                    conn.commit()

                buffer = io.BytesIO()
                try:
                    formatted_df.write_csv(buffer)
                    buffer.seek(0)
                    del formatted_df

                    if table_name == "pecas":
                        # Staging seguro para pecas para respeitar o índice único idx_pecas_unique_chamado_peca_acao_ft
                        temp_table = f"temp_staging_{table_name}"
                        cur.execute(f"CREATE TEMP TABLE IF NOT EXISTS {temp_table} (LIKE {target_table} INCLUDING DEFAULTS);")
                        cur.execute(f"TRUNCATE TABLE {temp_table};")

                        copy_query = f"COPY {temp_table} ({columns_formatted}) FROM STDIN WITH (FORMAT csv, HEADER true, NULL '')"
                        with cur.copy(copy_query) as copy:
                            while data := buffer.read(65536):
                                copy.write(data)

                        merge_sql = f"""
                            INSERT INTO {target_table} ({columns_formatted})
                            SELECT DISTINCT ON ("chamado", "cod_aplic_desc", "acao", "ft") {columns_formatted} 
                            FROM {temp_table}
                            ORDER BY "chamado", "cod_aplic_desc", "acao", "ft"
                            ON CONFLICT ("chamado", "cod_aplic_desc", "acao", "ft") DO NOTHING;
                        """
                        cur.execute(merge_sql)
                        conn.commit()
                    elif not conflict_cols:
                        # Carregamento direto ultra-rápido via COPY sem necessidade de tabela temporária
                        copy_query = f"COPY {target_table} ({columns_formatted}) FROM STDIN WITH (FORMAT csv, HEADER true, NULL '')"
                        with cur.copy(copy_query) as copy:
                            while data := buffer.read(65536):
                                copy.write(data)
                        conn.commit()
                    else:
                        # 2. Criar tabela temporária de staging idêntica à de destino para upsert
                        temp_table = f"temp_staging_{table_name}"
                        cur.execute(f"CREATE TEMP TABLE IF NOT EXISTS {temp_table} (LIKE {target_table} INCLUDING DEFAULTS);")
                        cur.execute(f"TRUNCATE TABLE {temp_table};")

                        copy_query = f"COPY {temp_table} ({columns_formatted}) FROM STDIN WITH (FORMAT csv, HEADER true, NULL '')"
                        with cur.copy(copy_query) as copy:
                            while data := buffer.read(65536):
                                copy.write(data)

                        # Transferência com ON CONFLICT e DISTINCT ON para eliminar CardinalityViolation e duplicatas
                        conflict_cols_sql = ", ".join(f'"{c}"' for c in conflict_cols)
                        non_conflict_cols = [c for c in df.columns if c not in conflict_cols]
                        update_assignments = ", ".join([f'"{c}" = EXCLUDED."{c}"' for c in non_conflict_cols])
                        on_conflict_clause = (
                            f"DO UPDATE SET {update_assignments}"
                            if update_assignments
                            else "DO NOTHING"
                        )

                        merge_sql = f"""
                            INSERT INTO {target_table} ({columns_formatted})
                            SELECT DISTINCT ON ({conflict_cols_sql}) {columns_formatted} 
                            FROM {temp_table}
                            ORDER BY {conflict_cols_sql}
                            ON CONFLICT ({conflict_cols_sql}) {on_conflict_clause};
                        """
                        cur.execute(merge_sql)
                        conn.commit()
                finally:
                    buffer.close()
                    del buffer

        logger.info(f"Gravados/Atualizados {rows_count} registros com sucesso na tabela '{target_table}'.")
        return rows_count

    def save_sync_status(self, tracker: dict) -> None:
        """Persiste o tracker de sincronização no PostgreSQL (Supabase) para leitura em tempo real pela Vercel."""
        import json
        try:
            with self._get_connection() as conn:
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
        except Exception as e:
            logger.warning(f"Erro ao persistir status de sync no banco: {e}")

    def abort_sync_status(self, error_msg: str = "Sincronização abortada") -> None:
        """Marca o status no banco imediatamente como falho, evitando loops infinitos no frontend."""
        try:
            with self._get_connection() as conn:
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
        except Exception as e:
            logger.warning(f"Erro ao abortar status no banco: {e}")


# Alias para retrocompatibilidade
PostgresClient = PostgreSQLClient
