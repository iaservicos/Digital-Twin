import logging
import threading
from typing import Optional, List, Dict, Any
from datetime import datetime
from fastapi import APIRouter, HTTPException, Depends, status
from pydantic import BaseModel

try:
    from core.database import get_db_cursor
    from core.security import get_current_user
except ImportError:
    try:
        from api.core.database import get_db_cursor
        from api.core.security import get_current_user
    except ImportError:
        try:
            from database import get_db_cursor
            from security import get_current_user
        except ImportError:
            from backend_python.core.database import get_db_cursor
            from backend_python.core.security import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Alertas & Mensageria"])

# ==============================================================================
# GARANTIA DEFENSIVA DE TABELAS (AUTO-MIGRAÇÃO EM RUNTIME SERVERLESS)
# ==============================================================================

_ALERT_TABLES_ENSURED = False
_ALERT_TABLES_LOCK = threading.Lock()


def ensure_alert_tables(_cur=None):
    global _ALERT_TABLES_ENSURED
    if _ALERT_TABLES_ENSURED:
        return
    with _ALERT_TABLES_LOCK:
        if _ALERT_TABLES_ENSURED:
            return
        try:
            with get_db_cursor(commit=True) as ddl_cur:
                ddl_cur.execute("""
                CREATE TABLE IF NOT EXISTS tb_alerta (
                    id_alerta SERIAL PRIMARY KEY,
                    remetente_matricula VARCHAR(50) NOT NULL,
                    remetente_nome VARCHAR(255) NOT NULL,
                    remetente_role VARCHAR(50) NOT NULL,
                    titulo VARCHAR(255) NOT NULL,
                    mensagem TEXT NOT NULL,
                    categoria VARCHAR(50) DEFAULT 'COMUNICADO',
                    publico_alvo VARCHAR(50) NOT NULL,
                    alvo_id VARCHAR(100),
                    criado_em TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                    expira_em TIMESTAMP WITH TIME ZONE
                );

                CREATE TABLE IF NOT EXISTS tb_alerta_leitura (
                    id_leitura SERIAL PRIMARY KEY,
                    id_alerta INT REFERENCES tb_alerta(id_alerta) ON DELETE CASCADE,
                    matricula VARCHAR(50) NOT NULL,
                    lido_em TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(id_alerta, matricula)
                );

                CREATE TABLE IF NOT EXISTS tb_comunicacao_suporte (
                    id_ticket SERIAL PRIMARY KEY,
                    autor_matricula VARCHAR(50) NOT NULL,
                    autor_nome VARCHAR(255) NOT NULL,
                    autor_role VARCHAR(50) NOT NULL,
                    destinatario_tipo VARCHAR(50) NOT NULL,
                    destinatario_id VARCHAR(50),
                    assunto VARCHAR(255) NOT NULL,
                    categoria VARCHAR(100) NOT NULL,
                    mensagem TEXT NOT NULL,
                    resposta TEXT,
                    respondido_por VARCHAR(255),
                    respondido_em TIMESTAMP WITH TIME ZONE,
                    status VARCHAR(50) DEFAULT 'ABERTO',
                    criado_em TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                );
                """)
            _ALERT_TABLES_ENSURED = True
        except Exception as e:
            logger.warning(f"Aviso ao verificar tabelas de alerta: {e}")

# ==============================================================================
# MODELOS PYDANTIC
# ==============================================================================

class NovoAlertaRequest(BaseModel):
    titulo: str
    mensagem: str
    categoria: Optional[str] = "COMUNICADO" # 'COMUNICADO', 'OPERACIONAL', 'URGENTE', 'PREMIACAO'
    publico_alvo: str # 'TODOS', 'SUPERVISORES', 'TECNICOS', 'BASE', 'INDIVIDUAL'
    alvo_id: Optional[str] = None # ct_codigo, matricula individual ou None

class NovoTicketRequest(BaseModel):
    destinatario_tipo: str # 'SUPERVISOR', 'MODERADOR'
    destinatario_id: Optional[str] = None
    assunto: str
    categoria: str # 'DUVIDA_PONTUACAO', 'CONTESTACAO', 'SISTEMA', 'OUTROS'
    mensagem: str

class ResponderTicketRequest(BaseModel):
    resposta: str
    novo_status: Optional[str] = "RESPONDIDO" # 'RESPONDIDO', 'RESOLVIDO'

# ==============================================================================
# ENDPOINTS DE ALERTAS (DISPARO & NOTIFICAÇÕES)
# ==============================================================================

