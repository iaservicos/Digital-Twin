import logging
import re
import calendar
from typing import Optional, List, Dict, Any, Tuple
from datetime import date, datetime

try:
    from backend_python.core.database import get_db_cursor
except ImportError:
    try:
        from core.database import get_db_cursor
    except ImportError:
        from api.core.database import get_db_cursor

logger = logging.getLogger(__name__)

MESES_NOMES = {
    1: "Janeiro", 2: "Fevereiro", 3: "Março", 4: "Abril",
    5: "Maio", 6: "Junho", 7: "Julho", 8: "Agosto",
    9: "Setembro", 10: "Outubro", 11: "Novembro", 12: "Dezembro"
}

def formatar_label_mes(d: Optional[date]) -> str:
    if not d:
        return "Mês"
    if d.day > 27:
        return "Média Final"
    return MESES_NOMES.get(d.month, "Mês")

def val_to_pct(val) -> float:
    if val is None:
        return 0.0
    v = float(val)
    return round(v * 100.0, 2)

def val_to_double(val) -> float:
    if val is None:
        return 0.0
    return round(float(val), 2)

def carregar_lookup_bases() -> Dict[str, str]:
    """Mapeia ct_codigo para Cidade/UF."""
    lookup = {}
    try:
        with get_db_cursor() as cur:
            cur.execute("SELECT ct_codigo, cidade, uf, nome_atp FROM tb_base_atp WHERE ct_codigo IS NOT NULL;")
            for b in cur.fetchall():
                ct = b["ct_codigo"]
                cidade = (b.get("cidade") or "").strip().title()
                uf = (b.get("uf") or "").strip().upper()
                if cidade and uf:
                    lookup[ct] = f"{cidade} - {uf}"
                elif cidade:
                    lookup[ct] = cidade
                elif b.get("nome_atp"):
                    lookup[ct] = b["nome_atp"].strip().title()
    except Exception as e:
        logger.warning(f"Erro ao carregar lookup de bases: {e}")
    return lookup

