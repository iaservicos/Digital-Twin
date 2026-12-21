"""
Rotas unificadas de Ingestão, Sincronização Databricks e Recálculo.
- Protegidas por RBAC (somente perfil MODERADOR via Bearer JWT; sem X-API-Key no browser).
- Uploads validados (extensão, assinatura, tamanho máximo) com progresso persistido em tb_upload_progress.
- Zero SQL por f-string sem validação estrita de formato/tipo.
"""

import logging
import os
import re
import threading
import time
import uuid
from typing import Any, Dict, Optional
from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, field_validator
from backend.connectors.postgres_client import PostgreSQLClient
from backend.core import config
from backend.core.security import require_moderador
from backend.services.calculo_pontuacao import CalculoPontuacaoService
from backend.services.etl_service import ETLService, sync_status_tracker
from backend.services.spreadsheet_service import SpreadsheetIngestService

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Ingestão & Sincronização"], dependencies=[Depends(require_moderador)])
_sync_lock = threading.Lock()

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_ALLOWED_UPLOAD_TYPES = {"BaseDL", "Parts", "Reincidencia", "EncerradosRRC"}
_ALLOWED_EXTENSIONS = {".xlsx", ".xls", ".csv"}
_ZIP_MAGIC = b"PK\x03\x04"
_OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"


class SyncRequest(BaseModel):
    data_inicio: Optional[str] = None
    data_fim: Optional[str] = None
    limit_per_table: Optional[int] = None

    @field_validator("data_inicio", "data_fim")
    @classmethod
    def validate_iso_date(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v == "":
            return None
        clean = v.strip()
        if not _DATE_RE.match(clean):
            raise ValueError("Data deve estar no formato YYYY-MM-DD.")
        return clean

    @field_validator("limit_per_table")
    @classmethod
    def validate_limit(cls, v: Optional[int]) -> Optional[int]:
        if v is not None and (v < 1 or v > 500000):
            raise ValueError("limit_per_table deve estar entre 1 e 500000.")
        return v


def _execute_step_locked(step_name: str, step_fn) -> Dict[str, Any]:
    if not _sync_lock.acquire(blocking=False):
        raise HTTPException(
            status_code=409,
            detail="Já existe uma sincronização em andamento. Aguarde a conclusão.",
        )
    try:
        res = step_fn()
        return {"status": "success", "step": step_name, "summary": res}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Erro na etapa de sincronização '%s'.", step_name)
        raise HTTPException(status_code=500, detail=f"Erro interno na etapa de {step_name}.")
    finally:
        _sync_lock.release()


def _validate_upload_file(filename: str, contents: bytes) -> str:
    safe_name = os.path.basename(filename or "upload").strip()
    _, ext = os.path.splitext(safe_name.lower())
    if ext not in _ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Extensão inválida. Envie arquivo .xlsx, .xls ou .csv.",
        )
    max_bytes = config.MAX_UPLOAD_MB * 1024 * 1024
    if not contents:
        raise HTTPException(status_code=400, detail="Arquivo vazio recebido.")
    if len(contents) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Arquivo excede o limite máximo de {config.MAX_UPLOAD_MB} MB.",
        )
    if ext == ".xlsx" and not contents.startswith(_ZIP_MAGIC):
        raise HTTPException(status_code=400, detail="Assinatura inválida para arquivo .xlsx.")
    if ext == ".xls" and not contents.startswith(_OLE_MAGIC):
        raise HTTPException(status_code=400, detail="Assinatura inválida para arquivo .xls.")
    return safe_name


@router.get("/sync/status", response_model=Dict[str, Any])
def get_sync_status() -> Dict[str, Any]:
    db_status = PostgreSQLClient().get_sync_status()
    if db_status:
        return db_status
    return sync_status_tracker