@router.get("/alertas")
def get_alertas(current_user: Dict[str, Any] = Depends(get_current_user)):
    """
    Retorna os comunicados e alertas aplicáveis ao usuário logado,
    com status de lido/não lido e contador global de pendências.
    """
    try:
        matricula = current_user.get("sub", "").upper()
        role = (current_user.get("role") or "PADRAO").upper()
        local_equipe = current_user.get("localEquipe") or ""

        with get_db_cursor() as cur:
            ensure_alert_tables(cur)

            # Filtro baseado no papel (role) e destinatário
            cur.execute("""
                SELECT 
                    a.id_alerta,
                    a.remetente_matricula,
                    a.remetente_nome,
                    a.remetente_role,
                    a.titulo,
                    a.mensagem,
                    a.categoria,
                    a.publico_alvo,
                    a.alvo_id,
                    a.criado_em,
                    a.expira_em,
                    CASE WHEN al.id_leitura IS NOT NULL THEN true ELSE false END AS lido,
                    al.lido_em
                FROM tb_alerta a
                LEFT JOIN tb_alerta_leitura al 
                    ON a.id_alerta = al.id_alerta AND UPPER(al.matricula) = %s
                WHERE (a.expira_em IS NULL OR a.expira_em > CURRENT_TIMESTAMP)
                  AND (
                    a.publico_alvo = 'TODOS'
                    OR (%s IN ('MODERADOR', 'ROLE_MODERADOR', 'GERENTE', 'ROLE_GERENTE'))
                    OR (a.publico_alvo = 'SUPERVISORES' AND %s IN ('ADMINISTRADOR', 'GERENTE', 'ROLE_GERENTE'))
                    OR (a.publico_alvo = 'TECNICOS' AND %s = 'PADRAO')
                    OR (a.publico_alvo = 'INDIVIDUAL' AND UPPER(a.alvo_id) = %s)
                    OR (a.publico_alvo = 'BASE' AND UPPER(a.alvo_id) = UPPER(%s))
                  )
                ORDER BY a.criado_em DESC
                LIMIT 50;
            """, (matricula, role, role, role, matricula, local_equipe))
            
            alertas = cur.fetchall() or []
            
            # Conta não lidos
            total_nao_lidos = sum(1 for a in alertas if not a.get("lido"))

            return {
                "alertas": alertas,
                "total": len(alertas),
                "total_nao_lidos": total_nao_lidos
            }
    except Exception as e:
        logger.error(f"Erro ao buscar alertas: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Erro interno ao carregar alertas.")

@router.post("/alertas")
def criar_alerta(req: NovoAlertaRequest, current_user: Dict[str, Any] = Depends(get_current_user)):
    """
    Cria um novo alerta ou comunicado direcionado a grupos.
    Restrito a SUPERVISORES e MODERADORES/ADMINISTRADORES.
    """
    role = (current_user.get("role") or "PADRAO").upper()
    if role not in ("ADMINISTRADOR", "MODERADOR", "ROLE_MODERADOR", "GERENTE", "ROLE_GERENTE"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, 
            detail="Apenas Supervisores, Gerentes e Moderadores podem criar comunicados."
        )

    # Supervisor/Administrador só pode disparar para sua equipe, base ou individual
    if role == "ADMINISTRADOR" and req.publico_alvo == "SUPERVISORES":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Supervisores só podem direcionar alertas para técnicos, equipe ou base."
        )

    try:
        remetente_matricula = current_user.get("sub", "")
        remetente_nome = current_user.get("nome", "Gestor do Sistema")

        with get_db_cursor(commit=True) as cur:
            ensure_alert_tables(cur)

            cur.execute("""
                INSERT INTO tb_alerta (
                    remetente_matricula, remetente_nome, remetente_role,
                    titulo, mensagem, categoria, publico_alvo, alvo_id
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id_alerta, criado_em;
            """, (
                remetente_matricula, remetente_nome, role,
                req.titulo, req.mensagem, req.categoria, req.publico_alvo, req.alvo_id
            ))
            novo = cur.fetchone()
            
            return {
                "success": True,
                "message": "Alerta criado e direcionado com sucesso!",
                "id_alerta": novo["id_alerta"],
                "criado_em": novo["criado_em"]
            }
    except Exception as e:
        logger.error(f"Erro ao criar alerta: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Erro interno ao criar alerta.")