def resolver_intervalo_datas(
    cur,
    mesAno: Optional[Any] = None,
    dataInicio: Optional[Any] = None,
    dataFim: Optional[Any] = None,
    campanhaId: Optional[Any] = None
) -> Tuple[datetime, datetime]:
    """Retorna (data_inicio, data_fim) dinamicamente a partir do PostgreSQL, parâmetros de campanha ou mesAno."""
    # 1. Se dataInicio e dataFim explícitos forem fornecidos
    d_ini_str = str(dataInicio).strip() if dataInicio and str(dataInicio).strip() and str(dataInicio).lower() != 'none' else None
    d_fim_str = str(dataFim).strip() if dataFim and str(dataFim).strip() and str(dataFim).lower() != 'none' else None

    mes_str = (mesAno if isinstance(mesAno, str) else "") or ""
    mes_lower = mes_str.strip().lower()
    is_campanha_completa = not mes_lower or mes_lower in [
        "campanha inteira", "média final", "media final", "campanha", "total", "todos", "all"
    ]

    # Se tiver datas explícitas e o usuário não estiver pedindo um mês específico diferente
    if d_ini_str and d_fim_str and (is_campanha_completa or mes_lower in d_ini_str or mes_lower in d_fim_str):
        try:
            d_ini = datetime.fromisoformat(d_ini_str.replace('Z', '+00:00'))
            d_fim = datetime.fromisoformat(d_fim_str.replace('Z', '+00:00'))
            if len(d_ini_str) == 10:
                d_ini = datetime.combine(d_ini.date(), datetime.min.time())
            if len(d_fim_str) == 10:
                d_fim = datetime.combine(d_fim.date(), datetime.max.time())
            return d_ini, d_fim
        except Exception:
            pass

    # 2. Resolução da Campanha (por ID ou Ativa)
    c_id = None
    if campanhaId and str(campanhaId).isdigit() and int(campanhaId) > 0:
        c_id = int(campanhaId)

    camp = None
    if c_id:
        try:
            cur.execute("SELECT id_campanha, data_inicio, data_fim FROM tb_campanha WHERE id_campanha = %s LIMIT 1;", (c_id,))
            camp = cur.fetchone()
        except Exception:
            camp = None

    if not camp:
        try:
            cur.execute("SELECT id_campanha, data_inicio, data_fim FROM tb_campanha WHERE ativa = true ORDER BY id_campanha DESC LIMIT 1;")
            camp = cur.fetchone()
        except Exception:
            camp = None

    ano_default = camp["data_inicio"].year if camp and camp.get("data_inicio") else datetime.now().year

    # Se for campanha inteira / média final e encontramos a campanha
    if is_campanha_completa and camp and camp.get("data_inicio") and camp.get("data_fim"):
        return datetime.combine(camp["data_inicio"], datetime.min.time()), datetime.combine(camp["data_fim"], datetime.max.time())

    # Se d_ini_str e d_fim_str foram informados diretamente
    if d_ini_str and d_fim_str:
        try:
            d_ini = datetime.fromisoformat(d_ini_str.replace('Z', '+00:00'))
            d_fim = datetime.fromisoformat(d_fim_str.replace('Z', '+00:00'))
            if len(d_ini_str) == 10:
                d_ini = datetime.combine(d_ini.date(), datetime.min.time())
            if len(d_fim_str) == 10:
                d_fim = datetime.combine(d_fim.date(), datetime.max.time())
            return d_ini, d_fim
        except Exception:
            pass

    # 3. Formato YYYY-MM-DD
    if len(mes_str) == 10 and mes_str[4] == '-' and mes_str[7] == '-':
        try:
            d = date.fromisoformat(mes_str)
            ano = d.year
            mes = d.month
            _, last_day = calendar.monthrange(ano, mes)
            return datetime(ano, mes, 1, 0, 0, 0), datetime(ano, mes, last_day, 23, 59, 59, 999999)
        except Exception:
            pass

    # 4. Formato MM/YYYY
    if "/" in mes_str:
        parts = mes_str.strip().split("/")
        if len(parts) == 2:
            try:
                mes = int(parts[0])
                ano = int(parts[1])
                _, last_day = calendar.monthrange(ano, mes)
                return datetime(ano, mes, 1, 0, 0, 0), datetime(ano, mes, last_day, 23, 59, 59, 999999)
            except Exception:
                pass

    # 5. Formato YYYY-MM
    if len(mes_str) >= 7 and mes_str[4] == '-':
        try:
            ano = int(mes_str[:4])
            mes = int(mes_str[5:7])
            _, last_day = calendar.monthrange(ano, mes)
            return datetime(ano, mes, 1, 0, 0, 0), datetime(ano, mes, last_day, 23, 59, 59, 999999)
        except Exception:
            pass

    # 6. Mapeamento textual completo de meses (Janeiro a Dezembro)
    mapa_meses = {
        "jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6,
        "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12
    }
    ano_match = re.search(r'\b(20\d\d)\b', mes_str)
    ano_alvo = int(ano_match.group(1)) if ano_match else ano_default

    for prefixo, num_mes in mapa_meses.items():
        if prefixo in mes_lower or mes_lower == str(num_mes):
            _, last_day = calendar.monthrange(ano_alvo, num_mes)
            return datetime(ano_alvo, num_mes, 1, 0, 0, 0), datetime(ano_alvo, num_mes, last_day, 23, 59, 59, 999999)

    # 7. Fallback para as datas da campanha
    if camp and camp.get("data_inicio") and camp.get("data_fim"):
        return datetime.combine(camp["data_inicio"], datetime.min.time()), datetime.combine(camp["data_fim"], datetime.max.time())

    # 8. Fallback para o mês corrente real
    hoje = datetime.now()
    _, last_day = calendar.monthrange(hoje.year, hoje.month)
    return datetime(hoje.year, hoje.month, 1, 0, 0, 0), datetime(hoje.year, hoje.month, last_day, 23, 59, 59, 999999)

def safe_int(val: Any) -> Optional[int]:
    if val is None:
        return None
    try:
        if isinstance(val, (int, float)):
            return int(val)
        if isinstance(val, str) and val.strip().isdigit():
            return int(val.strip())
    except Exception:
        pass
    return None

