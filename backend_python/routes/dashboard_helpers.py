import json
import logging
import re
import calendar
import unicodedata
from typing import Optional, List, Dict, Any, Tuple
from datetime import date, datetime, timedelta, timezone
from fastapi import HTTPException

try:
    from zoneinfo import ZoneInfo
except ImportError:
    ZoneInfo = None  # pragma: no cover

try:
    from backend_python.core.database import get_db_cursor
except ImportError:
    try:
        from core.database import get_db_cursor
    except ImportError:
        from api.core.database import get_db_cursor

logger = logging.getLogger(__name__)

_BRT_FALLBACK = timezone(timedelta(hours=-3))


def agora_brasilia() -> datetime:
    """Retorna a data e hora atual no fuso horário oficial de Brasília (UTC-3)."""
    if ZoneInfo is not None:
        try:
            return datetime.now(ZoneInfo("America/Sao_Paulo"))
        except Exception:
            pass
    return datetime.now(timezone.utc).astimezone(_BRT_FALLBACK)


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
          )
        ORDER BY ct_codigo;
    """, (val, val, f"%{val}%"))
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
        WHERE tipo_atp IN ('FILIAL SP', 'FILIAL MG', 'PRÓPRIA SEM SP', 'POSITIVO')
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

def agrupar_eventos_por_semana_periodo(
    rows: List[Dict[str, Any]],
    d_ini: datetime,
    d_fim: datetime,
    date_key: str = "dia",
    count_key: str = "qtd",
) -> List[Dict[str, Any]]:
    """
    Agrupa contagens diárias em blocos semanais a partir do início do período:
    - Dentro de um mês (<= 31 dias): Sem 1 (dias 1-7), Sem 2 (8-14), Sem 3 (15-21),
      Sem 4 (22-28) e Sem 5 (29-31, quando aplicável), evitando semanas fantasmas (Sem 6).
    - Para intervalos > 31 dias: semanas consecutivas de 7 dias.
    """
    ini_date = d_ini.date()
    fim_date = d_fim.date()
    total_dias = max(1, (fim_date - ini_date).days + 1)

    if total_dias <= 28:
        num_semanas = 4
        max_idx = 3
    elif total_dias <= 31:
        num_semanas = 5
        max_idx = 4
    else:
        num_semanas = (total_dias + 6) // 7
        max_idx = num_semanas - 1

    semanas = [{"label": f"Sem {i + 1}", "value": 0} for i in range(num_semanas)]

    for r in rows:
        raw_dt = r.get(date_key)
        if not raw_dt:
            continue
        dt_val = raw_dt.date() if isinstance(raw_dt, datetime) else raw_dt
        if isinstance(dt_val, str):
            try:
                dt_val = datetime.strptime(dt_val[:10], "%Y-%m-%d").date()
            except Exception:
                continue
        if not isinstance(dt_val, date):
            continue
        offset = (dt_val - ini_date).days
        if offset < 0:
            continue
        idx = min(offset // 7, max_idx)
        semanas[idx]["value"] += int(r.get(count_key) or 0)

    return semanas


def _coletar_chaves_tecnicos(cur, tec_rows: List[Dict[str, Any]]) -> List[str]:
    """Coleta aliases exatos e matrículas normalizadas (ASCII) de uma lista de técnicos."""
    chaves: List[str] = []
    for tr in tec_rows:
        if tr.get("id_tecnico"):
            _, al_tr = resolver_nomes_exatos_tecnico(cur, int(tr["id_tecnico"]))
            for a in al_tr:
                if a not in chaves:
                    chaves.append(a)
        elif tr.get("nome_completo") and tr["nome_completo"].strip():
            n_a = normalizar_nome_ascii(tr["nome_completo"])
            if n_a and n_a not in chaves:
                chaves.append(n_a)
        if tr.get("matricula") and tr["matricula"].strip():
            m_a = normalizar_nome_ascii(tr["matricula"])
            if m_a and m_a not in chaves:
                chaves.append(m_a)
    return chaves


MULTI_UF_PAIRED_CTS = frozenset(
    {"89009780", "89007090", "89007091", "89000650", "89000651", "89001910", "89001911"}
)


def sql_ct_efetivo_expr(ct_expr: str, uf_expr: str) -> str:
    """
    Mapeia CT fisico multi-UF + UF do chamado para o CT logico da Base ATP.
    Mantem separacao estrita entre PE/AL, AM/AP e RO/AC sem depender de CT sintetico no Databricks.
    """
    ct_clean = f"TRIM(COALESCE({ct_expr}, ''))"
    uf_norm = f"UPPER(TRIM(COALESCE({uf_expr}, '')))"
    return (
        f"CASE "
        f"WHEN {ct_clean} IN ('89009780', '89007090') AND {uf_norm} = 'AL' THEN '89007091' "
        f"WHEN {ct_clean} = '89000650' AND {uf_norm} = 'AP' THEN '89000651' "
        f"WHEN {ct_clean} = '89001910' AND {uf_norm} = 'AC' THEN '89001911' "
        f"ELSE {ct_clean} "
        f"END"
    )


def sql_ct_efetivo_chamado_expr(alias_c: str = "c") -> str:
    """Expressao SQL de CT efetivo para tb_chamado / chamados usando detentor_uf."""
    return sql_ct_efetivo_expr(f"{alias_c}.assistencia_centro_trabalho", f"{alias_c}.detentor_uf")


def construir_filtro_cts_chamado_multi_uf(
    cts: List[str],
    ct_expr: Optional[str] = None,
    uf_expr: Optional[str] = None,
    alias_c: str = "c",
) -> Tuple[str, List[Any]]:
    """Constroi predicado SQL para lista de CTs considerando o desmembramento PE/AL, AM/AP e RO/AC."""
    clean_cts = [str(ct).strip() for ct in (cts or []) if str(ct).strip()]
    if not clean_cts:
        return "1 = 0", []
    target_ct = ct_expr or f"{alias_c}.assistencia_centro_trabalho"
    target_uf = uf_expr or f"{alias_c}.detentor_uf"
    if not (set(clean_cts) & MULTI_UF_PAIRED_CTS):
        if len(clean_cts) == 1:
            return f"TRIM(COALESCE({target_ct}, '')) = %s", [clean_cts[0]]
        return f"TRIM(COALESCE({target_ct}, '')) = ANY(%s)", [clean_cts]
    eff_expr = sql_ct_efetivo_expr(target_ct, target_uf)
    return f"{eff_expr} = ANY(%s)", [clean_cts]


def construir_filtro_reincidente_cts_multi_uf(cts: List[str], alias_r: str = "r") -> Tuple[str, List[Any]]:
    """Constroi predicado SQL para reincidentes.ct_anterior com desmembramento multi-UF via detentor_uf."""
    clean_cts = [str(ct).strip() for ct in (cts or []) if str(ct).strip()]
    if not clean_cts:
        return "1 = 0", []
    if not (set(clean_cts) & MULTI_UF_PAIRED_CTS):
        return f"{alias_r}.ct_anterior = ANY(%s)", [clean_cts]
    uf_lookup = (
        f"COALESCE("
        f"(SELECT NULLIF(TRIM(tc_uf.detentor_uf), '') FROM tb_chamado tc_uf WHERE tc_uf.chamado::text = {alias_r}.chamado_anterior::text LIMIT 1), "
        f"(SELECT NULLIF(TRIM(ch_uf.detentor_uf), '') FROM chamados ch_uf WHERE ch_uf.chamado = {alias_r}.chamado_anterior::text LIMIT 1), "
        f"NULLIF(TRIM({alias_r}.cliente_uf_rrc), '')"
        f")"
    )
    eff_expr = sql_ct_efetivo_expr(f"{alias_r}.ct_anterior", uf_lookup)
    return f"{eff_expr} = ANY(%s)", [clean_cts]


def aplicar_escopo_reincidentes(
    cur,
    where_conds: List[str],
    params: List[Any],
    id_tecnico: int,
    equipe_val: Optional[str],
    sup_id: Optional[int],
    mode: Optional[str] = None,
) -> None:
    """Aplica o filtro de escopo (técnico individual ou polo/equipe/supervisor) nas consultas de reincidentes."""
    modo = (mode or "").strip().lower()

    if id_tecnico > 0:
        if modo == "equipe":
            cts_polo: List[str] = []
            if equipe_val:
                cts_polo = resolver_cts_equipe(cur, equipe_val)
            else:
                cur.execute("""
                    SELECT COALESCE(
                        NULLIF(TRIM(t.codigo_base_atp_emprestimo), ''),
                        NULLIF(TRIM(t.codigo_base_atp), ''),
                        (
                            SELECT tb.ct_codigo
                            FROM tb_tecnico_base tb
                            JOIN tb_base_atp ba ON ba.ct_codigo = tb.ct_codigo AND COALESCE(ba.ativa, true) = true
                            WHERE tb.id_tecnico = t.id_tecnico
                            LIMIT 1
                        )
                    ) AS ct_codigo
                    FROM tb_tecnico t
                    WHERE t.id_tecnico = %s
                    LIMIT 1;
                """, (id_tecnico,))
                row_ct = cur.fetchone()
                ct_tec = (row_ct.get("ct_codigo") or "").strip() if row_ct else ""
                if ct_tec:
                    cts_polo = resolver_cts_equipe(cur, ct_tec)

            if cts_polo:
                pred_reinc, p_reinc = construir_filtro_reincidente_cts_multi_uf(cts_polo, alias_r="r")
                where_conds.append(pred_reinc)
                params.extend(p_reinc)
            elif sup_id:
                cts_sup = resolver_cts_supervisor(cur, sup_id)
                if cts_sup:
                    pred_reinc, p_reinc = construir_filtro_reincidente_cts_multi_uf(cts_sup, alias_r="r")
                    where_conds.append(pred_reinc)
                    params.extend(p_reinc)
                else:
                    where_conds.append("1=0")
            else:
                where_conds.append("1=0")
            return

        _, aliases_tec = resolver_nomes_exatos_tecnico(cur, id_tecnico)
        cur.execute("SELECT matricula FROM tb_colaborador WHERE id_colaborador = %s LIMIT 1;", (id_tecnico,))
        t = cur.fetchone()
        mat_tec = normalizar_nome_ascii(t["matricula"]) if (t and t.get("matricula")) else ""
        chaves_ind = list(aliases_tec)
        if mat_tec and mat_tec not in chaves_ind:
            chaves_ind.append(mat_tec)
        if chaves_ind:
            where_conds.append(f"{sql_norm_nome_expr('r.tecnico_nome_anterior')} = ANY(%s)")
            params.append(chaves_ind)
        else:
            where_conds.append("1=0")
        return

    if modo == "individual" and (equipe_val or sup_id):
        if equipe_val:
            cts_polo = resolver_cts_equipe(cur, equipe_val)
            cur.execute("""
                SELECT id_tecnico, nome_completo, nome_databricks, matricula
                FROM tb_tecnico
                WHERE COALESCE(ativo, true) = true
                  AND COALESCE(status_colaborador, 'Ativo') IN ('Ativo', 'Emprestado')
                  AND (codigo_base_atp = ANY(%s) OR codigo_base_atp_emprestimo = ANY(%s));
            """, (cts_polo, cts_polo))
        else:
            cur.execute("""
                SELECT id_tecnico, nome_completo, nome_databricks, matricula
                FROM tb_tecnico
                WHERE COALESCE(ativo, true) = true
                  AND COALESCE(status_colaborador, 'Ativo') IN ('Ativo', 'Emprestado')
                  AND (id_supervisor = %s OR id_supervisor_emprestimo = %s);
            """, (sup_id, sup_id))
        chaves = _coletar_chaves_tecnicos(cur, cur.fetchall())
        if chaves:
            where_conds.append(f"{sql_norm_nome_expr('r.tecnico_nome_anterior')} = ANY(%s)")
            params.append(chaves)
        else:
            where_conds.append("1=0")
        return

    if equipe_val:
        cts_polo = resolver_cts_equipe(cur, equipe_val)
        if cts_polo:
            pred_reinc, p_reinc = construir_filtro_reincidente_cts_multi_uf(cts_polo, alias_r="r")
            where_conds.append(pred_reinc)
            params.extend(p_reinc)
        else:
            where_conds.append("1=0")
    elif sup_id:
        cts_sup = resolver_cts_supervisor(cur, sup_id)
        if cts_sup:
            pred_reinc, p_reinc = construir_filtro_reincidente_cts_multi_uf(cts_sup, alias_r="r")
            where_conds.append(pred_reinc)
            params.extend(p_reinc)
        else:
            cur.execute(
                "SELECT id_tecnico, nome_completo, matricula FROM tb_tecnico WHERE id_supervisor = %s OR id_supervisor_emprestimo = %s;",
                (sup_id, sup_id),
            )
            nomes_tecs = _coletar_chaves_tecnicos(cur, cur.fetchall())
            if nomes_tecs:
                where_conds.append(f"{sql_norm_nome_expr('r.tecnico_nome_anterior')} = ANY(%s)")
                params.append(nomes_tecs)
            else:
                where_conds.append("1=0")
    else:
        where_conds.append("r.ct_anterior IN (SELECT ct_codigo FROM tb_base_atp WHERE tipo_atp IN ('FILIAL SP', 'FILIAL MG', 'PRÓPRIA SEM SP', 'POSITIVO') AND COALESCE(ativa, true) = true)")


REGEX_PECAS_ESTRUTURAIS_NAO_ELEGIVEIS = (
    r"(TAMPA|COVER|MOLDURA|BEZEL|CARCACA|CARCAÇA|PALMREST|GABINETE|"
    r"TOP CASE|BOTTOM CASE|DOBRADIC|DOBRADIÇ|HINGE|BRACKET|CADDY|GAVETA|"
    r"TECLAD|BOTAO|BOTÃO|ADESIV|\mADES|\mCABO\M|\mCABLE\M|\mFLAT\M|SUPORTE)"
)


def sql_exclusao_pecas_estruturais(col_aplic: str, col_solic: str) -> str:
    """Exclui peças estruturais/carcaça ou acessórios mal classificados em grupos elegíveis no ERP."""
    return (
        f"UPPER(COALESCE(NULLIF(TRIM({col_aplic}), ''), {col_solic}, '')) "
        f"!~ '{REGEX_PECAS_ESTRUTURAIS_NAO_ELEGIVEIS}'"
    )


def sql_exclusao_ssd_pep_3413(proj_expr: str, col_aplic: str) -> str:
    """Ignora trocas de SSD vinculadas ao PEP H3-03413 (TJ-MT FUNAJURIS / TJ-PB), mantendo demais peças e chamados."""
    return (
        f"NOT (COALESCE({proj_expr}, '') ~ '3413' AND ("
        f"p.grupo_mercadoria_desc = 'SSD' "
        f"OR UPPER(COALESCE(p.subgrupo, '')) = 'SSD' "
        f"OR (UPPER(COALESCE({col_aplic}, '')) ~ '^SSD ' AND UPPER(COALESCE({col_aplic}, '')) !~ '^SUPORTE')"
        f"))"
    )


def sql_exclusao_a008_duplicada_pecas(
    table_name: str = "pecas",
    alias_p: str = "p",
    col_aplic: str = "cod_aplic_desc",
    col_solic: str = "cod_solic_desc",
    pct: str = "%%",
) -> str:
    """Exclui A008 cancelada por A009 da mesma peça ou pareada com A011 idêntica no mesmo chamado."""
    norm_dup = f"UPPER(TRIM(COALESCE(NULLIF(p_dup.{col_aplic}, ''), p_dup.{col_solic}, '')))"
    norm_cur = f"UPPER(TRIM(COALESCE(NULLIF({alias_p}.{col_aplic}, ''), {alias_p}.{col_solic}, '')))"
    return (
        f"NOT ("
        f"UPPER(COALESCE({alias_p}.acao, '')) LIKE '{pct}A008{pct}' "
        f"AND EXISTS ("
        f"SELECT 1 FROM {table_name} p_dup "
        f"WHERE p_dup.chamado = {alias_p}.chamado "
        f"AND (("
        f"(UPPER(COALESCE(p_dup.acao, '')) LIKE '{pct}A009{pct}' OR UPPER(COALESCE(p_dup.acao, '')) LIKE '{pct}SEM NECESSIDADE{pct}') "
        f"AND {norm_dup} = {norm_cur}"
        f") OR ("
        f"UPPER(COALESCE(p_dup.acao, '')) LIKE '{pct}A011{pct}' "
        f"AND UPPER(TRIM(COALESCE(p_dup.{col_aplic}, ''))) != '' "
        f"AND UPPER(TRIM(COALESCE(p_dup.{col_aplic}, ''))) = UPPER(TRIM(COALESCE({alias_p}.{col_aplic}, '')))"
        f"))"
        f")"
        f")"
    )


# ---------------------------------------------------------------------------
# SUP-01: Helpers de Escopo por Supervisor, Torres SP e Localidades BI
# ---------------------------------------------------------------------------

SQL_TRANSLATE_SRC = "'ÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜÇÑÝ'"
SQL_TRANSLATE_DST = "'AAAAAEEEEIIIIOOOOOUUUUCNY'"


def sql_norm_expr(col_expr: str) -> str:
    """Normaliza string SQL para UPPER(TRIM(...)) sem acentos."""
    return f"TRANSLATE(UPPER(TRIM(COALESCE({col_expr}, ''))), {SQL_TRANSLATE_SRC}, {SQL_TRANSLATE_DST})"


def sql_expr_localidade_bi(alias_ch: str = "ch") -> str:
    """Classifica detentor_cidade em Capital, Região Metropolitana ou Interior conforme aba Cidades do Rone."""
    cid_norm = sql_norm_expr(f"{alias_ch}.detentor_cidade")
    ref_norm = sql_norm_expr("cc.cidade_norm")
    return (
        f"COALESCE("
        f"(SELECT cc.classificacao FROM public.tb_cidade_classificacao cc "
        f"WHERE {ref_norm} = {cid_norm} LIMIT 1), "
        f"'Interior')"
    )


def _construir_predicado_sp_torre(sup_id: int, alias_c: str = "c", alias_ch: str = "ch") -> Tuple[str, List[Any]]:
    """Regra empírica da aba Base DL / Bairros SP / tb_base_atp_municipios para CT 2791040 (FILIAL SP)."""
    cid_norm = sql_norm_expr(f"{alias_ch}.detentor_cidade")
    bai_norm = sql_norm_expr(f"{alias_ch}.detentor_bairro")
    bsp_norm = sql_norm_expr("bsp.bairro_norm")
    bsp2_norm = sql_norm_expr("bsp2.bairro_norm")
    mun_norm = sql_norm_expr("m.cidade")

    cond = (
        f"({alias_c}.assistencia_centro_trabalho = '2791040' AND ("
        f"({cid_norm} = 'SAO PAULO' AND ("
        f"EXISTS (SELECT 1 FROM public.tb_bairros_sp bsp WHERE bsp.id_supervisor = %s AND {bai_norm} = {bsp_norm}) "
        f"OR (%s = 3 AND NOT EXISTS (SELECT 1 FROM public.tb_bairros_sp bsp2 WHERE {bai_norm} = {bsp2_norm} AND bsp2.id_supervisor <> 3))"
        f")) "
        f"OR ({cid_norm} <> 'SAO PAULO' AND EXISTS ("
        f"SELECT 1 FROM public.tb_base_atp_municipios m "
        f"WHERE m.ct_codigo = '2791040' AND m.id_supervisor = %s AND {cid_norm} = {mun_norm}"
        f"))"
        f"))"
    )
    return cond, [sup_id, sup_id, sup_id]


def obter_contexto_supervisor_detalhado(cur, current_user: Dict[str, Any]) -> Dict[str, Any]:
    """Resolve o contexto completo do supervisor autenticado via JWT + tb_supervisor_base."""
    role = (current_user.get("role") or "").upper()
    if role in ("MODERADOR", "ROLE_MODERADOR", "SUPER_ADMIN"):
        return {
            "isSupervisor": False,
            "isModerador": True,
            "isGerente": False,
            "isCoordenador": False,
            "idSupervisor": None,
            "isTeste": False,
            "bases": [],
            "ctCodigos": [],
        }

    if role in ("GERENTE", "ROLE_GERENTE"):
        return {
            "isSupervisor": False,
            "isModerador": False,
            "isGerente": True,
            "isCoordenador": False,
            "idSupervisor": None,
            "isTeste": False,
            "bases": [],
            "ctCodigos": [],
        }

    if role in ("PADRAO", "ROLE_PADRAO"):
        return {
            "isSupervisor": False,
            "isModerador": False,
            "isGerente": False,
            "isCoordenador": False,
            "idSupervisor": None,
            "isTeste": False,
            "bases": [],
            "ctCodigos": [],
        }

    cargo_jwt = (current_user.get("cargo") or "").upper()
    if "COORDENADOR" in cargo_jwt:
        return {
            "isSupervisor": False,
            "isModerador": False,
            "isGerente": False,
            "isCoordenador": True,
            "idSupervisor": None,
            "isTeste": False,
            "bases": [],
            "ctCodigos": [],
        }

    user_id = current_user.get("id")
    matricula = (current_user.get("matricula") or "").strip()
    nome_usuario = (current_user.get("nome") or current_user.get("nomeCompleto") or "").strip()

    if user_id or matricula:
        cur.execute(
            """
            SELECT cargo FROM public.tb_colaborador
            WHERE UPPER(TRIM(COALESCE(matricula, ''))) = UPPER(TRIM(%s))
            LIMIT 1;
            """,
            (matricula,),
        )
        row_col = cur.fetchone()
        if row_col and "COORDENADOR" in (row_col.get("cargo") or "").upper():
            return {
                "isSupervisor": False,
                "isModerador": False,
                "isGerente": False,
                "isCoordenador": True,
                "idSupervisor": None,
                "isTeste": False,
                "bases": [],
                "ctCodigos": [],
            }
        if user_id:
            cur.execute("SELECT cargo FROM public.tb_tecnico WHERE id_tecnico = %s LIMIT 1;", (user_id,))
            row_tec = cur.fetchone()
            if row_tec and "COORDENADOR" in (row_tec.get("cargo") or "").upper():
                return {
                    "isSupervisor": False,
                    "isModerador": False,
                    "isGerente": False,
                    "isCoordenador": True,
                    "idSupervisor": None,
                    "isTeste": False,
                    "bases": [],
                    "ctCodigos": [],
                }

    sup_id = current_user.get("idSupervisor") or current_user.get("id_supervisor")
    if not sup_id:
        cur.execute(
            """
            SELECT id_supervisor
            FROM public.tb_supervisor
            WHERE (id_usuario IS NOT NULL AND id_usuario = %s)
               OR (NULLIF(%s, '') IS NOT NULL AND UPPER(TRIM(matricula)) = UPPER(TRIM(%s)))
               OR (NULLIF(%s, '') IS NOT NULL AND UPPER(TRIM(nome_completo)) = UPPER(TRIM(%s)))
            LIMIT 1;
            """,
            (user_id, matricula, matricula, nome_usuario, nome_usuario),
        )
        sup_row = cur.fetchone()
        sup_id = sup_row["id_supervisor"] if sup_row else None

    if not sup_id:
        return {
            "isSupervisor": True,
            "isModerador": False,
            "isGerente": False,
            "isCoordenador": False,
            "idSupervisor": None,
            "isTeste": False,
            "bases": [],
            "ctCodigos": [],
        }

    return obter_contexto_supervisor_por_id(cur, int(sup_id))


def obter_contexto_supervisor_por_id(cur, sup_id: int) -> Dict[str, Any]:
    """Resolve contexto completo (bases ATP, torres, cidades, flag sandbox) para um id_supervisor específico."""
    cur.execute(
        """
        SELECT
            sb.ct_codigo,
            COALESCE(NULLIF(TRIM(sb.nome_exibicao), ''), ba.nome_atp, sb.ct_codigo) AS nome_base,
            sb.torre_label,
            COALESCE(NULLIF(TRIM(sb.tipo_atp), ''), ba.tipo_atp, 'COMPLETA') AS tipo_atp,
            COALESCE(sb.is_teste, FALSE) AS is_teste,
            ba.cidade AS base_cidade,
            ba.uf AS base_uf
        FROM public.tb_supervisor_base sb
        LEFT JOIN public.tb_base_atp ba ON ba.ct_codigo = sb.ct_codigo
        WHERE sb.id_supervisor = %s AND COALESCE(sb.ativo, TRUE) = TRUE
        ORDER BY COALESCE(sb.is_teste, FALSE) ASC, sb.ct_codigo ASC, sb.torre_label ASC NULLS LAST;
        """,
        (sup_id,),
    )
    rows = cur.fetchall()

    if not rows:
        cur.execute(
            """
            SELECT ct_codigo, nome_atp AS nome_base, NULL::varchar AS torre_label,
                   COALESCE(tipo_atp, 'COMPLETA') AS tipo_atp, FALSE AS is_teste,
                   cidade AS base_cidade, uf AS base_uf
            FROM public.tb_base_atp
            WHERE id_supervisor = %s AND COALESCE(ativa, TRUE) = TRUE AND ct_codigo IS NOT NULL
            ORDER BY ct_codigo ASC;
            """,
            (sup_id,),
        )
        rows = cur.fetchall()

    is_teste = (int(sup_id) == 17) or any(bool(r.get("is_teste")) for r in rows)
    bases: List[Dict[str, Any]] = []
    seen_keys = set()
    for r in rows:
        ct = str(r.get("ct_codigo") or "").strip()
        if not ct:
            continue
        if not is_teste and (bool(r.get("is_teste")) or ct == "TESTE-SUP17"):
            continue
        torre = (r.get("torre_label") or "").strip() or None
        key = (ct, torre)
        if key in seen_keys:
            continue
        seen_keys.add(key)
        nome_base = (r.get("nome_base") or ct).strip()
        base_cidade = (r.get("base_cidade") or "").strip().upper() or ("CURITIBA" if is_teste else None)
        base_uf = (r.get("base_uf") or "").strip().upper() or ("PR" if is_teste else None)
        label = f"{ct} — {nome_base}" + (f" • {torre}" if torre else "")
        bases.append(
            {
                "ctCodigo": ct,
                "nomeBase": nome_base,
                "torreLabel": torre,
                "tipoAtp": r.get("tipo_atp") or "COMPLETA",
                "isTeste": bool(r.get("is_teste")),
                "cidade": base_cidade,
                "uf": base_uf,
                "cidades": ["CURITIBA", "PONTA GROSSA"] if is_teste else ([base_cidade] if base_cidade else []),
                "label": label,
            }
        )

    # Enriquecer cada Base ATP real com as cidades efetivamente atendidas (últimos 60 dias na base de chamados)
    ct_codigos = [b["ctCodigo"] for b in bases]
    if not is_teste and sup_id and ct_codigos:
        try:
            where_sup, params_sup = construir_filtro_escopo_supervisor_chamado(
                cur,
                sup_id=int(sup_id),
                ct_filtro=None,
                alias_c="tc",
                alias_ch="tc",
                is_supervisor_restricted=True,
                bases_autorizadas=ct_codigos,
            )
            norm_cid = sql_norm_expr("tc.detentor_cidade")
            ct_eff_tc = sql_ct_efetivo_chamado_expr("tc")
            cur.execute(
                f"""
                SELECT
                    {ct_eff_tc} AS ct_codigo,
                    MAX(UPPER(TRIM(tc.detentor_cidade))) AS cidade_display,
                    {norm_cid} AS cidade_norm,
                    COUNT(*) AS qtd
                FROM public.tb_chamado tc
                WHERE tc.ft >= (SELECT COALESCE(MAX(ft), CURRENT_DATE) - INTERVAL '60 days' FROM public.tb_chamado)
                  AND NULLIF(TRIM(tc.detentor_cidade), '') IS NOT NULL
                  AND {where_sup}
                GROUP BY {ct_eff_tc}, {norm_cid}
                ORDER BY ct_codigo ASC, qtd DESC;
                """,
                tuple(params_sup),
            )
            cidades_por_ct: Dict[str, List[str]] = {}
            for rc in cur.fetchall():
                ct_c = str(rc.get("ct_codigo") or "").strip()
                cid_disp = (rc.get("cidade_display") or "").strip()
                if not ct_c or not cid_disp:
                    continue
                lista_c = cidades_por_ct.setdefault(ct_c, [])
                if cid_disp not in lista_c and len(lista_c) < 40:
                    lista_c.append(cid_disp)

            for b in bases:
                din = cidades_por_ct.get(b["ctCodigo"]) or []
                if din:
                    b["cidades"] = din
                elif b.get("cidade"):
                    b["cidades"] = [b["cidade"]]
        except Exception:
            pass

    return {
        "isSupervisor": True,
        "isModerador": False,
        "isGerente": False,
        "isCoordenador": False,
        "idSupervisor": int(sup_id),
        "isTeste": is_teste,
        "bases": bases,
        "ctCodigos": ct_codigos,
    }


def construir_filtro_escopo_supervisor_chamado(
    cur,
    sup_id: Optional[int],
    ct_filtro: Optional[str] = None,
    alias_c: str = "c",
    alias_ch: str = "ch",
    is_supervisor_restricted: bool = True,
    bases_autorizadas: Optional[List[str]] = None,
) -> Tuple[str, List[Any]]:
    """Monta predicado SQL para chamados (c / ch) respeitando Bases ATP e Torres SP."""
    ct_clean = (ct_filtro or "").strip() or None

    if not is_supervisor_restricted or not sup_id:
        if ct_clean:
            return construir_filtro_cts_chamado_multi_uf([ct_clean], alias_c=alias_c)
        return f"COALESCE({alias_c}.assistencia_centro_trabalho, '') <> 'TESTE-SUP17'", []

    if bases_autorizadas is None:
        cur.execute(
            """
            SELECT ct_codigo FROM public.tb_supervisor_base
            WHERE id_supervisor = %s AND COALESCE(ativo, TRUE) = TRUE
              AND COALESCE(is_teste, FALSE) = FALSE AND ct_codigo <> 'TESTE-SUP17'
            """,
            (sup_id,),
        )
        bases_autorizadas = [str(r["ct_codigo"]).strip() for r in cur.fetchall() if r.get("ct_codigo")]

    bases_set = {str(b).strip() for b in bases_autorizadas if b and str(b).strip() != "TESTE-SUP17"}
    if not bases_set:
        return "1 = 0", []

    if ct_clean:
        if ct_clean not in bases_set:
            return "1 = 0", []
        if ct_clean == "2791040":
            return _construir_predicado_sp_torre(int(sup_id), alias_c=alias_c, alias_ch=alias_ch)
        return construir_filtro_cts_chamado_multi_uf([ct_clean], alias_c=alias_c)

    other_cts = sorted(ct for ct in bases_set if ct != "2791040")
    clauses: List[str] = []
    params: List[Any] = []

    if other_cts:
        other_sql, other_params = construir_filtro_cts_chamado_multi_uf(other_cts, alias_c=alias_c)
        clauses.append(other_sql)
        params.extend(other_params)

    if "2791040" in bases_set:
        sp_sql, sp_params = _construir_predicado_sp_torre(int(sup_id), alias_c=alias_c, alias_ch=alias_ch)
        clauses.append(sp_sql)
        params.extend(sp_params)

    if not clauses:
        return "1 = 0", []
    return "(" + " OR ".join(clauses) + ")", params


def montar_serie_acumulada_mes(
    daily_rows: List[Dict[str, Any]],
    ref_date: Optional[date] = None,
) -> List[Dict[str, Any]]:
    """Monta série acumulada diária preenchendo todos os dias (1..N) do mês de referência."""
    def _pct(num: int, den: int) -> float:
        return round((num / den) * 100.0, 2) if den > 0 else 0.0

    # Descobre ano/mês alvo pela data de referência ou pela última data observada
    if isinstance(ref_date, datetime):
        alvo_date = ref_date.date()
    elif isinstance(ref_date, date):
        alvo_date = ref_date
    else:
        alvo_date = None

    valid_rows = [r for r in daily_rows if r.get("ft") is not None]
    if alvo_date is None and valid_rows:
        last_ft = valid_rows[-1]["ft"]
        alvo_date = last_ft.date() if isinstance(last_ft, datetime) else last_ft
    if alvo_date is None:
        alvo_date = agora_brasilia().date()

    ano_ref, mes_ref = alvo_date.year, alvo_date.month
    _, last_day = calendar.monthrange(ano_ref, mes_ref)

    by_day: Dict[int, Tuple[int, int]] = {}
    for r in valid_rows:
        ft_val = r["ft"]
        ft_d = ft_val.date() if isinstance(ft_val, datetime) else ft_val
        if ft_d.year == ano_ref and ft_d.month == mes_ref:
            d_dia = int(r.get("dentro_dia") or 0)
            t_dia = int(r.get("total_dia") or 0)
            prev_d, prev_t = by_day.get(ft_d.day, (0, 0))
            by_day[ft_d.day] = (prev_d + d_dia, prev_t + t_dia)

    max_data_day = max(by_day.keys(), default=0)
    serie: List[Dict[str, Any]] = []
    acum_dentro = 0
    acum_total = 0

    for day in range(1, last_day + 1):
        dt_iso = date(ano_ref, mes_ref, day).isoformat()
        if day in by_day:
            d_dia, t_dia = by_day[day]
            acum_dentro += d_dia
            acum_total += t_dia
            serie.append({
                "dia": day,
                "data": dt_iso,
                "dentroDia": d_dia,
                "totalDia": t_dia,
                "dentroAcum": acum_dentro,
                "totalAcum": acum_total,
                "slaAcumulado": _pct(acum_dentro, acum_total) if acum_total > 0 else None,
            })
        elif max_data_day > 0 and day < max_data_day and acum_total > 0:
            serie.append({
                "dia": day,
                "data": dt_iso,
                "dentroDia": 0,
                "totalDia": 0,
                "dentroAcum": acum_dentro,
                "totalAcum": acum_total,
                "slaAcumulado": _pct(acum_dentro, acum_total),
            })
        else:
            serie.append({
                "dia": day,
                "data": dt_iso,
                "dentroDia": 0,
                "totalDia": 0,
                "dentroAcum": None,
                "totalAcum": None,
                "slaAcumulado": None,
            })

    return serie


def gerar_dados_sandbox_teste(
    ct_codigo: Optional[str] = "TESTE-SUP17",
    segmento: Optional[str] = "Total",
    cidade: Optional[str] = None,
    mes_ano: Optional[str] = None,
) -> Dict[str, Any]:
    """Retorna massa determinística isolada para homologação do usuário 72916-SUP (TESTE-SUP17)."""
    rows = [
        {
            "ctCodigo": "TESTE-SUP17",
            "nomeBase": "Base Fictícia Homologação (Testes)",
            "torreLabel": "Ambiente Sandbox",
            "cidadeDestaque": "CURITIBA",
            "dentro": 42,
            "fora": 3,
            "total": 45,
            "slaPct": 93.33,
            "qtdePp": 1,
            "pctPp": 2.22,
            "qtdePerformance": 1,
            "pctPerformance": 2.22,
            "qtdeTransferencia": 1,
            "pctTransferencia": 2.22,
            "qtdePpPagoBackup": 0,
            "pctPpPagoBackup": 0.0,
        },
        {
            "ctCodigo": "TESTE-SUP17",
            "nomeBase": "Base Fictícia Homologação (Testes)",
            "torreLabel": "Ambiente Sandbox",
            "cidadeDestaque": "PONTA GROSSA",
            "dentro": 18,
            "fora": 1,
            "total": 19,
            "slaPct": 94.74,
            "qtdePp": 1,
            "pctPp": 5.26,
            "qtdePerformance": 0,
            "pctPerformance": 0.0,
            "qtdeTransferencia": 0,
            "pctTransferencia": 0.0,
            "qtdePpPagoBackup": 0,
            "pctPpPagoBackup": 0.0,
        },
    ]
    if cidade:
        cid_up = cidade.strip().upper()
        rows = [r for r in rows if r["cidadeDestaque"].upper() == cid_up]

    dentro = sum(r["dentro"] for r in rows)
    fora = sum(r["fora"] for r in rows)
    total = dentro + fora
    qtde_pp = sum(r["qtdePp"] for r in rows)
    qtde_perf = sum(r["qtdePerformance"] for r in rows)
    qtde_transf = sum(r["qtdeTransferencia"] for r in rows)
    qtde_bkp = sum(r["qtdePpPagoBackup"] for r in rows)

    def _pct(v: int, tot: int) -> float:
        return round((v / tot) * 100, 2) if tot > 0 else 0.0

    ref_sandbox = agora_brasilia().date()
    if mes_ano and len(str(mes_ano).strip()) >= 10:
        try:
            ref_sandbox = date.fromisoformat(str(mes_ano).strip()[:10])
        except Exception:
            pass

    sandbox_rows = [
        {"ft": date(ref_sandbox.year, ref_sandbox.month, 1), "dentro_dia": 12, "total_dia": 13},
        {"ft": date(ref_sandbox.year, ref_sandbox.month, 2), "dentro_dia": 18, "total_dia": 19},
        {"ft": date(ref_sandbox.year, ref_sandbox.month, 3), "dentro_dia": 15, "total_dia": 16},
        {"ft": date(ref_sandbox.year, ref_sandbox.month, 4), "dentro_dia": 15, "total_dia": 16},
    ]
    serie = montar_serie_acumulada_mes(sandbox_rows, ref_date=ref_sandbox)

    return {
        "isTeste": True,
        "ctFiltro": ct_codigo or "TESTE-SUP17",
        "segmento": segmento or "Total",
        "tabela": rows,
        "total": {
            "dentro": dentro,
            "fora": fora,
            "total": total,
            "slaPct": _pct(dentro, total),
            "qtdePp": qtde_pp,
            "pctPp": _pct(qtde_pp, total),
            "qtdePerformance": qtde_perf,
            "pctPerformance": _pct(qtde_perf, total),
            "qtdeTransferencia": qtde_transf,
            "pctTransferencia": _pct(qtde_transf, total),
            "qtdePpPagoBackup": qtde_bkp,
            "pctPpPagoBackup": _pct(qtde_bkp, total),
        },
        "serieAcumuladaDiaria": serie,
        "perdasPorPp": {
            "total": qtde_pp,
            "itens": [
                {"localidade": "Capital", "qtde": min(1, qtde_pp), "pct": 50.0 if qtde_pp > 1 else (100.0 if qtde_pp == 1 else 0.0)},
                {"localidade": "Interior", "qtde": max(0, qtde_pp - 1), "pct": 50.0 if qtde_pp > 1 else 0.0},
            ],
        },
        "perdasPorPerformance": {
            "total": qtde_perf,
            "itens": [
                {"localidade": "Capital", "qtde": qtde_perf, "pct": 100.0 if qtde_perf > 0 else 0.0},
            ],
        },
        "cidadesDisponiveis": ["CURITIBA", "PONTA GROSSA"],
    }


# ---------------------------------------------------------------------------
# Helpers de Validação da Supervisão, Férias Proporcionais & Premiação
# ---------------------------------------------------------------------------

PARECER_VALIDACAO_LABELS = {
    "OK_DE_ACORDO": "OK - De acordo",
    "INELEGIVEL_TEMPORARIO": "Inelegível - Temporário",
    "INELEGIVEL_DESLIGADO": "Inelegível - Desligado",
    "INELEGIVEL_ADVERTENCIA": "Inelegível - Advertência",
    "FERIAS_PROPORCIONAL": "Férias - Proporcional",
}


def _fmt_brl_helper(valor: float) -> str:
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def calcular_faixa_premio_por_pontos(pontos_total: float, elegivel_pontos: bool) -> Tuple[float, str]:
    """Retorna (premio_integral, faixa_label) exclusivamente pela pontuação atingida."""
    if not elegivel_pontos or pontos_total < 70.0:
        return 0.0, "Inelegível"
    if pontos_total >= 90.0:
        return 300.0, "1º Prêmio (R$ 300)"
    if pontos_total >= 80.0:
        return 200.0, "2º Prêmio (R$ 200)"
    return 100.0, "3º Prêmio (R$ 100)"


def carregar_mapas_validacao_e_ferias(
    cur,
    data_ref: Optional[date],
) -> Tuple[Dict[int, Dict[str, Any]], Dict[int, Tuple[date, date]]]:
    """Carrega pareceres salvos em tb_validacao_supervisao e janelas ativas de tb_colaborador_ferias."""
    validacoes_map: Dict[int, Dict[str, Any]] = {}
    ferias_map: Dict[int, Tuple[date, date]] = {}
    if not data_ref:
        return validacoes_map, ferias_map

    mes_ini = date(data_ref.year, data_ref.month, 1)
    _, last_day = calendar.monthrange(data_ref.year, data_ref.month)
    mes_fim = date(data_ref.year, data_ref.month, last_day)

    cur.execute(
        """
        SELECT * FROM public.tb_validacao_supervisao
        WHERE mes_ano BETWEEN %s AND %s;
        """,
        (mes_ini, mes_fim),
    )
    for row in cur.fetchall():
        validacoes_map[int(row["id_tecnico"])] = row

    cur.execute(
        """
        SELECT id_colaborador, data_inicio, data_fim
        FROM public.tb_colaborador_ferias
        WHERE ativo = TRUE AND data_inicio <= %s AND data_fim >= %s
        ORDER BY updated_at DESC, id_ferias DESC;
        """,
        (mes_fim, mes_ini),
    )
    for rf in cur.fetchall():
        cid = int(rf["id_colaborador"])
        if cid not in ferias_map:
            ferias_map[cid] = (rf["data_inicio"], rf["data_fim"])

    return validacoes_map, ferias_map


def resolver_validacao_supervisao_premio(
    data_ref: Optional[date],
    pontos_total: float,
    total_chamados: int,
    status_elegibilidade_base: bool,
    motivo_base: Optional[str],
    status_colaborador: Optional[str],
    ativo: bool = True,
    tipo_contrato: Optional[str] = "proprio",
    data_demissao: Optional[date] = None,
    ferias_win: Optional[Tuple[Optional[date], Optional[date]]] = None,
    validacao_salva: Optional[Dict[str, Any]] = None,
    apuracao_row: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Resolve parecer da supervisão, fator proporcional CLT (dias corridos), valor e justificativa."""
    ref = data_ref or agora_brasilia().date()
    _, dias_mes = calendar.monthrange(ref.year, ref.month)
    mes_ini = date(ref.year, ref.month, 1)
    mes_fim = date(ref.year, ref.month, dias_mes)

    elegivel_score = bool(status_elegibilidade_base and total_chamados > 0 and pontos_total >= 70.0)
    # Permite exibir a faixa atingida por nota mesmo quando bloqueado por contrato/desligamento/advertência (como no modelo BI)
    atingiu_nota_corte = bool(total_chamados > 0 and pontos_total >= 70.0)
    premio_integral, faixa_premio = calcular_faixa_premio_por_pontos(pontos_total, atingiu_nota_corte)

    status_up = (status_colaborador or "Ativo").strip().lower()
    contrato_low = (tipo_contrato or "proprio").strip().lower()

    # Janela efetiva de férias (prioriza validação explícita -> tabela tb_colaborador_ferias / colunas colaborador)
    f_ini = None
    f_fim = None
    if validacao_salva and validacao_salva.get("ferias_inicio") and validacao_salva.get("ferias_fim"):
        f_ini = validacao_salva["ferias_inicio"]
        f_fim = validacao_salva["ferias_fim"]
    elif ferias_win and ferias_win[0] and ferias_win[1]:
        f_ini, f_fim = ferias_win[0], ferias_win[1]

    if validacao_salva:
        parecer = (validacao_salva.get("parecer") or "OK_DE_ACORDO").strip().upper()
        pagavel = bool(validacao_salva.get("pagavel", parecer in ("OK_DE_ACORDO", "FERIAS_PROPORCIONAL")))
    else:
        tem_janela_ferias = bool(f_ini and f_fim and f_ini <= mes_fim and f_fim >= mes_ini)
        em_ferias_status = status_up in ("férias", "ferias")
        if contrato_low == "temporario":
            parecer = "INELEGIVEL_TEMPORARIO"
            pagavel = False
        elif (
            status_up in ("inativo", "desligado")
            or (data_demissao is not None)
            or ((not ativo) and not em_ferias_status and not tem_janela_ferias and status_up != "emprestado")
        ):
            parecer = "INELEGIVEL_DESLIGADO"
            pagavel = False
        elif tem_janela_ferias or em_ferias_status:
            parecer = "FERIAS_PROPORCIONAL"
            pagavel = bool(elegivel_score)
        else:
            parecer = "OK_DE_ACORDO"
            pagavel = bool(elegivel_score)

    dias_trabalhados = dias_mes
    fator_prop = 1.0
    premio_final = premio_integral if (atingiu_nota_corte and pagavel) else 0.0
    justificativa = (
        (validacao_salva.get("justificativa") if validacao_salva else None)
        or (apuracao_row.get("justificativa_premio") if apuracao_row else None)
    )

    if parecer == "FERIAS_PROPORCIONAL":
        if f_ini and f_fim:
            ini_ov = max(f_ini, mes_ini)
            fim_ov = min(f_fim, mes_fim)
            if ini_ov <= fim_ov:
                dias_ferias = (fim_ov - ini_ov).days + 1
                dias_trabalhados = max(0, dias_mes - dias_ferias)
                fator_prop = round(dias_trabalhados / float(dias_mes), 4)
                validacao_label = f"Férias - {ini_ov.strftime('%d/%m')} a {fim_ov.strftime('%d/%m')} - Proporcional"
                if atingiu_nota_corte and pagavel and dias_trabalhados > 0:
                    premio_final = round(premio_integral * dias_trabalhados / float(dias_mes), 2)
                    pct_trab = (dias_trabalhados / float(dias_mes)) * 100.0
                    justificativa = (
                        f"Férias {ini_ov.strftime('%d/%m/%Y')} a {fim_ov.strftime('%d/%m/%Y')} ({dias_ferias} dias corridos): "
                        f"{dias_trabalhados}/{dias_mes} dias trabalhados ({pct_trab:.1f}%) sobre {faixa_premio} = {_fmt_brl_helper(premio_final)}"
                    )
                else:
                    premio_final = 0.0
                    justificativa = (
                        f"Férias {ini_ov.strftime('%d/%m/%Y')} a {fim_ov.strftime('%d/%m/%Y')} ({dias_ferias}d; "
                        f"{dias_trabalhados}/{dias_mes} dias trabalhados). "
                        f"{'Sem pontuação para premiação' if not atingiu_nota_corte else 'Sem saldo pagável'}."
                    )
            else:
                validacao_label = f"Férias - {f_ini.strftime('%d/%m')} a {f_fim.strftime('%d/%m')} - Proporcional"
        else:
            validacao_label = "Férias - Proporcional"
    else:
        validacao_label = PARECER_VALIDACAO_LABELS.get(parecer, parecer)
        if not pagavel:
            premio_final = 0.0
            if not justificativa:
                if parecer == "INELEGIVEL_TEMPORARIO":
                    justificativa = "Inelegível por vínculo de contrato temporário."
                elif parecer == "INELEGIVEL_DESLIGADO":
                    justificativa = "Inelegível por desligamento/inativação."
                elif parecer == "INELEGIVEL_ADVERTENCIA":
                    justificativa = "Inelegível por advertência registrada no ciclo."
                else:
                    justificativa = motivo_base or "Pontuação ou critérios abaixo da meta."
        elif atingiu_nota_corte and not justificativa:
            if status_up == "emprestado":
                justificativa = "Técnico emprestado com KPIs individuais completos e KPI equipe na base de atendimento."
            else:
                justificativa = f"Atingiu {faixa_premio} integral ({dias_mes}/{dias_mes} dias ativos no ciclo)."

    elegivel_financeiro = bool(atingiu_nota_corte and pagavel and premio_final > 0)
    motivo_final = motivo_base or ""
    if not elegivel_financeiro and not motivo_final:
        motivo_final = justificativa or validacao_label

    return {
        "faixaPremio": faixa_premio,
        "premioIntegral": premio_integral,
        "premio": premio_final,
        "fatorProporcional": fator_prop,
        "validacaoParecer": parecer,
        "validacaoLabel": validacao_label,
        "validacaoManual": bool(validacao_salva),
        "pagavel": pagavel,
        "feriasInicio": f_ini.isoformat() if f_ini else None,
        "feriasFim": f_fim.isoformat() if f_fim else None,
        "diasTrabalhados": dias_trabalhados,
        "diasTotaisCiclo": dias_mes,
        "justificativaPremio": justificativa,
        "observacaoValidacao": validacao_salva.get("observacao") if validacao_salva else None,
        "validadoPorNome": validacao_salva.get("validado_por_nome") if validacao_salva else None,
        "elegivelFinanceiro": elegivel_financeiro,
        "motivoFinal": motivo_final,
    }