@router.post("/alertas/{id_alerta}/lido")
def marcar_alerta_lido(id_alerta: int, current_user: Dict[str, Any] = Depends(get_current_user)):
    """
    Marca um alerta específico como lido pelo usuário logado.
    """
    try:
        matricula = current_user.get("sub", "").upper()
        with get_db_cursor(commit=True) as cur:
            ensure_alert_tables(cur)

            cur.execute("""
                INSERT INTO tb_alerta_leitura (id_alerta, matricula)
                VALUES (%s, %s)
                ON CONFLICT (id_alerta, matricula) DO UPDATE SET lido_em = CURRENT_TIMESTAMP;
            """, (id_alerta, matricula))
            return {"success": True}
    except Exception as e:
        logger.error(f"Erro ao marcar alerta como lido: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Erro ao atualizar leitura do alerta.")

@router.post("/alertas/marcar-todos-lidos")
def marcar_todos_lidos(current_user: Dict[str, Any] = Depends(get_current_user)):
    """
    Marca todos os alertas ativos aplicáveis ao usuário como lidos de uma vez.
    """
    try:
        matricula = current_user.get("sub", "").upper()
        role = (current_user.get("role") or "PADRAO").upper()
        local_equipe = current_user.get("localEquipe") or ""

        with get_db_cursor(commit=True) as cur:
            ensure_alert_tables(cur)

            cur.execute("""
                INSERT INTO tb_alerta_leitura (id_alerta, matricula)
                SELECT a.id_alerta, %s
                FROM tb_alerta a
                WHERE (a.expira_em IS NULL OR a.expira_em > CURRENT_TIMESTAMP)
                  AND (
                    a.publico_alvo = 'TODOS'
                    OR (%s IN ('MODERADOR', 'ROLE_MODERADOR', 'GERENTE', 'ROLE_GERENTE'))
                    OR (a.publico_alvo = 'SUPERVISORES' AND %s IN ('ADMINISTRADOR', 'GERENTE', 'ROLE_GERENTE'))
                    OR (a.publico_alvo = 'TECNICOS' AND %s = 'PADRAO')
                    OR (a.publico_alvo = 'INDIVIDUAL' AND UPPER(a.alvo_id) = %s)
                    OR (a.publico_alvo = 'BASE' AND UPPER(a.alvo_id) = UPPER(%s))
                  )
                ON CONFLICT (id_alerta, matricula) DO NOTHING;
            """, (matricula, role, role, role, matricula, local_equipe))
            return {"success": True, "message": "Todos os alertas foram marcados como lidos."}
    except Exception as e:
        logger.error(f"Erro ao marcar todos os alertas como lidos: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Erro ao marcar alertas como lidos.")

# ==============================================================================
# CANAL DE ATENDIMENTO BIDIRECIONAL (TÉCNICO ⇄ SUPERVISOR ⇄ SUPORTE)
# ==============================================================================

@router.get("/comunicacao/tickets")
def get_tickets(current_user: Dict[str, Any] = Depends(get_current_user)):
    """
    Retorna os tickets/mensagens do canal de comunicação de acordo com a hierarquia:
    - Técnico: vê suas dúvidas abertas e respostas.
    - Supervisor: vê dúvidas de seus técnicos direcionadas a ele e suas próprias mensagens ao suporte.
    - Moderador: vê chamados direcionados ao suporte técnico do sistema.
    """
    try:
        matricula = current_user.get("sub", "").upper()
        role = (current_user.get("role") or "PADRAO").upper()

        with get_db_cursor() as cur:
            ensure_alert_tables(cur)

            if role in ("MODERADOR", "ROLE_MODERADOR", "GERENTE", "ROLE_GERENTE"):
                # Moderador e Gerente tem visão de todos os chamados ou chamados para suporte
                cur.execute("""
                    SELECT id_ticket, autor_matricula, autor_nome, autor_role,
                           destinatario_tipo, destinatario_id, assunto, categoria,
                           mensagem, resposta, respondido_por, respondido_em, status, criado_em
                    FROM tb_comunicacao_suporte
                    ORDER BY 
                        CASE WHEN status = 'ABERTO' THEN 1 WHEN status = 'EM_ANDAMENTO' THEN 2 ELSE 3 END,
                        criado_em DESC
                    LIMIT 100;
                """)
            elif role == "ADMINISTRADOR":
                # Supervisor vê mensagens enviadas por ele OU recebidas para ele
                cur.execute("""
                    SELECT id_ticket, autor_matricula, autor_nome, autor_role,
                           destinatario_tipo, destinatario_id, assunto, categoria,
                           mensagem, resposta, respondido_por, respondido_em, status, criado_em
                    FROM tb_comunicacao_suporte
                    WHERE UPPER(autor_matricula) = %s
                       OR (destinatario_tipo = 'SUPERVISOR' AND (destinatario_id IS NULL OR UPPER(destinatario_id) = %s))
                    ORDER BY criado_em DESC
                    LIMIT 100;
                """, (matricula, matricula))
            else:
                # Técnico vê apenas seus próprios chamados
                cur.execute("""
                    SELECT id_ticket, autor_matricula, autor_nome, autor_role,
                           destinatario_tipo, destinatario_id, assunto, categoria,
                           mensagem, resposta, respondido_por, respondido_em, status, criado_em
                    FROM tb_comunicacao_suporte
                    WHERE UPPER(autor_matricula) = %s
                    ORDER BY criado_em DESC
                    LIMIT 50;
                """, (matricula,))

            tickets = cur.fetchall() or []
            return {"tickets": tickets, "total": len(tickets)}
    except Exception as e:
        logger.error(f"Erro ao buscar tickets: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Erro interno ao carregar canal de atendimento.")

