"""
Gerador de PDF de alta fidelidade para o Doctor Briefing 2.0 utilizando ReportLab.
"""

from __future__ import annotations

import html
import io
from datetime import timedelta

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from longevidade.db.repository import LongevityRepository
from longevidade.reports.doctor_briefing import briefing_goals, briefing_identity, briefing_metrics, briefing_lab_row
from longevidade.reports.briefing_context import briefing_context, profile_local_today
from longevidade.reports.lab_selection import get_clinical_lab_snapshot

# Equivalentes tipográficos para a codificação WinAnsi da Helvetica.
_SYMBOLS = str.maketrans({"₂": "2", "₁": "1", "−": "-", "μ": "µ", "≤": "<=", "≥": ">="})


def _safe(text):
    normalized = str(text).translate(_SYMBOLS)
    # Preserve caracteres fora de WinAnsi de forma identificável em vez de um quadrado.
    printable = "".join(c if c.encode("cp1252", errors="ignore") else f"[U+{ord(c):04X}]" for c in normalized)
    return html.escape(printable)


def generate_doctor_briefing_pdf(
    repo: LongevityRepository,
    patient_name: str | None = None,
    patient_age: float | None = None,
    *, questions: list[str] | None = None, selected_lab_ids: list[int] | None = None,
    selected_event_ids: list[str] | None = None,
    page_size: tuple[float, float] = letter,
) -> bytes:
    """Gera o PDF binário do relatório médico Doctor Briefing."""
    user_prof = repo.get_user_profile() or {}
    name, age_str = briefing_identity(user_prof, patient_name, patient_age)

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=page_size,
        rightMargin=36,
        leftMargin=36,
        topMargin=48,
        bottomMargin=48,
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "DocTitle",
        parent=styles["Heading1"],
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#0F172A"),
        fontName="Helvetica-Bold",
    )

    h2_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontSize=13,
        leading=16,
        textColor=colors.HexColor("#1E293B"),
        fontName="Helvetica-Bold",
        spaceBefore=10,
        spaceAfter=6,
    )

    body_style = ParagraphStyle(
        "DocBody",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#334155"),
        fontName="Helvetica",
    )

    elements = []

    today = profile_local_today(user_prof)

    # Cabeçalho
    elements.append(Paragraph("Resumo clínico de longevidade", title_style))
    elements.append(Spacer(1, 4))
    today_str = today.strftime("%d/%m/%Y")
    safe_name = _safe(name)
    safe_age_str = html.escape(str(age_str))
    elements.append(Paragraph(f"<b>Data de Emissão:</b> {today_str} | <b>Paciente:</b> {safe_name} ({safe_age_str})", body_style))
    elements.append(Spacer(1, 10))

    # Métricas Fisiológicas
    daily_90 = repo.get_daily_metrics_between((today - timedelta(days=89)).isoformat(), today.isoformat())
    first_30 = (today - timedelta(days=29)).isoformat()
    daily_30 = [row for row in daily_90 if row["date_ref"] >= first_30]
    def report_table(headers, rows, proportions):
        width = page_size[0] - 84
        header = [Paragraph(f"<b>{_safe(label)}</b>", body_style) for label in headers]
        cells = [[Paragraph(_safe(value), body_style) for value in row] for row in rows]
        table = Table([header, *cells], colWidths=[width * p for p in proportions],
                      repeatRows=1, splitInRow=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DCEBE8")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F4F8F7")]),
            ("LINEBELOW", (0, 0), (-1, 0), 1, colors.HexColor("#006B5B")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        return table

    elements.append(Paragraph("1. Resumo fisiológico · últimos 30 dias", h2_style))
    elements.append(report_table(["Métrica", "Resultado"], briefing_metrics(daily_30), [.68, .32]))
    elements.append(Spacer(1, 12))
    elements.append(Paragraph("2. Marcadores laboratoriais e referências registradas", h2_style))
    clinical_snapshot = get_clinical_lab_snapshot(repo, selected_lab_ids)
    if clinical_snapshot.latest_labs:
        elements.append(report_table(
            ["Marcador, coleta e origem", "Resultado", "Referência a confirmar",
             "Meta histórica não validada", "Status"],
            [briefing_lab_row(lab) for lab in clinical_snapshot.latest_labs.values()],
            [.29, .15, .17, .17, .22],
        ))
    else:
        elements.append(Paragraph("Sem dados laboratoriais registrados.", body_style))

    excluded_count = clinical_snapshot.excluded_lab_results + clinical_snapshot.excluded_phenoage_records
    if excluded_count:
        elements.append(Spacer(1, 6))
        elements.append(
            Paragraph(
                f"Nota de segurança: {excluded_count} registro(s) sem provenance clínica verificável foram excluídos deste briefing.",
                body_style,
            )
        )

    goals = briefing_goals(user_prof)
    if goals:
        elements.append(Paragraph("3. Objetivos registrados no perfil", h2_style))
        for goal in goals:
            elements.append(Paragraph(_safe(goal), body_style))

    for title, items in briefing_context(
        repo, daily_90, clinical_snapshot, today, questions, selected_event_ids,
        timezone_name=user_prof.get("timezone"),
    ):
        elements.append(Paragraph(html.escape(title), h2_style))
        elements.extend(Paragraph(_safe(item), body_style) for item in items)

    def page_frame(canvas, document):
        width, height = document.pagesize
        canvas.saveState()
        canvas.setFillColor(colors.HexColor("#112E32"))
        canvas.setFont("Helvetica-Bold", 9)
        canvas.drawString(42, height - 32, "LONGEVIDADE HUB   /   Resumo para consulta")
        canvas.drawRightString(width - 42, height - 32, f"Emissão {today_str}   ·   Página {document.page}")
        canvas.setFont("Helvetica", 9)
        canvas.drawString(42, 30, "Dados descritivos. Confira as referências no laudo original. Não substitui avaliação clínica.")
        canvas.restoreState()

    doc.build(elements, onFirstPage=page_frame, onLaterPages=page_frame)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