def normalizar_nome_ascii(s: Optional[str]) -> str:
    """Normaliza string inteira para comparação exata sem acentos nem espaços múltiplos."""
    if not s:
        return ""
    limpo = " ".join(str(s).strip().upper().split())
    return "".join(c for c in unicodedata.normalize("NFD", limpo) if unicodedata.category(c) != "Mn")


def formatar_nome_title_case(s: Optional[str]) -> str:
    """Formata nome no padrão brasileiro Title Case (ex.: 'Marcio da Silva Eduardo')."""
    if not s:
        return ""
    preps = {"da", "de", "do", "das", "dos", "e"}
    parts = " ".join(str(s).strip().split()).lower().split(" ")
    return " ".join(p if (i > 0 and p in preps) else (p[:1].upper() + p[1:]) for i, p in enumerate(parts) if p)


def sql_norm_nome_expr(col_expr: str) -> str:
    """Expressão SQL determinística para igualdade exata sem acentos (sem busca parcial)."""
    return f"TRANSLATE(UPPER(TRIM(COALESCE({col_expr}, ''))), 'ÇÃÁÀÂÉÊÍÓÔÕÚÜ', 'CAAAEEIOOOUU')"


def resolver_nomes_exatos_tecnico(cur, id_tecnico: int) -> Tuple[Optional[str], List[str]]:
    """
    Retorna (nome_principal, lista_nomes_exatos_ascii) do colaborador.
    Inclui `nome_databricks` apenas quando explícito e sem colisão com outros colaboradores,
    evitando confusão entre técnicos com nomes parecidos.
    """
    if not id_tecnico or id_tecnico <= 0:
        return None, []
    cur.execute(
        """
        SELECT nome_completo, nome_databricks
        FROM tb_colaborador
        WHERE id_colaborador = %s
        LIMIT 1;
        """,
        (id_tecnico,),
    )
    row = cur.fetchone()
    if not row:
        return None, []

    nome_principal = (row.get("nome_completo") or "").strip() or None
    aliases: List[str] = []
    if nome_principal:
        n_norm = normalizar_nome_ascii(nome_principal)
        if n_norm:
            aliases.append(n_norm)

    nome_db = (row.get("nome_databricks") or "").strip()
    if nome_db:
        db_norm = normalizar_nome_ascii(nome_db)
        if db_norm and db_norm not in aliases:
            cur.execute(
                """
                SELECT 1
                FROM tb_colaborador
                WHERE id_colaborador != %s
                  AND (
                      TRANSLATE(UPPER(TRIM(COALESCE(nome_completo, ''))), 'ÇÃÁÀÂÉÊÍÓÔÕÚÜ', 'CAAAEEIOOOUU') = %s
                      OR TRANSLATE(UPPER(TRIM(COALESCE(nome_databricks, ''))), 'ÇÃÁÀÂÉÊÍÓÔÕÚÜ', 'CAAAEEIOOOUU') = %s
                  )
                LIMIT 1;
                """,
                (id_tecnico, db_norm, db_norm),
            )
            if not cur.fetchone():
                aliases.append(db_norm)

    return nome_principal, aliases


