import os
from urllib.parse import unquote, urlparse
from dotenv import load_dotenv

for env_candidate in [
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".env")),
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".env")),
]:
    if os.path.exists(env_candidate):
        load_dotenv(dotenv_path=env_candidate)
        break
load_dotenv()


def _parse_db_connection_string(conn_str: str) -> dict:
    raw = (conn_str or "").strip()
    if not raw or raw == "troque-aqui":
        return {}
    parsed = urlparse(raw)
    if parsed.scheme not in ("postgres", "postgresql"):
        return {}
    return {
        "host": parsed.hostname or "",
        "port": str(parsed.port or 5432),
        "dbname": (parsed.path or "").lstrip("/") or "postgres",
        "user": unquote(parsed.username or ""),
        "password": unquote(parsed.password or ""),
    }


_conn_parts = _parse_db_connection_string(os.getenv("DB_CONNECTION_STRING", ""))

# Prioriza as 6 chaves DB_* oficiais do Primeiro Deploy Positivo; aceita POSTGRES_* em dev local.
POSTGRES_HOST = (
    os.getenv("DB_HOST")
    or _conn_parts.get("host")
    or os.getenv("POSTGRES_HOST")
    or ""
).strip()

_raw_port = (
    os.getenv("DB_PORT")
    or _conn_parts.get("port")
    or os.getenv("POSTGRES_PORT")
    or "5432"
).strip()
POSTGRES_PORT = int(_raw_port) if _raw_port.isdigit() else 5432

POSTGRES_DB = (
    os.getenv("DB_NAME")
    or _conn_parts.get("dbname")
    or os.getenv("POSTGRES_DB")
    or "postgres"
).strip()

POSTGRES_USER = (
    os.getenv("DB_USER")
    or _conn_parts.get("user")
    or os.getenv("POSTGRES_USER")
    or ""
).strip()

POSTGRES_PASSWORD = (
    os.getenv("DB_PASSWORD")
    or _conn_parts.get("password")
    or os.getenv("POSTGRES_PASSWORD")
    or ""
).strip()

# Padrão Positivo Primeiro Deploy: sempre schema 'public'
POSTGRES_SCHEMA = (os.getenv("POSTGRES_SCHEMA") or "public").strip() or "public"
DB_SSLMODE = (os.getenv("DB_SSLMODE") or os.getenv("POSTGRES_SSLMODE") or "require").strip()
DB_CONNECT_TIMEOUT = int((os.getenv("DB_CONNECT_TIMEOUT") or "10").strip())

# Autenticação: 'local' (exceção transitória E02 em QA/dev) ou 'sso' (Microsoft Entra ID RS256/JWKS)
AUTH_MODE = (os.getenv("AUTH_MODE") or "local").strip().lower()
JWT_SECRET = (os.getenv("JWT_SECRET") or "").strip()
JWT_ALGORITHM = (os.getenv("JWT_ALGORITHM") or "HS384").strip()
JWT_EXPIRATION_SECONDS = int((os.getenv("JWT_EXPIRATION_SECONDS") or "900").strip())  # 15 min (DevSeg 6.7-8)
DEFAULT_USER_PASSWORD = (os.getenv("DEFAULT_USER_PASSWORD") or "").strip()

# Microsoft Entra ID (SSO OAuth 2.0 / OIDC)
ENTRA_TENANT_ID = (os.getenv("ENTRA_TENANT_ID") or "").strip()
ENTRA_CLIENT_ID = (os.getenv("ENTRA_CLIENT_ID") or "").strip()
ENTRA_AUDIENCE = (os.getenv("ENTRA_AUDIENCE") or ENTRA_CLIENT_ID).strip()
ENTRA_ISSUER = (
    os.getenv("ENTRA_ISSUER")
    or (f"https://login.microsoftonline.com/{ENTRA_TENANT_ID}/v2.0" if ENTRA_TENANT_ID else "")
).strip()
ENTRA_JWKS_URL = (
    os.getenv("ENTRA_JWKS_URL")
    or (
        f"https://login.microsoftonline.com/{ENTRA_TENANT_ID}/discovery/v2.0/keys"
        if ENTRA_TENANT_ID
        else ""
    )
).strip()

# CORS explícito (nunca '*' com credentials=True)
_raw_cors = (
    os.getenv("CORS_ORIGINS")
    or "http://localhost:3000,http://127.0.0.1:3000,http://localhost:3001,http://localhost:5173,http://localhost:8080"
).strip()
CORS_ORIGINS = [o.strip().rstrip("/") for o in _raw_cors.split(",") if o.strip() and o.strip() != "*"]

# Databricks (Data Lake Positivo — sem hostname/http_path hardcoded)
DATABRICKS_SERVER_HOSTNAME = (
    os.getenv("DATABRICKS_SERVER_HOSTNAME") or os.getenv("DATABRICKS_HOST") or ""
).strip()
DATABRICKS_HTTP_PATH = (os.getenv("DATABRICKS_HTTP_PATH") or "").strip()
DATABRICKS_ACCESS_TOKEN = (
    os.getenv("DATABRICKS_ACCESS_TOKEN") or os.getenv("DATABRICKS_TOKEN") or ""
).strip()
DATABRICKS_CATALOG = (os.getenv("DATABRICKS_CATALOG") or "datalake_prod").strip()
DATABRICKS_SCHEMA = (os.getenv("DATABRICKS_SCHEMA") or "indicadores_servicos").strip()
BATCH_SIZE = int((os.getenv("BATCH_SIZE") or "5000").strip())

# Upload
MAX_UPLOAD_MB = int((os.getenv("MAX_UPLOAD_MB") or "25").strip())

# Observabilidade (OpenTelemetry)
OTEL_EXPORTER_OTLP_ENDPOINT = (os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT") or "").strip()
OTEL_EXPORTER_OTLP_PROTOCOL = (os.getenv("OTEL_EXPORTER_OTLP_PROTOCOL") or "grpc").strip().lower()
OTEL_SERVICE_NAME = (os.getenv("OTEL_SERVICE_NAME") or "digitaltwin-api-v1").strip()
OTEL_RESOURCE_ATTRIBUTES = (os.getenv("OTEL_RESOURCE_ATTRIBUTES") or "").strip()
LOG_LEVEL = (os.getenv("LOG_LEVEL") or "INFO").strip().upper()
ENVIRONMENT = (os.getenv("ENVIRONMENT") or os.getenv("APP_ENV") or "development").strip().lower()