@router.post("/comunicacao/tickets")
def criar_ticket(req: NovoTicketRequest, current_user: Dict[str, Any] = Depends(get_current_user)):
    """
    Abre uma nova dúvida, contestação ou solicitação de suporte.
    """
    try:
        matricula = current_user.get("sub", "")
        nome = current_user.get("nome", "Colaborador")
        role = (current_user.get("role") or "PADRAO").upper()

        with get_db_cursor(commit=True) as cur:
            ensure_alert_tables(cur)

            cur.execute("""
                INSERT INTO tb_comunicacao_suporte (
                    autor_matricula, autor_nome, autor_role,
                    destinatario_tipo, destinatario_id, assunto, categoria, mensagem
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id_ticket, criado_em;
            """, (
                matricula, nome, role,
                req.destinatario_tipo, req.destinatario_id,
                req.assunto, req.categoria, req.mensagem
            ))
            ticket = cur.fetchone()

            return {
                "success": True,
                "message": "Solicitação enviada com sucesso! Você será notificado assim que for respondida.",
                "id_ticket": ticket["id_ticket"],
                "criado_em": ticket["criado_em"]
            }
    except Exception as e:
        logger.error(f"Erro ao criar ticket: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Erro interno ao registrar solicitação.")

@router.post("/comunicacao/tickets/{id_ticket}/responder")
def responder_ticket(
    id_ticket: int, 
    req: ResponderTicketRequest, 
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Responde um ticket aberto. Apenas Supervisores e Moderadores têm permissão.
    Cria automaticamente um alerta individual para notificar o autor no sino.
    """
    role = (current_user.get("role") or "PADRAO").upper()
    if role not in ("ADMINISTRADOR", "MODERADOR", "ROLE_MODERADOR", "GERENTE", "ROLE_GERENTE"):
        raise HTTPException(status_code=403, detail="Apenas supervisores, gerentes e moderadores podem responder chamados.")

    try:
        nome_respondente = current_user.get("nome", "Equipe de Gestão")
        matricula_resp = current_user.get("sub", "")

        with get_db_cursor(commit=True) as cur:
            ensure_alert_tables(cur)

            # 1. Atualiza o ticket
            cur.execute("""
                UPDATE tb_comunicacao_suporte
                SET resposta = %s,
                    respondido_por = %s,
                    respondido_em = CURRENT_TIMESTAMP,
                    status = %s
                WHERE id_ticket = %s
                RETURNING autor_matricula, assunto;
            """, (req.resposta, nome_respondente, req.novo_status, id_ticket))
            ticket = cur.fetchone()

            if not ticket:
                raise HTTPException(status_code=404, detail="Ticket não encontrado.")

            # 2. Gera um alerta de notificação individual para o autor do ticket
            cur.execute("""
                INSERT INTO tb_alerta (
                    remetente_matricula, remetente_nome, remetente_role,
                    titulo, mensagem, categoria, publico_alvo, alvo_id
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
            """, (
                matricula_resp, nome_respondente, role,
                f"Sua solicitação foi respondida: {ticket['assunto']}",
                req.resposta,
                "COMUNICADO",
                "INDIVIDUAL",
                ticket["autor_matricula"]
            ))

            return {"success": True, "message": "Resposta registrada e notificação enviada ao autor."}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erro ao responder ticket: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Erro interno ao registrar resposta.")
