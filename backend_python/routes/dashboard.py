import logging
import re
import io
from typing import Optional, List, Dict, Any, Tuple
from datetime import date, datetime, timedelta
from fastapi import APIRouter, Query, HTTPException, Request
from fastapi.responses import StreamingResponse
try:
    from core.database import get_db_cursor
    from core.security import decode_access_token
    from routes.dashboard_helpers import (
        MESES_NOMES, formatar_label_mes, val_to_pct, val_to_double,
        carregar_lookup_bases, resolver_intervalo_datas, safe_int,
        resolver_codigo_atp, resolver_cts_equipe, extrair_componente_laudo, resolver_cts_supervisor,
        resolver_ct_codigos_perdas, SQL_EXCLUSAO_REINCIDENTES_INVALIDOS
    )
except ImportError:
    try:
        from backend_python.core.database import get_db_cursor
        from backend_python.core.security import decode_access_token
        from backend_python.routes.dashboard_helpers import (
            MESES_NOMES, formatar_label_mes, val_to_pct, val_to_double,
            carregar_lookup_bases, resolver_intervalo_datas, safe_int,
            resolver_codigo_atp, resolver_cts_equipe, extrair_componente_laudo, resolver_cts_supervisor,
            resolver_ct_codigos_perdas, SQL_EXCLUSAO_REINCIDENTES_INVALIDOS
        )
    except ImportError:
        from api.core.database import get_db_cursor
        from api.core.security import decode_access_token
        from api.routes.dashboard_helpers import (
            MESES_NOMES, formatar_label_mes, val_to_pct, val_to_double,
            carregar_lookup_bases, resolver_intervalo_datas, safe_int,
            resolver_codigo_atp, resolver_cts_equipe, extrair_componente_laudo, resolver_cts_supervisor,
            resolver_ct_codigos_perdas, SQL_EXCLUSAO_REINCIDENTES_INVALIDOS
        )

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Dashboard & KPIs"])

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



@router.get("/dashboard/version")
def get_version():
    return {
        "version": "v1-digitaltwin-fastapi-serverless",
        "runtime": "python-fastapi",
        "timestamp": datetime.now().isoformat()
    }

