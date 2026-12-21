"""
Cliente Databricks SQL Warehouse unificado (sem host/http_path hardcoded).
Credenciais e catálogo vêm exclusivamente de backend.core.config (APP_SECRETS / VaultSecrets).
"""

import logging
from typing import Any, Dict, Generator, Optional
from backend.core import config

logger = logging.getLogger(__name__)


class DatabricksClient:
    def __init__(self) -> None:
        self.server_hostname = config.DATABRICKS_SERVER_HOSTNAME
        self.http_path = config.DATABRICKS_HTTP_PATH
        self.access_token = config.DATABRICKS_ACCESS_TOKEN
        self.catalog = config.DATABRICKS_CATALOG
        self.schema = config.DATABRICKS_SCHEMA
        self.batch_size = config.BATCH_SIZE

    def _get_connection(self) -> Any:
        if not self.server_hostname or not self.http_path or not self.access_token:
            raise RuntimeError(
                "Credenciais do Databricks não configuradas "
                "(DATABRICKS_SERVER_HOSTNAME, DATABRICKS_HTTP_PATH, DATABRICKS_ACCESS_TOKEN)."
            )
        from databricks import sql

        logger.info("Estabelecendo conexão com Databricks SQL Warehouse...")
        return sql.connect(
            server_hostname=self.server_hostname,
            http_path=self.http_path,
            access_token=self.access_token,
            catalog=self.catalog,
            schema=self.schema,
        )

    def fetch_native_batches(
        self, query: str, parameters: Optional[Dict[str, Any]] = None, batch_size: Optional[int] = None
    ) -> Generator[tuple, None, None]:
        """Executa consulta parametrizada no Databricks e retorna gerador (colunas, tuplas)."""
        size = batch_size or self.batch_size
        logger.info("Executando query Databricks (lote nativo: %s)...", size)
        with self._get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(query, parameters=parameters) if parameters else cursor.execute(query)
                cols = [desc[0] for desc in cursor.description] if cursor.description else []
                while True:
                    rows = cursor.fetchmany(size)
                    if not rows:
                        break
                    yield cols, rows

    def fetch_arrow_batches(
        self, query: str, parameters: Optional[Dict[str, Any]] = None, batch_size: Optional[int] = None
    ) -> Generator[Any, None, None]:
        """Executa consulta parametrizada no Databricks e retorna gerador de PyArrow RecordBatches."""
        size = batch_size or self.batch_size
        logger.info("Executando query Databricks (lote Arrow: %s)...", size)
        with self._get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(query, parameters=parameters) if parameters else cursor.execute(query)
                while True:
                    batch = cursor.fetchmany_arrow(size)
                    if not batch or len(batch) == 0:
                        break
                    yield batch
