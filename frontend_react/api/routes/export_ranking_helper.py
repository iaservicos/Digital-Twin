from datetime import datetime, timedelta, timezone
import functools
import io
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple


NAVY_HEADER = "0B192C"
NAVY_SUBHEADER = "1E3E62"
ZEBRA_ROW = "F8FAFC"
ZEBRA_ALT = "F1F5F9"
WHITE = "FFFFFF"
BORDER_GRAY = "CBD5E1"
GREEN_TEXT = "065F46"
GREEN_BG = "D1FAE5"
AMBER_TEXT = "92400E"
AMBER_BG = "FEF3C7"
EMERALD_BG = "ECFDF5"
EMERALD_ACCENT = "10B981"
ROSE_TEXT = "991B1B"
ROSE_BG = "FEE2E2"
BLUE_ACCENT = "1D4ED8"
LIGHT_TEXT = "E0F2FE"
MUTED_TEXT = "475569"
DARK_TEXT = "0F172A"
HEADER_LOGO_ROW_HEIGHT_PT = 44.0


def _is_dezembro_brasilia(agora: Optional[datetime] = None) -> bool:
    """Retorna True exclusivamente em dezembro (fuso de Brasília) para tema natalino automático."""
    if agora is None:
        try:
            from zoneinfo import ZoneInfo

            tz = ZoneInfo("America/Sao_Paulo")
        except Exception:
            tz = timezone(timedelta(hours=-3))
        agora = datetime.now(tz)
    return agora.month == 12


def _localizar_logo_cabecalho(natal: Optional[bool] = None) -> Optional[Path]:
    """Localiza o PNG oficial da marca Brilha+ (ou edição natalina em dezembro) no bundle da API ou frontend."""
    if natal is None:
        natal = _is_dezembro_brasilia()
    base_dir = Path(__file__).resolve().parent
    diretorios = (
        base_dir.parent / "assets",
        base_dir.parents[1] / "frontend_react" / "public" / "Logo",
        base_dir.parents[2] / "frontend_react" / "public" / "Logo",
    )
    nomes = (
        ("brilha-mais-logo-V3-natal.png", "brilha-mais-logo-V3-trimmed.png")
        if natal
        else ("brilha-mais-logo-V3-trimmed.png",)
    )
    for nome_arquivo in nomes:
        for pasta in diretorios:
            caminho = pasta / nome_arquivo
            if caminho.is_file():
                return caminho
    return None


@functools.lru_cache(maxsize=2)
def _carregar_logo_cabecalho_por_modo(natal: bool) -> Optional[Tuple[bytes, int, int]]:
    """Carrega e redimensiona em alta resolução o PNG do logo para o cabeçalho Excel."""
    logo_path = _localizar_logo_cabecalho(natal=natal)
    if not logo_path:
        return None
    try:
        from PIL import Image as PILImage

        with PILImage.open(logo_path) as im:
            im_rgba = im.convert("RGBA")
            w_orig, h_orig = im_rgba.size
            if w_orig <= 0 or h_orig <= 0:
                return None
            aspect = w_orig / float(h_orig)
            is_natal_asset = "natal" in logo_path.name
            disp_h = 46 if is_natal_asset else 36
            disp_w = max(1, round(disp_h * aspect))
            raster_h = 115 if is_natal_asset else 90
            raster_w = max(1, round(raster_h * aspect))
            resample = PILImage.Resampling.LANCZOS if hasattr(PILImage, "Resampling") else PILImage.LANCZOS
            resized = im_rgba.resize((raster_w, raster_h), resample)
            buf = io.BytesIO()
            resized.save(buf, format="PNG")
            return buf.getvalue(), disp_w, disp_h
    except Exception:
        return None


def _carregar_logo_cabecalho() -> Optional[Tuple[bytes, int, int]]:
    """Seleciona dinamicamente o logo oficial (ou natalino apenas em dezembro)."""
    return _carregar_logo_cabecalho_por_modo(_is_dezembro_brasilia())


def _inserir_logo_cabecalho(
    ws,
    col_ini_idx: int,
    col_fim_idx: int,
    row_idx: int,
    fallback_cell: str,
    row_height_pt: float = HEADER_LOGO_ROW_HEIGHT_PT,
) -> bool:
    """Centraliza a imagem do logo oficial no banner escuro; aplica texto simples apenas em fallback."""
    logo_info = _carregar_logo_cabecalho()
    if not logo_info:
        ws[fallback_cell] = "PROGRAMA BRILHA+"
        return False

    from openpyxl.drawing.image import Image as XLImage
    from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, OneCellAnchor
    from openpyxl.drawing.xdr import XDRPositiveSize2D
    from openpyxl.utils import get_column_letter
    from openpyxl.utils.units import pixels_to_EMU

    logo_bytes, disp_w, disp_h = logo_info

    col_widths_px: List[Tuple[int, float]] = []
    for c_idx in range(col_ini_idx, col_fim_idx + 1):
        w_chars = float(ws.column_dimensions[get_column_letter(c_idx)].width or 11.0)
        col_widths_px.append((c_idx, max(12.0, w_chars * 7.0 + 5.0)))

    total_band_px = sum(w for _, w in col_widths_px)
    target_left_px = max(0.0, (total_band_px - disp_w) / 2.0)

    acum = 0.0
    anchor_col_1idx = col_ini_idx
    col_off_px = 0
    for c_idx, c_px in col_widths_px:
        if acum + c_px > target_left_px:
            anchor_col_1idx = c_idx
            col_off_px = int(round(max(0.0, target_left_px - acum)))
            break
        acum += c_px

    row_px = row_height_pt * (96.0 / 72.0)
    row_off_px = int(round(max(0.0, (row_px - disp_h) / 2.0)))

    img = XLImage(io.BytesIO(logo_bytes))
    img.width = disp_w
    img.height = disp_h
    img.anchor = OneCellAnchor(
        _from=AnchorMarker(
            col=anchor_col_1idx - 1,
            colOff=pixels_to_EMU(col_off_px),
            row=row_idx - 1,
            rowOff=pixels_to_EMU(row_off_px),
        ),
        ext=XDRPositiveSize2D(
            cx=pixels_to_EMU(disp_w),
            cy=pixels_to_EMU(disp_h),
        ),
    )
    ws.add_image(img)
    ws[fallback_cell] = None
    return True


