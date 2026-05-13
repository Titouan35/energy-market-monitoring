"""Excel export module — generates the full multi-tab report."""

from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import List

import openpyxl
from openpyxl.styles import (
    Alignment,
    Border,
    Font,
    PatternFill,
    Side,
)
from openpyxl.utils import get_column_letter

from energy_watch.models import Signal, SIGNAL_TYPES


# ── Palette de couleurs ───────────────────────────────────────────────────────
C_HEADER_BG = "1F3864"   # bleu marine foncé
C_HEADER_FG = "FFFFFF"   # blanc
C_SECTION_BG = "2E75B6"  # bleu moyen
C_ALT_ROW    = "EBF3FB"  # bleu très clair
C_GREEN      = "E2EFDA"  # vert clair (bon score)
C_ORANGE     = "FCE4D6"  # orange clair (moyen)
C_RED        = "FFE0E0"  # rouge clair (mauvais)
C_YELLOW     = "FFF2CC"  # jaune clair
C_GREY_BG    = "F2F2F2"  # gris clair pour synthèse


def _make_fill(hex_color: str) -> PatternFill:
    return PatternFill("solid", fgColor=hex_color)


def _header_font(bold: bool = True, size: int = 11) -> Font:
    return Font(name="Calibri", bold=bold, size=size, color=C_HEADER_FG)


def _body_font(bold: bool = False, size: int = 10) -> Font:
    return Font(name="Calibri", bold=bold, size=size)


def _thin_border() -> Border:
    thin = Side(style="thin", color="BFBFBF")
    return Border(left=thin, right=thin, top=thin, bottom=thin)


def _score_fill(score: float) -> PatternFill:
    if score >= 7.5:
        return _make_fill(C_GREEN)
    elif score >= 5.0:
        return _make_fill(C_YELLOW)
    elif score >= 3.0:
        return _make_fill(C_ORANGE)
    return _make_fill(C_RED)


def _action_fill(action: str) -> PatternFill:
    mapping = {
        "candidater": C_GREEN,
        "contacter": "D5F5E3",
        "creuser": C_YELLOW,
        "surveiller": C_ALT_ROW,
        "ignorer": C_RED,
    }
    return _make_fill(mapping.get(action, C_GREY_BG))


def _set_col_widths(ws, widths: dict):
    for col_letter, width in widths.items():
        ws.column_dimensions[col_letter].width = width


def _write_header_row(ws, headers: List[str], row: int = 1):
    for col, text in enumerate(headers, start=1):
        cell = ws.cell(row=row, column=col, value=text)
        cell.fill = _make_fill(C_HEADER_BG)
        cell.font = _header_font()
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = _thin_border()


def _signal_type_label(sig_type: str) -> str:
    return SIGNAL_TYPES.get(sig_type, sig_type)


# ── Onglet 1 — Synthèse ──────────────────────────────────────────────────────

