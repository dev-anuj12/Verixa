from __future__ import annotations

import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.schemas import AnalysisDetailOut

NAVY = colors.HexColor("#0F172A")
SLATE = colors.HexColor("#334155")
MUTED = colors.HexColor("#64748B")
BLUE = colors.HexColor("#2563EB")
LIGHT_BG = colors.HexColor("#F1F5F9")
BORDER = colors.HexColor("#CBD5E1")
AMBER_BG = colors.HexColor("#FEF3C7")
AMBER_TXT = colors.HexColor("#92400E")


def _safe(text: object) -> str:
    if text is None:
        return "Not available"
    return escape(str(text))


def _styled_table(data: list[list[object]], col_widths: list[float]) -> Table:
    tbl = Table(data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8.5),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return tbl


def generate_pdf_report(detail: AnalysisDetailOut) -> bytes:
    """Render a structured VERIXA verification report PDF using ReportLab."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=0.6 * inch,
        rightMargin=0.6 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
        title=f"VERIXA Report - {detail.product_name}",
        author="VERIXA Product Verification Engine",
    )

    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("H1", parent=styles["Title"], textColor=NAVY, fontSize=20, alignment=0, spaceAfter=4)
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], textColor=NAVY, fontSize=12.5, spaceBefore=12, spaceAfter=5)
    body = ParagraphStyle("Body", parent=styles["BodyText"], textColor=SLATE, fontSize=9, leading=13)
    small = ParagraphStyle("Small", parent=styles["BodyText"], textColor=SLATE, fontSize=7.8, leading=10.5)
    meta_style = ParagraphStyle("Meta", parent=styles["BodyText"], textColor=MUTED, fontSize=8.5, leading=12)
    sample_style = ParagraphStyle(
        "SampleBanner",
        parent=styles["BodyText"],
        textColor=AMBER_TXT,
        backColor=AMBER_BG,
        fontSize=9,
        fontName="Helvetica-Bold",
        borderPadding=6,
        spaceAfter=10,
    )

    story = []
    story.append(Paragraph("VERIXA Verification Report", h1))
    story.append(
        Paragraph(
            f"<b>{_safe(detail.product_name)}</b> | Model: {_safe(detail.model_number)} | "
            f"Brand: {_safe(detail.brand)} | Category: {_safe(detail.category.title())}",
            body,
        )
    )
    story.append(
        Paragraph(
            f"Analysis ID: #{detail.id} &nbsp;|&nbsp; Status: {_safe(detail.status.upper())} &nbsp;|&nbsp; "
            f"Mode: {'Local demo mode (rule-based)' if detail.mode == 'local_demo' else 'Gemini + Python rules'} &nbsp;|&nbsp; "
            f"Freshness Threshold: {detail.freshness_threshold_days} days",
            meta_style,
        )
    )
    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=1, color=BLUE))
    story.append(Spacer(1, 8))

    if detail.is_sample:
        story.append(Paragraph("SAMPLE DATA: This report was generated from bundled fictional sample documents for demonstration.", sample_style))

    # Executive Summary metrics
    story.append(Paragraph("1. Verification Summary", h2))
    completeness = f"{detail.completeness_pct:.0f}%" if detail.completeness_pct is not None else "Not available"
    kpi_data = [
        ["Completeness", "Conflicts", "Missing Fields", "Supported Claims", "Contradicted", "Unverified"],
        [
            completeness,
            str(detail.conflicts_count),
            str(detail.missing_fields_count),
            str(detail.supported_claims_count),
            str(detail.contradicted_claims_count),
            str(detail.unverified_claims_count),
        ],
    ]
    story.append(_styled_table(kpi_data, [1.2 * inch] * 6))
    story.append(Spacer(1, 8))
    if detail.explanation_text:
        story.append(Paragraph(_safe(detail.explanation_text), body))

    # Specs Table (cross-source verification)
    story.append(Paragraph("2. Specification Verification Table", h2))
    spec_checks = [vr for vr in detail.verification_results if vr.result_type == "spec_check"]
    if spec_checks:
        rows = [["Field", "Status", "Consensus / Preferred", "Reason"]]
        for vr in spec_checks:
            rows.append([
                Paragraph(_safe(vr.label), small),
                Paragraph(f"<b>{_safe(vr.status)}</b>", small),
                Paragraph(_safe(vr.consensus_value or "Not available"), small),
                Paragraph(_safe(vr.reason), small),
            ])
        story.append(_styled_table(rows, [1.2 * inch, 1.2 * inch, 1.4 * inch, 3.5 * inch]))
    else:
        story.append(Paragraph("No specifications were extracted from the verified sources.", body))

    # Conflicts highlight
    conflicts = [vr for vr in spec_checks if vr.status == "CONFLICTING"]
    story.append(Paragraph("3. Conflicting Specifications", h2))
    if conflicts:
        c_rows = [["Field", "Details"]]
        for c in conflicts:
            c_rows.append([Paragraph(f"<b>{_safe(c.label)}</b>", small), Paragraph(_safe(c.reason), small)])
        story.append(_styled_table(c_rows, [1.5 * inch, 5.8 * inch]))
    else:
        story.append(Paragraph("No cross-source specification conflicts detected.", body))

    # Missing Information
    story.append(Paragraph("4. Missing Information", h2))
    missing = [vr for vr in detail.verification_results if vr.result_type == "missing_field"]
    if missing:
        m_rows = [["Missing Field", "Status", "Note"]]
        for m in missing:
            m_rows.append([
                Paragraph(_safe(m.label), small),
                Paragraph("<b>MISSING</b>", small),
                Paragraph(_safe(m.reason), small),
            ])
        story.append(_styled_table(m_rows, [1.5 * inch, 1.0 * inch, 4.8 * inch]))
    else:
        story.append(Paragraph("All required fields for this category are present in verified sources.", body))

    # Claim Verification
    story.append(Paragraph("5. Claim Verification", h2))
    if detail.claims:
        cl_rows = [["Claim", "Type", "Status", "Reason"]]
        for cl in detail.claims:
            cl_rows.append([
                Paragraph(_safe(cl.claim_text), small),
                Paragraph(_safe(cl.claim_type.title()), small),
                Paragraph(f"<b>{_safe(cl.status)}</b>", small),
                Paragraph(_safe(cl.reason), small),
            ])
        story.append(_styled_table(cl_rows, [2.3 * inch, 0.9 * inch, 0.95 * inch, 3.15 * inch]))
    else:
        story.append(Paragraph("No marketing, safety, or certification claims found.", body))

    # Source Reliability & Freshness
    story.append(Paragraph("6. Source Reliability & Freshness", h2))
    src_rows = [["Source", "Reliability", "Published Date", "Freshness", "Status / Reason"]]
    for s in detail.sources:
        status_note = s.fetch_error if s.fetch_status == "failed" else (s.reliability_reason or "OK")
        src_rows.append([
            Paragraph(_safe(s.title), small),
            Paragraph(_safe(s.reliability_category), small),
            Paragraph(_safe(s.published_date or "Unknown"), small),
            Paragraph(_safe(s.freshness_status), small),
            Paragraph(_safe(status_note), small),
        ])
    story.append(_styled_table(src_rows, [1.85 * inch, 1.05 * inch, 0.95 * inch, 0.95 * inch, 2.5 * inch]))

    # Verbatim Evidence References
    story.append(Paragraph("7. Verbatim Evidence References", h2))
    ev_seen: dict[int, object] = {}
    for s in detail.specifications:
        ev_seen[s.evidence.id] = s.evidence
    for c in detail.claims:
        ev_seen[c.evidence.id] = c.evidence
        for e in c.supporting_evidence + c.contradicting_evidence:
            ev_seen[e.id] = e
    if ev_seen:
        ev_rows = [["ID", "Source", "Page / URL", "Verbatim Snippet"]]
        for ev_id in sorted(ev_seen.keys()):
            ev = ev_seen[ev_id]
            loc = f"Page {ev.page}" if ev.page else "N/A"
            if ev.url:
                loc = f"{loc} | {ev.url}"
            ev_rows.append([
                Paragraph(f"E{ev.id}", small),
                Paragraph(_safe(ev.source_title), small),
                Paragraph(_safe(loc), small),
                Paragraph(f"&ldquo;{_safe(ev.snippet)}&rdquo;", small),
            ])
        story.append(_styled_table(ev_rows, [0.45 * inch, 1.6 * inch, 1.05 * inch, 4.2 * inch]))
    else:
        story.append(Paragraph("No evidence snippets recorded.", body))

    # Consumer Guidance
    story.append(Paragraph("8. Consumer Guidance", h2))
    if detail.recommendations:
        for rec in detail.recommendations:
            story.append(Paragraph(f"&bull; {_safe(rec)}", body))
            story.append(Spacer(1, 3))
    else:
        story.append(Paragraph("No additional action items.", body))

    story.append(Spacer(1, 14))
    story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER))
    story.append(
        Paragraph(
            "Generated by VERIXA — Verify Before You Buy. All statuses are computed deterministically from verified source snippets.",
            meta_style,
        )
    )

    doc.build(story)
    return buffer.getvalue()