@router.get("/dashboard/ranking")
def get_ranking(
    mesAno: Optional[str] = Query(None, description="Data YYYY-MM-DD"),
    campanhaId: Optional[int] = Query(None, description="ID da Campanha"),
    segmento: Optional[str] = Query(None, description="Total, Gov ou Corp"),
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

        # 2. Busca apuração do mês de referência (estritamente técnicos ativos e emprestados, sem supervisores/gestores)
        cur.execute("""
            SELECT a.*, 
                   c.id_colaborador AS id_tecnico, c.nome_completo, c.matricula, c.cargo, c.role, c.ct_codigo_base, c.ct_codigo_emprestimo,
                   c.status_colaborador, c.regiao AS colab_regiao,
                   COALESCE(ge.id_colaborador, g.id_colaborador) AS id_gestor,
                   COALESCE(ge.nome_completo, g.nome_completo) AS nome_gestor,
                   COALESCE(s_emp.id_supervisor, s_dir.id_supervisor) AS id_supervisor_gestor,
                   b.nome_atp, b.cidade AS base_cidade, b.uf AS base_uf, b.regiao AS base_regiao,
                   COALESCE((SELECT ARRAY_AGG(cb.ct_codigo) FROM tb_colaborador_base cb WHERE cb.id_colaborador = c.id_colaborador AND EXISTS (SELECT 1 FROM tb_base_atp ba WHERE ba.ct_codigo = cb.ct_codigo AND COALESCE(ba.ativa, true) = true)), '{}') AS ct_bases,
                   (SELECT fp.foto_base64 FROM tb_foto_perfil fp WHERE fp.id_tecnico = c.id_colaborador LIMIT 1) AS foto_perfil
            FROM tb_apuracao_mensal a
            JOIN tb_colaborador c ON c.id_colaborador = a.id_tecnico 
                 AND c.status_colaborador IN ('Ativo', 'Emprestado')
                 AND c.ativo = true
                 AND NOT EXISTS (
                     SELECT 1 FROM tb_supervisor s 
                     WHERE UPPER(TRIM(s.matricula)) = UPPER(TRIM(c.matricula))
                 )
                 AND (c.role IS NULL OR c.role NOT IN ('SUPERVISOR', 'ADMINISTRADOR', 'ADMIN', 'MODERADOR', 'ROLE_SUPERVISOR', 'ROLE_ADMIN', 'ROLE_MODERADOR'))
                 AND (c.cargo IS NULL OR (
                     UPPER(c.cargo) NOT LIKE '%%SUPERVISOR%%' 
                     AND UPPER(c.cargo) NOT LIKE '%%COORDENADOR%%' 
                     AND UPPER(c.cargo) NOT LIKE '%%GERENTE%%' 
                     AND UPPER(c.cargo) NOT LIKE '%%LIDER%%'
                 ))
                 AND UPPER(c.matricula) NOT IN ('ADMIN', 'JOSE.EDUARDO', 'LEONARDO.SUP', 'SANTANNA-SUP')
            LEFT JOIN tb_colaborador g ON g.id_colaborador = c.id_gestor
            LEFT JOIN tb_colaborador ge ON ge.id_colaborador = c.id_gestor_emprestimo
            LEFT JOIN tb_supervisor s_dir ON UPPER(TRIM(s_dir.matricula)) = UPPER(TRIM(g.matricula))
            LEFT JOIN tb_supervisor s_emp ON UPPER(TRIM(s_emp.matricula)) = UPPER(TRIM(ge.matricula))
            LEFT JOIN tb_base_atp b ON b.ct_codigo = COALESCE(c.ct_codigo_emprestimo, c.ct_codigo_base)
            WHERE a.mes_ano = %s
            ORDER BY a.pontuacao_total DESC;
        """, (data_ref,))
        apuracoes = cur.fetchall()

        if not apuracoes:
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

        # 4. Lookup de bases
        cidade_por_ct = carregar_lookup_bases()

        # 5. Monta DTOs idênticos ao Java
        ranking_list = []
        posicao = 1

        for a in apuracoes:
            sem_chamados = not a.get("total_chamados") or a["total_chamados"] == 0
            historico_tecnico = historico_map.get(a["id_tecnico"], [])

            historico_dto_list = []
            for h in historico_tecnico:
                h_mes_ano = h.get("mes_ano")
                if campanha and campanha.get("data_inicio") and campanha.get("data_fim") and h_mes_ano:
                    if not (campanha["data_inicio"] <= h_mes_ano <= campanha["data_fim"]):
                        continue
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
                    "elegivel": bool(h.get("status_elegibilidade")),
                    "motivoInelegibilidade": h.get("motivo_inelegibilidade"),
                    "fonteRrcDenominador": h.get("fonte_rrc_denominador"),
                    "fonteReincidencia": h.get("fonte_reincidencia"),
                    "fontePecas": h.get("fonte_pecas")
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
                "elegivel": False if sem_chamados else bool(a.get("status_elegibilidade")),
                "motivoInelegibilidade": "Sem chamados atendidos no período" if sem_chamados else a.get("motivo_inelegibilidade"),
                "mesReferencia": a["mes_ano"].isoformat() if a.get("mes_ano") else None,
                "historico": historico_dto_list
            }

            ranking_list.append(ranking_dto)
            posicao += 1

        # Blindagem de segurança: Se a requisição vier de um técnico autenticado,
        # filtra a lista retornando apenas os indicadores do próprio técnico para
        # alimentar seu dashboard pessoal sem expor o ranking competitivo dos demais.
        if request:
            auth_header = request.headers.get("Authorization") or request.headers.get("authorization")
            if auth_header and auth_header.startswith("Bearer "):
                token_str = auth_header.split(" ", 1)[1].strip()
                try:
                    user_payload = decode_access_token(token_str)
                    user_role = (user_payload.get("role") or "").upper()
                    user_cargo = (user_payload.get("cargo") or "").lower()
                    is_gestor = (
                        any(r in user_role for r in ("SUPERVISOR", "MODERADOR", "ADMINISTRADOR", "ADMIN")) or
                        any(c in user_cargo for c in ("supervisor", "moderador", "admin"))
                    )
                    if not is_gestor:
                        matricula_tec = str(user_payload.get("sub") or "").strip().upper()
                        nome_tec = str(user_payload.get("nome") or "").strip().upper()
                        return [
                            r for r in ranking_list
                            if (matricula_tec and str(r.get("matricula") or "").strip().upper() == matricula_tec)
                            or (nome_tec and str(r.get("tecnico") or "").strip().upper() == nome_tec)
                        ]
                except Exception:
                    pass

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
    Gera duas abas:
      1. 'Elegíveis & Premiação': Apenas os técnicos elegíveis com suas respectivas pontuações e premiações projetadas.
      2. 'Ranking Completo': Todos os técnicos do recorte com status e motivo de inelegibilidade.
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

        # 2. Busca apurações com dados cadastrais e de gestão (estritamente técnicos ativos e emprestados)
        cur.execute("""
            SELECT a.*, 
                   c.id_colaborador AS id_tecnico, c.nome_completo, c.matricula, c.cargo, c.role, c.ct_codigo_base, c.ct_codigo_emprestimo, c.regiao as colab_regiao,
                   c.status_colaborador,
                   COALESCE(ge.id_colaborador, g.id_colaborador) AS id_gestor,
                   COALESCE(ge.nome_completo, g.nome_completo) AS nome_gestor,
                   COALESCE(s_emp.id_supervisor, s_dir.id_supervisor) AS id_supervisor_gestor,
                   b.nome_atp, b.cidade as base_cidade, b.uf as base_uf, b.regiao as base_regiao,
                   COALESCE((SELECT ARRAY_AGG(cb.ct_codigo) FROM tb_colaborador_base cb WHERE cb.id_colaborador = c.id_colaborador), '{}') AS ct_bases
            FROM tb_apuracao_mensal a
            JOIN tb_colaborador c ON c.id_colaborador = a.id_tecnico 
                 AND c.status_colaborador IN ('Ativo', 'Emprestado')
                 AND c.ativo = true
                 AND NOT EXISTS (
                     SELECT 1 FROM tb_supervisor s 
                     WHERE UPPER(TRIM(s.matricula)) = UPPER(TRIM(c.matricula))
                 )
                 AND (c.role IS NULL OR c.role NOT IN ('SUPERVISOR', 'ADMINISTRADOR', 'ADMIN', 'MODERADOR', 'ROLE_SUPERVISOR', 'ROLE_ADMIN', 'ROLE_MODERADOR'))
                 AND (c.cargo IS NULL OR (
                     UPPER(c.cargo) NOT LIKE '%%SUPERVISOR%%' 
                     AND UPPER(c.cargo) NOT LIKE '%%COORDENADOR%%' 
                     AND UPPER(c.cargo) NOT LIKE '%%GERENTE%%' 
                     AND UPPER(c.cargo) NOT LIKE '%%LIDER%%'
                 ))
                 AND UPPER(c.matricula) NOT IN ('ADMIN', 'JOSE.EDUARDO', 'LEONARDO.SUP', 'SANTANNA-SUP')
            LEFT JOIN tb_colaborador g ON g.id_colaborador = c.id_gestor
            LEFT JOIN tb_colaborador ge ON ge.id_colaborador = c.id_gestor_emprestimo
            LEFT JOIN tb_supervisor s_dir ON UPPER(TRIM(s_dir.matricula)) = UPPER(TRIM(g.matricula))
            LEFT JOIN tb_supervisor s_emp ON UPPER(TRIM(s_emp.matricula)) = UPPER(TRIM(ge.matricula))
            LEFT JOIN tb_base_atp b ON b.ct_codigo = COALESCE(c.ct_codigo_emprestimo, c.ct_codigo_base)
            WHERE a.mes_ano = %s
            ORDER BY a.pontuacao_total DESC;
        """, (data_ref,))
        rows = cur.fetchall()

        if not rows:
            raise HTTPException(status_code=404, detail="Nenhum dado de apuração encontrado para o período informado.")

        lookup_cidade = carregar_lookup_bases()

        # 3. Processamento e Normalização dos Dados
        todos_tecnicos = []
        posicao = 1
        for r in rows:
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
            elegivel = False if sem_chamados else bool(r.get("status_elegibilidade"))
            
            premio = 0.0
            faixa_premio = "Inelegível"
            if elegivel:
                if total_pts >= 90.0:
                    premio = 300.0
                    faixa_premio = "1º Prêmio (R$ 300)"
                elif total_pts >= 80.0:
                    premio = 200.0
                    faixa_premio = "2º Prêmio (R$ 200)"
                elif total_pts >= 70.0:
                    premio = 100.0
                    faixa_premio = "3º Prêmio (R$ 100)"
            
            motivo = ""
            if sem_chamados:
                motivo = "Sem chamados atendidos no período"
            elif not elegivel:
                motivo = r.get("motivo_inelegibilidade") or ("Pontuação < 70,0 pts" if total_pts < 70.0 else "Requisito de KPI não atingido")
            else:
                motivo = "Atingiu todos os requisitos da campanha"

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
                "elegivel": elegivel,
                "status": "ELEGÍVEL" if elegivel else "INELEGÍVEL",
                "premio": premio,
                "faixaPremio": faixa_premio,
                "motivo": motivo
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

        # Lista de elegíveis do recorte para a Aba 1
        elegiveis_recorte = [t for t in recorte if t["elegivel"]]

        # Estatísticas do recorte
        total_recorte = len(recorte)
        total_elegiveis = len(elegiveis_recorte)
        pct_elegiveis = (total_elegiveis / total_recorte * 100.0) if total_recorte > 0 else 0.0
        total_premio = sum(t["premio"] for t in elegiveis_recorte)
        media_pontos_elegiveis = (sum(t["pontosTotal"] for t in elegiveis_recorte) / total_elegiveis) if total_elegiveis > 0 else 0.0

        periodo_label = formatar_label_mes(data_ref)
        data_emissao_str = datetime.now().strftime("%d/%m/%Y às %H:%M")

        # 5. Construção da Planilha Excel com openpyxl (importação isolada/resiliente)
        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
            from openpyxl.utils import get_column_letter
        except ImportError:
            raise HTTPException(
                status_code=500,
                detail="A biblioteca openpyxl não está instalada no servidor para gerar planilhas Excel."
            )

        wb = openpyxl.Workbook()

        # Cores Oficiais Positivo & Brilha+
        NAVY_HEADER = "0B192C"
        NAVY_SUBHEADER = "1E3E62"
        CYAN_ACCENT = "00E5FF"
        ZEBRA_ROW = "F8FAFC"
        WHITE = "FFFFFF"
        BORDER_GRAY = "CBD5E1"
        GREEN_TEXT = "065F46"
        GREEN_BG = "D1FAE5"
        ROSE_TEXT = "991B1B"
        ROSE_BG = "FEE2E2"

        thin_border = Border(
            left=Side(style='thin', color=BORDER_GRAY),
            right=Side(style='thin', color=BORDER_GRAY),
            top=Side(style='thin', color=BORDER_GRAY),
            bottom=Side(style='thin', color=BORDER_GRAY)
        )

        header_font = Font(name='Calibri', size=10, bold=True, color=WHITE)
        header_fill = PatternFill(start_color=NAVY_HEADER, end_color=NAVY_HEADER, fill_type='solid')
        header_align = Alignment(horizontal='center', vertical='center', wrap_text=True)

        def preencher_aba(ws, dados_aba, is_aba_elegiveis: bool):
            ws.views.sheetView[0].showGridLines = True
            ws.freeze_panes = 'C7'

            last_col_letter = 'T' if is_aba_elegiveis else 'U'
            last_col_idx = 20 if is_aba_elegiveis else 21

            # Linha 1: Título Principal
            ws.merge_cells(f'A1:{last_col_letter}1')
            ws['A1'] = "PROGRAMA BRILHA+ • RELATÓRIO OFICIAL DE RESULTADOS DA CAMPANHA"
            ws['A1'].font = Font(name='Calibri', size=14, bold=True, color=WHITE)
            ws['A1'].fill = PatternFill(start_color=NAVY_HEADER, end_color=NAVY_HEADER, fill_type='solid')
            ws['A1'].alignment = Alignment(horizontal='center', vertical='center')
            ws.row_dimensions[1].height = 34

            # Linha 2: Período e Data de Emissão
            ws.merge_cells(f'A2:{last_col_letter}2')
            ws['A2'] = f"Período de Apuração: {periodo_label}    |    Data de Emissão: {data_emissao_str}    |    Ambiente: Auditoria Oficial Digital Twin"
            ws['A2'].font = Font(name='Calibri', size=10, bold=True, color="E0F2FE")
            ws['A2'].fill = PatternFill(start_color=NAVY_SUBHEADER, end_color=NAVY_SUBHEADER, fill_type='solid')
            ws['A2'].alignment = Alignment(horizontal='center', vertical='center')
            ws.row_dimensions[2].height = 22

            # Linha 3: Filtros Aplicados
            ws.merge_cells(f'A3:{last_col_letter}3')
            filtro_str = f"Filtros de Extração:   Gestão: {label_gestao}   •   Região: {label_regiao}   •   Base ATP: {label_base}   •   Elegibilidade: {label_elegibilidade}"
            ws['A3'] = filtro_str
            ws['A3'].font = Font(name='Calibri', size=9.5, bold=True, color="0F172A")
            ws['A3'].fill = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type='solid')
            ws['A3'].alignment = Alignment(horizontal='center', vertical='center')
            ws.row_dimensions[3].height = 20

            # Linha 4: Totais e Premiação
            ws.merge_cells(f'A4:{last_col_letter}4')
            if is_aba_elegiveis:
                totais_str = f"Técnicos Elegíveis neste Recorte: {total_elegiveis} ({pct_elegiveis:.1f}%)    |    Premiação Estimada Total: R$ {total_premio:,.2f}    |    Média dos Elegíveis: {media_pontos_elegiveis:.1f} pts"
            else:
                totais_str = f"Total Avaliados no Recorte: {total_recorte} técnicos    |    Elegíveis: {total_elegiveis} ({pct_elegiveis:.1f}%)    |    Premiação Estimada Total: R$ {total_premio:,.2f}"
            ws['A4'] = totais_str
            ws['A4'].font = Font(name='Calibri', size=10, bold=True, color="047857" if total_elegiveis > 0 else "0F172A")
            ws['A4'].fill = PatternFill(start_color="ECFDF5" if total_elegiveis > 0 else "F8FAFC", end_color="ECFDF5" if total_elegiveis > 0 else "F8FAFC", fill_type='solid')
            ws['A4'].alignment = Alignment(horizontal='center', vertical='center')
            ws.row_dimensions[4].height = 22

            # Linha 5: Espaçador
            ws.row_dimensions[5].height = 10

            # Linha 6: Cabeçalhos da Tabela
            if is_aba_elegiveis:
                colunas = [
                    "Posição", "Matrícula", "Nome do Técnico", "Região", "Base ATP", "Supervisor",
                    "SLA Eq (%)", "Pts SLA (35.0)", "Reinc Eq (%)", "Pts Reinc Eq (15.0)",
                    "Reinc Ind (%)", "Pts Reinc Ind (15.0)", "Perdas (%)", "Pts Perdas (20.0)",
                    "Peças (%)", "Pts Peças (15.0)", "Chamados", "Pontuação Total", "Premiação Estimada", "Faixa de Premiação"
                ]
            else:
                colunas = [
                    "Posição", "Matrícula", "Nome do Técnico", "Região", "Base ATP", "Supervisor",
                    "SLA Eq (%)", "Pts SLA (35.0)", "Reinc Eq (%)", "Pts Reinc Eq (15.0)",
                    "Reinc Ind (%)", "Pts Reinc Ind (15.0)", "Perdas (%)", "Pts Perdas (20.0)",
                    "Peças (%)", "Pts Peças (15.0)", "Chamados", "Pontuação Total", "Status", "Premiação Estimada", "Motivo de Inelegibilidade"
                ]

            ws.row_dimensions[6].height = 28
            for col_idx, col_name in enumerate(colunas, start=1):
                cell = ws.cell(row=6, column=col_idx, value=col_name)
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = header_align
                cell.border = thin_border

            # Linhas de Dados (a partir da linha 7)
            row_idx = 7
            for item in dados_aba:
                ws.row_dimensions[row_idx].height = 20
                is_zebra = (row_idx % 2 == 0)
                row_fill = PatternFill(start_color=ZEBRA_ROW, end_color=ZEBRA_ROW, fill_type='solid') if is_zebra else PatternFill(start_color=WHITE, end_color=WHITE, fill_type='solid')

                ws.cell(row=row_idx, column=1, value=item["posicao"]).alignment = Alignment(horizontal='center', vertical='center')
                ws.cell(row=row_idx, column=2, value=item["matricula"]).alignment = Alignment(horizontal='center', vertical='center')
                ws.cell(row=row_idx, column=3, value=item["tecnico"]).alignment = Alignment(horizontal='left', vertical='center')
                ws.cell(row=row_idx, column=4, value=item["regiao"]).alignment = Alignment(horizontal='center', vertical='center')
                ws.cell(row=row_idx, column=5, value=item["base"]).alignment = Alignment(horizontal='left', vertical='center')
                ws.cell(row=row_idx, column=6, value=item["supervisor"]).alignment = Alignment(horizontal='left', vertical='center')

                # KPIs numéricos
                c_sla_pct = ws.cell(row=row_idx, column=7, value=item["slaPct"] / 100.0)
                c_sla_pct.number_format = '0.0%'
                c_sla_pct.alignment = Alignment(horizontal='right', vertical='center')

                c_sla_pts = ws.cell(row=row_idx, column=8, value=item["slaPts"])
                c_sla_pts.number_format = '0.0'
                c_sla_pts.alignment = Alignment(horizontal='right', vertical='center')

                c_req_pct = ws.cell(row=row_idx, column=9, value=item["reincEqPct"] / 100.0)
                c_req_pct.number_format = '0.0%'
                c_req_pct.alignment = Alignment(horizontal='right', vertical='center')

                c_req_pts = ws.cell(row=row_idx, column=10, value=item["reincEqPts"])
                c_req_pts.number_format = '0.0'
                c_req_pts.alignment = Alignment(horizontal='right', vertical='center')

                c_rind_pct = ws.cell(row=row_idx, column=11, value=item["reincIndPct"] / 100.0)
                c_rind_pct.number_format = '0.0%'
                c_rind_pct.alignment = Alignment(horizontal='right', vertical='center')

                c_rind_pts = ws.cell(row=row_idx, column=12, value=item["reincIndPts"])
                c_rind_pts.number_format = '0.0'
                c_rind_pts.alignment = Alignment(horizontal='right', vertical='center')

                c_perd_pct = ws.cell(row=row_idx, column=13, value=item["perdasPct"] / 100.0)
                c_perd_pct.number_format = '0.0%'
                c_perd_pct.alignment = Alignment(horizontal='right', vertical='center')

                c_perd_pts = ws.cell(row=row_idx, column=14, value=item["perdasPts"])
                c_perd_pts.number_format = '0.0'
                c_perd_pts.alignment = Alignment(horizontal='right', vertical='center')

                c_pec_pct = ws.cell(row=row_idx, column=15, value=item["pecasPct"] / 100.0)
                c_pec_pct.number_format = '0.0%'
                c_pec_pct.alignment = Alignment(horizontal='right', vertical='center')

                c_pec_pts = ws.cell(row=row_idx, column=16, value=item["pecasPts"])
                c_pec_pts.number_format = '0.0'
                c_pec_pts.alignment = Alignment(horizontal='right', vertical='center')

                c_vol = ws.cell(row=row_idx, column=17, value=item["chamados"])
                c_vol.number_format = '#,##0'
                c_vol.alignment = Alignment(horizontal='right', vertical='center')

                c_total = ws.cell(row=row_idx, column=18, value=item["pontosTotal"])
                c_total.number_format = '0.0'
                c_total.font = Font(name='Calibri', size=10, bold=True)
                c_total.alignment = Alignment(horizontal='right', vertical='center')

                if is_aba_elegiveis:
                    c_premio = ws.cell(row=row_idx, column=19, value=item["premio"])
                    c_premio.number_format = '[$R$-pt-BR] #,##0.00'
                    c_premio.font = Font(name='Calibri', size=10, bold=True, color="047857")
                    c_premio.alignment = Alignment(horizontal='right', vertical='center')

                    c_faixa = ws.cell(row=row_idx, column=20, value=item["faixaPremio"])
                    c_faixa.font = Font(name='Calibri', size=9.5, bold=True)
                    c_faixa.alignment = Alignment(horizontal='center', vertical='center')
                else:
                    c_status = ws.cell(row=row_idx, column=19, value=item["status"])
                    c_status.font = Font(name='Calibri', size=9.5, bold=True, color=GREEN_TEXT if item["elegivel"] else ROSE_TEXT)
                    c_status.fill = PatternFill(start_color=GREEN_BG if item["elegivel"] else ROSE_BG, end_color=GREEN_BG if item["elegivel"] else ROSE_BG, fill_type='solid')
                    c_status.alignment = Alignment(horizontal='center', vertical='center')

                    c_premio = ws.cell(row=row_idx, column=20, value=item["premio"])
                    c_premio.number_format = '[$R$-pt-BR] #,##0.00'
                    c_premio.font = Font(name='Calibri', size=10, bold=True if item["premio"] > 0 else False, color="047857" if item["premio"] > 0 else "64748B")
                    c_premio.alignment = Alignment(horizontal='right', vertical='center')

                    c_motivo = ws.cell(row=row_idx, column=21, value=item["motivo"])
                    c_motivo.alignment = Alignment(horizontal='left', vertical='center')

                # Aplica bordas e preenchimento zebra nas células da linha
                for c_idx in range(1, last_col_idx + 1):
                    cell = ws.cell(row=row_idx, column=c_idx)
                    cell.border = thin_border
                    if not (not is_aba_elegiveis and c_idx == 19):  # Preserva preenchimento de status
                        cell.fill = row_fill

                row_idx += 1

            # Ajuste dinâmico de largura de coluna
            for col in ws.columns:
                max_len = 0
                col_letter = get_column_letter(col[0].column)
                for cell in col:
                    if cell.row in (1, 2, 3, 4, 5):
                        continue
                    val_str = str(cell.value or '')
                    if len(val_str) > max_len:
                        max_len = len(val_str)
                ws.column_dimensions[col_letter].width = max(max_len + 4, 11)

        # Aba 1: Elegíveis & Premiação
        ws1 = wb.active
        ws1.title = "Elegíveis & Premiação"
        preencher_aba(ws1, elegiveis_recorte, is_aba_elegiveis=True)

        # Aba 2: Ranking Completo
        ws2 = wb.create_sheet(title="Ranking Completo")
        preencher_aba(ws2, recorte, is_aba_elegiveis=False)

        # 6. Gravação no buffer em memória e streaming de resposta
        stream = io.BytesIO()
        wb.save(stream)
        stream.seek(0)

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