def _build_synthese(ws, signals: List[Signal], config: dict):
    ws.title = "Synthèse"
    ws.sheet_view.showGridLines = False

    top_n = config.get("export", {}).get("top_n_opportunities", 10)

    def section_title(row, text):
        cell = ws.cell(row=row, column=1, value=text)
        cell.fill = _make_fill(C_SECTION_BG)
        cell.font = Font(name="Calibri", bold=True, size=12, color="FFFFFF")
        cell.alignment = Alignment(horizontal="left", vertical="center")
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=6)
        ws.row_dimensions[row].height = 22

    row = 1
    # Title
    title_cell = ws.cell(row=row, column=1, value="⚡ ENERGY MARKET WATCH — SYNTHÈSE")
    title_cell.font = Font(name="Calibri", bold=True, size=16, color=C_HEADER_BG)
    title_cell.alignment = Alignment(horizontal="left", vertical="center")
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=6)
    ws.row_dimensions[row].height = 30

    row += 1
    date_cell = ws.cell(row=row, column=1, value=f"Généré le {datetime.now().strftime('%d/%m/%Y à %H:%M')}")
    date_cell.font = _body_font(size=9)
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=6)

    row += 2
    section_title(row, "📊 STATISTIQUES GLOBALES")
    row += 1
    stats = [
        ("Total signaux collectés", len(signals)),
        ("Signaux avec score ≥ 7", sum(1 for s in signals if s.score_global >= 7)),
        ("Offres d'emploi", sum(1 for s in signals if s.signal_type == "job_offer")),
        ("Signaux marché", sum(1 for s in signals if s.signal_type not in ("job_offer", "recruitment_post"))),
        ("Entreprises distinctes", len(set(s.company for s in signals if s.company))),
    ]
    for label, value in stats:
        ws.cell(row=row, column=1, value=label).font = _body_font(bold=True)
        ws.cell(row=row, column=2, value=value).font = _body_font()
        row += 1

    # Top secteurs
    row += 1
    section_title(row, "🏭 RÉPARTITION PAR SECTEUR")
    row += 1
    _write_header_row(ws, ["Secteur", "Nb signaux", "Score moyen", "% du total"], row)
    row += 1
    sector_groups = defaultdict(list)
    for s in signals:
        sector_groups[s.sector or "Non classifié"].append(s)
    for sector, group in sorted(sector_groups.items(), key=lambda x: -len(x[1])):
        avg_score = round(sum(s.score_global for s in group) / len(group), 1) if group else 0
        pct = round(len(group) / len(signals) * 100, 1) if signals else 0
        ws.cell(row=row, column=1, value=sector).font = _body_font()
        ws.cell(row=row, column=2, value=len(group)).font = _body_font()
        ws.cell(row=row, column=3, value=avg_score).font = _body_font()
        ws.cell(row=row, column=4, value=f"{pct}%").font = _body_font()
        if row % 2 == 0:
            for col in range(1, 5):
                ws.cell(row=row, column=col).fill = _make_fill(C_ALT_ROW)
        row += 1

    # Top localisations
    row += 1
    section_title(row, "📍 RÉPARTITION PAR LOCALISATION")
    row += 1
    _write_header_row(ws, ["Localisation", "Nb signaux"], row)
    row += 1
    loc_counts = Counter(s.location or "Non précisé" for s in signals)
    for loc, count in loc_counts.most_common(10):
        ws.cell(row=row, column=1, value=loc).font = _body_font()
        ws.cell(row=row, column=2, value=count).font = _body_font()
        row += 1

    # Top opportunités carrière
    row += 1
    section_title(row, f"🎯 TOP {top_n} OPPORTUNITÉS CARRIÈRE")
    row += 1
    _write_header_row(ws, ["Entreprise", "Titre / Signal", "Secteur", "Localisation", "Score carrière", "Action"], row)
    row += 1
    top_career = sorted(signals, key=lambda s: s.score_career, reverse=True)[:top_n]
    for sig in top_career:
        ws.cell(row=row, column=1, value=sig.company or "").font = _body_font(bold=True)
        ws.cell(row=row, column=2, value=sig.title).font = _body_font()
        ws.cell(row=row, column=3, value=sig.sector or "").font = _body_font()
        ws.cell(row=row, column=4, value=sig.location or "").font = _body_font()
        score_cell = ws.cell(row=row, column=5, value=sig.score_career)
        score_cell.fill = _score_fill(sig.score_career)
        score_cell.font = _body_font(bold=True)
        action_cell = ws.cell(row=row, column=6, value=sig.recommended_action)
        action_cell.fill = _action_fill(sig.recommended_action)
        action_cell.font = _body_font()
        row += 1

    # Top signaux marché
    row += 1
    section_title(row, f"📈 TOP {top_n} SIGNAUX MARCHÉ")
    row += 1
    _write_header_row(ws, ["Entreprise", "Signal", "Secteur", "Type", "Score marché", "Source"], row)
    row += 1
    top_market = sorted(signals, key=lambda s: s.score_market, reverse=True)[:top_n]
    for sig in top_market:
        ws.cell(row=row, column=1, value=sig.company or "").font = _body_font(bold=True)
        ws.cell(row=row, column=2, value=sig.title).font = _body_font()
        ws.cell(row=row, column=3, value=sig.sector or "").font = _body_font()
        ws.cell(row=row, column=4, value=_signal_type_label(sig.signal_type)).font = _body_font()
        score_cell = ws.cell(row=row, column=5, value=sig.score_market)
        score_cell.fill = _score_fill(sig.score_market)
        score_cell.font = _body_font(bold=True)
        ws.cell(row=row, column=6, value=sig.source).font = _body_font()
        row += 1

    _set_col_widths(ws, {"A": 28, "B": 50, "C": 16, "D": 22, "E": 14, "F": 20})


