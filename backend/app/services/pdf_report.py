from __future__ import annotations

import io
from datetime import datetime, timezone
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    PageBreak,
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
BLUE = colors.HexColor("#1D4ED8")
LIGHT_BG = colors.HexColor("#F8FAFC")
ROW_ALT = colors.HexColor("#F1F5F9")
BORDER = colors.HexColor("#CBD5E1")
AMBER_BG = colors.HexColor("#FEF3C7")
AMBER_TXT = colors.HexColor("#92400E")


def _safe(text: object) -> str:
    if text is None:
        return "Not available"
    return escape(str(text))


def _format_ddmmyyyy(dt: datetime | None) -> str:
    if dt is None:
        dt = datetime.now(timezone.utc)
    return dt.strftime("%d-%m-%Y")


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
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROW_ALT]),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return tbl


def _draw_header_footer(canvas, doc, report_id: int, product_name: str):
    canvas.saveState()
    w, h = LETTER
    # Header bar
    canvas.setStrokeColor(BORDER)
    canvas.setLineWidth(0.5)
    canvas.line(0.6 * inch, h - 0.45 * inch, w - 0.6 * inch, h - 0.45 * inch)
    canvas.setFont("Helvetica-Bold", 8)
    canvas.setFillColor(NAVY)
    canvas.drawString(0.6 * inch, h - 0.38 * inch, "VERIXA — Product Verification Report")
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(MUTED)
    canvas.drawRightString(w - 0.6 * inch, h - 0.38 * inch, f"Report #{report_id} | {product_name[:42]}")

    # Footer bar
    canvas.line(0.6 * inch, 0.48 * inch, w - 0.6 * inch, 0.48 * inch)
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(MUTED)
    canvas.drawString(
        0.6 * inch,
        0.34 * inch,
        "Evidence-backed consumer verification. Missing information is never treated as contradicted.",
    )
    canvas.drawRightString(w - 0.6 * inch, 0.34 * inch, f"Page {doc.page}")
    canvas.restoreState()