VALORES_NAO_DEFINIDOS_AUDITORIA = {
    "",
    "NÃO DEFINIDO",
    "NAO DEFINIDO",
    "SEM TECNICO",
    "SEM TÉCNICO",
    "PENDENTE",
    "NONE",
    "NULL",
}


def is_campo_ausente_auditoria(val: Any) -> bool:
    """Retorna True se o valor estiver vazio, nulo ou com placeholder 'NÃO DEFINIDO'."""
    if val is None:
        return True
    return str(val).strip().upper() in VALORES_NAO_DEFINIDOS_AUDITORIA


def calcular_campos_faltantes_chamado(row: Dict[str, Any]) -> List[str]:
    """Identifica quais campos essenciais de um chamado estão ausentes ou 'NÃO DEFINIDO'."""
    faltantes: List[str] = []
    if is_campo_ausente_auditoria(row.get("tecnico_nome")) or row.get("id_tecnico") is None:
        faltantes.append("tecnico")
    if is_campo_ausente_auditoria(row.get("ct_codigo") or row.get("assistencia_centro_trabalho")):
        faltantes.append("base")
    if is_campo_ausente_auditoria(row.get("equipamento")):
        faltantes.append("equipamento")
    if is_campo_ausente_auditoria(row.get("projeto")) or str(row.get("projeto") or "").strip() == "-":
        faltantes.append("projeto")
    if is_campo_ausente_auditoria(row.get("sla_status")):
        faltantes.append("slaStatus")
    if is_campo_ausente_auditoria(row.get("texto_encerrado")):
        faltantes.append("textoEncerramento")
    if is_campo_ausente_auditoria(row.get("uf") or row.get("detentor_uf")):
        faltantes.append("uf")
    if is_campo_ausente_auditoria(row.get("cidade") or row.get("detentor_cidade")):
        faltantes.append("cidade")
    return faltantes