@router.get("/dashboard/tecnico/{id_tecnico}/pecas")
def get_tecnico_pecas(
    id_tecnico: int,
    mesAno: Optional[str] = Query(None),
    equipe: Optional[str] = Query(None),
    idSupervisor: Optional[int] = Query(None),
    segmento: Optional[str] = Query(None)
):
    with get_db_cursor() as cur:
        nome_tecnico = None
        if id_tecnico > 0:
            cur.execute("SELECT nome_completo FROM tb_tecnico WHERE id_tecnico = %s LIMIT 1;", (id_tecnico,))
            t = cur.fetchone()
            nome_tecnico = t["nome_completo"] if t else None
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
            AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%%ORÇAMENTO%%'
            AND UPPER(COALESCE(p.equipamento, '')) IN ('NOTEBOOK', 'DESKTOP')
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
        if nome_tecnico:
            sql += " AND UPPER(TRIM(p.tecnico_nome)) LIKE UPPER(TRIM(%s)) || '%%'"
            params.append(nome_tecnico)
        elif equipe_cts:
            sql += " AND COALESCE(ch.assistencia_centro_trabalho, c.assistencia_centro_trabalho, p.ct) = ANY(%s)"
            params.append(equipe_cts)
        elif sup_id:
            if sup_cts:
                sql += " AND COALESCE(ch.assistencia_centro_trabalho, c.assistencia_centro_trabalho, p.ct) = ANY(%s)"
                params.append(sup_cts)
            else:
                sql += " AND 1=0"

        if segmento == 'Gov':
            sql += " AND (UPPER(COALESCE(p.segmento, '')) LIKE '%%GOV%%' OR p.projeto LIKE 'H3-%%' OR c.projeto LIKE 'H3-%%')"
        elif segmento == 'Corp':
            sql += " AND NOT (UPPER(COALESCE(p.segmento, '')) LIKE '%%GOV%%' OR p.projeto LIKE 'H3-%%' OR c.projeto LIKE 'H3-%%')"

        mes_filtro = (mesAno or "").strip().lower()
        if "jul" in mes_filtro or "2026-07" in mes_filtro or mes_filtro == "7":
            sql += " AND TO_CHAR(p.ft, 'YYYY-MM') = '2026-07'"
        elif "ago" in mes_filtro or "2026-08" in mes_filtro or mes_filtro == "8":
            sql += " AND TO_CHAR(p.ft, 'YYYY-MM') = '2026-08'"
        elif "set" in mes_filtro or "2026-09" in mes_filtro or mes_filtro == "9":
            sql += " AND TO_CHAR(p.ft, 'YYYY-MM') = '2026-09'"
        elif "out" in mes_filtro or "2026-10" in mes_filtro or mes_filtro == "10":
            sql += " AND TO_CHAR(p.ft, 'YYYY-MM') = '2026-10'"
        else:
            cur.execute("SELECT data_inicio, data_fim FROM tb_campanha WHERE ativa = true ORDER BY id_campanha DESC LIMIT 1;")
            camp = cur.fetchone()
            if camp and camp.get("data_inicio") and camp.get("data_fim"):
                sql += " AND p.ft >= %s AND p.ft <= %s"
                params.extend([datetime.combine(camp["data_inicio"], datetime.min.time()),
                               datetime.combine(camp["data_fim"], datetime.max.time())])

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
                WHERE UPPER(COALESCE(ch.tipo, '')) = 'ATENDIMENTO ON SITE'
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
                AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%%ORÇAMENTO%%'
                AND UPPER(COALESCE(p.tipo_equipamento, '')) IN ('NOTEBOOK', 'DESKTOP')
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
            if nome_tecnico:
                sql_fb += " AND UPPER(TRIM(p.tecnico_nome)) LIKE UPPER(TRIM(%s)) || '%%'"
                params_fb.append(nome_tecnico)
            elif equipe_cts:
                sql_fb += " AND COALESCE(ch.assistencia_centro_trabalho, c.assistencia_centro_trabalho) = ANY(%s)"
                params_fb.append(equipe_cts)
            elif sup_id:
                if sup_cts:
                    sql_fb += " AND COALESCE(ch.assistencia_centro_trabalho, c.assistencia_centro_trabalho) = ANY(%s)"
                    params_fb.append(sup_cts)
                else:
                    sql_fb += " AND 1=0"

            if segmento == 'Gov':
                sql_fb += " AND (UPPER(COALESCE(ch.gp_segmento, '')) LIKE '%%GOV%%' OR UPPER(COALESCE(ch.projeto, '')) LIKE 'H3-%%' OR UPPER(COALESCE(c.projeto, '')) LIKE 'H3-%%')"
            elif segmento == 'Corp':
                sql_fb += " AND NOT (UPPER(COALESCE(ch.gp_segmento, '')) LIKE '%%GOV%%' OR UPPER(COALESCE(ch.projeto, '')) LIKE 'H3-%%' OR UPPER(COALESCE(c.projeto, '')) LIKE 'H3-%%')"

            if "jul" in mes_filtro or "2026-07" in mes_filtro or mes_filtro == "7":
                sql_fb += " AND TO_CHAR(p.ft, 'YYYY-MM') = '2026-07'"
            elif "ago" in mes_filtro or "2026-08" in mes_filtro or mes_filtro == "8":
                sql_fb += " AND TO_CHAR(p.ft, 'YYYY-MM') = '2026-08'"
            elif "set" in mes_filtro or "2026-09" in mes_filtro or mes_filtro == "9":
                sql_fb += " AND TO_CHAR(p.ft, 'YYYY-MM') = '2026-09'"
            elif "out" in mes_filtro or "2026-10" in mes_filtro or mes_filtro == "10":
                sql_fb += " AND TO_CHAR(p.ft, 'YYYY-MM') = '2026-10'"
            else:
                cur.execute("SELECT data_inicio, data_fim FROM tb_campanha WHERE ativa = true ORDER BY id_campanha DESC LIMIT 1;")
                camp = cur.fetchone()
                if camp and camp.get("data_inicio") and camp.get("data_fim"):
                    sql_fb += " AND p.ft >= %s AND p.ft <= %s"
                    params_fb.extend([datetime.combine(camp["data_inicio"], datetime.min.time()),
                                      datetime.combine(camp["data_fim"], datetime.max.time())])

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
        if id_tecnico > 0:
            cur.execute("SELECT nome_completo FROM tb_tecnico WHERE id_tecnico = %s LIMIT 1;", (id_tecnico,))
            t = cur.fetchone()
            nome_tecnico = t["nome_completo"] if t else None

            # Prioriza a base de lotação principal
            cur.execute("SELECT ct_codigo FROM tb_tecnico_base WHERE id_tecnico = %s AND ct_codigo IS NOT NULL LIMIT 1;", (id_tecnico,))
            row_tec = cur.fetchone()
            if row_tec and row_tec.get("ct_codigo"):
                ct_list = [row_tec["ct_codigo"]]

            if not ct_list and nome_tecnico:
                cur.execute("""
                    SELECT assistencia_centro_trabalho 
                    FROM tb_chamado 
                    WHERE id_tecnico = %s OR UPPER(TRIM(tecnico_nome)) = UPPER(TRIM(%s))
                    GROUP BY assistencia_centro_trabalho 
                    ORDER BY count(*) DESC LIMIT 1;
                """, (id_tecnico, nome_tecnico))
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
            if tipo_str == "individual" and id_tecnico > 0 and nome_tecnico:
                csla_conds.append("UPPER(TRIM(tecnico_nome)) = UPPER(TRIM(%s))")
                csla_params.append(nome_tecnico)
                if ct_list:
                    csla_conds.append("ct_codigo = ANY(%s)")
                    csla_params.append(ct_list)
            else:
                if ct_list:
                    csla_conds.append("ct_codigo = ANY(%s)")
                    csla_params.append(ct_list)
                elif sup_id and not equipe_val:
                    csla_conds.append("1=0")
                elif id_tecnico > 0 and nome_tecnico:
                    csla_conds.append("UPPER(TRIM(tecnico_nome)) = UPPER(TRIM(%s))")
                    csla_params.append(nome_tecnico)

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

        if tipo_str == "individual" and id_tecnico > 0 and nome_tecnico:
            where_conds_c.append("(c.id_tecnico = %s OR UPPER(TRIM(c.tecnico_nome)) = UPPER(TRIM(%s)))")
            p_c.extend([id_tecnico, nome_tecnico])
            where_conds_ch.append("UPPER(TRIM(ch.tecnico_nome)) = UPPER(TRIM(%s))")
            p_ch.append(nome_tecnico)
        else:
            if ct_list:
                where_conds_c.append("c.assistencia_centro_trabalho = ANY(%s)")
                p_c.append(ct_list)
                where_conds_ch.append("ch.assistencia_centro_trabalho = ANY(%s)")
                p_ch.append(ct_list)
            elif sup_id and not equipe_val:
                where_conds_c.append("1=0")
                where_conds_ch.append("1=0")
            elif id_tecnico > 0 and nome_tecnico:
                where_conds_c.append("(c.id_tecnico = %s OR UPPER(TRIM(c.tecnico_nome)) = UPPER(TRIM(%s)))")
                p_c.extend([id_tecnico, nome_tecnico])
                where_conds_ch.append("UPPER(TRIM(ch.tecnico_nome)) = UPPER(TRIM(%s))")
                p_ch.append(nome_tecnico)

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

        if id_tecnico > 0:
            cur.execute("""
                SELECT t.nome_completo, t.id_supervisor, s.nome_completo as sup_nome 
                FROM tb_tecnico t 
                LEFT JOIN tb_supervisor s ON s.id_supervisor = t.id_supervisor 
                WHERE t.id_tecnico = %s LIMIT 1;
            """, (id_tecnico,))
            t = cur.fetchone()
            nome_tec = t["nome_completo"] if t else ""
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
                cur.execute("""
                    SELECT c.assistencia_centro_trabalho as ct_codigo, b.nome_atp, b.cidade, b.uf, b.atp_resumidas, b.supervisor
                    FROM tb_chamado c
                    LEFT JOIN tb_base_atp b ON b.ct_codigo = c.assistencia_centro_trabalho
                    WHERE c.id_tecnico = %s OR UPPER(TRIM(c.tecnico_nome)) = UPPER(TRIM(%s))
                    GROUP BY c.assistencia_centro_trabalho, b.nome_atp, b.cidade, b.uf, b.atp_resumidas, b.supervisor
                    ORDER BY count(*) DESC LIMIT 1;
                """, (id_tecnico, nome_tec))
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
                WHERE tipo_atp IN ('FILIAL SP', 'FILIAL MG', 'PRÓPRIA SEM SP')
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

        def _calc_segmentos_from_chamados_sla(ct_filter: Optional[List[str]], tec_filter: Optional[str]):
            conds = [
                "ft >= %s AND ft <= %s"
            ]
            p: List[Any] = [d_ini, d_fim]
            if ct_filter:
                conds.append("ct_codigo = ANY(%s)")
                p.append(ct_filter)
            if tec_filter:
                conds.append("UPPER(TRIM(tecnico_nome)) = UPPER(TRIM(%s))")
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
        if id_tecnico > 0 and nome_tec:
            if has_chamados_sla:
                res_indiv_base = _calc_segmentos_from_chamados_sla(ct_list if ct_list else None, nome_tec) if ct_list else None
                if res_indiv_base and res_indiv_base["total"]["totalChamados"] > 0:
                    res_indiv = res_indiv_base
                else:
                    res_indiv = _calc_segmentos_from_chamados_sla(None, nome_tec)
            
            # Se chamados_sla não tiver registros para este técnico, faz fallback para tb_chamado
            if not res_indiv or res_indiv["total"]["totalChamados"] == 0:
                res_indiv = _calc_segmentos(
                    "(c.id_tecnico = %s OR UPPER(TRIM(c.tecnico_nome)) = UPPER(TRIM(%s)))",
                    [id_tecnico, nome_tec]
                )

        # 2. Dados de Equipe (Base ATP / Operação)
        if ct_list:
            if has_chamados_sla:
                res_equipe = _calc_segmentos_from_chamados_sla(ct_list, None)
            else:
                res_equipe = _calc_segmentos("c.assistencia_centro_trabalho = ANY(%s)", [ct_list])
            
            # Se chamados_sla não tiver registros para este centro de trabalho, faz fallback para tb_chamado
            if not res_equipe or res_equipe["total"]["totalChamados"] == 0:
                res_equipe = _calc_segmentos("c.assistencia_centro_trabalho = ANY(%s)", [ct_list])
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
            cur.execute("SELECT nome_completo FROM tb_tecnico WHERE id_tecnico = %s LIMIT 1;", (id_tecnico,))
            t = cur.fetchone()
            nome_tec = t["nome_completo"] if t else ""
            where_conds.append("(c.id_tecnico = %s OR UPPER(TRIM(c.tecnico_nome)) = UPPER(TRIM(%s)))")
            params.extend([id_tecnico, nome_tec])
        else:
            sup_id = safe_int(idSupervisor)
            cts = resolver_ct_codigos_perdas(cur, equipe_input=equipe, id_tecnico=id_tecnico, id_supervisor=sup_id)
            if cts:
                where_conds.append("c.assistencia_centro_trabalho = ANY(%s)")
                params.append(cts)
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
            cur.execute("SELECT nome_completo FROM tb_tecnico WHERE id_tecnico = %s LIMIT 1;", (id_tecnico,))
            t = cur.fetchone()
            nome_tec = t["nome_completo"] if t else ""
            where_conds.append("(c.id_tecnico = %s OR UPPER(TRIM(c.tecnico_nome)) = UPPER(TRIM(%s)))")
            params.extend([id_tecnico, nome_tec])
        else:
            sup_id = safe_int(idSupervisor)
            cts = resolver_ct_codigos_perdas(cur, equipe_input=equipe, id_tecnico=id_tecnico, id_supervisor=sup_id)
            if cts:
                where_conds.append("c.assistencia_centro_trabalho = ANY(%s)")
                params.append(cts)
            elif sup_id:
                where_conds.append("1=0")

        cur_monday = (d_ini - timedelta(days=d_ini.weekday())).date()
        fim_date = d_fim.date()
        semanas_dict = {}
        sem_num = 1
        while cur_monday <= fim_date:
            semanas_dict[cur_monday] = {"label": f"Sem {sem_num}", "value": 0}
            cur_monday += timedelta(days=7)
            sem_num += 1

        where_clause = " AND ".join(where_conds)
        cur.execute(f"""
            SELECT date_trunc('week', c.ft)::date AS semana_inicio, COUNT(*) AS qtd
            FROM tb_chamado c
            WHERE {where_clause}
            GROUP BY semana_inicio
            ORDER BY semana_inicio ASC;
        """, tuple(params))
        rows = cur.fetchall()

        for r in rows:
            sem_data = r.get("semana_inicio")
            if sem_data:
                key = sem_data.date() if isinstance(sem_data, datetime) else sem_data
                if isinstance(key, str):
                    try:
                        key = datetime.strptime(key[:10], "%Y-%m-%d").date()
                    except Exception:
                        pass
                if key in semanas_dict:
                    semanas_dict[key]["value"] = int(r["qtd"] or 0)

        result = list(semanas_dict.values())
        while len(result) < 4:
            result.append({
                "label": f"Sem {len(result) + 1}",
                "value": 0
            })

        return result

