import logging
import time
from datetime import datetime
from fastapi import FastAPI, Request, Depends
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

try:
    from backend.core.security import get_current_moderador
    from backend.core.observability import setup_observability, current_trace_id
except ImportError:
    from core.security import get_current_moderador
    from core.observability import setup_observability, current_trace_id
try:
    from backend.routes import auth, dashboard, campanhas, tecnicos, perfil, auditoria, ingest
except ImportError:
    from routes import auth, dashboard, campanhas, tecnicos, perfil, auditoria, ingest


logger = logging.getLogger(__name__)

app = FastAPI(
    title="Digital Twin API (Backend Unificado)",
    description="Backend unificado de alta performance com rotas de negócio e ingestão Databricks",
    version="1.0.0",
)

# Configuração de CORS compatível com credenciais para desenvolvimento e produção
origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:8080",
    "http://127.0.0.1:8080",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Middleware para logging de tempo de resposta
@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start_time = time.time()
    try:
        response = await call_next(request)
    except Exception:
        # Erro não tratado: registra com o trace_id (o span ainda está ativo aqui) e devolve o erro estruturado
        # do padrão de API ({error, code, trace_id}), para o cliente poder informar o trace_id ao suporte.
        logger.exception("Erro não tratado em %s %s", request.method, request.url.path)
        response = JSONResponse(
            status_code=500,
            content={"error": "Erro interno do servidor", "code": "ERR_INTERNAL", "trace_id": current_trace_id()},
        )
    process_time = (time.time() - start_time) * 1000.0
    response.headers["X-Process-Time-Ms"] = f"{process_time:.2f}"
    trace_id = current_trace_id()
    if trace_id:
        response.headers["X-Trace-Id"] = trace_id
    return response


# Rotas de Healthcheck & Probes Kubernetes
@app.get("/health")
@app.get("/api/v1/health")
def healthcheck():
    return {"status": "UP", "service": "digitaltwin-backend", "timestamp": datetime.now().isoformat()}


@app.get("/health/live")
@app.get("/api/v1/health/live")
def liveness_probe():
    """Liveness probe do Kubernetes: verifica se o processo Uvicorn/FastAPI está responsivo."""
    return {
        "status": "UP",
        "service": "digitaltwin-backend",
        "check": "liveness",
        "timestamp": datetime.now().isoformat(),
    }


@app.get("/health/ready")
@app.get("/api/v1/health/ready")
def readiness_probe():
    """Readiness probe do Kubernetes: verifica se a conexão com o PostgreSQL está ativa."""
    try:
        try:
            from backend.core.database import get_db_cursor
        except ImportError:
            from core.database import get_db_cursor
        with get_db_cursor() as cur:
            cur.execute("SELECT 1;")
            cur.fetchone()
        return {
            "status": "UP",
            "service": "digitaltwin-backend",
            "check": "readiness",
            "database": "connected",
            "timestamp": datetime.now().isoformat(),
        }
    except Exception:
        return JSONResponse(
            status_code=503,
            content={
                "status": "DOWN",
                "service": "digitaltwin-backend",
                "check": "readiness",
                "database": "unreachable",
                "error": "Database unreachable",
                "timestamp": datetime.now().isoformat(),
            },
        )


@app.get("/api/v1/diagnostic")
def diagnostic(current_user: dict = Depends(get_current_moderador)):
    postgres_status = {}
    try:
        try:
            from backend.core.database import get_db_cursor
        except ImportError:
            from core.database import get_db_cursor
        with get_db_cursor() as cur:
            cur.execute("SELECT current_database() as db;")
            db_info = cur.fetchone()
        postgres_status = {"status": "CONECTADO", "database": db_info.get("db") if db_info else "postgres"}
    except Exception:
        postgres_status = {"status": "FALHA_CONEXAO", "error": "Erro ao conectar ao banco de dados"}

    databricks_status = {}
    try:
        try:
            from backend.connectors.databricks_client import DatabricksClient
        except ImportError:
            from connectors.databricks_client import DatabricksClient
        db_client = DatabricksClient()
        databricks_status = {
            "status": "CONECTADO" if bool(db_client.access_token) else "NAO_CONFIGURADO",
            "token_configured": bool(db_client.access_token),
            "catalog": db_client.catalog,
            "schema": db_client.schema,
        }
    except Exception:
        databricks_status = {"status": "FALHA_CONEXAO", "error": "Erro ao consultar Databricks"}

    return {
        "status": postgres_status.get("status", "DESCONHECIDO"),
        "postgres": postgres_status,
        "databricks": databricks_status,
        "timestamp": datetime.now().isoformat(),
    }


# Inclui os roteadores com prefixo vazio (ex: /auth/login) e prefixo /api/v1 (ex: /api/v1/auth/login)
for router in [
    auth.router,
    dashboard.router,
    campanhas.router,
    tecnicos.router,
    perfil.router,
    auditoria.router,
    ingest.router,
]:
    app.include_router(router)
    app.include_router(router, prefix="/api/v1")

# Observabilidade (logs JSON e OpenTelemetry). Chamado por último: o middleware do OpenTelemetry
# passa a ser o mais externo e o span já está ativo quando o X-Trace-Id é escrito.
setup_observability(app)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.main:app", host="0.0.0.0", port=8080, reload=True)
