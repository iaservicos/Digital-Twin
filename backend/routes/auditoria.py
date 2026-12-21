import logging
import re
from datetime import date, datetime, timedelta
from typing import Optional, Dict, Any, List, Tuple
from zoneinfo import ZoneInfo
from fastapi import APIRouter, HTTPException, Depends, Query, Response, status
from backend.core.database import get_db_cursor
from backend.core.security import get_current_user, require_moderador

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Auditoria & Controle de Acessos"], dependencies=[Depends(require_moderador)])

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_TZ_SP = ZoneInfo("America/Sao_Paulo")
_TEST_MATRICULAS = ("72916-TEC", "72916-SUP", "ADMIN")
_ORDEM_REGIOES = ("Sudeste", "Sul", "Nordeste", "Centro-Oeste", "Norte")
_MAPA_UF_REGIAO = {
    "SP": "Sudeste", "RJ": "Sudeste", "MG": "Sudeste", "ES": "Sudeste",
    "PR": "Sul", "RS": "Sul", "SC": "Sul",
    "BA": "Nordeste", "PE": "Nordeste", "CE": "Nordeste", "RN": "Nordeste",
    "PB": "Nordeste", "AL": "Nordeste", "SE": "Nordeste", "MA": "Nordeste", "PI": "Nordeste",
    "GO": "Centro-Oeste", "MT": "Centro-Oeste", "MS": "Centro-Oeste", "DF": "Centro-Oeste",
    "AM": "Norte", "AP": "Norte", "PA": "Norte", "RO": "Norte", "RR": "Norte", "TO": "Norte", "AC": "Norte",
}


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


def _expirar_sessoes_inativas(cur) -> None:
    """Encerra sessões sem ping há mais de 15 minutos antes das leituras analíticas."""
    cur.execute("""
        UPDATE tb_sessao_acesso
        SET logout_at = ultimo_ping_at,
            duracao_segundos = GREATEST(0, ROUND(EXTRACT(EPOCH FROM (ultimo_ping_at - login_at)))::integer),
            status = 'EXPIRADA_INATIVIDADE'
        WHERE status = 'ATIVA' AND ultimo_ping_at < CURRENT_TIMESTAMP - interval '15 minutes';
    """)


def _resolver_periodo_dashboard(
    cur,
    modo_periodo: str,
    id_campanha: Optional[int],
    data_inicio: Optional[str],
    data_fim: Optional[str],
) -> Tuple[str, str, str, Optional[Dict[str, Any]], List[Dict[str, Any]]]:
    """Resolve datas efetivas [dt_ini, dt_fim] no fuso de Brasília e retorna campanhas disponíveis."""
    cur.execute("""
        SELECT id_campanha, data_inicio, data_fim, ativa, duracao_meses
        FROM tb_campanha
        ORDER BY data_inicio DESC;
    """)
    camp_rows = cur.fetchall() or []
    campanhas: List[Dict[str, Any]] = []
    campanha_atual: Optional[Dict[str, Any]] = None

    for c in camp_rows:
        di = c["data_inicio"].isoformat() if hasattr(c["data_inicio"], "isoformat") else str(c["data_inicio"])[:10]
        df = c["data_fim"].isoformat() if hasattr(c["data_fim"], "isoformat") else str(c["data_fim"])[:10]
        item = {
            "idCampanha": int(c["id_campanha"]),
            "dataInicio": di,
            "dataFim": df,
            "ativa": bool(c.get("ativa")),
            "duracaoMeses": int(c.get("duracao_meses") or 1),
        }
        campanhas.append(item)
        if item["ativa"] and not campanha_atual:
            campanha_atual = item

    if not campanha_atual and campanhas:
        campanha_atual = campanhas[0]

    hoje_sp = datetime.now(_TZ_SP).date()
    modo = (modo_periodo or "campanha_atual").strip().lower()

    if modo == "hoje":
        dt_ini = dt_fim = hoje_sp.isoformat()
        label = "Hoje"
    elif modo == "7dias":
        dt_ini = (hoje_sp - timedelta(days=6)).isoformat()
        dt_fim = hoje_sp.isoformat()
        label = "Últimos 7 dias"
    elif modo == "mes":
        dt_ini = date(hoje_sp.year, hoje_sp.month, 1).isoformat()
        dt_fim = hoje_sp.isoformat()
        label = "Mês atual"
    elif modo == "custom":
        dt_ini = data_inicio or (campanha_atual["dataInicio"] if campanha_atual else date(hoje_sp.year, hoje_sp.month, 1).isoformat())
        dt_fim = data_fim or hoje_sp.isoformat()
        if dt_ini > dt_fim:
            raise HTTPException(status_code=400, detail="Data inicial não pode ser maior que a data final.")
        label = "Período personalizado"
    elif modo == "campanha" and id_campanha:
        camp_sel = next((c for c in campanhas if c["idCampanha"] == id_campanha), campanha_atual)
        if not camp_sel:
            raise HTTPException(status_code=404, detail="Campanha selecionada não encontrada.")
        dt_ini, dt_fim = camp_sel["dataInicio"], camp_sel["dataFim"]
        label = "Campanha atual" if camp_sel["ativa"] else f"Campanha #{camp_sel['idCampanha']}"
    else:
        if campanha_atual:
            dt_ini, dt_fim = campanha_atual["dataInicio"], campanha_atual["dataFim"]
            label = "Campanha atual"
        else:
            dt_ini = date(hoje_sp.year, hoje_sp.month, 1).isoformat()
            dt_fim = hoje_sp.isoformat()
            label = "Mês atual"

    return dt_ini, dt_fim, label, campanha_atual, campanhas