# ── Onglet 2 — Signaux détaillés ─────────────────────────────────────────────

DETAIL_HEADERS = [
    "Date collecte", "Date publication", "Entreprise", "Titre / Signal",
    "Type de signal", "Secteur", "Localisation", "Source", "URL",
    "Résumé", "Mots-clés", "Séniorité",
    "Score carrière", "Score recrutement", "Score marché", "Score global",
    "Commentaire IA", "Action recommandée",
]

DETAIL_WIDTHS = {
    "A": 14, "B": 14, "C": 22, "D": 45, "E": 22, "F": 14,
    "G": 22, "H": 22, "I": 40, "J": 55, "K": 35, "L": 12,
    "M": 13, "N": 14, "O": 13, "P": 12, "Q": 55, "R": 16,
}


def _build_detail(ws, signals: List[Signal]):
    ws.title = "Signaux détaillés"
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "A2"

    _write_header_row(ws, DETAIL_HEADERS, row=1)
    ws.row_dimensions[1].height = 30

    for i, sig in enumerate(signals, start=2):
        row_fill = _make_fill(C_ALT_ROW) if i % 2 == 0 else None
        values = [
            sig.collection_date[:10] if sig.collection_date else "",
            sig.publication_date[:10] if sig.publication_date else "",
            sig.company or "",
            sig.title,
            _signal_type_label(sig.signal_type),
            sig.sector or "",
            sig.location or "",
            sig.source,
            sig.url,
            sig.summary,
            sig.keywords_detected,
            sig.seniority or "",
            sig.score_career,
            sig.score_recruitment,
            sig.score_market,
            sig.score_global,
            sig.ai_comment,
            sig.recommended_action,
        ]
        for col, value in enumerate(values, start=1):
            cell = ws.cell(row=i, column=col, value=value)
            cell.font = _body_font()
            cell.alignment = Alignment(vertical="top", wrap_text=(col in (4, 10, 11, 17)))
            cell.border = _thin_border()
            if row_fill:
                cell.fill = row_fill

        # Score global color
        score_cell = ws.cell(row=i, column=16)
        score_cell.fill = _score_fill(sig.score_global)
        score_cell.font = _body_font(bold=True)

        # Action color
        action_cell = ws.cell(row=i, column=18)
        action_cell.fill = _action_fill(sig.recommended_action)

        ws.row_dimensions[i].height = 50 if len(sig.summary) > 100 else 30

    _set_col_widths(ws, DETAIL_WIDTHS)


# ── Onglet 3 — Entreprises à surveiller ──────────────────────────────────────

