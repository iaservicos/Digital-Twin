import time
import calendar
import unicodedata
from datetime import datetime, date
from typing import Dict, Any, List, Optional, Tuple
from contextlib import contextmanager

try:
    import psycopg
    from psycopg.rows import dict_row
    _USE_PSYCOPG3 = True
except ImportError:
    try:
        import psycopg2 as psycopg
        from psycopg2.extras import RealDictCursor as dict_row
        _USE_PSYCOPG3 = False
    except ImportError:
        psycopg = None
        dict_row = None
        _USE_PSYCOPG3 = False

@contextmanager
def _get_dict_cursor(conn):
    """Context manager universal para cursores que retornam dict, compatível com psycopg3 e psycopg2."""
    if conn.__class__.__module__.startswith("psycopg2"):
        from psycopg2.extras import RealDictCursor
        cur = conn.cursor(cursor_factory=RealDictCursor)
    elif _USE_PSYCOPG3:
        cur = conn.cursor(row_factory=dict_row)
    else:
        from psycopg2.extras import RealDictCursor
        cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        yield cur
    finally:
        cur.close()


try:
    from backend_python.connectors.postgres_client import PostgreSQLClient
except ImportError:
    try:
        from connectors.postgres_client import PostgreSQLClient
    except ImportError:
        try:
            from api.connectors.postgres_client import PostgreSQLClient
        except ImportError:
            from src.connectors.postgres_client import PostgreSQLClient