def resolver_codigo_atp(cur, equipe_input: Any) -> Optional[str]:
    """Valida ou resolve um parâmetro de equipe/base para o código numérico oficial da ATP (ct_codigo)."""
    if equipe_input is None or not isinstance(equipe_input, (str, int)):
        return None
    val = str(equipe_input).strip()
    if not val or val.lower() == 'all':
        return None
    # 1. Se já for o ct_codigo numérico direto existente em tb_base_atp ativa
    cur.execute("SELECT ct_codigo FROM tb_base_atp WHERE ct_codigo = %s AND COALESCE(ativa, true) = true LIMIT 1;", (val,))
    row = cur.fetchone()
    if row and row.get("ct_codigo"):
        return str(row["ct_codigo"])
    # 2. Se for sigla/UF ou nome da ATP ativa
    cur.execute("""
        SELECT ct_codigo FROM tb_base_atp 
        WHERE COALESCE(ativa, true) = true
          AND (
              UPPER(TRIM(atp_resumidas)) = UPPER(TRIM(%s))
              OR UPPER(TRIM(uf)) = UPPER(TRIM(%s))
              OR UPPER(TRIM(nome_atp)) ILIKE UPPER(TRIM(%s))
          )
        LIMIT 1;
    """, (val, val, f"%{val}%"))
    row2 = cur.fetchone()
    if row2 and row2.get("ct_codigo"):
        return str(row2["ct_codigo"])
    return val

def resolver_cts_equipe(cur, equipe_input: Any) -> List[str]:
    """
    Expande um código/sigla de equipe para todos os ct_codigos ativos do mesmo polo operacional (atp_resumidas),
    garantindo paridade entre Painel de Supervisão, Visão do Técnico e apuração oficial em polos multi-CT.
    """
    if equipe_input is None or not isinstance(equipe_input, (str, int)):
        return []
    val = str(equipe_input).strip()
    if not val or val.lower() == 'all':
        return []

    cur.execute("""
        SELECT ct_codigo, atp_resumidas, uf
        FROM tb_base_atp
        WHERE ct_codigo = %s AND COALESCE(ativa, true) = true
        LIMIT 1;
    """, (val,))
    row = cur.fetchone()
    if row:
        atp = (row.get("atp_resumidas") or "").strip().upper()
        uf = (row.get("uf") or "").strip().upper()
        if atp in ("PE", "AL") or (not atp and uf in ("PE", "AL")):
            cur.execute("""
                SELECT DISTINCT ct_codigo
                FROM tb_base_atp
                WHERE COALESCE(ativa, true) = true
                  AND ct_codigo IS NOT NULL
                  AND uf IN ('PE', 'AL')
                  AND UPPER(TRIM(COALESCE(atp_resumidas, ''))) IN ('PE', 'AL')
                ORDER BY ct_codigo;
            """)
            cts = [str(r["ct_codigo"]).strip() for r in cur.fetchall() if r.get("ct_codigo")]
            if cts:
                return cts
        if atp in ("RO", "AC") or (not atp and uf in ("RO", "AC")):
            cur.execute("""
                SELECT DISTINCT ct_codigo
                FROM tb_base_atp
                WHERE COALESCE(ativa, true) = true
                  AND ct_codigo IS NOT NULL
                  AND uf IN ('RO', 'AC')
                  AND UPPER(TRIM(COALESCE(atp_resumidas, ''))) IN ('RO', 'AC')
                ORDER BY ct_codigo;
            """)
            cts = [str(r["ct_codigo"]).strip() for r in cur.fetchall() if r.get("ct_codigo")]
            if cts:
                return cts
        if atp:
            cur.execute("""
                SELECT DISTINCT ct_codigo
                FROM tb_base_atp
                WHERE COALESCE(ativa, true) = true
                  AND ct_codigo IS NOT NULL
                  AND UPPER(TRIM(atp_resumidas)) = UPPER(TRIM(%s))
                ORDER BY ct_codigo;
            """, (atp,))
            cts = [str(r["ct_codigo"]).strip() for r in cur.fetchall() if r.get("ct_codigo")]
            if cts:
                return cts
        return [str(row["ct_codigo"]).strip()]

    cur.execute("""
        SELECT DISTINCT ct_codigo
        FROM tb_base_atp
        WHERE COALESCE(ativa, true) = true
          AND ct_codigo IS NOT NULL
          AND (
              UPPER(TRIM(atp_resumidas)) = UPPER(TRIM(%s))
              OR UPPER(TRIM(uf)) = UPPER(TRIM(%s))
              OR UPPER(TRIM(nome_atp)) ILIKE UPPER(TRIM(%s))
              OR (UPPER(TRIM(%s)) IN ('PE', 'AL') AND uf IN ('PE', 'AL') AND UPPER(TRIM(COALESCE(atp_resumidas, ''))) IN ('PE', 'AL'))
              OR (UPPER(TRIM(%s)) IN ('RO', 'AC') AND uf IN ('RO', 'AC') AND UPPER(TRIM(COALESCE(atp_resumidas, ''))) IN ('RO', 'AC'))
          )
        ORDER BY ct_codigo;
    """, (val, val, f"%{val}%", val, val))
    cts = [str(r["ct_codigo"]).strip() for r in cur.fetchall() if r.get("ct_codigo")]
    return cts if cts else [val]

