import io
import re
from collections import defaultdict
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

try:
    from routes.dashboard_helpers import agora_brasilia
except ImportError:
    try:
        from backend_python.routes.dashboard_helpers import agora_brasilia
    except ImportError:
        from api.routes.dashboard_helpers import agora_brasilia

NAVY = "0B192C"
NAVY_SUB = "1E3E62"
SLATE_BG = "F8FAFC"
ZEBRA_BG = "F1F5F9"
WHITE = "FFFFFF"
BORDER_CLR = "CBD5E1"
MUTED_TEXT = "475569"
DARK_TEXT = "0F172A"
LIGHT_TEXT = "E0F2FE"
BLUE_ACCENT = "1D4ED8"
ERR_BG = "FEE2E2"
ERR_TXT = "991B1B"
WARN_BG = "FEF3C7"
WARN_TXT = "92400E"
OK_BG = "DCFCE7"
OK_TXT = "166534"

EXCLUDED_TEST_MATRICULAS = (
    "ADMIN",
    "JOSE.EDUARDO",
    "LEONARDO.SUP",
    "SANTANNA-SUP",
    "72916",
    "72916-SUP",
    "72916-TEC",
)

VALID_SITUACOES = frozenset({"todos", "ativos", "inativos", "ferias", "emprestados", "afastado", "afastados"})
VALID_AGRUPAMENTOS = frozenset({"supervisor", "base_atp"})

# Estilos constantes reutilizáveis (evita recriação por célula na geração openpyxl)
THIN_SIDE = Side(style="thin", color=BORDER_CLR)
MED_SIDE = Side(style="medium", color=NAVY)
BORDER_DATA = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE)
BORDER_HDR = Border(left=THIN_SIDE, right=THIN_SIDE, top=MED_SIDE, bottom=MED_SIDE)

FILL_NAVY = PatternFill("solid", fgColor=NAVY)
FILL_NAVY_SUB = PatternFill("solid", fgColor=NAVY_SUB)
FILL_SLATE = PatternFill("solid", fgColor=SLATE_BG)
FILL_ZEBRA = PatternFill("solid", fgColor=ZEBRA_BG)
FILL_WHITE = PatternFill("solid", fgColor=WHITE)
FILL_ERR = PatternFill("solid", fgColor=ERR_BG)
FILL_WARN = PatternFill("solid", fgColor=WARN_BG)
FILL_OK = PatternFill("solid", fgColor=OK_BG)

FONT_TITLE = Font(name="Calibri", size=14, bold=True, color=WHITE)
FONT_SUBTITLE = Font(name="Calibri", size=10, color=LIGHT_TEXT)
FONT_BANNER_ERR = Font(name="Calibri", size=10, bold=True, color=ERR_TXT)
FONT_BANNER_OK = Font(name="Calibri", size=10, bold=True, color=DARK_TEXT)
FONT_NOTE = Font(name="Calibri", size=9, italic=True, color=MUTED_TEXT)
FONT_TH = Font(name="Calibri", size=10, bold=True, color=WHITE)
FONT_TH_RES = Font(name="Calibri", size=9.5, bold=True, color=WHITE)
FONT_DATA = Font(name="Calibri", size=9.5, color=DARK_TEXT)
FONT_DATA_BOLD = Font(name="Calibri", size=9.5, bold=True, color=DARK_TEXT)
FONT_SIT_OK = Font(name="Calibri", size=9.5, bold=True, color=OK_TXT)
FONT_SIT_INAT = Font(name="Calibri", size=9.5, color=MUTED_TEXT)
FONT_ERR_NUM = Font(name="Calibri", size=10, bold=True, color=ERR_TXT)
FONT_OK_NUM = Font(name="Calibri", size=10, bold=True, color=OK_TXT)
FONT_ERR_TXT = Font(name="Calibri", size=9.5, bold=True, color=ERR_TXT)
FONT_OK_TXT = Font(name="Calibri", size=9.5, bold=True, color=OK_TXT)
FONT_TAG_OK = Font(name="Calibri", size=9, color=OK_TXT)
FONT_TAG_WARN = Font(name="Calibri", size=9, bold=True, color=WARN_TXT)
FONT_TAG_ERR = Font(name="Calibri", size=9, bold=True, color=ERR_TXT)
FONT_LINK = Font(name="Calibri", size=10, bold=True, color=BLUE_ACCENT, underline="single")
FONT_TOTAL = Font(name="Calibri", size=10, bold=True, color=WHITE)
FONT_SEC = Font(name="Calibri", size=11, bold=True, color=NAVY)
FONT_CARD_LBL = Font(name="Calibri", size=8.5, bold=True, color=MUTED_TEXT)
FONT_CARD_SUB = Font(name="Calibri", size=8.5, italic=True, color=MUTED_TEXT)

ALIGN_LEFT = Alignment(horizontal="left", vertical="center")
ALIGN_LEFT_INDENT = Alignment(horizontal="left", vertical="center", indent=1)
ALIGN_CENTER = Alignment(horizontal="center", vertical="center")


def sanitizar_celula_excel(valor: Any) -> Any:
    """Previne Excel Formula Injection (CWE-1236) em valores textuais vindos do banco."""
    if not isinstance(valor, str):
        return valor
    if valor == "-":
        return valor
    sem_espaco_esq = valor.lstrip(" \t\r\n")
    if (sem_espaco_esq and sem_espaco_esq[0] in ("=", "+", "-", "@")) or valor.startswith(("\t", "\r")):
        return f"'{valor}"
    return valor