@router.get("/dashboard/tecnico/{id_tecnico}/reincidentes-semanais")
def get_tecnico_reincidentes_semanais(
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
        if id_tecnico > 0:
            cur.execute("SELECT nome_completo, matricula FROM tb_tecnico WHERE id_tecnico = %s LIMIT 1;", (id_tecnico,))
            t = cur.fetchone()
            nome_tec = (t["nome_completo"] if t and t.get("nome_completo") else "").strip()
            mat_tec = (t["matricula"] if t and t.get("matricula") else "").strip()
            if mat_tec:
                where_conds.append("(UPPER(TRIM(r.tecnico_nome_anterior)) = UPPER(TRIM(%s)) OR UPPER(TRIM(r.tecnico_nome_anterior)) = UPPER(TRIM(%s)))")
                params.extend([nome_tec, mat_tec])
            else:
                where_conds.append("UPPER(TRIM(r.tecnico_nome_anterior)) = UPPER(TRIM(%s))")
                params.append(nome_tec)
        elif equipe_val:
            cts_polo = resolver_cts_equipe(cur, equipe_val)
            where_conds.append("r.ct_anterior = ANY(%s)")
            params.append(cts_polo)
        elif sup_id:
            cts_sup = resolver_cts_supervisor(cur, sup_id)
            if cts_sup:
                where_conds.append("r.ct_anterior = ANY(%s)")
                params.append(cts_sup)
            else:
                where_conds.append("1=0")
        else:
            where_conds.append("r.ct_anterior IN (SELECT ct_codigo FROM tb_base_atp WHERE tipo_atp IN ('FILIAL SP', 'FILIAL MG', 'PRÓPRIA SEM SP') AND COALESCE(ativa, true) = true)")

        cur_monday = (d_ini - timedelta(days=d_ini.weekday())).date()
        fim_date = d_fim.date()
        semanas_dict = {}
        sem_num = 1
        while cur_monday <= fim_date:
            semanas_dict[cur_monday] = {"label": f"Sem {sem_num}", "value": 0}
            cur_monday += timedelta(days=7)
            sem_num += 1

        where_clause = " AND ".join(where_conds)
        cur.execute(f"""
            SELECT date_trunc('week', COALESCE(r.encerramento_rrc, r.ft_rrc))::date AS semana_inicio, COUNT(*) AS qtd
            FROM reincidentes r
            WHERE {where_clause}
            GROUP BY semana_inicio
            ORDER BY semana_inicio ASC;
        """, tuple(params))
        rows = cur.fetchall()

        for r in rows:
            sem_data = r.get("semana_inicio")
            if sem_data:
                key = sem_data.date() if isinstance(sem_data, datetime) else sem_data
                if isinstance(key, str):
                    try:
                        key = datetime.strptime(key[:10], "%Y-%m-%d").date()
                    except Exception:
                        pass
                if key in semanas_dict:
                    semanas_dict[key]["value"] = int(r["qtd"] or 0)

        result = list(semanas_dict.values())
        while len(result) < 4:
            result.append({
                "label": f"Sem {len(result) + 1}",
                "value": 0
            })

        return result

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
            "UPPER(COALESCE(p.acao, '')) NOT LIKE '%%ORÇAMENTO%%'",
            "UPPER(COALESCE(p.acao, '')) NOT LIKE '%%A028%%'",
            "UPPER(COALESCE(p.acao, '')) NOT LIKE '%%RMDF%%'",
            "UPPER(COALESCE(p.equipamento, '')) IN ('NOTEBOOK', 'DESKTOP')",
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
            cur.execute("SELECT nome_completo, matricula FROM tb_tecnico WHERE id_tecnico = %s LIMIT 1;", (id_tecnico,))
            t = cur.fetchone()
            nome_tec = (t["nome_completo"] if t and t.get("nome_completo") else "").strip()
            ch_conds.append("(c.id_tecnico = %s OR UPPER(TRIM(c.tecnico_nome)) = UPPER(TRIM(%s)))")
            ch_params.extend([id_tecnico, nome_tec])
            pecas_conds.append("UPPER(TRIM(p.tecnico_nome)) = UPPER(TRIM(%s))")
            pecas_conds.append("p.chamado IN (SELECT chamado::text FROM tb_chamado WHERE (id_tecnico = %s OR UPPER(TRIM(tecnico_nome)) = UPPER(TRIM(%s))) AND NOT COALESCE(is_urna, false))")
            pecas_params.extend([nome_tec, id_tecnico, nome_tec])
        elif cts_polo:
            ch_conds.append("c.assistencia_centro_trabalho = ANY(%s)")
            ch_params.append(cts_polo)
            pecas_conds.append("COALESCE(p.ct, ch.assistencia_centro_trabalho, c.assistencia_centro_trabalho) = ANY(%s)")
            pecas_params.append(cts_polo)
        elif sup_id:
            if cts_sup:
                ch_conds.append("c.assistencia_centro_trabalho = ANY(%s)")
                ch_params.append(cts_sup)
                pecas_conds.append("COALESCE(p.ct, ch.assistencia_centro_trabalho, c.assistencia_centro_trabalho) = ANY(%s)")
                pecas_params.append(cts_sup)
            else:
                ch_conds.append("1=0")
                pecas_conds.append("1=0")
        else:
            ch_conds.append("c.assistencia_centro_trabalho IN (SELECT ct_codigo FROM tb_base_atp WHERE tipo_atp IN ('FILIAL SP', 'FILIAL MG', 'PRÓPRIA SEM SP') AND COALESCE(ativa, true) = true)")
            pecas_conds.append("COALESCE(p.ct, ch.assistencia_centro_trabalho, c.assistencia_centro_trabalho) IN (SELECT ct_codigo FROM tb_base_atp WHERE tipo_atp IN ('FILIAL SP', 'FILIAL MG', 'PRÓPRIA SEM SP') AND COALESCE(ativa, true) = true)")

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
                "UPPER(COALESCE(ch.tipo, '')) = 'ATENDIMENTO ON SITE'",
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
                "UPPER(COALESCE(p.acao, '')) NOT LIKE '%%ORÇAMENTO%%'",
                "UPPER(COALESCE(p.acao, '')) NOT LIKE '%%A028%%'",
                "UPPER(COALESCE(p.acao, '')) NOT LIKE '%%RMDF%%'",
                "UPPER(COALESCE(p.tipo_equipamento, '')) IN ('NOTEBOOK', 'DESKTOP')",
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

            if id_tecnico > 0 and nome_tec:
                pecas_real_conds.append("UPPER(TRIM(p.tecnico_nome)) LIKE UPPER(TRIM(%s)) || '%%'")
                pecas_real_params.append(nome_tec)
            elif cts_polo:
                pecas_real_conds.append("COALESCE(ch.assistencia_centro_trabalho, c.assistencia_centro_trabalho) = ANY(%s)")
                pecas_real_params.append(cts_polo)
            elif sup_id:
                if cts_sup:
                    pecas_real_conds.append("COALESCE(ch.assistencia_centro_trabalho, c.assistencia_centro_trabalho) = ANY(%s)")
                    pecas_real_params.append(cts_sup)
                else:
                    pecas_real_conds.append("1=0")
            else:
                pecas_real_conds.append("""COALESCE(ch.assistencia_centro_trabalho, c.assistencia_centro_trabalho) IN (
                    SELECT ct_codigo FROM tb_base_atp 
                    WHERE tipo_atp IN ('FILIAL SP', 'FILIAL MG', 'PRÓPRIA SEM SP')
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
    idSupervisor: Optional[int] = Query(None)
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

        if id_tecnico > 0:
            cur.execute("SELECT nome_completo, matricula FROM tb_tecnico WHERE id_tecnico = %s LIMIT 1;", (id_tecnico,))
            t = cur.fetchone()
            nome_tec = t["nome_completo"] if t else ""
            mat_tec = t["matricula"] if t else ""
            where_conds.append("(UPPER(TRIM(r.tecnico_nome_anterior)) = UPPER(TRIM(%s)) OR UPPER(TRIM(r.tecnico_nome_anterior)) = UPPER(TRIM(%s)))")
            params.extend([nome_tec, mat_tec])
        elif equipe_val:
            cts_polo = resolver_cts_equipe(cur, equipe_val)
            where_conds.append("r.ct_anterior = ANY(%s)")
            params.append(cts_polo)
        elif sup_id:
            cts = resolver_cts_supervisor(cur, sup_id)
            if cts:
                where_conds.append("r.ct_anterior = ANY(%s)")
                params.append(cts)
            else:
                cur.execute("SELECT nome_completo, matricula FROM tb_tecnico WHERE id_supervisor = %s OR id_supervisor_emprestimo = %s;", (sup_id, sup_id))
                tec_rows = cur.fetchall()
                nomes_tecs = [r["nome_completo"].strip().upper() for r in tec_rows if r.get("nome_completo")]
                if nomes_tecs:
                    where_conds.append("UPPER(TRIM(r.tecnico_nome_anterior)) = ANY(%s)")
                    params.append(nomes_tecs)
                else:
                    where_conds.append("1=0")
        else:
            where_conds.append("r.ct_anterior IN (SELECT ct_codigo FROM tb_base_atp WHERE tipo_atp IN ('FILIAL SP', 'FILIAL MG', 'PRÓPRIA SEM SP') AND COALESCE(ativa, true) = true)")

        sql = f"""
            SELECT 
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
            ORDER BY r.ft_rrc DESC;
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
            cur.execute("SELECT nome_completo FROM tb_tecnico WHERE id_tecnico = %s LIMIT 1;", (id_tecnico,))
            t = cur.fetchone()
            nome_tecnico = t["nome_completo"] if t else ""
            tec_conds.append("(c.id_tecnico = %s OR UPPER(TRIM(c.tecnico_nome)) = UPPER(TRIM(%s)))")
            base_params.extend([id_tecnico, nome_tecnico])
        elif equipe_val:
            cts_polo = resolver_cts_equipe(cur, equipe_val)
            tec_conds.append("c.assistencia_centro_trabalho = ANY(%s)")
            base_params.append(cts_polo)
        elif sup_id:
            cts_sup = resolver_cts_supervisor(cur, sup_id)
            if cts_sup:
                tec_conds.append("c.assistencia_centro_trabalho = ANY(%s)")
                base_params.append(cts_sup)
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

@router.get("/dashboard/chamados-sem-tecnico")
def get_chamados_sem_tecnico(mesAno: Optional[str] = Query(None), idSupervisor: Optional[int] = Query(None)):
    with get_db_cursor() as cur:
        sql = """
            SELECT 
                COALESCE(b.uf, 'OUTROS') AS uf,
                COALESCE(b.atp_resumidas, b.nome_atp, 'BASE INDEFINIDA') AS atp_nome,
                c.assistencia_centro_trabalho AS ct_codigo,
                COUNT(*) AS total_chamados,
                COUNT(*) FILTER (WHERE UPPER(TRIM(c.sla_status)) = 'DENTRO') AS dentro_sla,
                COUNT(*) FILTER (WHERE UPPER(TRIM(c.sla_status)) = 'FORA') AS fora_sla,
                ROUND((COUNT(*) FILTER (WHERE UPPER(TRIM(c.sla_status)) = 'DENTRO')::numeric / NULLIF(COUNT(*), 0)::numeric) * 100, 1) AS perc_sla
            FROM tb_chamado c
            LEFT JOIN tb_base_atp b ON b.ct_codigo = c.assistencia_centro_trabalho
            WHERE (
                c.tecnico_nome IS NULL 
                OR TRIM(c.tecnico_nome) = '' 
                OR UPPER(TRIM(c.tecnico_nome)) IN ('NÃO DEFINIDO', 'NAO DEFINIDO', 'SEM TECNICO', 'SEM TÉCNICO', 'PENDENTE')
            )
        """
        params = []
        sup_id = safe_int(idSupervisor)
        if sup_id:
            cts_sup = resolver_cts_supervisor(cur, sup_id)
            if cts_sup:
                sql += " AND c.assistencia_centro_trabalho = ANY(%s)"
                params.append(cts_sup)
            else:
                sql += " AND 1=0"

        mes_filtro = (mesAno or "").strip().lower()
        if "jul" in mes_filtro or "2026-07" in mes_filtro or mes_filtro == "7":
            sql += " AND TO_CHAR(c.ft, 'YYYY-MM') = '2026-07'"
        elif "ago" in mes_filtro or "2026-08" in mes_filtro or mes_filtro == "8":
            sql += " AND TO_CHAR(c.ft, 'YYYY-MM') = '2026-08'"
        else:
            cur.execute("SELECT data_inicio, data_fim FROM tb_campanha WHERE ativa = true ORDER BY id_campanha DESC LIMIT 1;")
            camp = cur.fetchone()
            if camp and camp.get("data_inicio") and camp.get("data_fim"):
                sql += " AND c.ft >= %s AND c.ft <= %s"
                params.extend([datetime.combine(camp["data_inicio"], datetime.min.time()),
                               datetime.combine(camp["data_fim"], datetime.max.time())])

        sql += """
            GROUP BY b.uf, b.atp_resumidas, b.nome_atp, c.assistencia_centro_trabalho
            ORDER BY total_chamados DESC;
        """
        cur.execute(sql, tuple(params))
        regioes = cur.fetchall()

        total_geral = sum(r["total_chamados"] for r in regioes)
        total_bases = len(regioes)

        return {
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
                    "percSla": float(r["perc_sla"] or 0)
                }
                for r in regioes
            ],
            "chamados": []
        }
