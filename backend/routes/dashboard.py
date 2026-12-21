import logging
import re
import io
import calendar
from typing import Optional, List, Dict, Any, Tuple
from datetime import date, datetime, timedelta
from fastapi import APIRouter, Query, HTTPException, Request, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
try:
    from core.database import get_db_cursor
    from core.security import decode_access_token, get_current_user
    from routes.dashboard_helpers import (
        MESES_NOMES, formatar_label_mes, val_to_pct, val_to_double,
        carregar_lookup_bases, resolver_intervalo_datas, safe_int,
        resolver_codigo_atp, resolver_cts_equipe, extrair_componente_laudo, resolver_cts_supervisor,
        resolver_ct_codigos_perdas, SQL_EXCLUSAO_REINCIDENTES_INVALIDOS,
        agrupar_eventos_por_semana_periodo, aplicar_escopo_reincidentes,
        sql_exclusao_pecas_estruturais, sql_exclusao_ssd_pep_3413, sql_exclusao_a008_duplicada_pecas, agora_brasilia,
        obter_contexto_supervisor_detalhado, obter_contexto_supervisor_por_id, construir_filtro_escopo_supervisor_chamado,
        sql_norm_expr, sql_expr_localidade_bi, gerar_dados_sandbox_teste, montar_serie_acumulada_mes,
        carregar_mapas_validacao_e_ferias, resolver_validacao_supervisao_premio, PARECER_VALIDACAO_LABELS,
        resolver_nomes_exatos_tecnico, sql_norm_nome_expr,
        sql_ct_efetivo_chamado_expr, construir_filtro_cts_chamado_multi_uf,
        calcular_campos_faltantes_chamado, carregar_catalogos_ajuste_chamado, aplicar_ajuste_manual_chamado
    )
    from routes.export_ranking_helper import gerar_workbook_ranking_xlsx
except ImportError:
    try:
        from backend.core.database import get_db_cursor
        from backend.core.security import decode_access_token, get_current_user
        from backend.routes.dashboard_helpers import (
            MESES_NOMES, formatar_label_mes, val_to_pct, val_to_double,
            carregar_lookup_bases, resolver_intervalo_datas, safe_int,
            resolver_codigo_atp, resolver_cts_equipe, extrair_componente_laudo, resolver_cts_supervisor,
            resolver_ct_codigos_perdas, SQL_EXCLUSAO_REINCIDENTES_INVALIDOS,
            agrupar_eventos_por_semana_periodo, aplicar_escopo_reincidentes,
            sql_exclusao_pecas_estruturais, sql_exclusao_ssd_pep_3413, sql_exclusao_a008_duplicada_pecas, agora_brasilia,
            obter_contexto_supervisor_detalhado, obter_contexto_supervisor_por_id, construir_filtro_escopo_supervisor_chamado,
            sql_norm_expr, sql_expr_localidade_bi, gerar_dados_sandbox_teste, montar_serie_acumulada_mes,
            carregar_mapas_validacao_e_ferias, resolver_validacao_supervisao_premio, PARECER_VALIDACAO_LABELS,
            resolver_nomes_exatos_tecnico, sql_norm_nome_expr,
            sql_ct_efetivo_chamado_expr, construir_filtro_cts_chamado_multi_uf,
            calcular_campos_faltantes_chamado, carregar_catalogos_ajuste_chamado, aplicar_ajuste_manual_chamado
        )
        from backend.routes.export_ranking_helper import gerar_workbook_ranking_xlsx
    except ImportError:
        from api.core.database import get_db_cursor
        from api.core.security import decode_access_token, get_current_user
        from api.routes.dashboard_helpers import (
            MESES_NOMES, formatar_label_mes, val_to_pct, val_to_double,
            carregar_lookup_bases, resolver_intervalo_datas, safe_int,
            resolver_codigo_atp, resolver_cts_equipe, extrair_componente_laudo, resolver_cts_supervisor,
            resolver_ct_codigos_perdas, SQL_EXCLUSAO_REINCIDENTES_INVALIDOS,
            agrupar_eventos_por_semana_periodo, aplicar_escopo_reincidentes,
            sql_exclusao_pecas_estruturais, sql_exclusao_ssd_pep_3413, sql_exclusao_a008_duplicada_pecas, agora_brasilia,
            obter_contexto_supervisor_detalhado, obter_contexto_supervisor_por_id, construir_filtro_escopo_supervisor_chamado,
            sql_norm_expr, sql_expr_localidade_bi, gerar_dados_sandbox_teste, montar_serie_acumulada_mes,
            carregar_mapas_validacao_e_ferias, resolver_validacao_supervisao_premio, PARECER_VALIDACAO_LABELS,
            resolver_nomes_exatos_tecnico, sql_norm_nome_expr,
            sql_ct_efetivo_chamado_expr, construir_filtro_cts_chamado_multi_uf,
            calcular_campos_faltantes_chamado, carregar_catalogos_ajuste_chamado, aplicar_ajuste_manual_chamado
        )
        from api.routes.export_ranking_helper import gerar_workbook_ranking_xlsx

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Dashboard & KPIs"], dependencies=[Depends(get_current_user)])

# Mapeamento Macro-Região Brasil por UF
MAPA_UF_REGIAO_BRASIL = {
    'PR': 'SUL', 'SC': 'SUL', 'RS': 'SUL',
    'SP': 'SUDESTE', 'RJ': 'SUDESTE', 'MG': 'SUDESTE', 'ES': 'SUDESTE',
    'BA': 'NORDESTE', 'PE': 'NORDESTE', 'CE': 'NORDESTE', 'RN': 'NORDESTE',
    'PB': 'NORDESTE', 'AL': 'NORDESTE', 'SE': 'NORDESTE', 'MA': 'NORDESTE', 'PI': 'NORDESTE',
    'GO': 'CENTRO-OESTE', 'MT': 'CENTRO-OESTE', 'MS': 'CENTRO-OESTE', 'DF': 'CENTRO-OESTE',
    'AM': 'NORTE', 'PA': 'NORTE', 'RO': 'NORTE', 'AC': 'NORTE', 'TO': 'NORTE', 'AP': 'NORTE', 'RR': 'NORTE'
}

def resolver_macro_regiao(base_regiao: Optional[str], base_uf: Optional[str], colab_regiao: Optional[str]) -> str:
    if base_regiao and base_regiao.strip():
        return base_regiao.strip().upper()
    uf = (base_uf or colab_regiao or '').strip().upper()
    return MAPA_UF_REGIAO_BRASIL.get(uf, 'OUTRA')

# Diretriz Brilha+: SERVIDOR mantém volume/SLA/RRC, mas não contabiliza perda por falha de gestão
SQL_FILTRO_CHAMADOS_PERDAS = (
    "UPPER(TRIM(COALESCE(c.classifica_chamado, ''))) IN ('PERFORMANCE FALHA GESTAO', 'TRANSFERENCIA ENTRE BASES') "
    "AND NOT (UPPER(TRIM(COALESCE(c.classifica_chamado, ''))) = 'PERFORMANCE FALHA GESTAO' "
    "AND UPPER(COALESCE(c.equipamento, '')) LIKE '%%SERVIDOR%%')"
)

# Diretriz Brilha+: Peças solicitadas em chamados de ORÇAMENTO (uso inadequado cobrado do cliente) ou improdutivos/cancelados não contabilizam
SQL_EXCLUSAO_ENCDESC_NAO_GARANTIA = (
    "UPPER(COALESCE(ch.encdesc, '')) NOT IN "
    "('IMPRODUTIVO', 'ORÇAMENTO', 'ORCAMENTO', 'CANCELADO', 'GARANTIA ALL COVERED')"
)

SQL_EXCLUSAO_ACAO_ORCAMENTO = (
    "(UPPER(COALESCE(p.acao, '')) NOT LIKE '%%ORÇAMENTO%%' "
    "AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%%ORCAMENTO%%')"
)



@router.get("/dashboard/version")
def get_version():
    return {
        "version": "v1-digitaltwin-fastapi-serverless",
        "runtime": "python-fastapi",
        "timestamp": datetime.now().isoformat()
    }

def _resolver_contexto_auditoria_supervisor(cur, current_user: Dict[str, Any], id_supervisor: Optional[int]) -> Dict[str, Any]:
    """Resolve contexto do supervisor logado ou, para Moderador/Gerente/Coordenador, do supervisor auditado (ou global se None)."""
    ctx = obter_contexto_supervisor_detalhado(cur, current_user)
    is_global = bool(ctx.get("isModerador") or ctx.get("isGerente") or ctx.get("isCoordenador"))
    if id_supervisor is None:
        if is_global:
            cur.execute("""
                SELECT ct_codigo, nome_atp AS nome_base, COALESCE(tipo_atp, 'COMPLETA') AS tipo_atp,
                       cidade, uf
                FROM public.tb_base_atp
                WHERE COALESCE(ativa, TRUE) = TRUE
                  AND ct_codigo IS NOT NULL
                  AND COALESCE(ct_codigo, '') <> 'TESTE-SUP17'
                ORDER BY uf ASC NULLS LAST, cidade ASC NULLS LAST, ct_codigo ASC;
            """)
            bases_all = []
            seen_ct = set()
            for b in (cur.fetchall() or []):
                ct = str(b.get("ct_codigo") or "").strip()
                if not ct or ct in seen_ct:
                    continue
                seen_ct.add(ct)
                nome_base = (b.get("nome_base") or ct).strip()
                cid = (b.get("cidade") or "").strip().upper() or None
                uf = (b.get("uf") or "").strip().upper() or None
                bases_all.append({
                    "ctCodigo": ct,
                    "nomeBase": nome_base,
                    "torreLabel": None,
                    "tipoAtp": b.get("tipo_atp") or "COMPLETA",
                    "isTeste": False,
                    "cidade": cid,
                    "uf": uf,
                    "cidades": [cid] if cid else [],
                    "label": f"{ct} — {nome_base}",
                })
            return {**ctx, "bases": bases_all}
        return ctx
    if is_global:
        ctx_alvo = obter_contexto_supervisor_por_id(cur, int(id_supervisor))
        return {
            **ctx_alvo,
            "isModerador": bool(ctx.get("isModerador")),
            "isGerente": bool(ctx.get("isGerente")),
            "isCoordenador": bool(ctx.get("isCoordenador")),
        }
    if ctx.get("isSupervisor") and ctx.get("idSupervisor") != int(id_supervisor):
        raise HTTPException(status_code=403, detail="Supervisores não podem visualizar o painel de outro supervisor.")
    return ctx