def sanitizar_aba(nome: str, usados_lower: set, modo: str = "supervisor") -> str:
    """Gera um nome de aba Excel válido (<= 31 chars), sem apóstrofos e único."""
    bruto = re.sub(r"[\[\]:*?/\\']+", " ", (nome or "").strip())
    bruto = re.sub(r"\s+", " ", bruto).strip()
    palavras = [p for p in bruto.split() if p]

    if modo == "base_atp":
        if not palavras or bruto.upper() == "SEM BASE ATP":
            cand = "Sem Base ATP"
        else:
            cand = bruto[:31].strip()
    else:
        if not palavras or bruto.upper() == "SEM SUPERVISOR":
            base = "Sem Supervisor"
        else:
            base = palavras[0].capitalize()

        cand = base[:31].strip() or "Supervisor"
        ignorar = {"da", "de", "do", "das", "dos", "e"}
        extras = [p.capitalize() for p in palavras[1:] if p.lower() not in ignorar]
        if cand.lower() in usados_lower:
            for ext in extras:
                tentativa = f"{base} {ext}"[:31].strip()
                if tentativa.lower() not in usados_lower:
                    cand = tentativa
                    break

    if cand.lower() in usados_lower:
        idx = 2
        while True:
            suf = f" {idx}"
            tentativa = f"{cand[:31 - len(suf)]}{suf}".strip()
            if tentativa.lower() not in usados_lower:
                cand = tentativa
                break
            idx += 1

    usados_lower.add(cand.lower())
    return cand


def validar_email(email: Optional[str]) -> str:
    val = (email or "").strip()
    if not val:
        return "Sem e-mail"
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", val):
        return "E-mail inválido"
    return "OK"


def validar_cpf(cpf: Optional[str]) -> str:
    val = (cpf or "").strip()
    if not val:
        return "Sem CPF"
    digitos = re.sub(r"\D", "", val)
    if len(digitos) != 11 or len(set(digitos)) == 1:
        return "CPF inválido"
    return "OK"


def validar_matricula(mat: Optional[str]) -> str:
    val = (mat or "").strip()
    if not val:
        return "Sem matrícula"
    if not (len(val) >= 5 and val.isdigit() and val[0] in ("5", "6", "7")):
        return "Fora do padrão (5/6/7)"
    return "OK"


def validar_celular(cel: Optional[str]) -> str:
    val = (cel or "").strip()
    if not val:
        return "Sem celular"
    digitos = re.sub(r"\D", "", val)
    if len(digitos) < 10:
        return "Celular incompleto"
    return "OK"


def normalizar_situacao(situacao: Optional[str]) -> str:
    val = (situacao or "todos").strip().lower()
    if val not in VALID_SITUACOES:
        raise ValueError(f"Situação inválida: {situacao}")
    return "afastado" if val == "afastados" else val


def normalizar_agrupamento(agrupamento: Optional[str]) -> str:
    val = (agrupamento or "supervisor").strip().lower()
    if val not in VALID_AGRUPAMENTOS:
        raise ValueError(f"Agrupamento inválido: {agrupamento}")
    return val