class CalculoPontuacaoService:
    """
    Motor Analítico Modular do Programa Brilha+.
    Cada indicador (KPI) é processado por um método independente e isolado (Single Responsibility).
    Zero dependências de arquivos Excel ou valores fixados.
    """

    REGEX_PECAS_ESTRUTURAIS_NAO_ELEGIVEIS = (
        r"(TAMPA|COVER|MOLDURA|BEZEL|CARCACA|CARCAÇA|PALMREST|GABINETE|"
        r"TOP CASE|BOTTOM CASE|DOBRADIC|DOBRADIÇ|HINGE|BRACKET|CADDY|GAVETA|"
        r"TECLAD|BOTAO|BOTÃO|ADESIV|\mADES|\mCABO\M|\mCABLE\M|\mFLAT\M|SUPORTE)"
    )

    MAPA_CT_PROPRIO_DF_GO = {
        "7004721": "7004722",
        "8788600": "8788601",
    }
    TECNICOS_VOLANTES_PROPRIOS_DF_GO = (
        "ALEXANDRE DO NASCIMENTO FOGACA",
    )
    ALIASES_CT_EQUIPE = {
        "2791040": ["SP"],
        "2791005": ["PR"],
        "2791006": ["MG"],
        "8788160": ["BA"],
        "89001630": ["RJ"],
        "89009670": ["SC"],
        "7812231": ["RS"],
        "89007090": ["PE"],
        "89009780": ["PE"],
        "89007091": ["AL"],
        "7004722": ["DF"],
        "8788601": ["GO"],
        "89009100": ["PB"],
        "89009160": ["RN"],
        "89009511": ["MT"],
        "89000940": ["CE"],
        "89001910": ["RO"],
        "89001911": ["AC"],
        "89000650": ["AM"],
        "89000651": ["AP"],
        "89009120": ["TO"],
    }

    @classmethod
    def _aplicar_aliases_equipe(cls, resultado: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        """Sincroniza chaves por CT numérico e sigla da Base ATP no resultado de equipe."""
        for ct_key, alias_list in cls.ALIASES_CT_EQUIPE.items():
            for al in alias_list:
                if al in resultado and ct_key not in resultado:
                    resultado[ct_key] = resultado[al]
                elif ct_key in resultado and al not in resultado:
                    resultado[al] = resultado[ct_key]
        return resultado

    def __init__(self, postgres_client=None):
        self.pg_client = postgres_client or PostgreSQLClient()

    # =========================================================================
    # HELPERS
    # =========================================================================
    @staticmethod
    def _sql_norm_nome(col_expr: str) -> str:
        """Expressão SQL para normalizar nomes (maiúsculas, trim e remoção de acentos)."""
        return f"TRANSLATE(UPPER(TRIM(COALESCE({col_expr}, ''))), 'ÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜÇÑÝ', 'AAAAAEEEEIIIIOOOOOUUUUCNY')"

    @classmethod
    def _sql_condicao_tecnico_proprio(cls, col_tecnico: str) -> str:
        """Identifica técnicos próprios Positivo (ativos, inativos ou volantes DF/GO)."""
        norm_src = cls._sql_norm_nome(col_tecnico)
        norm_col_nome = cls._sql_norm_nome("col.nome_completo")
        norm_col_db = cls._sql_norm_nome("col.nome_databricks")
        volantes_sql = ", ".join(f"'{n}'" for n in cls.TECNICOS_VOLANTES_PROPRIOS_DF_GO)
        return (
            f"({norm_src} != '' AND ({norm_src} IN ({volantes_sql}) OR EXISTS ("
            f"SELECT 1 FROM tb_colaborador col "
            f"WHERE COALESCE(col.tipo_contrato, 'proprio') IN ('proprio', 'temporario') "
            f"AND ({norm_col_nome} = {norm_src} OR (col.nome_databricks IS NOT NULL AND {norm_col_db} = {norm_src}))"
            f")))"
        )

    @classmethod
    def _sql_normalizar_ct_proprio(cls, col_ct: str, col_tecnico: str, col_data: str, col_uf: Optional[str] = None) -> str:
        """Separa CTs mistos de DF (7004721->7004722), GO (8788600->8788601) e AP (89009820->89000651)."""
        cond_tec = cls._sql_condicao_tecnico_proprio(col_tecnico)
        branches = " ".join(
            f"WHEN TRIM(COALESCE({col_ct}, '')) = '{ct_orig}' AND COALESCE({col_data}, '2026-11-01'::timestamp) >= '2026-11-01'::timestamp AND {cond_tec} THEN '{ct_dest}'"
            for ct_orig, ct_dest in cls.MAPA_CT_PROPRIO_DF_GO.items()
        )
        if col_uf:
            branches += (
                f" WHEN TRIM(COALESCE({col_ct}, '')) = '89009820'"
                f" AND UPPER(TRIM(COALESCE({col_uf}, ''))) = 'AP'"
                f" AND {cond_tec} THEN '89000651'"
            )
        return f"CASE {branches} ELSE {col_ct} END"
    @staticmethod
    def _norm_name(s: str) -> str:
        if not s:
            return ""
        s = str(s).strip().upper()
        return "".join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')
    @staticmethod
    def _safe_ratio(val: Any) -> float:
        if val is None:
            return 0.0
        try:
            f = float(val) / 100.0
            return round(min(1.0, max(0.0, f)), 4)
        except Exception:
            return 0.0

    @staticmethod
    def _normalizar_base(uf: str, atp_resumidas: str) -> str:
        uf_str = (uf or "").strip().upper()
        atp_str = (atp_resumidas or "").strip().upper()
        return atp_str or uf_str or "OUTROS"

    @classmethod
    def _sql_base_atp_expr(
        cls,
        ct_expr: str,
        uf_chamado_expr: str = "NULL",
        base_alias: str = "b",
        fallback_uf_expr: Optional[str] = None,
    ) -> str:
        """Resolve Base ATP independente por CT + UF do chamado, separando PE/AL, AM/AP e RO/AC."""
        uf_norm = f"UPPER(TRIM(COALESCE({uf_chamado_expr}, '')))"
        ct_clean = f"TRIM(COALESCE({ct_expr}, ''))"
        default_expr = (
            f"COALESCE(NULLIF(TRIM({base_alias}.atp_resumidas), ''), NULLIF(TRIM({base_alias}.uf), ''), NULLIF(UPPER(TRIM({fallback_uf_expr})), ''))"
            if fallback_uf_expr
            else f"COALESCE(NULLIF(TRIM({base_alias}.atp_resumidas), ''), NULLIF(TRIM({base_alias}.uf), ''))"
        )
        return (
            f"CASE "
            f"WHEN {ct_clean} = '89007091' OR ({ct_clean} IN ('89009780', '89007090') AND {uf_norm} = 'AL') THEN 'AL' "
            f"WHEN {ct_clean} IN ('89009780', '89007090') THEN 'PE' "
            f"WHEN {ct_clean} = '89000651' OR ({ct_clean} = '89000650' AND {uf_norm} = 'AP') THEN 'AP' "
            f"WHEN {ct_clean} = '89000650' THEN 'AM' "
            f"WHEN {ct_clean} = '89001911' OR ({ct_clean} = '89001910' AND {uf_norm} = 'AC') THEN 'AC' "
            f"WHEN {ct_clean} = '89001910' THEN 'RO' "
            f"ELSE {default_expr} "
            f"END"
        )

    # =========================================================================
    # 1. KPI 1: SLA DA EQUIPE (Peso: 35.0 pts)
    # =========================================================================
    def _calcular_sla_equipe(self, cur: Any, ano_mes_str: str) -> Dict[str, Dict[str, Any]]:
        """
        Calcula o SLA por Base ATP: Chamados com sla_status = 'DENTRO' / Total de Chamados da Base.
        Meta: >= 100% -> 35.0 pts | >= 90% -> 30.0 pts | < 90% -> 0.0 pts (Gatilho).
        Prioridade: se chamados_sla possuir registros para o mês com ct_codigo, calcula diretamente da tabela oficial de SLA.
        Fallback inteligente: se chamados_sla não tiver registros com ct_codigo para o mês, utiliza tb_chamado/chamados.
        """
        cur.execute(f"""
            SELECT COUNT(*) AS total
            FROM chamados_sla
            WHERE TO_CHAR(ft, 'YYYY-MM') = '{ano_mes_str}'
              AND ct_codigo IS NOT NULL;
        """)
        row_csla = cur.fetchone()
        cnt_val = row_csla["total"] if isinstance(row_csla, dict) else (row_csla[0] if row_csla else 0)
        has_chamados_sla = bool(cnt_val and cnt_val > 0)

        resultado = {}
        if has_chamados_sla:
            base_csla_expr = self._sql_base_atp_expr(
                "c.ct_codigo",
                "COALESCE(NULLIF(TRIM(tc.detentor_uf), ''), NULLIF(TRIM(ch.detentor_uf), ''), NULLIF(TRIM(c.cliente_uf), ''))",
                base_alias="b",
                fallback_uf_expr="c.atp_nome",
            )
            query = f"""
                SELECT 
                    {base_csla_expr} AS base_atp,
                    COUNT(*) AS total_chamados_base,
                    COUNT(*) FILTER (WHERE UPPER(TRIM(c.sla_status)) IN ('DENTRO', 'NO PRAZO')) AS chamados_dentro,
                    ROUND((COUNT(*) FILTER (WHERE UPPER(TRIM(c.sla_status)) IN ('DENTRO', 'NO PRAZO'))::numeric / NULLIF(COUNT(*), 0)::numeric) * 100, 2) AS perc_sla
                FROM chamados_sla c
                LEFT JOIN tb_chamado tc ON tc.chamado::text = c.chamado::text
                LEFT JOIN chamados ch ON ch.chamado = c.chamado::text
                LEFT JOIN (
                    SELECT DISTINCT ON (ct_codigo) ct_codigo, atp_resumidas, uf
                    FROM tb_base_atp
                ) b ON TRIM(COALESCE(c.ct_codigo, '')) = b.ct_codigo
                WHERE TO_CHAR(c.ft, 'YYYY-MM') = '{ano_mes_str}'
                  AND c.ct_codigo IS NOT NULL
                  AND NOT (UPPER(COALESCE(c.equipamento, '')) LIKE '%URNA%' OR UPPER(COALESCE(c.projeto, '')) IN ('H3-02956', 'H3-03509'))
                GROUP BY {base_csla_expr};
            """
            cur.execute(query)
            for row in cur.fetchall():
                atp = str((row["base_atp"] if isinstance(row, dict) else row[0]) or "").strip().upper()
                if not atp:
                    continue
                perc = float((row["perc_sla"] if isinstance(row, dict) else row[3]) or 0.0)
                tot = int((row["total_chamados_base"] if isinstance(row, dict) else row[1]) or 0)
                if perc >= 100.0:
                    pontos = 35.0
                elif perc >= 90.0:
                    pontos = 30.0
                else:
                    pontos = 0.0
                resultado[atp] = {
                    "perc_sla": perc,
                    "pontos_sla": pontos,
                    "total_chamados_base": tot
                }

            return self._aplicar_aliases_equipe(resultado)

        # Fallback para bases legadas
        cur.execute(f"""
            SELECT COUNT(*) AS total
            FROM tb_chamado
            WHERE TO_CHAR(ft, 'YYYY-MM') = '{ano_mes_str}'
              AND sla_status IS NOT NULL;
        """)
        row_sla = cur.fetchone()
        cnt_sla = row_sla["total"] if isinstance(row_sla, dict) else (row_sla[0] if row_sla else 0)
        has_tb_chamado_sla = bool(cnt_sla and cnt_sla > 0)
        table_sla = "tb_chamado" if has_tb_chamado_sla else "chamados"
        filtro_sla_urna = (
            "AND NOT COALESCE(c.is_urna, false) AND UPPER(COALESCE(c.projeto, '')) NOT IN ('H3-02956', 'H3-03509')"
            if has_tb_chamado_sla
            else "AND NOT (UPPER(COALESCE(c.tipo_equipamento, '')) LIKE '%URNA%' OR UPPER(COALESCE(c.projeto, '')) IN ('H3-02956', 'H3-03509'))"
        )
        ct_norm_sla = self._sql_normalizar_ct_proprio("c.assistencia_centro_trabalho", "c.tecnico_nome", "c.ft", "c.detentor_uf")
        base_sla_expr = self._sql_base_atp_expr(ct_norm_sla, "c.detentor_uf", base_alias="b")

        query = f"""
            SELECT 
                {base_sla_expr} AS base_atp,
                COUNT(*) AS total_chamados_base,
                COUNT(*) FILTER (WHERE UPPER(c.sla_status) = 'DENTRO') AS chamados_dentro,
                ROUND((COUNT(*) FILTER (WHERE UPPER(c.sla_status) = 'DENTRO')::numeric / NULLIF(COUNT(*), 0)::numeric) * 100, 2) AS perc_sla
            FROM {table_sla} c
            JOIN (
                SELECT DISTINCT ON (ct_codigo) ct_codigo, atp_resumidas, uf 
                FROM tb_base_atp
            ) b ON {ct_norm_sla} = b.ct_codigo
            WHERE TO_CHAR(c.ft, 'YYYY-MM') = '{ano_mes_str}'
              {filtro_sla_urna}
            GROUP BY {base_sla_expr};
        """
        cur.execute(query)
        resultado = {}
        for row in cur.fetchall():
            base = str((row["base_atp"] if isinstance(row, dict) else row[0]) or "").strip().upper()
            if not base:
                continue
            perc = float((row["perc_sla"] if isinstance(row, dict) else row[3]) or 0.0)
            tot = int((row["total_chamados_base"] if isinstance(row, dict) else row[1]) or 0)
            if perc >= 100.0:
                pontos = 35.0
            elif perc >= 90.0:
                pontos = 30.0
            else:
                pontos = 0.0
            resultado[base] = {
                "perc_sla": perc,
                "pontos_sla": pontos,
                "total_chamados_base": tot
            }
        return self._aplicar_aliases_equipe(resultado)

    def _calcular_sla_individual(self, cur: Any, ano_mes_str: str) -> Dict[str, Dict[str, Any]]:
        """
        Calcula o SLA individual do técnico a partir da Base DL (chamados_sla).
        """
        cur.execute(f"""
            SELECT 
                {self._sql_norm_nome("tecnico_nome")} AS tecnico_nome,
                COUNT(*) AS total_chamados_tec,
                COUNT(*) FILTER (WHERE UPPER(TRIM(sla_status)) IN ('DENTRO', 'NO PRAZO')) AS chamados_dentro
            FROM chamados_sla
            WHERE TO_CHAR(ft, 'YYYY-MM') = '{ano_mes_str}'
              AND tecnico_nome IS NOT NULL AND TRIM(tecnico_nome) != ''
              AND NOT (UPPER(COALESCE(equipamento, '')) LIKE '%URNA%' OR projeto IN ('H3-02956', 'H3-03509'))
            GROUP BY 1;
        """)
        agregado: Dict[str, Dict[str, int]] = {}
        for row in cur.fetchall():
            tec = row["tecnico_nome"] if isinstance(row, dict) else row[0]
            t_norm = self._norm_name(tec)
            if not t_norm:
                continue
            tot = int((row["total_chamados_tec"] if isinstance(row, dict) else row[1]) or 0)
            dentro = int((row["chamados_dentro"] if isinstance(row, dict) else row[2]) or 0)
            entry = agregado.setdefault(t_norm, {"tot": 0, "dentro": 0})
            entry["tot"] += tot
            entry["dentro"] += dentro

        resultado = {}
        for t_norm, entry in agregado.items():
            tot = entry["tot"]
            dentro = entry["dentro"]
            perc = round((dentro / tot * 100), 2) if tot > 0 else 0.0
            resultado[t_norm] = {
                "perc_sla_indiv": perc,
                "total_chamados_tec": tot,
                "chamados_dentro": dentro
            }
        return resultado

    # =========================================================================
    # 2. KPI 2: PERDAS / PERFORMANCE DA EQUIPE (Peso: 20.0 pts)
    # =========================================================================
    def _calcular_perdas_equipe(self, cur: Any, ano_mes_str: str) -> Dict[str, Dict[str, float]]:
        """
        Calcula as Perdas por Base ATP: 
        Chamados com 'PERFORMANCE FALHA GESTAO' ou 'TRANSFERENCIA ENTRE BASES' / Total de Chamados da Base.
        Meta: <= 1.0% -> 20.0 pts | <= 2.0% -> 15.0 pts | > 2.0% -> 0.0 pts.
        Exclui chamados de Urna Eletrônica (TSE) do numerador e do denominador.
        Fallback inteligente: se tb_chamado não tiver registros para o mês, utiliza chamados.
        """
        cur.execute(f"""
            SELECT COUNT(*) AS total
            FROM tb_chamado
            WHERE TO_CHAR(ft, 'YYYY-MM') = '{ano_mes_str}';
        """)
        row_p = cur.fetchone()
        has_tb_chamado_p = bool(row_p and (row_p["total"] or 0) > 0)
        table_p = "tb_chamado" if has_tb_chamado_p else "chamados"
        col_perda = (
            "c.classifica_chamado"
            if has_tb_chamado_p
            else "COALESCE(NULLIF(TRIM(c.classifica_chamado), ''), c.ocorrencia_chamado)"
        )
        col_equip = "c.equipamento" if has_tb_chamado_p else "c.tipo_equipamento"
        filtro_perda_urna = (
            "AND NOT COALESCE(c.is_urna, false) AND UPPER(COALESCE(c.projeto, '')) NOT IN ('H3-02956', 'H3-03509')"
            if has_tb_chamado_p
            else "AND NOT (UPPER(COALESCE(c.tipo_equipamento, '')) LIKE '%URNA%' OR UPPER(COALESCE(c.projeto, '')) IN ('H3-02956', 'H3-03509'))"
        )
        ct_norm_p = self._sql_normalizar_ct_proprio("c.assistencia_centro_trabalho", "c.tecnico_nome", "c.ft", "c.detentor_uf")
        # Diretriz Brilha+: SERVIDOR permanece no total da base, mas não contabiliza perda por falha de gestão
        cond_perda = (
            f"(UPPER(TRIM(COALESCE({col_perda}, ''))) IN ('PERFORMANCE FALHA GESTAO', 'TRANSFERENCIA ENTRE BASES') "
            f"AND NOT (UPPER(TRIM(COALESCE({col_perda}, ''))) = 'PERFORMANCE FALHA GESTAO' "
            f"AND UPPER(COALESCE({col_equip}, '')) LIKE '%SERVIDOR%'))"
        )

        base_perda_expr = self._sql_base_atp_expr(ct_norm_p, "c.detentor_uf", base_alias="b")

        query = f"""
            SELECT 
                {base_perda_expr} AS base_atp,
                COUNT(*) AS total_chamados_base,
                COUNT(*) FILTER (WHERE {cond_perda}) AS chamados_perda,
                ROUND((COUNT(*) FILTER (WHERE {cond_perda})::numeric / NULLIF(COUNT(*), 0)::numeric) * 100, 2) AS perc_perdas
            FROM {table_p} c
            LEFT JOIN (
                SELECT DISTINCT ON (ct_codigo) ct_codigo, atp_resumidas, uf 
                FROM tb_base_atp
            ) b ON {ct_norm_p} = b.ct_codigo
            WHERE TO_CHAR(c.ft, 'YYYY-MM') = '{ano_mes_str}'
              {filtro_perda_urna}
            GROUP BY {base_perda_expr};
        """
        cur.execute(query)
        resultado = {}
        for row in cur.fetchall():
            base = str(row["base_atp"] or "").strip().upper()
            if not base:
                continue
            perc = float(row["perc_perdas"] or 0.0)
            if perc <= 1.0:
                pontos = 20.0
            elif perc <= 2.0:
                pontos = 15.0
            else:
                pontos = 0.0
            resultado[base] = {
                "perc_perdas": perc,
                "pontos_perdas": pontos,
                "total_perdas": int(row["chamados_perda"] or 0)
            }

        return self._aplicar_aliases_equipe(resultado)

    # =========================================================================
    # 3. KPI 3: REINCIDÊNCIA DA EQUIPE (Peso: 15.0 pts)
    # =========================================================================
    def _calcular_reincidencia_equipe(self, cur: Any, ano_mes_str: str, sla_dict: Dict[str, Dict[str, float]]) -> Tuple[Dict[str, Dict[str, float]], Dict[str, int]]:
        """
        Calcula a Reincidência da Base ATP: TCBCT / TCAC
        Onde:
          - TCBCT (Reincidencia): Total de chamados por Base CT na coluna ct_anterior (validado por encerramento_rrc)
          - TCAC (EncerradosRRC): Total de chamados por Base CT na coluna assistencia_codigo (FT e encerramento no mês vigente)
        Meta: <= 7.0% -> 15.0 pts | <= 10.0% -> 10.0 pts | > 10.0% -> 0.0 pts.
        Desconsidera chamados de Urna Eletrônica (TSE) no numerador e no denominador.
        """
        # 1. Obter TCAC (Denominador oficial de chamados por Base CT a partir de tb_encerrados_rrc)
        cur.execute(f"""
            SELECT COUNT(*) AS total
            FROM tb_encerrados_rrc
            WHERE TO_CHAR(COALESCE(encerramento, ft), 'YYYY-MM') = '{ano_mes_str}'
              AND UPPER(COALESCE(encerramento_desc, 'ENCERRAMENTO')) = 'ENCERRAMENTO'
              AND (ft IS NULL OR DATE_TRUNC('month', ft) = DATE_TRUNC('month', encerramento))
              AND NOT (UPPER(COALESCE(equipamento, '')) LIKE '%URNA%' OR projeto IN ('H3-02956', 'H3-03509'));
        """)
        row_enc = cur.fetchone()
        has_encerrados = bool(row_enc and row_enc["total"] > 0)

        tcac_dict: Dict[str, int] = {}
        fonte_rrc_denominador = "FALLBACK"
        ct_norm_enc_tb = self._sql_normalizar_ct_proprio("e.assistencia_codigo", "e.tecnico_nome", "COALESCE(e.encerramento, e.ft)", "COALESCE(NULLIF(TRIM(tc.detentor_uf), ''), NULLIF(TRIM(ch.detentor_uf), ''), NULLIF(TRIM(e.cliente_uf), ''), NULLIF(TRIM(e.assistencia_uf), ''))")
        ct_norm_enc_ch = self._sql_normalizar_ct_proprio("c.assistencia_centro_trabalho", "c.tecnico_nome", "COALESCE(c.encerramento, c.ft)", "c.detentor_uf")
        ct_norm_reinc = self._sql_normalizar_ct_proprio("r.ct_anterior", "r.tecnico_nome_anterior", "r.encerramento_rrc", "COALESCE(NULLIF(TRIM(tc.detentor_uf), ''), NULLIF(TRIM(ch.detentor_uf), ''), NULLIF(TRIM(r.cliente_uf_rrc), ''))")

        if has_encerrados:
            base_enc_tb_expr = self._sql_base_atp_expr(
                ct_norm_enc_tb,
                "COALESCE(NULLIF(TRIM(tc.detentor_uf), ''), NULLIF(TRIM(ch.detentor_uf), ''), NULLIF(TRIM(e.cliente_uf), ''), NULLIF(TRIM(e.assistencia_uf), ''))",
                base_alias="b",
                fallback_uf_expr="e.assistencia_uf",
            )
            cur.execute(f"""
                SELECT 
                    {base_enc_tb_expr} AS base_atp,
                    COUNT(*) AS tcac
                FROM tb_encerrados_rrc e
                LEFT JOIN tb_chamado tc ON tc.chamado::text = e.chamado::text
                LEFT JOIN chamados ch ON ch.chamado = e.chamado::text
                LEFT JOIN (
                    SELECT DISTINCT ON (ct_codigo) ct_codigo, atp_resumidas, uf 
                    FROM tb_base_atp
                ) b ON {ct_norm_enc_tb} = b.ct_codigo
                WHERE TO_CHAR(COALESCE(e.encerramento, e.ft), 'YYYY-MM') = '{ano_mes_str}'
                  AND UPPER(COALESCE(e.encerramento_desc, 'ENCERRAMENTO')) = 'ENCERRAMENTO'
                  AND (e.ft IS NULL OR DATE_TRUNC('month', e.ft) = DATE_TRUNC('month', e.encerramento))
                  AND NOT (UPPER(COALESCE(e.equipamento, '')) LIKE '%URNA%' OR e.projeto IN ('H3-02956', 'H3-03509'))
                GROUP BY 1;
            """)
            tcac_dict = {r["base_atp"]: int(r["tcac"] or 0) for r in cur.fetchall() if r.get("base_atp")}
            fonte_rrc_denominador = "DATABRICKS_ENCERRADOS_RRC"
        else:
            # Fallback inteligente: utiliza a base chamados do Databricks com o filtro homologado (excluindo urnas)
            base_enc_ch_expr = self._sql_base_atp_expr(ct_norm_enc_ch, "c.detentor_uf", base_alias="b")
            cur.execute(f"""
                SELECT 
                    {base_enc_ch_expr} AS base_atp,
                    COUNT(*) AS tcac
                FROM chamados c
                LEFT JOIN (
                    SELECT DISTINCT ON (ct_codigo) ct_codigo, atp_resumidas, uf 
                    FROM tb_base_atp
                ) b ON {ct_norm_enc_ch} = b.ct_codigo
                WHERE UPPER(COALESCE(c.encdesc, '')) = 'ENCERRAMENTO'
                  AND UPPER(COALESCE(c.tipo, '')) = 'ATENDIMENTO ON SITE'
                  AND (
                      UPPER(COALESCE(c.gp_segmento, '')) IN ('GOV', 'CORP', 'PI-GOVERNO', 'PI-CORPORA') 
                      OR UPPER(COALESCE(c.gp_desc, '')) LIKE '%GOVERNO%' 
                      OR UPPER(COALESCE(c.gp_desc, '')) LIKE '%CORPORA%'
                  )
                  AND TO_CHAR(COALESCE(c.encerramento, c.ft), 'YYYY-MM') = '{ano_mes_str}'
                  AND UPPER(COALESCE(c.ocorrencia_chamado, '')) <> 'NÃO DEFINIDO'
                  AND NOT (UPPER(COALESCE(c.tipo_equipamento, '')) LIKE '%URNA%' OR c.projeto IN ('H3-02956', 'H3-03509'))
                GROUP BY 1;
            """)
            tcac_db = {r["base_atp"]: int(r["tcac"] or 0) for r in cur.fetchall() if r.get("base_atp")}
            if tcac_db:
                tcac_dict = tcac_db
                fonte_rrc_denominador = "DATABRICKS_CHAMADOS"
            else:
                # Fallback de resiliência: caso o mês não possua planilha nem chamados on-site, utiliza tb_chamado (sla_dict)
                tcac_dict = {b: int(data.get("total_chamados_base", 0)) for b, data in sla_dict.items()}
                fonte_rrc_denominador = "FALLBACK"

        # 2. Obter TCBCT (Numerador oficial de reincidências por Base CT a partir de reincidentes.ct_anterior)
        base_reinc_eq_expr = self._sql_base_atp_expr(
            ct_norm_reinc,
            "COALESCE(NULLIF(TRIM(tc.detentor_uf), ''), NULLIF(TRIM(ch.detentor_uf), ''), NULLIF(TRIM(r.cliente_uf_rrc), ''))",
            base_alias="b",
        )
        query_reinc = f"""
            SELECT 
                {base_reinc_eq_expr} AS base_atp,
                COUNT(DISTINCT (r.chamado_anterior, r.chamado_rrc)) AS tcbct
            FROM reincidentes r
            LEFT JOIN tb_chamado tc ON tc.chamado::text = r.chamado_anterior::text
            LEFT JOIN chamados ch ON ch.chamado = r.chamado_anterior::text
            LEFT JOIN chamados ch_rrc ON ch_rrc.chamado = r.chamado_rrc::text
            LEFT JOIN (
                SELECT DISTINCT ON (ct_codigo) ct_codigo, atp_resumidas, uf 
                FROM tb_base_atp
            ) b ON {ct_norm_reinc} = b.ct_codigo
            WHERE TO_CHAR(r.encerramento_rrc, 'YYYY-MM') = '{ano_mes_str}'
              AND (b.atp_resumidas IS NOT NULL OR b.uf IS NOT NULL)
              AND NOT (
                  -- 1. Segmentos e canais fora do escopo corporativo/governo (paridade Base DL Rone)
                  (r.segmento_rrc IS NOT NULL AND r.segmento_rrc NOT IN ('PI-GOVERNO', 'PI-CORPORA'))
                  OR UPPER(TRIM(COALESCE(NULLIF(r.canais_de_vendas, ''), ch_rrc.canais_de_vendas, ''))) = 'CANAIS INDIRETOS'
                  OR UPPER(TRIM(COALESCE(NULLIF(r.equipamento, ''), ch_rrc.tipo_equipamento, ''))) IN ('DIVERSOS', 'URNA', 'TRM1CIELO', 'TRM2CIELO', 'SMART HOME')

                  -- 2. Prioritários inválidos (exclui não prioritários '-')
                  OR (r.prioritario IS NOT NULL AND r.prioritario NOT IN ('PROJETO', 'LOCAÇÃO', 'TABELA', 'PLATAFORMA', 'LOCAÃ‡ÃƒO'))

                  -- 3. Projetos especiais e Urnas
                  OR UPPER(COALESCE(r.projeto_rrc, '')) IN ('H3-02956', 'H3-03509')
                  OR UPPER(COALESCE(r.projeto_anterior, '')) IN ('H3-02956', 'H3-03509')
                  OR UPPER(COALESCE(r.equipamento, '')) LIKE '%URNA%'

                  -- 4. Centros de trabalho, bancadas, códigos numéricos ou sem técnico anterior
                  OR r.tecnico_nome_anterior IS NULL
                  OR TRIM(r.tecnico_nome_anterior) = ''
                  OR r.tecnico_nome_anterior ~ '^[0-9]'
                  OR UPPER(r.tecnico_nome_anterior) LIKE '11S%'
                  OR UPPER(r.tecnico_nome_anterior) LIKE '2OLA%'
                  OR UPPER(r.tecnico_nome_anterior) LIKE '%BANCADA%'
                  OR UPPER(r.tecnico_nome_anterior) LIKE '%LABORATORIO%'
                  OR UPPER(r.tecnico_nome_anterior) = 'N1 POSITIVO'

                  -- 5. Status ou defeito improdutivo, cancelado, orçamento, garantia all covered, FNE
                  OR UPPER(COALESCE(r.encdesc_anterio, '')) IN ('IMPRODUTIVO', 'CANCELADO', 'ORÇAMENTO', 'ORCAMENTO', 'GARANTIA ALL COVERED', 'ENCERRAMENTO - FALHA NÃO ENCONTRADA')
                  OR UPPER(COALESCE(r.encdesc_rrc, '')) IN ('IMPRODUTIVO', 'CANCELADO', 'ORÇAMENTO', 'ORCAMENTO', 'GARANTIA ALL COVERED', 'ENCERRAMENTO - FALHA NÃO ENCONTRADA')
                  OR UPPER(COALESCE(r.defeito_anterior, '')) IN ('IMPRODUTIVO', 'CANCELADO', 'ORÇAMENTO', 'ORCAMENTO')
                  OR UPPER(COALESCE(r.defeito_rrc, '')) IN ('IMPRODUTIVO', 'CANCELADO', 'ORÇAMENTO', 'ORCAMENTO')

                  -- 6. Textos indicando improdutivo, cancelado, erro de abertura, orçamento
                  OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%IMPRODUTIV%'
                  OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%CANCELAD%'
                  OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%ERRO NA ABERTURA%'
                  OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%ERRO DE ABERTURA%'
                  OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%ORÇAMENTO%'
                  OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%ORCAMENTO%'

                  OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%IMPRODUTIV%'
                  OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%CANCELAD%'
                  OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%ERRO NA ABERTURA%'
                  OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%ERRO DE ABERTURA%'
                  OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%ORÇAMENTO%'
                  OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%ORCAMENTO%'

                  -- 7. Sem defeito / Falha Não Encontrada (FNE) em laudo (independente de flag de peça)
                  OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%FALHA NÃO ENCONTRADA%'
                  OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%FALHA NAO ENCONTRADA%'
                  OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%FNE -%'
                  OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%EQUIPAMENTO OPERACIONAL, SEM DEFEITO%'
                  OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%SEM DEFEITO%'
                  OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%FALHA NÃO ENCONTRADA%'
                  OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%FALHA NAO ENCONTRADA%'
                  OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%FNE -%'
                  OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%EQUIPAMENTO OPERACIONAL, SEM DEFEITO%'
                  OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%SEM DEFEITO%'

                  -- 8. Status na tabela chamados (sem bloqueio de ocorrencia_chamado — paridade Rone)
                  OR EXISTS (
                      SELECT 1 FROM chamados ch2 
                      WHERE ch2.chamado = r.chamado_anterior 
                        AND UPPER(COALESCE(ch2.encdesc, '')) IN ('IMPRODUTIVO', 'CANCELADO', 'ORÇAMENTO', 'ORCAMENTO', 'GARANTIA ALL COVERED', 'ENCERRAMENTO - FALHA NÃO ENCONTRADA')
                  )
                  OR EXISTS (
                      SELECT 1 FROM chamados ch2 
                      WHERE ch2.chamado = r.chamado_rrc 
                        AND UPPER(COALESCE(ch2.encdesc, '')) IN ('IMPRODUTIVO', 'CANCELADO', 'ORÇAMENTO', 'ORCAMENTO', 'GARANTIA ALL COVERED', 'ENCERRAMENTO - FALHA NÃO ENCONTRADA')
                  )

                  -- 9. Janela regulamentar de até 90 dias (3 meses)
                  OR (r.meses_rrc IS NOT NULL AND r.meses_rrc NOT IN (1, 2, 3))
              )
            GROUP BY 1;
        """
        cur.execute(query_reinc)
        tcbct_dict = {r["base_atp"]: int(r["tcbct"] or 0) for r in cur.fetchall()}

        resultado: Dict[str, Dict[str, float]] = {}
        all_bases = set(tcac_dict.keys()).union(set(tcbct_dict.keys()))
        for base in all_bases:
            tcbct = tcbct_dict.get(base, 0)
            tcac = tcac_dict.get(base, 0)
            perc = round((tcbct / tcac * 100), 2) if tcac > 0 else 0.0

            if tcac == 0:
                pontos = 0.0
            elif perc <= 7.0:
                pontos = 15.0
            elif perc <= 10.0:
                pontos = 10.0
            else:
                pontos = 0.0

            resultado[base] = {
                "perc_reinc_equipe": perc,
                "pontos_reinc_equipe": pontos,
                "total_reinc_base": tcbct,
                "total_chamados_base": tcac
            }

        return self._aplicar_aliases_equipe(resultado), tcac_dict, fonte_rrc_denominador

    # =========================================================================
    # 4. KPI 4: REINCIDÊNCIA INDIVIDUAL (Peso: 15.0 pts)
    # =========================================================================
    def _calcular_reincidencia_individual(
        self, 
        cur: Any, 
        ano_mes_str: str, 
        tec_chamados_dict: Dict[str, int],
        tcac_dict: Optional[Dict[str, int]] = None
    ) -> Dict[str, Dict[str, float]]:
        """
        Calcula a Reincidência Individual: TCTNA / ENC_TEC
        Onde:
          - TCTNA (Reincidencia): Total de chamados por técnico em tecnico_nome_anterior (validado por encerramento_rrc)
          - ENC_TEC (EncerradosRRC): Total de encerrados do próprio técnico (FT e encerramento no mês vigente)
        Meta: <= 7.0% -> 15.0 pts | <= 10.0% -> 10.0 pts | > 10.0% -> 0.0 pts.
        Exclui reincidências de Urnas/DIVERSOS/POS/Canais Indiretos e casos improdutivos/cancelamento/FNE.
        """
        ct_norm_reinc_ind = self._sql_normalizar_ct_proprio("r.ct_anterior", "r.tecnico_nome_anterior", "r.encerramento_rrc", "COALESCE(NULLIF(TRIM(tc.detentor_uf), ''), NULLIF(TRIM(ch.detentor_uf), ''), NULLIF(TRIM(r.cliente_uf_rrc), ''))")
        tec_norm_expr = self._sql_norm_nome("r.tecnico_nome_anterior")
        base_reinc_ind_expr = self._sql_base_atp_expr(
            ct_norm_reinc_ind,
            "COALESCE(NULLIF(TRIM(tc.detentor_uf), ''), NULLIF(TRIM(ch.detentor_uf), ''), NULLIF(TRIM(r.cliente_uf_rrc), ''))",
            base_alias="b",
            fallback_uf_expr="r.cliente_uf_rrc",
        )
        query = f"""
            SELECT 
                {tec_norm_expr} AS tecnico_nome,
                MAX({base_reinc_ind_expr}) AS base_atp,
                COUNT(DISTINCT (r.chamado_anterior, r.chamado_rrc)) AS total_reinc_tec
            FROM reincidentes r
            LEFT JOIN tb_chamado tc ON tc.chamado::text = r.chamado_anterior::text
            LEFT JOIN chamados ch ON ch.chamado = r.chamado_anterior::text
            LEFT JOIN chamados ch_rrc ON ch_rrc.chamado = r.chamado_rrc::text
            LEFT JOIN (
                SELECT DISTINCT ON (ct_codigo) ct_codigo, atp_resumidas, uf 
                FROM tb_base_atp
            ) b ON {ct_norm_reinc_ind} = b.ct_codigo
            WHERE TO_CHAR(r.encerramento_rrc, 'YYYY-MM') = '{ano_mes_str}'
              AND NOT (
                  -- 1. Segmentos e canais fora do escopo corporativo/governo (paridade Base DL Rone)
                  (r.segmento_rrc IS NOT NULL AND r.segmento_rrc NOT IN ('PI-GOVERNO', 'PI-CORPORA'))
                  OR UPPER(TRIM(COALESCE(NULLIF(r.canais_de_vendas, ''), ch_rrc.canais_de_vendas, ''))) = 'CANAIS INDIRETOS'
                  OR UPPER(TRIM(COALESCE(NULLIF(r.equipamento, ''), ch_rrc.tipo_equipamento, ''))) IN ('DIVERSOS', 'URNA', 'TRM1CIELO', 'TRM2CIELO', 'SMART HOME')

                  -- 2. Prioritários inválidos (exclui não prioritários '-')
                  OR (r.prioritario IS NOT NULL AND r.prioritario NOT IN ('PROJETO', 'LOCAÇÃO', 'TABELA', 'PLATAFORMA', 'LOCAÃ‡ÃƒO'))

                  -- 3. Projetos especiais e Urnas
                  OR UPPER(COALESCE(r.projeto_rrc, '')) IN ('H3-02956', 'H3-03509')
                  OR UPPER(COALESCE(r.projeto_anterior, '')) IN ('H3-02956', 'H3-03509')
                  OR UPPER(COALESCE(r.equipamento, '')) LIKE '%URNA%'

                  -- 4. Centros de trabalho, bancadas, códigos numéricos ou sem técnico anterior
                  OR r.tecnico_nome_anterior IS NULL
                  OR TRIM(r.tecnico_nome_anterior) = ''
                  OR r.tecnico_nome_anterior ~ '^[0-9]'
                  OR UPPER(r.tecnico_nome_anterior) LIKE '11S%'
                  OR UPPER(r.tecnico_nome_anterior) LIKE '2OLA%'
                  OR UPPER(r.tecnico_nome_anterior) LIKE '%BANCADA%'
                  OR UPPER(r.tecnico_nome_anterior) LIKE '%LABORATORIO%'
                  OR UPPER(r.tecnico_nome_anterior) = 'N1 POSITIVO'

                  -- 5. Status ou defeito improdutivo, cancelado, orçamento, garantia all covered, FNE
                  OR UPPER(COALESCE(r.encdesc_anterio, '')) IN ('IMPRODUTIVO', 'CANCELADO', 'ORÇAMENTO', 'ORCAMENTO', 'GARANTIA ALL COVERED', 'ENCERRAMENTO - FALHA NÃO ENCONTRADA')
                  OR UPPER(COALESCE(r.encdesc_rrc, '')) IN ('IMPRODUTIVO', 'CANCELADO', 'ORÇAMENTO', 'ORCAMENTO', 'GARANTIA ALL COVERED', 'ENCERRAMENTO - FALHA NÃO ENCONTRADA')
                  OR UPPER(COALESCE(r.defeito_anterior, '')) IN ('IMPRODUTIVO', 'CANCELADO', 'ORÇAMENTO', 'ORCAMENTO')
                  OR UPPER(COALESCE(r.defeito_rrc, '')) IN ('IMPRODUTIVO', 'CANCELADO', 'ORÇAMENTO', 'ORCAMENTO')

                  -- 6. Textos indicando improdutivo, cancelado, erro de abertura, orçamento
                  OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%IMPRODUTIV%'
                  OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%CANCELAD%'
                  OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%ERRO NA ABERTURA%'
                  OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%ERRO DE ABERTURA%'
                  OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%ORÇAMENTO%'
                  OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%ORCAMENTO%'

                  OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%IMPRODUTIV%'
                  OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%CANCELAD%'
                  OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%ERRO NA ABERTURA%'
                  OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%ERRO DE ABERTURA%'
                  OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%ORÇAMENTO%'
                  OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%ORCAMENTO%'

                  -- 7. Sem defeito / Falha Não Encontrada (FNE) em laudo (independente de flag de peça)
                  OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%FALHA NÃO ENCONTRADA%'
                  OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%FALHA NAO ENCONTRADA%'
                  OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%FNE -%'
                  OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%EQUIPAMENTO OPERACIONAL, SEM DEFEITO%'
                  OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%SEM DEFEITO%'
                  OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%FALHA NÃO ENCONTRADA%'
                  OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%FALHA NAO ENCONTRADA%'
                  OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%FNE -%'
                  OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%EQUIPAMENTO OPERACIONAL, SEM DEFEITO%'
                  OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%SEM DEFEITO%'

                  -- 8. Status na tabela chamados (sem bloqueio de ocorrencia_chamado — paridade Rone)
                  OR EXISTS (
                      SELECT 1 FROM chamados ch2 
                      WHERE ch2.chamado = r.chamado_anterior 
                        AND UPPER(COALESCE(ch2.encdesc, '')) IN ('IMPRODUTIVO', 'CANCELADO', 'ORÇAMENTO', 'ORCAMENTO', 'GARANTIA ALL COVERED', 'ENCERRAMENTO - FALHA NÃO ENCONTRADA')
                  )
                  OR EXISTS (
                      SELECT 1 FROM chamados ch2 
                      WHERE ch2.chamado = r.chamado_rrc 
                        AND UPPER(COALESCE(ch2.encdesc, '')) IN ('IMPRODUTIVO', 'CANCELADO', 'ORÇAMENTO', 'ORCAMENTO', 'GARANTIA ALL COVERED', 'ENCERRAMENTO - FALHA NÃO ENCONTRADA')
                  )

                  -- 9. Janela regulamentar de até 90 dias (3 meses)
                  OR (r.meses_rrc IS NOT NULL AND r.meses_rrc NOT IN (1, 2, 3))
              )
            GROUP BY 1;
        """
        cur.execute(query)
        agregado_reinc: Dict[str, Dict[str, Any]] = {}
        for row in cur.fetchall():
            tec = row["tecnico_nome"]
            tec_clean = self._norm_name(tec)
            if not tec_clean:
                continue
            entry = agregado_reinc.setdefault(tec_clean, {"total": 0, "base": row.get("base_atp")})
            entry["total"] += int(row["total_reinc_tec"] or 0)
            if not entry["base"] and row.get("base_atp"):
                entry["base"] = row.get("base_atp")

        resultado = {}
        for tec_clean, entry in agregado_reinc.items():
            total_reinc = entry["total"]
            base = entry["base"]
            
            # Denominador oficial da Reincidência Individual: chamados atendidos do próprio técnico
            ch_tec = tec_chamados_dict.get(tec_clean, 0)
            perc = round((total_reinc / ch_tec * 100), 2) if ch_tec > 0 else 0.0

            if ch_tec == 0:
                pontos = 0.0
            elif perc <= 7.0:
                pontos = 15.0
            elif perc <= 10.0:
                pontos = 10.0
            else:
                pontos = 0.0

            resultado[tec_clean] = {
                "perc_reinc_indiv": perc,
                "pontos_reinc_indiv": pontos,
                "total_reinc_tec": total_reinc,
                "tcac": ch_tec,
                "base": base
            }
        return resultado

    # =========================================================================
    # 5. KPI 5: CONSUMO DE PEÇAS INDIVIDUAL (Peso: 15.0 pts)
    # =========================================================================
    def _calcular_consumo_pecas_individual(self, cur: Any, ano_mes_str: str, tec_chamados_dict: Dict[str, int]) -> Tuple[Dict[str, Dict[str, float]], str]:
        """
        Calcula o Consumo de Peças por Técnico:
        Quantidade de Peças Elegíveis (Placa Mãe, SSD, HD, HDD, Tela LCD) / Total de Chamados Atendidos (BaseDL).
        Exclui: A009 (sem necessidade de peça) e peças fora do grupo das 5 elegíveis.
        Meta: <= 25.0% -> 15.0 pts | > 25.0% -> 0.0 pts.
        """
        # 1. Verifica se tb_consumo_peca possui dados para o período (filtro indexado em ft)
        year_num, month_num = map(int, ano_mes_str.split("-"))
        last_day = calendar.monthrange(year_num, month_num)[1]
        ft_ini = f"{ano_mes_str}-01 00:00:00"
        ft_fim = f"{ano_mes_str}-{last_day:02d} 23:59:59"

        cur.execute(f"SELECT COUNT(*) AS total FROM tb_consumo_peca WHERE ft >= '{ft_ini}' AND ft <= '{ft_fim}';")
        row_pecas = cur.fetchone()
        has_tb_consumo = bool(row_pecas and row_pecas["total"] > 0)
        fonte_pecas = "PLANILHA_BI" if has_tb_consumo else "DATABRICKS_PECAS"

        if has_tb_consumo:
            query = f"""
                SELECT 
                    {self._sql_norm_nome("p.tecnico_nome")} AS tecnico_nome,
                    COUNT(*) AS total_pecas_consumidas
                FROM tb_consumo_peca p
                JOIN chamados ch ON p.chamado = ch.chamado
                LEFT JOIN tb_chamado c ON p.chamado = c.chamado::text
                WHERE p.ft >= '{ft_ini}' AND p.ft <= '{ft_fim}'
                  AND p.tecnico_nome IS NOT NULL AND TRIM(p.tecnico_nome) != ''
                  AND UPPER(COALESCE(ch.tipo, p.tipo, '')) = 'ATENDIMENTO ON SITE'
                  AND UPPER(COALESCE(ch.encdesc, '')) NOT IN ('IMPRODUTIVO', 'ORÇAMENTO', 'ORCAMENTO', 'CANCELADO', 'GARANTIA ALL COVERED')
                  AND NOT (
                      COALESCE(c.is_urna, false) = true
                      OR UPPER(COALESCE(p.equipamento, '')) LIKE '%URNA%'
                      OR UPPER(COALESCE(p.grupo_mercadoria_desc, '')) LIKE '%URNA%'
                      OR UPPER(COALESCE(p.subgrupo, '')) LIKE '%URNA%'
                      OR UPPER(COALESCE(p.codigo_aplicado_desc, '')) LIKE '%UE20%'
                      OR UPPER(COALESCE(p.codigo_aplicado_desc, '')) LIKE '%URNA%'
                      OR UPPER(COALESCE(p.codigo_solicitado_desc, '')) LIKE '%UE20%'
                      OR UPPER(COALESCE(p.codigo_solicitado_desc, '')) LIKE '%URNA%'
                      OR p.projeto IN ('H3-02956', 'H3-03509')
                      OR COALESCE(c.projeto, ch.projeto, p.projeto, '') LIKE '%4328%'
                  )
                  AND NOT (
                      UPPER(COALESCE(p.equipamento, '')) IN ('TRM1CIELO', 'TRM2CIELO', 'TABLET', 'SMART2CHIP', 'MESG2CHIP', 'SMARTPHONE', 'SMART HOME')
                      OR UPPER(COALESCE(p.grupo_mercadoria_desc, '')) LIKE '%TABLET%'
                      OR UPPER(COALESCE(p.grupo_mercadoria_desc, '')) LIKE '%SMART%'
                      OR UPPER(COALESCE(p.grupo_mercadoria_desc, '')) LIKE '%MESSENG%'
                      OR UPPER(COALESCE(p.subgrupo, '')) LIKE '%TABLET%'
                      OR UPPER(COALESCE(p.subgrupo, '')) LIKE '%SMART%'
                      OR UPPER(COALESCE(p.grupo_mercadoria_desc, '')) IN ('PLM TERM PGTO PROD', 'TERM PGTO 1 CHIP', 'TERM PGTO 2 CHIP - CIELO')
                  )
                  AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%SEM NECESSIDADE%'
                  AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%A009%'
                  AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%ORÇAMENTO%'
                  AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%ORCAMENTO%'
                  AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%RMDF%'
                  AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%A028%'
                  AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%A027%'
                  AND NOT (
                      UPPER(COALESCE(p.acao, '')) LIKE '%A008%'
                      AND EXISTS (
                          SELECT 1 FROM tb_consumo_peca p_dup
                          WHERE p_dup.chamado = p.chamado
                            AND (
                                ((UPPER(COALESCE(p_dup.acao, '')) LIKE '%A009%' OR UPPER(COALESCE(p_dup.acao, '')) LIKE '%SEM NECESSIDADE%')
                                 AND UPPER(TRIM(COALESCE(NULLIF(p_dup.codigo_aplicado_desc, ''), p_dup.codigo_solicitado_desc, ''))) = UPPER(TRIM(COALESCE(NULLIF(p.codigo_aplicado_desc, ''), p.codigo_solicitado_desc, ''))))
                                OR (UPPER(COALESCE(p_dup.acao, '')) LIKE '%A011%'
                                 AND UPPER(TRIM(COALESCE(p_dup.codigo_aplicado_desc, ''))) != ''
                                 AND UPPER(TRIM(COALESCE(p_dup.codigo_aplicado_desc, ''))) = UPPER(TRIM(COALESCE(p.codigo_aplicado_desc, ''))))
                            )
                      )
                  )
                  AND UPPER(COALESCE(p.equipamento, '')) IN ('NOTEBOOK', 'DESKTOP', 'MINIPRO', 'AIO')
                  AND UPPER(COALESCE(NULLIF(TRIM(p.codigo_aplicado_desc), ''), p.codigo_solicitado_desc, '')) !~ '{self.REGEX_PECAS_ESTRUTURAIS_NAO_ELEGIVEIS}'
                  AND NOT (
                      (COALESCE(c.projeto, ch.projeto, p.projeto, '') LIKE '%3229%' OR COALESCE(c.projeto, ch.projeto, p.projeto, '') LIKE '%3665%')
                      AND (
                          p.grupo_mercadoria_desc IN ('LCD DE NOTEBOOK', 'PAINEL LCD')
                          OR (COALESCE(p.subgrupo, '') IN ('Tela / LCD', 'LCD') AND COALESCE(p.equipamento, '') NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA', 'TABLET', 'SMART2CHIP', 'MESG2CHIP') AND COALESCE(p.codigo_aplicado_desc, '') NOT ILIKE 'CABO%' AND COALESCE(p.codigo_aplicado_desc, '') NOT ILIKE 'ADES%')
                          OR (COALESCE(p.codigo_aplicado_desc, '') ILIKE 'LCD %' AND COALESCE(p.equipamento, '') NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA', 'TABLET', 'SMART2CHIP', 'MESG2CHIP') AND COALESCE(p.codigo_aplicado_desc, '') NOT ILIKE 'CABO%' AND COALESCE(p.codigo_aplicado_desc, '') NOT ILIKE 'ADES%')
                          OR (COALESCE(p.codigo_aplicado_desc, '') ILIKE 'DISPLAY %' AND COALESCE(p.equipamento, '') NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA', 'TABLET', 'SMART2CHIP', 'MESG2CHIP'))
                      )
                  )
                  AND NOT (
                      COALESCE(c.projeto, ch.projeto, p.projeto, '') ~ '3413'
                      AND (
                          p.grupo_mercadoria_desc = 'SSD'
                          OR UPPER(COALESCE(p.subgrupo, '')) = 'SSD'
                          OR (UPPER(COALESCE(p.codigo_aplicado_desc, '')) ~ '^SSD ' AND UPPER(COALESCE(p.codigo_aplicado_desc, '')) !~ '^SUPORTE')
                      )
                  )
                  AND (
                      -- 1. Placa Mãe (somente computadores e notebooks)
                      p.grupo_mercadoria_desc IN ('PLACA MAE', 'PLACAS DE NOTEBOOK', 'PLM B NTB C/ MEMORIA')
                      OR (p.subgrupo IN ('Placa Mãe', 'PLM') AND p.equipamento NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA', 'TABLET', 'SMART2CHIP', 'MESG2CHIP'))
                      OR (p.codigo_aplicado_desc ILIKE 'PLM %' AND p.equipamento NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA', 'TABLET', 'SMART2CHIP', 'MESG2CHIP'))
                      -- 2. SSD
                      OR p.grupo_mercadoria_desc = 'SSD'
                      OR p.subgrupo = 'SSD'
                      OR (p.codigo_aplicado_desc ILIKE 'SSD %' AND p.codigo_aplicado_desc NOT ILIKE 'SUPORTE%')
                      -- 3. HD
                      OR p.grupo_mercadoria_desc = 'HARD DISK'
                      OR (p.subgrupo IN ('HD', 'HDD') AND p.codigo_aplicado_desc NOT ILIKE '%LCD%' AND p.codigo_aplicado_desc NOT ILIKE '%DISPLAY%')
                      OR p.codigo_aplicado_desc ILIKE 'HDD %'
                      -- 4. Tela LCD (somente computadores e notebooks)
                      OR p.grupo_mercadoria_desc IN ('LCD DE NOTEBOOK', 'PAINEL LCD')
                      OR (p.subgrupo IN ('Tela / LCD', 'LCD') AND p.equipamento NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA', 'TABLET', 'SMART2CHIP', 'MESG2CHIP') AND p.codigo_aplicado_desc NOT ILIKE 'CABO%' AND p.codigo_aplicado_desc NOT ILIKE 'ADES%')
                      OR (p.codigo_aplicado_desc ILIKE 'LCD %' AND p.equipamento NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA', 'TABLET', 'SMART2CHIP', 'MESG2CHIP') AND p.codigo_aplicado_desc NOT ILIKE 'CABO%' AND p.codigo_aplicado_desc NOT ILIKE 'ADES%')
                      OR (p.codigo_aplicado_desc ILIKE 'DISPLAY %' AND p.equipamento NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA', 'TABLET', 'SMART2CHIP', 'MESG2CHIP'))
                  )
                GROUP BY 1;
            """
        else:
            # Fallback de resiliência: tabela legada pecas (excluindo peças de urnas e terminais Cielo/POS)
            # Usa equipamento efetivo do chamado (c.equipamento -> ch.tipo_equipamento -> p.tipo_equipamento)
            # para não descartar linhas onde pecas.tipo_equipamento vem como 'DIVERSOS' (ex.: MINIPRO no Rone).
            equip_eff = "COALESCE(NULLIF(UPPER(TRIM(c.equipamento)), ''), NULLIF(UPPER(TRIM(ch.tipo_equipamento)), ''), UPPER(TRIM(p.tipo_equipamento)), '')"
            query = f"""
                SELECT 
                    {self._sql_norm_nome("p.tecnico_nome")} AS tecnico_nome,
                    COUNT(*) AS total_pecas_consumidas
                FROM pecas p
                LEFT JOIN chamados ch ON p.chamado::text = ch.chamado::text
                LEFT JOIN tb_chamado c ON p.chamado::text = c.chamado::text
                WHERE p.ft >= '{ft_ini}' AND p.ft <= '{ft_fim}'
                  AND p.tecnico_nome IS NOT NULL AND TRIM(p.tecnico_nome) != ''
                  AND (ch.chamado IS NOT NULL OR c.chamado IS NOT NULL)
                  AND UPPER(COALESCE(ch.tipo, CASE WHEN c.chamado IS NOT NULL THEN 'ATENDIMENTO ON SITE' ELSE '' END)) = 'ATENDIMENTO ON SITE'
                  AND UPPER(COALESCE(ch.encdesc, '')) NOT IN ('IMPRODUTIVO', 'ORÇAMENTO', 'ORCAMENTO', 'CANCELADO', 'GARANTIA ALL COVERED')
                  AND NOT (
                      COALESCE(c.is_urna, false) = true
                      OR {equip_eff} LIKE '%URNA%'
                      OR UPPER(COALESCE(p.grupo_mercadoria_desc, '')) LIKE '%URNA%'
                      OR UPPER(COALESCE(p.subgrupo, '')) LIKE '%URNA%'
                      OR UPPER(COALESCE(p.cod_aplic_desc, '')) LIKE '%UE20%'
                      OR UPPER(COALESCE(p.cod_aplic_desc, '')) LIKE '%URNA%'
                      OR UPPER(COALESCE(p.cod_solic_desc, '')) LIKE '%UE20%'
                      OR UPPER(COALESCE(p.cod_solic_desc, '')) LIKE '%URNA%'
                      OR COALESCE(c.projeto, ch.projeto, '') IN ('H3-02956', 'H3-03509')
                      OR COALESCE(c.projeto, ch.projeto, '') LIKE '%4328%'
                  )
                  AND NOT (
                      {equip_eff} IN ('TRM1CIELO', 'TRM2CIELO', 'TABLET', 'SMART2CHIP', 'MESG2CHIP', 'SMARTPHONE', 'SMART HOME')
                      OR UPPER(COALESCE(p.grupo_mercadoria_desc, '')) LIKE '%TABLET%'
                      OR UPPER(COALESCE(p.grupo_mercadoria_desc, '')) LIKE '%SMART%'
                      OR UPPER(COALESCE(p.grupo_mercadoria_desc, '')) LIKE '%MESSENG%'
                      OR UPPER(COALESCE(p.subgrupo, '')) LIKE '%TABLET%'
                      OR UPPER(COALESCE(p.subgrupo, '')) LIKE '%SMART%'
                      OR UPPER(COALESCE(p.grupo_mercadoria_desc, '')) IN ('PLM TERM PGTO PROD', 'TERM PGTO 1 CHIP', 'TERM PGTO 2 CHIP - CIELO')
                  )
                  AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%SEM NECESSIDADE%'
                  AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%A009%'
                  AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%ORÇAMENTO%'
                  AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%ORCAMENTO%'
                  AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%RMDF%'
                  AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%A028%'
                  AND UPPER(COALESCE(p.acao, '')) NOT LIKE '%A027%'
                  AND NOT (
                      UPPER(COALESCE(p.acao, '')) LIKE '%A008%'
                      AND EXISTS (
                          SELECT 1 FROM pecas p_dup
                          WHERE p_dup.chamado = p.chamado
                            AND (
                                ((UPPER(COALESCE(p_dup.acao, '')) LIKE '%A009%' OR UPPER(COALESCE(p_dup.acao, '')) LIKE '%SEM NECESSIDADE%')
                                 AND UPPER(TRIM(COALESCE(NULLIF(p_dup.cod_aplic_desc, ''), p_dup.cod_solic_desc, ''))) = UPPER(TRIM(COALESCE(NULLIF(p.cod_aplic_desc, ''), p.cod_solic_desc, ''))))
                                OR (UPPER(COALESCE(p_dup.acao, '')) LIKE '%A011%'
                                 AND UPPER(TRIM(COALESCE(p_dup.cod_aplic_desc, ''))) != ''
                                 AND UPPER(TRIM(COALESCE(p_dup.cod_aplic_desc, ''))) = UPPER(TRIM(COALESCE(p.cod_aplic_desc, ''))))
                            )
                      )
                  )
                  AND {equip_eff} IN ('NOTEBOOK', 'DESKTOP', 'MINIPRO', 'AIO')
                  AND UPPER(COALESCE(NULLIF(TRIM(p.cod_aplic_desc), ''), p.cod_solic_desc, '')) !~ '{self.REGEX_PECAS_ESTRUTURAIS_NAO_ELEGIVEIS}'
                  AND NOT (
                      (COALESCE(c.projeto, ch.projeto, '') LIKE '%3229%' OR COALESCE(c.projeto, ch.projeto, '') LIKE '%3665%')
                      AND (
                          p.grupo_mercadoria_desc IN ('LCD DE NOTEBOOK', 'PAINEL LCD')
                          OR (COALESCE(p.subgrupo, '') IN ('Tela / LCD', 'LCD') AND {equip_eff} NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA', 'TABLET', 'SMART2CHIP', 'MESG2CHIP') AND COALESCE(p.cod_aplic_desc, '') NOT ILIKE 'CABO%' AND COALESCE(p.cod_aplic_desc, '') NOT ILIKE 'ADES%')
                          OR (COALESCE(p.cod_aplic_desc, '') ILIKE 'LCD %' AND {equip_eff} NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA', 'TABLET', 'SMART2CHIP', 'MESG2CHIP') AND COALESCE(p.cod_aplic_desc, '') NOT ILIKE 'CABO%' AND COALESCE(p.cod_aplic_desc, '') NOT ILIKE 'ADES%')
                          OR (COALESCE(p.cod_aplic_desc, '') ILIKE 'DISPLAY %' AND {equip_eff} NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA', 'TABLET', 'SMART2CHIP', 'MESG2CHIP'))
                      )
                  )
                  AND NOT (
                      COALESCE(c.projeto, ch.projeto, '') ~ '3413'
                      AND (
                          p.grupo_mercadoria_desc = 'SSD'
                          OR UPPER(COALESCE(p.subgrupo, '')) = 'SSD'
                          OR (UPPER(COALESCE(p.cod_aplic_desc, '')) ~ '^SSD ' AND UPPER(COALESCE(p.cod_aplic_desc, '')) !~ '^SUPORTE')
                      )
                  )
                  AND (
                      -- 1. Placa Mãe (somente computadores e notebooks)
                      p.grupo_mercadoria_desc IN ('PLACA MAE', 'PLACAS DE NOTEBOOK', 'PLM B NTB C/ MEMORIA')
                      OR (p.subgrupo IN ('Placa Mãe', 'PLM') AND {equip_eff} NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA', 'TABLET', 'SMART2CHIP', 'MESG2CHIP'))
                      OR (p.cod_aplic_desc ILIKE 'PLM %' AND {equip_eff} NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA', 'TABLET', 'SMART2CHIP', 'MESG2CHIP'))
                      -- 2. SSD
                      OR p.grupo_mercadoria_desc = 'SSD'
                      OR p.subgrupo = 'SSD'
                      OR (p.cod_aplic_desc ILIKE 'SSD %' AND p.cod_aplic_desc NOT ILIKE 'SUPORTE%')
                      -- 3. HD
                      OR p.grupo_mercadoria_desc = 'HARD DISK'
                      OR (p.subgrupo IN ('HD', 'HDD') AND p.cod_aplic_desc NOT ILIKE '%LCD%' AND p.cod_aplic_desc NOT ILIKE '%DISPLAY%')
                      OR p.cod_aplic_desc ILIKE 'HDD %'
                      -- 4. Tela LCD (somente computadores e notebooks, inclui V140WUM-N4 em COMP. CKD BAREBONE)
                      OR p.grupo_mercadoria_desc IN ('LCD DE NOTEBOOK', 'PAINEL LCD')
                      OR (p.subgrupo IN ('Tela / LCD', 'LCD') AND {equip_eff} NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA', 'TABLET', 'SMART2CHIP', 'MESG2CHIP') AND p.cod_aplic_desc NOT ILIKE 'CABO%' AND p.cod_aplic_desc NOT ILIKE 'ADES%')
                      OR (p.cod_aplic_desc ILIKE 'LCD %' AND {equip_eff} NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA', 'TABLET', 'SMART2CHIP', 'MESG2CHIP') AND p.cod_aplic_desc NOT ILIKE 'CABO%' AND p.cod_aplic_desc NOT ILIKE 'ADES%')
                      OR (p.cod_aplic_desc ILIKE 'DISPLAY %' AND {equip_eff} NOT IN ('TRM1CIELO', 'TRM2CIELO', 'URNA', 'TABLET', 'SMART2CHIP', 'MESG2CHIP'))
                  )
                GROUP BY 1;
            """

        cur.execute(query)
        agregado_pecas: Dict[str, int] = {}
        for row in cur.fetchall():
            tec_clean = self._norm_name(row["tecnico_nome"])
            if not tec_clean:
                continue
            agregado_pecas[tec_clean] = agregado_pecas.get(tec_clean, 0) + int(row["total_pecas_consumidas"] or 0)

        resultado = {}
        for tec_clean, total_pecas in agregado_pecas.items():
            total_ch = tec_chamados_dict.get(tec_clean, 0)
            perc = round((total_pecas / total_ch * 100), 2) if total_ch > 0 else 0.0

            if total_ch == 0:
                pontos = 0.0
            elif perc <= 25.0:
                pontos = 15.0
            else:
                pontos = 0.0

            resultado[tec_clean] = {
                "perc_pecas_indiv": perc,
                "pontos_pecas_indiv": pontos,
                "total_chamados_com_peca": total_pecas
            }
        return resultado, fonte_pecas

    # =========================================================================
    # 7. ORQUESTRADOR GERAL DE APURAÇÃO MENSAL
    # =========================================================================
    def calcular_pontuacao_geral(self, mes: int, ano: int) -> Dict[str, Any]:
        """
        Orquestra a apuração mensal executando cada módulo de KPI de forma isolada
        e realizando o upsert em lote na tabela tb_apuracao_mensal.
        Não contabiliza chamados de Urnas Eletrônicas na pontuação da campanha.
        """
        start_time = time.time()
        ano_mes_str = f"{ano:04d}-{mes:02d}"
        mes_ano_ref = date(ano, mes, 1)
        now_ts = datetime.now()

        print(f"[MOTOR ANALÍTICO MODULAR] Iniciando apuração para {ano_mes_str}...")

        conn = self.pg_client._get_connection()
        with _get_dict_cursor(conn) as cur:
            tec_chamados: Dict[str, int] = {}
            tec_chamados_comp: Dict[str, int] = {}
            raw_aliases_by_norm: Dict[str, set] = {}

            def _absorver_fonte_chamados(rows: List[Dict[str, Any]], has_comp: bool = True) -> None:
                src_ch: Dict[str, int] = {}
                src_comp: Dict[str, int] = {}
                for r in rows:
                    t_name = r["tecnico_nome"]
                    t_norm = self._norm_name(t_name)
                    if not t_norm:
                        continue
                    cnt = int(r["total_chamados"] or 0)
                    src_ch[t_norm] = src_ch.get(t_norm, 0) + cnt
                    if has_comp:
                        cnt_comp = int(r["chamados_computacionais"] or r["total_chamados"] or 0)
                        src_comp[t_norm] = src_comp.get(t_norm, 0) + cnt_comp
                    aliases_set = raw_aliases_by_norm.setdefault(t_norm, set())
                    if t_name:
                        aliases_set.add(t_name)
                    for raw_n in (r.get("raw_nomes") or []):
                        if raw_n:
                            aliases_set.add(raw_n)

                for t_norm, cnt in src_ch.items():
                    if cnt > tec_chamados.get(t_norm, 0):
                        tec_chamados[t_norm] = cnt
                    best_ch = tec_chamados.get(t_norm, 0)
                    for alias_n in raw_aliases_by_norm.get(t_norm, ()):
                        tec_chamados[alias_n] = best_ch

                if has_comp:
                    for t_norm, cnt_comp in src_comp.items():
                        if cnt_comp > tec_chamados_comp.get(t_norm, 0):
                            tec_chamados_comp[t_norm] = cnt_comp
                        best_comp = tec_chamados_comp.get(t_norm, 0)
                        for alias_n in raw_aliases_by_norm.get(t_norm, ()):
                            tec_chamados_comp[alias_n] = best_comp

            # 1. Total de Chamados por Técnico (alimentado com prioridade por chamados_sla, excluindo urnas)
            cur.execute(f"""
                SELECT 
                    {self._sql_norm_nome("tecnico_nome")} AS tecnico_nome,
                    ARRAY_AGG(DISTINCT UPPER(TRIM(tecnico_nome))) AS raw_nomes,
                    COUNT(*) AS total_chamados,
                    COUNT(*) FILTER (WHERE UPPER(COALESCE(equipamento, '')) IN ('DESKTOP', 'NOTEBOOK', 'ALL IN ONE', 'DESKTOP AIO', 'MINIPRO', '')) AS chamados_computacionais
                FROM chamados_sla
                WHERE TO_CHAR(ft, 'YYYY-MM') = '{ano_mes_str}'
                  AND tecnico_nome IS NOT NULL AND TRIM(tecnico_nome) != ''
                  AND UPPER(COALESCE(tipo, '')) = 'ATENDIMENTO ON SITE'
                  AND NOT (UPPER(COALESCE(equipamento, '')) LIKE '%URNA%' OR projeto IN ('H3-02956', 'H3-03509'))
                GROUP BY 1;
            """)
            _absorver_fonte_chamados(cur.fetchall(), has_comp=True)

            # Complementa com tb_chamado caso haja registros adicionais (excluindo urnas da campanha)
            cur.execute(f"""
                SELECT 
                    {self._sql_norm_nome("tecnico_nome")} AS tecnico_nome,
                    ARRAY_AGG(DISTINCT UPPER(TRIM(tecnico_nome))) AS raw_nomes,
                    COUNT(*) AS total_chamados,
                    COUNT(*) FILTER (WHERE UPPER(COALESCE(equipamento, '')) IN ('DESKTOP', 'NOTEBOOK', 'ALL IN ONE', 'DESKTOP AIO', 'MINIPRO', '')) AS chamados_computacionais
                FROM tb_chamado
                WHERE TO_CHAR(ft, 'YYYY-MM') = '{ano_mes_str}'
                  AND tecnico_nome IS NOT NULL AND TRIM(tecnico_nome) != ''
                  AND NOT COALESCE(is_urna, false)
                GROUP BY 1;
            """)
            _absorver_fonte_chamados(cur.fetchall(), has_comp=True)

            # Fallback para chamados (Databricks) caso necessário (excluindo urnas e encerramentos inválidos Base DL)
            if not tec_chamados:
                cur.execute(f"""
                    SELECT 
                        {self._sql_norm_nome("tecnico_nome")} AS tecnico_nome,
                        ARRAY_AGG(DISTINCT UPPER(TRIM(tecnico_nome))) AS raw_nomes,
                        COUNT(*) AS total_chamados,
                        COUNT(*) FILTER (WHERE UPPER(COALESCE(tipo_equipamento, '')) IN ('DESKTOP', 'NOTEBOOK', 'ALL IN ONE', 'DESKTOP AIO', 'MINIPRO', '')) AS chamados_computacionais
                    FROM chamados
                    WHERE TO_CHAR(ft, 'YYYY-MM') = '{ano_mes_str}'
                      AND tecnico_nome IS NOT NULL AND TRIM(tecnico_nome) != ''
                      AND UPPER(COALESCE(tipo, '')) = 'ATENDIMENTO ON SITE'
                      AND UPPER(COALESCE(encdesc, '')) NOT IN ('IMPRODUTIVO', 'ORÇAMENTO', 'ORCAMENTO', 'CANCELADO', 'GARANTIA ALL COVERED')
                      AND (texto_encerrado IS NULL OR (texto_encerrado NOT ILIKE '%CANCELAD%' AND texto_encerrado NOT ILIKE '%IMPRODUTIV%'))
                      AND NOT (UPPER(COALESCE(tipo_equipamento, '')) LIKE '%URNA%' OR projeto IN ('H3-02956', 'H3-03509'))
                    GROUP BY 1;
                """)
                _absorver_fonte_chamados(cur.fetchall(), has_comp=True)

            # Denominador dedicado para Reincidência Individual (tb_encerrados_rrc com FT e encerramento no mês)
            # Evita inflar o denominador de Peças (FT) via MAX() cruzado.
            tec_chamados_rrc: Dict[str, int] = {}
            cur.execute(f"""
                SELECT 
                    {self._sql_norm_nome("tecnico_nome")} AS tecnico_nome,
                    ARRAY_AGG(DISTINCT UPPER(TRIM(tecnico_nome))) AS raw_nomes,
                    COUNT(*) AS total_chamados
                FROM tb_encerrados_rrc
                WHERE TO_CHAR(COALESCE(encerramento, ft), 'YYYY-MM') = '{ano_mes_str}'
                  AND UPPER(COALESCE(encerramento_desc, 'ENCERRAMENTO')) = 'ENCERRAMENTO'
                  AND (ft IS NULL OR DATE_TRUNC('month', ft) = DATE_TRUNC('month', encerramento))
                  AND tecnico_nome IS NOT NULL AND TRIM(tecnico_nome) != ''
                  AND NOT (UPPER(COALESCE(equipamento, '')) LIKE '%URNA%' OR projeto IN ('H3-02956', 'H3-03509'))
                GROUP BY 1;
            """)
            rrc_rows_denom = cur.fetchall()
            for r_enc in rrc_rows_denom:
                t_name = r_enc["tecnico_nome"]
                t_norm = self._norm_name(t_name)
                if not t_norm:
                    continue
                cnt_enc = int(r_enc["total_chamados"] or 0)
                tec_chamados_rrc[t_norm] = tec_chamados_rrc.get(t_norm, 0) + cnt_enc
                aliases_set = raw_aliases_by_norm.setdefault(t_norm, set())
                if t_name:
                    aliases_set.add(t_name)
                for raw_n in (r_enc.get("raw_nomes") or []):
                    if raw_n:
                        aliases_set.add(raw_n)
            for t_norm, aliases_set in raw_aliases_by_norm.items():
                if t_norm in tec_chamados_rrc:
                    for alias_n in aliases_set:
                        tec_chamados_rrc[alias_n] = tec_chamados_rrc[t_norm]
            if not tec_chamados_rrc:
                tec_chamados_rrc = dict(tec_chamados)

            # 1b. Carrega técnicos cadastrados + proteção anti-colisão para aliases explícitos (nome_databricks)
            mes_ini_date = mes_ano_ref
            _, ultimo_dia_mes = calendar.monthrange(mes_ini_date.year, mes_ini_date.month)
            mes_fim_date = date(mes_ini_date.year, mes_ini_date.month, ultimo_dia_mes)

            cur.execute("""
                SELECT UPPER(TRIM(COALESCE(nome_completo, ''))) AS nome_up
                FROM tb_colaborador
                WHERE nome_completo IS NOT NULL AND TRIM(nome_completo) != '';
            """)
            all_nomes_completos = {self._norm_name(rn["nome_up"]) for rn in cur.fetchall() if rn.get("nome_up")}

            cur.execute("""
                SELECT 
                    c.id_colaborador AS id_tecnico,
                    c.nome_completo,
                    c.nome_databricks,
                    c.matricula,
                    c.status_colaborador,
                    COALESCE(c.tipo_contrato, 'proprio') AS tipo_contrato,
                    c.data_inicio_ferias,
                    c.data_fim_ferias,
                    c.ct_codigo_base,
                    c.ct_codigo_emprestimo,
                    COALESCE(NULLIF(TRIM(c.ct_codigo_emprestimo), ''), c.ct_codigo_base) AS ct_codigo,
                    COALESCE(b.atp_resumidas, b.uf, b.cidade) AS atp_resumidas,
                    b.uf
                FROM tb_colaborador c
                LEFT JOIN tb_base_atp b ON COALESCE(NULLIF(TRIM(c.ct_codigo_emprestimo), ''), c.ct_codigo_base) = b.ct_codigo
                WHERE c.status_colaborador IN ('Ativo', 'Emprestado', 'Férias')
                   OR EXISTS (
                       SELECT 1 FROM tb_colaborador_ferias cf
                       WHERE cf.id_colaborador = c.id_colaborador
                         AND cf.ativo = TRUE AND cf.data_inicio <= %s AND cf.data_fim >= %s
                   )
                ORDER BY c.nome_completo;
            """, (mes_fim_date, mes_ini_date))
            tecnicos = cur.fetchall()

            def _aliases_tec(t_row: Dict[str, Any]) -> List[str]:
                res_a: List[str] = []
                n_up = (t_row.get("nome_completo") or "").strip().upper()
                n_cl = self._norm_name(n_up)
                for val in (n_up, n_cl):
                    if val and val not in res_a:
                        res_a.append(val)
                db_up = (t_row.get("nome_databricks") or "").strip().upper()
                db_cl = self._norm_name(db_up)
                # Só aceita nome_databricks explícito se não colidir com nome_completo de nenhum outro colaborador
                if db_cl and db_cl != n_cl and db_cl not in all_nomes_completos:
                    for val in (db_up, db_cl):
                        if val and val not in res_a:
                            res_a.append(val)
                return res_a

            for tec_row in tecnicos:
                aliases_t = _aliases_tec(tec_row)
                if len(aliases_t) > 1:
                    best_ch = max(tec_chamados.get(a, 0) for a in aliases_t)
                    if best_ch > 0:
                        for a in aliases_t:
                            if best_ch > tec_chamados.get(a, 0):
                                tec_chamados[a] = best_ch
                    best_rrc = max(tec_chamados_rrc.get(a, 0) for a in aliases_t)
                    if best_rrc > 0:
                        for a in aliases_t:
                            if best_rrc > tec_chamados_rrc.get(a, 0):
                                tec_chamados_rrc[a] = best_rrc
                    best_comp = max(tec_chamados_comp.get(a, 0) for a in aliases_t)
                    if best_comp > 0:
                        for a in aliases_t:
                            if best_comp > tec_chamados_comp.get(a, 0):
                                tec_chamados_comp[a] = best_comp

            # 2. Execução Independente de Cada Módulo de KPI
            sla_data = self._calcular_sla_equipe(cur, ano_mes_str)
            perdas_data = self._calcular_perdas_equipe(cur, ano_mes_str)
            reinc_eq_data, tcac_dict, fonte_rrc_denominador = self._calcular_reincidencia_equipe(cur, ano_mes_str, sla_data)
            reinc_ind_data = self._calcular_reincidencia_individual(cur, ano_mes_str, tec_chamados_rrc, tcac_dict)
            pecas_data, fonte_pecas = self._calcular_consumo_pecas_individual(cur, ano_mes_str, tec_chamados)

            # Identifica fonte de reincidência
            cur.execute(f"SELECT COUNT(*) AS total FROM reincidentes WHERE TO_CHAR(encerramento_rrc, 'YYYY-MM') = '{ano_mes_str}';")
            row_reinc = cur.fetchone()
            fonte_reincidencia = "DATABRICKS_REINCIDENTES" if (row_reinc and row_reinc["total"] > 0) else "PLANILHA_BI"

            # 1c. Mapa de Base predominante de atendimento por técnico no mês (para garantir vínculo de Equipe do Atendimento)
            tec_ct_atendimento: Dict[str, str] = {}
            cur.execute(f"""
                SELECT {self._sql_norm_nome("tecnico_nome")} AS tec_nome,
                       TRIM(assistencia_centro_trabalho) AS ct_codigo,
                       COUNT(*) AS qtd
                FROM tb_chamado
                WHERE TO_CHAR(ft, 'YYYY-MM') = '{ano_mes_str}'
                  AND tecnico_nome IS NOT NULL AND TRIM(tecnico_nome) != ''
                  AND assistencia_centro_trabalho IS NOT NULL AND TRIM(assistencia_centro_trabalho) != ''
                  AND NOT COALESCE(is_urna, false)
                GROUP BY 1, 2
                ORDER BY 1, 3 DESC;
            """)
            ct_counts_by_tec: Dict[str, Dict[str, int]] = {}
            for rct in cur.fetchall():
                t_norm = self._norm_name(rct["tec_nome"])
                ct_val = str(rct["ct_codigo"] or "").strip()
                if not t_norm or not ct_val:
                    continue
                by_ct = ct_counts_by_tec.setdefault(t_norm, {})
                by_ct[ct_val] = by_ct.get(ct_val, 0) + int(rct["qtd"] or 0)
            for t_norm, by_ct in ct_counts_by_tec.items():
                tec_ct_atendimento[t_norm] = max(by_ct.items(), key=lambda item: item[1])[0]

            # Carrega lookup completo de tb_base_atp por ct_codigo
            cur.execute("SELECT DISTINCT ON (ct_codigo) ct_codigo, atp_resumidas, uf, cidade FROM tb_base_atp WHERE ct_codigo IS NOT NULL;")
            base_info_by_ct: Dict[str, Dict[str, Any]] = {}
            for rb in cur.fetchall():
                base_info_by_ct[str(rb["ct_codigo"]).strip()] = rb

            # Carrega janelas de férias ativas que intersectam o mês de referência
            cur.execute("""
                SELECT id_colaborador, data_inicio, data_fim
                FROM tb_colaborador_ferias
                WHERE ativo = TRUE
                  AND data_inicio <= %s AND data_fim >= %s
                ORDER BY updated_at DESC, id_ferias DESC;
            """, (mes_fim_date, mes_ini_date))
            ferias_por_colab: Dict[int, Tuple[date, date]] = {}
            for rf in cur.fetchall():
                cid = int(rf["id_colaborador"])
                if cid not in ferias_por_colab:
                    ferias_por_colab[cid] = (rf["data_inicio"], rf["data_fim"])

            def _fmt_brl(val: float) -> str:
                return f"R$ {val:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

            # 4. Montagem dos Registros Consolidados
            records_to_insert = []
            for tec in tecnicos:
                tec_id = tec["id_tecnico"]
                aliases_tec = _aliases_tec(tec)
                status_colab = (tec.get("status_colaborador") or "Ativo").strip()
                tipo_contrato = (tec.get("tipo_contrato") or "proprio").strip().lower()

                total_ch = max((tec_chamados.get(a, 0) for a in aliases_tec), default=0)
                if status_colab == "Férias" and total_ch == 0:
                    continue

                # Para Emprestado, resolve prioritariamente a equipe do atendimento (ct_codigo_emprestimo ou CT predominante no mês)
                ct_cod = str(tec.get("ct_codigo") or "").strip()
                if status_colab == "Emprestado" and not (tec.get("ct_codigo_emprestimo") or "").strip():
                    ct_atend = next((tec_ct_atendimento[a] for a in aliases_tec if a in tec_ct_atendimento), None)
                    if ct_atend:
                        ct_cod = ct_atend

                b_info = base_info_by_ct.get(ct_cod) or {}
                uf_eff = b_info.get("uf") or tec.get("uf")
                atp_eff = b_info.get("atp_resumidas") or b_info.get("uf") or b_info.get("cidade") or tec.get("atp_resumidas")
                base_norm = self._normalizar_base(uf_eff, atp_eff)

                # Valores de Equipe (sempre vinculados à equipe do atendimento)
                kpi_sla = sla_data.get(base_norm) or sla_data.get(ct_cod, {"perc_sla": 0.0, "pontos_sla": 0.0})
                kpi_perd = perdas_data.get(base_norm) or perdas_data.get(ct_cod, {"perc_perdas": 0.0, "pontos_perdas": 20.0})
                kpi_rrc_eq = reinc_eq_data.get(base_norm) or reinc_eq_data.get(ct_cod, {"perc_reinc_equipe": 0.0, "pontos_reinc_equipe": 15.0})

                # Valores Individuais (100% dos chamados atendidos pelo técnico no período via igualdade exata dos aliases)
                kpi_rrc_ind = next((reinc_ind_data[a] for a in aliases_tec if a in reinc_ind_data), {"perc_reinc_indiv": 0.0, "pontos_reinc_indiv": 0.0})
                kpi_pecas = next((pecas_data[a] for a in aliases_tec if a in pecas_data), {"perc_pecas_indiv": 0.0, "pontos_pecas_indiv": 0.0})

                # Se o técnico teve atendimentos e não teve reincidência / peças, pontua meta máxima
                if total_ch > 0:
                    if not any(a in reinc_ind_data for a in aliases_tec):
                        kpi_rrc_ind = {"perc_reinc_indiv": 0.0, "pontos_reinc_indiv": 15.0}
                    if not any(a in pecas_data for a in aliases_tec):
                        kpi_pecas = {"perc_pecas_indiv": 0.0, "pontos_pecas_indiv": 15.0}

                pts_sla = float(kpi_sla["pontos_sla"])
                pts_perd = float(kpi_perd["pontos_perdas"])
                pts_rrc_eq = float(kpi_rrc_eq["pontos_reinc_equipe"])
                pts_rrc_ind = float(kpi_rrc_ind["pontos_reinc_indiv"])
                pts_pecas = float(kpi_pecas["pontos_pecas_indiv"])

                pts_total = round(pts_sla + pts_perd + pts_rrc_eq + pts_rrc_ind + pts_pecas, 2)
                elegivel = bool(pts_total >= 70.0 and total_ch > 0 and tipo_contrato != "temporario")
                motivo = None
                if tipo_contrato == "temporario":
                    motivo = "Contrato Temporário (inelegível)"
                elif total_ch == 0:
                    motivo = "Sem atendimentos no período"
                elif pts_total < 70.0:
                    motivo = "Pontuação abaixo da nota de corte (70 pts)"

                # Premiação integral por faixa
                premio_integral = 0.0
                faixa_label = "Inelegível"
                if elegivel:
                    if pts_total >= 90.0:
                        premio_integral = 300.0
                        faixa_label = "1º Prêmio (R$ 300)"
                    elif pts_total >= 80.0:
                        premio_integral = 200.0
                        faixa_label = "2º Prêmio (R$ 200)"
                    elif pts_total >= 70.0:
                        premio_integral = 100.0
                        faixa_label = "3º Prêmio (R$ 100)"

                # Cálculo proporcional de férias por dias corridos no ciclo vigente
                fator_prop = 1.0
                premio_calc = premio_integral
                justificativa = None
                ferias_win = ferias_por_colab.get(tec_id)
                if not ferias_win and tec.get("data_inicio_ferias") and tec.get("data_fim_ferias"):
                    ferias_win = (tec["data_inicio_ferias"], tec["data_fim_ferias"])

                if ferias_win and ferias_win[0] and ferias_win[1]:
                    ini_ov = max(ferias_win[0], mes_ini_date)
                    fim_ov = min(ferias_win[1], mes_fim_date)
                    if ini_ov <= fim_ov:
                        dias_ferias = (fim_ov - ini_ov).days + 1
                        dias_trab = max(0, ultimo_dia_mes - dias_ferias)
                        fator_prop = round(dias_trab / float(ultimo_dia_mes), 4)
                        if elegivel:
                            if dias_trab == 0:
                                elegivel = False
                                premio_calc = 0.0
                                motivo = "Férias durante 100% do ciclo vigente"
                                justificativa = f"Férias integrais ({ini_ov.strftime('%d/%m/%Y')} a {fim_ov.strftime('%d/%m/%Y')}): 0/{ultimo_dia_mes} dias trabalhados."
                            else:
                                premio_calc = round(premio_integral * dias_trab / float(ultimo_dia_mes), 2)
                                pct_trab = (dias_trab / float(ultimo_dia_mes)) * 100.0
                                justificativa = (
                                    f"Férias {ini_ov.strftime('%d/%m/%Y')} a {fim_ov.strftime('%d/%m/%Y')} ({dias_ferias}d): "
                                    f"{dias_trab}/{ultimo_dia_mes} dias trabalhados ({pct_trab:.1f}%) sobre {faixa_label} = {_fmt_brl(premio_calc)}"
                                )
                        else:
                            justificativa = (
                                f"Férias {ini_ov.strftime('%d/%m/%Y')} a {fim_ov.strftime('%d/%m/%Y')} ({dias_ferias}d; "
                                f"{dias_trab}/{ultimo_dia_mes} dias trabalhados). {motivo or ''}".strip()
                            )

                if status_colab == "Emprestado" and elegivel and not justificativa:
                    justificativa = f"Técnico emprestado na base {ct_cod} (KPIs individuais totais + KPI equipe de atendimento)."

                records_to_insert.append((
                    tec_id,
                    mes_ano_ref,
                    self._safe_ratio(kpi_sla["perc_sla"]),
                    pts_sla,
                    self._safe_ratio(kpi_rrc_ind["perc_reinc_indiv"]),
                    pts_rrc_ind,
                    self._safe_ratio(kpi_pecas["perc_pecas_indiv"]),
                    pts_pecas,
                    pts_total,
                    elegivel,
                    motivo,
                    now_ts,
                    total_ch,
                    self._safe_ratio(kpi_perd["perc_perdas"]),
                    pts_perd,
                    self._safe_ratio(kpi_rrc_eq["perc_reinc_equipe"]),
                    pts_rrc_eq,
                    fonte_rrc_denominador,
                    fonte_reincidencia,
                    fonte_pecas,
                    premio_integral,
                    premio_calc,
                    fator_prop,
                    justificativa
                ))

            # 5. Persistência em Lote
            # Remove apenas inativos/afastados ou em férias sem nenhum atendimento
            cur.execute("""
                DELETE FROM tb_apuracao_mensal 
                WHERE mes_ano = %s 
                  AND id_tecnico IN (
                      SELECT id_colaborador FROM tb_colaborador
                      WHERE status_colaborador NOT IN ('Ativo', 'Emprestado', 'Férias')
                  );
            """, (mes_ano_ref,))

            if records_to_insert:
                cur.executemany("""
                    INSERT INTO tb_apuracao_mensal (
                        id_tecnico, mes_ano,
                        atingimento_sla, pontos_sla,
                        atingimento_reincidencia, pontos_reincidencia,
                        atingimento_pecas, pontos_pecas,
                        pontuacao_total, status_elegibilidade, motivo_inelegibilidade,
                        data_calculo, total_chamados,
                        atingimento_perdidos, pontos_perdidos,
                        atingimento_reincidencia_equipe, pontos_reincidencia_equipe,
                        fonte_rrc_denominador, fonte_reincidencia, fonte_pecas,
                        premio_integral, premio_calculado, fator_proporcional, justificativa_premio
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                    )
                    ON CONFLICT (id_tecnico, mes_ano) DO UPDATE SET
                        atingimento_sla = EXCLUDED.atingimento_sla,
                        pontos_sla = EXCLUDED.pontos_sla,
                        atingimento_reincidencia = EXCLUDED.atingimento_reincidencia,
                        pontos_reincidencia = EXCLUDED.pontos_reincidencia,
                        atingimento_pecas = EXCLUDED.atingimento_pecas,
                        pontos_pecas = EXCLUDED.pontos_pecas,
                        pontuacao_total = EXCLUDED.pontuacao_total,
                        status_elegibilidade = EXCLUDED.status_elegibilidade,
                        motivo_inelegibilidade = EXCLUDED.motivo_inelegibilidade,
                        data_calculo = EXCLUDED.data_calculo,
                        total_chamados = EXCLUDED.total_chamados,
                        atingimento_perdidos = EXCLUDED.atingimento_perdidos,
                        pontos_perdidos = EXCLUDED.pontos_perdidos,
                        atingimento_reincidencia_equipe = EXCLUDED.atingimento_reincidencia_equipe,
                        pontos_reincidencia_equipe = EXCLUDED.pontos_reincidencia_equipe,
                        fonte_rrc_denominador = EXCLUDED.fonte_rrc_denominador,
                        fonte_reincidencia = EXCLUDED.fonte_reincidencia,
                        fonte_pecas = EXCLUDED.fonte_pecas,
                        premio_integral = EXCLUDED.premio_integral,
                        premio_calculado = EXCLUDED.premio_calculado,
                        fator_proporcional = EXCLUDED.fator_proporcional,
                        justificativa_premio = EXCLUDED.justificativa_premio;
                """, records_to_insert)
                conn.commit()

        conn.close()
        elapsed = time.time() - start_time
        print(f"[MOTOR ANALÍTICO MODULAR] Apuração de {ano_mes_str} concluída em {elapsed:.2f}s para {len(records_to_insert)} técnicos.")

        return {
            "status": "ok",
            "mes_ano": ano_mes_str,
            "tecnicos_processados": len(records_to_insert),
            "tempo_execucao_segundos": round(elapsed, 2)
        }

    # =========================================================================
    # 8. CONSOLIDAÇÃO BIMESTRAL DA CAMPANHA (FASE 6)
    # =========================================================================
    def consolidar_campanha(self, camp: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Consolida a média da campanha ativa em tb_campanha gerando o registro
        final de elegibilidade na data_fim da campanha (ex: 2026-10-31).
        """
        start_time = time.time()
        conn = self.pg_client._get_connection()
        with _get_dict_cursor(conn) as cur:
            if not camp:
                cur.execute("SELECT id_campanha, data_inicio, data_fim FROM tb_campanha WHERE ativa = true LIMIT 1;")
                camp = cur.fetchone()
            
            if not camp:
                conn.close()
                return {"status": "skipped", "message": "Nenhuma campanha ativa encontrada."}

            dt_inicio: date = camp["data_inicio"]
            dt_fim: date = camp["data_fim"]

            # Identificar todos os meses da campanha (excluindo a própria data final se já existir)
            cur.execute("""
                SELECT DISTINCT mes_ano 
                FROM tb_apuracao_mensal 
                WHERE mes_ano >= %s AND mes_ano <= %s AND mes_ano != %s
                ORDER BY mes_ano;
            """, (dt_inicio, dt_fim, dt_fim))
            meses_camp = [r["mes_ano"] for r in cur.fetchall()]

            # Prioriza meses que possuem atendimentos reais (> 0)
            cur.execute("""
                SELECT DISTINCT mes_ano 
                FROM tb_apuracao_mensal 
                WHERE mes_ano = ANY(%s) AND total_chamados > 0
                ORDER BY mes_ano;
            """, (meses_camp,))
            meses_com_dados = [r["mes_ano"] for r in cur.fetchall()]
            if not meses_com_dados:
                meses_com_dados = meses_camp

            if not meses_com_dados:
                conn.close()
                return {"status": "skipped", "message": "Nenhum mês para consolidar."}

            cur.execute("""
                SELECT 
                    a.id_tecnico,
                    COALESCE(c.tipo_contrato, 'proprio') AS tipo_contrato,
                    AVG(a.atingimento_sla) AS media_sla,
                    AVG(a.pontos_sla) AS media_pontos_sla,
                    AVG(a.atingimento_perdidos) AS media_perdidos,
                    AVG(a.pontos_perdidos) AS media_pontos_perdidos,
                    AVG(a.atingimento_reincidencia_equipe) AS media_rrc_eq,
                    AVG(a.pontos_reincidencia_equipe) AS media_pontos_rrc_eq,
                    AVG(a.atingimento_reincidencia) AS media_rrc_ind,
                    AVG(a.pontos_reincidencia) AS media_pontos_rrc_ind,
                    AVG(a.atingimento_pecas) AS media_pecas,
                    AVG(a.pontos_pecas) AS media_pontos_pecas,
                    AVG(a.pontuacao_total) AS media_pontuacao_total,
                    SUM(a.total_chamados) AS total_chamados_campanha,
                    AVG(COALESCE(a.fator_proporcional, 1.0)) AS media_fator,
                    STRING_AGG(a.justificativa_premio, ' | ') FILTER (WHERE a.justificativa_premio IS NOT NULL) AS justificativas
                FROM tb_apuracao_mensal a
                JOIN tb_colaborador c ON a.id_tecnico = c.id_colaborador
                WHERE a.mes_ano = ANY(%s)
                  AND c.status_colaborador IN ('Ativo', 'Emprestado', 'Férias')
                GROUP BY a.id_tecnico, COALESCE(c.tipo_contrato, 'proprio');
            """, (meses_com_dados,))
            medias = cur.fetchall()

            records_consolidado = []
            for m in medias:
                pts_tot = round(float(m["media_pontuacao_total"] or 0.0), 2)
                total_ch = int(m["total_chamados_campanha"] or 0)
                is_temp = str(m.get("tipo_contrato") or "proprio").lower() == "temporario"
                fator_m = round(float(m.get("media_fator") or 1.0), 4)
                status_elegibilidade = bool(pts_tot >= 70.0 and total_ch > 0 and not is_temp and fator_m > 0)
                motivo = None
                if is_temp:
                    motivo = "Contrato Temporário (inelegível)"
                elif total_ch == 0:
                    motivo = "Sem atendimentos na campanha"
                elif pts_tot < 70.0:
                    motivo = "Pontuação abaixo da nota de corte (70 pts)"

                premio_int_m = 0.0
                if status_elegibilidade:
                    if pts_tot >= 90.0:
                        premio_int_m = 300.0
                    elif pts_tot >= 80.0:
                        premio_int_m = 200.0
                    elif pts_tot >= 70.0:
                        premio_int_m = 100.0
                premio_calc_m = round(premio_int_m * fator_m, 2) if status_elegibilidade else 0.0

                records_consolidado.append((
                    m["id_tecnico"],
                    dt_fim,
                    round(min(1.0, max(0.0, float(m["media_sla"] or 0.0))), 4),
                    round(float(m["media_pontos_sla"] or 0.0), 2),
                    round(min(1.0, max(0.0, float(m["media_rrc_ind"] or 0.0))), 4),
                    round(float(m["media_pontos_rrc_ind"] or 0.0), 2),
                    round(min(1.0, max(0.0, float(m["media_pecas"] or 0.0))), 4),
                    round(float(m["media_pontos_pecas"] or 0.0), 2),
                    pts_tot,
                    status_elegibilidade,
                    motivo,
                    datetime.now(),
                    total_ch,
                    round(float(m["media_perdidos"] or 0.0), 4),
                    round(float(m["media_pontos_perdidos"] or 0.0), 2),
                    round(float(m["media_rrc_eq"] or 0.0), 4),
                    round(float(m["media_pontos_rrc_eq"] or 0.0), 2),
                    premio_int_m,
                    premio_calc_m,
                    fator_m,
                    m.get("justificativas")
                ))

            cur.execute("""
                DELETE FROM tb_apuracao_mensal 
                WHERE mes_ano = %s 
                  AND id_tecnico IN (
                      SELECT id_colaborador FROM tb_colaborador WHERE status_colaborador NOT IN ('Ativo', 'Emprestado', 'Férias')
                  );
            """, (dt_fim,))

            cur.executemany("""
                INSERT INTO tb_apuracao_mensal (
                    id_tecnico, mes_ano, 
                    atingimento_sla, pontos_sla,
                    atingimento_reincidencia, pontos_reincidencia,
                    atingimento_pecas, pontos_pecas,
                    pontuacao_total, status_elegibilidade, motivo_inelegibilidade,
                    data_calculo, total_chamados,
                    atingimento_perdidos, pontos_perdidos,
                    atingimento_reincidencia_equipe, pontos_reincidencia_equipe,
                    premio_integral, premio_calculado, fator_proporcional, justificativa_premio
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                )
                ON CONFLICT (id_tecnico, mes_ano) DO UPDATE SET
                    atingimento_sla = EXCLUDED.atingimento_sla,
                    pontos_sla = EXCLUDED.pontos_sla,
                    atingimento_reincidencia = EXCLUDED.atingimento_reincidencia,
                    pontos_reincidencia = EXCLUDED.pontos_reincidencia,
                    atingimento_pecas = EXCLUDED.atingimento_pecas,
                    pontos_pecas = EXCLUDED.pontos_pecas,
                    pontuacao_total = EXCLUDED.pontuacao_total,
                    status_elegibilidade = EXCLUDED.status_elegibilidade,
                    motivo_inelegibilidade = EXCLUDED.motivo_inelegibilidade,
                    data_calculo = EXCLUDED.data_calculo,
                    total_chamados = EXCLUDED.total_chamados,
                    atingimento_perdidos = EXCLUDED.atingimento_perdidos,
                    pontos_perdidos = EXCLUDED.pontos_perdidos,
                    atingimento_reincidencia_equipe = EXCLUDED.atingimento_reincidencia_equipe,
                    pontos_reincidencia_equipe = EXCLUDED.pontos_reincidencia_equipe,
                    premio_integral = EXCLUDED.premio_integral,
                    premio_calculado = EXCLUDED.premio_calculado,
                    fator_proporcional = EXCLUDED.fator_proporcional,
                    justificativa_premio = EXCLUDED.justificativa_premio;
            """, records_consolidado)
            conn.commit()
        conn.close()

        elapsed = time.time() - start_time
        print(f"[MOTOR ANALÍTICO MODULAR] Consolidação da Campanha concluída em {elapsed:.2f}s para {len(records_consolidado)} técnicos.")
        return {"status": "ok", "tipo": "consolidacao_campanha", "mes_consolidado": str(dt_fim), "tecnicos_consolidados": len(records_consolidado), "tempo_segundos": round(elapsed, 2)}

    # Compatibilidade retroativa
    def calcular_media_campanha_fase6(self, ano: int = 2026) -> Dict[str, Any]:
        return self.consolidar_campanha()

    # =========================================================================
    # 9. GESTÃO E CÁLCULO DA CAMPANHA ATIVA
    # =========================================================================
    def calcular_campanha_ativa(self) -> Dict[str, Any]:
        """
        Lê a campanha ativa em tb_campanha, apura todos os meses do ciclo ativo
        e executa a consolidação bimestral de elegibilidade final.
        """
        start_time = time.time()
        conn = self.pg_client._get_connection()
        
        with _get_dict_cursor(conn) as cur:
            cur.execute("""
                SELECT id_campanha, data_inicio, data_fim, ativa, duracao_meses
                FROM tb_campanha
                WHERE ativa = true
                ORDER BY id_campanha DESC
                LIMIT 1;
            """)
            camp = cur.fetchone()

        conn.close()

        if not camp:
            raise ValueError("Nenhuma campanha ativa encontrada no banco de dados (tb_campanha).")

        dt_inicio: date = camp["data_inicio"]
        dt_fim: date = camp["data_fim"]

        # Determinar todos os meses no intervalo da campanha
        meses_processados = []
        ano_corrente = dt_inicio.year
        mes_corrente = dt_inicio.month

        while (ano_corrente < dt_fim.year) or (ano_corrente == dt_fim.year and mes_corrente <= dt_fim.month):
            res_mes = self.calcular_pontuacao_geral(mes=mes_corrente, ano=ano_corrente)
            meses_processados.append(res_mes)
            
            # Avançar para o próximo mês
            if mes_corrente == 12:
                mes_corrente = 1
                ano_corrente += 1
            else:
                mes_corrente += 1

        # Executar consolidação bimestral da campanha ativa
        res_consolidacao = self.consolidar_campanha(camp=camp)

        elapsed = round(time.time() - start_time, 2)
        print(f"[MOTOR ANALÍTICO MODULAR] Recálculo da Campanha Ativa #{camp['id_campanha']} concluído em {elapsed}s.")

        return {
            "status": "success",
            "campanha_id": camp["id_campanha"],
            "periodo": {
                "data_inicio": str(dt_inicio),
                "data_fim": str(dt_fim)
            },
            "meses_processados": meses_processados,
            "consolidacao_final": res_consolidacao,
            "tempo_total_segundos": elapsed
        }