def resolver_cts_supervisor(cur, id_supervisor: Optional[int]) -> List[str]:
    """Retorna lista distinta de ct_codigos ativos sob gestão direta ou co-supervisão (equipe ativa)."""
    sup_id = safe_int(id_supervisor)
    if not sup_id:
        return []
    cur.execute("""
        SELECT DISTINCT ct_codigo
        FROM (
            SELECT b.ct_codigo
            FROM tb_base_atp b
            WHERE b.id_supervisor = %s
              AND COALESCE(b.ativa, true) = true
              AND b.ct_codigo IS NOT NULL
              AND TRIM(b.ct_codigo) != ''
            UNION
            SELECT t.codigo_base_atp AS ct_codigo
            FROM tb_tecnico t
            JOIN tb_base_atp ba ON ba.ct_codigo = t.codigo_base_atp AND COALESCE(ba.ativa, true) = true
            WHERE t.id_supervisor = %s
              AND COALESCE(t.ativo, true) = true
              AND COALESCE(t.status_colaborador, 'Ativo') IN ('Ativo', 'Emprestado')
              AND t.codigo_base_atp IS NOT NULL
              AND TRIM(t.codigo_base_atp) != ''
            UNION
            SELECT t.codigo_base_atp_emprestimo AS ct_codigo
            FROM tb_tecnico t
            JOIN tb_base_atp ba ON ba.ct_codigo = t.codigo_base_atp_emprestimo AND COALESCE(ba.ativa, true) = true
            WHERE t.id_supervisor_emprestimo = %s
              AND COALESCE(t.ativo, true) = true
              AND COALESCE(t.status_colaborador, 'Ativo') IN ('Ativo', 'Emprestado')
              AND t.codigo_base_atp_emprestimo IS NOT NULL
              AND TRIM(t.codigo_base_atp_emprestimo) != ''
        ) sub
        ORDER BY ct_codigo;
    """, (sup_id, sup_id, sup_id))
    return [str(r["ct_codigo"]).strip() for r in cur.fetchall() if r.get("ct_codigo")]

def resolver_ct_codigos_perdas(cur, equipe_input: Any = None, id_tecnico: int = 0, id_supervisor: Optional[int] = None) -> List[str]:
    """Resolve todos os ct_codigos ativos de uma base ATP, equipe, supervisor ou do técnico fornecido."""
    if equipe_input and str(equipe_input).strip().lower() != 'all':
        return resolver_cts_equipe(cur, equipe_input)

    if id_supervisor:
        return resolver_cts_supervisor(cur, id_supervisor)

    if id_tecnico and id_tecnico > 0:
        cur.execute("""
            SELECT c.ct_codigo_base, b.atp_resumidas, b.uf 
            FROM tb_colaborador c
            LEFT JOIN tb_base_atp b ON b.ct_codigo = c.ct_codigo_base AND COALESCE(b.ativa, true) = true
            WHERE c.id_colaborador = %s
            LIMIT 1;
        """, (id_tecnico,))
        row = cur.fetchone()
        if not row or not row.get("ct_codigo_base"):
            cur.execute("""
                SELECT tb.ct_codigo, b.atp_resumidas, b.uf
                FROM tb_tecnico_base tb
                JOIN tb_base_atp b ON b.ct_codigo = tb.ct_codigo AND COALESCE(b.ativa, true) = true
                WHERE tb.id_tecnico = %s
                LIMIT 1;
            """, (id_tecnico,))
            row = cur.fetchone()
        if row:
            uf = row.get("uf")
            atp = row.get("atp_resumidas") or uf
            if atp:
                return resolver_cts_equipe(cur, atp)
            ct = row.get("ct_codigo_base") or row.get("ct_codigo")
            if ct:
                return [str(ct)]

    # Se nenhum filtro for especificado (visão geral da operação), retorna as ATPs próprias ativas da campanha
    cur.execute("""
        SELECT DISTINCT ct_codigo 
        FROM tb_base_atp 
        WHERE tipo_atp IN ('FILIAL SP', 'FILIAL MG', 'PRÓPRIA SEM SP')
          AND COALESCE(ativa, true) = true
          AND ct_codigo IS NOT NULL;
    """)
    rows = cur.fetchall()
    return [str(r["ct_codigo"]) for r in rows if r.get("ct_codigo")]


