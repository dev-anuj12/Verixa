from __future__ import annotations

from pathlib import Path
from typing import Dict, List

import docx
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from app.config import SAMPLE_DATA_DIR

SAMPLES_CATALOG: List[Dict[str, object]] = [
    {
        "sample_id": "aero-14",
        "product_name": "Aero 14 Ultrabook",
        "brand": "AeroTech",
        "model_number": "AX14-2025",
        "category": "laptop",
        "description": "Seeded fictional laptop with manufacturer PDF, outdated seller DOCX brochure, and undated seller listing TXT demonstrating conflicts, incomplete fields, contradicted/unverified/supported claims, and freshness states.",
        "files": [
            "aero_14_A_manufacturer_sheet.pdf",
            "aero_14_B_seller_brochure.docx",
            "aero_14_C_seller_listing.txt",
            "aero_14_D_eu_regional_variant.txt",
            "aero_14_E_return_policy.txt",
        ],
        "expected_highlights": [
            "RAM: 16 GB (A) vs 8 GB (B) → CONFLICTING",
            "EU Regional Variant (D, SKU AX14-2025-EU, 32 GB RAM) → VARIANT_MISMATCH (excluded from conflicts)",
            "Storage: 512 GB across matching sources → CONSISTENT",
            "Warranty: 1 year only in A → INCOMPLETE",
            "\"20-hour battery\" claim vs 9 hours spec → Contradicted",
            "\"Military-grade\" with no standard → Unverified",
            "\"IP-rated splash resistant\" with IEC 60529 / IP53 cert line → Supported",
            "Return policy (E): 15% restocking fee + non-returnable opened software",
            "BIS CRS R-41098234 & ISI CM/L-8472910 extracted → UNABLE_TO_VERIFY (manual flow)",
            "Source dates: Recent (A), Outdated (B), Unknown date (C)",
        ],
    },
    {
        "sample_id": "zenith-pro-15",
        "product_name": "Zenith Pro 15",
        "brand": "Zenith Computing",
        "model_number": "ZP15-2025",
        "category": "laptop",
        "description": "Seeded fictional workstation laptop with distinct specs across manufacturer PDF, seller DOCX brochure, and seller listing TXT for real side-by-side comparison against Aero 14.",
        "files": [
            "zenith_pro_15_A_manufacturer_sheet.pdf",
            "zenith_pro_15_B_seller_brochure.docx",
            "zenith_pro_15_C_seller_listing.txt",
        ],
        "expected_highlights": [
            "RAM: 32 GB consistent across sources",
            "Storage: 1 TB (1024 GB) consistent across sources",
            "Battery: 14 hours supported across sources",
            "ENERGY STAR compliance certified in Manufacturer Sheet",
        ],
    },
]


def _write_pdf(path: Path, title: str, lines: List[str]) -> None:
    doc = SimpleDocTemplate(
        str(path),
        pagesize=LETTER,
        title=title,
        author="VERIXA Sample Data Generator",
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
    )
    styles = getSampleStyleSheet()
    story = [Paragraph(title, styles["Title"]), Spacer(1, 12)]
    for line in lines:
        if line == "---PAGE_BREAK---":
            from reportlab.platypus import PageBreak
            story.append(PageBreak())
            continue
        if not line:
            story.append(Spacer(1, 8))
            continue
        style = styles["Heading3"] if line.endswith(":") and len(line) < 40 else styles["BodyText"]
        safe = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        story.append(Paragraph(safe, style))
        story.append(Spacer(1, 4))
    doc.build(story)


def _write_docx(path: Path, title: str, lines: List[str], kv_table: List[tuple[str, str]]) -> None:
    document = docx.Document()
    document.core_properties.title = title
    document.add_heading(title, level=1)
    for line in lines:
        if line:
            document.add_paragraph(line)
    if kv_table:
        table = document.add_table(rows=len(kv_table), cols=2)
        for i, (k, v) in enumerate(kv_table):
            table.cell(i, 0).text = k
            table.cell(i, 1).text = v
    document.save(str(path))


