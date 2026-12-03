import logging
import re
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, HTTPException, Depends, Query, Response, status
try:
    from core.database import get_db_cursor
    from core.security import get_current_user
except ImportError:
    from api.core.database import get_db_cursor
    from api.core.security import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Auditoria & Controle de Acessos"])

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def check_moderador_permission(current_user: Dict[str, Any]):
    """Garante que apenas usuários com perfil MODERADOR (Analistas / Dev / TI) tenham acesso aos logs de auditoria."""
    user_role = (current_user.get("role") or "").upper()
    user_cargo = (current_user.get("cargo") or "").upper()

    if user_role not in ("MODERADOR", "ROLE_MODERADOR") and "MODERADOR" not in user_cargo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso restrito exclusivamente ao perfil Moderador."
        )


def _validar_data_iso(valor: Optional[str], nome_campo: str) -> Optional[str]:
    if not valor or not valor.strip():
        return None
    limpo = valor.strip()[:10]
    if not _DATE_RE.match(limpo):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Formato de data inválido para {nome_campo}. Use YYYY-MM-DD."
        )
    return limpo


@router.get("/auditoria/sessoes", status_code=200)
def list_sessoes_acesso(
    response: Response,
    page: int = Query(1, ge=1),
    pageSize: int = Query(20, ge=1, le=100),
    busca: Optional[str] = Query(None),
    statusFiltro: Optional[str] = Query(None),
    perfilFiltro: Optional[str] = Query(None),
    cargoFiltro: Optional[str] = Query(None),
    dataInicio: Optional[str] = Query(None),
    dataFim: Optional[str] = Query(None),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    check_moderador_permission(current_user)
    dt_ini = _validar_data_iso(dataInicio, "dataInicio")
    dt_fim = _validar_data_iso(dataFim, "dataFim")

    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["X-Content-Type-Options"] = "nosniff"

    try:
        with get_db_cursor(commit=True) as cur:
            # 1. Expiração automática de sessões inativas (mais de 15 minutos sem ping)
            cur.execute("""
                UPDATE tb_sessao_acesso
                SET logout_at = ultimo_ping_at,
                    duracao_segundos = GREATEST(0, ROUND(EXTRACT(EPOCH FROM (ultimo_ping_at - login_at)))::integer),
                    status = 'EXPIRADA_INATIVIDADE'
                WHERE status = 'ATIVA' AND ultimo_ping_at < CURRENT_TIMESTAMP - interval '15 minutes';
            """)

            # 2. Montagem dos filtros (compartilhados entre KPIs do período e listagem)
            where_clauses = ["1=1"]
            params: List[Any] = []

            if busca and busca.strip():
                b = f"%{busca.strip()}%"
                where_clauses.append("(matricula ILIKE %s OR nome_completo ILIKE %s OR cargo ILIKE %s)")
                params.extend([b, b, b])

            if statusFiltro and statusFiltro.strip() and statusFiltro.upper() != "TODOS":
                sf = statusFiltro.strip().upper()
                if sf == "ONLINE":
                    where_clauses.append("(status = 'ATIVA' AND ultimo_ping_at >= CURRENT_TIMESTAMP - interval '2 minutes')")
                elif sf == "ENCERRADA":
                    where_clauses.append("status = 'ENCERRADA_USUARIO'")
                elif sf == "EXPIRADA":
                    where_clauses.append("status = 'EXPIRADA_INATIVIDADE'")
                else:
                    where_clauses.append("status = %s")
                    params.append(sf)

            if perfilFiltro and perfilFiltro.strip() and perfilFiltro.strip().upper() != "TODOS":
                pf = perfilFiltro.strip().upper()
                if pf in ("PADRAO", "ROLE_PADRAO", "TECNICO"):
                    where_clauses.append("UPPER(COALESCE(NULLIF(TRIM(role), ''), 'PADRAO')) IN ('PADRAO', 'ROLE_PADRAO')")
                elif pf in ("ADMINISTRADOR", "ADMIN", "ROLE_ADMIN", "SUPERVISOR", "ROLE_SUPERVISOR"):
                    where_clauses.append("UPPER(COALESCE(role, '')) IN ('ADMINISTRADOR', 'ADMIN', 'ROLE_ADMIN', 'SUPERVISOR', 'ROLE_SUPERVISOR')")
                elif pf in ("MODERADOR", "ROLE_MODERADOR"):
                    where_clauses.append("UPPER(COALESCE(role, '')) IN ('MODERADOR', 'ROLE_MODERADOR')")
                else:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Perfil inválido para filtro: {perfilFiltro}"
                    )

            if cargoFiltro and cargoFiltro.strip() and cargoFiltro.strip().upper() != "TODOS":
                where_clauses.append("UPPER(TRIM(COALESCE(cargo, ''))) = UPPER(TRIM(%s))")
                params.append(cargoFiltro.strip())

            if dt_ini:
                where_clauses.append("(login_at AT TIME ZONE 'America/Sao_Paulo')::date >= %s::date")
                params.append(dt_ini)

            if dt_fim:
                where_clauses.append("(login_at AT TIME ZONE 'America/Sao_Paulo')::date <= %s::date")
                params.append(dt_fim)

            where_sql = " AND ".join(where_clauses)

            # 3. KPI 'Online Agora' (tempo real global)
            cur.execute("""
                SELECT COUNT(*) AS usuarios_online
                FROM tb_sessao_acesso
                WHERE status = 'ATIVA' AND ultimo_ping_at >= CURRENT_TIMESTAMP - interval '2 minutes';
            """)
            online_row = cur.fetchone() or {}

            # 4. KPIs do recorte conforme filtros ativos (período, status e busca)
            kpi_sql = " ".join([
                "SELECT",
                "COUNT(*) AS total_acessos,",
                "COUNT(DISTINCT matricula) AS usuarios_unicos,",
                "COALESCE(ROUND(AVG(duracao_segundos)), 0) AS tempo_medio_segundos",
                "FROM tb_sessao_acesso WHERE",
                where_sql,
                ";"
            ])
            cur.execute(kpi_sql, tuple(params))
            kpi_row = cur.fetchone() or {}
            total_items = int(kpi_row.get("total_acessos") or 0)

            # 5. Busca paginada
            offset = (page - 1) * pageSize
            query_sql = " ".join([
                "SELECT id_sessao, matricula, nome_completo, cargo, role,",
                "ip_address, user_agent, dispositivo, navegador,",
                "login_at, ultimo_ping_at, logout_at, duracao_segundos, status",
                "FROM tb_sessao_acesso WHERE",
                where_sql,
                "ORDER BY login_at DESC LIMIT %s OFFSET %s;"
            ])
            cur.execute(query_sql, tuple(params + [pageSize, offset]))
            rows = cur.fetchall()

            sessoes = []
            for r in rows:
                st_amigavel = "Online" if (r["status"] == "ATIVA") else ("Finalizada" if r["status"] == "ENCERRADA_USUARIO" else "Inativa")
                sessoes.append({
                    "idSessao": str(r["id_sessao"]),
                    "matricula": r["matricula"],
                    "nomeCompleto": r["nome_completo"] or r["matricula"],
                    "cargo": r["cargo"] or "Colaborador",
                    "role": r["role"] or "PADRAO",
                    "ipAddress": r["ip_address"] or "-",
                    "dispositivo": r["dispositivo"] or "Desktop",
                    "navegador": r["navegador"] or "Navegador Web",
                    "loginAt": r["login_at"].isoformat() if r.get("login_at") else None,
                    "ultimoPingAt": r["ultimo_ping_at"].isoformat() if r.get("ultimo_ping_at") else None,
                    "logoutAt": r["logout_at"].isoformat() if r.get("logout_at") else None,
                    "duracaoSegundos": r["duracao_segundos"] or 0,
                    "status": st_amigavel,
                    "statusRaw": r["status"]
                })

            cur.execute("""
                SELECT DISTINCT TRIM(cargo) AS cargo
                FROM tb_sessao_acesso
                WHERE NULLIF(TRIM(cargo), '') IS NOT NULL
                ORDER BY 1;
            """)
            cargos_disponiveis = [row["cargo"] for row in (cur.fetchall() or [])]

        return {
            "kpis": {
                "usuariosOnlineAgora": int(online_row.get("usuarios_online") or 0),
                "totalAcessos": total_items,
                "usuariosUnicos": int(kpi_row.get("usuarios_unicos") or 0),
                "tempoMedioSegundos": int(kpi_row.get("tempo_medio_segundos") or 0),
            },
            "cargosDisponiveis": cargos_disponiveis,
            "pagination": {
                "page": page,
                "pageSize": pageSize,
                "totalItems": total_items,
                "totalPages": (total_items + pageSize - 1) // pageSize if total_items > 0 else 1
            },
            "sessoes": sessoes
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erro ao consultar auditoria de sessões: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Erro interno ao carregar auditoria de sessões.")