def extrair_componente_laudo(texto: Optional[str], defeito: Optional[str] = None) -> Tuple[Optional[str], Optional[str]]:
    """Extrai o subgrupo e a descrição do componente a partir do laudo / texto de encerramento do chamado."""
    if not texto and not defeito:
        return None, None
    t = (texto or "").upper()
    d = (defeito or "").upper()

    mapeamentos = [
        (r"\b(PLM|PLACA M[AÃ]E|MOTHERBOARD)\b", "Placa Mãe", "Placa Mãe"),
        (r"\b(PL CONEX[AÃ]O|PLACA DE CONEX[AÃ]O|PLACA CONEX[AÃ]O|PLACA CINEX[AÃ]O|PLACA I/O|PLACA SUB|SUB PLACA|BOARD I/O|PL CONECTOR|PLACA DA FONTE)\b", "Placa I/O / Conexão", "Placa de Conexão"),
        (r"\b(LCD|TELA|DISPLAY|PAINEL)\b", "Tela / LCD", "Painel / Tela LCD"),
        (r"\b(BATERIA|BATER)\b", "Bateria", "Bateria"),
        (r"\b(TECLADO|TECL)\b", "Teclado", "Teclado"),
        (r"\b(SSD|NVME|M\.2)\b", "SSD", "Unidade SSD"),
        (r"\b(HARD DISK|HD|HDD)\b", "HD", "Disco Rígido (HD)"),
        (r"\b(MEMORIA|MEMÓRIA|RAM|DDR[345]?)\b", "Memória", "Módulo de Memória RAM"),
        (r"\b(FONTE|CARREGADOR|ADAPTADOR AC)\b", "Fonte / Carregador", "Fonte de Alimentação"),
        (r"\b(COOLER|VENTOINHA|DISSIPADOR)\b", "Cooler / Térmico", "Cooler / Dissipador Térmico"),
        (r"\b(CABO FLAT|FLAT|CONECTOR|DC JACK|DC-JACK)\b", "Cabos / Conectores", "Cabo Flat / Conector"),
        (r"\b(TAMPA|CARCACA|CARCAÇA|MOLDURA|BEZEL|DOBRADI[CÇ]A)\b", "Gabinete / Carcaça", "Gabinete / Carcaça"),
        (r"\b(WEBCAM|CAMERA|CÂMERA)\b", "Câmera / WebCam", "Módulo de Câmera"),
        (r"\b(ALTO FALANTE|AUTO FALANTE|SPEAKER|SOM)\b", "Alto Falante / Som", "Alto Falantes"),
        (r"\b(WIFI|WI-FI|WIRELESS|PLACA DE REDE)\b", "Placa Wi-Fi / Rede", "Placa de Rede / Wi-Fi"),
    ]

    solucao_match = re.search(r"(?:SOLUCAO|SOLUÇÃO)[:\s]+([^\r\n]+)", t)
    diag_match = re.search(r"(?:DIAGNOSTICO|DIAGNÓSTICO|FALHA IDENTIFICADA)[:\s]+([^\r\n]+)", t)
    trecho = (solucao_match.group(1) if solucao_match else "") or (diag_match.group(1) if diag_match else "")

    for padrao, subgrupo, nome_padrao in mapeamentos:
        if (trecho and re.search(padrao, trecho)) or re.search(padrao, t) or re.search(padrao, d):
            nome_final = nome_padrao
            if solucao_match:
                s = solucao_match.group(1).strip()
                s_limpo = re.sub(r"^(TROCA D[AEO]|SUBSTITUI[CÇ][AÃ]O D[AEO]|EFETUADO TROCA D[AEO]|REALIZADO TROCA D[AEO])\s+", "", s, flags=re.IGNORECASE).strip(". ")
                s_limpo = re.sub(r"\bCINEX[AÃ]O\b", "CONEXÃO", s_limpo, flags=re.IGNORECASE)
                s_limpo = re.sub(r"\bPL\b", "PLACA", s_limpo, flags=re.IGNORECASE)
                if s_limpo and len(s_limpo) <= 50 and re.search(padrao, s):
                    nome_final = s_limpo.title()
            return subgrupo, nome_final

    return None, None