def carregar_catalogos_ajuste_chamado(cur) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Carrega técnicos operacionais ativos e Bases ATP ativas para os seletores do modal de auditoria."""
    cur.execute(
        """
        SELECT
            c.id_colaborador AS id_tecnico,
            c.nome_completo,
            c.matricula,
            COALESCE(NULLIF(TRIM(c.ct_codigo_emprestimo), ''), NULLIF(TRIM(c.ct_codigo_base), '')) AS ct_codigo,
            b.nome_atp,
            b.uf,
            COALESCE(
                ARRAY(
                    SELECT DISTINCT x FROM (
                        SELECT NULLIF(TRIM(c.ct_codigo_base), '') AS x
                        UNION ALL
                        SELECT NULLIF(TRIM(c.ct_codigo_emprestimo), '') AS x
                        UNION ALL
                        SELECT NULLIF(TRIM(cb.ct_codigo), '') AS x
                        FROM public.tb_colaborador_base cb
                        WHERE cb.id_colaborador = c.id_colaborador
                    ) q WHERE x IS NOT NULL
                ),
                ARRAY[]::text[]
            ) AS ct_bases
        FROM public.tb_colaborador c
        LEFT JOIN public.tb_base_atp b
          ON COALESCE(NULLIF(TRIM(c.ct_codigo_emprestimo), ''), NULLIF(TRIM(c.ct_codigo_base), '')) = b.ct_codigo
        WHERE COALESCE(c.ativo, TRUE) = TRUE
          AND UPPER(COALESCE(c.status_colaborador, 'ATIVO')) IN ('ATIVO', 'EMPRESTADO', 'FÉRIAS', 'FERIAS')
          AND UPPER(COALESCE(c.role, 'PADRAO')) NOT IN (
              'SUPERVISOR', 'ADMINISTRADOR', 'ADMIN', 'MODERADOR', 'GERENTE',
              'ROLE_SUPERVISOR', 'ROLE_ADMIN', 'ROLE_MODERADOR', 'ROLE_GERENTE'
          )
        ORDER BY c.nome_completo ASC;
        """
    )
    tecnicos = [
        {
            "idTecnico": int(r["id_tecnico"]),
            "nomeCompleto": (r.get("nome_completo") or "").strip(),
            "matricula": (r.get("matricula") or "").strip(),
            "ctCodigo": (r.get("ct_codigo") or "").strip(),
            "atpNome": (r.get("nome_atp") or "").strip(),
            "uf": (r.get("uf") or "").strip().upper(),
            "ctBases": [str(ct).strip() for ct in (r.get("ct_bases") or []) if ct],
        }
        for r in (cur.fetchall() or [])
        if (r.get("nome_completo") or "").strip()
    ]

    cur.execute(
        """
        SELECT ct_codigo, nome_atp, atp_resumidas, uf, cidade
        FROM public.tb_base_atp
        WHERE COALESCE(ativa, TRUE) = TRUE
          AND ct_codigo IS NOT NULL
          AND TRIM(ct_codigo) <> ''
          AND ct_codigo <> 'TESTE-SUP17'
        ORDER BY uf ASC NULLS LAST, nome_atp ASC NULLS LAST, ct_codigo ASC;
        """
    )
    bases = [
        {
            "ctCodigo": str(b["ct_codigo"]).strip(),
            "nomeAtp": (b.get("nome_atp") or "").strip(),
            "atpResumidas": (b.get("atp_resumidas") or "").strip(),
            "uf": (b.get("uf") or "").strip().upper(),
            "cidade": (b.get("cidade") or "").strip(),
        }
        for b in (cur.fetchall() or [])
    ]
    return tecnicos, bases


def aplicar_ajuste_manual_chamado(
    cur,
    chamado_num: int,
    payload: Dict[str, Any],
    current_user: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Aplica ajuste manual (ou expurgo auditado) em um chamado com dados ausentes/sem técnico,
    persistindo em tb_chamado_correcao_manual (proteção DataIngest), tb_chamado_correcao_log
    e espelhando imediatamente em tb_chamado, chamados, chamados_sla e tb_encerrados_rrc.
    """
    cur.execute(
        """
        SELECT chamado, id_tecnico, tecnico_nome, assistencia_centro_trabalho,
               assistencia_nome, equipamento, projeto, sla_status, classifica_chamado,
               detentor_uf, detentor_cidade, texto_encerrado
        FROM public.tb_chamado
        WHERE chamado = %s
        LIMIT 1;
        """,
        (chamado_num,),
    )
    atual = cur.fetchone()
    if not atual:
        raise HTTPException(status_code=404, detail=f"Chamado {chamado_num} não encontrado na base operacional.")

    dados_anteriores = {
        "idTecnico": atual.get("id_tecnico"),
        "tecnicoNome": atual.get("tecnico_nome"),
        "ctCodigo": atual.get("assistencia_centro_trabalho"),
        "assistenciaNome": atual.get("assistencia_nome"),
        "equipamento": atual.get("equipamento"),
        "projeto": atual.get("projeto"),
        "slaStatus": atual.get("sla_status"),
        "classificaChamado": atual.get("classifica_chamado"),
        "uf": atual.get("detentor_uf"),
        "cidade": atual.get("detentor_cidade"),
        "textoEncerramento": atual.get("texto_encerrado"),
    }

    usuario_id = safe_int(current_user.get("id"))
    usuario_nome = (current_user.get("nome") or "").strip() or None
    usuario_matricula = (current_user.get("sub") or "").strip() or None
    motivo_ajuste = (payload.get("motivoAjuste") or "").strip() or None
    desconsiderar = bool(payload.get("desconsiderarAuditoria"))

    if desconsiderar:
        cur.execute(
            """
            INSERT INTO public.tb_chamado_correcao_manual (
                chamado, desconsiderar_auditoria, campos_alterados, motivo_ajuste,
                ajustado_por_id, ajustado_por_nome, ajustado_por_matricula, ajustado_em
            )
            VALUES (%s, TRUE, %s::jsonb, %s, %s, %s, %s, CURRENT_TIMESTAMP)
            ON CONFLICT (chamado) DO UPDATE SET
                desconsiderar_auditoria = TRUE,
                campos_alterados = EXCLUDED.campos_alterados,
                motivo_ajuste = COALESCE(EXCLUDED.motivo_ajuste, public.tb_chamado_correcao_manual.motivo_ajuste),
                ajustado_por_id = EXCLUDED.ajustado_por_id,
                ajustado_por_nome = EXCLUDED.ajustado_por_nome,
                ajustado_por_matricula = EXCLUDED.ajustado_por_matricula,
                ajustado_em = CURRENT_TIMESTAMP;
            """,
            (
                chamado_num,
                json.dumps({"desconsiderarAuditoria": True}),
                motivo_ajuste or "Baixa administrativa desconsiderada pela Moderação",
                usuario_id,
                usuario_nome,
                usuario_matricula,
            ),
        )
        cur.execute("DELETE FROM public.tb_chamado WHERE chamado = %s;", (chamado_num,))
        cur.execute("DELETE FROM public.chamados_sla WHERE chamado = %s;", (str(chamado_num),))
        cur.execute("DELETE FROM public.tb_encerrados_rrc WHERE chamado = %s;", (str(chamado_num),))
        cur.execute(
            """
            INSERT INTO public.tb_chamado_correcao_log (
                chamado, acao, dados_anteriores, dados_novos, motivo,
                usuario_id, usuario_nome, usuario_matricula
            )
            VALUES (%s, 'EXPURGO_AUDITORIA', %s::jsonb, %s::jsonb, %s, %s, %s, %s);
            """,
            (
                chamado_num,
                json.dumps(dados_anteriores, default=str),
                json.dumps({"desconsiderarAuditoria": True}),
                motivo_ajuste or "Baixa administrativa desconsiderada pela Moderação",
                usuario_id,
                usuario_nome,
                usuario_matricula,
            ),
        )
        return {"status": "ok", "acao": "expurgado", "chamado": str(chamado_num)}

    novo_id_tec = atual.get("id_tecnico")
    novo_tec_nome = atual.get("tecnico_nome")
    novo_ct = atual.get("assistencia_centro_trabalho")
    novo_assist_nome = atual.get("assistencia_nome")
    novo_equip = atual.get("equipamento")
    novo_projeto = atual.get("projeto")
    novo_sla = atual.get("sla_status")
    novo_classif = atual.get("classifica_chamado")
    novo_uf = atual.get("detentor_uf")
    novo_cidade = atual.get("detentor_cidade")
    novo_texto = atual.get("texto_encerrado")

    campos_alterados: Dict[str, Any] = {}
    override_cols: Dict[str, Any] = {}

    if payload.get("idTecnico") is not None:
        id_tec_in = safe_int(payload.get("idTecnico"))
        if not id_tec_in or id_tec_in <= 0:
            raise HTTPException(status_code=400, detail="Identificador de técnico inválido.")
        cur.execute(
            """
            SELECT id_colaborador, nome_completo
            FROM public.tb_colaborador
            WHERE id_colaborador = %s
            LIMIT 1;
            """,
            (id_tec_in,),
        )
        tec_row = cur.fetchone()
        if not tec_row:
            raise HTTPException(status_code=404, detail=f"Técnico {id_tec_in} não encontrado.")
        novo_id_tec = int(tec_row["id_colaborador"])
        novo_tec_nome = (tec_row["nome_completo"] or "").strip().upper()
        override_cols["id_tecnico"] = novo_id_tec
        override_cols["tecnico_nome"] = novo_tec_nome
        campos_alterados["tecnico"] = {
            "antes": dados_anteriores["tecnicoNome"],
            "depois": novo_tec_nome,
        }
    elif payload.get("tecnicoNome") is not None and str(payload.get("tecnicoNome")).strip():
        tn_clean = str(payload.get("tecnicoNome")).strip().upper()
        if tn_clean in VALORES_NAO_DEFINIDOS_AUDITORIA:
            raise HTTPException(status_code=400, detail="Informe um nome de técnico válido.")
        novo_tec_nome = tn_clean
        override_cols["tecnico_nome"] = novo_tec_nome
        campos_alterados["tecnicoNome"] = {
            "antes": dados_anteriores["tecnicoNome"],
            "depois": novo_tec_nome,
        }

    if payload.get("ctCodigo") is not None and str(payload.get("ctCodigo")).strip():
        ct_clean = str(payload.get("ctCodigo")).strip()
        cur.execute(
            """
            SELECT ct_codigo, nome_atp, uf
            FROM public.tb_base_atp
            WHERE ct_codigo = %s
            LIMIT 1;
            """,
            (ct_clean,),
        )
        base_row = cur.fetchone()
        if not base_row:
            raise HTTPException(status_code=400, detail=f"Base ATP '{ct_clean}' não cadastrada.")
        novo_ct = str(base_row["ct_codigo"]).strip()
        override_cols["assistencia_centro_trabalho"] = novo_ct
        campos_alterados["ctCodigo"] = {"antes": dados_anteriores["ctCodigo"], "depois": novo_ct}
        if not payload.get("assistenciaNome") and base_row.get("nome_atp"):
            novo_assist_nome = str(base_row["nome_atp"]).strip()
            override_cols["assistencia_nome"] = novo_assist_nome

    if payload.get("assistenciaNome") is not None and str(payload.get("assistenciaNome")).strip():
        novo_assist_nome = str(payload.get("assistenciaNome")).strip()
        override_cols["assistencia_nome"] = novo_assist_nome
        campos_alterados["assistenciaNome"] = {
            "antes": dados_anteriores["assistenciaNome"],
            "depois": novo_assist_nome,
        }

    if payload.get("equipamento") is not None and str(payload.get("equipamento")).strip():
        novo_equip = str(payload.get("equipamento")).strip().upper()
        override_cols["equipamento"] = novo_equip
        campos_alterados["equipamento"] = {"antes": dados_anteriores["equipamento"], "depois": novo_equip}

    if payload.get("projeto") is not None and str(payload.get("projeto")).strip():
        novo_projeto = str(payload.get("projeto")).strip().upper()
        override_cols["projeto"] = novo_projeto
        campos_alterados["projeto"] = {"antes": dados_anteriores["projeto"], "depois": novo_projeto}

    if payload.get("slaStatus") is not None and str(payload.get("slaStatus")).strip():
        sla_clean = str(payload.get("slaStatus")).strip().upper()
        if sla_clean not in ("DENTRO", "FORA"):
            raise HTTPException(status_code=400, detail="Status SLA deve ser DENTRO ou FORA.")
        novo_sla = sla_clean
        override_cols["sla_status"] = novo_sla
        campos_alterados["slaStatus"] = {"antes": dados_anteriores["slaStatus"], "depois": novo_sla}

    if payload.get("classificaChamado") is not None and str(payload.get("classificaChamado")).strip():
        novo_classif = str(payload.get("classificaChamado")).strip().upper()
        override_cols["classifica_chamado"] = novo_classif
        campos_alterados["classificaChamado"] = {
            "antes": dados_anteriores["classificaChamado"],
            "depois": novo_classif,
        }

    if payload.get("uf") is not None and str(payload.get("uf")).strip():
        novo_uf = str(payload.get("uf")).strip().upper()[:20]
        override_cols["detentor_uf"] = novo_uf
        campos_alterados["uf"] = {"antes": dados_anteriores["uf"], "depois": novo_uf}

    if payload.get("cidade") is not None and str(payload.get("cidade")).strip():
        novo_cidade = str(payload.get("cidade")).strip().upper()[:150]
        override_cols["detentor_cidade"] = novo_cidade
        campos_alterados["cidade"] = {"antes": dados_anteriores["cidade"], "depois": novo_cidade}

    if payload.get("textoEncerrado") is not None and str(payload.get("textoEncerrado")).strip():
        novo_texto = str(payload.get("textoEncerrado")).strip()
        override_cols["texto_encerrado"] = novo_texto
        campos_alterados["textoEncerramento"] = {
            "antes": dados_anteriores["textoEncerramento"],
            "depois": novo_texto,
        }

    if not override_cols:
        raise HTTPException(status_code=400, detail="Nenhum campo válido foi informado para atualização.")

    novo_is_urna = (
        "URNA" in str(novo_equip or "").upper()
        or str(novo_projeto or "").strip().upper() in ("H3-02956", "H3-03509")
    )

    dados_novos = {
        "idTecnico": novo_id_tec,
        "tecnicoNome": novo_tec_nome,
        "ctCodigo": novo_ct,
        "assistenciaNome": novo_assist_nome,
        "equipamento": novo_equip,
        "projeto": novo_projeto,
        "slaStatus": novo_sla,
        "classificaChamado": novo_classif,
        "uf": novo_uf,
        "cidade": novo_cidade,
        "textoEncerramento": novo_texto,
    }

    cur.execute(
        """
        INSERT INTO public.tb_chamado_correcao_manual (
            chamado, id_tecnico, tecnico_nome, assistencia_centro_trabalho,
            assistencia_nome, equipamento, projeto, sla_status, classifica_chamado,
            detentor_uf, detentor_cidade, texto_encerrado, desconsiderar_auditoria,
            campos_alterados, motivo_ajuste, ajustado_por_id, ajustado_por_nome,
            ajustado_por_matricula, ajustado_em
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, FALSE, %s::jsonb, %s, %s, %s, %s, CURRENT_TIMESTAMP)
        ON CONFLICT (chamado) DO UPDATE SET
            id_tecnico = COALESCE(EXCLUDED.id_tecnico, public.tb_chamado_correcao_manual.id_tecnico),
            tecnico_nome = COALESCE(EXCLUDED.tecnico_nome, public.tb_chamado_correcao_manual.tecnico_nome),
            assistencia_centro_trabalho = COALESCE(EXCLUDED.assistencia_centro_trabalho, public.tb_chamado_correcao_manual.assistencia_centro_trabalho),
            assistencia_nome = COALESCE(EXCLUDED.assistencia_nome, public.tb_chamado_correcao_manual.assistencia_nome),
            equipamento = COALESCE(EXCLUDED.equipamento, public.tb_chamado_correcao_manual.equipamento),
            projeto = COALESCE(EXCLUDED.projeto, public.tb_chamado_correcao_manual.projeto),
            sla_status = COALESCE(EXCLUDED.sla_status, public.tb_chamado_correcao_manual.sla_status),
            classifica_chamado = COALESCE(EXCLUDED.classifica_chamado, public.tb_chamado_correcao_manual.classifica_chamado),
            detentor_uf = COALESCE(EXCLUDED.detentor_uf, public.tb_chamado_correcao_manual.detentor_uf),
            detentor_cidade = COALESCE(EXCLUDED.detentor_cidade, public.tb_chamado_correcao_manual.detentor_cidade),
            texto_encerrado = COALESCE(EXCLUDED.texto_encerrado, public.tb_chamado_correcao_manual.texto_encerrado),
            desconsiderar_auditoria = FALSE,
            campos_alterados = COALESCE(public.tb_chamado_correcao_manual.campos_alterados, '{}'::jsonb) || EXCLUDED.campos_alterados,
            motivo_ajuste = COALESCE(EXCLUDED.motivo_ajuste, public.tb_chamado_correcao_manual.motivo_ajuste),
            ajustado_por_id = EXCLUDED.ajustado_por_id,
            ajustado_por_nome = EXCLUDED.ajustado_por_nome,
            ajustado_por_matricula = EXCLUDED.ajustado_por_matricula,
            ajustado_em = CURRENT_TIMESTAMP;
        """,
        (
            chamado_num,
            override_cols.get("id_tecnico"),
            override_cols.get("tecnico_nome"),
            override_cols.get("assistencia_centro_trabalho"),
            override_cols.get("assistencia_nome"),
            override_cols.get("equipamento"),
            override_cols.get("projeto"),
            override_cols.get("sla_status"),
            override_cols.get("classifica_chamado"),
            override_cols.get("detentor_uf"),
            override_cols.get("detentor_cidade"),
            override_cols.get("texto_encerrado"),
            json.dumps(campos_alterados, default=str),
            motivo_ajuste,
            usuario_id,
            usuario_nome,
            usuario_matricula,
        ),
    )

    cur.execute(
        """
        UPDATE public.tb_chamado
        SET id_tecnico = %s,
            tecnico_nome = %s,
            assistencia_centro_trabalho = %s,
            assistencia_nome = %s,
            equipamento = %s,
            projeto = %s,
            sla_status = %s,
            classifica_chamado = %s,
            detentor_uf = %s,
            detentor_cidade = %s,
            texto_encerrado = %s,
            is_urna = %s
        WHERE chamado = %s;
        """,
        (
            novo_id_tec,
            novo_tec_nome,
            novo_ct,
            novo_assist_nome,
            novo_equip,
            novo_projeto,
            novo_sla,
            novo_classif,
            novo_uf,
            novo_cidade,
            novo_texto,
            novo_is_urna,
            chamado_num,
        ),
    )

    cur.execute(
        """
        UPDATE public.chamados
        SET tecnico_nome = COALESCE(%s, tecnico_nome),
            assistencia_centro_trabalho = COALESCE(%s, assistencia_centro_trabalho),
            assistencia_razao_social = COALESCE(%s, assistencia_razao_social),
            tipo_equipamento = COALESCE(%s, tipo_equipamento),
            projeto = COALESCE(%s, projeto),
            sla_status = COALESCE(%s, sla_status),
            classifica_chamado = COALESCE(%s, classifica_chamado),
            detentor_uf = COALESCE(%s, detentor_uf),
            detentor_cidade = COALESCE(%s, detentor_cidade),
            texto_encerrado = COALESCE(%s, texto_encerrado)
        WHERE chamado = %s;
        """,
        (
            novo_tec_nome,
            novo_ct,
            novo_assist_nome,
            novo_equip,
            novo_projeto,
            novo_sla,
            novo_classif,
            novo_uf,
            novo_cidade,
            novo_texto,
            str(chamado_num),
        ),
    )

    cur.execute(
        """
        UPDATE public.chamados_sla
        SET tecnico_nome = COALESCE(%s, tecnico_nome),
            ct_codigo = COALESCE(%s, ct_codigo),
            atp_nome = COALESCE(%s, atp_nome),
            equipamento = COALESCE(%s, equipamento),
            projeto = COALESCE(%s, projeto),
            sla_status = COALESCE(%s, sla_status),
            classifica_chamado = COALESCE(%s, classifica_chamado),
            texto_encerrado = COALESCE(%s, texto_encerrado)
        WHERE chamado = %s;
        """,
        (
            novo_tec_nome,
            novo_ct,
            novo_assist_nome,
            novo_equip,
            novo_projeto,
            novo_sla,
            novo_classif,
            novo_texto,
            str(chamado_num),
        ),
    )

    cur.execute(
        """
        UPDATE public.tb_encerrados_rrc
        SET tecnico_nome = COALESCE(%s, tecnico_nome),
            assistencia_codigo = COALESCE(%s, assistencia_codigo),
            assistencia_nome = COALESCE(%s, assistencia_nome),
            equipamento = COALESCE(%s, equipamento),
            projeto = COALESCE(%s, projeto),
            texto_encerrado = COALESCE(%s, texto_encerrado)
        WHERE chamado = %s;
        """,
        (
            novo_tec_nome,
            novo_ct,
            novo_assist_nome,
            novo_equip,
            novo_projeto,
            novo_texto,
            str(chamado_num),
        ),
    )

    cur.execute(
        """
        INSERT INTO public.tb_chamado_correcao_log (
            chamado, acao, dados_anteriores, dados_novos, motivo,
            usuario_id, usuario_nome, usuario_matricula
        )
        VALUES (%s, 'AJUSTE_MANUAL', %s::jsonb, %s::jsonb, %s, %s, %s, %s);
        """,
        (
            chamado_num,
            json.dumps(dados_anteriores, default=str),
            json.dumps(dados_novos, default=str),
            motivo_ajuste,
            usuario_id,
            usuario_nome,
            usuario_matricula,
        ),
    )

    return {
        "status": "ok",
        "acao": "atualizado",
        "chamado": str(chamado_num),
        "camposAlterados": list(campos_alterados.keys()),
        "dadosAtualizados": dados_novos,
    }