def buscar_tecnicos_auditoria(
    cur,
    *,
    is_sup: bool = False,
    sup_id: Optional[int] = None,
    id_supervisor_filtro: Optional[int] = None,
    codigo_base_atp: Optional[str] = None,
    situacao: str = "todos",
    somente_irregulares: bool = True,
) -> Dict[str, Any]:
    """
    Consulta técnicos elegíveis aplicando RBAC estrito e retorna estatísticas e registros.
    Retorna dict com: total_avaliados, total_com_erro, total_completos, registros.
    """
    sit_norm = normalizar_situacao(situacao)

    where_clauses = [
        "UPPER(COALESCE(NULLIF(TRIM(t.role), ''), 'PADRAO')) IN ('PADRAO', 'ROLE_PADRAO')",
        "UPPER(TRIM(COALESCE(t.matricula, ''))) NOT IN %s",
        """NOT EXISTS (
            SELECT 1 FROM tb_supervisor sx
            WHERE UPPER(TRIM(sx.matricula)) = UPPER(TRIM(COALESCE(t.matricula, '')))
        )""",
        """(t.cargo IS NULL OR (
            UPPER(t.cargo) NOT LIKE '%%SUPERVISOR%%'
            AND UPPER(t.cargo) NOT LIKE '%%COORDENADOR%%'
            AND UPPER(t.cargo) NOT LIKE '%%GERENTE%%'
            AND UPPER(t.cargo) NOT LIKE '%%LIDER%%'
        ))""",
    ]
    params: List[Any] = [EXCLUDED_TEST_MATRICULAS]

    if is_sup:
        if sup_id is None:
            return {"total_avaliados": 0, "total_com_erro": 0, "total_completos": 0, "registros": []}
        # Restrição estrita por titularidade/empréstimo do supervisor (previne IDOR em bases compartilhadas)
        where_clauses.append("(t.id_supervisor = %s OR t.id_supervisor_emprestimo = %s)")
        params.extend([sup_id, sup_id])
    elif id_supervisor_filtro is not None:
        if id_supervisor_filtro == -1:
            where_clauses.append("t.id_supervisor IS NULL")
        else:
            where_clauses.append("(t.id_supervisor = %s OR t.id_supervisor_emprestimo = %s)")
            params.extend([id_supervisor_filtro, id_supervisor_filtro])

    if codigo_base_atp:
        base_clean = codigo_base_atp.strip().upper()
        if base_clean in ("__SEM_BASE__", "SEM_BASE"):
            where_clauses.append("TRIM(COALESCE(t.codigo_base_atp, '')) = ''")
        else:
            where_clauses.append(
                "(UPPER(TRIM(COALESCE(t.codigo_base_atp, ''))) = %s OR UPPER(TRIM(COALESCE(t.codigo_base_atp_emprestimo, ''))) = %s)"
            )
            params.extend([base_clean, base_clean])

    if sit_norm == "ativos":
        where_clauses.append("t.ativo = true")
    elif sit_norm == "inativos":
        where_clauses.append("t.ativo = false")
    elif sit_norm == "ferias":
        where_clauses.append("UPPER(TRIM(COALESCE(t.status_colaborador, ''))) IN ('FERIAS', 'FÉRIAS')")
    elif sit_norm == "emprestados":
        where_clauses.append("UPPER(TRIM(COALESCE(t.status_colaborador, ''))) = 'EMPRESTADO'")
    elif sit_norm == "afastado":
        where_clauses.append("UPPER(TRIM(COALESCE(t.status_colaborador, ''))) IN ('AFASTADO', 'AFASTADA')")

    query = f"""
        SELECT
            t.id_tecnico,
            t.nome_completo,
            t.matricula,
            t.status_colaborador,
            t.ativo,
            t.cargo,
            t.email,
            t.cpf,
            t.celular_corporativo,
            t.cidade_uf,
            t.regiao,
            t.codigo_base_atp,
            t.codigo_base_atp_emprestimo,
            t.id_supervisor,
            t.id_supervisor_emprestimo,
            s_dir.nome_completo AS sup_direto,
            s_emp.nome_completo AS sup_emprestimo,
            b.nome_atp,
            b.cidade AS base_cidade,
            b.uf AS base_uf,
            s_base.nome_completo AS sup_da_base
        FROM tb_tecnico t
        LEFT JOIN tb_supervisor s_dir ON s_dir.id_supervisor = t.id_supervisor
        LEFT JOIN tb_supervisor s_emp ON s_emp.id_supervisor = t.id_supervisor_emprestimo
        LEFT JOIN (
            SELECT DISTINCT ON (UPPER(TRIM(ct_codigo)))
                UPPER(TRIM(ct_codigo)) AS ct_codigo_norm,
                ct_codigo,
                nome_atp,
                cidade,
                uf,
                id_supervisor
            FROM tb_base_atp
            ORDER BY UPPER(TRIM(ct_codigo)), ativa DESC NULLS LAST
        ) b ON b.ct_codigo_norm = UPPER(TRIM(COALESCE(t.codigo_base_atp, '')))
        LEFT JOIN tb_supervisor s_base ON s_base.id_supervisor = b.id_supervisor
        WHERE {' AND '.join(where_clauses)}
        ORDER BY t.ativo DESC, t.nome_completo;
    """
    cur.execute(query, tuple(params))
    raw_rows = cur.fetchall() or []

    registros: List[Dict[str, Any]] = []
    total_com_erro = 0
    total_completos = 0

    for row in raw_rows:
        r = dict(row)
        err_mat = validar_matricula(r.get("matricula"))
        err_sup = "Sem supervisor" if not r.get("id_supervisor") else "OK"
        base_cod = (r.get("codigo_base_atp") or "").strip()
        if not base_cod:
            err_base = "Sem Base ATP"
        elif not r.get("nome_atp"):
            err_base = "Base ATP não cadastrada"
        else:
            err_base = "OK"

        err_email = validar_email(r.get("email"))
        err_cpf = validar_cpf(r.get("cpf"))
        err_cel = validar_celular(r.get("celular_corporativo"))

        erros_ativos = []
        if err_mat != "OK":
            erros_ativos.append(f"Matrícula: {err_mat}")
        if err_sup != "OK":
            erros_ativos.append(err_sup)
        if err_base != "OK":
            erros_ativos.append(err_base)
        if err_email != "OK":
            erros_ativos.append(err_email)
        if err_cpf != "OK":
            erros_ativos.append(err_cpf)
        if err_cel != "OK":
            erros_ativos.append(err_cel)

        tem_erro = len(erros_ativos) > 0
        if tem_erro:
            total_com_erro += 1
        else:
            total_completos += 1

        if somente_irregulares and not tem_erro:
            continue

        sup_nome = r.get("sup_direto") or r.get("sup_emprestimo") or r.get("sup_da_base") or "SEM SUPERVISOR"
        if "72916" in str(sup_nome).upper() or "(SUPERVISOR)" in str(sup_nome).upper():
            sup_nome = "SEM SUPERVISOR"
        sup_nome = str(sup_nome).strip() if sup_nome else "SEM SUPERVISOR"

        if r.get("base_cidade") and r.get("base_uf"):
            cidade_uf = f"{str(r['base_cidade']).strip().title()} - {str(r['base_uf']).strip().upper()}"
        elif r.get("base_cidade"):
            cidade_uf = str(r["base_cidade"]).strip().title()
        elif (r.get("cidade_uf") or "").strip():
            cidade_uf = str(r["cidade_uf"]).strip().title()
        else:
            cidade_uf = "SEM CIDADE"

        if base_cod and r.get("nome_atp"):
            base_label = f"{base_cod} - {str(r['nome_atp']).strip()}"
        elif base_cod:
            base_label = base_cod
        else:
            base_label = "SEM BASE ATP"

        is_ativo = bool(r.get("ativo"))
        raw_status = (r.get("status_colaborador") or "").strip()
        if raw_status:
            situacao_txt = raw_status
        else:
            situacao_txt = "Ativo" if is_ativo else "Inativo"

        registros.append({
            "ativo": is_ativo,
            "situacao": situacao_txt,
            "supervisao": sup_nome,
            "cidade": cidade_uf,
            "base_atp": base_label,
            "nome": (r.get("nome_completo") or "").strip(),
            "matricula": (r.get("matricula") or "").strip() or "SEM MATRÍCULA",
            "email": (r.get("email") or "").strip() or "-",
            "cpf": (r.get("cpf") or "").strip() or "-",
            "celular": (r.get("celular_corporativo") or "").strip() or "-",
            "qtd_erros": len(erros_ativos),
            "resumo_erros": " | ".join(erros_ativos) if tem_erro else "Cadastro Completo",
            "err_mat": err_mat,
            "err_sup": err_sup,
            "err_base": err_base,
            "err_email": err_email,
            "err_cpf": err_cpf,
            "err_cel": err_cel,
        })

    registros.sort(
        key=lambda x: (
            0 if x["ativo"] else 1,
            "ZZZZ" if x["supervisao"] == "SEM SUPERVISOR" else x["supervisao"].upper(),
            "ZZZZ" if x["cidade"] == "SEM CIDADE" else x["cidade"].upper(),
            "ZZZZ" if x["base_atp"] == "SEM BASE ATP" else x["base_atp"].upper(),
            0 if x["qtd_erros"] > 0 else 1,
            x["nome"].upper(),
        )
    )
    return {
        "total_avaliados": len(raw_rows),
        "total_com_erro": total_com_erro,
        "total_completos": total_completos,
        "registros": registros,
    }