# ==============================================================================
# CLÁUSULA UNIFICADA DE EXPURGO DE REINCIDÊNCIAS INVÁLIDAS
# Expulsa: Varejo, Prioritários '-', Urnas, Improdutivos, Cancelados, Orçamentos,
# Bancadas/Centros de Trabalho, Logística, N1 e Sem Defeito / Falha Não Encontrada
# ==============================================================================
SQL_EXCLUSAO_REINCIDENTES_INVALIDOS = """
    NOT (
        -- 1. Segmentos fora do escopo corporativo/governo
        (r.segmento_rrc IS NOT NULL AND r.segmento_rrc NOT IN ('PI-GOVERNO', 'PI-CORPORA'))
        
        -- 2. Prioritários inválidos (exclui não prioritários '-')
        OR (r.prioritario IS NOT NULL AND r.prioritario NOT IN ('PROJETO', 'LOCAÇÃO', 'TABELA', 'PLATAFORMA', 'LOCAÃ‡ÃƒO'))

        -- 3. Projetos especiais e Urnas
        OR UPPER(COALESCE(r.projeto_rrc, '')) IN ('H3-02956', 'H3-03509')
        OR UPPER(COALESCE(r.projeto_anterior, '')) IN ('H3-02956', 'H3-03509')
        OR UPPER(COALESCE(r.equipamento, '')) LIKE '%%URNA%%'

        -- 4. Centros de trabalho, bancadas, códigos numéricos ou sem técnico anterior
        OR r.tecnico_nome_anterior IS NULL
        OR TRIM(r.tecnico_nome_anterior) = ''
        OR r.tecnico_nome_anterior ~ '^[0-9]'
        OR UPPER(r.tecnico_nome_anterior) LIKE '11S%%'
        OR UPPER(r.tecnico_nome_anterior) LIKE '2OLA%%'
        OR UPPER(r.tecnico_nome_anterior) LIKE '%%BANCADA%%'
        OR UPPER(r.tecnico_nome_anterior) LIKE '%%LABORATORIO%%'
        OR UPPER(r.tecnico_nome_anterior) = 'N1 POSITIVO'

        -- 5. Status ou defeito improdutivo, cancelado, orçamento, garantia all covered, FNE
        OR UPPER(COALESCE(r.encdesc_anterio, '')) IN ('IMPRODUTIVO', 'CANCELADO', 'ORÇAMENTO', 'ORCAMENTO', 'GARANTIA ALL COVERED', 'ENCERRAMENTO - FALHA NÃO ENCONTRADA')
        OR UPPER(COALESCE(r.encdesc_rrc, '')) IN ('IMPRODUTIVO', 'CANCELADO', 'ORÇAMENTO', 'ORCAMENTO', 'GARANTIA ALL COVERED', 'ENCERRAMENTO - FALHA NÃO ENCONTRADA')
        OR UPPER(COALESCE(r.defeito_anterior, '')) IN ('IMPRODUTIVO', 'CANCELADO', 'ORÇAMENTO', 'ORCAMENTO')
        OR UPPER(COALESCE(r.defeito_rrc, '')) IN ('IMPRODUTIVO', 'CANCELADO', 'ORÇAMENTO', 'ORCAMENTO')

        -- 6. Ocorrências não técnicas (Logística, N1, Sem Defeito, Periféricos)
        OR UPPER(COALESCE(r.ocorrencia_chamado_anterior, '')) IN ('EQUIPAMENTO SEM DEFEITO', 'RESOLUÇÃO NO N1', 'RESOLUCAO NO N1', 'TRANSFERENCIA ENTRE BASES', 'BACKUP EM TRANSPORTE', 'INDISPONIBILIDADE DO CLIENTE', 'TROCA DE PERIFÉRICOS', 'TROCA DE PERIFERICOS')
        OR UPPER(COALESCE(r.ocorrencia_chamado_rrc, '')) IN ('EQUIPAMENTO SEM DEFEITO', 'RESOLUÇÃO NO N1', 'RESOLUCAO NO N1', 'TRANSFERENCIA ENTRE BASES', 'BACKUP EM TRANSPORTE', 'INDISPONIBILIDADE DO CLIENTE', 'TROCA DE PERIFÉRICOS', 'TROCA DE PERIFERICOS')

        -- 7. Textos indicando improdutivo, cancelado, erro de abertura, orçamento
        OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%%IMPRODUTIV%%'
        OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%%CANCELAD%%'
        OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%%ERRO NA ABERTURA%%'
        OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%%ERRO DE ABERTURA%%'
        OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%%ORÇAMENTO%%'
        OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%%ORCAMENTO%%'

        OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%%IMPRODUTIV%%'
        OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%%CANCELAD%%'
        OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%%ERRO NA ABERTURA%%'
        OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%%ERRO DE ABERTURA%%'
        OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%%ORÇAMENTO%%'
        OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%%ORCAMENTO%%'

        -- 8. Sem defeito / Falha Não Encontrada (FNE) em laudo (independente de flag de peça)
        OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%%FALHA NÃO ENCONTRADA%%'
        OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%%FALHA NAO ENCONTRADA%%'
        OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%%FNE -%%'
        OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%%EQUIPAMENTO OPERACIONAL, SEM DEFEITO%%'
        OR UPPER(COALESCE(r.texto_encerrado_anterior, '')) LIKE '%%SEM DEFEITO%%'
        OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%%FALHA NÃO ENCONTRADA%%'
        OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%%FALHA NAO ENCONTRADA%%'
        OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%%FNE -%%'
        OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%%EQUIPAMENTO OPERACIONAL, SEM DEFEITO%%'
        OR UPPER(COALESCE(r.texto_encerrado_rrc, '')) LIKE '%%SEM DEFEITO%%'

        -- 9. Status na tabela chamados (caso exista na base)
        OR EXISTS (
            SELECT 1 FROM chamados ch 
            WHERE ch.chamado = r.chamado_anterior 
              AND (
                  UPPER(COALESCE(ch.encdesc, '')) IN ('IMPRODUTIVO', 'CANCELADO', 'ORÇAMENTO', 'ORCAMENTO', 'GARANTIA ALL COVERED', 'ENCERRAMENTO - FALHA NÃO ENCONTRADA')
                  OR UPPER(COALESCE(ch.ocorrencia_chamado, '')) IN ('EQUIPAMENTO SEM DEFEITO', 'RESOLUÇÃO NO N1', 'TRANSFERENCIA ENTRE BASES', 'BACKUP EM TRANSPORTE')
              )
        )
        OR EXISTS (
            SELECT 1 FROM chamados ch 
            WHERE ch.chamado = r.chamado_rrc 
              AND (
                  UPPER(COALESCE(ch.encdesc, '')) IN ('IMPRODUTIVO', 'CANCELADO', 'ORÇAMENTO', 'ORCAMENTO', 'GARANTIA ALL COVERED', 'ENCERRAMENTO - FALHA NÃO ENCONTRADA')
                  OR UPPER(COALESCE(ch.ocorrencia_chamado, '')) IN ('EQUIPAMENTO SEM DEFEITO', 'RESOLUÇÃO NO N1', 'TRANSFERENCIA ENTRE BASES', 'BACKUP EM TRANSPORTE')
              )
        )

        -- 10. Janela regulamentar de até 90 dias (3 meses)
        OR (r.meses_rrc IS NOT NULL AND r.meses_rrc NOT IN (1, 2, 3))
    )
"""