def _build_companies(ws, signals: List[Signal], config: dict):
    ws.title = "Entreprises à surveiller"
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "A2"

    top_n = config.get("export", {}).get("top_n_companies", 15)
    headers = ["Entreprise", "Nb signaux", "Secteurs", "Score moyen", "Score max", "Types de signaux", "Pourquoi surveiller"]
    _write_header_row(ws, headers)
    ws.row_dimensions[1].height = 30

    company_groups = defaultdict(list)
    for sig in signals:
        if sig.company:
            company_groups[sig.company].append(sig)

    sorted_companies = sorted(company_groups.items(), key=lambda x: -max(s.score_global for s in x[1]))

    for i, (company, group) in enumerate(sorted_companies[:top_n], start=2):
        avg_score = round(sum(s.score_global for s in group) / len(group), 1)
        max_score = max(s.score_global for s in group)
        sectors = ", ".join(sorted(set(s.sector for s in group if s.sector)))
        sig_types = ", ".join(sorted(set(_signal_type_label(s.signal_type) for s in group)))

        # Build "why monitor" comment
        why_parts = []
        if any(s.signal_type == "funding" for s in group):
            why_parts.append("Levée de fonds détectée.")
        if any(s.signal_type in ("activity_launch", "office_opening") for s in group):
            why_parts.append("Expansion ou lancement détecté.")
        if len(group) >= 3:
            why_parts.append(f"{len(group)} signaux collectés — activité intense.")
        if any(s.score_career >= 7 for s in group):
            why_parts.append("Opportunité carrière à fort potentiel.")
        if not why_parts:
            why_parts.append("Présence significative dans les secteurs surveillés.")

        row_fill = _make_fill(C_ALT_ROW) if i % 2 == 0 else None
        row_vals = [company, len(group), sectors, avg_score, max_score, sig_types, " ".join(why_parts)]
        for col, val in enumerate(row_vals, start=1):
            cell = ws.cell(row=i, column=col, value=val)
            cell.font = _body_font(bold=(col == 1))
            cell.alignment = Alignment(vertical="top", wrap_text=(col in (3, 6, 7)))
            cell.border = _thin_border()
            if row_fill:
                cell.fill = row_fill

        score_cell = ws.cell(row=i, column=4)
        score_cell.fill = _score_fill(avg_score)
        ws.row_dimensions[i].height = 35

    _set_col_widths(ws, {"A": 28, "B": 12, "C": 25, "D": 13, "E": 12, "F": 35, "G": 55})


# ── Onglet 4 — Opportunités carrière ─────────────────────────────────────────

def _build_career(ws, signals: List[Signal]):
    ws.title = "Opportunités carrière"
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "A2"

    headers = ["Entreprise", "Poste / Signal", "Secteur", "Localisation",
               "Séniorité", "Score carrière", "Score global", "Commentaire IA", "URL", "Action recommandée"]
    _write_header_row(ws, headers)
    ws.row_dimensions[1].height = 30

    career_signals = sorted(
        [s for s in signals if s.signal_type in ("job_offer", "recruitment_post", "mass_recruitment", "team_creation", "team_expansion")],
        key=lambda s: s.score_career,
        reverse=True,
    )

    for i, sig in enumerate(career_signals, start=2):
        row_fill = _make_fill(C_ALT_ROW) if i % 2 == 0 else None
        row_vals = [
            sig.company or "",
            sig.title,
            sig.sector or "",
            sig.location or "",
            sig.seniority or "",
            sig.score_career,
            sig.score_global,
            sig.ai_comment,
            sig.url,
            sig.recommended_action,
        ]
        for col, val in enumerate(row_vals, start=1):
            cell = ws.cell(row=i, column=col, value=val)
            cell.font = _body_font(bold=(col == 1))
            cell.alignment = Alignment(vertical="top", wrap_text=(col in (2, 8)))
            cell.border = _thin_border()
            if row_fill:
                cell.fill = row_fill

        ws.cell(row=i, column=6).fill = _score_fill(sig.score_career)
        ws.cell(row=i, column=7).fill = _score_fill(sig.score_global)
        ws.cell(row=i, column=10).fill = _action_fill(sig.recommended_action)
        ws.row_dimensions[i].height = 45

    _set_col_widths(ws, {"A": 25, "B": 45, "C": 15, "D": 22, "E": 12,
                         "F": 14, "G": 13, "H": 55, "I": 40, "J": 16})


# ── Onglet 5 — Signaux marché ─────────────────────────────────────────────────