def _write_detail_sheet(
    ws,
    title_banner: str,
    subtitle: str,
    items: List[Dict[str, Any]],
    *,
    somente_irregulares: bool = True,
) -> int:
    headers = [
        "Supervisão",
        "Cidade / UF",
        "Base ATP",
        "Nome do Técnico",
        "Situação",
        "Matrícula Atual",
        "E-mail",
        "CPF",
        "Celular Corporativo",
        "Qtd. Erros",
        "Diagnóstico Cadastral",
        "Erro Matrícula",
        "Erro Supervisor",
        "Erro Base ATP",
        "Erro E-mail",
        "Erro CPF",
        "Erro Celular",
    ]
    last_col_letter = get_column_letter(len(headers))

    ws.views.sheetView[0].showGridLines = True
    ws.freeze_panes = "E7"

    ws.merge_cells(f"A1:{last_col_letter}1")
    ws["A1"] = sanitizar_celula_excel(title_banner)
    ws["A1"].font = FONT_TITLE
    ws["A1"].fill = FILL_NAVY
    ws["A1"].alignment = ALIGN_LEFT_INDENT
    ws.row_dimensions[1].height = 32

    ws.merge_cells(f"A2:{last_col_letter}2")
    ws["A2"] = sanitizar_celula_excel(subtitle)
    ws["A2"].font = FONT_SUBTITLE
    ws["A2"].fill = FILL_NAVY_SUB
    ws["A2"].alignment = ALIGN_LEFT_INDENT
    ws.row_dimensions[2].height = 22

    n_tot = len(items)
    n_err = sum(1 for x in items if x["qtd_erros"] > 0)
    n_ok = n_tot - n_err
    n_act = sum(1 for x in items if x["ativo"])
    n_inat = n_tot - n_act
    n_act_err = sum(1 for x in items if x["ativo"] and x["qtd_erros"] > 0)

    ws.merge_cells(f"A3:{last_col_letter}3")
    if somente_irregulares:
        ws["A3"] = (
            f"Total com erro/incompleto neste recorte: {n_tot} técnicos   •   "
            f"Ativos: {n_act}   •   Inativos/Afastados/Férias: {n_inat}"
        )
    else:
        ws["A3"] = (
            f"Total no recorte: {n_tot} técnicos   •   Com pendência: {n_err}   •   "
            f"Completos: {n_ok}   •   Ativos: {n_act}   •   Inativos/Afastados/Férias: {n_inat}"
        )
    ws["A3"].font = FONT_BANNER_ERR if n_act_err > 0 else FONT_BANNER_OK
    ws["A3"].fill = FILL_ERR if n_act_err > 0 else FILL_ZEBRA
    ws["A3"].alignment = ALIGN_LEFT_INDENT
    ws.row_dimensions[3].height = 22

    ws.merge_cells(f"A4:{last_col_letter}4")
    ws["A4"] = "Ordenação padrão: Situação (Ativos primeiro) → Supervisão → Cidade / UF → Base ATP → Nome do Técnico"
    ws["A4"].font = FONT_NOTE
    ws["A4"].fill = FILL_SLATE
    ws["A4"].alignment = ALIGN_LEFT_INDENT
    ws.row_dimensions[4].height = 18
    ws.row_dimensions[5].height = 8

    ws.row_dimensions[6].height = 28
    align_th_left = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1)
    align_th_center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for c_i, h in enumerate(headers, start=1):
        c = ws.cell(6, c_i, value=h)
        c.font = FONT_TH
        c.fill = FILL_NAVY
        c.alignment = align_th_center if c_i in (5, 6, 8, 9, 10) or c_i >= 12 else align_th_left
        c.border = BORDER_DATA

    for idx, x in enumerate(items, start=7):
        ws.row_dimensions[idx].height = 20
        zebra = FILL_ZEBRA if idx % 2 == 0 else FILL_WHITE
        vals = [
            sanitizar_celula_excel(x["supervisao"]),
            sanitizar_celula_excel(x["cidade"]),
            sanitizar_celula_excel(x["base_atp"]),
            sanitizar_celula_excel(x["nome"]),
            sanitizar_celula_excel(x["situacao"]),
            sanitizar_celula_excel(x["matricula"]),
            sanitizar_celula_excel(x["email"]),
            sanitizar_celula_excel(x["cpf"]),
            sanitizar_celula_excel(x["celular"]),
            x["qtd_erros"],
            sanitizar_celula_excel(x["resumo_erros"]),
            x["err_mat"],
            x["err_sup"],
            x["err_base"],
            x["err_email"],
            x["err_cpf"],
            x["err_cel"],
        ]
        for c_i, v in enumerate(vals, start=1):
            c = ws.cell(idx, c_i, value=v)
            c.border = BORDER_DATA
            c.fill = zebra
            c.font = FONT_DATA
            c.alignment = ALIGN_CENTER if c_i in (5, 6, 8, 9, 10) or c_i >= 12 else ALIGN_LEFT

            if c_i == 5:
                if x["ativo"]:
                    c.fill = FILL_OK
                    c.font = FONT_SIT_OK
                else:
                    c.fill = FILL_ZEBRA
                    c.font = FONT_SIT_INAT
            elif c_i == 10:
                c.font = FONT_ERR_NUM if x["qtd_erros"] > 0 else FONT_OK_NUM
            elif c_i == 11:
                if x["qtd_erros"] > 0:
                    c.font = FONT_ERR_TXT
                else:
                    c.fill = FILL_OK
                    c.font = FONT_OK_TXT
            elif c_i >= 12:
                if v == "OK":
                    c.fill = FILL_OK
                    c.font = FONT_TAG_OK
                elif "Fora" in str(v) or "inválid" in str(v) or "incompleto" in str(v):
                    c.fill = FILL_WARN
                    c.font = FONT_TAG_WARN
                else:
                    c.fill = FILL_ERR
                    c.font = FONT_TAG_ERR

    last_r = max(6, 6 + len(items))
    if items:
        ws.auto_filter.ref = f"A6:{last_col_letter}{last_r}"

    min_w = {1: 28, 2: 20, 3: 24, 4: 34, 5: 13, 6: 16, 7: 28, 8: 15, 9: 16, 10: 11, 11: 44}
    for c_i in range(1, len(headers) + 1):
        max_len = len(headers[c_i - 1])
        for r_i in range(7, last_r + 1):
            max_len = max(max_len, len(str(ws.cell(r_i, c_i).value or "")))
        ws.column_dimensions[get_column_letter(c_i)].width = min(max(max_len + 3, min_w.get(c_i, 16)), 55)

    return last_r