def _consultar_sessoes_por_matricula(cur, dt_ini: str, dt_fim: str) -> Dict[str, Dict[str, Any]]:
    """Agrupa sessões por matrícula normalizada dentro do intervalo [dt_ini, dt_fim] (America/Sao_Paulo)."""
    cur.execute("""
        SELECT
            UPPER(TRIM(s.matricula)) AS matricula_norm,
            COUNT(*) AS total_sessoes,
            COALESCE(SUM(
                CASE
                    WHEN COALESCE(s.duracao_segundos, 0) > 0 THEN s.duracao_segundos
                    ELSE GREATEST(0, ROUND(EXTRACT(EPOCH FROM (COALESCE(s.logout_at, s.ultimo_ping_at, s.login_at) - s.login_at)))::integer)
                END
            ), 0) AS tempo_total_segundos,
            MIN(s.login_at) AS primeiro_login,
            MAX(s.login_at) AS ultimo_login
        FROM tb_sessao_acesso s
        WHERE (s.login_at AT TIME ZONE 'America/Sao_Paulo')::date >= %s::date
          AND (s.login_at AT TIME ZONE 'America/Sao_Paulo')::date <= %s::date
          AND UPPER(TRIM(COALESCE(s.matricula, ''))) NOT IN %s
        GROUP BY UPPER(TRIM(s.matricula));
    """, (dt_ini, dt_fim, _TEST_MATRICULAS))
    return {
        row["matricula_norm"]: {
            "totalSessoes": int(row.get("total_sessoes") or 0),
            "tempoTotalSegundos": int(row.get("tempo_total_segundos") or 0),
            "primeiroLogin": row.get("primeiro_login"),
            "ultimoLogin": row.get("ultimo_login"),
        }
        for row in (cur.fetchall() or [])
        if row.get("matricula_norm")
    }