@router.get("/dashboard/supervisao/contexto")
def get_supervisao_contexto(
    idSupervisor: Optional[int] = Query(None, description="Supervisor opcional (uso exclusivo Moderador/Gerente/Coord)"),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Retorna o contexto de Bases ATP / Torres vinculadas ao supervisor logado ou selecionado para auditoria."""
    with get_db_cursor() as cur:
        ctx = _resolver_contexto_auditoria_supervisor(cur, current_user, idSupervisor)
        return {
            "isSupervisor": bool(ctx.get("isSupervisor")),
            "isModerador": bool(ctx.get("isModerador")),
            "isGerente": bool(ctx.get("isGerente")),
            "isCoordenador": bool(ctx.get("isCoordenador")),
            "idSupervisor": ctx.get("idSupervisor"),
            "isTeste": bool(ctx.get("isTeste")),
            "bases": ctx.get("bases") or [],
        }


@router.get("/dashboard/supervisao/operacao")
def get_supervisao_operacao(
    mesAno: Optional[str] = Query(None, description="Data YYYY-MM-DD ou label de campanha"),
    campanhaId: Optional[int] = Query(None, description="ID da Campanha"),
    segmento: Optional[str] = Query("Total", description="Total, Gov ou Corp"),
    equipe: Optional[str] = Query(None, description="CT Código da Base ATP selecionada"),
    cidade: Optional[str] = Query(None, description="Cidade do detentor do chamado"),
    idSupervisor: Optional[int] = Query(None, description="Supervisor opcional (uso exclusivo Moderador/Gerente/Coord)"),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Visão operacional estilo BI (Matriz SLA, Acumulado Diário e Perdas por Localidade) para Supervisores."""
    with get_db_cursor() as cur:
        ctx = _resolver_contexto_auditoria_supervisor(cur, current_user, idSupervisor)
        if not ctx.get("isSupervisor") and not ctx.get("isModerador") and not ctx.get("isGerente") and not ctx.get("isCoordenador"):
            raise HTTPException(status_code=403, detail="Acesso restrito a perfis de supervisão ou gestão.")

        if ctx.get("isTeste"):
            return gerar_dados_sandbox_teste(ct_codigo=equipe or "TESTE-SUP17", segmento=segmento, cidade=cidade, mes_ano=mesAno)

        is_sup = bool(ctx.get("isSupervisor"))
        target_sup_id = ctx.get("idSupervisor") if is_sup else idSupervisor
        restricted = is_sup or bool(target_sup_id)
        bases_auth = ctx.get("ctCodigos") if is_sup else None

        where_sup, params_sup = construir_filtro_escopo_supervisor_chamado(
            cur,
            sup_id=target_sup_id,
            ct_filtro=equipe,
            alias_c="c",
            alias_ch="c",
            is_supervisor_restricted=restricted,
            bases_autorizadas=bases_auth,
        )

        d_ini, d_fim = resolver_intervalo_datas(cur, mesAno, campanhaId)
        conds: List[str] = [
            "c.sla_status IS NOT NULL",
            "TRIM(c.sla_status) <> ''",
            "NOT COALESCE(c.is_urna, FALSE)",
            "(ch.gp_segmento IS NULL OR ch.gp_segmento <> 'VAR')",
            "(ch.tipo IS NULL OR ch.tipo NOT IN ('VISTORIA', 'VENDA DE SERVIÇOS', 'SOLICITAÇÃO DE ORÇAMENTO', 'ACOMPANHAMENTO GOV/CORP/TE'))",
            "(c.texto_encerrado IS NULL OR c.texto_encerrado NOT ILIKE '%%CANCELAD%%')",
        ]
        params: List[Any] = []

        if d_ini and d_fim:
            conds.append("c.ft >= %s AND c.ft <= %s")
            params.extend([d_ini, d_fim])

        seg_up = (segmento or "Total").strip().lower()
        is_gov_sql = "(c.projeto LIKE 'H3-%%' OR UPPER(COALESCE(c.projeto, '')) LIKE '%%GOV%%' OR ch.gp_segmento = 'GOV')"
        if seg_up == "gov":
            conds.append(is_gov_sql)
        elif seg_up == "corp":
            conds.append(f"NOT {is_gov_sql}")

        conds.append(where_sup)
        params.extend(params_sup)

        base_where_no_city = " AND ".join(conds)

        cur.execute(
            f"""
            SELECT DISTINCT UPPER(TRIM(c.detentor_cidade)) AS cidade_nome
            FROM public.tb_chamado c
            LEFT JOIN public.chamados ch ON ch.chamado = c.chamado::text
            WHERE {base_where_no_city}
              AND NULLIF(TRIM(c.detentor_cidade), '') IS NOT NULL
            ORDER BY 1 ASC
            LIMIT 300;
            """,
            tuple(params),
        )
        cidades_disponiveis = [r["cidade_nome"] for r in cur.fetchall() if r.get("cidade_nome")]

        conds_final = list(conds)
        params_final = list(params)
        if cidade and cidade.strip():
            conds_final.append(f"{sql_norm_expr('c.detentor_cidade')} = {sql_norm_expr('%s')}")
            params_final.append(cidade.strip())

        where_final = " AND ".join(conds_final)
        ct_clean = (equipe or "").strip() or None

        base_meta: Dict[str, Dict[str, Any]] = {}
        for b in (ctx.get("bases") or []):
            base_meta[b["ctCodigo"]] = b

        ct_eff_c = sql_ct_efetivo_chamado_expr("c")
        group_by_city = bool(ct_clean)
        if group_by_city:
            cur.execute(
                f"""
                SELECT
                    {ct_eff_c} AS ct_codigo,
                    MAX(COALESCE(ba.nome_atp, NULLIF(TRIM(c.assistencia_nome), ''), {ct_eff_c})) AS nome_base,
                    COALESCE(NULLIF(UPPER(TRIM(c.detentor_cidade)), ''), 'NÃO INFORMADA') AS cidade_destaque,
                    COUNT(*) FILTER (WHERE UPPER(TRIM(c.sla_status)) IN ('DENTRO', 'NO PRAZO')) AS dentro,
                    COUNT(*) FILTER (WHERE UPPER(TRIM(c.sla_status)) NOT IN ('DENTRO', 'NO PRAZO')) AS fora,
                    COUNT(*) AS total,
                    COUNT(*) FILTER (WHERE UPPER(TRIM(COALESCE(c.classifica_chamado, ''))) LIKE 'PEDIDO DE PE%%') AS qtde_pp,
                    COUNT(*) FILTER (WHERE UPPER(TRIM(COALESCE(c.classifica_chamado, ''))) = 'PERFORMANCE FALHA GESTAO') AS qtde_perf,
                    COUNT(*) FILTER (WHERE UPPER(TRIM(COALESCE(c.classifica_chamado, ''))) = 'TRANSFERENCIA ENTRE BASES') AS qtde_transf,
                    COUNT(*) FILTER (WHERE UPPER(TRIM(COALESCE(c.classifica_chamado, ''))) = 'PP PAGO COM BACKUP') AS qtde_bkp
                FROM public.tb_chamado c
                LEFT JOIN public.chamados ch ON ch.chamado = c.chamado::text
                LEFT JOIN public.tb_base_atp ba ON ba.ct_codigo = {ct_eff_c}
                WHERE {where_final}
                GROUP BY {ct_eff_c}, COALESCE(NULLIF(UPPER(TRIM(c.detentor_cidade)), ''), 'NÃO INFORMADA')
                ORDER BY total DESC, cidade_destaque ASC;
                """,
                tuple(params_final),
            )
        else:
            cur.execute(
                f"""
                SELECT
                    {ct_eff_c} AS ct_codigo,
                    MAX(COALESCE(ba.nome_atp, NULLIF(TRIM(c.assistencia_nome), ''), {ct_eff_c})) AS nome_base,
                    NULL::text AS cidade_destaque,
                    COUNT(*) FILTER (WHERE UPPER(TRIM(c.sla_status)) IN ('DENTRO', 'NO PRAZO')) AS dentro,
                    COUNT(*) FILTER (WHERE UPPER(TRIM(c.sla_status)) NOT IN ('DENTRO', 'NO PRAZO')) AS fora,
                    COUNT(*) AS total,
                    COUNT(*) FILTER (WHERE UPPER(TRIM(COALESCE(c.classifica_chamado, ''))) LIKE 'PEDIDO DE PE%%') AS qtde_pp,
                    COUNT(*) FILTER (WHERE UPPER(TRIM(COALESCE(c.classifica_chamado, ''))) = 'PERFORMANCE FALHA GESTAO') AS qtde_perf,
                    COUNT(*) FILTER (WHERE UPPER(TRIM(COALESCE(c.classifica_chamado, ''))) = 'TRANSFERENCIA ENTRE BASES') AS qtde_transf,
                    COUNT(*) FILTER (WHERE UPPER(TRIM(COALESCE(c.classifica_chamado, ''))) = 'PP PAGO COM BACKUP') AS qtde_bkp
                FROM public.tb_chamado c
                LEFT JOIN public.chamados ch ON ch.chamado = c.chamado::text
                LEFT JOIN public.tb_base_atp ba ON ba.ct_codigo = {ct_eff_c}
                WHERE {where_final}
                GROUP BY {ct_eff_c}
                ORDER BY total DESC, ct_codigo ASC;
                """,
                tuple(params_final),
            )
        matrix_rows_raw = cur.fetchall()

        def _pct(num: int, den: int) -> float:
            return round((num / den) * 100.0, 2) if den > 0 else 0.0

        tabela = []
        tot_dentro = tot_fora = tot_total = tot_pp = tot_perf = tot_transf = tot_bkp = 0
        for r in matrix_rows_raw:
            ct = str(r.get("ct_codigo") or "").strip()
            meta = base_meta.get(ct) or {}
            dentro = int(r.get("dentro") or 0)
            fora = int(r.get("fora") or 0)
            total = int(r.get("total") or 0)
            q_pp = int(r.get("qtde_pp") or 0)
            q_perf = int(r.get("qtde_perf") or 0)
            q_transf = int(r.get("qtde_transf") or 0)
            q_bkp = int(r.get("qtde_bkp") or 0)

            tot_dentro += dentro
            tot_fora += fora
            tot_total += total
            tot_pp += q_pp
            tot_perf += q_perf
            tot_transf += q_transf
            tot_bkp += q_bkp

            tabela.append({
                "ctCodigo": ct,
                "nomeBase": meta.get("nomeBase") or r.get("nome_base") or ct,
                "torreLabel": meta.get("torreLabel"),
                "cidadeDestaque": r.get("cidade_destaque"),
                "dentro": dentro,
                "fora": fora,
                "total": total,
                "slaPct": _pct(dentro, total),
                "qtdePp": q_pp,
                "pctPp": _pct(q_pp, total),
                "qtdePerformance": q_perf,
                "pctPerformance": _pct(q_perf, total),
                "qtdeTransferencia": q_transf,
                "pctTransferencia": _pct(q_transf, total),
                "qtdePpPagoBackup": q_bkp,
                "pctPpPagoBackup": _pct(q_bkp, total),
            })

        tabela.sort(key=lambda x: (x["slaPct"], x["total"]), reverse=True)

        # Série Acumulada Diária
        cur.execute(
            f"""
            SELECT
                c.ft,
                COUNT(*) FILTER (WHERE UPPER(TRIM(c.sla_status)) IN ('DENTRO', 'NO PRAZO')) AS dentro_dia,
                COUNT(*) AS total_dia
            FROM public.tb_chamado c
            LEFT JOIN public.chamados ch ON ch.chamado = c.chamado::text
            WHERE {where_final} AND c.ft IS NOT NULL
            GROUP BY c.ft
            ORDER BY c.ft ASC;
            """,
            tuple(params_final),
        )
        serie_acum = montar_serie_acumulada_mes(cur.fetchall(), ref_date=d_fim or d_ini)

        # Quebra por Localidade (Capital / Região Metropolitana / Interior) para Perdas PP e Performance
        loc_sql = sql_expr_localidade_bi("c")
        cur.execute(
            f"""
            SELECT
                {loc_sql} AS localidade,
                COUNT(*) FILTER (WHERE UPPER(TRIM(COALESCE(c.classifica_chamado, ''))) LIKE 'PEDIDO DE PE%%') AS qtde_pp,
                COUNT(*) FILTER (WHERE UPPER(TRIM(COALESCE(c.classifica_chamado, ''))) = 'PERFORMANCE FALHA GESTAO') AS qtde_perf
            FROM public.tb_chamado c
            LEFT JOIN public.chamados ch ON ch.chamado = c.chamado::text
            WHERE {where_final}
              AND UPPER(TRIM(COALESCE(c.classifica_chamado, ''))) IN ('PEDIDO DE PEÇA', 'PEDIDO DE PECA', 'PERFORMANCE FALHA GESTAO')
            GROUP BY 1;
            """,
            tuple(params_final),
        )
        pp_itens = []
        perf_itens = []
        pp_sum = 0
        perf_sum = 0
        loc_rows = cur.fetchall()
        for r in loc_rows:
            pp_sum += int(r.get("qtde_pp") or 0)
            perf_sum += int(r.get("qtde_perf") or 0)
        for r in loc_rows:
            loc_name = r.get("localidade") or "Interior"
            q_pp = int(r.get("qtde_pp") or 0)
            q_perf = int(r.get("qtde_perf") or 0)
            if q_pp > 0:
                pp_itens.append({"localidade": loc_name, "qtde": q_pp, "pct": _pct(q_pp, pp_sum)})
            if q_perf > 0:
                perf_itens.append({"localidade": loc_name, "qtde": q_perf, "pct": _pct(q_perf, perf_sum)})
        pp_itens.sort(key=lambda x: x["qtde"], reverse=True)
        perf_itens.sort(key=lambda x: x["qtde"], reverse=True)

        return {
            "isTeste": False,
            "ctFiltro": ct_clean,
            "segmento": segmento or "Total",
            "tabela": tabela,
            "total": {
                "dentro": tot_dentro,
                "fora": tot_fora,
                "total": tot_total,
                "slaPct": _pct(tot_dentro, tot_total),
                "qtdePp": tot_pp,
                "pctPp": _pct(tot_pp, tot_total),
                "qtdePerformance": tot_perf,
                "pctPerformance": _pct(tot_perf, tot_total),
                "qtdeTransferencia": tot_transf,
                "pctTransferencia": _pct(tot_transf, tot_total),
                "qtdePpPagoBackup": tot_bkp,
                "pctPpPagoBackup": _pct(tot_bkp, tot_total),
            },
            "serieAcumuladaDiaria": serie_acum,
            "perdasPorPp": {"total": pp_sum, "itens": pp_itens},
            "perdasPorPerformance": {"total": perf_sum, "itens": perf_itens},
            "cidadesDisponiveis": cidades_disponiveis,
        }


def _gerar_ranking_sandbox_teste(equipe: Optional[str] = None) -> List[Dict[str, Any]]:
    """Ranking sintético determinístico para o usuário de homologação 72916-SUP (TESTE-SUP17)."""
    if equipe and equipe.strip() != "TESTE-SUP17":
        return []
    return [
        {
            "posicaoRanking": 1,
            "idTecnico": -101,
            "tecnico": "TÉCNICO HOMOLOGAÇÃO ALPHA",
            "matricula": "TEST-101",
            "base": "Curitiba - PR",
            "localEquipe": "Curitiba - PR",
            "ctCodigoBase": "TESTE-SUP17",
            "ctBases": ["TESTE-SUP17"],
            "fotoPerfil": None,
            "statusColaborador": "Ativo",
            "idGestor": 17,
            "idSupervisor": 17,
            "nomeGestor": "MARCIO (SUPERVISOR)",
            "supervisor": "MARCIO (SUPERVISOR)",
            "regiao": "SUL",
            "baseAtp": "Base Fictícia Homologação (Testes)",
            "baseCidade": "CURITIBA",
            "baseUf": "PR",
            "chamados": 38,
            "reincEqPct": 1.2,
            "reincEqPts": 18.0,
            "reincIndPct": 0.0,
            "reincIndPts": 20.0,
            "pontosTotal": 94.5,
            "percentualPerdidos": 0.0,
            "pontosPerdidos": 20.0,
            "percentualSla": 94.74,
            "pontosSla": 24.5,
            "percentualReincidencia": 0.0,
            "pontosReincidencia": 20.0,
            "percentualReincidenciaEquipe": 1.2,
            "pontosReincidenciaEquipe": 18.0,
            "quantidadeProdutividade": 38,
            "pontosProdutividade": 12.0,
            "percentualEficienciaPecas": 96.0,
            "pontosPecas": 12.0,
            "elegivel": True,
            "motivoInelegibilidade": None,
            "mesReferencia": None,
            "historico": [],
        },
        {
            "posicaoRanking": 2,
            "idTecnico": -102,
            "tecnico": "TÉCNICO HOMOLOGAÇÃO BETA",
            "matricula": "TEST-102",
            "base": "Ponta Grossa - PR",
            "localEquipe": "Ponta Grossa - PR",
            "ctCodigoBase": "TESTE-SUP17",
            "ctBases": ["TESTE-SUP17"],
            "fotoPerfil": None,
            "statusColaborador": "Ativo",
            "idGestor": 17,
            "idSupervisor": 17,
            "nomeGestor": "MARCIO (SUPERVISOR)",
            "supervisor": "MARCIO (SUPERVISOR)",
            "regiao": "SUL",
            "baseAtp": "Base Fictícia Homologação (Testes)",
            "baseCidade": "PONTA GROSSA",
            "baseUf": "PR",
            "chamados": 26,
            "reincEqPct": 2.5,
            "reincEqPts": 15.0,
            "reincIndPct": 3.85,
            "reincIndPts": 16.0,
            "pontosTotal": 86.2,
            "percentualPerdidos": 3.85,
            "pontosPerdidos": 16.0,
            "percentualSla": 92.31,
            "pontosSla": 22.0,
            "percentualReincidencia": 3.85,
            "pontosReincidencia": 16.0,
            "percentualReincidenciaEquipe": 2.5,
            "pontosReincidenciaEquipe": 15.0,
            "quantidadeProdutividade": 26,
            "pontosProdutividade": 17.2,
            "percentualEficienciaPecas": 91.5,
            "pontosPecas": 17.2,
            "elegivel": True,
            "motivoInelegibilidade": None,
            "mesReferencia": None,
            "historico": [],
        },
    ]


@router.get("/dashboard/ranking")
def get_ranking(
    mesAno: Optional[str] = Query(None, description="Data YYYY-MM-DD"),
    campanhaId: Optional[int] = Query(None, description="ID da Campanha"),
    segmento: Optional[str] = Query(None, description="Total, Gov ou Corp"),
    equipe: Optional[str] = Query(None, description="Filtro opcional por Base ATP (ct_codigo)"),
    cidade: Optional[str] = Query(None, description="Filtro opcional por cidade"),
    idSupervisor: Optional[int] = Query(None, description="Filtro opcional por supervisor"),
    escopoSupervisor: bool = Query(False, description="Restringe ao escopo operacional do supervisor logado"),
    request: Request = None
):
    with get_db_cursor() as cur:
        # 1. Busca campanha (por ID ou ativa)
        if campanhaId:
            cur.execute("SELECT id_campanha, data_inicio, data_fim FROM tb_campanha WHERE id_campanha = %s;", (campanhaId,))
            campanha = cur.fetchone()
        else:
            cur.execute("SELECT id_campanha, data_inicio, data_fim FROM tb_campanha WHERE ativa = true ORDER BY id_campanha DESC LIMIT 1;")
            campanha = cur.fetchone()

        data_ref = None
        if mesAno and not campanhaId:
            try:
                data_ref = date.fromisoformat(mesAno)
            except Exception:
                data_ref = None

        if not data_ref:
            if campanha and campanha.get("data_fim"):
                # Verifica se há mês com dados na campanha
                cur.execute("""
                    SELECT MAX(mes_ano) as max_mes 
                    FROM tb_apuracao_mensal 
                    WHERE mes_ano BETWEEN %s AND %s AND total_chamados > 0;
                """, (campanha["data_inicio"], campanha["data_fim"]))
                row = cur.fetchone()
                if row and row.get("max_mes"):
                    data_ref = row["max_mes"]

            if not data_ref and mesAno:
                try:
                    data_ref = date.fromisoformat(mesAno)
                except Exception:
                    data_ref = None

            if not data_ref:
                cur.execute("SELECT MAX(mes_ano) as max_mes FROM tb_apuracao_mensal;")
                row = cur.fetchone()
                data_ref = row["max_mes"] if row and row.get("max_mes") else date.today().replace(day=1)

        # 2. Busca apuração do mês de referência (inclui Ativo, Emprestado, Férias com atuação ou já validado no ciclo)
        cur.execute("""
            SELECT a.*, 
                   c.id_colaborador AS id_tecnico, c.nome_completo, c.matricula, c.cargo, c.role, c.ct_codigo_base, c.ct_codigo_emprestimo,
                   c.status_colaborador, c.ativo, COALESCE(c.tipo_contrato, 'proprio') AS tipo_contrato,
                   c.data_demissao, c.data_inicio_ferias, c.data_fim_ferias,
                   c.regiao AS colab_regiao,
                   COALESCE(ge.id_colaborador, g.id_colaborador) AS id_gestor,
                   COALESCE(ge.nome_completo, g.nome_completo) AS nome_gestor,
                   COALESCE(s_emp.id_supervisor, s_dir.id_supervisor) AS id_supervisor_gestor,
                   b.nome_atp, b.cidade AS base_cidade, b.uf AS base_uf, b.regiao AS base_regiao,
                   COALESCE((SELECT ARRAY_AGG(cb.ct_codigo) FROM tb_colaborador_base cb WHERE cb.id_colaborador = c.id_colaborador AND EXISTS (SELECT 1 FROM tb_base_atp ba WHERE ba.ct_codigo = cb.ct_codigo AND COALESCE(ba.ativa, true) = true)), '{}') AS ct_bases,
                   (SELECT fp.foto_base64 FROM tb_foto_perfil fp WHERE fp.id_tecnico = c.id_colaborador LIMIT 1) AS foto_perfil
            FROM tb_apuracao_mensal a
            JOIN tb_colaborador c ON c.id_colaborador = a.id_tecnico 
                 AND (
                     (c.status_colaborador IN ('Ativo', 'Emprestado', 'Férias') AND COALESCE(c.ativo, true) = true)
                     OR c.status_colaborador = 'Férias'
                     OR EXISTS (
                         SELECT 1 FROM public.tb_validacao_supervisao vs
                         WHERE vs.id_tecnico = c.id_colaborador AND vs.mes_ano = a.mes_ano
                     )
                 )
                 AND NOT EXISTS (
                     SELECT 1 FROM tb_supervisor s 
                     WHERE UPPER(TRIM(s.matricula)) = UPPER(TRIM(c.matricula))
                 )
                 AND (c.role IS NULL OR c.role NOT IN ('SUPERVISOR', 'ADMINISTRADOR', 'ADMIN', 'MODERADOR', 'GERENTE', 'ROLE_SUPERVISOR', 'ROLE_ADMIN', 'ROLE_MODERADOR', 'ROLE_GERENTE'))
                 AND (c.cargo IS NULL OR (
                     UPPER(c.cargo) NOT LIKE '%%SUPERVISOR%%' 
                     AND UPPER(c.cargo) NOT LIKE '%%COORDENADOR%%' 
                     AND UPPER(c.cargo) NOT LIKE '%%GERENTE%%' 
                     AND UPPER(c.cargo) NOT LIKE '%%LIDER%%'
                 ))
                 AND UPPER(c.matricula) NOT IN ('ADMIN', 'JOSE.EDUARDO', 'LEONARDO.SUP', 'SANTANNA-SUP', '72916', '72916-SUP', '72916-TEC')
            LEFT JOIN tb_colaborador g ON g.id_colaborador = c.id_gestor
            LEFT JOIN tb_colaborador ge ON ge.id_colaborador = c.id_gestor_emprestimo
            LEFT JOIN tb_supervisor s_dir ON UPPER(TRIM(s_dir.matricula)) = UPPER(TRIM(g.matricula))
            LEFT JOIN tb_supervisor s_emp ON UPPER(TRIM(s_emp.matricula)) = UPPER(TRIM(ge.matricula))
            LEFT JOIN tb_base_atp b ON b.ct_codigo = COALESCE(NULLIF(TRIM(c.ct_codigo_emprestimo), ''), c.ct_codigo_base)
            WHERE a.mes_ano = %s
            ORDER BY a.pontuacao_total DESC;
        """, (data_ref,))
        apuracoes = cur.fetchall()

        if not apuracoes:
            if escopoSupervisor and request:
                auth_header = request.headers.get("Authorization") or request.headers.get("authorization")
                if auth_header and auth_header.startswith("Bearer "):
                    try:
                        user_payload = decode_access_token(auth_header.split(" ", 1)[1].strip())
                        token_user = {
                            "id": user_payload.get("id"),
                            "role": user_payload.get("role"),
                            "cargo": user_payload.get("cargo"),
                            "idSupervisor": user_payload.get("idSupervisor") or user_payload.get("id_supervisor"),
                            "matricula": user_payload.get("sub"),
                            "nome": user_payload.get("nome"),
                        }
                        if _resolver_contexto_auditoria_supervisor(cur, token_user, idSupervisor).get("isTeste"):
                            return _gerar_ranking_sandbox_teste(equipe=equipe)
                    except Exception:
                        pass
            return []

        # 3. Busca histórico de todos os técnicos
        tecnico_ids = [a["id_tecnico"] for a in apuracoes]
        historico_map: Dict[int, List[Dict[str, Any]]] = {tid: [] for tid in tecnico_ids}

        if campanha and campanha.get("data_inicio") and campanha.get("data_fim"):
            cur.execute("""
                SELECT * FROM tb_apuracao_mensal 
                WHERE id_tecnico = ANY(%s) AND mes_ano BETWEEN %s AND %s 
                ORDER BY mes_ano ASC;
            """, (tecnico_ids, campanha["data_inicio"], campanha["data_fim"]))
        else:
            cur.execute("""
                SELECT * FROM tb_apuracao_mensal 
                WHERE id_tecnico = ANY(%s) 
                ORDER BY mes_ano ASC;
            """, (tecnico_ids,))
        
        for h in cur.fetchall():
            tid = h["id_tecnico"]
            historico_map[tid].append(h)

        # 4. Lookup de bases, validações e janelas de férias
        cidade_por_ct = carregar_lookup_bases()
        validacoes_map, ferias_map = carregar_mapas_validacao_e_ferias(cur, data_ref)
        cur.execute("SELECT * FROM public.tb_validacao_supervisao WHERE id_tecnico = ANY(%s);", (tecnico_ids,))
        val_hist_map: Dict[Tuple[int, date], Dict[str, Any]] = {}
        for vh in cur.fetchall():
            if vh.get("mes_ano"):
                val_hist_map[(int(vh["id_tecnico"]), vh["mes_ano"].replace(day=1))] = vh
        cur.execute("SELECT id_colaborador, data_inicio, data_fim FROM public.tb_colaborador_ferias WHERE id_colaborador = ANY(%s) AND ativo = TRUE ORDER BY updated_at DESC;", (tecnico_ids,))
        ferias_hist_rows: Dict[int, List[Tuple[date, date]]] = {}
        for fh in cur.fetchall():
            ferias_hist_rows.setdefault(int(fh["id_colaborador"]), []).append((fh["data_inicio"], fh["data_fim"]))

        # 5. Monta DTOs idênticos ao Java + memória financeira & validação
        ranking_list = []
        posicao = 1

        for a in apuracoes:
            tid_curr = int(a["id_tecnico"])
            sem_chamados = not a.get("total_chamados") or a["total_chamados"] == 0
            historico_tecnico = historico_map.get(a["id_tecnico"], [])

            historico_dto_list = []
            for h in historico_tecnico:
                h_mes_ano = h.get("mes_ano")
                if campanha and campanha.get("data_inicio") and campanha.get("data_fim") and h_mes_ano:
                    if not (campanha["data_inicio"] <= h_mes_ano <= campanha["data_fim"]):
                        continue
                h_sem_ch = not h.get("total_chamados") or h["total_chamados"] == 0
                h_pts = 0.0 if h_sem_ch else val_to_double(h.get("pontuacao_total"))
                h_val_salva = val_hist_map.get((tid_curr, h_mes_ano.replace(day=1))) if h_mes_ano else None
                h_f_win = None
                if h_mes_ano:
                    for fi, ff in ferias_hist_rows.get(tid_curr, []):
                        if fi <= date(h_mes_ano.year, h_mes_ano.month, 28) and ff >= date(h_mes_ano.year, h_mes_ano.month, 1):
                            h_f_win = (fi, ff)
                            break
                if not h_f_win and a.get("data_inicio_ferias") and a.get("data_fim_ferias"):
                    h_f_win = (a["data_inicio_ferias"], a["data_fim_ferias"])

                h_res_val = resolver_validacao_supervisao_premio(
                    data_ref=h_mes_ano or data_ref,
                    pontos_total=h_pts,
                    total_chamados=int(h.get("total_chamados") or 0),
                    status_elegibilidade_base=False if h_sem_ch else bool(h.get("status_elegibilidade")),
                    motivo_base=h.get("motivo_inelegibilidade"),
                    status_colaborador=a.get("status_colaborador"),
                    ativo=bool(a.get("ativo", True)),
                    tipo_contrato=a.get("tipo_contrato"),
                    data_demissao=a.get("data_demissao"),
                    ferias_win=h_f_win,
                    validacao_salva=h_val_salva,
                    apuracao_row=h,
                )
                historico_dto_list.append({
                    "mes": formatar_label_mes(h.get("mes_ano")),
                    "mesReferencia": h["mes_ano"].isoformat() if h.get("mes_ano") else None,
                    "percentualSla": val_to_pct(h.get("atingimento_sla")),
                    "pontosSla": val_to_double(h.get("pontos_sla")),
                    "percentualReincidencia": val_to_pct(h.get("atingimento_reincidencia")),
                    "pontosReincidencia": val_to_double(h.get("pontos_reincidencia")),
                    "percentualReincidenciaEquipe": val_to_pct(h.get("atingimento_reincidencia_equipe")),
                    "pontosReincidenciaEquipe": val_to_double(h.get("pontos_reincidencia_equipe")),
                    "percentualEficienciaPecas": val_to_pct(h.get("atingimento_pecas")),
                    "pontosPecas": val_to_double(h.get("pontos_pecas")),
                    "percentualPerdidos": val_to_pct(h.get("atingimento_perdidos")),
                    "pontosPerdidos": val_to_double(h.get("pontos_perdidos")),
                    "pontosTotal": val_to_double(h.get("pontuacao_total")),
                    "elegivel": h_res_val["elegivelFinanceiro"],
                    "motivoInelegibilidade": h.get("motivo_inelegibilidade") or (None if h_res_val["elegivelFinanceiro"] else h_res_val["motivoFinal"]),
                    "fonteRrcDenominador": h.get("fonte_rrc_denominador"),
                    "fonteReincidencia": h.get("fonte_reincidencia"),
                    "fontePecas": h.get("fonte_pecas"),
                    "premioIntegral": h_res_val["premioIntegral"],
                    "premioCalculado": h_res_val["premio"],
                    "fatorProporcional": h_res_val["fatorProporcional"],
                    "faixaPremio": h_res_val["faixaPremio"],
                    "validacaoSupervisao": h_res_val["validacaoLabel"],
                    "justificativaPremio": h_res_val["justificativaPremio"],
                    "feriasInicio": h_res_val["feriasInicio"],
                    "feriasFim": h_res_val["feriasFim"],
                })

            # Resolução da Base ATP oficial e única do técnico
            ct_oficial = a.get("ct_codigo_emprestimo") or a.get("ct_codigo_base")
            if a.get("base_cidade") and a.get("base_uf"):
                base_label = f"{a.get('base_cidade')} - {a.get('base_uf')}".title()
            elif ct_oficial and ct_oficial in cidade_por_ct:
                base_label = cidade_por_ct[ct_oficial]
            elif a.get("nome_atp"):
                base_label = a.get("nome_atp")
            else:
                base_label = "Base Operacional"
            local_equipe = base_label

            macro_regiao = resolver_macro_regiao(a.get("base_regiao"), a.get("base_uf"), a.get("colab_regiao"))
            gestor_label = a.get("nome_gestor") or "Supervisão Geral"

            f_win_main = ferias_map.get(tid_curr)
            if not f_win_main and a.get("data_inicio_ferias") and a.get("data_fim_ferias"):
                f_win_main = (a["data_inicio_ferias"], a["data_fim_ferias"])
            res_val = resolver_validacao_supervisao_premio(
                data_ref=data_ref,
                pontos_total=0.0 if sem_chamados else val_to_double(a.get("pontuacao_total")),
                total_chamados=int(a.get("total_chamados") or 0),
                status_elegibilidade_base=False if sem_chamados else bool(a.get("status_elegibilidade")),
                motivo_base="Sem chamados atendidos no período" if sem_chamados else a.get("motivo_inelegibilidade"),
                status_colaborador=a.get("status_colaborador"),
                ativo=bool(a.get("ativo", True)),
                tipo_contrato=a.get("tipo_contrato"),
                data_demissao=a.get("data_demissao"),
                ferias_win=f_win_main,
                validacao_salva=validacoes_map.get(tid_curr),
                apuracao_row=a,
            )

            ranking_dto = {
                "posicaoRanking": posicao,
                "idTecnico": a["id_tecnico"],
                "tecnico": a["nome_completo"],
                "matricula": a["matricula"],
                "base": base_label,
                "localEquipe": local_equipe,
                "ctCodigoBase": ct_oficial,
                "ctBases": a.get("ct_bases") or [],
                "fotoPerfil": a.get("foto_perfil"),
                "statusColaborador": a.get("status_colaborador") or "Ativo",
                "tipoContrato": a.get("tipo_contrato") or "proprio",
                "idGestor": a.get("id_gestor"),
                "idSupervisor": a.get("id_supervisor_gestor"),
                "nomeGestor": gestor_label,
                "supervisor": gestor_label,
                "regiao": macro_regiao,
                "baseAtp": a.get("nome_atp"),
                "baseCidade": a.get("base_cidade"),
                "baseUf": a.get("base_uf"),
                "chamados": a.get("total_chamados") or 0,
                "reincEqPct": 0.0 if sem_chamados else val_to_pct(a.get("atingimento_reincidencia_equipe")),
                "reincEqPts": 0.0 if sem_chamados else val_to_double(a.get("pontos_reincidencia_equipe")),
                "reincIndPct": 0.0 if sem_chamados else val_to_pct(a.get("atingimento_reincidencia")),
                "reincIndPts": 0.0 if sem_chamados else val_to_double(a.get("pontos_reincidencia")),
                "pontosTotal": 0.0 if sem_chamados else val_to_double(a.get("pontuacao_total")),
                "percentualPerdidos": 0.0 if sem_chamados else val_to_pct(a.get("atingimento_perdidos")),
                "pontosPerdidos": 0.0 if sem_chamados else val_to_double(a.get("pontos_perdidos")),
                "percentualSla": 0.0 if sem_chamados else val_to_pct(a.get("atingimento_sla")),
                "pontosSla": 0.0 if sem_chamados else val_to_double(a.get("pontos_sla")),
                "percentualReincidencia": 0.0 if sem_chamados else val_to_pct(a.get("atingimento_reincidencia")),
                "pontosReincidencia": 0.0 if sem_chamados else val_to_double(a.get("pontos_reincidencia")),
                "percentualReincidenciaEquipe": 0.0 if sem_chamados else val_to_pct(a.get("atingimento_reincidencia_equipe")),
                "pontosReincidenciaEquipe": 0.0 if sem_chamados else val_to_double(a.get("pontos_reincidencia_equipe")),
                "quantidadeProdutividade": a.get("total_chamados") or 0,
                "pontosProdutividade": 0.0 if sem_chamados else val_to_double(a.get("pontos_pecas")),
                "percentualEficienciaPecas": 0.0 if sem_chamados else val_to_pct(a.get("atingimento_pecas")),
                "pontosPecas": 0.0 if sem_chamados else val_to_double(a.get("pontos_pecas")),
                "fonteRrcDenominador": a.get("fonte_rrc_denominador"),
                "fonteReincidencia": a.get("fonte_reincidencia"),
                "fontePecas": a.get("fonte_pecas"),
                "elegivel": res_val["elegivelFinanceiro"],
                "atingiuNotaCorte": (not sem_chamados) and (val_to_double(a.get("pontuacao_total")) >= 70.0),
                "motivoInelegibilidade": None if res_val["elegivelFinanceiro"] else res_val["motivoFinal"],
                "faixaPremio": res_val["faixaPremio"],
                "premioIntegral": res_val["premioIntegral"],
                "premio": res_val["premio"],
                "premioCalculado": res_val["premio"],
                "fatorProporcional": res_val["fatorProporcional"],
                "validacaoParecer": res_val["validacaoParecer"],
                "validacaoSupervisao": res_val["validacaoLabel"],
                "validacaoManual": res_val["validacaoManual"],
                "pagavel": res_val["pagavel"],
                "feriasInicio": res_val["feriasInicio"],
                "feriasFim": res_val["feriasFim"],
                "diasTrabalhados": res_val["diasTrabalhados"],
                "diasTotaisCiclo": res_val["diasTotaisCiclo"],
                "justificativaPremio": res_val["justificativaPremio"],
                "observacaoValidacao": res_val["observacaoValidacao"],
                "validadoPorNome": res_val["validadoPorNome"],
                "mesReferencia": a["mes_ano"].isoformat() if a.get("mes_ano") else None,
                "historico": historico_dto_list
            }

            ranking_list.append(ranking_dto)
            posicao += 1

        # Blindagem de segurança: Se a requisição vier de um técnico autenticado,
        # filtra a lista retornando apenas os indicadores do próprio técnico para
        # alimentar seu dashboard pessoal sem expor o ranking competitivo dos demais.
        ctx_sup: Dict[str, Any] = {}
        if request:
            auth_header = request.headers.get("Authorization") or request.headers.get("authorization")
            if auth_header and auth_header.startswith("Bearer "):
                token_str = auth_header.split(" ", 1)[1].strip()
                try:
                    user_payload = decode_access_token(token_str)
                    user_role = (user_payload.get("role") or "").upper()
                    user_cargo = (user_payload.get("cargo") or "").lower()
                    is_gestor = (
                        any(r in user_role for r in ("SUPERVISOR", "MODERADOR", "GERENTE", "ADMINISTRADOR", "ADMIN")) or
                        any(c in user_cargo for c in ("supervisor", "moderador", "gerente", "admin"))
                    )
                    if not is_gestor:
                        matricula_tec = str(user_payload.get("sub") or "").strip().upper()
                        nome_tec = str(user_payload.get("nome") or "").strip().upper()
                        return [
                            r for r in ranking_list
                            if (matricula_tec and str(r.get("matricula") or "").strip().upper() == matricula_tec)
                            or (nome_tec and str(r.get("tecnico") or "").strip().upper() == nome_tec)
                        ]

                    if escopoSupervisor:
                        token_user = {
                            "id": user_payload.get("id"),
                            "role": user_payload.get("role"),
                            "cargo": user_payload.get("cargo"),
                            "idSupervisor": user_payload.get("idSupervisor") or user_payload.get("id_supervisor"),
                            "matricula": user_payload.get("sub"),
                            "nome": user_payload.get("nome"),
                        }
                        ctx_sup = _resolver_contexto_auditoria_supervisor(cur, token_user, idSupervisor)
                        if ctx_sup.get("isTeste"):
                            return _gerar_ranking_sandbox_teste(equipe=equipe)

                        if ctx_sup.get("isSupervisor"):
                            sup_id = ctx_sup.get("idSupervisor")
                            bases_auth = set(ctx_sup.get("ctCodigos") or [])
                            bases_auth.discard("TESTE-SUP17")
                            if not sup_id or not bases_auth:
                                return []

                            def _tecnico_no_escopo(item: Dict[str, Any]) -> bool:
                                item_sup = item.get("idSupervisor")
                                ct_main = str(item.get("ctCodigoBase") or "").strip()
                                cts_all = {str(x).strip() for x in (item.get("ctBases") or []) if x}
                                if ct_main:
                                    cts_all.add(ct_main)
                                if equipe and equipe.strip():
                                    eq = equipe.strip()
                                    if eq not in bases_auth or eq not in cts_all:
                                        return False
                                    if eq == "2791040":
                                        return item_sup == sup_id
                                    return item_sup == sup_id or eq in cts_all
                                return (item_sup == sup_id) or bool((cts_all - {"2791040"}) & bases_auth)

                            ranking_list = [r for r in ranking_list if _tecnico_no_escopo(r)]
                except Exception:
                    pass

        if equipe and equipe.strip() and (not escopoSupervisor or not ctx_sup.get("isSupervisor")):
            eq = equipe.strip()
            ranking_list = [
                r for r in ranking_list
                if r.get("ctCodigoBase") == eq or eq in (r.get("ctBases") or [])
            ]

        if idSupervisor is not None and (not escopoSupervisor or not ctx_sup.get("isSupervisor")):
            ranking_list = [r for r in ranking_list if r.get("idSupervisor") == idSupervisor]

        if cidade and cidade.strip():
            cid_target = re.sub(r"\s+", " ", cidade.strip().upper())
            ranking_list = [
                r for r in ranking_list
                if cid_target in str(r.get("baseCidade") or r.get("base") or "").strip().upper()
            ]

        return ranking_list


# Mapeamento Macro-Região Brasil por UF
MAPA_UF_REGIAO_BRASIL = {
    'PR': 'SUL', 'SC': 'SUL', 'RS': 'SUL',
    'SP': 'SUDESTE', 'RJ': 'SUDESTE', 'MG': 'SUDESTE', 'ES': 'SUDESTE',
    'BA': 'NORDESTE', 'PE': 'NORDESTE', 'CE': 'NORDESTE', 'RN': 'NORDESTE',
    'PB': 'NORDESTE', 'AL': 'NORDESTE', 'SE': 'NORDESTE', 'MA': 'NORDESTE', 'PI': 'NORDESTE',
    'GO': 'CENTRO-OESTE', 'MT': 'CENTRO-OESTE', 'MS': 'CENTRO-OESTE', 'DF': 'CENTRO-OESTE',
    'AM': 'NORTE', 'PA': 'NORTE', 'RO': 'NORTE', 'AC': 'NORTE', 'TO': 'NORTE', 'AP': 'NORTE', 'RR': 'NORTE'
}

def resolver_macro_regiao(base_regiao: Optional[str], base_uf: Optional[str], colab_regiao: Optional[str]) -> str:
    if base_regiao and base_regiao.strip():
        return base_regiao.strip().upper()
    uf = (base_uf or colab_regiao or '').strip().upper()
    return MAPA_UF_REGIAO_BRASIL.get(uf, 'OUTRA')

@router.get("/dashboard/export/ranking/xlsx")
def export_ranking_xlsx(
    mesAno: Optional[str] = Query(None, description="Data YYYY-MM-DD"),
    campanhaId: Optional[int] = Query(None, description="ID da Campanha"),
    supervisorId: Optional[int] = Query(None, description="ID do Gestor/Supervisor"),
    regiao: Optional[str] = Query(None, description="Região Macro ou UF"),
    baseAtp: Optional[str] = Query(None, description="Código CT ou Nome da Base"),
    elegibilidade: Optional[str] = Query("TODOS", description="TODOS, ELEGIVEIS, INELEGIVEIS"),
    apenasElegiveis: bool = Query(False, description="Filtrar apenas elegíveis"),
    request: Request = None
):
    """
    Exportação oficial parametrizada dos resultados da campanha em formato Excel (.xlsx).
    Suporta filtros dinâmicos de Gestão (Supervisor), Região, Base ATP e Elegibilidade.
    Se nenhum filtro estiver selecionado (ou valor neutro 'TODOS'/'TODAS'), extrai a base completa de 100% dos técnicos.
    Gera pasta de trabalho padrão oficial:
      1. 'Resumo': Capa executiva (aba ativa inicial) com ganhadores, valor total a pagar e consolidado por coordenador/faixa.
      2. 'Elegíveis & Premiação': Apenas os técnicos elegíveis com suas respectivas pontuações e premiações projetadas.
      3. 'Ranking Completo': Todos os técnicos do recorte com status e motivo de inelegibilidade.
      4..N. Uma aba individual para cada Coordenador/Supervisor presente no recorte.
    """
    # Normalização de tipos para compatibilidade com chamadas diretas e FastAPI
    campanha_id = campanhaId if isinstance(campanhaId, int) else None
    supervisor_id = supervisorId if isinstance(supervisorId, int) else None
    regiao_val = regiao if isinstance(regiao, str) else None
    base_atp_val = baseAtp if isinstance(baseAtp, str) else None
    elegibilidade_val = elegibilidade if isinstance(elegibilidade, str) else "TODOS"
    apenas_elegiveis_val = apenasElegiveis if isinstance(apenasElegiveis, bool) else False

    with get_db_cursor() as cur:
        # 1. Busca campanha (por ID ou ativa)
        if campanha_id:
            cur.execute("SELECT id_campanha, data_inicio, data_fim FROM tb_campanha WHERE id_campanha = %s;", (campanha_id,))
            campanha = cur.fetchone()
        else:
            cur.execute("SELECT id_campanha, data_inicio, data_fim FROM tb_campanha WHERE ativa = true ORDER BY id_campanha DESC LIMIT 1;")
            campanha = cur.fetchone()

        data_ref = None
        if mesAno and not campanha_id:
            try:
                data_ref = date.fromisoformat(mesAno)
            except Exception:
                data_ref = None

        if not data_ref:
            if campanha and campanha.get("data_fim"):
                cur.execute("""
                    SELECT MAX(mes_ano) as max_mes 
                    FROM tb_apuracao_mensal 
                    WHERE mes_ano BETWEEN %s AND %s AND total_chamados > 0;
                """, (campanha["data_inicio"], campanha["data_fim"]))
                row = cur.fetchone()
                if row and row.get("max_mes"):
                    data_ref = row["max_mes"]

            if not data_ref and mesAno:
                try:
                    data_ref = date.fromisoformat(mesAno)
                except Exception:
                    data_ref = None

            if not data_ref:
                cur.execute("SELECT MAX(mes_ano) as max_mes FROM tb_apuracao_mensal WHERE total_chamados > 0;")
                row = cur.fetchone()
                data_ref = row["max_mes"] if row and row.get("max_mes") else date.today().replace(day=1)

        # 2. Busca apurações com dados cadastrais, contrato e histórico de férias/validação
        cur.execute("""
            SELECT a.*, 
                   c.id_colaborador AS id_tecnico, c.nome_completo, c.matricula, c.cargo, c.role, c.ct_codigo_base, c.ct_codigo_emprestimo, c.regiao as colab_regiao,
                   c.status_colaborador, c.ativo, COALESCE(c.tipo_contrato, 'proprio') AS tipo_contrato,
                   c.data_demissao, c.data_inicio_ferias, c.data_fim_ferias,
                   COALESCE(ge.id_colaborador, g.id_colaborador) AS id_gestor,
                   COALESCE(ge.nome_completo, g.nome_completo) AS nome_gestor,
                   COALESCE(s_emp.id_supervisor, s_dir.id_supervisor) AS id_supervisor_gestor,
                   b.nome_atp, b.cidade as base_cidade, b.uf as base_uf, b.regiao as base_regiao,
                   COALESCE((SELECT ARRAY_AGG(cb.ct_codigo) FROM tb_colaborador_base cb WHERE cb.id_colaborador = c.id_colaborador), '{}') AS ct_bases
            FROM tb_apuracao_mensal a
            JOIN tb_colaborador c ON c.id_colaborador = a.id_tecnico 
                 AND (
                     c.status_colaborador IN ('Ativo', 'Emprestado', 'Férias')
                     OR a.total_chamados > 0
                     OR EXISTS (
                         SELECT 1 FROM public.tb_validacao_supervisao vs
                         WHERE vs.id_tecnico = c.id_colaborador AND vs.mes_ano = a.mes_ano
                     )
                 )
                 AND NOT EXISTS (
                     SELECT 1 FROM tb_supervisor s 
                     WHERE UPPER(TRIM(s.matricula)) = UPPER(TRIM(c.matricula))
                 )
                 AND (c.role IS NULL OR c.role NOT IN ('SUPERVISOR', 'ADMINISTRADOR', 'ADMIN', 'MODERADOR', 'GERENTE', 'ROLE_SUPERVISOR', 'ROLE_ADMIN', 'ROLE_MODERADOR', 'ROLE_GERENTE'))
                 AND (c.cargo IS NULL OR (
                     UPPER(c.cargo) NOT LIKE '%%SUPERVISOR%%' 
                     AND UPPER(c.cargo) NOT LIKE '%%COORDENADOR%%' 
                     AND UPPER(c.cargo) NOT LIKE '%%GERENTE%%' 
                     AND UPPER(c.cargo) NOT LIKE '%%LIDER%%'
                 ))
                 AND UPPER(c.matricula) NOT IN ('ADMIN', 'JOSE.EDUARDO', 'LEONARDO.SUP', 'SANTANNA-SUP', '72916', '72916-SUP', '72916-TEC')
            LEFT JOIN tb_colaborador g ON g.id_colaborador = c.id_gestor
            LEFT JOIN tb_colaborador ge ON ge.id_colaborador = c.id_gestor_emprestimo
            LEFT JOIN tb_supervisor s_dir ON UPPER(TRIM(s_dir.matricula)) = UPPER(TRIM(g.matricula))
            LEFT JOIN tb_supervisor s_emp ON UPPER(TRIM(s_emp.matricula)) = UPPER(TRIM(ge.matricula))
            LEFT JOIN tb_base_atp b ON b.ct_codigo = COALESCE(NULLIF(TRIM(c.ct_codigo_emprestimo), ''), c.ct_codigo_base)
            WHERE a.mes_ano = %s
            ORDER BY a.pontuacao_total DESC;
        """, (data_ref,))
        rows = cur.fetchall()

        if not rows:
            raise HTTPException(status_code=404, detail="Nenhum dado de apuração encontrado para o período informado.")

        lookup_cidade = carregar_lookup_bases()
        validacoes_map, ferias_map = carregar_mapas_validacao_e_ferias(cur, data_ref)

        # 3. Processamento e Normalização dos Dados
        todos_tecnicos = []
        posicao = 1
        for r in rows:
            tid_r = int(r["id_tecnico"])
            sem_chamados = not r.get("total_chamados") or r["total_chamados"] == 0
            macro_regiao = resolver_macro_regiao(r.get("base_regiao"), r.get("base_uf"), r.get("colab_regiao"))
            
            ct_oficial = r.get("ct_codigo_emprestimo") or r.get("ct_codigo_base")
            if r.get("base_cidade") and r.get("base_uf"):
                base_label = f"{r.get('base_cidade')} - {r.get('base_uf')}".title()
            elif ct_oficial and ct_oficial in lookup_cidade:
                base_label = lookup_cidade[ct_oficial]
            elif r.get("nome_atp"):
                base_label = r.get("nome_atp")
            else:
                base_label = "Base Operacional"
            gestor_label = r.get("nome_gestor") or "Supervisão Geral"
            
            total_pts = 0.0 if sem_chamados else val_to_double(r.get("pontuacao_total"))
            elegivel_base = False if sem_chamados else bool(r.get("status_elegibilidade"))
            motivo_base = "Sem chamados atendidos no período" if sem_chamados else r.get("motivo_inelegibilidade")

            f_win = ferias_map.get(tid_r)
            if not f_win and r.get("data_inicio_ferias") and r.get("data_fim_ferias"):
                f_win = (r["data_inicio_ferias"], r["data_fim_ferias"])

            res_val = resolver_validacao_supervisao_premio(
                data_ref=data_ref,
                pontos_total=total_pts,
                total_chamados=int(r.get("total_chamados") or 0),
                status_elegibilidade_base=elegivel_base,
                motivo_base=motivo_base,
                status_colaborador=r.get("status_colaborador"),
                ativo=bool(r.get("ativo", True)),
                tipo_contrato=r.get("tipo_contrato"),
                data_demissao=r.get("data_demissao"),
                ferias_win=f_win,
                validacao_salva=validacoes_map.get(tid_r),
                apuracao_row=r,
            )
            atingiu_nota = (not sem_chamados) and (total_pts >= 70.0)

            item = {
                "posicao": posicao,
                "idTecnico": r["id_tecnico"],
                "matricula": r.get("matricula") or "-",
                "tecnico": r.get("nome_completo") or "Técnico",
                "idGestor": r.get("id_gestor"),
                "idSupervisor": r.get("id_supervisor_gestor"),
                "supervisor": gestor_label,
                "regiao": macro_regiao,
                "base": base_label,
                "ctCodigoBase": ct_oficial,
                "ctBases": r.get("ct_bases") or [],
                "slaPct": 0.0 if sem_chamados else val_to_pct(r.get("atingimento_sla")),
                "slaPts": 0.0 if sem_chamados else val_to_double(r.get("pontos_sla")),
                "reincEqPct": 0.0 if sem_chamados else val_to_pct(r.get("atingimento_reincidencia_equipe")),
                "reincEqPts": 0.0 if sem_chamados else val_to_double(r.get("pontos_reincidencia_equipe")),
                "reincIndPct": 0.0 if sem_chamados else val_to_pct(r.get("atingimento_reincidencia")),
                "reincIndPts": 0.0 if sem_chamados else val_to_double(r.get("pontos_reincidencia")),
                "perdasPct": 0.0 if sem_chamados else val_to_pct(r.get("atingimento_perdidos")),
                "perdasPts": 0.0 if sem_chamados else val_to_double(r.get("pontos_perdidos")),
                "pecasPct": 0.0 if sem_chamados else val_to_pct(r.get("atingimento_pecas")),
                "pecasPts": 0.0 if sem_chamados else val_to_double(r.get("pontos_pecas")),
                "chamados": r.get("total_chamados") or 0,
                "pontosTotal": total_pts,
                "elegivel": res_val["elegivelFinanceiro"],
                "atingiuNotaCorte": atingiu_nota,
                "status": "ELEGÍVEL" if res_val["elegivelFinanceiro"] else "INELEGÍVEL",
                "premio": res_val["premio"],
                "faixaPremio": res_val["faixaPremio"],
                "validacaoSupervisao": res_val["validacaoLabel"],
                "justificativaPremio": res_val["justificativaPremio"],
                "motivo": res_val["motivoFinal"] if not res_val["elegivelFinanceiro"] else "Atingiu todos os requisitos da campanha"
            }
            todos_tecnicos.append(item)
            posicao += 1

        # 4. Aplicação dos Filtros Parametrizados (Regra: se nenhum selecionado, extrai tudo)
        recorte = todos_tecnicos

        label_gestao = "Todos os Supervisores"
        if supervisor_id and supervisor_id > 0:
            recorte = [
                t for t in recorte
                if t.get("idSupervisor") == supervisor_id or t.get("idGestor") == supervisor_id
            ]
            supervisor_obj = next(
                (t["supervisor"] for t in todos_tecnicos if t.get("idSupervisor") == supervisor_id or t.get("idGestor") == supervisor_id),
                None
            )
            if supervisor_obj:
                label_gestao = supervisor_obj

        label_regiao = "Todas as Regiões"
        if regiao_val and regiao_val.strip() and regiao_val.strip().upper() not in ("TODAS", "TODOS", "ALL"):
            r_upper = regiao_val.strip().upper()
            recorte = [t for t in recorte if t["regiao"].upper() == r_upper or r_upper in t["regiao"].upper()]
            label_regiao = regiao_val.strip()

        label_base = "Todas as Bases"
        if base_atp_val and base_atp_val.strip() and base_atp_val.strip().upper() not in ("TODAS", "TODOS", "ALL"):
            b_norm = base_atp_val.strip().upper()
            recorte = [
                t for t in recorte 
                if (t["ctCodigoBase"] and str(t["ctCodigoBase"]).upper() == b_norm)
                or (b_norm in [str(c).upper() for c in t["ctBases"]])
                or (b_norm in t["base"].upper())
            ]
            label_base = base_atp_val.strip()

        label_elegibilidade = "Todos os Técnicos"
        if apenas_elegiveis_val or (elegibilidade_val and elegibilidade_val.strip().upper() in ("ELEGIVEIS", "ELEGIVEL", "APENAS_ELEGIVEIS")):
            recorte = [t for t in recorte if t["elegivel"]]
            label_elegibilidade = "Apenas Técnicos Elegíveis"
        elif elegibilidade_val and elegibilidade_val.strip().upper() in ("INELEGIVEIS", "INELEGIVEL", "APENAS_INELEGIVEIS"):
            recorte = [t for t in recorte if not t["elegivel"]]
            label_elegibilidade = "Apenas Técnicos Inelegíveis"

        # Lista de elegíveis/avaliados por faixa >= 70 pts do recorte para a Aba 'Elegíveis & Premiação'
        # (inclui casos auditados como Temporário/Desligado/Advertência/Férias para transparência com o Financeiro)
        elegiveis_recorte = [t for t in recorte if t.get("atingiuNotaCorte") or t["elegivel"]]

        periodo_label = formatar_label_mes(data_ref)
        data_emissao_str = agora_brasilia().strftime("%d/%m/%Y às %H:%M")

        # 5. Construção da Planilha Excel com capa 'Resumo' e abas individuais por coordenador
        try:
            stream = gerar_workbook_ranking_xlsx(
                recorte=recorte,
                elegiveis_recorte=elegiveis_recorte,
                periodo_label=periodo_label,
                data_emissao_str=data_emissao_str,
                label_gestao=label_gestao,
                label_regiao=label_regiao,
                label_base=label_base,
                label_elegibilidade=label_elegibilidade,
            )
        except ImportError:
            raise HTTPException(
                status_code=500,
                detail="A biblioteca openpyxl não está instalada no servidor para gerar planilhas Excel."
            )

        # Formata nome do arquivo amigável
        slug_recorte = "Geral"
        if label_gestao != "Todos os Supervisores":
            slug_recorte = f"Sup_{re.sub(r'[^a-zA-Z0-9]', '', label_gestao[:15])}"
        elif label_regiao != "Todas as Regiões":
            slug_recorte = f"Regiao_{label_regiao}"
        elif label_base != "Todas as Bases":
            slug_recorte = f"Base_{re.sub(r'[^a-zA-Z0-9]', '', label_base[:15])}"

        mes_slug = data_ref.strftime("%Y_%m") if data_ref else "2026_10"
        filename = f"Resultado_Campanha_BrilhaMais_{slug_recorte}_{mes_slug}.xlsx"

        return StreamingResponse(
            stream,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'}
        )


class ValidacaoSupervisaoItemRequest(BaseModel):
    idTecnico: int
    parecer: str
    pagavel: Optional[bool] = None
    feriasInicio: Optional[str] = None
    feriasFim: Optional[str] = None
    observacao: Optional[str] = None


class ValidacaoSupervisaoBatchRequest(BaseModel):
    campanhaId: Optional[int] = None
    mesAno: Optional[str] = None
    itens: List[ValidacaoSupervisaoItemRequest]


def _resolver_data_ref_ranking(cur, campanhaId: Optional[int], mesAno: Optional[str]) -> Tuple[Optional[int], date]:
    campanha_id = safe_int(campanhaId)
    campanha = None
    if campanha_id:
        cur.execute("SELECT * FROM tb_campanha WHERE id_campanha = %s;", (campanha_id,))
        campanha = cur.fetchone()
    else:
        cur.execute("SELECT * FROM tb_campanha WHERE ativa = true ORDER BY id_campanha DESC LIMIT 1;")
        campanha = cur.fetchone()

    data_ref: Optional[date] = None
    if mesAno and not campanha_id:
        try:
            data_ref = date.fromisoformat(mesAno.strip()[:10])
        except Exception:
            data_ref = None

    if not data_ref:
        if campanha and campanha.get("data_fim"):
            cur.execute(
                """
                SELECT MAX(mes_ano) AS max_mes
                FROM tb_apuracao_mensal
                WHERE mes_ano BETWEEN %s AND %s AND total_chamados > 0;
                """,
                (campanha["data_inicio"], campanha["data_fim"]),
            )
            row = cur.fetchone()
            if row and row.get("max_mes"):
                data_ref = row["max_mes"]

        if not data_ref and mesAno:
            try:
                data_ref = date.fromisoformat(mesAno.strip()[:10])
            except Exception:
                data_ref = None

        if not data_ref:
            cur.execute("SELECT MAX(mes_ano) AS max_mes FROM tb_apuracao_mensal WHERE total_chamados > 0;")
            row = cur.fetchone()
            data_ref = row["max_mes"] if row and row.get("max_mes") else date.today().replace(day=1)

    return (campanha["id_campanha"] if campanha else campanha_id), data_ref


def _tecnico_no_escopo_supervisor(
    row: Dict[str, Any],
    sup_id: Optional[int],
    ct_codigos_sup: List[str],
) -> bool:
    if not sup_id:
        return False
    if row.get("id_supervisor_gestor") == sup_id or row.get("id_supervisor_dir") == sup_id or row.get("id_supervisor_base") == sup_id:
        return True
    ct_of = str(row.get("ct_codigo_emprestimo") or row.get("ct_codigo_base") or "").strip().upper()
    if ct_of and ct_of in {str(c).strip().upper() for c in (ct_codigos_sup or [])}:
        return True
    return False


@router.get("/dashboard/ranking/validacao")
def get_validacao_supervisao_ranking(
    campanhaId: Optional[int] = Query(None),
    mesAno: Optional[str] = Query(None),
    supervisorId: Optional[int] = Query(None),
    regiao: Optional[str] = Query(None),
    baseAtp: Optional[str] = Query(None),
    apenasAcimaCorte: bool = Query(False),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Lista os técnicos da apuração mensal com parecer da supervisão e cálculo proporcional CLT."""
    with get_db_cursor() as cur:
        ctx = obter_contexto_supervisor_detalhado(cur, current_user)
        is_sup = bool(ctx.get("isSupervisor"))
        is_mod = bool(ctx.get("isModerador") or ctx.get("isGerente") or ctx.get("isCoordenador"))
        if not is_sup and not is_mod:
            raise HTTPException(
                status_code=403,
                detail="Apenas Supervisores ou Moderadores podem acessar a validação da campanha.",
            )

        effective_sup_id = ctx.get("idSupervisor") if (is_sup and not is_mod) else safe_int(supervisorId)
        ct_codigos_sup = list(ctx.get("ctCodigos") or []) if (is_sup and not is_mod) else []

        resolved_camp_id, data_ref = _resolver_data_ref_ranking(cur, campanhaId, mesAno)
        _, dias_mes = calendar.monthrange(data_ref.year, data_ref.month)

        cur.execute(
            """
            SELECT a.*,
                   c.id_colaborador AS id_tecnico, c.nome_completo, c.matricula, c.cargo, c.role,
                   c.ct_codigo_base, c.ct_codigo_emprestimo, c.regiao AS colab_regiao,
                   c.status_colaborador, c.ativo, COALESCE(c.tipo_contrato, 'proprio') AS tipo_contrato,
                   c.data_demissao, c.data_inicio_ferias, c.data_fim_ferias,
                   COALESCE(ge.id_colaborador, g.id_colaborador) AS id_gestor,
                   COALESCE(ge.nome_completo, g.nome_completo) AS nome_gestor,
                   s_dir.id_supervisor AS id_supervisor_dir,
                   COALESCE(s_emp.id_supervisor, s_dir.id_supervisor) AS id_supervisor_gestor,
                   b.id_supervisor AS id_supervisor_base,
                   b.nome_atp, b.cidade AS base_cidade, b.uf AS base_uf, b.regiao AS base_regiao
            FROM tb_apuracao_mensal a
            JOIN tb_colaborador c ON c.id_colaborador = a.id_tecnico
                 AND (
                     c.status_colaborador IN ('Ativo', 'Emprestado', 'Férias')
                     OR a.total_chamados > 0
                     OR EXISTS (
                         SELECT 1 FROM public.tb_validacao_supervisao vs
                         WHERE vs.id_tecnico = c.id_colaborador AND vs.mes_ano = a.mes_ano
                     )
                 )
                 AND NOT EXISTS (
                     SELECT 1 FROM tb_supervisor s
                     WHERE UPPER(TRIM(s.matricula)) = UPPER(TRIM(c.matricula))
                 )
                 AND (c.role IS NULL OR c.role NOT IN ('SUPERVISOR', 'ADMINISTRADOR', 'ADMIN', 'MODERADOR', 'GERENTE', 'ROLE_SUPERVISOR', 'ROLE_ADMIN', 'ROLE_MODERADOR', 'ROLE_GERENTE'))
                 AND (c.cargo IS NULL OR (
                     UPPER(c.cargo) NOT LIKE '%%SUPERVISOR%%'
                     AND UPPER(c.cargo) NOT LIKE '%%COORDENADOR%%'
                     AND UPPER(c.cargo) NOT LIKE '%%GERENTE%%'
                     AND UPPER(c.cargo) NOT LIKE '%%LIDER%%'
                 ))
                 AND UPPER(c.matricula) NOT IN ('ADMIN', 'JOSE.EDUARDO', 'LEONARDO.SUP', 'SANTANNA-SUP', '72916', '72916-SUP', '72916-TEC')
            LEFT JOIN tb_colaborador g ON g.id_colaborador = c.id_gestor
            LEFT JOIN tb_colaborador ge ON ge.id_colaborador = c.id_gestor_emprestimo
            LEFT JOIN tb_supervisor s_dir ON UPPER(TRIM(s_dir.matricula)) = UPPER(TRIM(g.matricula))
            LEFT JOIN tb_supervisor s_emp ON UPPER(TRIM(s_emp.matricula)) = UPPER(TRIM(ge.matricula))
            LEFT JOIN tb_base_atp b ON b.ct_codigo = COALESCE(NULLIF(TRIM(c.ct_codigo_emprestimo), ''), c.ct_codigo_base)
            WHERE a.mes_ano = %s
            ORDER BY a.pontuacao_total DESC, c.nome_completo ASC;
            """,
            (data_ref,),
        )
        rows = cur.fetchall()

        validacoes_map, ferias_map = carregar_mapas_validacao_e_ferias(cur, data_ref)
        lookup_cidade = carregar_lookup_bases()

        reg_up = regiao.strip().upper() if (regiao and regiao.strip().upper() not in ("TODAS", "TODOS", "ALL")) else None
        base_up = baseAtp.strip().upper() if (baseAtp and baseAtp.strip().upper() not in ("TODAS", "TODOS", "ALL")) else None

        itens = []
        for idx, r in enumerate(rows, start=1):
            if is_sup and not is_mod:
                if not _tecnico_no_escopo_supervisor(r, effective_sup_id, ct_codigos_sup):
                    continue
            elif effective_sup_id and effective_sup_id > 0:
                if not _tecnico_no_escopo_supervisor(r, effective_sup_id, []):
                    continue

            ct_oficial = r.get("ct_codigo_emprestimo") or r.get("ct_codigo_base")
            if r.get("base_cidade") and r.get("base_uf"):
                base_label = f"{r.get('base_cidade')} - {r.get('base_uf')}".title()
            elif ct_oficial and ct_oficial in lookup_cidade:
                base_label = lookup_cidade[ct_oficial]
            elif r.get("nome_atp"):
                base_label = r.get("nome_atp")
            else:
                base_label = "Base Operacional"

            macro_regiao = (r.get("base_regiao") or r.get("colab_regiao") or "").strip().upper()
            if not macro_regiao and r.get("base_uf"):
                uf = str(r.get("base_uf")).strip().upper()
                if uf in ("PR", "SC", "RS"):
                    macro_regiao = "SUL"
                elif uf in ("SP", "RJ", "MG", "ES"):
                    macro_regiao = "SUDESTE"
                elif uf in ("DF", "GO", "MT", "MS"):
                    macro_regiao = "CENTRO-OESTE"
                elif uf in ("BA", "PE", "CE", "RN", "PB", "AL", "SE", "PI", "MA"):
                    macro_regiao = "NORDESTE"
                elif uf in ("AM", "PA", "TO", "RO", "AC", "RR", "AP"):
                    macro_regiao = "NORTE"

            if reg_up and macro_regiao != reg_up and reg_up not in macro_regiao:
                continue
            if base_up and not (
                (ct_oficial and str(ct_oficial).strip().upper() == base_up)
                or (base_up in base_label.upper())
            ):
                continue

            tid_r = int(r["id_tecnico"])
            sem_chamados = not r.get("total_chamados") or r["total_chamados"] == 0
            total_pts = 0.0 if sem_chamados else val_to_double(r.get("pontuacao_total"))
            atingiu_nota = (not sem_chamados) and (total_pts >= 70.0)
            if apenasAcimaCorte and not atingiu_nota:
                continue

            f_win = ferias_map.get(tid_r)
            if not f_win and r.get("data_inicio_ferias") and r.get("data_fim_ferias"):
                f_win = (r["data_inicio_ferias"], r["data_fim_ferias"])

            res_val = resolver_validacao_supervisao_premio(
                data_ref=data_ref,
                pontos_total=total_pts,
                total_chamados=int(r.get("total_chamados") or 0),
                status_elegibilidade_base=False if sem_chamados else bool(r.get("status_elegibilidade")),
                motivo_base="Sem chamados atendidos no período" if sem_chamados else r.get("motivo_inelegibilidade"),
                status_colaborador=r.get("status_colaborador"),
                ativo=bool(r.get("ativo", True)),
                tipo_contrato=r.get("tipo_contrato"),
                data_demissao=r.get("data_demissao"),
                ferias_win=f_win,
                validacao_salva=validacoes_map.get(tid_r),
                apuracao_row=r,
            )

            itens.append({
                "posicao": idx,
                "idTecnico": tid_r,
                "matricula": r.get("matricula") or "-",
                "tecnico": r.get("nome_completo") or "Técnico",
                "supervisor": r.get("nome_gestor") or "Supervisão Geral",
                "idSupervisor": r.get("id_supervisor_gestor"),
                "idGestor": r.get("id_gestor"),
                "regiao": macro_regiao or "NACIONAL",
                "base": base_label,
                "ctCodigoBase": ct_oficial,
                "statusColaborador": r.get("status_colaborador") or "Ativo",
                "tipoContrato": r.get("tipo_contrato") or "proprio",
                "chamados": int(r.get("total_chamados") or 0),
                "pontosTotal": total_pts,
                "atingiuNotaCorte": atingiu_nota,
                "elegivel": res_val["elegivelFinanceiro"],
                "faixaPremio": res_val["faixaPremio"],
                "premioIntegral": res_val["premioIntegral"],
                "premio": res_val["premio"],
                "fatorProporcional": res_val["fatorProporcional"],
                "validacaoParecer": res_val["validacaoParecer"],
                "validacaoLabel": res_val["validacaoLabel"],
                "validacaoManual": res_val["validacaoManual"],
                "pagavel": res_val["pagavel"],
                "feriasInicio": res_val["feriasInicio"],
                "feriasFim": res_val["feriasFim"],
                "diasTrabalhados": res_val["diasTrabalhados"],
                "diasTotaisCiclo": res_val["diasTotaisCiclo"],
                "justificativaPremio": res_val["justificativaPremio"],
                "observacaoValidacao": res_val["observacaoValidacao"],
                "validadoPorNome": res_val["validadoPorNome"],
            })

        return {
            "campanhaId": resolved_camp_id,
            "mesAno": data_ref.isoformat(),
            "periodoLabel": formatar_label_mes(data_ref),
            "diasTotaisCiclo": dias_mes,
            "escopoGlobal": bool(is_mod),
            "idSupervisor": effective_sup_id,
            "pareceresDisponiveis": [
                {"value": k, "label": v} for k, v in PARECER_VALIDACAO_LABELS.items()
            ],
            "itens": itens,
        }


@router.put("/dashboard/ranking/validacao")
def salvar_validacao_supervisao_ranking(
    body: ValidacaoSupervisaoBatchRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Salva decisões de Validação da Supervisão (OK, Temporário, Desligado, Advertência ou Férias Proporcionais)."""
    if not body.itens:
        raise HTTPException(status_code=400, detail="Nenhum item enviado para validação.")

    with get_db_cursor(commit=True) as cur:
        ctx = obter_contexto_supervisor_detalhado(cur, current_user)
        is_sup = bool(ctx.get("isSupervisor"))
        is_mod = bool(ctx.get("isModerador") or ctx.get("isGerente") or ctx.get("isCoordenador"))
        if not is_sup and not is_mod:
            raise HTTPException(
                status_code=403,
                detail="Apenas Supervisores ou Moderadores podem validar resultados da campanha.",
            )

        effective_sup_id = ctx.get("idSupervisor") if (is_sup and not is_mod) else None
        ct_codigos_sup = list(ctx.get("ctCodigos") or []) if (is_sup and not is_mod) else []

        _, data_ref = _resolver_data_ref_ranking(cur, body.campanhaId, body.mesAno)
        actor_mat = str(current_user.get("matricula") or "").strip() or None
        actor_nome = str(current_user.get("nomeCompleto") or current_user.get("nome") or actor_mat or "Gestor").strip()

        resultados = []
        for item in body.itens:
            parecer_up = (item.parecer or "").strip().upper()
            if parecer_up not in PARECER_VALIDACAO_LABELS:
                raise HTTPException(status_code=400, detail=f"Parecer inválido: {item.parecer}")

            cur.execute(
                """
                SELECT c.id_colaborador AS id_tecnico, c.matricula, c.nome_completo,
                       c.ct_codigo_base, c.ct_codigo_emprestimo, c.status_colaborador, c.ativo,
                       COALESCE(c.tipo_contrato, 'proprio') AS tipo_contrato, c.data_demissao,
                       c.data_inicio_ferias, c.data_fim_ferias,
                       s_dir.id_supervisor AS id_supervisor_dir,
                       COALESCE(s_emp.id_supervisor, s_dir.id_supervisor) AS id_supervisor_gestor,
                       b.id_supervisor AS id_supervisor_base,
                       a.id_apuracao, a.pontuacao_total, a.total_chamados, a.status_elegibilidade, a.motivo_inelegibilidade
                FROM tb_colaborador c
                LEFT JOIN tb_colaborador g ON g.id_colaborador = c.id_gestor
                LEFT JOIN tb_colaborador ge ON ge.id_colaborador = c.id_gestor_emprestimo
                LEFT JOIN tb_supervisor s_dir ON UPPER(TRIM(s_dir.matricula)) = UPPER(TRIM(g.matricula))
                LEFT JOIN tb_supervisor s_emp ON UPPER(TRIM(s_emp.matricula)) = UPPER(TRIM(ge.matricula))
                LEFT JOIN tb_base_atp b ON b.ct_codigo = COALESCE(NULLIF(TRIM(c.ct_codigo_emprestimo), ''), c.ct_codigo_base)
                LEFT JOIN tb_apuracao_mensal a ON a.id_tecnico = c.id_colaborador AND a.mes_ano = %s
                WHERE c.id_colaborador = %s
                LIMIT 1;
                """,
                (data_ref, item.idTecnico),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail=f"Técnico {item.idTecnico} não encontrado.")

            if is_sup and not is_mod:
                if not _tecnico_no_escopo_supervisor(row, effective_sup_id, ct_codigos_sup):
                    raise HTTPException(
                        status_code=403,
                        detail=f"Sem permissão para validar o técnico {row.get('nome_completo') or item.idTecnico} fora da sua equipe.",
                    )

            f_ini: Optional[date] = None
            f_fim: Optional[date] = None
            if item.feriasInicio and item.feriasInicio.strip():
                try:
                    f_ini = date.fromisoformat(item.feriasInicio.strip()[:10])
                except ValueError:
                    raise HTTPException(status_code=400, detail=f"Data início de férias inválida: {item.feriasInicio}")
            if item.feriasFim and item.feriasFim.strip():
                try:
                    f_fim = date.fromisoformat(item.feriasFim.strip()[:10])
                except ValueError:
                    raise HTTPException(status_code=400, detail=f"Data fim de férias inválida: {item.feriasFim}")

            if parecer_up == "FERIAS_PROPORCIONAL":
                if (not f_ini or not f_fim) and row.get("data_inicio_ferias") and row.get("data_fim_ferias"):
                    f_ini = f_ini or row["data_inicio_ferias"]
                    f_fim = f_fim or row["data_fim_ferias"]
                if not f_ini or not f_fim:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Informe data início e data fim das férias para {row.get('nome_completo') or item.idTecnico}.",
                    )
                if f_ini > f_fim:
                    raise HTTPException(status_code=400, detail="Data início das férias não pode ser maior que data fim.")

                cur.execute(
                    """
                    UPDATE public.tb_colaborador_ferias
                    SET ativo = FALSE, updated_at = NOW()
                    WHERE id_colaborador = %s AND ativo = TRUE AND data_inicio <= %s AND data_fim >= %s;
                    """,
                    (item.idTecnico, f_fim, f_ini),
                )
                cur.execute(
                    """
                    INSERT INTO public.tb_colaborador_ferias (id_colaborador, data_inicio, data_fim, observacao, criado_por, ativo)
                    VALUES (%s, %s, %s, %s, %s, TRUE);
                    """,
                    (item.idTecnico, f_ini, f_fim, item.observacao or "Validação da Supervisão", actor_mat),
                )
                cur.execute(
                    """
                    UPDATE public.tb_colaborador
                    SET data_inicio_ferias = %s, data_fim_ferias = %s
                    WHERE id_colaborador = %s;
                    """,
                    (f_ini, f_fim, item.idTecnico),
                )

            total_ch = int(row.get("total_chamados") or 0)
            total_pts = 0.0 if total_ch == 0 else val_to_double(row.get("pontuacao_total"))
            atingiu_nota = (total_ch > 0) and (total_pts >= 70.0)
            pagavel_val = (
                bool(item.pagavel)
                if item.pagavel is not None
                else (parecer_up in ("OK_DE_ACORDO", "FERIAS_PROPORCIONAL") and atingiu_nota)
            )

            synthetic_saved = {
                "parecer": parecer_up,
                "pagavel": pagavel_val,
                "ferias_inicio": f_ini,
                "ferias_fim": f_fim,
                "observacao": item.observacao,
                "validado_por_nome": actor_nome,
            }
            res_val = resolver_validacao_supervisao_premio(
                data_ref=data_ref,
                pontos_total=total_pts,
                total_chamados=total_ch,
                status_elegibilidade_base=False if total_ch == 0 else bool(row.get("status_elegibilidade")),
                motivo_base="Sem chamados atendidos no período" if total_ch == 0 else row.get("motivo_inelegibilidade"),
                status_colaborador=row.get("status_colaborador"),
                ativo=bool(row.get("ativo", True)),
                tipo_contrato=row.get("tipo_contrato"),
                data_demissao=row.get("data_demissao"),
                ferias_win=(f_ini, f_fim) if (f_ini and f_fim) else None,
                validacao_salva=synthetic_saved,
                apuracao_row=None,
            )

            cur.execute(
                """
                INSERT INTO public.tb_validacao_supervisao (
                    mes_ano, id_tecnico, parecer, pagavel,
                    ferias_inicio, ferias_fim, dias_trabalhados, dias_totais_ciclo,
                    fator_proporcional, justificativa, observacao,
                    validado_por_matricula, validado_por_nome, updated_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
                ON CONFLICT (mes_ano, id_tecnico) DO UPDATE SET
                    parecer = EXCLUDED.parecer,
                    pagavel = EXCLUDED.pagavel,
                    ferias_inicio = EXCLUDED.ferias_inicio,
                    ferias_fim = EXCLUDED.ferias_fim,
                    dias_trabalhados = EXCLUDED.dias_trabalhados,
                    dias_totais_ciclo = EXCLUDED.dias_totais_ciclo,
                    fator_proporcional = EXCLUDED.fator_proporcional,
                    justificativa = EXCLUDED.justificativa,
                    observacao = EXCLUDED.observacao,
                    validado_por_matricula = EXCLUDED.validado_por_matricula,
                    validado_por_nome = EXCLUDED.validado_por_nome,
                    updated_at = NOW();
                """,
                (
                    data_ref,
                    item.idTecnico,
                    parecer_up,
                    pagavel_val,
                    f_ini if parecer_up == "FERIAS_PROPORCIONAL" else None,
                    f_fim if parecer_up == "FERIAS_PROPORCIONAL" else None,
                    res_val["diasTrabalhados"],
                    res_val["diasTotaisCiclo"],
                    res_val["fatorProporcional"],
                    res_val["justificativaPremio"],
                    item.observacao,
                    actor_mat,
                    actor_nome,
                ),
            )

            if row.get("id_apuracao"):
                _, last_day_ref = calendar.monthrange(data_ref.year, data_ref.month)
                mes_ini_ref = date(data_ref.year, data_ref.month, 1)
                mes_fim_ref = date(data_ref.year, data_ref.month, last_day_ref)
                cur.execute(
                    """
                    UPDATE public.tb_apuracao_mensal
                    SET premio_integral = %s,
                        premio_calculado = %s,
                        fator_proporcional = %s,
                        justificativa_premio = %s
                    WHERE id_tecnico = %s
                      AND mes_ano BETWEEN %s AND %s;
                    """,
                    (
                        res_val["premioIntegral"],
                        res_val["premio"],
                        res_val["fatorProporcional"],
                        res_val["justificativaPremio"],
                        item.idTecnico,
                        mes_ini_ref,
                        mes_fim_ref,
                    ),
                )

            resultados.append({
                "idTecnico": item.idTecnico,
                "parecer": parecer_up,
                "validacaoLabel": res_val["validacaoLabel"],
                "pagavel": pagavel_val,
                "premio": res_val["premio"],
                "fatorProporcional": res_val["fatorProporcional"],
                "justificativaPremio": res_val["justificativaPremio"],
            })

        return {
            "mesAno": data_ref.isoformat(),
            "atualizados": len(resultados),
            "itens": resultados,
        }

@router.get("/dashboard/tecnico/{id_tecnico}/pecas")
def get_tecnico_pecas(
    id_tecnico: int,
    mesAno: Optional[str] = Query(None),
    dataInicio: Optional[str] = Query(None),
    dataFim: Optional[str] = Query(None),
    campanhaId: Optional[int] = Query(None),
    equipe: Optional[str] = Query(None),
    idSupervisor: Optional[int] = Query(None),
    segmento: Optional[str] = Query(None)
):
    with get_db_cursor() as cur:
        d_ini, d_fim = resolver_intervalo_datas(cur, mesAno=mesAno, dataInicio=dataInicio, dataFim=dataFim, campanhaId=campanhaId)
        nome_tecnico = None
        nomes_exatos_tec: List[str] = []
        if id_tecnico > 0:
            nome_tecnico, nomes_exatos_tec = resolver_nomes_exatos_tecnico(cur, id_tecnico)
        equipe_val = resolver_codigo_atp(cur, equipe)
        equipe_cts = resolver_cts_equipe(cur, equipe_val) if equipe_val else []
        sup_id = safe_int(idSupervisor)
        sup_cts = resolver_cts_supervisor(cur, sup_id) if (sup_id and not equipe_cts and not nome_tecnico) else []

        sql = f"""
            SELECT 
                p.chamado,
                p.ft,
                p.equipamento AS tipo_equipamento,
                p.acao,
                p.codigo_solicitado_desc AS cod_solic_desc,
                p.codigo_aplicado_desc AS cod_aplic_desc,
                p.subgrupo,
                p.grupo_mercadoria,
                p.grupo_mercadoria_desc,
                p.tecnico_nome,
                CASE 
                    WHEN UPPER(COALESCE(p.segmento, '')) LIKE '%%GOV%%' 
                         OR p.projeto LIKE 'H3-%%' 
                         OR c.projeto LIKE 'H3-%%'
                         OR p.chamado::text LIKE '7001%%'
                         OR p.chamado::text LIKE '8001%%'
                         OR p.chamado::text LIKE '2149%%'
                         OR p.chamado::text LIKE '2150%%'
                         OR p.chamado::text LIKE '2132%%'
                         OR p.chamado::text LIKE '2146%%'
                         OR p.chamado::text LIKE '2147%%'
                         OR p.chamado::text LIKE '2140%%'
                         OR p.chamado::text LIKE '2141%%'
                         OR p.chamado::text LIKE '2144%%'
                         THEN 'Governo'
                    ELSE 'Corporativo'
                END AS projeto,
                COALESCE(p.atp, p.cliente_cidade, p.ct) AS assistencia_cidade,
                p.ocorrencia_chamado,
                p.texto_encerrado
            FROM tb_consumo_peca p
            LEFT JOIN tb_chamado c ON p.chamado = c.chamado::text
            LEFT JOIN chamados ch ON p.chamado = ch.chamado
            WHERE UPPER(COALESCE(p.tipo, '')) = 'ATENDIMENTO ON SITE'
              AND {SQL_EXCLUSAO_ENCDESC_NAO_GARANTIA}
              AND NOT (
                COALESCE(c.is_urna, false) = true
                OR UPPER(COALESCE(p.equipamento, '')) LIKE '%%URNA%%'
                OR UPPER(COALESCE(p.grupo_mercadoria_desc, '')) LIKE '%%URNA%%'
                OR UPPER(COALESCE(p.subgrupo, '')) LIKE '%%URNA%%'
                OR UPPER(COALESCE(p.codigo_aplicado_desc, '')) LIKE '%%UE20%%'
                OR UPPER(COALESCE(p.codigo_aplicado_desc, '')) LIKE '%%URNA%%'
                OR UPPER(COALESCE(p.codigo_solicitado_desc, '')) LIKE '%%UE20%%'
                OR UPPER(COALESCE(p.codigo_solicitado_desc, '')) LIKE '%%URNA%%'
                OR p.projeto IN ('H3-02956', 'H3-03509')
                OR COALESCE(c.projeto, p.projeto, '') LIKE '%%4328%%'
            )
            AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%%SEM NECESSIDADE%%'
            AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%%A009%%'
            AND {SQL_EXCLUSAO_ACAO_ORCAMENTO}
            AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%%A028%%'
            AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%%A027%%'
            AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%%RMDF%%'
            AND {sql_exclusao_a008_duplicada_pecas('tb_consumo_peca', 'p', 'codigo_aplicado_desc', 'codigo_solicitado_desc')}
            AND UPPER(COALESCE(p.equipamento, '')) IN ('NOTEBOOK', 'DESKTOP', 'MINIPRO', 'AIO')
            AND {sql_exclusao_pecas_estruturais('p.codigo_aplicado_desc', 'p.codigo_solicitado_desc')}
            AND {sql_exclusao_ssd_pep_3413('c.projeto, ch.projeto, p.projeto', 'p.codigo_aplicado_desc')}
            AND NOT (
                (COALESCE(c.projeto, p.projeto, '') LIKE '%%3229%%' OR COALESCE(c.projeto, p.projeto, '') LIKE '%%3665%%')
                AND (
                    p.grupo_mercadoria_desc IN ('LCD DE NOTEBOOK', 'PAINEL LCD')
                    OR (COALESCE(p.subgrupo, '') IN ('Tela / LCD', 'LCD') AND COALESCE(p.equipamento, '') NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA') AND COALESCE(p.codigo_aplicado_desc, '') NOT ILIKE 'CABO%%' AND COALESCE(p.codigo_aplicado_desc, '') NOT ILIKE 'ADES%%')
                    OR (COALESCE(p.codigo_aplicado_desc, '') ILIKE 'LCD %%' AND COALESCE(p.equipamento, '') NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA') AND COALESCE(p.codigo_aplicado_desc, '') NOT ILIKE 'CABO%%' AND COALESCE(p.codigo_aplicado_desc, '') NOT ILIKE 'ADES%%')
                    OR (COALESCE(p.codigo_aplicado_desc, '') ILIKE 'DISPLAY %%' AND COALESCE(p.equipamento, '') NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA'))
                )
            )
            AND (
                -- 1. Placa Mãe
                p.grupo_mercadoria_desc IN ('PLACA MAE', 'PLACAS DE NOTEBOOK', 'PLM B NTB C/ MEMORIA')
                OR (p.subgrupo IN ('Placa Mãe', 'PLM') AND p.equipamento NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA'))
                OR (p.codigo_aplicado_desc ILIKE 'PLM %%' AND p.equipamento NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA'))
                -- 2. SSD
                OR p.grupo_mercadoria_desc = 'SSD'
                OR p.subgrupo = 'SSD'
                OR (p.codigo_aplicado_desc ILIKE 'SSD %%' AND p.codigo_aplicado_desc NOT ILIKE 'SUPORTE%%')
                -- 3. HD
                OR p.grupo_mercadoria_desc = 'HARD DISK'
                OR (p.subgrupo IN ('HD', 'HDD') AND p.codigo_aplicado_desc NOT ILIKE '%%LCD%%' AND p.codigo_aplicado_desc NOT ILIKE '%%DISPLAY%%')
                OR p.codigo_aplicado_desc ILIKE 'HDD %%'
                -- 4. Tela LCD
                OR p.grupo_mercadoria_desc IN ('LCD DE NOTEBOOK', 'PAINEL LCD')
                OR (p.subgrupo IN ('Tela / LCD', 'LCD') AND p.equipamento NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA') AND p.codigo_aplicado_desc NOT ILIKE 'CABO%%' AND p.codigo_aplicado_desc NOT ILIKE 'ADES%%')
                OR (p.codigo_aplicado_desc ILIKE 'LCD %%' AND p.equipamento NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA') AND p.codigo_aplicado_desc NOT ILIKE 'CABO%%' AND p.codigo_aplicado_desc NOT ILIKE 'ADES%%')
                OR (p.codigo_aplicado_desc ILIKE 'DISPLAY %%' AND p.equipamento NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA'))
            )
        """
        params = []
        if id_tecnico > 0 and nomes_exatos_tec:
            sql += f" AND {sql_norm_nome_expr('p.tecnico_nome')} = ANY(%s)"
            params.append(nomes_exatos_tec)
        elif id_tecnico > 0:
            sql += " AND 1=0"
        elif equipe_cts:
            pred_pec, params_pec = construir_filtro_cts_chamado_multi_uf(
                equipe_cts,
                ct_expr="COALESCE(ch.assistencia_centro_trabalho, c.assistencia_centro_trabalho, p.ct)",
                uf_expr="COALESCE(NULLIF(TRIM(c.detentor_uf), ''), NULLIF(TRIM(ch.detentor_uf), ''))",
            )
            sql += f" AND {pred_pec}"
            params.extend(params_pec)
        elif sup_id:
            if sup_cts:
                pred_pec, params_pec = construir_filtro_cts_chamado_multi_uf(
                    sup_cts,
                    ct_expr="COALESCE(ch.assistencia_centro_trabalho, c.assistencia_centro_trabalho, p.ct)",
                    uf_expr="COALESCE(NULLIF(TRIM(c.detentor_uf), ''), NULLIF(TRIM(ch.detentor_uf), ''))",
                )
                sql += f" AND {pred_pec}"
                params.extend(params_pec)
            else:
                sql += " AND 1=0"

        if segmento == 'Gov':
            sql += " AND (UPPER(COALESCE(p.segmento, '')) LIKE '%%GOV%%' OR p.projeto LIKE 'H3-%%' OR c.projeto LIKE 'H3-%%')"
        elif segmento == 'Corp':
            sql += " AND NOT (UPPER(COALESCE(p.segmento, '')) LIKE '%%GOV%%' OR p.projeto LIKE 'H3-%%' OR c.projeto LIKE 'H3-%%')"

        sql += " AND p.ft >= %s AND p.ft <= %s"
        params.extend([d_ini, d_fim])

        sql += " ORDER BY p.ft DESC;"
        cur.execute(sql, tuple(params))
        rows = cur.fetchall()

        # Fallback de resiliência: se tb_consumo_peca estiver vazia, consulta a base real pecas (210k registros)
        if not rows:
            sql_fb = f"""
                SELECT 
                    p.chamado,
                    p.ft,
                    p.tipo_equipamento,
                    p.acao,
                    p.cod_solic_desc,
                    p.cod_aplic_desc,
                    p.grupo_mercadoria_desc AS subgrupo,
                    p.grupo_mercadoria,
                    p.grupo_mercadoria_desc,
                    p.tecnico_nome,
                    CASE 
                        WHEN UPPER(COALESCE(ch.gp_segmento, '')) LIKE '%%GOV%%' 
                             OR UPPER(COALESCE(ch.projeto, '')) LIKE 'H3-%%' 
                             OR UPPER(COALESCE(c.projeto, '')) LIKE 'H3-%%'
                             OR p.chamado LIKE '7001%%' 
                             OR p.chamado LIKE '8001%%' 
                             OR p.chamado LIKE '2149%%' 
                             OR p.chamado LIKE '2150%%' 
                             OR p.chamado LIKE '2132%%' 
                             OR p.chamado LIKE '2146%%' 
                             OR p.chamado LIKE '2147%%'
                             OR p.chamado LIKE '2140%%'
                             OR p.chamado LIKE '2141%%'
                             OR p.chamado LIKE '2144%%'
                             THEN 'Governo'
                        ELSE 'Corporativo'
                    END AS projeto,
                    COALESCE(ch.assistencia_razao_social, ch.assistencia_centro_trabalho, c.assistencia_nome, c.assistencia_centro_trabalho) AS assistencia_cidade,
                    COALESCE(ch.ocorrencia_chamado, c.classifica_chamado) AS ocorrencia_chamado,
                    COALESCE(ch.texto_encerrado, c.texto_encerrado) AS texto_encerrado
                FROM pecas p
                LEFT JOIN chamados ch ON p.chamado = ch.chamado
                LEFT JOIN tb_chamado c ON p.chamado = c.chamado::text
                WHERE (ch.chamado IS NOT NULL OR c.chamado IS NOT NULL)
                  AND UPPER(COALESCE(ch.tipo, CASE WHEN c.chamado IS NOT NULL THEN 'ATENDIMENTO ON SITE' ELSE '' END)) = 'ATENDIMENTO ON SITE'
                  AND {SQL_EXCLUSAO_ENCDESC_NAO_GARANTIA}
                  AND NOT (
                    COALESCE(c.is_urna, false) = true
                    OR UPPER(COALESCE(p.tipo_equipamento, '')) LIKE '%%URNA%%'
                    OR UPPER(COALESCE(p.grupo_mercadoria_desc, '')) LIKE '%%URNA%%'
                    OR UPPER(COALESCE(p.subgrupo, '')) LIKE '%%URNA%%'
                    OR UPPER(COALESCE(p.cod_aplic_desc, '')) LIKE '%%UE20%%'
                    OR UPPER(COALESCE(p.cod_aplic_desc, '')) LIKE '%%URNA%%'
                    OR UPPER(COALESCE(p.cod_solic_desc, '')) LIKE '%%UE20%%'
                    OR UPPER(COALESCE(p.cod_solic_desc, '')) LIKE '%%URNA%%'
                    OR COALESCE(c.projeto, ch.projeto, '') IN ('H3-02956', 'H3-03509')
                    OR COALESCE(c.projeto, ch.projeto, '') LIKE '%%4328%%'
                )
                AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%%SEM NECESSIDADE%%'
                AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%%A009%%'
                AND {SQL_EXCLUSAO_ACAO_ORCAMENTO}
                AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%%A028%%'
                AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%%A027%%'
                AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%%RMDF%%'
                AND {sql_exclusao_a008_duplicada_pecas('pecas', 'p', 'cod_aplic_desc', 'cod_solic_desc')}
                AND UPPER(COALESCE(p.tipo_equipamento, '')) IN ('NOTEBOOK', 'DESKTOP', 'MINIPRO', 'AIO')
                AND {sql_exclusao_pecas_estruturais('p.cod_aplic_desc', 'p.cod_solic_desc')}
                AND {sql_exclusao_ssd_pep_3413('c.projeto, ch.projeto', 'p.cod_aplic_desc')}
                AND NOT (
                    (COALESCE(c.projeto, ch.projeto, '') LIKE '%%3229%%' OR COALESCE(c.projeto, ch.projeto, '') LIKE '%%3665%%')
                    AND (
                        p.grupo_mercadoria_desc IN ('LCD DE NOTEBOOK', 'PAINEL LCD')
                        OR (COALESCE(p.subgrupo, '') IN ('Tela / LCD', 'LCD') AND COALESCE(p.tipo_equipamento, '') NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA') AND COALESCE(p.cod_aplic_desc, '') NOT ILIKE 'CABO%%' AND COALESCE(p.cod_aplic_desc, '') NOT ILIKE 'ADES%%')
                        OR (COALESCE(p.cod_aplic_desc, '') ILIKE 'LCD %%' AND COALESCE(p.tipo_equipamento, '') NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA') AND COALESCE(p.cod_aplic_desc, '') NOT ILIKE 'CABO%%' AND COALESCE(p.cod_aplic_desc, '') NOT ILIKE 'ADES%%')
                        OR (COALESCE(p.cod_aplic_desc, '') ILIKE 'DISPLAY %%' AND COALESCE(p.tipo_equipamento, '') NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA'))
                    )
                )
                AND (
                    -- 1. Placa Mãe
                    p.grupo_mercadoria_desc IN ('PLACA MAE', 'PLACAS DE NOTEBOOK', 'PLM B NTB C/ MEMORIA')
                    OR (p.subgrupo IN ('Placa Mãe', 'PLM') AND p.tipo_equipamento NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA'))
                    OR (p.cod_aplic_desc ILIKE 'PLM %%' AND p.tipo_equipamento NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA'))
                    -- 2. SSD
                    OR p.grupo_mercadoria_desc = 'SSD'
                    OR p.subgrupo = 'SSD'
                    OR (p.cod_aplic_desc ILIKE 'SSD %%' AND p.cod_aplic_desc NOT ILIKE 'SUPORTE%%')
                    -- 3. HD
                    OR p.grupo_mercadoria_desc = 'HARD DISK'
                    OR (p.subgrupo IN ('HD', 'HDD') AND p.cod_aplic_desc NOT ILIKE '%%LCD%%' AND p.cod_aplic_desc NOT ILIKE '%%DISPLAY%%')
                    OR p.cod_aplic_desc ILIKE 'HDD %%'
                    -- 4. Tela LCD
                    OR p.grupo_mercadoria_desc IN ('LCD DE NOTEBOOK', 'PAINEL LCD')
                    OR (p.subgrupo IN ('Tela / LCD', 'LCD') AND p.tipo_equipamento NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA') AND p.cod_aplic_desc NOT ILIKE 'CABO%%' AND p.cod_aplic_desc NOT ILIKE 'ADES%%')
                    OR (p.cod_aplic_desc ILIKE 'LCD %%' AND p.tipo_equipamento NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA') AND p.cod_aplic_desc NOT ILIKE 'CABO%%' AND p.cod_aplic_desc NOT ILIKE 'ADES%%')
                    OR (p.cod_aplic_desc ILIKE 'DISPLAY %%' AND p.tipo_equipamento NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA'))
                )
            """
            params_fb = []
            if id_tecnico > 0 and nomes_exatos_tec:
                sql_fb += f" AND {sql_norm_nome_expr('p.tecnico_nome')} = ANY(%s)"
                params_fb.append(nomes_exatos_tec)
            elif id_tecnico > 0:
                sql_fb += " AND 1=0"
            elif equipe_cts:
                pred_fb, params_fb_ct = construir_filtro_cts_chamado_multi_uf(
                    equipe_cts,
                    ct_expr="COALESCE(ch.assistencia_centro_trabalho, c.assistencia_centro_trabalho)",
                    uf_expr="COALESCE(NULLIF(TRIM(c.detentor_uf), ''), NULLIF(TRIM(ch.detentor_uf), ''))",
                )
                sql_fb += f" AND {pred_fb}"
                params_fb.extend(params_fb_ct)
            elif sup_id:
                if sup_cts:
                    pred_fb, params_fb_ct = construir_filtro_cts_chamado_multi_uf(
                        sup_cts,
                        ct_expr="COALESCE(ch.assistencia_centro_trabalho, c.assistencia_centro_trabalho)",
                        uf_expr="COALESCE(NULLIF(TRIM(c.detentor_uf), ''), NULLIF(TRIM(ch.detentor_uf), ''))",
                    )
                    sql_fb += f" AND {pred_fb}"
                    params_fb.extend(params_fb_ct)
                else:
                    sql_fb += " AND 1=0"

            if segmento == 'Gov':
                sql_fb += " AND (UPPER(COALESCE(ch.gp_segmento, '')) LIKE '%%GOV%%' OR UPPER(COALESCE(ch.projeto, '')) LIKE 'H3-%%' OR UPPER(COALESCE(c.projeto, '')) LIKE 'H3-%%')"
            elif segmento == 'Corp':
                sql_fb += " AND NOT (UPPER(COALESCE(ch.gp_segmento, '')) LIKE '%%GOV%%' OR UPPER(COALESCE(ch.projeto, '')) LIKE 'H3-%%' OR UPPER(COALESCE(c.projeto, '')) LIKE 'H3-%%')"

            sql_fb += " AND p.ft >= %s AND p.ft <= %s"
            params_fb.extend([d_ini, d_fim])

            sql_fb += " ORDER BY p.ft DESC LIMIT 500;"
            cur.execute(sql_fb, tuple(params_fb))
            rows = cur.fetchall()

        return [
            {
                "chamado": str(r["chamado"]),
                "ft": r["ft"].isoformat() if r.get("ft") else None,
                "tipoEquipamento": r.get("tipo_equipamento"),
                "acao": r.get("acao"),
                "codSolicDesc": r.get("cod_solic_desc"),
                "codAplicDesc": r.get("cod_aplic_desc"),
                "subgrupo": r.get("subgrupo"),
                "grupoMercadoria": r.get("grupo_mercadoria"),
                "grupoMercadoriaDesc": r.get("grupo_mercadoria_desc"),
                "tecnicoNome": r.get("tecnico_nome"),
                "projeto": r.get("projeto"),
                "assistenciaCidade": r.get("assistencia_cidade"),
                "ocorrenciaChamado": r.get("ocorrencia_chamado"),
                "textoEncerrado": r.get("texto_encerrado")
            }
            for r in rows
        ]

@router.get("/dashboard/tecnico/{id_tecnico}/sla-perdidos")
def get_tecnico_sla_perdidos(
    id_tecnico: int,
    mesAno: Optional[str] = Query(None),
    dataInicio: Optional[str] = Query(None),
    dataFim: Optional[str] = Query(None),
    campanhaId: Optional[int] = Query(None),
    tipo: Optional[str] = Query("equipe"),  # 'individual' ou 'equipe'
    equipe: Optional[str] = Query(None),
    idSupervisor: Optional[int] = Query(None),
    request: Request = None
):
    with get_db_cursor() as cur:
        d_ini, d_fim = resolver_intervalo_datas(cur, mesAno=mesAno, dataInicio=dataInicio, dataFim=dataFim, campanhaId=campanhaId)
        equipe_val = resolver_codigo_atp(cur, equipe)
        sup_id = safe_int(idSupervisor)
        tipo_str = tipo if isinstance(tipo, str) else "equipe"

        # Resolve bases do técnico ou supervisor
        ct_list = []
        nome_tecnico = None
        nomes_exatos_tec: List[str] = []
        if id_tecnico > 0:
            nome_tecnico, nomes_exatos_tec = resolver_nomes_exatos_tecnico(cur, id_tecnico)

            # Prioriza a base de lotação principal
            cur.execute("SELECT ct_codigo FROM tb_tecnico_base WHERE id_tecnico = %s AND ct_codigo IS NOT NULL LIMIT 1;", (id_tecnico,))
            row_tec = cur.fetchone()
            if row_tec and row_tec.get("ct_codigo"):
                ct_list = [row_tec["ct_codigo"]]

            if not ct_list and (nome_tecnico or nomes_exatos_tec):
                cur.execute(f"""
                    SELECT assistencia_centro_trabalho 
                    FROM tb_chamado 
                    WHERE id_tecnico = %s OR {sql_norm_nome_expr('tecnico_nome')} = ANY(%s)
                    GROUP BY assistencia_centro_trabalho 
                    ORDER BY count(*) DESC LIMIT 1;
                """, (id_tecnico, nomes_exatos_tec or [""]))
                r_ct = cur.fetchone()
                if r_ct and r_ct.get("assistencia_centro_trabalho"):
                    ct_list = [r_ct["assistencia_centro_trabalho"]]
        elif sup_id:
            ct_list = resolver_cts_supervisor(cur, sup_id)

        if equipe_val:
            ct_list = resolver_cts_equipe(cur, equipe_val)

        # Prioriza chamados_sla (Base DL oficial do SLA)
        cur.execute("""
            SELECT COUNT(*) as cnt 
            FROM chamados_sla 
            WHERE ft >= %s AND ft <= %s AND ct_codigo IS NOT NULL;
        """, (d_ini, d_fim))
        row_csla = cur.fetchone()
        has_chamados_sla = bool(row_csla and (row_csla.get("cnt") or 0) > 0)

        if has_chamados_sla:
            csla_conds = [
                "ft >= %s AND ft <= %s",
                "UPPER(TRIM(sla_status)) NOT IN ('DENTRO', 'NO PRAZO')"
            ]
            csla_params: List[Any] = [d_ini, d_fim]
            if tipo_str == "individual" and id_tecnico > 0 and nomes_exatos_tec:
                csla_conds.append(f"{sql_norm_nome_expr('tecnico_nome')} = ANY(%s)")
                csla_params.append(nomes_exatos_tec)
                if ct_list:
                    csla_conds.append("ct_codigo = ANY(%s)")
                    csla_params.append(ct_list)
            else:
                if ct_list:
                    csla_conds.append("ct_codigo = ANY(%s)")
                    csla_params.append(ct_list)
                elif sup_id and not equipe_val:
                    csla_conds.append("1=0")
                elif id_tecnico > 0 and nomes_exatos_tec:
                    csla_conds.append(f"{sql_norm_nome_expr('tecnico_nome')} = ANY(%s)")
                    csla_params.append(nomes_exatos_tec)

            clause_csla = " AND ".join(csla_conds)
            sql = f"""
                SELECT 
                    b.chamado,
                    b.ft,
                    b.tecnico_nome,
                    b.ct_codigo as ct,
                    COALESCE(
                        (SELECT a.nome_atp FROM tb_base_atp a WHERE a.ct_codigo = b.ct_codigo AND a.nome_atp IS NOT NULL LIMIT 1),
                        b.atp_nome,
                        b.ct_codigo
                    ) AS assistencia_nome,
                    b.atp_nome AS atp_resumidas,
                    b.equipamento,
                    CASE 
                        WHEN UPPER(COALESCE(b.segmento, '')) LIKE '%%GOV%%' OR b.projeto LIKE 'H3-%%' THEN 'Governo'
                        ELSE 'Corporativo'
                    END AS projeto,
                    b.sla_status,
                    COALESCE(NULLIF(TRIM(b.classifica_chamado), ''), 'FORA DO SLA') AS causa_perda,
                    b.texto_encerrado
                FROM chamados_sla b
                WHERE {clause_csla}
                ORDER BY b.ft DESC
                LIMIT 500;
            """
            cur.execute(sql, tuple(csla_params))
            rows = cur.fetchall()
            return [
                {
                    "chamado": str(r["chamado"]),
                    "dataFt": r["ft"].isoformat() if r.get("ft") else None,
                    "tecnicoNome": r.get("tecnico_nome"),
                    "ctCodigo": r.get("ct"),
                    "atpResumidas": r.get("atp_resumidas"),
                    "assistenciaNome": r.get("assistencia_nome"),
                    "equipamento": r.get("equipamento"),
                    "projeto": r.get("projeto"),
                    "slaStatus": r.get("sla_status"),
                    "causaPerda": r.get("causa_perda"),
                    "textoEncerramento": r.get("texto_encerrado")
                }
                for r in rows
            ]

        # Fallback para tb_chamado
        where_conds_c = [
            "UPPER(TRIM(c.sla_status)) = 'FORA'",
            "(ch.gp_segmento IS NULL OR ch.gp_segmento != 'VAR')",
            "(ch.tipo IS NULL OR ch.tipo NOT IN ('VISTORIA', 'VENDA DE SERVIÇOS', 'SOLICITAÇÃO DE ORÇAMENTO', 'ACOMPANHAMENTO GOV/CORP/TE'))",
            "(c.texto_encerrado IS NULL OR c.texto_encerrado NOT ILIKE '%%CANCELAD%%')"
        ]
        where_conds_ch = [
            "UPPER(TRIM(ch.sla_status)) = 'FORA'",
            "(ch.gp_segmento IS NULL OR ch.gp_segmento != 'VAR')",
            "(ch.tipo IS NULL OR ch.tipo NOT IN ('VISTORIA', 'VENDA DE SERVIÇOS', 'SOLICITAÇÃO DE ORÇAMENTO', 'ACOMPANHAMENTO GOV/CORP/TE'))",
            "(ch.texto_encerrado IS NULL OR ch.texto_encerrado NOT ILIKE '%%CANCELAD%%')",
            "ch.chamado::bigint NOT IN (SELECT chamado FROM tb_chamado WHERE chamado IS NOT NULL)"
        ]
        p_c: List[Any] = []
        p_ch: List[Any] = []

        if mesAno and mesAno not in ('Campanha Inteira', 'Média Final'):
            where_conds_c.append("c.ft >= %s AND c.ft <= %s")
            p_c.extend([d_ini, d_fim])
            where_conds_ch.append("ch.ft >= %s AND ch.ft <= %s")
            p_ch.extend([d_ini, d_fim])

        if tipo_str == "individual" and id_tecnico > 0:
            exatos = nomes_exatos_tec or [""]
            where_conds_c.append(f"(c.id_tecnico = %s OR {sql_norm_nome_expr('c.tecnico_nome')} = ANY(%s))")
            p_c.extend([id_tecnico, exatos])
            where_conds_ch.append(f"{sql_norm_nome_expr('ch.tecnico_nome')} = ANY(%s)")
            p_ch.append(exatos)
        else:
            if ct_list:
                pred_sla_c, p_sla_c = construir_filtro_cts_chamado_multi_uf(ct_list, alias_c="c")
                pred_sla_ch, p_sla_ch = construir_filtro_cts_chamado_multi_uf(ct_list, alias_c="ch")
                where_conds_c.append(pred_sla_c)
                p_c.extend(p_sla_c)
                where_conds_ch.append(pred_sla_ch)
                p_ch.extend(p_sla_ch)
            elif sup_id and not equipe_val:
                where_conds_c.append("1=0")
                where_conds_ch.append("1=0")
            elif id_tecnico > 0:
                exatos = nomes_exatos_tec or [""]
                where_conds_c.append(f"(c.id_tecnico = %s OR {sql_norm_nome_expr('c.tecnico_nome')} = ANY(%s))")
                p_c.extend([id_tecnico, exatos])
                where_conds_ch.append(f"{sql_norm_nome_expr('ch.tecnico_nome')} = ANY(%s)")
                p_ch.append(exatos)

        clause_c = " AND ".join(where_conds_c)
        clause_ch = " AND ".join(where_conds_ch)
        sql = f"""
            WITH base_chamados AS (
                SELECT 
                    c.chamado::text as chamado,
                    c.assistencia_centro_trabalho as ct,
                    c.ft,
                    c.tecnico_nome,
                    c.equipamento,
                    c.projeto,
                    c.sla_status,
                    c.texto_encerrado,
                    c.classifica_chamado,
                    ch.gp_segmento,
                    ch.tipo
                FROM tb_chamado c
                LEFT JOIN chamados ch ON ch.chamado = c.chamado::text
                WHERE {clause_c}
                
                UNION ALL
                
                SELECT 
                    ch.chamado,
                    ch.assistencia_centro_trabalho as ct,
                    ch.ft,
                    ch.tecnico_nome,
                    ch.tipo_equipamento as equipamento,
                    ch.projeto,
                    ch.sla_status,
                    ch.texto_encerrado,
                    NULL as classifica_chamado,
                    ch.gp_segmento,
                    ch.tipo
                FROM chamados ch
                WHERE {clause_ch}
            )
            SELECT 
                b.chamado,
                b.ft,
                b.tecnico_nome,
                b.ct,
                COALESCE(
                    (SELECT a.nome_atp FROM tb_base_atp a WHERE a.ct_codigo = b.ct AND a.nome_atp IS NOT NULL LIMIT 1),
                    (SELECT a.cidade FROM tb_base_atp a WHERE a.ct_codigo = b.ct AND a.cidade IS NOT NULL LIMIT 1),
                    b.ct
                ) AS assistencia_nome,
                (SELECT a.atp_resumidas FROM tb_base_atp a WHERE a.ct_codigo = b.ct AND a.atp_resumidas IS NOT NULL LIMIT 1) AS atp_resumidas,
                b.equipamento,
                CASE 
                    WHEN b.gp_segmento = 'GOV' OR b.projeto LIKE 'H3-%%' OR UPPER(COALESCE(b.projeto, '')) LIKE '%%GOV%%' THEN 'Governo'
                    ELSE 'Corporativo'
                END AS projeto,
                b.sla_status,
                COALESCE(NULLIF(TRIM(b.classifica_chamado), ''), 'FORA DO SLA') AS causa_perda,
                b.texto_encerrado
            FROM base_chamados b
            ORDER BY b.ft DESC
            LIMIT 500;
        """
        cur.execute(sql, tuple(p_c + p_ch))
        rows = cur.fetchall()

        return [
            {
                "chamado": str(r["chamado"]),
                "dataFt": r["ft"].isoformat() if r.get("ft") else None,
                "tecnicoNome": r.get("tecnico_nome"),
                "ctCodigo": r.get("ct"),
                "atpResumidas": r.get("atp_resumidas"),
                "assistenciaNome": r.get("assistencia_nome"),
                "equipamento": r.get("equipamento"),
                "projeto": r.get("projeto"),
                "slaStatus": r.get("sla_status"),
                "causaPerda": r.get("causa_perda"),
                "textoEncerramento": r.get("texto_encerrado")
            }
            for r in rows
        ]

@router.get("/dashboard/tecnico/{id_tecnico}/sla-segmentos")
def get_tecnico_sla_segmentos(
    id_tecnico: int,
    mesAno: Optional[str] = Query(None),
    dataInicio: Optional[str] = Query(None),
    dataFim: Optional[str] = Query(None),
    campanhaId: Optional[int] = Query(None),
    equipe: Optional[str] = Query(None),
    idSupervisor: Optional[int] = Query(None),
    segmento: Optional[str] = Query(None),
    mode: Optional[str] = Query(None)  # 'individual' ou 'equipe'
):
    with get_db_cursor() as cur:
        d_ini, d_fim = resolver_intervalo_datas(cur, mesAno=mesAno, dataInicio=dataInicio, dataFim=dataFim, campanhaId=campanhaId)
        equipe_val = resolver_codigo_atp(cur, equipe)
        sup_id = safe_int(idSupervisor)
        mode_str = mode if isinstance(mode, str) else "equipe"

        nome_tec = ""
        ct_list = []
        op_info = {
            "nomeBase": "Operação Regional",
            "cidade": "",
            "uf": "",
            "ctCodigo": "",
            "codigoAtp": "",
            "atpResumidas": "",
            "supervisor": "",
            "rotuloCompleto": "Operação Regional"
        }

        nomes_exatos_seg: List[str] = []
        if id_tecnico > 0:
            cur.execute("""
                SELECT t.nome_completo, t.id_supervisor, s.nome_completo as sup_nome 
                FROM tb_tecnico t 
                LEFT JOIN tb_supervisor s ON s.id_supervisor = t.id_supervisor 
                WHERE t.id_tecnico = %s LIMIT 1;
            """, (id_tecnico,))
            t = cur.fetchone()
            nome_tec, nomes_exatos_seg = resolver_nomes_exatos_tecnico(cur, id_tecnico)
            nome_tec = nome_tec or (t["nome_completo"] if t else "")
            sup_direto = t.get("sup_nome") if t else ""

            # Busca todas as bases associadas ao técnico (lotação e centros vinculados)
            cur.execute("""
                SELECT tb.ct_codigo, b.nome_atp, b.cidade, b.uf, b.atp_resumidas, b.supervisor 
                FROM tb_tecnico_base tb
                LEFT JOIN tb_base_atp b ON b.ct_codigo = tb.ct_codigo
                WHERE tb.id_tecnico = %s;
            """, (id_tecnico,))
            base_rows = cur.fetchall()

            if not base_rows:
                cur.execute("""
                    SELECT c.ct_codigo_base as ct_codigo, b.nome_atp, b.cidade, b.uf, b.atp_resumidas, b.supervisor 
                    FROM tb_colaborador c
                    LEFT JOIN tb_base_atp b ON b.ct_codigo = c.ct_codigo_base
                    WHERE c.id_colaborador = %s;
                """, (id_tecnico,))
                base_rows = cur.fetchall()

            if not base_rows:
                # Deduz da base com mais atendimentos do técnico
                cur.execute(f"""
                    SELECT c.assistencia_centro_trabalho as ct_codigo, b.nome_atp, b.cidade, b.uf, b.atp_resumidas, b.supervisor
                    FROM tb_chamado c
                    LEFT JOIN tb_base_atp b ON b.ct_codigo = c.assistencia_centro_trabalho
                    WHERE c.id_tecnico = %s OR {sql_norm_nome_expr('c.tecnico_nome')} = ANY(%s)
                    GROUP BY c.assistencia_centro_trabalho, b.nome_atp, b.cidade, b.uf, b.atp_resumidas, b.supervisor
                    ORDER BY count(*) DESC LIMIT 1;
                """, (id_tecnico, nomes_exatos_seg or [""]))
                row_deduzida = cur.fetchone()
                if row_deduzida:
                    base_rows = [row_deduzida]

            if base_rows:
                primeira = base_rows[0]
                ct_cod = primeira.get("ct_codigo") or ""
                atp_res = primeira.get("atp_resumidas") or primeira.get("uf") or ""
                uf = primeira.get("uf") or ""
                nome_base = primeira.get("nome_atp") or "Base Local"
                rotulo = f"{atp_res} - {ct_cod} • {nome_base}" if atp_res and ct_cod else nome_base
                op_info = {
                    "nomeBase": nome_base,
                    "cidade": primeira.get("cidade") or "",
                    "uf": uf,
                    "ctCodigo": ct_cod,
                    "codigoAtp": ct_cod,
                    "atpResumidas": atp_res,
                    "supervisor": sup_direto or primeira.get("supervisor") or "",
                    "rotuloCompleto": rotulo
                }

                cts = set()
                for b_row in base_rows:
                    if b_row.get("ct_codigo"):
                        cts.update(resolver_cts_equipe(cur, str(b_row["ct_codigo"])))
                ct_list = list(cts)
        elif sup_id:
            ct_list = resolver_cts_supervisor(cur, sup_id)
            if ct_list:
                cur.execute("""
                    SELECT DISTINCT ON (b.ct_codigo) b.ct_codigo, b.nome_atp, b.cidade, b.uf, b.atp_resumidas,
                           COALESCE(s.nome_completo, b.supervisor) AS supervisor
                    FROM tb_base_atp b
                    LEFT JOIN tb_supervisor s ON s.id_supervisor = %s
                    WHERE b.ct_codigo = ANY(%s)
                      AND COALESCE(b.ativa, true) = true;
                """, (sup_id, ct_list))
                sup_rows = cur.fetchall()
                if sup_rows:
                    sup_nome = sup_rows[0].get("supervisor") or "Supervisor"
                    op_info = {
                        "nomeBase": f"Supervisão ({len(ct_list)} ATPs)",
                        "cidade": sup_rows[0].get("cidade") or "",
                        "uf": sup_rows[0].get("uf") or "",
                        "ctCodigo": ct_list[0] if ct_list else "",
                        "codigoAtp": ct_list[0] if ct_list else "",
                        "atpResumidas": "REGIONAL",
                        "supervisor": sup_nome,
                        "rotuloCompleto": f"Supervisão {sup_nome} ({len(ct_list)} ATPs)"
                    }

        if equipe_val:
            cts_polo = resolver_cts_equipe(cur, equipe_val)
            cur.execute("""
                SELECT ct_codigo, nome_atp, cidade, uf, atp_resumidas, supervisor 
                FROM tb_base_atp 
                WHERE COALESCE(ativa, true) = true
                  AND ct_codigo = ANY(%s)
                ORDER BY CASE WHEN ct_codigo = %s THEN 0 ELSE 1 END, ct_codigo;
            """, (cts_polo, equipe_val))
            eq_rows = cur.fetchall()
            if eq_rows:
                eq_row = eq_rows[0]
                atp_res = eq_row.get("atp_resumidas") or eq_row.get("uf") or ""
                nome_atp = eq_row.get("nome_atp") or f"Base {equipe_val}"
                rotulo = f"{atp_res} - {equipe_val} • {nome_atp}" if atp_res else nome_atp
                op_info = {
                    "nomeBase": nome_atp,
                    "cidade": eq_row.get("cidade") or "",
                    "uf": eq_row.get("uf") or "",
                    "ctCodigo": equipe_val,
                    "codigoAtp": equipe_val,
                    "atpResumidas": atp_res,
                    "supervisor": eq_row.get("supervisor") or "",
                    "rotuloCompleto": rotulo
                }
                ct_list = list({str(r["ct_codigo"]) for r in eq_rows if r.get("ct_codigo")})
            else:
                ct_list = cts_polo

        if not ct_list and not id_tecnico and not sup_id and not equipe_val:
            cur.execute("""
                SELECT DISTINCT ct_codigo 
                FROM tb_base_atp 
                WHERE tipo_atp IN ('FILIAL SP', 'FILIAL MG', 'PRÓPRIA SEM SP', 'POSITIVO')
                  AND COALESCE(ativa, true) = true
                  AND ct_codigo IS NOT NULL;
            """)
            ct_list = [str(r["ct_codigo"]) for r in cur.fetchall() if r.get("ct_codigo")]
            op_info = {
                "nomeBase": "Operação Nacional",
                "cidade": "",
                "uf": "BR",
                "ctCodigo": "CAMPANHA",
                "codigoAtp": "CAMPANHA",
                "atpResumidas": "BRILHA MAIS",
                "supervisor": "Diretoria de Operações",
                "rotuloCompleto": f"Operação Nacional • {len(ct_list)} ATPs Próprias"
            }

        # Verificação se chamados_sla possui registros oficiais para o período
        cur.execute("""
            SELECT COUNT(*) as cnt 
            FROM chamados_sla 
            WHERE ft >= %s AND ft <= %s AND ct_codigo IS NOT NULL;
        """, (d_ini, d_fim))
        row_csla = cur.fetchone()
        has_chamados_sla = bool(row_csla and (row_csla.get("cnt") or 0) > 0)

        def _calc_segmentos_from_chamados_sla(ct_filter: Optional[List[str]], tec_filter: Optional[Any]):
            conds = [
                "ft >= %s AND ft <= %s"
            ]
            p: List[Any] = [d_ini, d_fim]
            if ct_filter:
                conds.append("ct_codigo = ANY(%s)")
                p.append(ct_filter)
            if tec_filter:
                if isinstance(tec_filter, list):
                    conds.append(f"{sql_norm_nome_expr('tecnico_nome')} = ANY(%s)")
                    p.append(tec_filter)
                else:
                    conds.append(f"{sql_norm_nome_expr('tecnico_nome')} = {sql_norm_nome_expr('%s')}")
                    p.append(tec_filter)
            
            clause = " AND ".join(conds)
            q = f"""
                SELECT 
                    COUNT(*) as total_chamados,
                    COUNT(*) FILTER (WHERE sla_status = 'DENTRO') as no_prazo,
                    COUNT(*) FILTER (WHERE sla_status != 'DENTRO') as fora_prazo,
                    COUNT(*) FILTER (WHERE UPPER(segmento) LIKE '%%GOV%%' OR projeto LIKE 'H3-%%') as gov_total,
                    COUNT(*) FILTER (WHERE (UPPER(segmento) LIKE '%%GOV%%' OR projeto LIKE 'H3-%%') AND sla_status = 'DENTRO') as gov_no_prazo,
                    COUNT(*) FILTER (WHERE UPPER(segmento) NOT LIKE '%%GOV%%' AND (projeto IS NULL OR projeto NOT LIKE 'H3-%%')) as corp_total,
                    COUNT(*) FILTER (WHERE UPPER(segmento) NOT LIKE '%%GOV%%' AND (projeto IS NULL OR projeto NOT LIKE 'H3-%%') AND sla_status = 'DENTRO') as corp_no_prazo
                FROM chamados_sla
                WHERE {clause};
            """
            cur.execute(q, tuple(p))
            row = cur.fetchone() or {}
            tot = row.get("total_chamados", 0) or 0
            np = row.get("no_prazo", 0) or 0
            gt = row.get("gov_total", 0) or 0
            gnp = row.get("gov_no_prazo", 0) or 0
            ct = row.get("corp_total", 0) or 0
            cnp = row.get("corp_no_prazo", 0) or 0
            return {
                "total": {
                    "totalChamados": tot,
                    "noPrazo": np,
                    "sla": round((np / tot * 100.0), 2) if tot > 0 else 0.0
                },
                "gov": {
                    "totalChamados": gt,
                    "noPrazo": gnp,
                    "sla": round((gnp / gt * 100.0), 2) if gt > 0 else 0.0
                },
                "corp": {
                    "totalChamados": ct,
                    "noPrazo": cnp,
                    "sla": round((cnp / ct * 100.0), 2) if ct > 0 else 0.0
                }
            }

        def _calc_segmentos(where_extra: str, params_extra: List[Any]):
            conds_c = [
                "c.sla_status IS NOT NULL",
                "TRIM(c.sla_status) != ''",
                "(ch.gp_segmento IS NULL OR ch.gp_segmento != 'VAR')",
                "(ch.tipo IS NULL OR ch.tipo NOT IN ('VISTORIA', 'VENDA DE SERVIÇOS', 'SOLICITAÇÃO DE ORÇAMENTO', 'ACOMPANHAMENTO GOV/CORP/TE'))",
                "(c.texto_encerrado IS NULL OR c.texto_encerrado NOT ILIKE '%%CANCELAD%%')"
            ]
            p_c: List[Any] = []
            if mesAno and mesAno not in ('Campanha Inteira', 'Média Final'):
                conds_c.append("c.ft >= %s AND c.ft <= %s")
                p_c.extend([d_ini, d_fim])

            if where_extra:
                conds_c.append(where_extra)
                p_c.extend(params_extra)

            clause_c = " AND ".join(conds_c)
            query = f"""
                SELECT 
                    COUNT(*) as total_chamados,
                    COUNT(*) FILTER (
                        WHERE UPPER(TRIM(c.sla_status)) IN ('DENTRO', 'NO PRAZO')
                    ) as no_prazo,
                    COUNT(*) FILTER (
                        WHERE UPPER(TRIM(c.sla_status)) NOT IN ('DENTRO', 'NO PRAZO')
                    ) as fora_prazo,
                    COUNT(*) FILTER (
                        WHERE c.projeto LIKE 'H3-%%' OR UPPER(COALESCE(c.projeto, '')) LIKE '%%GOV%%' OR ch.gp_segmento = 'GOV'
                    ) as gov_total,
                    COUNT(*) FILTER (
                        WHERE (c.projeto LIKE 'H3-%%' OR UPPER(COALESCE(c.projeto, '')) LIKE '%%GOV%%' OR ch.gp_segmento = 'GOV')
                          AND UPPER(TRIM(c.sla_status)) IN ('DENTRO', 'NO PRAZO')
                    ) as gov_no_prazo,
                    COUNT(*) FILTER (
                        WHERE NOT (c.projeto LIKE 'H3-%%' OR UPPER(COALESCE(c.projeto, '')) LIKE '%%GOV%%' OR ch.gp_segmento = 'GOV')
                    ) as corp_total,
                    COUNT(*) FILTER (
                        WHERE NOT (c.projeto LIKE 'H3-%%' OR UPPER(COALESCE(c.projeto, '')) LIKE '%%GOV%%' OR ch.gp_segmento = 'GOV')
                          AND UPPER(TRIM(c.sla_status)) IN ('DENTRO', 'NO PRAZO')
                    ) as corp_no_prazo
                FROM tb_chamado c
                LEFT JOIN chamados ch ON ch.chamado = c.chamado::text
                WHERE {clause_c};
            """
            cur.execute(query, tuple(p_c))
            row = cur.fetchone() or {}
            tot = row.get("total_chamados", 0) or 0
            np = row.get("no_prazo", 0) or 0
            gt = row.get("gov_total", 0) or 0
            gnp = row.get("gov_no_prazo", 0) or 0
            ct = row.get("corp_total", 0) or 0
            cnp = row.get("corp_no_prazo", 0) or 0
            return {
                "total": {
                    "totalChamados": tot,
                    "noPrazo": np,
                    "sla": round((np / tot * 100.0), 2) if tot > 0 else 0.0
                },
                "gov": {
                    "totalChamados": gt,
                    "noPrazo": gnp,
                    "sla": round((gnp / gt * 100.0), 2) if gt > 0 else 0.0
                },
                "corp": {
                    "totalChamados": ct,
                    "noPrazo": cnp,
                    "sla": round((cnp / ct * 100.0), 2) if ct > 0 else 0.0
                }
            }

        # 1. Dados Individuais (se houver id_tecnico > 0)
        res_indiv = None
        if id_tecnico > 0 and (nome_tec or nomes_exatos_seg):
            if has_chamados_sla:
                res_indiv_base = _calc_segmentos_from_chamados_sla(ct_list if ct_list else None, nomes_exatos_seg or [nome_tec]) if ct_list else None
                if res_indiv_base and res_indiv_base["total"]["totalChamados"] > 0:
                    res_indiv = res_indiv_base
                else:
                    res_indiv = _calc_segmentos_from_chamados_sla(None, nomes_exatos_seg or [nome_tec])
            
            # Se chamados_sla não tiver registros para este técnico, faz fallback para tb_chamado
            if not res_indiv or res_indiv["total"]["totalChamados"] == 0:
                res_indiv = _calc_segmentos(
                    f"(c.id_tecnico = %s OR {sql_norm_nome_expr('c.tecnico_nome')} = ANY(%s))",
                    [id_tecnico, nomes_exatos_seg or [""]]
                )

        # 2. Dados de Equipe (Base ATP / Operação)
        if ct_list:
            pred_seg_c, p_seg_c = construir_filtro_cts_chamado_multi_uf(ct_list, alias_c="c")
            if has_chamados_sla:
                res_equipe = _calc_segmentos_from_chamados_sla(ct_list, None)
            else:
                res_equipe = _calc_segmentos(pred_seg_c, p_seg_c)
            
            # Se chamados_sla não tiver registros para este centro de trabalho, faz fallback para tb_chamado
            if not res_equipe or res_equipe["total"]["totalChamados"] == 0:
                res_equipe = _calc_segmentos(pred_seg_c, p_seg_c)
        elif sup_id and not equipe_val:
            res_equipe = {
                "total": {"totalChamados": 0, "noPrazo": 0, "sla": 0.0},
                "gov": {"totalChamados": 0, "noPrazo": 0, "sla": 0.0},
                "corp": {"totalChamados": 0, "noPrazo": 0, "sla": 0.0}
            }
        else:
            if has_chamados_sla:
                res_equipe = _calc_segmentos_from_chamados_sla(None, None)
            else:
                res_equipe = _calc_segmentos("", [])
            if not res_equipe or res_equipe["total"]["totalChamados"] == 0:
                res_equipe = _calc_segmentos("", [])

        # Para visão de supervisão/geral (id_tecnico == 0), individual espelha o resultado agregado
        if not id_tecnico or id_tecnico == 0:
            res_indiv = res_equipe
        elif not res_indiv:
            res_indiv = {
                "total": {"totalChamados": 0, "noPrazo": 0, "sla": 0.0},
                "gov": {"totalChamados": 0, "noPrazo": 0, "sla": 0.0},
                "corp": {"totalChamados": 0, "noPrazo": 0, "sla": 0.0}
            }

        def _calc_pts(s_val: float) -> float:
            if s_val >= 100.0:
                return 35.0
            if s_val >= 90.0:
                return 30.0
            return 0.0

        pts_equipe = _calc_pts(res_equipe["total"]["sla"])
        pts_indiv = _calc_pts(res_indiv["total"]["sla"])

        if id_tecnico > 0 and res_indiv["total"]["totalChamados"] > 0 and res_equipe["total"]["totalChamados"] == 0:
            logger.warning(
                "Inconsistência SLA Equipe DF/Nacional: técnico %s (%s) com %s atendimentos individuais, "
                "mas 0 chamados encontrados para ct_list=%s no período (%s a %s).",
                id_tecnico, nome_tec, res_indiv["total"]["totalChamados"], ct_list, d_ini, d_fim
            )

        # Bloco raiz retornado: por padrão exibe equipe (ou individual se mode == 'individual')
        bloco_raiz = res_indiv if mode_str == 'individual' else res_equipe

        return {
            **bloco_raiz,
            "equipe": {
                **res_equipe,
                "pontos": pts_equipe,
                "operacao": op_info
            },
            "individual": {
                **res_indiv,
                "pontos": pts_indiv
            },
            "operacao": op_info
        }

@router.get("/dashboard/tecnico/{id_tecnico}/perdas")
def get_tecnico_perdas(
    id_tecnico: int, 
    mesAno: Optional[str] = Query(None),
    dataInicio: Optional[str] = Query(None),
    dataFim: Optional[str] = Query(None),
    campanhaId: Optional[int] = Query(None),
    equipe: Optional[str] = Query(None),
    segmento: Optional[str] = Query(None),
    mode: Optional[str] = Query(None),
    idSupervisor: Optional[int] = Query(None),
    request: Request = None
):
    with get_db_cursor() as cur:
        d_ini, d_fim = resolver_intervalo_datas(cur, mesAno=mesAno, dataInicio=dataInicio, dataFim=dataFim, campanhaId=campanhaId)

        where_conds = [
            SQL_FILTRO_CHAMADOS_PERDAS,
            "c.ft >= %s",
            "c.ft <= %s"
        ]
        params: List[Any] = [d_ini, d_fim]

        if segmento == 'Gov':
            where_conds.append("(c.projeto LIKE 'H3-%%' OR UPPER(COALESCE(c.projeto, '')) LIKE '%%GOV%%')")
        elif segmento == 'Corp':
            where_conds.append("NOT (c.projeto LIKE 'H3-%%' OR UPPER(COALESCE(c.projeto, '')) LIKE '%%GOV%%')")

        if mode == 'individual' and id_tecnico > 0:
            _, nomes_exatos_perdas = resolver_nomes_exatos_tecnico(cur, id_tecnico)
            where_conds.append(f"(c.id_tecnico = %s OR {sql_norm_nome_expr('c.tecnico_nome')} = ANY(%s))")
            params.extend([id_tecnico, nomes_exatos_perdas or [""]])
        else:
            sup_id = safe_int(idSupervisor)
            cts = resolver_ct_codigos_perdas(cur, equipe_input=equipe, id_tecnico=id_tecnico, id_supervisor=sup_id)
            if cts:
                pred_pd, p_pd = construir_filtro_cts_chamado_multi_uf(cts, alias_c="c")
                where_conds.append(pred_pd)
                params.extend(p_pd)
            elif sup_id:
                where_conds.append("1=0")

        where_clause = " AND ".join(where_conds)
        sql = f"""
            SELECT 
                c.chamado,
                c.ft,
                c.tecnico_nome,
                c.assistencia_centro_trabalho AS ct,
                COALESCE(
                    (SELECT b.nome_atp FROM tb_base_atp b WHERE b.ct_codigo = c.assistencia_centro_trabalho AND b.nome_atp IS NOT NULL LIMIT 1),
                    (SELECT b.cidade FROM tb_base_atp b WHERE b.ct_codigo = c.assistencia_centro_trabalho AND b.cidade IS NOT NULL LIMIT 1),
                    c.assistencia_nome,
                    c.assistencia_centro_trabalho
                ) AS assistencia_nome,
                c.equipamento,
                CASE 
                    WHEN c.projeto LIKE 'H3-%%' OR UPPER(COALESCE(c.projeto, '')) LIKE '%%GOV%%' THEN 'Governo'
                    ELSE COALESCE(c.projeto, 'Corporativo')
                END AS projeto,
                c.sla_status,
                COALESCE(NULLIF(TRIM(c.classifica_chamado), ''), 'PERFORMANCE FALHA GESTAO') AS causa_perda,
                c.texto_encerrado
            FROM tb_chamado c
            WHERE {where_clause}
            ORDER BY c.ft DESC;
        """
        cur.execute(sql, tuple(params))
        rows = cur.fetchall()

        # Calcula o denominador oficial da base/escopo para apuração dinâmica da taxa de perdas
        base_where_conds = [c for c in where_conds if not c.startswith("UPPER(TRIM(COALESCE(c.classifica_chamado")]
        cur.execute(f"SELECT COUNT(*) AS total FROM tb_chamado c WHERE {' AND '.join(base_where_conds)}", tuple(params))
        tot_row = cur.fetchone()
        total_chamados_base = int(tot_row["total"] or 0) if tot_row else 0
        total_perdas = len(rows)
        taxa_perdas = round((total_perdas / total_chamados_base * 100), 2) if total_chamados_base > 0 else 0.0
        pontos_perdas = 21.0 if taxa_perdas <= 1.0 else 16.0 if taxa_perdas <= 2.0 else 0.0

        return {
            "chamados": [
                {
                    "chamado": str(r["chamado"]),
                    "ft": r["ft"].isoformat() if r.get("ft") else None,
                    "tecnicoNome": r.get("tecnico_nome"),
                    "ct": r.get("ct"),
                    "assistenciaNome": r.get("assistencia_nome"),
                    "equipamento": r.get("equipamento"),
                    "projeto": r.get("projeto"),
                    "slaStatus": r.get("sla_status"),
                    "causaPerda": r.get("causa_perda"),
                    "textoEncerrado": r.get("texto_encerrado")
                }
                for r in rows
            ],
            "taxaPerdas": taxa_perdas,
            "totalPerdas": total_perdas,
            "totalChamadosBase": total_chamados_base,
            "pontosPerdas": pontos_perdas
        }

@router.get("/dashboard/tecnico/{id_tecnico}/perdas-semanais")
def get_tecnico_perdas_semanais(
    id_tecnico: int,
    mesAno: Optional[str] = Query(None),
    dataInicio: Optional[str] = Query(None),
    dataFim: Optional[str] = Query(None),
    campanhaId: Optional[int] = Query(None),
    equipe: Optional[str] = Query(None),
    idSupervisor: Optional[int] = Query(None),
    segmento: Optional[str] = Query(None),
    mode: Optional[str] = Query(None)
):
    with get_db_cursor() as cur:
        d_ini, d_fim = resolver_intervalo_datas(cur, mesAno=mesAno, dataInicio=dataInicio, dataFim=dataFim, campanhaId=campanhaId)
        
        where_conds = [
            SQL_FILTRO_CHAMADOS_PERDAS,
            "c.ft >= %s",
            "c.ft <= %s"
        ]
        params: List[Any] = [d_ini, d_fim]

        if segmento == 'Gov':
            where_conds.append("(c.projeto LIKE 'H3-%%' OR UPPER(COALESCE(c.projeto, '')) LIKE '%%GOV%%')")
        elif segmento == 'Corp':
            where_conds.append("NOT (c.projeto LIKE 'H3-%%' OR UPPER(COALESCE(c.projeto, '')) LIKE '%%GOV%%')")

        if mode == 'individual' and id_tecnico > 0:
            _, nomes_exatos_ps = resolver_nomes_exatos_tecnico(cur, id_tecnico)
            where_conds.append(f"(c.id_tecnico = %s OR {sql_norm_nome_expr('c.tecnico_nome')} = ANY(%s))")
            params.extend([id_tecnico, nomes_exatos_ps or [""]])
        else:
            sup_id = safe_int(idSupervisor)
            cts = resolver_ct_codigos_perdas(cur, equipe_input=equipe, id_tecnico=id_tecnico, id_supervisor=sup_id)
            if cts:
                pred_pd, p_pd = construir_filtro_cts_chamado_multi_uf(cts, alias_c="c")
                where_conds.append(pred_pd)
                params.extend(p_pd)
            elif sup_id:
                where_conds.append("1=0")

        where_clause = " AND ".join(where_conds)
        cur.execute(f"""
            SELECT c.ft::date AS dia, COUNT(*) AS qtd
            FROM tb_chamado c
            WHERE {where_clause}
            GROUP BY dia
            ORDER BY dia ASC;
        """, tuple(params))
        rows = cur.fetchall()

        return agrupar_eventos_por_semana_periodo(rows, d_ini, d_fim)

@router.get("/dashboard/tecnico/{id_tecnico}/reincidentes-semanais")
def get_tecnico_reincidentes_semanais(
    id_tecnico: int,
    mesAno: Optional[str] = Query(None),
    dataInicio: Optional[str] = Query(None),
    dataFim: Optional[str] = Query(None),
    campanhaId: Optional[int] = Query(None),
    equipe: Optional[str] = Query(None),
    idSupervisor: Optional[int] = Query(None),
    segmento: Optional[str] = Query(None),
    mode: Optional[str] = Query(None)
):
    with get_db_cursor() as cur:
        d_ini, d_fim = resolver_intervalo_datas(cur, mesAno=mesAno, dataInicio=dataInicio, dataFim=dataFim, campanhaId=campanhaId)
        equipe_val = resolver_codigo_atp(cur, equipe)

        where_conds = [
            "COALESCE(r.encerramento_rrc, r.ft_rrc) >= %s",
            "COALESCE(r.encerramento_rrc, r.ft_rrc) <= %s",
            SQL_EXCLUSAO_REINCIDENTES_INVALIDOS.strip()
        ]
        params: List[Any] = [d_ini, d_fim]

        if segmento == 'Gov':
            where_conds.append("(r.projeto_rrc LIKE 'H3-%%' OR UPPER(COALESCE(r.segmento_rrc, '')) LIKE '%%GOV%%')")
        elif segmento == 'Corp':
            where_conds.append("NOT (r.projeto_rrc LIKE 'H3-%%' OR UPPER(COALESCE(r.segmento_rrc, '')) LIKE '%%GOV%%')")

        sup_id = safe_int(idSupervisor)
        aplicar_escopo_reincidentes(cur, where_conds, params, id_tecnico, equipe_val, sup_id, mode=mode)

        where_clause = " AND ".join(where_conds)
        cur.execute(f"""
            SELECT COALESCE(r.encerramento_rrc, r.ft_rrc)::date AS dia,
                   COUNT(DISTINCT (r.chamado_anterior, r.chamado_rrc)) AS qtd
            FROM reincidentes r
            WHERE {where_clause}
            GROUP BY dia
            ORDER BY dia ASC;
        """, tuple(params))
        rows = cur.fetchall()

        return agrupar_eventos_por_semana_periodo(rows, d_ini, d_fim)

@router.get("/dashboard/tecnico/{id_tecnico}/pecas-distribuicao")
def get_tecnico_pecas_distribuicao(
    id_tecnico: int,
    mesAno: Optional[str] = Query(None),
    dataInicio: Optional[str] = Query(None),
    dataFim: Optional[str] = Query(None),
    campanhaId: Optional[int] = Query(None),
    equipe: Optional[str] = Query(None),
    idSupervisor: Optional[int] = Query(None),
    segmento: Optional[str] = Query(None)
):
    with get_db_cursor() as cur:
        d_ini, d_fim = resolver_intervalo_datas(cur, mesAno=mesAno, dataInicio=dataInicio, dataFim=dataFim, campanhaId=campanhaId)
        equipe_val = resolver_codigo_atp(cur, equipe)

        ch_conds = ["c.ft >= %s", "c.ft <= %s"]
        ch_params: List[Any] = [d_ini, d_fim]

        pecas_conds = [
            "p.ft >= %s", 
            "p.ft <= %s",
            """NOT (
                COALESCE(c.is_urna, false) = true
                OR UPPER(COALESCE(p.equipamento, '')) LIKE '%%URNA%%'
                OR UPPER(COALESCE(p.grupo_mercadoria_desc, '')) LIKE '%%URNA%%'
                OR UPPER(COALESCE(p.subgrupo, '')) LIKE '%%URNA%%'
                OR UPPER(COALESCE(p.codigo_aplicado_desc, '')) LIKE '%%UE20%%'
                OR UPPER(COALESCE(p.codigo_aplicado_desc, '')) LIKE '%%URNA%%'
                OR UPPER(COALESCE(p.codigo_solicitado_desc, '')) LIKE '%%UE20%%'
                OR UPPER(COALESCE(p.codigo_solicitado_desc, '')) LIKE '%%URNA%%'
                OR p.projeto IN ('H3-02956', 'H3-03509')
                OR COALESCE(c.projeto, p.projeto, '') LIKE '%%4328%%'
            )""",
            """NOT (
                (COALESCE(c.projeto, p.projeto, '') LIKE '%%3229%%' OR COALESCE(c.projeto, p.projeto, '') LIKE '%%3665%%')
                AND (
                    p.grupo_mercadoria_desc IN ('LCD DE NOTEBOOK', 'PAINEL LCD')
                    OR (p.grupo_mercadoria_desc = 'COMPONENTES TABLET' AND (COALESCE(p.codigo_aplicado_desc, '') ILIKE '%%FRONTAL%%' OR COALESCE(p.codigo_aplicado_desc, '') ILIKE '%%LCD%%' OR COALESCE(p.codigo_aplicado_desc, '') ILIKE '%%TOUCH%%'))
                    OR (COALESCE(p.equipamento, '') IN ('SMART2CHIP', 'MESG2CHIP') AND (COALESCE(p.codigo_aplicado_desc, '') ILIKE '%%FRONTAL%%' OR COALESCE(p.codigo_aplicado_desc, '') ILIKE '%%LCD%%'))
                    OR (COALESCE(p.subgrupo, '') IN ('Tela / LCD', 'LCD') AND COALESCE(p.equipamento, '') NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA') AND COALESCE(p.codigo_aplicado_desc, '') NOT ILIKE 'CABO%%' AND COALESCE(p.codigo_aplicado_desc, '') NOT ILIKE 'ADES%%')
                    OR (COALESCE(p.codigo_aplicado_desc, '') ILIKE 'LCD %%' AND COALESCE(p.equipamento, '') NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA') AND COALESCE(p.codigo_aplicado_desc, '') NOT ILIKE 'CABO%%' AND COALESCE(p.codigo_aplicado_desc, '') NOT ILIKE 'ADES%%')
                    OR (COALESCE(p.codigo_aplicado_desc, '') ILIKE 'DISPLAY %%' AND COALESCE(p.equipamento, '') NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA'))
                )
            )""",
            """NOT (
                UPPER(COALESCE(p.equipamento, '')) IN ('TRM1CIELO', 'TRM2CIELO')
                OR UPPER(COALESCE(p.grupo_mercadoria_desc, '')) IN ('PLM TERM PGTO PROD', 'TERM PGTO 1 CHIP', 'TERM PGTO 2 CHIP - CIELO')
                OR (UPPER(COALESCE(p.grupo_mercadoria_desc, '')) = 'COMP. SMART/MESSENG' AND p.equipamento NOT IN ('SMART2CHIP', 'MESG2CHIP', 'TABLET'))
            )""",
            "UPPER(COALESCE(p.acao, '')) NOT LIKE '%%SEM NECESSIDADE%%'",
            "UPPER(COALESCE(p.acao, '')) NOT LIKE '%%A009%%'",
            SQL_EXCLUSAO_ACAO_ORCAMENTO,
            "UPPER(COALESCE(p.acao, '')) NOT LIKE '%%A028%%'",
            "UPPER(COALESCE(p.acao, '')) NOT LIKE '%%A027%%'",
            "UPPER(COALESCE(p.acao, '')) NOT LIKE '%%RMDF%%'",
            sql_exclusao_a008_duplicada_pecas('tb_consumo_peca', 'p', 'codigo_aplicado_desc', 'codigo_solicitado_desc'),
            "UPPER(COALESCE(p.equipamento, '')) IN ('NOTEBOOK', 'DESKTOP', 'MINIPRO', 'AIO')",
            sql_exclusao_pecas_estruturais('p.codigo_aplicado_desc', 'p.codigo_solicitado_desc'),
            sql_exclusao_ssd_pep_3413('c.projeto, ch.projeto, p.projeto', 'p.codigo_aplicado_desc'),
            SQL_EXCLUSAO_ENCDESC_NAO_GARANTIA
        ]
        pecas_params: List[Any] = [d_ini, d_fim]

        if segmento == 'Gov':
            ch_conds.append("(c.projeto LIKE 'H3-%%' OR UPPER(COALESCE(c.projeto, '')) LIKE '%%GOV%%')")
            pecas_conds.append("(p.projeto LIKE 'H3-%%' OR UPPER(COALESCE(p.segmento, '')) LIKE '%%GOV%%' OR UPPER(COALESCE(p.projeto, '')) LIKE '%%GOV%%')")
        elif segmento == 'Corp':
            ch_conds.append("NOT (c.projeto LIKE 'H3-%%' OR UPPER(COALESCE(c.projeto, '')) LIKE '%%GOV%%')")
            pecas_conds.append("NOT (p.projeto LIKE 'H3-%%' OR UPPER(COALESCE(p.segmento, '')) LIKE '%%GOV%%' OR UPPER(COALESCE(p.projeto, '')) LIKE '%%GOV%%')")

        sup_id = safe_int(idSupervisor)
        cts_sup = resolver_cts_supervisor(cur, sup_id) if (sup_id and not (id_tecnico > 0) and not equipe_val) else []
        cts_polo = resolver_cts_equipe(cur, equipe_val) if equipe_val else []

        if id_tecnico > 0:
            nome_tec, nomes_exatos_met = resolver_nomes_exatos_tecnico(cur, id_tecnico)
            nome_tec = nome_tec or ""
            exatos_m = nomes_exatos_met or [""]
            ch_conds.append(f"(c.id_tecnico = %s OR {sql_norm_nome_expr('c.tecnico_nome')} = ANY(%s))")
            ch_params.extend([id_tecnico, exatos_m])
            pecas_conds.append(f"{sql_norm_nome_expr('p.tecnico_nome')} = ANY(%s)")
            pecas_conds.append(f"p.chamado IN (SELECT chamado::text FROM tb_chamado WHERE (id_tecnico = %s OR {sql_norm_nome_expr('tecnico_nome')} = ANY(%s)) AND NOT COALESCE(is_urna, false))")
            pecas_params.extend([exatos_m, id_tecnico, exatos_m])
        elif cts_polo:
            pred_ch_p, params_ch_p = construir_filtro_cts_chamado_multi_uf(cts_polo, alias_c="c")
            pred_pec_p, params_pec_p = construir_filtro_cts_chamado_multi_uf(
                cts_polo,
                ct_expr="COALESCE(p.ct, ch.assistencia_centro_trabalho, c.assistencia_centro_trabalho)",
                uf_expr="COALESCE(NULLIF(TRIM(c.detentor_uf), ''), NULLIF(TRIM(ch.detentor_uf), ''))",
            )
            ch_conds.append(pred_ch_p)
            ch_params.extend(params_ch_p)
            pecas_conds.append(pred_pec_p)
            pecas_params.extend(params_pec_p)
        elif sup_id:
            if cts_sup:
                pred_ch_s, params_ch_s = construir_filtro_cts_chamado_multi_uf(cts_sup, alias_c="c")
                pred_pec_s, params_pec_s = construir_filtro_cts_chamado_multi_uf(
                    cts_sup,
                    ct_expr="COALESCE(p.ct, ch.assistencia_centro_trabalho, c.assistencia_centro_trabalho)",
                    uf_expr="COALESCE(NULLIF(TRIM(c.detentor_uf), ''), NULLIF(TRIM(ch.detentor_uf), ''))",
                )
                ch_conds.append(pred_ch_s)
                ch_params.extend(params_ch_s)
                pecas_conds.append(pred_pec_s)
                pecas_params.extend(params_pec_s)
            else:
                ch_conds.append("1=0")
                pecas_conds.append("1=0")
        else:
            ch_conds.append("c.assistencia_centro_trabalho IN (SELECT ct_codigo FROM tb_base_atp WHERE tipo_atp IN ('FILIAL SP', 'FILIAL MG', 'PRÓPRIA SEM SP', 'POSITIVO') AND COALESCE(ativa, true) = true)")
            pecas_conds.append("COALESCE(p.ct, ch.assistencia_centro_trabalho, c.assistencia_centro_trabalho) IN (SELECT ct_codigo FROM tb_base_atp WHERE tipo_atp IN ('FILIAL SP', 'FILIAL MG', 'PRÓPRIA SEM SP', 'POSITIVO') AND COALESCE(ativa, true) = true)")

        # Total de chamados atendidos na Base DL (tb_chamado) e chamados computacionais (sem Urnas e sem Prodesp)
        cur.execute(f"""
            SELECT 
                COUNT(*) AS total, 
                COUNT(*) FILTER (
                    WHERE NOT COALESCE(c.is_urna, false) 
                      AND NOT (UPPER(COALESCE(c.equipamento, '')) LIKE '%%URNA%%' OR c.projeto IN ('H3-02956', 'H3-03509'))
                      AND NOT (c.projeto LIKE '%%4328%%')
                ) AS total_computadores 
            FROM tb_chamado c 
            WHERE {' AND '.join(ch_conds)};
        """, tuple(ch_params))
        row_atend = cur.fetchone()
        total_atendimentos = row_atend["total"] or 0
        total_computadores = row_atend["total_computadores"] or total_atendimentos

        # Contagem das 4 categorias de peças elegíveis (PLM, SSD, HD, Tela LCD)
        cur.execute(f"""
            SELECT 
                COUNT(*) FILTER (WHERE 
                    p.grupo_mercadoria_desc IN ('LCD DE NOTEBOOK', 'PAINEL LCD')
                    OR (p.subgrupo IN ('Tela / LCD', 'LCD') AND p.equipamento NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA') AND p.codigo_aplicado_desc NOT ILIKE 'CABO%%' AND p.codigo_aplicado_desc NOT ILIKE 'ADES%%')
                    OR (p.codigo_aplicado_desc ILIKE 'LCD %%' AND p.equipamento NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA') AND p.codigo_aplicado_desc NOT ILIKE 'CABO%%' AND p.codigo_aplicado_desc NOT ILIKE 'ADES%%')
                    OR (p.codigo_aplicado_desc ILIKE 'DISPLAY %%' AND p.equipamento NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA'))
                ) AS tela,
                COUNT(*) FILTER (WHERE 
                    p.grupo_mercadoria_desc = 'SSD'
                    OR p.subgrupo = 'SSD'
                    OR (p.codigo_aplicado_desc ILIKE 'SSD %%' AND p.codigo_aplicado_desc NOT ILIKE 'SUPORTE%%')
                ) AS ssd,
                COUNT(*) FILTER (WHERE 
                    p.grupo_mercadoria_desc = 'HARD DISK'
                    OR (p.subgrupo IN ('HD', 'HDD') AND p.codigo_aplicado_desc NOT ILIKE '%%LCD%%' AND p.codigo_aplicado_desc NOT ILIKE '%%DISPLAY%%')
                    OR p.codigo_aplicado_desc ILIKE 'HDD %%'
                ) AS hd,
                COUNT(*) FILTER (WHERE 
                    p.grupo_mercadoria_desc IN ('PLACA MAE', 'PLACAS DE NOTEBOOK', 'PLM B NTB C/ MEMORIA')
                    OR (p.subgrupo IN ('Placa Mãe', 'PLM') AND p.equipamento NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA'))
                    OR (p.codigo_aplicado_desc ILIKE 'PLM %%' AND p.equipamento NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA'))
                ) AS plm
            FROM tb_consumo_peca p
            LEFT JOIN tb_chamado c ON p.chamado = c.chamado::text
            LEFT JOIN chamados ch ON p.chamado = ch.chamado
            WHERE {' AND '.join(pecas_conds)};
        """, tuple(pecas_params))
        row = cur.fetchone()

        tela = int(row["tela"] or 0)
        ssd = int(row["ssd"] or 0)
        hd = int(row["hd"] or 0)
        plm = int(row["plm"] or 0)
        total_pecas = tela + ssd + hd + plm

        # Se as peças brutas em tb_consumo_peca não estiverem populadas, busca da base real pecas (210k registros)
        if total_pecas == 0:
            pecas_real_conds = [
                "p.ft >= %s", 
                "p.ft <= %s",
                "(ch.chamado IS NOT NULL OR c.chamado IS NOT NULL)",
                "UPPER(COALESCE(ch.tipo, CASE WHEN c.chamado IS NOT NULL THEN 'ATENDIMENTO ON SITE' ELSE '' END)) = 'ATENDIMENTO ON SITE'",
                SQL_EXCLUSAO_ENCDESC_NAO_GARANTIA,
                """NOT (
                    COALESCE(c.is_urna, false) = true
                    OR UPPER(COALESCE(p.tipo_equipamento, '')) LIKE '%%URNA%%'
                    OR UPPER(COALESCE(p.grupo_mercadoria_desc, '')) LIKE '%%URNA%%'
                    OR UPPER(COALESCE(p.subgrupo, '')) LIKE '%%URNA%%'
                    OR UPPER(COALESCE(p.cod_aplic_desc, '')) LIKE '%%UE20%%'
                    OR UPPER(COALESCE(p.cod_aplic_desc, '')) LIKE '%%URNA%%'
                    OR UPPER(COALESCE(p.cod_solic_desc, '')) LIKE '%%UE20%%'
                    OR UPPER(COALESCE(p.cod_solic_desc, '')) LIKE '%%URNA%%'
                )""",
                "UPPER(COALESCE(p.acao, '')) NOT LIKE '%%SEM NECESSIDADE%%'",
                "UPPER(COALESCE(p.acao, '')) NOT LIKE '%%A009%%'",
                SQL_EXCLUSAO_ACAO_ORCAMENTO,
                "UPPER(COALESCE(p.acao, '')) NOT LIKE '%%A028%%'",
                "UPPER(COALESCE(p.acao, '')) NOT LIKE '%%A027%%'",
                "UPPER(COALESCE(p.acao, '')) NOT LIKE '%%RMDF%%'",
                sql_exclusao_a008_duplicada_pecas('pecas', 'p', 'cod_aplic_desc', 'cod_solic_desc'),
                "UPPER(COALESCE(p.tipo_equipamento, '')) IN ('NOTEBOOK', 'DESKTOP', 'MINIPRO', 'AIO')",
                sql_exclusao_pecas_estruturais('p.cod_aplic_desc', 'p.cod_solic_desc'),
                sql_exclusao_ssd_pep_3413('c.projeto, ch.projeto', 'p.cod_aplic_desc'),
                "NOT (COALESCE(c.projeto, ch.projeto, '') LIKE '%%4328%%')",
                """NOT (
                    (COALESCE(c.projeto, ch.projeto, '') LIKE '%%3229%%' OR COALESCE(c.projeto, ch.projeto, '') LIKE '%%3665%%')
                    AND (
                        p.grupo_mercadoria_desc IN ('LCD DE NOTEBOOK', 'PAINEL LCD')
                        OR (COALESCE(p.subgrupo, '') IN ('Tela / LCD', 'LCD') AND COALESCE(p.tipo_equipamento, '') NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA') AND COALESCE(p.cod_aplic_desc, '') NOT ILIKE 'CABO%%' AND COALESCE(p.cod_aplic_desc, '') NOT ILIKE 'ADES%%')
                        OR (COALESCE(p.cod_aplic_desc, '') ILIKE 'LCD %%' AND COALESCE(p.tipo_equipamento, '') NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA') AND COALESCE(p.cod_aplic_desc, '') NOT ILIKE 'CABO%%' AND COALESCE(p.cod_aplic_desc, '') NOT ILIKE 'ADES%%')
                        OR (COALESCE(p.cod_aplic_desc, '') ILIKE 'DISPLAY %%' AND COALESCE(p.tipo_equipamento, '') NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA'))
                    )
                )"""
            ]
            pecas_real_params: List[Any] = [d_ini, d_fim]
            if segmento == 'Gov':
                pecas_real_conds.append("(UPPER(COALESCE(ch.gp_segmento, '')) LIKE '%%GOV%%' OR COALESCE(c.projeto, ch.projeto, '') LIKE 'H3-%%')")
            elif segmento == 'Corp':
                pecas_real_conds.append("NOT (UPPER(COALESCE(ch.gp_segmento, '')) LIKE '%%GOV%%' OR COALESCE(c.projeto, ch.projeto, '') LIKE 'H3-%%')")

            if id_tecnico > 0 and nomes_exatos_met:
                pecas_real_conds.append(f"{sql_norm_nome_expr('p.tecnico_nome')} = ANY(%s)")
                pecas_real_params.append(nomes_exatos_met)
            elif id_tecnico > 0:
                pecas_real_conds.append("1=0")
            elif cts_polo:
                pred_pr, params_pr = construir_filtro_cts_chamado_multi_uf(
                    cts_polo,
                    ct_expr="COALESCE(ch.assistencia_centro_trabalho, c.assistencia_centro_trabalho)",
                    uf_expr="COALESCE(NULLIF(TRIM(c.detentor_uf), ''), NULLIF(TRIM(ch.detentor_uf), ''))",
                )
                pecas_real_conds.append(pred_pr)
                pecas_real_params.extend(params_pr)
            elif sup_id:
                if cts_sup:
                    pred_prs, params_prs = construir_filtro_cts_chamado_multi_uf(
                        cts_sup,
                        ct_expr="COALESCE(ch.assistencia_centro_trabalho, c.assistencia_centro_trabalho)",
                        uf_expr="COALESCE(NULLIF(TRIM(c.detentor_uf), ''), NULLIF(TRIM(ch.detentor_uf), ''))",
                    )
                    pecas_real_conds.append(pred_prs)
                    pecas_real_params.extend(params_prs)
                else:
                    pecas_real_conds.append("1=0")
            else:
                pecas_real_conds.append("""COALESCE(ch.assistencia_centro_trabalho, c.assistencia_centro_trabalho) IN (
                    SELECT ct_codigo FROM tb_base_atp 
                    WHERE tipo_atp IN ('FILIAL SP', 'FILIAL MG', 'PRÓPRIA SEM SP', 'POSITIVO')
                      AND COALESCE(ativa, true) = true
                )""")

            cur.execute(f"""
                SELECT 
                    COUNT(*) FILTER (WHERE 
                        p.grupo_mercadoria_desc IN ('LCD DE NOTEBOOK', 'PAINEL LCD')
                        OR (p.subgrupo IN ('Tela / LCD', 'LCD') AND p.tipo_equipamento NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA') AND p.cod_aplic_desc NOT ILIKE 'CABO%%' AND p.cod_aplic_desc NOT ILIKE 'ADES%%')
                        OR (p.cod_aplic_desc ILIKE 'LCD %%' AND p.tipo_equipamento NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA') AND p.cod_aplic_desc NOT ILIKE 'CABO%%' AND p.cod_aplic_desc NOT ILIKE 'ADES%%')
                        OR (p.cod_aplic_desc ILIKE 'DISPLAY %%' AND p.tipo_equipamento NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA'))
                    ) AS tela,
                    COUNT(*) FILTER (WHERE 
                        p.grupo_mercadoria_desc = 'SSD'
                        OR p.subgrupo = 'SSD'
                        OR (p.cod_aplic_desc ILIKE 'SSD %%' AND p.cod_aplic_desc NOT ILIKE 'SUPORTE%%')
                    ) AS ssd,
                    COUNT(*) FILTER (WHERE 
                        p.grupo_mercadoria_desc = 'HARD DISK'
                        OR (p.subgrupo IN ('HD', 'HDD') AND p.cod_aplic_desc NOT ILIKE '%%LCD%%' AND p.cod_aplic_desc NOT ILIKE '%%DISPLAY%%')
                        OR p.cod_aplic_desc ILIKE 'HDD %%'
                    ) AS hd,
                    COUNT(*) FILTER (WHERE 
                        p.grupo_mercadoria_desc IN ('PLACA MAE', 'PLACAS DE NOTEBOOK', 'PLM B NTB C/ MEMORIA')
                        OR (p.subgrupo IN ('Placa Mãe', 'PLM') AND p.tipo_equipamento NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA'))
                        OR (p.cod_aplic_desc ILIKE 'PLM %%' AND p.tipo_equipamento NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA'))
                    ) AS plm
                FROM pecas p
                LEFT JOIN chamados ch ON p.chamado = ch.chamado
                LEFT JOIN tb_chamado c ON p.chamado = c.chamado::text
                WHERE {' AND '.join(pecas_real_conds)};
            """, tuple(pecas_real_params))
            row_real = cur.fetchone()
            if row_real:
                tela = int(row_real["tela"] or 0)
                ssd = int(row_real["ssd"] or 0)
                hd = int(row_real["hd"] or 0)
                plm = int(row_real["plm"] or 0)
                total_pecas = tela + ssd + hd + plm

        # Se total_atendimentos em tb_chamado for 0 mas id_tecnico > 0, busca da apuração oficial
        if total_atendimentos == 0 and id_tecnico > 0:
            cur.execute("""
                SELECT total_chamados 
                FROM tb_apuracao_mensal 
                WHERE id_tecnico = %s AND mes_ano BETWEEN %s AND %s 
                ORDER BY mes_ano DESC LIMIT 1;
            """, (id_tecnico, d_ini, d_fim))
            apur = cur.fetchone()
            if apur and apur.get("total_chamados"):
                total_atendimentos = int(apur["total_chamados"])

        # Denominador de peças EXCLUI Urnas Eletrônicas conforme regra de negócio:
        denominador_pecas = total_computadores if total_computadores > 0 else total_atendimentos
        percentual_consumo = round((total_pecas / denominador_pecas * 100), 1) if denominador_pecas > 0 else 0.0

        if total_pecas > 0:
            p_tela = round((tela / total_pecas) * 100)
            p_ssd = round((ssd / total_pecas) * 100)
            p_hd = round((hd / total_pecas) * 100)
            p_plm = max(0, 100 - (p_tela + p_ssd + p_hd))
        else:
            p_tela = p_ssd = p_hd = p_plm = 0

        return {
            "totalAtendimentos": total_atendimentos,
            "totalComputadores": total_computadores,
            "totalPecasElegiveis": total_pecas,
            "percentualConsumo": percentual_consumo,
            "categorias": [
                { "key": "tela", "label": "Tela LCD", "qtd": tela, "pct": p_tela },
                { "key": "ssd", "label": "SSD", "qtd": ssd, "pct": p_ssd },
                { "key": "hd", "label": "HD", "qtd": hd, "pct": p_hd },
                { "key": "plm", "label": "PLM", "qtd": plm, "pct": p_plm },
            ]
        }

@router.get("/dashboard/tecnico/{id_tecnico}/reincidentes")
def get_tecnico_reincidentes(
    id_tecnico: int, 
    mesAno: Optional[str] = Query(None),
    dataInicio: Optional[str] = Query(None),
    dataFim: Optional[str] = Query(None),
    campanhaId: Optional[int] = Query(None),
    equipe: Optional[str] = Query(None),
    segmento: Optional[str] = Query(None),
    idSupervisor: Optional[int] = Query(None),
    mode: Optional[str] = Query(None)
):
    with get_db_cursor() as cur:
        d_ini, d_fim = resolver_intervalo_datas(cur, mesAno=mesAno, dataInicio=dataInicio, dataFim=dataFim, campanhaId=campanhaId)
        equipe_val = resolver_codigo_atp(cur, equipe)
        sup_id = safe_int(idSupervisor)

        where_conds = [
            "COALESCE(r.encerramento_rrc, r.ft_rrc) >= %s", 
            "COALESCE(r.encerramento_rrc, r.ft_rrc) <= %s",
            SQL_EXCLUSAO_REINCIDENTES_INVALIDOS.strip()
        ]
        params: List[Any] = [d_ini, d_fim]

        if segmento == 'Gov':
            where_conds.append("(r.projeto_rrc LIKE 'H3-%%' OR UPPER(COALESCE(r.segmento_rrc, '')) LIKE '%%GOV%%')")
        elif segmento == 'Corp':
            where_conds.append("NOT (r.projeto_rrc LIKE 'H3-%%' OR UPPER(COALESCE(r.segmento_rrc, '')) LIKE '%%GOV%%')")

        aplicar_escopo_reincidentes(cur, where_conds, params, id_tecnico, equipe_val, sup_id, mode=mode)

        sql = f"""
            SELECT * FROM (
                SELECT DISTINCT ON (r.chamado_anterior, r.chamado_rrc)
                    r.chamado_anterior,
                    r.chamado_rrc,
                    r.ft_anterior,
                    r.ft_rrc,
                    CASE 
                        WHEN r.ft_rrc IS NOT NULL AND r.ft_anterior IS NOT NULL 
                        THEN EXTRACT(DAY FROM (r.ft_rrc - r.ft_anterior))::bigint 
                        ELSE NULL 
                    END AS dias_entre,
                    CASE 
                        WHEN r.ft_rrc IS NOT NULL AND r.ft_anterior IS NOT NULL 
                        THEN ROUND(EXTRACT(EPOCH FROM (r.ft_rrc - r.ft_anterior)) / 3600)::bigint 
                        ELSE NULL 
                    END AS horas_entre,
                    r.tecnico_nome_anterior,
                    r.tecnico_nome_rrc,
                    COALESCE(
                        (SELECT CASE WHEN b.cidade IS NOT NULL AND b.cidade != '' THEN b.cidade ELSE b.nome_atp END FROM tb_base_atp b WHERE b.ct_codigo = r.ct_anterior LIMIT 1),
                        (SELECT ch.assistencia_razao_social FROM chamados ch WHERE ch.assistencia_centro_trabalho = r.ct_anterior AND ch.assistencia_razao_social IS NOT NULL LIMIT 1),
                        CASE WHEN r.ct_anterior ~ '^[0-9]+$' THEN 'CT ' || r.ct_anterior ELSE r.ct_anterior END
                    ) AS ct_anterior,
                    COALESCE(
                        (SELECT CASE WHEN b.cidade IS NOT NULL AND b.cidade != '' THEN b.cidade ELSE b.nome_atp END FROM tb_base_atp b WHERE b.ct_codigo = r.ct_rrc LIMIT 1),
                        (SELECT ch.assistencia_razao_social FROM chamados ch WHERE ch.assistencia_centro_trabalho = r.ct_rrc AND ch.assistencia_razao_social IS NOT NULL LIMIT 1),
                        CASE WHEN r.ct_rrc ~ '^[0-9]+$' THEN 'CT ' || r.ct_rrc ELSE r.ct_rrc END
                    ) AS ct_rrc,
                    r.projeto_anterior,
                    r.projeto_rrc,
                    r.defeito_anterior,
                    r.ocorrencia_chamado_anterior,
                    r.texto_encerrado_anterior,
                    r.aplicado_peca_anterior,
                    r.defeito_rrc,
                    r.ocorrencia_chamado_rrc,
                    r.texto_encerrado_rrc,
                    r.aplicado_peca_rrc,
                    COALESCE(
                        p_ant.subgrupo_ant,
                        CASE WHEN r.trocou_plm_anterior ILIKE '%%sim%%' THEN 'Placa Mãe' ELSE NULL END
                    ) AS subgrupo_anterior,
                    p_ant.peca_nome_ant AS peca_nome_anterior,
                    COALESCE(
                        p_rrc.subgrupo_rrc,
                        CASE WHEN r.trocou_plm_rrc ILIKE '%%sim%%' THEN 'Placa Mãe' ELSE NULL END
                    ) AS subgrupo_rrc,
                    p_rrc.peca_nome_rrc AS peca_nome_rrc
                FROM reincidentes r
                LEFT JOIN LATERAL (
                    SELECT 
                        string_agg(DISTINCT p.subgrupo, ', ') AS subgrupo_ant,
                        string_agg(DISTINCT p.cod_aplic_desc, ' | ') AS peca_nome_ant
                    FROM pecas p
                    WHERE p.chamado = r.chamado_anterior
                      AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%%A009%%'
                      AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%%SEM NECESSIDADE%%'
                ) p_ant ON true
                LEFT JOIN LATERAL (
                    SELECT 
                        string_agg(DISTINCT p.subgrupo, ', ') AS subgrupo_rrc,
                        string_agg(DISTINCT p.cod_aplic_desc, ' | ') AS peca_nome_rrc
                    FROM pecas p
                    WHERE p.chamado = r.chamado_rrc
                      AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%%A009%%'
                      AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%%SEM NECESSIDADE%%'
                ) p_rrc ON true
                WHERE {' AND '.join(where_conds)}
                ORDER BY r.chamado_anterior, r.chamado_rrc, (r.encerramento_rrc IS NOT NULL) DESC, r.ft_rrc DESC NULLS LAST
            ) sub
            ORDER BY sub.ft_rrc DESC;
        """
        cur.execute(sql, tuple(params))
        rows = cur.fetchall()

        out = []
        for r in rows:
            sub_ant = r.get("subgrupo_anterior")
            peca_ant = r.get("peca_nome_anterior")
            
            # Se a peça anterior não foi encontrada na tabela pecas, aplica a cascata inteligente
            if not sub_ant or not peca_ant:
                if (r.get("aplicado_peca_anterior") or "").strip().upper() == "SIM":
                    laudo_sub, laudo_peca = extrair_componente_laudo(r.get("texto_encerrado_anterior"), r.get("defeito_anterior"))
                    if laudo_sub:
                        sub_ant = sub_ant or laudo_sub
                        peca_ant = peca_ant or laudo_peca
                    else:
                        sub_ant = sub_ant or "Peça Aplicada"
                        peca_ant = peca_ant or "Peça substituída no 1º atendimento"

            sub_rrc = r.get("subgrupo_rrc")
            peca_rrc = r.get("peca_nome_rrc")
            if not sub_rrc or not peca_rrc:
                if (r.get("aplicado_peca_rrc") or "").strip().upper() == "SIM":
                    laudo_sub_rrc, laudo_peca_rrc = extrair_componente_laudo(r.get("texto_encerrado_rrc"), r.get("defeito_rrc"))
                    if laudo_sub_rrc:
                        sub_rrc = sub_rrc or laudo_sub_rrc
                        peca_rrc = peca_rrc or laudo_peca_rrc
                    else:
                        sub_rrc = sub_rrc or "Peça Aplicada"
                        peca_rrc = peca_rrc or "Peça substituída na reincidência"

            out.append({
                "chamadoAnterior": r["chamado_anterior"],
                "chamadoRrc": r["chamado_rrc"],
                "ftAnterior": r["ft_anterior"].isoformat() if r.get("ft_anterior") else None,
                "ftRrc": r["ft_rrc"].isoformat() if r.get("ft_rrc") else None,
                "diasEntre": r.get("dias_entre"),
                "diasEntreAtendimentos": r.get("dias_entre"),
                "horasEntre": r.get("horas_entre"),
                "horasEntreAtendimentos": r.get("horas_entre"),
                "tecnicoNomeAnterior": r.get("tecnico_nome_anterior"),
                "tecnicoNomeRrc": r.get("tecnico_nome_rrc"),
                "ctAnterior": r.get("ct_anterior"),
                "ctRrc": r.get("ct_rrc"),
                "projetoAnterior": r.get("projeto_anterior"),
                "projetoRrc": r.get("projeto_rrc"),
                "defeitoAnterior": r.get("defeito_anterior"),
                "ocorrenciaChamadoAnterior": r.get("ocorrencia_chamado_anterior"),
                "textoEncerradoAnterior": r.get("texto_encerrado_anterior"),
                "aplicadoPecaAnterior": r.get("aplicado_peca_anterior"),
                "defeitoRrc": r.get("defeito_rrc"),
                "ocorrenciaChamadoRrc": r.get("ocorrencia_chamado_rrc"),
                "textoEncerradoRrc": r.get("texto_encerrado_rrc"),
                "aplicadoPecaRrc": r.get("aplicado_peca_rrc"),
                "subgrupoAnterior": sub_ant,
                "pecaNomeAnterior": peca_ant,
                "subgrupoRrc": sub_rrc,
                "pecaNomeRrc": peca_rrc
            })
        return out

@router.get("/dashboard/tecnico/{id_tecnico}/chamados")
@router.get("/dashboard/tecnico/{id_tecnico}/chamados-encerrados")
def get_tecnico_chamados(
    id_tecnico: int,
    mesAno: Optional[str] = Query(None),
    data: Optional[str] = Query(None),
    dataInicio: Optional[str] = Query(None),
    dataFim: Optional[str] = Query(None),
    campanhaId: Optional[int] = Query(None),
    equipe: Optional[str] = Query(None),
    idSupervisor: Optional[int] = Query(None),
    segmento: Optional[str] = Query(None),
    page: int = Query(0, ge=0),
    size: int = Query(10, ge=1, le=100)
):
    with get_db_cursor() as cur:
        # Sanitização segura de parâmetros de query
        mes_val = mesAno if isinstance(mesAno, str) else None
        data_val = data if isinstance(data, str) else None
        d_ini_param = dataInicio if isinstance(dataInicio, str) else None
        d_fim_param = dataFim if isinstance(dataFim, str) else None
        c_id_param = safe_int(campanhaId)
        equipe_param = equipe if isinstance(equipe, str) else None
        sup_id = safe_int(idSupervisor)
        seg_val = segmento if isinstance(segmento, str) else None
        p_val = page if isinstance(page, int) and not isinstance(page, bool) else 0
        s_val = size if isinstance(size, int) and not isinstance(size, bool) else 10

        # Resolução do intervalo temporal da campanha ou mês
        d_ini, d_fim = resolver_intervalo_datas(
            cur,
            mesAno=mes_val,
            dataInicio=d_ini_param,
            dataFim=d_fim_param,
            campanhaId=c_id_param
        )

        equipe_val = resolver_codigo_atp(cur, equipe_param)

        base_params = []
        tec_conds = []
        if id_tecnico > 0:
            _, nomes_exatos_hist = resolver_nomes_exatos_tecnico(cur, id_tecnico)
            tec_conds.append(f"(c.id_tecnico = %s OR {sql_norm_nome_expr('c.tecnico_nome')} = ANY(%s))")
            base_params.extend([id_tecnico, nomes_exatos_hist or [""]])
        elif equipe_val:
            cts_polo = resolver_cts_equipe(cur, equipe_val)
            pred_h_p, params_h_p = construir_filtro_cts_chamado_multi_uf(cts_polo, alias_c="c")
            tec_conds.append(pred_h_p)
            base_params.extend(params_h_p)
        elif sup_id:
            cts_sup = resolver_cts_supervisor(cur, sup_id)
            if cts_sup:
                pred_h_s, params_h_s = construir_filtro_cts_chamado_multi_uf(cts_sup, alias_c="c")
                tec_conds.append(pred_h_s)
                base_params.extend(params_h_s)
            else:
                tec_conds.append("1=0")
        else:
            tec_conds.append("1=1")

        if seg_val == 'Gov':
            tec_conds.append("(c.projeto LIKE 'H3-%%' OR UPPER(COALESCE(c.projeto, '')) LIKE '%%GOV%%')")
        elif seg_val == 'Corp':
            tec_conds.append("NOT (c.projeto LIKE 'H3-%%' OR UPPER(COALESCE(c.projeto, '')) LIKE '%%GOV%%')")

        tec_clause = " AND ".join(tec_conds)

        # Busca histórico de atendimentos por dia e data do último atendimento DENTRO DA CAMPANHA/MÊS
        cur.execute(f"""
            SELECT to_char(c.ft, 'YYYY-MM-DD') AS dia, COUNT(*) AS qtd
            FROM tb_chamado c
            WHERE {tec_clause} 
              AND c.ft IS NOT NULL
              AND c.ft >= %s AND c.ft <= %s
            GROUP BY dia
            ORDER BY dia DESC;
        """, base_params + [d_ini, d_fim])
        dias_rows = cur.fetchall()

        atendimentos_por_dia = {r["dia"]: r["qtd"] for r in dias_rows}
        ultimo_atendimento = dias_rows[0]["dia"] if dias_rows else None

        # Filtro de listagem paginada:
        # Se um dia específico (data) foi selecionado, filtra por esse dia;
        # caso contrário, filtra pelo intervalo da campanha (d_ini a d_fim)
        where_extra = []
        extra_params = []

        if data_val:
            where_extra.append("to_char(c.ft, 'YYYY-MM-DD') = %s")
            extra_params.append(data_val[:10])
        else:
            where_extra.append("c.ft >= %s AND c.ft <= %s")
            extra_params.extend([d_ini, d_fim])

        extra_clause = f"AND {' AND '.join(where_extra)}" if where_extra else ""

        p_val = page if isinstance(page, int) else 0
        s_val = size if isinstance(size, int) else 10

        # Total de chamados no filtro
        cur.execute(f"""
            SELECT COUNT(*) AS total
            FROM tb_chamado c
            WHERE {tec_clause} {extra_clause}
        """, base_params + extra_params)
        total_elements = cur.fetchone()["total"]
        total_pages = max(1, (total_elements + s_val - 1) // s_val)

        # Conteúdo paginado
        offset = p_val * s_val
        cur.execute(f"""
            SELECT 
                c.chamado,
                c.ft,
                c.tecnico_nome,
                c.assistencia_centro_trabalho AS ct,
                COALESCE(
                    (SELECT b.cidade FROM tb_base_atp b WHERE b.ct_codigo = c.assistencia_centro_trabalho AND b.cidade IS NOT NULL LIMIT 1),
                    c.assistencia_nome,
                    c.assistencia_centro_trabalho
                ) AS assistencia_nome,
                c.equipamento,
                CASE 
                    WHEN c.projeto LIKE 'H3-%%' THEN 'Governo'
                    ELSE COALESCE(c.projeto, 'Corporativo')
                END AS projeto,
                c.sla_status,
                c.classifica_chamado,
                c.texto_encerrado,
                COALESCE(c.is_urna, false) AS is_urna
            FROM tb_chamado c
            WHERE {tec_clause} {extra_clause}
            ORDER BY c.ft DESC NULLS LAST, c.chamado DESC
            LIMIT %s OFFSET %s;
        """, base_params + extra_params + [s_val, offset])
        rows = cur.fetchall()

        content = [
            {
                "chamado": r["chamado"],
                "ft": r["ft"].isoformat() if r.get("ft") else None,
                "tecnicoNome": r.get("tecnico_nome"),
                "ct": r.get("ct"),
                "assistenciaNome": r.get("assistencia_nome"),
                "equipamento": r.get("equipamento"),
                "projeto": r.get("projeto"),
                "slaStatus": (r.get("sla_status") or "").upper(),
                "classificaChamado": r.get("classifica_chamado"),
                "textoEncerrado": r.get("texto_encerrado"),
                "isUrna": bool(r.get("is_urna"))
            }
            for r in rows
        ]

        return {
            "content": content,
            "totalElements": total_elements,
            "totalPages": total_pages,
            "page": p_val,
            "size": s_val,
            "ultimoAtendimento": ultimo_atendimento,
            "atendimentosPorDia": atendimentos_por_dia,
            "totalChamados": sum(atendimentos_por_dia.values())
        }

class ChamadoSemTecnicoPatchRequest(BaseModel):
    idTecnico: Optional[int] = None
    tecnicoNome: Optional[str] = None
    ctCodigo: Optional[str] = None
    assistenciaNome: Optional[str] = None
    equipamento: Optional[str] = None
    projeto: Optional[str] = None
    slaStatus: Optional[str] = None
    classificaChamado: Optional[str] = None
    uf: Optional[str] = None
    cidade: Optional[str] = None
    textoEncerrado: Optional[str] = None
    motivoAjuste: Optional[str] = None
    desconsiderarAuditoria: bool = False


@router.get("/dashboard/chamados-sem-tecnico")
def get_chamados_sem_tecnico(
    mesAno: Optional[str] = Query(None),
    dataInicio: Optional[str] = Query(None),
    dataFim: Optional[str] = Query(None),
    campanhaId: Optional[int] = Query(None),
    idSupervisor: Optional[int] = Query(None),
    resumoOnly: bool = Query(False),
    includeCatalogs: bool = Query(False),
):
    with get_db_cursor() as cur:
        d_ini, d_fim = resolver_intervalo_datas(cur, mesAno=mesAno, dataInicio=dataInicio, dataFim=dataFim, campanhaId=campanhaId)
        ct_eff_cst = sql_ct_efetivo_chamado_expr("c")
        where_parts = [
            """(
                c.tecnico_nome IS NULL
                OR TRIM(c.tecnico_nome) = ''
                OR UPPER(TRIM(c.tecnico_nome)) IN ('NÃO DEFINIDO', 'NAO DEFINIDO', 'SEM TECNICO', 'SEM TÉCNICO', 'PENDENTE')
            )""",
            "NOT EXISTS (SELECT 1 FROM public.tb_chamado_correcao_manual m WHERE m.chamado = c.chamado AND COALESCE(m.desconsiderar_auditoria, FALSE) = TRUE)",
        ]
        params: List[Any] = []
        sup_id = safe_int(idSupervisor)
        if sup_id:
            cts_sup = resolver_cts_supervisor(cur, sup_id)
            if cts_sup:
                pred_cst, p_cst = construir_filtro_cts_chamado_multi_uf(cts_sup, alias_c="c")
                where_parts.append(pred_cst)
                params.extend(p_cst)
            else:
                where_parts.append("1=0")

        where_parts.append("c.ft >= %s AND c.ft <= %s")
        params.extend([d_ini, d_fim])
        where_sql = " AND ".join(where_parts)

        sql_regioes = f"""
            SELECT
                COALESCE(NULLIF(TRIM(c.detentor_uf), ''), NULLIF(TRIM(b.uf), ''), 'OUTROS') AS uf,
                COALESCE(NULLIF(TRIM(b.nome_atp), ''), NULLIF(TRIM(b.atp_resumidas), ''), NULLIF(TRIM(c.assistencia_nome), ''), 'BASE INDEFINIDA') AS atp_nome,
                {ct_eff_cst} AS ct_codigo,
                COUNT(*) AS total_chamados,
                COUNT(*) FILTER (WHERE UPPER(TRIM(c.sla_status)) = 'DENTRO') AS dentro_sla,
                COUNT(*) FILTER (WHERE UPPER(TRIM(c.sla_status)) = 'FORA') AS fora_sla,
                ROUND((COUNT(*) FILTER (WHERE UPPER(TRIM(c.sla_status)) = 'DENTRO')::numeric / NULLIF(COUNT(*), 0)::numeric) * 100, 1) AS perc_sla
            FROM tb_chamado c
            LEFT JOIN tb_base_atp b ON b.ct_codigo = {ct_eff_cst}
            WHERE {where_sql}
            GROUP BY 1, 2, 3
            ORDER BY total_chamados DESC;
        """
        cur.execute(sql_regioes, tuple(params))
        regioes = cur.fetchall()

        total_geral = sum(r["total_chamados"] for r in regioes)
        total_bases = len(regioes)

        chamados_out: List[Dict[str, Any]] = []
        if not resumoOnly and total_geral > 0:
            sql_chamados = f"""
                SELECT
                    c.chamado::text AS chamado,
                    c.ft,
                    c.id_tecnico,
                    c.tecnico_nome,
                    {ct_eff_cst} AS ct_codigo,
                    COALESCE(NULLIF(TRIM(b.nome_atp), ''), NULLIF(TRIM(c.assistencia_nome), ''), 'BASE INDEFINIDA') AS atp_nome,
                    COALESCE(NULLIF(TRIM(c.assistencia_nome), ''), NULLIF(TRIM(b.nome_atp), ''), 'BASE INDEFINIDA') AS assistencia_nome,
                    COALESCE(NULLIF(TRIM(c.detentor_uf), ''), NULLIF(TRIM(b.uf), ''), 'OUTROS') AS uf,
                    c.detentor_cidade AS cidade,
                    c.detentor_bairro AS bairro,
                    c.equipamento,
                    c.projeto,
                    c.material_descricao,
                    c.sla_status,
                    c.classifica_chamado,
                    c.texto_encerrado,
                    ch.encdesc,
                    ch.ocorrencia_chamado,
                    ch.serie,
                    ch.gp_segmento,
                    ch.gp_desc,
                    ch.encerramento,
                    (m.chamado IS NOT NULL) AS ajuste_manual,
                    m.motivo_ajuste
                FROM tb_chamado c
                LEFT JOIN tb_base_atp b ON b.ct_codigo = {ct_eff_cst}
                LEFT JOIN chamados ch ON ch.chamado = c.chamado::text
                LEFT JOIN public.tb_chamado_correcao_manual m ON m.chamado = c.chamado
                WHERE {where_sql}
                ORDER BY c.ft DESC NULLS LAST, c.chamado DESC
                LIMIT 500;
            """
            cur.execute(sql_chamados, tuple(params))
            for ch in (cur.fetchall() or []):
                chamados_out.append({
                    "chamado": ch["chamado"],
                    "dataFt": ch["ft"].isoformat() if ch.get("ft") else None,
                    "encerramento": ch["encerramento"].isoformat() if ch.get("encerramento") else None,
                    "idTecnico": ch.get("id_tecnico"),
                    "tecnicoNome": ch.get("tecnico_nome") or "",
                    "ctCodigo": ch.get("ct_codigo") or "",
                    "atpNome": ch.get("atp_nome") or "",
                    "assistenciaNome": ch.get("assistencia_nome") or "",
                    "uf": ch.get("uf") or "",
                    "cidade": ch.get("cidade") or "",
                    "bairro": ch.get("bairro") or "",
                    "equipamento": ch.get("equipamento") or "",
                    "projeto": ch.get("projeto") or "",
                    "serie": ch.get("serie") or "",
                    "segmento": ch.get("gp_segmento") or ch.get("gp_desc") or "",
                    "materialDescricao": ch.get("material_descricao") or "",
                    "slaStatus": ch.get("sla_status") or "",
                    "classificaChamado": ch.get("classifica_chamado") or "",
                    "causaPerda": ch.get("classifica_chamado") or "",
                    "encdesc": ch.get("encdesc") or "",
                    "ocorrenciaChamado": ch.get("ocorrencia_chamado") or "",
                    "textoEncerramento": ch.get("texto_encerrado") or "",
                    "ajusteManual": bool(ch.get("ajuste_manual")),
                    "motivoAjuste": ch.get("motivo_ajuste") or "",
                    "camposFaltantes": calcular_campos_faltantes_chamado(ch),
                })

        tecnicos_disp: List[Dict[str, Any]] = []
        bases_disp: List[Dict[str, Any]] = []
        if includeCatalogs and not resumoOnly:
            tecnicos_disp, bases_disp = carregar_catalogos_ajuste_chamado(cur)

        resp: Dict[str, Any] = {
            "totalGeral": total_geral,
            "totalBasesAfetadas": total_bases,
            "regioes": [
                {
                    "uf": r["uf"],
                    "atpNome": r["atp_nome"],
                    "ctCodigo": r["ct_codigo"],
                    "totalChamados": r["total_chamados"],
                    "dentroSla": r["dentro_sla"],
                    "foraSla": r["fora_sla"],
                    "percSla": float(r["perc_sla"] or 0),
                }
                for r in regioes
            ],
            "chamados": chamados_out,
        }
        if includeCatalogs and not resumoOnly:
            resp["tecnicosDisponiveis"] = tecnicos_disp
            resp["basesDisponiveis"] = bases_disp
        return resp


@router.patch("/dashboard/chamados-sem-tecnico/{chamado}")
def patch_chamado_sem_tecnico(
    chamado: str,
    req: ChamadoSemTecnicoPatchRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    role_up = (current_user.get("role") or "").strip().upper()
    cargo_up = (current_user.get("cargo") or "").strip().upper()
    if role_up not in ("MODERADOR", "ROLE_MODERADOR") and "MODERADOR" not in cargo_up:
        raise HTTPException(
            status_code=403,
            detail="Apenas usuários com perfil Moderador podem ajustar chamados na auditoria.",
        )
    ch_clean = (chamado or "").strip()
    if not ch_clean.isdigit():
        raise HTTPException(status_code=400, detail="Número de chamado inválido.")

    with get_db_cursor(commit=True) as cur:
        return aplicar_ajuste_manual_chamado(cur, int(ch_clean), req.model_dump(), current_user)