@router.post("/sync/status/abort", response_model=Dict[str, Any])
def abort_sync_endpoint(body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    err_msg = (body or {}).get("error", "Sincronização abortada pelo moderador.")
    PostgreSQLClient().abort_sync_status(str(err_msg)[:250])
    return {"status": "success", "message": "Status abortado."}


@router.post("/sync/step/chamados", response_model=Dict[str, Any])
def sync_step_chamados_endpoint(body: Optional[SyncRequest] = None) -> Dict[str, Any]:
    req = body or SyncRequest()
    return _execute_step_locked(
        "chamados",
        lambda: ETLService().sync_step_chamados(req.data_inicio, req.data_fim, req.limit_per_table),
    )


@router.post("/sync/step/reincidentes", response_model=Dict[str, Any])
def sync_step_reincidentes_endpoint(body: Optional[SyncRequest] = None) -> Dict[str, Any]:
    req = body or SyncRequest()
    return _execute_step_locked(
        "reincidentes",
        lambda: ETLService().sync_step_reincidentes(req.data_inicio, req.data_fim, req.limit_per_table),
    )


@router.post("/sync/step/pecas", response_model=Dict[str, Any])
def sync_step_pecas_endpoint(body: Optional[SyncRequest] = None) -> Dict[str, Any]:
    req = body or SyncRequest()
    return _execute_step_locked(
        "pecas",
        lambda: ETLService().sync_step_pecas(req.data_inicio, req.data_fim, req.limit_per_table),
    )


@router.post("/sync/step/consolidar", response_model=Dict[str, Any])
def sync_step_consolidar_endpoint(body: Optional[SyncRequest] = None) -> Dict[str, Any]:
    req = body or SyncRequest()
    return _execute_step_locked(
        "consolidar",
        lambda: ETLService().sync_step_consolidar(req.data_inicio, req.data_fim),
    )


@router.post("/sync", response_model=Dict[str, Any])
def trigger_sync(
    body: Optional[SyncRequest] = None,
    background_tasks: BackgroundTasks = BackgroundTasks(),
    data_inicio: Optional[str] = Query(default=None),
    data_fim: Optional[str] = Query(default=None),
    limit_per_table: Optional[int] = Query(default=None),
) -> Dict[str, Any]:
    req = SyncRequest(
        data_inicio=(body.data_inicio if body and body.data_inicio else data_inicio),
        data_fim=(body.data_fim if body and body.data_fim else data_fim),
        limit_per_table=(body.limit_per_table if body and body.limit_per_table else limit_per_table),
    )

    def _run():
        try:
            ETLService().sync_all_tables(
                data_inicio=req.data_inicio,
                data_fim=req.data_fim,
                limit_per_table=req.limit_per_table,
            )
        except Exception:
            logger.exception("Erro na sincronização em background.")
            PostgreSQLClient().abort_sync_status("Falha durante a sincronização.")

    background_tasks.add_task(_run)
    return {
        "status": "success",
        "message": "Sincronização iniciada em segundo plano.",
        "periodo": {"data_inicio": req.data_inicio, "data_fim": req.data_fim},
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


@router.post("/sync/campanha/incremental", response_model=Dict[str, Any])
def trigger_sync_campanha_incremental(background_tasks: BackgroundTasks = BackgroundTasks()) -> Dict[str, Any]:
    def _run():
        try:
            ETLService().sync_campanha_incremental()
        except Exception:
            logger.exception("Erro na sincronização incremental em background.")
            PostgreSQLClient().abort_sync_status("Falha na sincronização incremental.")

    background_tasks.add_task(_run)
    return {"status": "success", "message": "Sincronização incremental iniciada em segundo plano."}


@router.post("/sync/campanha/completa", response_model=Dict[str, Any])
def trigger_sync_campanha_completa(background_tasks: BackgroundTasks = BackgroundTasks()) -> Dict[str, Any]:
    def _run():
        try:
            ETLService().sync_campanha_completa()
        except Exception:
            logger.exception("Erro na sincronização completa em background.")
            PostgreSQLClient().abort_sync_status("Falha na sincronização completa.")

    background_tasks.add_task(_run)
    return {"status": "success", "message": "Sincronização completa iniciada em segundo plano."}


@router.get("/calculo/tecnico/{id_tecnico}", response_model=Dict[str, Any])
def recalcular_tecnico(
    id_tecnico: int,
    mes: int = Query(..., ge=1, le=12),
    ano: int = Query(..., ge=2020, le=2100),
) -> Dict[str, Any]:
    try:
        result = CalculoPontuacaoService().calcular_pontuacao_tecnico(id_tecnico=id_tecnico, mes=mes, ano=ano)
        return {"status": "success", "resultado": result}
    except Exception:
        logger.exception("Erro ao recalcular técnico %s.", id_tecnico)
        raise HTTPException(status_code=500, detail="Erro interno no motor de cálculo.")


@router.post("/calculo/geral", response_model=Dict[str, Any])
def recalcular_geral(
    mes: int = Query(..., ge=1, le=12),
    ano: int = Query(..., ge=2020, le=2100),
) -> Dict[str, Any]:
    try:
        result = CalculoPontuacaoService().calcular_pontuacao_geral(mes=mes, ano=ano)
        return {"status": "success", "resultado": result}
    except Exception:
        logger.exception("Erro ao recalcular pontuação geral.")
        raise HTTPException(status_code=500, detail="Erro interno no motor de cálculo.")


@router.post("/calculo/campanha", response_model=Dict[str, Any])
def recalcular_campanha_ativa() -> Dict[str, Any]:
    try:
        result = CalculoPontuacaoService().calcular_campanha_ativa()
        return {"status": "success", "resultado": result}
    except Exception:
        logger.exception("Erro ao recalcular campanha ativa.")
        raise HTTPException(status_code=500, detail="Erro interno no motor de cálculo de campanha.")


@router.post("/ingestion/upload", response_model=Dict[str, Any])
async def upload_planilha(
    type: str = Query(..., description="BaseDL | Parts | Reincidencia | EncerradosRRC"),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    file: UploadFile = File(...),
    current_user: Dict[str, Any] = Depends(require_moderador),
) -> Dict[str, Any]:
    if type not in _ALLOWED_UPLOAD_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Tipo de planilha inválido. Permitidos: {sorted(_ALLOWED_UPLOAD_TYPES)}",
        )

    contents = await file.read()
    safe_name = _validate_upload_file(file.filename or "", contents)
    task_id = str(uuid.uuid4())
    pg = PostgreSQLClient()
    pg.save_upload_progress(
        task_id=task_id,
        status="queued",
        progress=0,
        message=f"Arquivo '{safe_name}' enfileirado para processamento.",
        tipo_planilha=type,
        filename=safe_name,
        criado_por=str(current_user.get("sub") or ""),
    )

    service = SpreadsheetIngestService(postgres_client=pg)
    dispatch = {
        "BaseDL": service.process_base_dl,
        "Parts": service.process_parts,
        "Reincidencia": service.process_reincidencia,
        "EncerradosRRC": service.process_encerrados_rrc,
    }
    background_tasks.add_task(dispatch[type], task_id, contents)
    logger.info("Upload recebido: tipo=%s arquivo=%s task_id=%s", type, safe_name, task_id)

    return {
        "status": "success",
        "task_id": task_id,
        "filename": safe_name,
        "type": type,
        "message": "Processamento da planilha iniciado em segundo plano.",
    }


@router.get("/ingestion/progress/{task_id}", response_model=Dict[str, Any])
def get_ingestion_progress(task_id: str) -> Dict[str, Any]:
    pg_progress = PostgreSQLClient().get_upload_progress(task_id)
    if pg_progress:
        return pg_progress
    raise HTTPException(status_code=404, detail="Task ID não encontrado.")