def _carregar_estrutura_operacional(cur, incluir_inativos: bool) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Carrega técnicos elegíveis, supervisores ativos e moderadores operacionais."""
    status_filter = "" if incluir_inativos else "AND c.status_colaborador IN ('Ativo', 'Emprestado')"
    cur.execute(f"""
        SELECT
            c.id_colaborador,
            UPPER(TRIM(c.matricula)) AS matricula_norm,
            c.matricula,
            c.nome_completo,
            c.status_colaborador,
            COALESCE(NULLIF(TRIM(c.id_gestor_emprestimo::text), '')::integer, c.id_gestor) AS id_gestor_eff,
            COALESCE(NULLIF(TRIM(c.ct_codigo_emprestimo), ''), c.ct_codigo_base) AS ct_eff,
            UPPER(TRIM(COALESCE(b.uf, ''))) AS uf_eff
        FROM tb_colaborador c
        LEFT JOIN tb_base_atp b ON b.ct_codigo = COALESCE(NULLIF(TRIM(c.ct_codigo_emprestimo), ''), c.ct_codigo_base)
        WHERE UPPER(COALESCE(c.role, 'PADRAO')) IN ('PADRAO', 'ROLE_PADRAO')
          AND UPPER(TRIM(COALESCE(c.matricula, ''))) NOT IN %s
          {status_filter}
        ORDER BY c.nome_completo ASC;
    """, (_TEST_MATRICULAS,))
    tecnicos = cur.fetchall() or []

    cur.execute("""
        SELECT
            c.id_colaborador,
            UPPER(TRIM(c.matricula)) AS matricula_norm,
            c.matricula,
            c.nome_completo
        FROM tb_colaborador c
        WHERE c.ativo = true
          AND UPPER(COALESCE(c.role, '')) = 'ADMINISTRADOR'
          AND UPPER(TRIM(COALESCE(c.matricula, ''))) NOT IN %s
          AND COALESCE(c.cargo, '') NOT ILIKE '%%COORDENADOR%%'
          AND UPPER(COALESCE(c.nome_completo, '')) NOT LIKE '%%TESTE%%'
          AND UPPER(COALESCE(c.nome_completo, '')) NOT LIKE '%%(SUPERVISOR)%%'
        ORDER BY c.nome_completo ASC;
    """, (_TEST_MATRICULAS,))
    supervisores = cur.fetchall() or []

    cur.execute("""
        SELECT DISTINCT UPPER(TRIM(u.matricula)) AS matricula_norm
        FROM tb_usuario u
        WHERE UPPER(u.perfil_acesso::text) IN ('MODERADOR', 'ROLE_MODERADOR')
          AND UPPER(TRIM(COALESCE(u.matricula, ''))) NOT IN %s
          AND u.ativo = true;
    """, (_TEST_MATRICULAS,))
    moderadores = cur.fetchall() or []
    return tecnicos, supervisores, moderadores


def _consolidar_metricas_periodo(
    tecnicos: List[Dict[str, Any]],
    supervisores: List[Dict[str, Any]],
    moderadores: List[Dict[str, Any]],
    sessoes_map: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    """Consolida KPIs, rankings regionais e rankings por supervisor a partir de sessoes_map."""
    total_tec = len(tecnicos)
    tec_acessaram = 0
    total_sessoes_tec = 0
    tempo_tec = 0

    regioes_acc: Dict[str, Dict[str, Any]] = {
        reg: {
            "regiao": reg,
            "totalSessoes": 0,
            "usuariosUnicos": 0,
            "tecnicosAcessaram": 0,
            "totalTecnicos": 0,
            "tempoTotalSegundos": 0,
            "ufsMap": {},
        }
        for reg in _ORDEM_REGIOES
    }
    sup_acc: Dict[int, Dict[str, Any]] = {
        int(s["id_colaborador"]): {
            "idSupervisor": int(s["id_colaborador"]),
            "matricula": s["matricula"],
            "nomeCompleto": s["nome_completo"],
            "tecnicosAcessaram": 0,
            "totalTecnicos": 0,
            "totalSessoes": 0,
            "tempoTotalSegundos": 0,
            "supervisorAcessou": s["matricula_norm"] in sessoes_map,
            "supervisorSessoes": sessoes_map.get(s["matricula_norm"], {}).get("totalSessoes", 0),
        }
        for s in supervisores
    }

    for t in tecnicos:
        mat = t.get("matricula_norm") or ""
        sess = sessoes_map.get(mat)
        qtd_sess = sess["totalSessoes"] if sess else 0
        dur_sess = sess["tempoTotalSegundos"] if sess else 0
        acessou = qtd_sess > 0

        if acessou:
            tec_acessaram += 1
            total_sessoes_tec += qtd_sess
            tempo_tec += dur_sess

        uf = (t.get("uf_eff") or "").strip().upper()
        reg = _MAPA_UF_REGIAO.get(uf, "Sudeste" if uf else "Sem Região")
        if reg not in regioes_acc:
            regioes_acc[reg] = {
                "regiao": reg,
                "totalSessoes": 0,
                "usuariosUnicos": 0,
                "tecnicosAcessaram": 0,
                "totalTecnicos": 0,
                "tempoTotalSegundos": 0,
                "ufsMap": {},
            }
        r_entry = regioes_acc[reg]
        r_entry["totalTecnicos"] += 1
        if acessou:
            r_entry["usuariosUnicos"] += 1
            r_entry["tecnicosAcessaram"] += 1
            r_entry["totalSessoes"] += qtd_sess
            r_entry["tempoTotalSegundos"] += dur_sess

        if uf:
            uf_item = r_entry["ufsMap"].setdefault(
                uf, {"uf": uf, "totalSessoes": 0, "usuariosUnicos": 0, "totalTecnicos": 0}
            )
            uf_item["totalTecnicos"] += 1
            if acessou:
                uf_item["usuariosUnicos"] += 1
                uf_item["totalSessoes"] += qtd_sess

        gestor_id = t.get("id_gestor_eff")
        if gestor_id is not None and int(gestor_id) in sup_acc:
            s_entry = sup_acc[int(gestor_id)]
            s_entry["totalTecnicos"] += 1
            if acessou:
                s_entry["tecnicosAcessaram"] += 1
                s_entry["totalSessoes"] += qtd_sess
                s_entry["tempoTotalSegundos"] += dur_sess

    total_sup = len(supervisores)
    sup_acessaram = 0
    total_sessoes_sup = 0
    tempo_sup = 0
    for s in supervisores:
        sess = sessoes_map.get(s["matricula_norm"])
        if sess and sess["totalSessoes"] > 0:
            sup_acessaram += 1
            total_sessoes_sup += sess["totalSessoes"]
            tempo_sup += sess["tempoTotalSegundos"]

    total_sessoes_mod = 0
    tempo_mod = 0
    mod_acessaram = 0
    for m in moderadores:
        sess = sessoes_map.get(m["matricula_norm"])
        if sess and sess["totalSessoes"] > 0:
            mod_acessaram += 1
            total_sessoes_mod += sess["totalSessoes"]
            tempo_mod += sess["tempoTotalSegundos"]

    # Contabiliza qualquer outra sessão operacional/geral existente no período para o tempo total absoluto
    total_sessoes_all = sum(v["totalSessoes"] for v in sessoes_map.values())
    tempo_total_all = sum(v["tempoTotalSegundos"] for v in sessoes_map.values())

    regioes_lista = []
    for r in regioes_acc.values():
        if r["regiao"] == "Sem Região" and r["totalTecnicos"] == 0 and r["totalSessoes"] == 0:
            continue
        tot_t = r["totalTecnicos"]
        adesao = round((r["tecnicosAcessaram"] / tot_t) * 100, 1) if tot_t > 0 else 0.0
        ufs_sorted = sorted(
            [
                {
                    **u,
                    "taxaAdesao": round((u["usuariosUnicos"] / u["totalTecnicos"]) * 100, 1) if u["totalTecnicos"] > 0 else 0.0,
                }
                for u in r["ufsMap"].values()
            ],
            key=lambda x: (-x["totalSessoes"], -x["usuariosUnicos"], x["uf"]),
        )
        regioes_lista.append({
            "regiao": r["regiao"],
            "totalSessoes": r["totalSessoes"],
            "usuariosUnicos": r["usuariosUnicos"],
            "tecnicosAcessaram": r["tecnicosAcessaram"],
            "totalTecnicos": tot_t,
            "taxaAdesao": adesao,
            "tempoTotalSegundos": r["tempoTotalSegundos"],
            "ufs": ufs_sorted,
        })

    regioes_por_sessoes = sorted(regioes_lista, key=lambda x: (-x["totalSessoes"], -x["usuariosUnicos"], x["regiao"]))
    regioes_por_unicos = sorted(regioes_lista, key=lambda x: (-x["usuariosUnicos"], -x["totalSessoes"], x["regiao"]))

    sup_lista = []
    for s in sup_acc.values():
        tot_eq = s["totalTecnicos"]
        sup_lista.append({
            **s,
            "taxaAdesao": round((s["tecnicosAcessaram"] / tot_eq) * 100, 1) if tot_eq > 0 else 0.0,
        })
    sup_lista.sort(key=lambda x: (-x["tecnicosAcessaram"], -x["taxaAdesao"], -x["totalSessoes"], x["nomeCompleto"]))

    tempo_medio_sessao = round(tempo_total_all / total_sessoes_all) if total_sessoes_all > 0 else 0

    return {
        "resumo": {
            "tecnicosAcessaram": tec_acessaram,
            "totalTecnicos": total_tec,
            "taxaAdesaoTecnicos": round((tec_acessaram / total_tec) * 100, 1) if total_tec > 0 else 0.0,
            "supervisoresAcessaram": sup_acessaram,
            "totalSupervisores": total_sup,
            "taxaAdesaoSupervisores": round((sup_acessaram / total_sup) * 100, 1) if total_sup > 0 else 0.0,
            "moderadoresAcessaram": mod_acessaram,
            "totalSessoes": total_sessoes_all,
            "totalSessoesTecnicos": total_sessoes_tec,
            "totalSessoesSupervisores": total_sessoes_sup,
            "totalSessoesModeradores": total_sessoes_mod,
            "tempoTotalSegundos": tempo_total_all,
            "tempoTotalTecnicosSegundos": tempo_tec,
            "tempoTotalSupervisoresSegundos": tempo_sup,
            "tempoTotalModeradoresSegundos": tempo_mod,
            "tempoMedioSessaoSegundos": tempo_medio_sessao,
        },
        "regioes": regioes_por_sessoes,
        "destaquesRegioes": {
            "maiorPorSessoes": regioes_por_sessoes[0] if regioes_por_sessoes else None,
            "menorPorSessoes": regioes_por_sessoes[-1] if regioes_por_sessoes else None,
            "maiorPorUnicos": regioes_por_unicos[0] if regioes_por_unicos else None,
            "menorPorUnicos": regioes_por_unicos[-1] if regioes_por_unicos else None,
        },
        "supervisores": sup_lista,
        "destaquesSupervisores": {
            "maiorEngajamento": sup_lista[0] if sup_lista else None,
            "menorEngajamento": sup_lista[-1] if sup_lista else None,
        },
    }


@router.get("/auditoria/dashboard-acessos", status_code=200)
def get_dashboard_acessos_moderador(
    response: Response,
    modoPeriodo: str = Query("campanha_atual", description="campanha_atual | campanha | hoje | 7dias | mes | custom"),
    idCampanha: Optional[int] = Query(None),
    dataInicio: Optional[str] = Query(None),
    dataFim: Optional[str] = Query(None),
    incluirInativos: bool = Query(False),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Retorna visão executiva consolidada de acessos ao portal para Moderadores."""
    check_moderador_permission(current_user)
    dt_ini_param = _validar_data_iso(dataInicio, "dataInicio")
    dt_fim_param = _validar_data_iso(dataFim, "dataFim")

    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["X-Content-Type-Options"] = "nosniff"

    try:
        with get_db_cursor(commit=True) as cur:
            _expirar_sessoes_inativas(cur)

            dt_ini, dt_fim, periodo_label, campanha_atual, campanhas = _resolver_periodo_dashboard(
                cur, modoPeriodo, idCampanha, dt_ini_param, dt_fim_param
            )

            tecnicos, supervisores, moderadores = _carregar_estrutura_operacional(cur, incluirInativos)
            sessoes_periodo = _consultar_sessoes_por_matricula(cur, dt_ini, dt_fim)
            consolidado = _consolidar_metricas_periodo(tecnicos, supervisores, moderadores, sessoes_periodo)

            # Resumo fixo da Campanha Atual para comparação direta com qualquer período filtrado
            if campanha_atual and (campanha_atual["dataInicio"] != dt_ini or campanha_atual["dataFim"] != dt_fim):
                sessoes_camp_atual = _consultar_sessoes_por_matricula(
                    cur, campanha_atual["dataInicio"], campanha_atual["dataFim"]
                )
                cons_camp = _consolidar_metricas_periodo(tecnicos, supervisores, moderadores, sessoes_camp_atual)
                resumo_camp_atual = {
                    "idCampanha": campanha_atual["idCampanha"],
                    "dataInicio": campanha_atual["dataInicio"],
                    "dataFim": campanha_atual["dataFim"],
                    **cons_camp["resumo"],
                }
            elif campanha_atual:
                resumo_camp_atual = {
                    "idCampanha": campanha_atual["idCampanha"],
                    "dataInicio": campanha_atual["dataInicio"],
                    "dataFim": campanha_atual["dataFim"],
                    **consolidado["resumo"],
                }
            else:
                resumo_camp_atual = None

            # Online agora em tempo real
            cur.execute("""
                SELECT COUNT(*) AS usuarios_online
                FROM tb_sessao_acesso
                WHERE status = 'ATIVA'
                  AND ultimo_ping_at >= CURRENT_TIMESTAMP - interval '2 minutes'
                  AND UPPER(TRIM(COALESCE(matricula, ''))) NOT IN %s;
            """, (_TEST_MATRICULAS,))
            online_agora = int((cur.fetchone() or {}).get("usuarios_online") or 0)

            # Evolução diária no recorte selecionado
            tec_mats = tuple({t["matricula_norm"] for t in tecnicos if t.get("matricula_norm")}) or ("__NONE__",)
            sup_mats = tuple({s["matricula_norm"] for s in supervisores if s.get("matricula_norm")}) or ("__NONE__",)
            cur.execute("""
                SELECT
                    (s.login_at AT TIME ZONE 'America/Sao_Paulo')::date AS dia,
                    COUNT(*) AS total_sessoes,
                    COUNT(DISTINCT CASE WHEN UPPER(TRIM(s.matricula)) IN %s THEN UPPER(TRIM(s.matricula)) END) AS tecnicos_unicos,
                    COUNT(DISTINCT CASE WHEN UPPER(TRIM(s.matricula)) IN %s THEN UPPER(TRIM(s.matricula)) END) AS supervisores_unicos
                FROM tb_sessao_acesso s
                WHERE (s.login_at AT TIME ZONE 'America/Sao_Paulo')::date >= %s::date
                  AND (s.login_at AT TIME ZONE 'America/Sao_Paulo')::date <= %s::date
                  AND UPPER(TRIM(COALESCE(s.matricula, ''))) NOT IN %s
                GROUP BY 1
                ORDER BY 1 ASC;
            """, (tec_mats, sup_mats, dt_ini, dt_fim, _TEST_MATRICULAS))
            evolucao = [
                {
                    "data": r["dia"].isoformat() if hasattr(r["dia"], "isoformat") else str(r["dia"])[:10],
                    "totalSessoes": int(r.get("total_sessoes") or 0),
                    "tecnicosUnicos": int(r.get("tecnicos_unicos") or 0),
                    "supervisoresUnicos": int(r.get("supervisores_unicos") or 0),
                }
                for r in (cur.fetchall() or [])
            ]

            consolidado["resumo"]["usuariosOnlineAgora"] = online_agora

            return {
                "periodo": {
                    "modo": modoPeriodo,
                    "label": periodo_label,
                    "dataInicio": dt_ini,
                    "dataFim": dt_fim,
                    "campanhaAtual": resumo_camp_atual,
                    "campanhasDisponiveis": campanhas,
                },
                "evolucaoDiaria": evolucao,
                **consolidado,
            }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erro ao gerar dashboard de acessos para moderador: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Erro interno ao gerar dashboard de acessos.")