def sanitizar_nome_aba_coordenador(supervisor_nome: str, nomes_usados_lower: Set[str]) -> str:
    """Gera nome curto, legível e único (<= 31 chars, sem caracteres inválidos) para aba de coordenador."""
    bruto = re.sub(r'[\[\]:*?/\\]+', ' ', (supervisor_nome or '').strip())
    palavras = [p for p in bruto.split() if p]
    if not palavras:
        base = "Sem Gestor"
    elif bruto.upper() == "SUPERVISÃO GERAL":
        base = "Supervisao Geral"
    else:
        base = palavras[0].capitalize()

    candidato = base[:31].strip() or "Gestor"
    ignorar = {"da", "de", "do", "das", "dos", "e"}
    extras = [p.capitalize() for p in palavras[1:] if p.lower() not in ignorar]

    if candidato.lower() in nomes_usados_lower:
        for ext in extras:
            tentativa = f"{base} {ext}"[:31].strip()
            if tentativa.lower() not in nomes_usados_lower:
                candidato = tentativa
                break

    if candidato.lower() in nomes_usados_lower:
        idx = 2
        while True:
            suf = f" {idx}"
            tentativa = f"{candidato[:31 - len(suf)]}{suf}".strip()
            if tentativa.lower() not in nomes_usados_lower:
                candidato = tentativa
                break
            idx += 1

    nomes_usados_lower.add(candidato.lower())
    return candidato


