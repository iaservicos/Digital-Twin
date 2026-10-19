import os
from dotenv import load_dotenv

# Carrega variáveis de ambiente do .env da raiz do projeto ou cwd
for env_candidate in [
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".env")),
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".env")),
]:
    if os.path.exists(env_candidate):
        load_dotenv(dotenv_path=env_candidate)
        break
load_dotenv()

# Suporte dual a variáveis DB_* (padrão de primeiro deploy corporativo / containers) e POSTGRES_* (Supabase)
# Também suporta parsing completo de DATABASE_URL caso fornecida
_db_url = os.getenv("DATABASE_URL", "").strip()
_url_parsed = {}
if _db_url:
    try:
        from urllib.parse import urlparse

        _u = urlparse(_db_url)
        _url_parsed = {
            "host": _u.hostname or "",
            "port": _u.port,
            "db": (_u.path or "").lstrip("/"),
            "user": _u.username or "",
            "password": _u.password or "",
        }
    except Exception:
        pass

POSTGRES_HOST = (os.getenv("DB_HOST") or os.getenv("POSTGRES_HOST") or _url_parsed.get("host") or "localhost").strip()

_port_raw = (
    os.getenv("DB_PORT")
    or os.getenv("POSTGRES_PORT")
    or (_url_parsed.get("port") if _url_parsed.get("port") else None)
    or ("6543" if "pooler.supabase.com" in POSTGRES_HOST else "5432")
)
POSTGRES_PORT = int(str(_port_raw).strip())

POSTGRES_DB = (
    os.getenv("DB_NAME") or os.getenv("DB_DATABASE") or os.getenv("POSTGRES_DB") or _url_parsed.get("db") or "postgres"
).strip()

POSTGRES_USER = (
    os.getenv("DB_USER")
    or os.getenv("DB_USERNAME")
    or os.getenv("POSTGRES_USER")
    or _url_parsed.get("user")
    or "postgres"
).strip()

POSTGRES_PASSWORD = (
    os.getenv("DB_PASSWORD") or os.getenv("POSTGRES_PASSWORD") or _url_parsed.get("password") or ""
).strip()

POSTGRES_SCHEMA = (os.getenv("DB_SCHEMA") or os.getenv("POSTGRES_SCHEMA") or "public").strip()

POSTGRES_SSLMODE = (
    os.getenv("DB_SSLMODE") or os.getenv("POSTGRES_SSLMODE") or ("require" if "supabase" in POSTGRES_HOST else "prefer")
).strip()

JWT_SECRET = os.getenv("JWT_SECRET", "").strip()
JWT_ALGORITHM = "HS384"
JWT_EXPIRATION_SECONDS = 86400  # 24 horas

ADMIN_MATRICULA = os.getenv("ADMIN_MATRICULA", "").strip()
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "").strip()

# Databricks Configs
DATABRICKS_SERVER_HOSTNAME = os.getenv("DATABRICKS_SERVER_HOSTNAME", os.getenv("DATABRICKS_HOST", "")).strip()
DATABRICKS_HTTP_PATH = os.getenv("DATABRICKS_HTTP_PATH", "").strip()
DATABRICKS_ACCESS_TOKEN = os.getenv(
    "DATABRICKS_ACCESS_TOKEN", os.getenv("DATABRICKS_TOKEN", os.getenv("DATABRICKS_PAT", ""))
).strip()
DATABRICKS_CATALOG = os.getenv("DATABRICKS_CATALOG", "datalake_prod").strip()
DATABRICKS_SCHEMA = os.getenv("DATABRICKS_SCHEMA", "indicadores_servicos").strip()
BATCH_SIZE = int(os.getenv("BATCH_SIZE", "50000"))
DATA_INGEST_API_KEY = os.getenv("DATA_INGEST_API_KEY", "").strip()


class _Settings:
    """Objeto de compatibilidade para módulos importados de DataIngest."""

    def __getattr__(self, name: str):
        return globals().get(name, os.getenv(name, ""))


settings = _Settings()
