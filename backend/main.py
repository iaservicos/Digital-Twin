"""
Digital Twin (Brilha+) — Backend FastAPI Unificado (app + api, porta 8080).
Alinhado aos padrões Positivo Tecnologia (OpenTelemetry, JSON logs, CORS restrito,
erros genéricos com trace_id, health/live + health/ready, /api/v1).
"""

import logging
import time
from datetime import datetime, timezone
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from backend.core import config
from backend.core.database import check_db_ready
from backend.core.observability import get_current_trace_context, setup_opentelemetry
from backend.routes import alertas, auditoria, auth, campanhas, dashboard, ingest, perfil, tecnicos

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Digital Twin — Brilha+ API",
    description="API unificada de indicadores, gestão e ingestão (Positivo Tecnologia)",
    version="1.0.0",
    docs_url="/api/v1/docs" if config.ENVIRONMENT != "production" else None,
    redoc_url=None,
    openapi_url="/api/v1/openapi.json" if config.ENVIRONMENT != "production" else None,
)

setup_opentelemetry(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Requested-With"],
)


@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = (time.time() - start_time) * 1000.0
    response.headers["X-Process-Time-Ms"] = f"{process_time:.2f}"
    return response


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    trace_ctx = get_current_trace_context()
    logger.exception("Erro não tratado em %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Erro interno do servidor.",
            "trace_id": trace_ctx.get("trace_id") or None,
        },
    )


@app.get("/health", tags=["Saúde"])
@app.get("/api/v1/health", tags=["Saúde"])
def healthcheck():
    return {
        "status": "UP",
        "service": config.OTEL_SERVICE_NAME,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/health/live", tags=["Saúde"])
def liveness():
    return {"status": "alive"}


@app.get("/health/ready", tags=["Saúde"])
def readiness():
    if check_db_ready():
        return {"status": "ready"}
    return JSONResponse(status_code=503, content={"status": "unavailable"})


for router in [
    auth.router,
    dashboard.router,
    campanhas.router,
    tecnicos.router,
    perfil.router,
    auditoria.router,
    ingest.router,
    alertas.router,
]:
    app.include_router(router, prefix="/api/v1")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.main:app", host="0.0.0.0", port=8080, reload=True)