def _preencher_aba_dados(
    ws,
    dados_aba: List[Dict[str, Any]],
    is_aba_elegiveis: bool,
    periodo_label: str,
    data_emissao_str: str,
    label_gestao: str,
    label_regiao: str,
    label_base: str,
    label_elegibilidade: str,
) -> int:
    """Preenche uma aba tabular oficial ('Elegíveis & Premiação', 'Ranking Completo' ou aba individual de Coordenador)."""
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    thin_border = Border(
        left=Side(style='thin', color=BORDER_GRAY),
        right=Side(style='thin', color=BORDER_GRAY),
        top=Side(style='thin', color=BORDER_GRAY),
        bottom=Side(style='thin', color=BORDER_GRAY),
    )
    header_font = Font(name='Calibri', size=10, bold=True, color=WHITE)
    header_fill = PatternFill(start_color=NAVY_HEADER, end_color=NAVY_HEADER, fill_type='solid')
    header_align = Alignment(horizontal='center', vertical='center', wrap_text=True)

    ws.views.sheetView[0].showGridLines = True
    ws.freeze_panes = 'C7'

    last_col_letter = 'V' if is_aba_elegiveis else 'X'
    last_col_idx = 22 if is_aba_elegiveis else 24

    total_rec = len(dados_aba)
    eleg_list = [t for t in dados_aba if t.get("elegivel")]
    total_eleg = len(eleg_list)
    pct_eleg = (total_eleg / total_rec * 100.0) if total_rec > 0 else 0.0
    total_premio = sum(float(t.get("premio") or 0.0) for t in dados_aba if t.get("elegivel"))
    media_pts = (sum(float(t.get("pontosTotal") or 0.0) for t in eleg_list) / total_eleg) if total_eleg > 0 else 0.0

    # Linha 1: Banner exclusivo com Logo Oficial Programa Brilha+
    ws.merge_cells(f'A1:{last_col_letter}1')
    ws['A1'] = None
    ws['A1'].font = Font(name='Calibri', size=14, bold=True, color=WHITE)
    ws['A1'].fill = PatternFill(start_color=NAVY_HEADER, end_color=NAVY_HEADER, fill_type='solid')
    ws['A1'].alignment = Alignment(horizontal='center', vertical='center')
    ws.row_dimensions[1].height = HEADER_LOGO_ROW_HEIGHT_PT

    # Linha 2: Período e Data de Emissão
    ws.merge_cells(f'A2:{last_col_letter}2')
    ws['A2'] = f"Período de Apuração: {periodo_label}    |    Data de Emissão: {data_emissao_str}    |    Ambiente: Auditoria Oficial Digital Twin"
    ws['A2'].font = Font(name='Calibri', size=10, bold=True, color=LIGHT_TEXT)
    ws['A2'].fill = PatternFill(start_color=NAVY_SUBHEADER, end_color=NAVY_SUBHEADER, fill_type='solid')
    ws['A2'].alignment = Alignment(horizontal='center', vertical='center')
    ws.row_dimensions[2].height = 22

    # Linha 3: Filtros Aplicados
    ws.merge_cells(f'A3:{last_col_letter}3')
    ws['A3'] = (
        f"Filtros de Extração:   Gestão: {label_gestao}   •   Região: {label_regiao}   •   "
        f"Base ATP: {label_base}   •   Elegibilidade: {label_elegibilidade}"
    )
    ws['A3'].font = Font(name='Calibri', size=9.5, bold=True, color=DARK_TEXT)
    ws['A3'].fill = PatternFill(start_color=ZEBRA_ALT, end_color=ZEBRA_ALT, fill_type='solid')
    ws['A3'].alignment = Alignment(horizontal='center', vertical='center')
    ws.row_dimensions[3].height = 20

    # Linha 4: Totais e Premiação
    ws.merge_cells(f'A4:{last_col_letter}4')
    if is_aba_elegiveis:
        totais_str = (
            f"Técnicos Elegíveis neste Recorte: {total_eleg} ({pct_eleg:.1f}%)    |    "
            f"Premiação Estimada Total: R$ {total_premio:,.2f}    |    Média dos Elegíveis: {media_pts:.1f} pts"
        )
    else:
        totais_str = (
            f"Total Avaliados no Recorte: {total_rec} técnicos    |    "
            f"Elegíveis: {total_eleg} ({pct_eleg:.1f}%)    |    "
            f"Premiação Estimada Total: R$ {total_premio:,.2f}"
        )
    ws['A4'] = totais_str
    ws['A4'].font = Font(name='Calibri', size=10, bold=True, color="047857" if total_eleg > 0 else DARK_TEXT)
    ws['A4'].fill = PatternFill(start_color=EMERALD_BG if total_eleg > 0 else ZEBRA_ROW, end_color=EMERALD_BG if total_eleg > 0 else ZEBRA_ROW, fill_type='solid')
    ws['A4'].alignment = Alignment(horizontal='center', vertical='center')
    ws.row_dimensions[4].height = 22

    ws.row_dimensions[5].height = 10

    if is_aba_elegiveis:
        colunas = [
            "Posição", "Matrícula", "Nome do Técnico", "Região", "Base ATP", "Supervisor",
            "SLA Eq (%)", "Pts SLA (35.0)", "Reinc Eq (%)", "Pts Reinc Eq (15.0)",
            "Reinc Ind (%)", "Pts Reinc Ind (15.0)", "Perdas (%)", "Pts Perdas (20.0)",
            "Peças (%)", "Pts Peças (15.0)", "Chamados", "Pontuação Total", "Premiação Estimada",
            "Faixa de Premiação", "Validação da Supervisão", "Justificativa / Memória"
        ]
    else:
        colunas = [
            "Posição", "Matrícula", "Nome do Técnico", "Região", "Base ATP", "Supervisor",
            "SLA Eq (%)", "Pts SLA (35.0)", "Reinc Eq (%)", "Pts Reinc Eq (15.0)",
            "Reinc Ind (%)", "Pts Reinc Ind (15.0)", "Perdas (%)", "Pts Perdas (20.0)",
            "Peças (%)", "Pts Peças (15.0)", "Chamados", "Pontuação Total", "Status",
            "Premiação Estimada", "Faixa de Premiação", "Validação da Supervisão",
            "Justificativa / Memória", "Motivo de Inelegibilidade"
        ]

    ws.row_dimensions[6].height = 28
    for col_idx, col_name in enumerate(colunas, start=1):
        cell = ws.cell(row=6, column=col_idx, value=col_name)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_align
        cell.border = thin_border

    row_idx = 7
    for item in dados_aba:
        ws.row_dimensions[row_idx].height = 20
        is_zebra = (row_idx % 2 == 0)
        row_fill = PatternFill(start_color=ZEBRA_ROW if is_zebra else WHITE, end_color=ZEBRA_ROW if is_zebra else WHITE, fill_type='solid')

        ws.cell(row=row_idx, column=1, value=item["posicao"]).alignment = Alignment(horizontal='center', vertical='center')
        ws.cell(row=row_idx, column=2, value=item["matricula"]).alignment = Alignment(horizontal='center', vertical='center')
        ws.cell(row=row_idx, column=3, value=item["tecnico"]).alignment = Alignment(horizontal='left', vertical='center')
        ws.cell(row=row_idx, column=4, value=item["regiao"]).alignment = Alignment(horizontal='center', vertical='center')
        ws.cell(row=row_idx, column=5, value=item["base"]).alignment = Alignment(horizontal='left', vertical='center')
        ws.cell(row=row_idx, column=6, value=item["supervisor"]).alignment = Alignment(horizontal='left', vertical='center')

        pct_pairs = [
            (7, item["slaPct"], item["slaPts"]),
            (9, item["reincEqPct"], item["reincEqPts"]),
            (11, item["reincIndPct"], item["reincIndPts"]),
            (13, item["perdasPct"], item["perdasPts"]),
            (15, item["pecasPct"], item["pecasPts"]),
        ]
        for col_p, val_pct, val_pts in pct_pairs:
            c_pct = ws.cell(row=row_idx, column=col_p, value=val_pct / 100.0)
            c_pct.number_format = '0.0%'
            c_pct.alignment = Alignment(horizontal='right', vertical='center')

            c_pts = ws.cell(row=row_idx, column=col_p + 1, value=val_pts)
            c_pts.number_format = '0.0'
            c_pts.alignment = Alignment(horizontal='right', vertical='center')

        c_vol = ws.cell(row=row_idx, column=17, value=item["chamados"])
        c_vol.number_format = '#,##0'
        c_vol.alignment = Alignment(horizontal='right', vertical='center')

        c_total = ws.cell(row=row_idx, column=18, value=item["pontosTotal"])
        c_total.number_format = '0.0'
        c_total.font = Font(name='Calibri', size=10, bold=True)
        c_total.alignment = Alignment(horizontal='right', vertical='center')

        val_label = item.get("validacaoSupervisao") or ("OK - De acordo" if item.get("elegivel") else "Inelegível")
        val_lower = val_label.lower()
        if "férias" in val_lower or "ferias" in val_lower or "proporcional" in val_lower:
            val_fg, val_bg = AMBER_TEXT, AMBER_BG
        elif val_lower.startswith("ok"):
            val_fg, val_bg = GREEN_TEXT, GREEN_BG
        else:
            val_fg, val_bg = ROSE_TEXT, ROSE_BG

        if is_aba_elegiveis:
            c_premio = ws.cell(row=row_idx, column=19, value=item["premio"])
            c_premio.number_format = '[$R$-pt-BR] #,##0.00'
            c_premio.font = Font(name='Calibri', size=10, bold=True, color="047857" if item["premio"] > 0 else "64748B")
            c_premio.alignment = Alignment(horizontal='right', vertical='center')

            c_faixa = ws.cell(row=row_idx, column=20, value=item["faixaPremio"])
            c_faixa.font = Font(name='Calibri', size=9.5, bold=True)
            c_faixa.alignment = Alignment(horizontal='center', vertical='center')

            c_val = ws.cell(row=row_idx, column=21, value=val_label)
            c_val.font = Font(name='Calibri', size=9.5, bold=True, color=val_fg)
            c_val.fill = PatternFill(start_color=val_bg, end_color=val_bg, fill_type='solid')
            c_val.alignment = Alignment(horizontal='center', vertical='center')

            c_just = ws.cell(row=row_idx, column=22, value=item.get("justificativaPremio") or "")
            c_just.alignment = Alignment(horizontal='left', vertical='center')
        else:
            c_status = ws.cell(row=row_idx, column=19, value=item["status"])
            c_status.font = Font(name='Calibri', size=9.5, bold=True, color=GREEN_TEXT if item["elegivel"] else ROSE_TEXT)
            c_status.fill = PatternFill(start_color=GREEN_BG if item["elegivel"] else ROSE_BG, end_color=GREEN_BG if item["elegivel"] else ROSE_BG, fill_type='solid')
            c_status.alignment = Alignment(horizontal='center', vertical='center')

            c_premio = ws.cell(row=row_idx, column=20, value=item["premio"])
            c_premio.number_format = '[$R$-pt-BR] #,##0.00'
            c_premio.font = Font(name='Calibri', size=10, bold=bool(item["premio"] > 0), color="047857" if item["premio"] > 0 else "64748B")
            c_premio.alignment = Alignment(horizontal='right', vertical='center')

            c_faixa = ws.cell(row=row_idx, column=21, value=item.get("faixaPremio") or "Inelegível")
            c_faixa.font = Font(name='Calibri', size=9.5, bold=True)
            c_faixa.alignment = Alignment(horizontal='center', vertical='center')

            c_val = ws.cell(row=row_idx, column=22, value=val_label)
            c_val.font = Font(name='Calibri', size=9.5, bold=True, color=val_fg)
            c_val.fill = PatternFill(start_color=val_bg, end_color=val_bg, fill_type='solid')
            c_val.alignment = Alignment(horizontal='center', vertical='center')

            c_just = ws.cell(row=row_idx, column=23, value=item.get("justificativaPremio") or "")
            c_just.alignment = Alignment(horizontal='left', vertical='center')

            c_motivo = ws.cell(row=row_idx, column=24, value=item["motivo"])
            c_motivo.alignment = Alignment(horizontal='left', vertical='center')

        skip_fill_cols = {21} if is_aba_elegiveis else {19, 22}
        for c_idx in range(1, last_col_idx + 1):
            cell = ws.cell(row=row_idx, column=c_idx)
            cell.border = thin_border
            if c_idx not in skip_fill_cols:
                cell.fill = row_fill

        row_idx += 1

    last_data_row = row_idx - 1
    if last_data_row >= 7:
        ws.auto_filter.ref = f"A6:{last_col_letter}{last_data_row}"

    min_widths = {19: 16, 20: 19, 21: 28, 22: 34} if is_aba_elegiveis else {19: 14, 20: 18, 21: 19, 22: 28, 23: 34, 24: 28}
    for col in ws.columns:
        col_idx = col[0].column
        col_letter = get_column_letter(col_idx)
        max_len = 0
        for cell in col:
            if cell.row <= 5:
                continue
            val_str = str(cell.value or '')
            if len(val_str) > max_len:
                max_len = len(val_str)
        ws.column_dimensions[col_letter].width = max(max_len + 4, min_widths.get(col_idx, 11))

    _inserir_logo_cabecalho(ws, 1, last_col_idx, 1, "A1", HEADER_LOGO_ROW_HEIGHT_PT)

    return last_data_row


