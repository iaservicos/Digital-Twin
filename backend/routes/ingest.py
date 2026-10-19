"""
Rotas oficiais de Ingestão e Sincronização para o Python Serverless no Vercel e Backend local.
Atende:
  - Rotinas de Sincronização Databricks (Incremental Diária, Completa Semanal, Por Período)
  - Recálculo de Indicadores e Pontuações da Campanha Ativa
  - Ingestão e Processamento de Planilhas (BaseDL, Parts, Reincidencia, EncerradosRRC)
"""

import logging
import os
import re
import time
import uuid
from typing import Optional, Dict, Any
from fastapi import APIRouter, Query, HTTPException, BackgroundTasks, UploadFile, File, Depends
from pydantic import BaseModel

# Tracker de estado padrão e serviços de ETL
sync_status_tracker: Dict[str, Any] = {"status": "idle", "progress": 0, "step": "Pronto para iniciar"}
task_progress: Dict[str, Any] = {}

try:
    from backend.services.etl_service import ETLService, sync_status_tracker
except ImportError:
    try:
        from services.etl_service import ETLService, sync_status_tracker
    except ImportError:
        ETLService = None

try:
    from backend.services.spreadsheet_service import SpreadsheetIngestService, task_progress
except ImportError:
    try:
        from services.spreadsheet_service import SpreadsheetIngestService, task_progress
    except ImportError:
        SpreadsheetIngestService = None

try:
    from backend.services.calculo_pontuacao import CalculoPontuacaoService
except ImportError:
    try:
        from services.calculo_pontuacao import CalculoPontuacaoService
    except ImportError:
        CalculoPontuacaoService = None

try:
    from backend.core.security import require_moderador_or_service_key
except ImportError:
    from core.security import require_moderador_or_service_key

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Ingestão & Sincronização"], dependencies=[Depends(require_moderador_or_service_key)])


class SyncRequest(BaseModel):
    data_inicio: Optional[str] = None
    data_fim: Optional[str] = None
    limit_per_table: Optional[int] = None


# ==============================================================================
# STATUS DA SINCRONIZAÇÃO EM TEMPO REAL
# ==============================================================================


@router.get("/sync/status", response_model=Dict[str, Any])
def get_sync_status() -> Dict[str, Any]:
    """Retorna o progresso em tempo real, priorizando a tabela persistida no PostgreSQL."""
    try:
        try:
            from backend.connectors.postgres_client import PostgreSQLClient
        except ImportError:
            from connectors.postgres_client import PostgreSQLClient
        client = PostgreSQLClient()
        if hasattr(client, "get_sync_status"):
            db_status = client.get_sync_status()
            if db_status and isinstance(db_status, dict) and "status" in db_status:
                return db_status
    except Exception as e:
        logger.warning(f"Erro ao consultar sync status no banco: {e}")

    return sync_status_tracker