def gerar_workbook_cadastros_irregulares_xlsx(
    total_avaliados: int,
    irregulares: List[Dict[str, Any]],
    escopo_label: str = "Visão Completa",
    *,
    agrupamento: str = "supervisor",
    somente_irregulares: bool = True,
    total_completos: Optional[int] = None,
) -> io.BytesIO:
    """Constrói o workbook padronizado com Resumo, Consolidado Geral e abas por Supervisor ou Base ATP."""
    agrup_norm = normalizar_agrupamento(agrupamento)
    now_str = agora_brasilia().strftime("%d/%m/%Y às %H:%M")

    n_com_erro_lista = sum(1 for x in irregulares if x["qtd_erros"] > 0)
    if total_completos is None:
        total_completos = max(0, total_avaliados - n_com_erro_lista)

    wb = openpyxl.Workbook()
    ws_res = wb.active
    ws_res.title = "Resumo"

    ws_all = wb.create_sheet(title="Consolidado Geral")
    titulo_consolidado = (
        "AUDITORIA CADASTRAL DE TÉCNICOS • CONSOLIDADO GERAL DE INCONSISTÊNCIAS"
        if somente_irregulares
        else "AUDITORIA CADASTRAL DE TÉCNICOS • CONSOLIDADO GERAL DE CADASTROS"
    )
    _write_detail_sheet(
        ws_all,
        titulo_consolidado,
        f"Data de Emissão: {now_str}   |   Escopo: {escopo_label}   |   Base Avaliada: {total_avaliados} técnicos",
        irregulares,
        somente_irregulares=somente_irregulares,
    )

    campo_grupo = "base_atp" if agrup_norm == "base_atp" else "supervisao"
    sentinela_vazio = "SEM BASE ATP" if agrup_norm == "base_atp" else "SEM SUPERVISOR"
    rotulo_grupo = "BASE ATP" if agrup_norm == "base_atp" else "SUPERVISÃO"

    grupos = defaultdict(list)
    for x in irregulares:
        grupos[x[campo_grupo]].append(x)

    group_names = sorted([k for k in grupos.keys() if k != sentinela_vazio], key=str.upper)
    if sentinela_vazio in grupos:
        group_names.append(sentinela_vazio)

    usados = {"resumo", "consolidado geral"}
    group_meta = []
    prefixo_aba = "CADASTROS ERRADOS OU INCOMPLETOS" if somente_irregulares else "AUDITORIA DE CADASTROS"
    for grp_full in group_names:
        aba = sanitizar_aba(grp_full, usados, modo=agrup_norm)
        itens_grp = grupos[grp_full]
        ws_grp = wb.create_sheet(title=aba)
        last_r = _write_detail_sheet(
            ws_grp,
            f"{prefixo_aba} • {rotulo_grupo}: {grp_full.upper()}",
            f"Data de Emissão: {now_str}   |   Escopo: {escopo_label}",
            itens_grp,
            somente_irregulares=somente_irregulares,
        )
        group_meta.append((aba, grp_full, itens_grp, last_r))

    # Construção da Aba Capa 'Resumo' (colunas B..M = 12 colunas de dados)
    ws_res.views.sheetView[0].showGridLines = False
    ws_res.sheet_properties.tabColor = "EF4444" if somente_irregulares else "1D4ED8"
    widths_res = {
        "A": 3, "B": 24, "C": 34, "D": 12, "E": 14, "F": 14,
        "G": 14, "H": 12, "I": 12, "J": 12, "K": 12, "L": 12, "M": 12, "N": 3,
    }
    for col, w in widths_res.items():
        ws_res.column_dimensions[col].width = w

    ws_res.row_dimensions[1].height = 10
    ws_res.merge_cells("B2:M2")
    ws_res["B2"] = (
        f"AUDITORIA DE CADASTROS DE TÉCNICOS • RESUMO POR {rotulo_grupo}, CIDADE E BASE ATP"
        if agrup_norm == "supervisor"
        else "AUDITORIA DE CADASTROS DE TÉCNICOS • RESUMO POR BASE ATP E SUPERVISÃO"
    )
    ws_res["B2"].font = FONT_TITLE
    ws_res["B2"].fill = FILL_NAVY
    ws_res["B2"].alignment = ALIGN_LEFT_INDENT
    ws_res.row_dimensions[2].height = 32

    ws_res.merge_cells("B3:M3")
    modo_txt = "Apenas com erro / incompleto" if somente_irregulares else "Todos os cadastros"
    ws_res["B3"] = sanitizar_celula_excel(
        f"Emissão: {now_str}   |   Escopo: {escopo_label}   |   Modo: {modo_txt}   |   "
        f"Listados: {len(irregulares)} (c/ erro: {n_com_erro_lista})"
    )
    ws_res["B3"].font = FONT_SUBTITLE
    ws_res["B3"].fill = FILL_NAVY_SUB
    ws_res["B3"].alignment = ALIGN_LEFT_INDENT
    ws_res.row_dimensions[3].height = 22
    ws_res.row_dimensions[4].height = 10

    first_r = 11
    has_groups = len(group_meta) > 0
    last_r_sum = first_r + len(group_meta) - 1 if has_groups else first_r
    tot_r = last_r_sum + 1

    ws_res.row_dimensions[5].height = 18
    ws_res.row_dimensions[6].height = 30
    ws_res.row_dimensions[7].height = 16
    ws_res.row_dimensions[8].height = 12

    cards = [
        (
            "B", "D",
            "TOTAL COM ERRO / INCOMPLETO",
            f"=G{tot_r}" if has_groups else 0,
            ERR_BG if n_com_erro_lista > 0 else OK_BG,
            ERR_TXT if n_com_erro_lista > 0 else OK_TXT,
            "Registros com alguma pendência",
        ),
        (
            "E", "G",
            "ATIVOS NO RECORTE",
            f"=D{tot_r}" if has_groups else 0,
            WARN_BG if has_groups else OK_BG,
            WARN_TXT if has_groups else OK_TXT,
            "Ativos + Emprestados listados",
        ),
        (
            "H", "J",
            "INATIVOS / FÉRIAS / AFASTADOS",
            f"=E{tot_r}" if has_groups else 0,
            SLATE_BG,
            NAVY,
            "Demais situações no recorte",
        ),
        (
            "K", "M",
            "TÉCNICOS 100% COMPLETOS",
            total_completos,
            OK_BG,
            OK_TXT,
            "Sem nenhuma pendência cadastral",
        ),
    ]
    for ci, cf, lbl, val, bg, fg, sub in cards:
        ws_res.merge_cells(f"{ci}5:{cf}5")
        ws_res.merge_cells(f"{ci}6:{cf}6")
        ws_res.merge_cells(f"{ci}7:{cf}7")
        ws_res[f"{ci}5"] = lbl
        ws_res[f"{ci}5"].font = FONT_CARD_LBL
        ws_res[f"{ci}5"].alignment = ALIGN_CENTER
        ws_res[f"{ci}6"] = val
        ws_res[f"{ci}6"].number_format = "#,##0"
        ws_res[f"{ci}6"].font = Font(name="Calibri", size=18, bold=True, color=fg)
        ws_res[f"{ci}6"].alignment = ALIGN_CENTER
        ws_res[f"{ci}7"] = sub
        ws_res[f"{ci}7"].font = FONT_CARD_SUB
        ws_res[f"{ci}7"].alignment = ALIGN_CENTER
        card_fill = PatternFill("solid", fgColor=bg)
        for r_i in (5, 6, 7):
            for col_idx in range(openpyxl.utils.column_index_from_string(ci), openpyxl.utils.column_index_from_string(cf) + 1):
                c = ws_res.cell(r_i, col_idx)
                c.fill = card_fill
                c.border = BORDER_DATA

    ws_res.merge_cells("B9:M9")
    ws_res["B9"] = f"RESUMO POR {rotulo_grupo} (CLIQUE NO NOME PARA ABRIR A ABA INDIVIDUAL)"
    ws_res["B9"].font = FONT_SEC
    ws_res.row_dimensions[9].height = 22

    hdrs_res = [
        f"Aba ({'Base ATP' if agrup_norm == 'base_atp' else 'Supervisor'})",
        "Base ATP Completa" if agrup_norm == "base_atp" else "Supervisor Completo",
        "Ativos",
        "Inat./Férias",
        "Total Listados",
        "Total c/ Erro",
        "Matrícula",
        "Sem Sup.",
        "Sem Base",
        "E-mail",
        "CPF",
        "Celular",
    ]
    ws_res.row_dimensions[10].height = 24
    for idx, h in enumerate(hdrs_res, start=2):
        c = ws_res.cell(10, idx, value=h)
        c.font = FONT_TH_RES
        c.fill = FILL_NAVY
        c.alignment = ALIGN_CENTER if idx >= 4 else ALIGN_LEFT_INDENT
        c.border = BORDER_HDR

    if has_groups:
        for i, (aba, grp_full, _itens_grp, lr) in enumerate(group_meta):
            r = first_r + i
            ws_res.row_dimensions[r].height = 21
            fill = FILL_WHITE if i % 2 == 0 else FILL_ZEBRA

            c_aba = ws_res.cell(r, 2, value=aba)
            c_aba.hyperlink = f"#'{aba}'!A1"
            c_aba.font = FONT_LINK
            c_aba.alignment = ALIGN_LEFT_INDENT

            c_grp = ws_res.cell(r, 3, value=sanitizar_celula_excel(grp_full))
            c_grp.font = FONT_DATA
            c_grp.alignment = ALIGN_LEFT_INDENT

            # Ativos = "Ativo" + "Emprestado" (estritamente alinhado a tb_tecnico.ativo = true)
            ws_res.cell(r, 4, value=f'=COUNTIF(\'{aba}\'!E7:E{lr},"Ativo")+COUNTIF(\'{aba}\'!E7:E{lr},"Emprestado")').number_format = "#,##0"
            ws_res.cell(r, 5, value=f"=F{r}-D{r}").number_format = "#,##0"
            ws_res.cell(r, 6, value=f"=COUNTA('{aba}'!D7:D{lr})").number_format = "#,##0"
            ws_res.cell(r, 7, value=f'=COUNTIF(\'{aba}\'!J7:J{lr},">0")').number_format = "#,##0"
            ws_res.cell(r, 8, value=f'=COUNTIF(\'{aba}\'!L7:L{lr},"<>OK")').number_format = "#,##0"
            ws_res.cell(r, 9, value=f'=COUNTIF(\'{aba}\'!M7:M{lr},"<>OK")').number_format = "#,##0"
            ws_res.cell(r, 10, value=f'=COUNTIF(\'{aba}\'!N7:N{lr},"<>OK")').number_format = "#,##0"
            ws_res.cell(r, 11, value=f'=COUNTIF(\'{aba}\'!O7:O{lr},"<>OK")').number_format = "#,##0"
            ws_res.cell(r, 12, value=f'=COUNTIF(\'{aba}\'!P7:P{lr},"<>OK")').number_format = "#,##0"
            ws_res.cell(r, 13, value=f'=COUNTIF(\'{aba}\'!Q7:Q{lr},"<>OK")').number_format = "#,##0"

            for col_idx in range(2, 14):
                c = ws_res.cell(r, col_idx)
                c.fill = fill
                c.border = BORDER_DATA
                if col_idx >= 4:
                    c.alignment = ALIGN_CENTER
                    c.font = FONT_DATA_BOLD if col_idx in (6, 7) else FONT_DATA

        ws_res.row_dimensions[tot_r].height = 24
        ws_res.cell(tot_r, 2, value="TOTAL GERAL").alignment = ALIGN_LEFT_INDENT
        sufixo_abas = "bases ATP" if agrup_norm == "base_atp" else "abas de supervisão"
        ws_res.cell(tot_r, 3, value=f"{len(group_meta)} {sufixo_abas}").alignment = ALIGN_LEFT_INDENT
        for col_idx in range(4, 14):
            cl = get_column_letter(col_idx)
            c = ws_res.cell(tot_r, col_idx, value=f"=SUM({cl}{first_r}:{cl}{last_r_sum})")
            c.number_format = "#,##0"
            c.alignment = ALIGN_CENTER
    else:
        ws_res.merge_cells(f"B{first_r}:M{first_r}")
        ws_res[f"B{first_r}"] = "Nenhum colaborador encontrado para os filtros selecionados."
        ws_res[f"B{first_r}"].font = FONT_SIT_OK
        ws_res[f"B{first_r}"].fill = FILL_OK
        ws_res[f"B{first_r}"].alignment = ALIGN_CENTER
        ws_res.row_dimensions[first_r].height = 24
        ws_res.row_dimensions[tot_r].height = 24
        ws_res.cell(tot_r, 2, value="TOTAL GERAL").alignment = ALIGN_LEFT_INDENT
        ws_res.cell(tot_r, 3, value="0 abas").alignment = ALIGN_LEFT_INDENT
        for col_idx in range(4, 14):
            c = ws_res.cell(tot_r, col_idx, value=0)
            c.number_format = "#,##0"
            c.alignment = ALIGN_CENTER

    for col_idx in range(2, 14):
        c = ws_res.cell(tot_r, col_idx)
        c.fill = FILL_NAVY_SUB
        c.border = BORDER_HDR
        c.font = FONT_TOTAL

    r_sec2 = tot_r + 2
    ws_res.row_dimensions[tot_r + 1].height = 12
    ws_res.row_dimensions[r_sec2].height = 22
    ws_res.merge_cells(f"B{r_sec2}:M{r_sec2}")
    ws_res[f"B{r_sec2}"] = "DISTRIBUIÇÃO POR SUPERVISÃO, CIDADE / UF E BASE ATP"
    ws_res[f"B{r_sec2}"].font = FONT_SEC

    r_hdr2 = r_sec2 + 1
    ws_res.row_dimensions[r_hdr2].height = 24
    ws_res.merge_cells(f"B{r_hdr2}:C{r_hdr2}")
    ws_res[f"B{r_hdr2}"] = "Supervisão"
    ws_res.merge_cells(f"D{r_hdr2}:E{r_hdr2}")
    ws_res[f"D{r_hdr2}"] = "Cidade / UF"
    ws_res.merge_cells(f"F{r_hdr2}:H{r_hdr2}")
    ws_res[f"F{r_hdr2}"] = "Base ATP"
    ws_res[f"I{r_hdr2}"] = "Ativos"
    ws_res[f"J{r_hdr2}"] = "Inat./Férias"
    ws_res[f"K{r_hdr2}"] = "Total List."
    ws_res[f"L{r_hdr2}"] = "Com Erro"
    ws_res[f"M{r_hdr2}"] = "Matríc. Err."
    for col_idx in range(2, 14):
        c = ws_res.cell(r_hdr2, col_idx)
        c.font = FONT_TH_RES
        c.fill = FILL_NAVY
        c.border = BORDER_HDR
        c.alignment = ALIGN_CENTER if col_idx >= 9 else ALIGN_LEFT_INDENT

    loc_groups = defaultdict(lambda: {"act": 0, "inat": 0, "err": 0, "mat": 0})
    for x in irregulares:
        key = (x["supervisao"], x["cidade"], x["base_atp"])
        if x["ativo"]:
            loc_groups[key]["act"] += 1
        else:
            loc_groups[key]["inat"] += 1
        if x["qtd_erros"] > 0:
            loc_groups[key]["err"] += 1
        if x["err_mat"] != "OK":
            loc_groups[key]["mat"] += 1

    sorted_locs = sorted(
        loc_groups.items(),
        key=lambda kv: (
            "ZZZZ" if kv[0][0] == "SEM SUPERVISOR" else kv[0][0].upper(),
            "ZZZZ" if kv[0][1] == "SEM CIDADE" else kv[0][1].upper(),
            "ZZZZ" if kv[0][2] == "SEM BASE ATP" else kv[0][2].upper(),
        ),
    )

    for j, ((sup_n, cid_n, base_n), cnt) in enumerate(sorted_locs):
        rr = r_hdr2 + 1 + j
        ws_res.row_dimensions[rr].height = 20
        fill = FILL_WHITE if j % 2 == 0 else FILL_ZEBRA
        ws_res.merge_cells(f"B{rr}:C{rr}")
        ws_res.merge_cells(f"D{rr}:E{rr}")
        ws_res.merge_cells(f"F{rr}:H{rr}")
        ws_res[f"B{rr}"] = sanitizar_celula_excel(sup_n)
        ws_res[f"D{rr}"] = sanitizar_celula_excel(cid_n)
        ws_res[f"F{rr}"] = sanitizar_celula_excel(base_n)
        ws_res[f"I{rr}"] = cnt["act"]
        ws_res[f"J{rr}"] = cnt["inat"]
        ws_res[f"K{rr}"] = cnt["act"] + cnt["inat"]
        ws_res[f"L{rr}"] = cnt["err"]
        ws_res[f"M{rr}"] = cnt["mat"]
        for col_idx in range(2, 14):
            c = ws_res.cell(rr, col_idx)
            c.fill = fill
            c.border = BORDER_DATA
            c.font = FONT_DATA_BOLD if col_idx == 12 else FONT_DATA
            if col_idx >= 9:
                c.number_format = "#,##0"
                c.alignment = ALIGN_CENTER
            else:
                c.alignment = ALIGN_LEFT_INDENT

    wb.active = 0
    stream = io.BytesIO()
    wb.save(stream)
    stream.seek(0)
    return stream
