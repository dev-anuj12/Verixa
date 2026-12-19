from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import pymupdf

from app.config import settings

logger = logging.getLogger("verixa.invoice_ocr")

# PII patterns to redact from AI prompts & product-facing text while keeping original file untouched
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"(?:\+91[\-\s]?)?[6-9]\d{9}\b")
_PAN_RE = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
_BILL_TO_RE = re.compile(
    r"(?:bill\s*to|ship\s*to|customer\s*name|buyer\s*address|delivery\s*address)\s*[:\-]\s*[^\n]+",
    re.IGNORECASE,
)


@dataclass
class OCRResult:
    raw_text: str
    ocr_method: str  # pymupdf_text, gemini_vision, pytesseract, unavailable
    message: Optional[str] = None


def redact_customer_pii(text: str) -> str:
    """Strip personal buyer info (email, phone, PAN, Bill-To line) before AI prompts or product reports."""
    cleaned = _EMAIL_RE.sub("[REDACTED_EMAIL]", text)
    cleaned = _PHONE_RE.sub("[REDACTED_PHONE]", cleaned)
    cleaned = _PAN_RE.sub("[REDACTED_PAN]", cleaned)
    cleaned = _BILL_TO_RE.sub("Customer Details: [REDACTED_FOR_PRIVACY]", cleaned)
    return cleaned


def _ocr_with_gemini_vision(file_bytes: bytes, mime_type: str) -> Optional[str]:
    if not settings.has_gemini_key:
        return None
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=settings.gemini_api_key.strip())
        prompt = (
            "Transcribe all printed text from this Indian retail/GST invoice accurately, "
            "preserving line breaks, product line items, GSTIN, invoice number, date, prices, "
            "serial numbers, and warranty lines. Do NOT invent illegible text."
        )
        resp = client.models.generate_content(
            model=settings.gemini_model,
            contents=[
                types.Part.from_bytes(data=file_bytes, mime_type=mime_type),
                prompt,
            ],
            config=types.GenerateContentConfig(temperature=0.0),
        )
        txt = (resp.text or "").strip()
        return txt or None
    except Exception as exc:
        logger.warning("Gemini vision OCR failed: %s", exc)
        return None


def _ocr_with_pytesseract(path: Path, ext: str) -> Optional[str]:
    try:
        import pytesseract
        from PIL import Image

        if ext in (".png", ".jpg", ".jpeg"):
            img = Image.open(path)
            return (pytesseract.image_to_string(img) or "").strip() or None
        if ext == ".pdf":
            texts = []
            with pymupdf.open(str(path)) as pdf:
                for page in pdf[:5]:
                    pix = page.get_pixmap(dpi=150)
                    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                    t = (pytesseract.image_to_string(img) or "").strip()
                    if t:
                        texts.append(t)
            return "\n".join(texts).strip() or None
    except Exception as exc:
        logger.debug("Tesseract OCR unavailable: %s", exc)
    return None


def extract_invoice_text(path: Path, mime_type: str) -> OCRResult:
    """
    Extract text from PDF, JPG, JPEG, or PNG invoice:
      1. Digital PDF text via PyMuPDF
      2. Scanned PDF / Image via Gemini Vision (when GEMINI_API_KEY is set)
      3. Local Tesseract OCR fallback (if installed)
      4. Honest 'unavailable' status if scanned image has no OCR engine configured
    """
    ext = path.suffix.lower()
    if ext == ".pdf":
        chunks = []
        with pymupdf.open(str(path)) as pdf:
            if len(pdf) > 50:
                raise ValueError("Invoice PDF exceeds maximum 50-page limit.")
            for page in pdf:
                t = (page.get_text("text") or "").strip()
                if t:
                    chunks.append(t)
        combined = "\n\n".join(chunks).strip()
        if len(combined) >= 20:
            return OCRResult(raw_text=combined, ocr_method="pymupdf_text")

        # Scanned PDF fallback
        raw_bytes = path.read_bytes()
        gem = _ocr_with_gemini_vision(raw_bytes, "application/pdf")
        if gem:
            return OCRResult(raw_text=gem, ocr_method="gemini_vision")
        tess = _ocr_with_pytesseract(path, ext)
        if tess:
            return OCRResult(raw_text=tess, ocr_method="pytesseract")
        return OCRResult(
            raw_text="",
            ocr_method="unavailable",
            message=(
                "This PDF appears to be a scanned image with no embedded text. "
                "Configure GEMINI_API_KEY (or install Tesseract OCR) to transcribe scanned bills, "
                "or enter the invoice details manually in the confirmation form."
            ),
        )

    if ext in (".png", ".jpg", ".jpeg"):
        raw_bytes = path.read_bytes()
        use_mime = "image/png" if ext == ".png" else "image/jpeg"
        gem = _ocr_with_gemini_vision(raw_bytes, use_mime)
        if gem:
            return OCRResult(raw_text=gem, ocr_method="gemini_vision")
        tess = _ocr_with_pytesseract(path, ext)
        if tess:
            return OCRResult(raw_text=tess, ocr_method="pytesseract")
        return OCRResult(
            raw_text="",
            ocr_method="unavailable",
            message=(
                "Image OCR requires GEMINI_API_KEY or a local Tesseract OCR installation. "
                "Your file is stored safely; enter the printed bill fields below to continue."
            ),
        )

    raise ValueError(f"Unsupported invoice file extension: {ext}")