def _build_market(ws, signals: List[Signal]):
    ws.title = "Signaux marché"
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "A2"

    headers = ["Date", "Entreprise", "Signal", "Type", "Secteur",
               "Localisation", "Score marché", "Score global", "Résumé", "Source", "URL"]
    _write_header_row(ws, headers)
    ws.row_dimensions[1].height = 30

    market_signals = sorted(
        [s for s in signals if s.signal_type not in ("job_offer",)],
        key=lambda s: s.score_market,
        reverse=True,
    )

    for i, sig in enumerate(market_signals, start=2):
        row_fill = _make_fill(C_ALT_ROW) if i % 2 == 0 else None
        row_vals = [
            sig.publication_date[:10] if sig.publication_date else "",
            sig.company or "",
            sig.title,
            _signal_type_label(sig.signal_type),
            sig.sector or "",
            sig.location or "",
            sig.score_market,
            sig.score_global,
            sig.summary,
            sig.source,
            sig.url,
        ]
        for col, val in enumerate(row_vals, start=1):
            cell = ws.cell(row=i, column=col, value=val)
            cell.font = _body_font(bold=(col == 2))
            cell.alignment = Alignment(vertical="top", wrap_text=(col in (3, 9)))
            cell.border = _thin_border()
            if row_fill:
                cell.fill = row_fill

        ws.cell(row=i, column=7).fill = _score_fill(sig.score_market)
        ws.cell(row=i, column=8).fill = _score_fill(sig.score_global)
        ws.row_dimensions[i].height = 45

    _set_col_widths(ws, {"A": 12, "B": 25, "C": 50, "D": 22, "E": 14,
                         "F": 22, "G": 13, "H": 13, "I": 55, "J": 22, "K": 40})


# ── Onglet 6 — Logs ──────────────────────────────────────────────────────────

def _build_logs(ws, logs: List[dict]):
    ws.title = "Logs"
    ws.sheet_view.showGridLines = False

    headers = ["Source", "Statut", "Nb résultats", "Erreurs / Notes"]
    _write_header_row(ws, headers)
    ws.row_dimensions[1].height = 25

    for i, log in enumerate(logs, start=2):
        status_colors = {"ok": C_GREEN, "partial": C_YELLOW, "error": C_RED, "skipped": C_GREY_BG}
        row_fill = _make_fill(status_colors.get(log.get("status", ""), C_GREY_BG))

        row_vals = [
            log.get("source", ""),
            log.get("status", ""),
            log.get("results_count", 0),
            log.get("error_message", ""),
        ]
        for col, val in enumerate(row_vals, start=1):
            cell = ws.cell(row=i, column=col, value=val)
            cell.font = _body_font()
            cell.alignment = Alignment(vertical="top", wrap_text=(col == 4))
            cell.border = _thin_border()
            if col == 2:
                cell.fill = row_fill

    _set_col_widths(ws, {"A": 30, "B": 12, "C": 14, "D": 70})


# ── Export principal ──────────────────────────────────────────────────────────

def export_excel(signals: List[Signal], logs: List[dict], config: dict, output_path: str = None) -> str:
    """Generate the full Excel report and return the output file path."""
    export_cfg = config.get("export", {})
    output_dir = Path(export_cfg.get("output_dir", "output"))
    output_dir.mkdir(parents=True, exist_ok=True)

    if output_path is None:
        prefix = export_cfg.get("filename_prefix", "energy_watch_report")
        date_str = datetime.now().strftime("%Y%m%d_%H%M")
        output_path = str(output_dir / f"{prefix}_{date_str}.xlsx")

    wb = openpyxl.Workbook()
    wb.remove(wb.active)  # remove default sheet

    # Build all tabs
    ws_synthese = wb.create_sheet("Synthèse")
    _build_synthese(ws_synthese, signals, config)

    ws_detail = wb.create_sheet("Signaux détaillés")
    _build_detail(ws_detail, signals)

    ws_companies = wb.create_sheet("Entreprises à surveiller")
    _build_companies(ws_companies, signals, config)

    ws_career = wb.create_sheet("Opportunités carrière")
    _build_career(ws_career, signals)

    ws_market = wb.create_sheet("Signaux marché")
    _build_market(ws_market, signals)

    ws_logs = wb.create_sheet("Logs")
    _build_logs(ws_logs, logs)

    wb.save(output_path)
    return output_path