def ensure_sample_files(force: bool = False) -> Path:
    """Create real PDF, DOCX, and TXT sample files in backend/sample_data/."""
    SAMPLE_DATA_DIR.mkdir(parents=True, exist_ok=True)

    # --- AERO 14 ---
    aero_pdf = SAMPLE_DATA_DIR / "aero_14_A_manufacturer_sheet.pdf"
    if force or not aero_pdf.exists():
        _write_pdf(
            aero_pdf,
            "AeroTech Official Manufacturer Specification Sheet - Aero 14 (Sample Data)",
            [
                "SAMPLE DATA - Fictional product created for VERIXA hackathon verification demo.",
                "Document Type: Manufacturer Specification Sheet",
                "Published Date: 2026-10-15",
                "",
                "Product Name: Aero 14 Ultrabook",
                "Brand: AeroTech",
                "Model Number: AX14-2025",
                "Processor: Intel Core Ultra 5 125H",
                "RAM: 16 GB LPDDR5",
                "Storage: 512 GB NVMe SSD",
                "Display: 14 inch FHD IPS 60Hz",
                "Battery: 9 hours video playback",
                "Warranty: 1 year limited manufacturer warranty",
                "Price: $999",
                "---PAGE_BREAK---",
                "Compliance and Testing Certifications:",
                "Certification: IP53 splash-resistant chassis tested to IEC 60529 standards.",
                "Note: Chassis is not tested to MIL-STD durability specifications.",
                "Document Reference: AT-DS-AX14-2025-REV2",
            ],
        )

    aero_docx = SAMPLE_DATA_DIR / "aero_14_B_seller_brochure.docx"
    if force or not aero_docx.exists():
        _write_docx(
            aero_docx,
            "MegaDealz Retail Seller Brochure - Aero 14 (Sample Data)",
            [
                "SAMPLE DATA - Fictional seller brochure for VERIXA demo.",
                "Store Listing & Limited Time Offer - Buy Now!",
                "Published Date: 2023-04-10",
                "Experience the sleek Aero 14 with up to 20-hour battery life for nonstop productivity.",
                "IP-rated splash resistant protection helps guard against everyday spills.",
            ],
            [
                ("Product Name", "Aero 14 Ultrabook"),
                ("Brand", "AeroTech"),
                ("Model Number", "AX14-2025"),
                ("Processor", "Intel Core Ultra 5 125H"),
                ("RAM", "8 GB LPDDR5"),
                ("Storage", "512 GB NVMe SSD"),
                ("Display", "14 inch FHD IPS 60Hz"),
                ("Price", "$999"),
            ],
        )

    aero_txt = SAMPLE_DATA_DIR / "aero_14_C_seller_listing.txt"
    if force or not aero_txt.exists():
        aero_txt.write_text(
            "\n".join([
                "SAMPLE DATA - Fictional third-party seller listing text",
                "Retailer Marketplace Listing - Free Shipping - Order Today",
                "Product Name: Aero 14 Ultrabook",
                "Brand: AeroTech",
                "Model Number: AX14-2025",
                "Storage: 512 GB SSD",
                "RAM: 16 GB LPDDR5",
                "Built with military-grade durability for demanding travel environments.",
                "IP-rated splash resistant keyboard deck for everyday peace of mind.",
                "Enjoy up to 20-hour battery life on a single charge.",
                "Limited stock available — seller does not specify warranty terms or publication date.",
            ]),
            encoding="utf-8",
        )

    # --- AERO 14 v2 EXTENDED SAMPLE FILES ---
    aero_variant = SAMPLE_DATA_DIR / "aero_14_D_eu_regional_variant.txt"
    if force or not aero_variant.exists():
        aero_variant.write_text(
            "\n".join([
                "SAMPLE DATA - Fictional European regional variant datasheet",
                "Document Type: Manufacturer Specification Sheet",
                "Published Date: 2026-10-20",
                "Product Name: Aero 14 Ultrabook (EU Edition)",
                "Brand: AeroTech",
                "Model Number: AX14-2025-EU",
                "SKU: AX14-2025-EU",
                "Region: EU",
                "Colour: Space Grey",
                "RAM: 32 GB LPDDR5X",
                "Storage: 1 TB NVMe SSD",
                "Display: 14 inch OLED 2.8K",
                "Note: This regional SKU differs from standard AX14-2025.",
            ]),
            encoding="utf-8",
        )

    aero_policy = SAMPLE_DATA_DIR / "aero_14_E_return_policy.txt"
    if force or not aero_policy.exists():
        aero_policy.write_text(
            "\n".join([
                "SAMPLE DATA - Fictional seller return policy and compliance terms",
                "Retailer Marketplace Listing - Terms and Conditions",
                "Published Date: 2026-09-12",
                "Brand: AeroTech",
                "Model Number: AX14-2025",
                "BIS CRS Registration: R-41098234",
                "BIS ISI Licence: CM/L-8472910",
                "Indian Standard Reference: IS 13252 (Part 1):2010",
                "Returns opened after delivery are subject to a 15% restocking fee.",
                "Bundled software licenses and activated accessories are non-returnable items.",
                "Returns are accepted within 7 days of delivery in original unopened packaging only.",
                "Warranty excludes accidental liquid damage and provides carry-in only service with no international warranty.",
                "Sold and fulfilled by third-party seller MegaDealz; separate seller terms apply.",
            ]),
            encoding="utf-8",
        )

    # Second dated Aero 14 snapshot (warranty changed, one claim removed)
    aero_v2_snap = SAMPLE_DATA_DIR / "aero_14_v2_snapshot_manufacturer.txt"
    if force or not aero_v2_snap.exists():
        aero_v2_snap.write_text(
            "\n".join([
                "SAMPLE DATA - Fictional updated Aero 14 manufacturer revision (Snapshot 2)",
                "Document Type: Manufacturer Specification Sheet",
                "Published Date: 2026-12-01",
                "Product Name: Aero 14 Ultrabook",
                "Brand: AeroTech",
                "Model Number: AX14-2025",
                "Processor: Intel Core Ultra 5 125H",
                "RAM: 16 GB LPDDR5",
                "Storage: 512 GB NVMe SSD",
                "Display: 14 inch FHD IPS 60Hz",
                "Battery: 9 hours video playback",
                "Warranty: 2 years limited manufacturer warranty",
                "Price: $999",
                "Certification: IP53 splash-resistant chassis tested to IEC 60529 standards.",
            ]),
            encoding="utf-8",
        )

    # Sample official BIS CRS record (match & mismatch demo reference)
    bis_sample = SAMPLE_DATA_DIR / "aero_14_sample_bis_crs_record.txt"
    if force or not bis_sample.exists():
        bis_sample.write_text(
            "\n".join([
                "SAMPLE DATA - Fictional BIS CRS manual verification record (for testing only)",
                "cert_number: R-41098234",
                "manufacturer: AeroTech Global Manufacturing",
                "brand: AeroTech",
                "model: AX14-2025",
                "record_status: operative",
                "expiry_date: 2028-10-15",
            ]),
            encoding="utf-8",
        )

    # 36-row realistic sample customer reviews CSV (recurring battery & overheating complaints)
    reviews_csv = SAMPLE_DATA_DIR / "aero_14_reviews.csv"
    if force or not reviews_csv.exists():
        review_rows = [
            ("REV-01", "2026-10-18", 2, "Battery drains from 100% to 20% in under 6 hours of browsing, far below advertised."),
            ("REV-02", "2026-10-19", 2, "Battery life is disappointing; barely gets 5 hours without charger plugged in."),
            ("REV-03", "2026-10-20", 3, "Laptop runs very hot near the hinge and keyboard when on video calls."),
            ("REV-04", "2026-10-21", 2, "Overheating kicks in after 30 minutes of multitasking and fan noise gets loud."),
            ("REV-05", "2026-10-22", 1, "Battery backup drops rapidly during Zoom meetings; need to carry power adapter everywhere."),
            ("REV-06", "2026-10-23", 4, "Display sharpness is solid indoors, though outdoor brightness is average."),
            ("REV-07", "2026-10-24", 2, "Thermal throttling slows down compiling and the bottom chassis gets too hot."),
            ("REV-08", "2026-10-25", 3, "Battery barely lasts a half workday despite light office docs."),
            ("REV-09", "2026-10-26", 5, "Lightweight build and crisp keyboard feel for travel writing."),
            ("REV-10", "2026-10-27", 2, "Charging takes over two hours and battery empties fast on Wi-Fi."),
            ("REV-11", "2026-10-28", 2, "Seller support delayed my warranty claim response for two weeks."),
            ("REV-12", "2026-10-29", 3, "Runs hot while charging; heating issue noticeable on lap."),
            ("REV-13", "2026-10-30", 1, "Hinge felt loose after three weeks of light opening; durability concern."),
            ("REV-14", "2026-11-01", 2, "Battery drain overnight even in sleep mode."),
            ("REV-15", "2026-11-02", 4, "Good boot time and smooth spreadsheet performance for daily work."),
            ("REV-16", "2026-11-03", 2, "Customer care refused return citing unopened box rule."),
            ("REV-17", "2026-11-04", 2, "Battery lasts about 6 hours max, nowhere close to 20 hours claimed on listing."),
            ("REV-18", "2026-11-05", 3, "Overheating during basic photo edits causes fan to spin constantly."),
            ("REV-19", "2026-11-06", 2, "Power adapter gets uncomfortably hot and battery wears quickly."),
            ("REV-20", "2026-11-07", 4, "Compact size fits easily in a small backpack."),
            ("REV-21", "2026-11-08", 2, "Noticeable screen flicker at low brightness setting."),
            ("REV-22", "2026-11-09", 3, "Battery charge indicator jumps from 35% to 10% suddenly."),
            ("REV-23", "2026-11-10", 2, "Runs too hot on wooden desk during browser tabs with video."),
            ("REV-24", "2026-11-11", 1, "Refund deducted a steep restocking fee after return."),
            ("REV-25", "2026-11-12", 3, "Performance lags slightly with 20 browser tabs open on 8GB unit."),
            ("REV-26", "2026-11-13", 2, "Battery life nowhere near seller brochure headline."),
            ("REV-27", "2026-11-14", 4, "Decent display viewing angles for documents."),
            ("REV-28", "2026-11-15", 2, "Thermal heating makes palm rest warm after an hour."),
            ("REV-29", "2026-11-16", 3, "Minor scratch appeared quickly on lid; finish seems fragile."),
            ("REV-30", "2026-11-17", 2, "Battery needs charging twice a day during classes."),
            ("REV-31", "2026-11-18", 5, "Fast delivery and clean packaging from retail store."),
            ("REV-32", "2026-11-19", 2, "Fan noise and overheating when plugged into external monitor."),
            ("REV-33", "2026-11-20", 3, "Battery drains noticeably faster with keyboard backlight on."),
            ("REV-34", "2026-11-21", 2, "Support service centre asked for carry-in drop off across town."),
            ("REV-35", "2026-11-22", 4, "Solid everyday typing experience and trackpad tracking."),
            ("REV-36", "2026-11-23", 2, "Gets too hot during streaming and battery falls fast."),
        ]
        lines = ["review_id,date,rating,review_text"]
        for rid, rdt, rtg, txt in review_rows:
            safe_txt = txt.replace('"', '""')
            lines.append(f'{rid},{rdt},{rtg},"{safe_txt}"')
        reviews_csv.write_text("\n".join(lines), encoding="utf-8")

    # --- ZENITH PRO 15 ---
    zenith_pdf = SAMPLE_DATA_DIR / "zenith_pro_15_A_manufacturer_sheet.pdf"
    if force or not zenith_pdf.exists():
        _write_pdf(
            zenith_pdf,
            "Zenith Computing Official Manufacturer Specification Sheet - Zenith Pro 15 (Sample Data)",
            [
                "SAMPLE DATA - Fictional product created for VERIXA hackathon verification demo.",
                "Document Type: Manufacturer Specification Sheet",
                "Published Date: 2026-11-02",
                "",
                "Product Name: Zenith Pro 15",
                "Brand: Zenith Computing",
                "Model Number: ZP15-2025",
                "Processor: Intel Core Ultra 7 155H",
                "RAM: 32 GB DDR5",
                "Storage: 1 TB NVMe SSD",
                "Display: 15.6 inch OLED 2.8K 120Hz",
                "Battery: 14 hours local video playback",
                "OS: Windows 11 Pro",
                "Warranty: 2 years onsite warranty",
                "Price: $1,699",
                "---PAGE_BREAK---",
                "Compliance and Efficiency:",
                "Certification: ENERGY STAR 8.0 certified power efficiency.",
                "Certification: Tested to MIL-STD-810H shock and vibration procedures.",
            ],
        )

    zenith_docx = SAMPLE_DATA_DIR / "zenith_pro_15_B_seller_brochure.docx"
    if force or not zenith_docx.exists():
        _write_docx(
            zenith_docx,
            "ProWork Retail Seller Brochure - Zenith Pro 15 (Sample Data)",
            [
                "SAMPLE DATA - Fictional seller brochure for VERIXA demo.",
                "Store Listing - In Stock - Order Today",
                "Published Date: 2026-09-20",
                "Built to last with military-grade durability and reliable all-day speed.",
                "ENERGY STAR 8.0 certified efficiency keeps running costs low.",
            ],
            [
                ("Product Name", "Zenith Pro 15"),
                ("Brand", "Zenith Computing"),
                ("Model Number", "ZP15-2025"),
                ("Processor", "Intel Core Ultra 7 155H"),
                ("RAM", "32 GB DDR5"),
                ("Storage", "1024 GB NVMe SSD"),
                ("Display", "15.6 inch OLED 2.8K 120Hz"),
                ("Battery", "14 hours"),
                ("OS", "Windows 11 Pro"),
                ("Warranty", "24 months onsite warranty"),
                ("Price", "$1,699"),
            ],
        )

    zenith_txt = SAMPLE_DATA_DIR / "zenith_pro_15_C_seller_listing.txt"
    if force or not zenith_txt.exists():
        zenith_txt.write_text(
            "\n".join([
                "SAMPLE DATA - Fictional third-party seller listing text",
                "Marketplace Store Listing - Buy Now",
                "Published Date: 2026-10-01",
                "Product Name: Zenith Pro 15",
                "Brand: Zenith Computing",
                "Model Number: ZP15-2025",
                "Processor: Intel Core Ultra 7 155H",
                "RAM: 32 GB DDR5",
                "Storage: 1 TB NVMe SSD",
                "Battery: 14 hours",
                "OS: Windows 11 Pro",
                "Price: $1,699",
                "Revolutionary studio-quality sound and unmatched display clarity.",
            ]),
            encoding="utf-8",
        )

    return SAMPLE_DATA_DIR


if __name__ == "__main__":
    out = ensure_sample_files(force=True)
    print(f"Generated VERIXA sample files in {out}")