@router.post("/sync/status/abort", response_model=Dict[str, Any])
def abort_sync(body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Reseta o status de sincronização caso ocorra falha ou cancelamento."""
    err_detail = (body.get("error") if body else None) or "Cancelado pelo usuário"
    sync_status_tracker.update(
        {"status": "idle", "progress": 0, "step": f"Sincronização abortada: {err_detail}", "error": None}
    )
    try:
        try:
            from backend.connectors.postgres_client import PostgreSQLClient
        except ImportError:
            from connectors.postgres_client import PostgreSQLClient
        client = PostgreSQLClient()
        if hasattr(client, "abort_sync_status"):
            client.abort_sync_status(err_detail)
    except Exception as ex:
        logger.warning(f"Erro ao abortar status no banco: {ex}")

    return {
        "status": "aborted",
        "message": "Status de sincronização resetado com sucesso.",
        "tracker": sync_status_tracker,
    }


# ==============================================================================
# SINCRONIZAÇÃO SOB DEMANDA (POR PERÍODO)
# ==============================================================================


@router.post("/sync", response_model=Dict[str, Any])
def trigger_sync(
    body: Optional[SyncRequest] = None,
    background_tasks: BackgroundTasks = BackgroundTasks(),
    data_inicio: Optional[str] = Query(default=None, description="Data inicial YYYY-MM-DD"),
    data_fim: Optional[str] = Query(default=None, description="Data final YYYY-MM-DD"),
    limit_per_table: Optional[int] = Query(default=None),
) -> Dict[str, Any]:
    """Dispara a sincronização sob demanda do Databricks/PostgreSQL."""
    try:
        req_inicio = body.data_inicio if body and body.data_inicio else data_inicio
        req_fim = body.data_fim if body and body.data_fim else data_fim
        req_limit = body.limit_per_table if body and body.limit_per_table else limit_per_table

        def run_async_sync():
            etl = ETLService()
            etl.sync_all_tables(data_inicio=req_inicio, data_fim=req_fim, limit_per_table=req_limit)

        background_tasks.add_task(run_async_sync)
        return {
            "status": "success",
            "message": "Sincronização iniciada em segundo plano.",
            "periodo": {"data_inicio": req_inicio, "data_fim": req_fim},
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
    except Exception as e:
        logger.error(f"Erro ao disparar sincronização sob demanda: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erro interno: {str(e)}")


# ==============================================================================
# ROTINA DIÁRIA INCREMENTAL (ATUALIZAR CAMPANHA)
# ==============================================================================


@router.post("/sync/campanha/incremental", response_model=Dict[str, Any])
def trigger_sync_campanha_incremental(background_tasks: BackgroundTasks = BackgroundTasks()) -> Dict[str, Any]:
    """
    Rotina DIÁRIA: Sincronização incremental dos chamados e peças recentes da campanha ativa.
    Ao final da ingestão, recalcula automaticamente os KPIs e pontuações da campanha.
    """
    try:

        def run_async_incremental():
            try:
                etl = ETLService()
                etl.sync_campanha_incremental()
            except Exception as ex:
                logger.error(f"Falha na rotina incremental assíncrona: {ex}", exc_info=True)
                sync_status_tracker.update(
                    {"status": "failed", "error": str(ex), "step": f"Falha na execução: {str(ex)}"}
                )

        background_tasks.add_task(run_async_incremental)
        return {
            "status": "success",
            "tipo": "DIARIA_INCREMENTAL",
            "message": "Rotina diária de atualização da campanha iniciada em segundo plano.",
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
    except Exception as e:
        logger.error(f"Erro ao disparar atualização incremental diária: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erro ao iniciar rotina diária: {str(e)}")


# ==============================================================================
# ROTINA SEMANAL COMPLETA (SINCRONIZAR)
# ==============================================================================


@router.post("/sync/campanha/completa", response_model=Dict[str, Any])
def trigger_sync_campanha_completa(background_tasks: BackgroundTasks = BackgroundTasks()) -> Dict[str, Any]:
    """
    Rotina SEMANAL: Reingestão completa de todo o período da campanha ativa no Postgres.
    Sobrescreve e atualiza toda a base da campanha e recalcula todas as pontuações de ponta a ponta.
    """
    try:

        def run_async_completa():
            try:
                etl = ETLService()
                etl.sync_campanha_completa()
            except Exception as ex:
                logger.error(f"Falha na rotina completa assíncrona: {ex}", exc_info=True)
                sync_status_tracker.update(
                    {"status": "failed", "error": str(ex), "step": f"Falha na execução: {str(ex)}"}
                )

        background_tasks.add_task(run_async_completa)
        return {
            "status": "success",
            "tipo": "SEMANAL_COMPLETA",
            "message": "Rotina semanal de sincronização completa da campanha iniciada em segundo plano.",
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
    except Exception as e:
        logger.error(f"Erro ao disparar sincronização completa semanal: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erro ao iniciar rotina semanal: {str(e)}")


# ==============================================================================
# RECÁLCULO OFICIAL DA CAMPANHA ATIVA
# ==============================================================================


@router.post("/calculo/campanha", response_model=Dict[str, Any])
def recalcular_campanha_ativa() -> Dict[str, Any]:
    """Recalcula a apuração analítica de todos os meses da campanha ativa."""
    try:
        calc = CalculoPontuacaoService()
        res = calc.calcular_campanha_ativa()
        return res
    except Exception as e:
        logger.error(f"Erro ao recalcular campanha ativa: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Erro ao recalcular campanha: {str(e)}")


# ==============================================================================
# UPLOAD E PROCESSAMENTO DE PLANILHAS (EXCEL / CSV)
# ==============================================================================


# --- Validação de upload de planilhas ---
EXTENSOES_PERMITIDAS = {".xlsx", ".xls", ".csv"}
_ASSINATURA_XLSX = b"PK\x03\x04"  # .xlsx é um zip
_ASSINATURA_XLS = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"  # .xls (OLE2)
_TAMANHO_BLOCO = 1024 * 1024


def _limite_upload_bytes() -> int:
    try:
        mb = int(os.getenv("UPLOAD_MAX_MB", "25"))
    except ValueError:
        mb = 25
    return max(1, mb) * 1024 * 1024


def _nome_seguro(nome: Optional[str]) -> str:
    """Só o nome do arquivo, sem caminho nem caracteres de controle (evita injeção em logs e na resposta)."""
    base = os.path.basename((nome or "").replace("\\", "/"))
    return re.sub(r"[^\w.\- ()]", "_", base)[:120] or "arquivo"


def _validar_assinatura(extensao: str, inicio: bytes) -> None:
    if extensao == ".xlsx" and not inicio.startswith(_ASSINATURA_XLSX):
        raise HTTPException(status_code=400, detail="O conteúdo não corresponde a um arquivo .xlsx válido.")
    if extensao == ".xls" and not inicio.startswith(_ASSINATURA_XLS):
        raise HTTPException(status_code=400, detail="O conteúdo não corresponde a um arquivo .xls válido.")
    if extensao == ".csv" and b"\x00" in inicio:
        raise HTTPException(status_code=400, detail="O conteúdo não corresponde a um arquivo CSV de texto.")


async def _ler_upload_validado(file: UploadFile) -> bytes:
    """Confere extensão, lê em blocos respeitando o limite de tamanho e confere a assinatura do arquivo."""
    nome = _nome_seguro(file.filename)
    extensao = os.path.splitext(nome)[1].lower()
    if extensao not in EXTENSOES_PERMITIDAS:
        raise HTTPException(
            status_code=400,
            detail=f"Extensão não permitida. Envie um destes formatos: {sorted(EXTENSOES_PERMITIDAS)}.",
        )
    limite = _limite_upload_bytes()
    partes = []
    total = 0
    while True:
        bloco = await file.read(_TAMANHO_BLOCO)
        if not bloco:
            break
        total += len(bloco)
        if total > limite:
            raise HTTPException(
                status_code=413,
                detail=f"Arquivo maior que o limite de {limite // (1024 * 1024)} MB.",
            )
        partes.append(bloco)
    contents = b"".join(partes)
    if not contents:
        raise HTTPException(status_code=400, detail="Arquivo vazio recebido.")
    _validar_assinatura(extensao, contents[:8192])
    return contents


@router.post("/ingestion/upload", response_model=Dict[str, Any])
async def upload_planilha(
    type: str = Query(..., description="Tipo da planilha: BaseDL | Parts | Reincidencia | EncerradosRRC"),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    file: UploadFile = File(...),
) -> Dict[str, Any]:
    """Endpoint principal para upload e processamento de planilhas operacionais (Excel/CSV)."""
    valid_types = ["BaseDL", "Parts", "Reincidencia", "EncerradosRRC"]
    if type not in valid_types:
        raise HTTPException(status_code=400, detail=f"Tipo de planilha inválido: '{type}'. Permitidos: {valid_types}")

    if SpreadsheetIngestService is None:
        raise HTTPException(status_code=503, detail="Serviço de ingestão de planilhas indisponível.")

    try:
        nome_arquivo = _nome_seguro(file.filename)
        contents = await _ler_upload_validado(file)

        task_id = str(uuid.uuid4())
        task_progress[task_id] = {
            "status": "queued",
            "progress": 0,
            "message": f"Arquivo '{nome_arquivo}' enfileirado para processamento...",
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
        }

        service = SpreadsheetIngestService()

        if type == "BaseDL":
            background_tasks.add_task(service.process_base_dl, task_id, contents)
        elif type == "Parts":
            background_tasks.add_task(service.process_parts, task_id, contents)
        elif type == "Reincidencia":
            background_tasks.add_task(service.process_reincidencia, task_id, contents)
        elif type == "EncerradosRRC":
            background_tasks.add_task(service.process_encerrados_rrc, task_id, contents)

        logger.info(f"Upload de planilha recebido: tipo={type}, arquivo={nome_arquivo}, task_id={task_id}")
        return {
            "status": "success",
            "task_id": task_id,
            "filename": nome_arquivo,
            "type": type,
            "message": "Processamento da planilha iniciado em segundo plano.",
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erro no processamento da planilha: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Erro interno ao receber o arquivo.")


@router.get("/ingestion/progress/{task_id}", response_model=Dict[str, Any])
def get_ingestion_progress(task_id: str) -> Dict[str, Any]:
    """Polling do progresso de processamento da planilha."""
    if task_id not in task_progress:
        raise HTTPException(status_code=404, detail="Task ID não encontrado.")
    return task_progress[task_id]