def generate_pdf_report(detail: AnalysisDetailOut) -> bytes:
    """Render a structured consumer-research VERIXA verification report PDF using ReportLab."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=0.6 * inch,
        rightMargin=0.6 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title=f"VERIXA Report - {detail.product_name}",
        author="VERIXA Consumer Verification Platform",
    )

    styles = getSampleStyleSheet()
    cover_kicker = ParagraphStyle("Kicker", parent=styles["BodyText"], textColor=BLUE, fontName="Helvetica-Bold", fontSize=9.5, spaceAfter=6)
    cover_title = ParagraphStyle("CoverTitle", parent=styles["Title"], textColor=NAVY, fontSize=22, leading=26, alignment=0, spaceAfter=6)
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], textColor=NAVY, fontSize=12.5, spaceBefore=12, spaceAfter=5)
    body = ParagraphStyle("Body", parent=styles["BodyText"], textColor=SLATE, fontSize=9, leading=13.5)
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

    generated_date = _format_ddmmyyyy(detail.completed_at or detail.created_at)
    completeness = f"{detail.completeness_pct:.0f}%" if detail.completeness_pct is not None else "Not available"

    story = []
    # ==================== PAGE 1: REPORT COVER ====================
    story.append(Spacer(1, 18))
    story.append(Paragraph("VERIXA &mdash; VERIFY BEFORE YOU BUY", cover_kicker))
    story.append(Paragraph("Product Verification Report", cover_title))
    story.append(HRFlowable(width="100%", thickness=1.5, color=BLUE))
    story.append(Spacer(1, 14))

    if detail.is_sample:
        story.append(
            Paragraph(
                "SAMPLE DATA: Generated from bundled demonstration records, not a live consumer purchase.",
                sample_style,
            )
        )

    cover_rows = [
        ["Report Field", "Details"],
        ["Report ID", f"VRX-{detail.id}"],
        ["Report Date", generated_date],
        ["Product Name", _safe(detail.product_name)],
        ["Brand", _safe(detail.brand)],
        ["Model / SKU", _safe(detail.model_number)],
        ["Category", _safe((detail.category or "other").title())],
        ["Listed Price", _safe(detail.price_display)],
        ["Variant / Region", _safe(detail.region_variant or detail.colour or "Not specified")],
        ["Verification Engine", "Local deterministic rules" if detail.mode == "local_demo" else "Gemini extraction + deterministic rules"],
    ]
    story.append(_styled_table(cover_rows, [2.0 * inch, 5.3 * inch]))
    story.append(Spacer(1, 18))

    story.append(Paragraph("Verification Status Summary", h2))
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
    story.append(_styled_table(kpi_data, [1.21 * inch] * 6))
    story.append(Spacer(1, 12))
    story.append(
        Paragraph(
            "Note: Information completeness measures how many category specifications were found across available sources. "
            "It is separate from whether individual marketing claims are verified.",
            meta_style,
        )
    )
    story.append(PageBreak())

    # ==================== SECTION 1: EXECUTIVE SUMMARY ====================
    story.append(Paragraph("1. Executive Summary", h2))
    if detail.explanation_text:
        story.append(Paragraph(_safe(detail.explanation_text), body))
    else:
        story.append(Paragraph("No executive summary was generated for this analysis.", body))

    # ==================== SECTION 2: PRODUCT SPECIFICATIONS ====================
    story.append(Paragraph("2. Product Specifications Verification", h2))
    spec_checks = [vr for vr in detail.verification_results if vr.result_type == "spec_check"]
    if spec_checks:
        rows = [["Specification", "Product Information", "Verification", "Details"]]
        for vr in spec_checks:
            rows.append([
                Paragraph(_safe(vr.label), small),
                Paragraph(_safe(vr.consensus_value or "Not available"), small),
                Paragraph(f"<b>{_safe(vr.status)}</b>", small),
                Paragraph(_safe(vr.reason), small),
            ])
        story.append(_styled_table(rows, [1.25 * inch, 1.45 * inch, 1.15 * inch, 3.45 * inch]))
    else:
        story.append(Paragraph("No specifications were extracted from the verified sources.", body))

    conflicts = [vr for vr in spec_checks if vr.status == "CONFLICTING"]
    if conflicts:
        story.append(Paragraph("Conflicting Specifications Detected", h2))
        c_rows = [["Field", "Conflict Explanation"]]
        for c in conflicts:
            c_rows.append([Paragraph(f"<b>{_safe(c.label)}</b>", small), Paragraph(_safe(c.reason), small)])
        story.append(_styled_table(c_rows, [1.5 * inch, 5.8 * inch]))

    # ==================== SECTION 3: CLAIM VERIFICATION ====================
    story.append(Paragraph("3. Claim Verification", h2))
    if detail.claims:
        cl_rows = [["Original Claim", "Type", "Verification Result", "Explanation"]]
        for cl in detail.claims:
            cl_rows.append([
                Paragraph(_safe(cl.claim_text), small),
                Paragraph(_safe(cl.claim_type.title()), small),
                Paragraph(f"<b>{_safe(cl.status)}</b>", small),
                Paragraph(_safe(cl.reason), small),
            ])
        story.append(_styled_table(cl_rows, [2.3 * inch, 0.9 * inch, 1.0 * inch, 3.1 * inch]))
    else:
        story.append(Paragraph("No marketing, safety, or certification claims were extracted.", body))

    # ==================== SECTION 4: SOURCE & EVIDENCE DETAILS ====================
    story.append(Paragraph("4. Source Reliability & Verbatim Evidence", h2))
    src_rows = [["Source Title", "Classification", "Date", "Freshness", "Status / Note"]]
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
    story.append(Spacer(1, 8))

    ev_seen: dict[int, object] = {}
    for s in detail.specifications:
        ev_seen[s.evidence.id] = s.evidence
    for c in detail.claims:
        ev_seen[c.evidence.id] = c.evidence
        for e in c.supporting_evidence + c.contradicting_evidence:
            ev_seen[e.id] = e
    if ev_seen:
        ev_rows = [["Ref", "Source", "Location / URL", "Verbatim Evidence Quotation"]]
        for ev_id in sorted(ev_seen.keys()):
            ev = ev_seen[ev_id]
            loc = f"Page {ev.page}" if ev.page else "Document"
            if ev.url and str(ev.url).startswith(("http://", "https://")):
                loc = f'{loc} | <link href="{escape(str(ev.url))}">{escape(str(ev.url)[:42])}</link>'
            ev_rows.append([
                Paragraph(f"E{ev.id}", small),
                Paragraph(_safe(ev.source_title), small),
                Paragraph(loc, small),
                Paragraph(f"&ldquo;{_safe(ev.snippet)}&rdquo;", small),
            ])
        story.append(_styled_table(ev_rows, [0.45 * inch, 1.55 * inch, 1.25 * inch, 4.05 * inch]))

    # ==================== SECTION 5: MISSING INFO & LIMITATIONS ====================
    story.append(Paragraph("5. Missing Information & Verification Limitations", h2))
    missing = [vr for vr in detail.verification_results if vr.result_type == "missing_field"]
    if missing:
        m_rows = [["Missing Information", "Status", "Explanation"]]
        for m in missing:
            m_rows.append([
                Paragraph(_safe(m.label), small),
                Paragraph("<b>NOT AVAILABLE</b>", small),
                Paragraph(_safe(m.reason), small),
            ])
        story.append(_styled_table(m_rows, [1.5 * inch, 1.1 * inch, 4.7 * inch]))
    else:
        story.append(Paragraph("All required category specifications were present in the checked sources.", body))

    failed_sources = [s for s in detail.sources if s.fetch_status == "failed"]
    if failed_sources:
        story.append(Spacer(1, 6))
        for fs in failed_sources:
            story.append(Paragraph(f"&bull; Source could not be accessed: {_safe(fs.title)} ({_safe(fs.fetch_error)})", body))

    # ==================== SECTION 6: NEUTRAL CONSUMER GUIDANCE ====================
    story.append(Paragraph("6. Consumer Guidance", h2))
    if detail.recommendations:
        for rec in detail.recommendations:
            story.append(Paragraph(f"&bull; {_safe(rec)}", body))
            story.append(Spacer(1, 3))
    else:
        story.append(
            Paragraph(
                "Review the evidence snippets and official manufacturer documentation before finalizing your purchase.",
                body,
            )
        )

    def _on_page(canvas, doc_obj):
        _draw_header_footer(canvas, doc_obj, detail.id, detail.product_name)

    doc.build(story, onFirstPage=_on_page, onLaterPages=_on_page)
    return buffer.getvalue()