def _construir_aba_resumo(
    ws,
    coord_tabs_meta: List[Tuple[str, str, int]],
    ranking_last_row: int,
    periodo_label: str,
    data_emissao_str: str,
    label_gestao: str,
    label_regiao: str,
    label_base: str,
    label_elegibilidade: str,
) -> None:
    """Constrói a aba de capa 'Resumo' com totais dinâmicos de ganhadores, valor a pagar e consolidado por coordenador."""
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import column_index_from_string

    thin_side = Side(style="thin", color=BORDER_GRAY)
    med_navy = Side(style="medium", color=NAVY_HEADER)
    card_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)
    header_border = Border(left=thin_side, right=thin_side, top=med_navy, bottom=med_navy)
    total_border = Border(left=thin_side, right=thin_side, top=med_navy, bottom=med_navy)

    ws.views.sheetView[0].showGridLines = False
    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1
    ws.sheet_properties.tabColor = EMERALD_ACCENT

    col_widths = {
        "A": 3, "B": 18, "C": 34, "D": 14, "E": 14, "F": 14,
        "G": 14, "H": 14, "I": 14, "J": 20, "K": 3,
    }
    for col, w in col_widths.items():
        ws.column_dimensions[col].width = w

    ws.row_dimensions[1].height = 12
    ws.row_dimensions[2].height = HEADER_LOGO_ROW_HEIGHT_PT
    ws.row_dimensions[3].height = 22
    ws.row_dimensions[4].height = 20
    ws.row_dimensions[5].height = 12

    ws.merge_cells("B2:J2")
    ws["B2"] = None
    ws["B2"].font = Font(name="Calibri", size=15, bold=True, color=WHITE)
    ws["B2"].fill = PatternFill("solid", fgColor=NAVY_HEADER)
    ws["B2"].alignment = Alignment(horizontal="center", vertical="center")
    _inserir_logo_cabecalho(ws, 2, 10, 2, "B2", HEADER_LOGO_ROW_HEIGHT_PT)

    ws.merge_cells("B3:J3")
    ws["B3"] = f"Período de Apuração: {periodo_label}   |   Data de Emissão: {data_emissao_str}   |   Ambiente: Auditoria Oficial Digital Twin"
    ws["B3"].font = Font(name="Calibri", size=10, color=LIGHT_TEXT)
    ws["B3"].fill = PatternFill("solid", fgColor=NAVY_SUBHEADER)
    ws["B3"].alignment = Alignment(horizontal="left", vertical="center", indent=1)

    ws.merge_cells("B4:J4")
    ws["B4"] = (
        f"Filtros: Gestão: {label_gestao}  •  Região: {label_regiao}  •  "
        f"Base ATP: {label_base}  •  Elegibilidade: {label_elegibilidade}"
    )
    ws["B4"].font = Font(name="Calibri", size=9.5, italic=True, color=MUTED_TEXT)
    ws["B4"].fill = PatternFill("solid", fgColor=ZEBRA_ROW)
    ws["B4"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    for col_idx in range(2, 11):
        ws.cell(4, col_idx).border = Border(bottom=thin_side)

    # Tabela 1 inicia na linha 10 (cabeçalho linha 11, dados linha 12..N)
    n_coords = len(coord_tabs_meta)
    first_coord_row = 12
    last_coord_row = first_coord_row + n_coords - 1 if n_coords > 0 else first_coord_row
    total_row = last_coord_row + 1

    # Cards de KPI (Linhas 6..8)
    ws.row_dimensions[6].height = 20
    ws.row_dimensions[7].height = 34
    ws.row_dimensions[8].height = 18
    ws.row_dimensions[9].height = 14

    cards = [
        ("B", "C", "QUANTIDADE DE GANHADORES", f"=E{total_row}" if n_coords > 0 else 0, "#,##0", EMERALD_BG, GREEN_TEXT, "Técnicos elegíveis (>= 70,0 pts)"),
        ("D", "E", "VALOR TOTAL A SER PAGO", f"=J{total_row}" if n_coords > 0 else 0, "R$ #,##0.00", EMERALD_BG, GREEN_TEXT, "Soma consolidada das coordenações"),
        ("F", "G", "TÉCNICOS AVALIADOS", f"=D{total_row}" if n_coords > 0 else 0, "#,##0", ZEBRA_ROW, NAVY_HEADER, "Total avaliado no recorte"),
        ("H", "J", "TAXA GERAL DE ELEGIBILIDADE", "=IFERROR(B7/F7,0)", "0.0%", ZEBRA_ROW, BLUE_ACCENT, "Proporção de ganhadores sobre avaliados"),
    ]
    for c_ini, c_fim, title, formula, num_fmt, bg_hex, fg_hex, subtitle in cards:
        ws.merge_cells(f"{c_ini}6:{c_fim}6")
        ws.merge_cells(f"{c_ini}7:{c_fim}7")
        ws.merge_cells(f"{c_ini}8:{c_fim}8")

        c6 = ws[f"{c_ini}6"]
        c6.value = title
        c6.font = Font(name="Calibri", size=9, bold=True, color=MUTED_TEXT)
        c6.fill = PatternFill("solid", fgColor=bg_hex)
        c6.alignment = Alignment(horizontal="center", vertical="center")

        c7 = ws[f"{c_ini}7"]
        c7.value = formula
        c7.number_format = num_fmt
        c7.font = Font(name="Calibri", size=20, bold=True, color=fg_hex)
        c7.fill = PatternFill("solid", fgColor=bg_hex)
        c7.alignment = Alignment(horizontal="center", vertical="center")

        c8 = ws[f"{c_ini}8"]
        c8.value = subtitle
        c8.font = Font(name="Calibri", size=8.5, italic=True, color=MUTED_TEXT)
        c8.fill = PatternFill("solid", fgColor=bg_hex)
        c8.alignment = Alignment(horizontal="center", vertical="center")

        ci = column_index_from_string(c_ini)
        cf = column_index_from_string(c_fim)
        for col_i in range(ci, cf + 1):
            ws.cell(6, col_i).border = Border(
                top=thin_side,
                left=thin_side if col_i == ci else None,
                right=thin_side if col_i == cf else None,
            )
            ws.cell(7, col_i).border = Border(
                left=thin_side if col_i == ci else None,
                right=thin_side if col_i == cf else None,
            )
            ws.cell(8, col_i).border = Border(
                bottom=thin_side,
                left=thin_side if col_i == ci else None,
                right=thin_side if col_i == cf else None,
            )

    # Seção 1: Consolidado por Coordenador
    ws.row_dimensions[10].height = 24
    ws.merge_cells("B10:J10")
    ws["B10"] = "CONSOLIDADO POR COORDENADOR (CLIQUE NO NOME PARA ABRIR A ABA)"
    ws["B10"].font = Font(name="Calibri", size=11, bold=True, color=NAVY_HEADER)
    ws["B10"].alignment = Alignment(horizontal="left", vertical="center")

    headers_coord = [
        "Coordenador (Aba)", "Supervisor Responsável", "Avaliados", "Ganhadores",
        "% Elegíveis", "1º Prêmio (R$ 300)", "2º Prêmio (R$ 200)", "3º Prêmio (R$ 100)", "Valor Total a Pagar",
    ]
    ws.row_dimensions[11].height = 26
    for idx, h in enumerate(headers_coord, start=2):
        cell = ws.cell(11, idx, value=h)
        cell.font = Font(name="Calibri", size=10, bold=True, color=WHITE)
        cell.fill = PatternFill("solid", fgColor=NAVY_HEADER)
        cell.alignment = Alignment(horizontal="center" if idx >= 4 else "left", vertical="center", wrap_text=True, indent=1 if idx < 4 else 0)
        cell.border = header_border

    if n_coords > 0:
        for i, (aba_nome, supervisor_nome, last_r) in enumerate(coord_tabs_meta):
            r = first_coord_row + i
            ws.row_dimensions[r].height = 22
            row_bg = WHITE if i % 2 == 0 else ZEBRA_ALT
            fill = PatternFill("solid", fgColor=row_bg)

            c_coord = ws.cell(r, 2, value=aba_nome)
            c_coord.hyperlink = f"#'{aba_nome}'!A1"
            c_coord.font = Font(name="Calibri", size=10, bold=True, color=BLUE_ACCENT, underline="single")
            c_coord.alignment = Alignment(horizontal="left", vertical="center", indent=1)

            c_sup = ws.cell(r, 3, value=supervisor_nome)
            c_sup.font = Font(name="Calibri", size=9.5, color=DARK_TEXT)
            c_sup.alignment = Alignment(horizontal="left", vertical="center", indent=1)

            c_av = ws.cell(r, 4, value=f"=COUNTA('{aba_nome}'!A7:A{last_r})")
            c_av.number_format = "#,##0"
            c_av.alignment = Alignment(horizontal="center", vertical="center")

            c_gan = ws.cell(r, 5, value=f'=COUNTIFS(\'{aba_nome}\'!S7:S{last_r},"ELEGÍVEL",\'{aba_nome}\'!T7:T{last_r},">0")')
            c_gan.number_format = "#,##0"
            c_gan.font = Font(name="Calibri", size=10, bold=True, color=GREEN_TEXT)
            c_gan.alignment = Alignment(horizontal="center", vertical="center")

            c_pct = ws.cell(r, 6, value=f"=IFERROR(E{r}/D{r},0)")
            c_pct.number_format = "0.0%"
            c_pct.alignment = Alignment(horizontal="center", vertical="center")

            c_p1 = ws.cell(r, 7, value=f'=COUNTIFS(\'{aba_nome}\'!S7:S{last_r},"ELEGÍVEL",\'{aba_nome}\'!T7:T{last_r},">0",\'{aba_nome}\'!U7:U{last_r},"1º Prêmio (R$ 300)")')
            c_p2 = ws.cell(r, 8, value=f'=COUNTIFS(\'{aba_nome}\'!S7:S{last_r},"ELEGÍVEL",\'{aba_nome}\'!T7:T{last_r},">0",\'{aba_nome}\'!U7:U{last_r},"2º Prêmio (R$ 200)")')
            c_p3 = ws.cell(r, 9, value=f'=COUNTIFS(\'{aba_nome}\'!S7:S{last_r},"ELEGÍVEL",\'{aba_nome}\'!T7:T{last_r},">0",\'{aba_nome}\'!U7:U{last_r},"3º Prêmio (R$ 100)")')
            for cp in (c_p1, c_p2, c_p3):
                cp.number_format = "#,##0"
                cp.alignment = Alignment(horizontal="center", vertical="center")

            c_val = ws.cell(r, 10, value=f"=SUM('{aba_nome}'!T7:T{last_r})")
            c_val.number_format = "R$ #,##0.00"
            c_val.font = Font(name="Calibri", size=10, bold=True, color=DARK_TEXT)
            c_val.alignment = Alignment(horizontal="right", vertical="center")

            for col_i in range(2, 11):
                cell = ws.cell(r, col_i)
                cell.fill = fill
                cell.border = card_border
                if col_i not in (2, 5, 10):
                    cell.font = Font(name="Calibri", size=9.5, color=DARK_TEXT)
    else:
        ws.row_dimensions[first_coord_row].height = 22
        ws.merge_cells(f"B{first_coord_row}:J{first_coord_row}")
        ws[f"B{first_coord_row}"] = "Nenhum técnico encontrado para os filtros aplicados."
        ws[f"B{first_coord_row}"].alignment = Alignment(horizontal="center", vertical="center")
        for col_i in range(2, 11):
            ws.cell(first_coord_row, col_i).border = card_border

    # Linha TOTAL GERAL
    ws.row_dimensions[total_row].height = 25
    tot_fill = PatternFill("solid", fgColor=NAVY_SUBHEADER)
    ws.cell(total_row, 2, value="TOTAL GERAL").alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.cell(total_row, 3, value=f"Recorte ({n_coords} coordenações)").alignment = Alignment(horizontal="left", vertical="center", indent=1)
    if n_coords > 0:
        ws.cell(total_row, 4, value=f"=SUM(D{first_coord_row}:D{last_coord_row})").number_format = "#,##0"
        ws.cell(total_row, 5, value=f"=SUM(E{first_coord_row}:E{last_coord_row})").number_format = "#,##0"
        ws.cell(total_row, 6, value=f"=IFERROR(E{total_row}/D{total_row},0)").number_format = "0.0%"
        ws.cell(total_row, 7, value=f"=SUM(G{first_coord_row}:G{last_coord_row})").number_format = "#,##0"
        ws.cell(total_row, 8, value=f"=SUM(H{first_coord_row}:H{last_coord_row})").number_format = "#,##0"
        ws.cell(total_row, 9, value=f"=SUM(I{first_coord_row}:I{last_coord_row})").number_format = "#,##0"
        ws.cell(total_row, 10, value=f"=SUM(J{first_coord_row}:J{last_coord_row})").number_format = "R$ #,##0.00"
    else:
        for c_i in (4, 5, 7, 8, 9):
            ws.cell(total_row, c_i, value=0).number_format = "#,##0"
        ws.cell(total_row, 6, value=0).number_format = "0.0%"
        ws.cell(total_row, 10, value=0).number_format = "R$ #,##0.00"

    for col_i in range(2, 11):
        cell = ws.cell(total_row, col_i)
        cell.fill = tot_fill
        cell.border = total_border
        cell.font = Font(name="Calibri", size=10, bold=True, color=WHITE)
        if 4 <= col_i <= 9:
            cell.alignment = Alignment(horizontal="center", vertical="center")
        elif col_i == 10:
            cell.alignment = Alignment(horizontal="right", vertical="center")

    # Seção 2: Resumo por Faixa de Premiação
    r_gap = total_row + 1
    r_sec2_title = total_row + 2
    r_sec2_hdr = total_row + 3
    r_f1 = total_row + 4
    r_f2 = total_row + 5
    r_f3 = total_row + 6
    r_ftot = total_row + 7

    ws.row_dimensions[r_gap].height = 14
    ws.row_dimensions[r_sec2_title].height = 24
    ws.merge_cells(f"B{r_sec2_title}:J{r_sec2_title}")
    ws[f"B{r_sec2_title}"] = "RESUMO POR FAIXA DE PREMIAÇÃO (CONFERÊNCIA FINANCEIRA)"
    ws[f"B{r_sec2_title}"].font = Font(name="Calibri", size=11, bold=True, color=NAVY_HEADER)
    ws[f"B{r_sec2_title}"].alignment = Alignment(horizontal="left", vertical="center")

    ws.row_dimensions[r_sec2_hdr].height = 24
    ws.merge_cells(f"B{r_sec2_hdr}:C{r_sec2_hdr}")
    ws[f"B{r_sec2_hdr}"] = "Faixa de Premiação"
    ws[f"D{r_sec2_hdr}"] = "Critério"
    ws[f"E{r_sec2_hdr}"] = "Prêmio Unitário"
    ws[f"F{r_sec2_hdr}"] = "Ganhadores"
    ws[f"G{r_sec2_hdr}"] = "% Ganhadores"
    ws.merge_cells(f"H{r_sec2_hdr}:J{r_sec2_hdr}")
    ws[f"H{r_sec2_hdr}"] = "Valor Total da Faixa"

    for col_i in range(2, 11):
        cell = ws.cell(r_sec2_hdr, col_i)
        cell.font = Font(name="Calibri", size=10, bold=True, color=WHITE)
        cell.fill = PatternFill("solid", fgColor=NAVY_HEADER)
        cell.border = header_border
        cell.alignment = Alignment(horizontal="center" if col_i >= 4 else "left", vertical="center", indent=1 if col_i == 2 else 0)

    faixas = [
        ("1º Prêmio (Ouro)", ">= 90,0 pts", 300, f"=G{total_row}", r_f1, "1º Prêmio (R$ 300)"),
        ("2º Prêmio (Prata)", "80,0 a 89,9 pts", 200, f"=H{total_row}", r_f2, "2º Prêmio (R$ 200)"),
        ("3º Prêmio (Bronze)", "70,0 a 79,9 pts", 100, f"=I{total_row}", r_f3, "3º Prêmio (R$ 100)"),
    ]
    for label, crit, unit_val, qtd_formula, r, faixa_key in faixas:
        ws.row_dimensions[r].height = 22
        bg = WHITE if (r - r_f1) % 2 == 0 else ZEBRA_ALT
        fill = PatternFill("solid", fgColor=bg)

        ws.merge_cells(f"B{r}:C{r}")
        ws.merge_cells(f"H{r}:J{r}")

        ws[f"B{r}"] = label
        ws[f"B{r}"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
        ws[f"D{r}"] = crit
        ws[f"D{r}"].alignment = Alignment(horizontal="center", vertical="center")
        ws[f"E{r}"] = unit_val
        ws[f"E{r}"].number_format = "R$ #,##0.00"
        ws[f"E{r}"].alignment = Alignment(horizontal="right", vertical="center")
        ws[f"F{r}"] = qtd_formula if n_coords > 0 else 0
        ws[f"F{r}"].number_format = "#,##0"
        ws[f"F{r}"].alignment = Alignment(horizontal="center", vertical="center")
        ws[f"G{r}"] = f"=IFERROR(F{r}/$F${r_ftot},0)"
        ws[f"G{r}"].number_format = "0.0%"
        ws[f"G{r}"].alignment = Alignment(horizontal="center", vertical="center")
        ws[f"H{r}"] = (
            f'=SUMIFS(\'Ranking Completo\'!T7:T{ranking_last_row},\'Ranking Completo\'!S7:S{ranking_last_row},"ELEGÍVEL",\'Ranking Completo\'!U7:U{ranking_last_row},"{faixa_key}")'
            if n_coords > 0 and ranking_last_row >= 7
            else 0
        )
        ws[f"H{r}"].number_format = "R$ #,##0.00"
        ws[f"H{r}"].alignment = Alignment(horizontal="right", vertical="center")

        for col_i in range(2, 11):
            c = ws.cell(r, col_i)
            c.fill = fill
            c.border = card_border
            c.font = Font(name="Calibri", size=10, bold=(col_i in (2, 8)), color=DARK_TEXT)

    ws.row_dimensions[r_ftot].height = 25
    ws.merge_cells(f"B{r_ftot}:C{r_ftot}")
    ws.merge_cells(f"H{r_ftot}:J{r_ftot}")
    ws[f"B{r_ftot}"] = "TOTAL A PAGAR"
    ws[f"B{r_ftot}"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws[f"D{r_ftot}"] = "Elegíveis (>= 70 pts)"
    ws[f"D{r_ftot}"].alignment = Alignment(horizontal="center", vertical="center")
    ws[f"E{r_ftot}"] = "-"
    ws[f"E{r_ftot}"].alignment = Alignment(horizontal="center", vertical="center")
    ws[f"F{r_ftot}"] = f"=SUM(F{r_f1}:F{r_f3})"
    ws[f"F{r_ftot}"].number_format = "#,##0"
    ws[f"F{r_ftot}"].alignment = Alignment(horizontal="center", vertical="center")
    ws[f"G{r_ftot}"] = f"=SUM(G{r_f1}:G{r_f3})"
    ws[f"G{r_ftot}"].number_format = "0.0%"
    ws[f"G{r_ftot}"].alignment = Alignment(horizontal="center", vertical="center")
    ws[f"H{r_ftot}"] = f"=SUM(H{r_f1}:H{r_f3})"
    ws[f"H{r_ftot}"].number_format = "R$ #,##0.00"
    ws[f"H{r_ftot}"].alignment = Alignment(horizontal="right", vertical="center")

    for col_i in range(2, 11):
        c = ws.cell(r_ftot, col_i)
        c.fill = tot_fill
        c.border = total_border
        c.font = Font(name="Calibri", size=10, bold=True, color=WHITE)

    r_note = r_ftot + 2
    ws.row_dimensions[r_ftot + 1].height = 12
    ws.row_dimensions[r_note].height = 20
    ws.merge_cells(f"B{r_note}:J{r_note}")
    abas_coord_str = ", ".join(m[0] for m in coord_tabs_meta)
    ws[f"B{r_note}"] = (
        f"Estrutura da Pasta de Trabalho:  Resumo (Capa)  •  Elegíveis & Premiação  •  Ranking Completo"
        + (f"  •  Abas Individuais ({abas_coord_str})." if abas_coord_str else ".")
    )
    ws[f"B{r_note}"].font = Font(name="Calibri", size=9, italic=True, color=MUTED_TEXT)
    ws[f"B{r_note}"].alignment = Alignment(horizontal="left", vertical="center")


def gerar_workbook_ranking_xlsx(
    recorte: List[Dict[str, Any]],
    elegiveis_recorte: List[Dict[str, Any]],
    periodo_label: str,
    data_emissao_str: str,
    label_gestao: str,
    label_regiao: str,
    label_base: str,
    label_elegibilidade: str,
) -> io.BytesIO:
    """Gera o Workbook oficial completo: Capa 'Resumo', consolidados gerais e abas individuais por coordenador."""
    import openpyxl

    wb = openpyxl.Workbook()

    # Aba 0 reservada para Capa 'Resumo'
    ws_resumo = wb.active
    ws_resumo.title = "Resumo"

    # Aba 1: Elegíveis & Premiação
    ws_elegiveis = wb.create_sheet(title="Elegíveis & Premiação")
    _preencher_aba_dados(
        ws_elegiveis,
        elegiveis_recorte,
        is_aba_elegiveis=True,
        periodo_label=periodo_label,
        data_emissao_str=data_emissao_str,
        label_gestao=label_gestao,
        label_regiao=label_regiao,
        label_base=label_base,
        label_elegibilidade=label_elegibilidade,
    )

    # Aba 2: Ranking Completo
    ws_ranking = wb.create_sheet(title="Ranking Completo")
    ranking_last_row = _preencher_aba_dados(
        ws_ranking,
        recorte,
        is_aba_elegiveis=False,
        periodo_label=periodo_label,
        data_emissao_str=data_emissao_str,
        label_gestao=label_gestao,
        label_regiao=label_regiao,
        label_base=label_base,
        label_elegibilidade=label_elegibilidade,
    )

    # Abas individuais por Coordenador / Supervisor presente no recorte
    grupos_supervisor: Dict[str, Dict[str, Any]] = {}
    for item in recorte:
        sup_nome = (item.get("supervisor") or "Supervisão Geral").strip()
        chave = sup_nome.upper()
        if chave not in grupos_supervisor:
            grupos_supervisor[chave] = {"supervisor": sup_nome, "itens": []}
        grupos_supervisor[chave]["itens"].append(item)

    nomes_usados_lower: Set[str] = {s.lower() for s in ("Resumo", "Elegíveis & Premiação", "Ranking Completo")}
    pares_ordenados: List[Tuple[str, str, List[Dict[str, Any]]]] = []
    for _, grp in sorted(grupos_supervisor.items(), key=lambda kv: kv[1]["supervisor"].upper()):
        aba_nome = sanitizar_nome_aba_coordenador(grp["supervisor"], nomes_usados_lower)
        pares_ordenados.append((aba_nome, grp["supervisor"], grp["itens"]))

    pares_ordenados.sort(key=lambda t: t[0].upper())

    coord_tabs_meta: List[Tuple[str, str, int]] = []
    for aba_nome, sup_nome, itens_coord in pares_ordenados:
        ws_coord = wb.create_sheet(title=aba_nome)
        last_r = _preencher_aba_dados(
            ws_coord,
            itens_coord,
            is_aba_elegiveis=False,
            periodo_label=periodo_label,
            data_emissao_str=data_emissao_str,
            label_gestao=sup_nome,
            label_regiao=label_regiao,
            label_base=label_base,
            label_elegibilidade=label_elegibilidade,
        )
        coord_tabs_meta.append((aba_nome, sup_nome, last_r))

    _construir_aba_resumo(
        ws_resumo,
        coord_tabs_meta=coord_tabs_meta,
        ranking_last_row=ranking_last_row,
        periodo_label=periodo_label,
        data_emissao_str=data_emissao_str,
        label_gestao=label_gestao,
        label_regiao=label_regiao,
        label_base=label_base,
        label_elegibilidade=label_elegibilidade,
    )

    wb.active = 0
    stream = io.BytesIO()
    wb.save(stream)
    stream.seek(0)
    return stream
