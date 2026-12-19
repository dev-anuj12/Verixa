from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional


@dataclass
class NormalizedValue:
    normalized: str
    numeric_value: Optional[float] = None
    unit: Optional[str] = None
    currency: Optional[str] = None


CURRENCY_SYMBOLS = {
    "$": "USD",
    "usd": "USD",
    "€": "EUR",
    "eur": "EUR",
    "£": "GBP",
    "gbp": "GBP",
    "₹": "INR",
    "inr": "INR",
    "rs": "INR",
    "rs.": "INR",
}


def normalize_model_number(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    cleaned = re.sub(r"\s+", "", value.strip()).upper()
    return cleaned or None


def normalize_storage_or_ram(raw: str) -> NormalizedValue:
    m = re.search(r"(\d+(?:\.\d+)?)\s*(TB|GB|MB)\b", raw, re.IGNORECASE)
    if m:
        num = float(m.group(1))
        unit = m.group(2).upper()
        if unit == "TB":
            gb = num * 1024.0
        elif unit == "MB":
            gb = num / 1024.0
        else:
            gb = num
        display = f"{int(gb)} GB" if gb.is_integer() else f"{gb:.2f} GB"
        return NormalizedValue(normalized=display, numeric_value=gb, unit="GB")
    return NormalizedValue(normalized=_generic_clean(raw))


def normalize_warranty(raw: str) -> NormalizedValue:
    low = raw.lower()
    m = re.search(r"(\d+(?:\.\d+)?)\s*[\-]?\s*(year|yr|month|mo)s?\b", low)
    if m:
        num = float(m.group(1))
        unit = m.group(2)
        months = num * 12.0 if unit.startswith("y") else num
        display = f"{int(months)} months" if months.is_integer() else f"{months:.1f} months"
        return NormalizedValue(normalized=display, numeric_value=months, unit="months")
    return NormalizedValue(normalized=_generic_clean(raw))


def normalize_battery(raw: str) -> NormalizedValue:
    low = raw.lower()
    # Prefer hours when stated (for direct comparison with battery life claims)
    m = re.search(r"(\d+(?:\.\d+)?)\s*[\-]?\s*(?:hours?|hrs?|h)\b", low)
    if m:
        num = float(m.group(1))
        display = f"{int(num)} hours" if num.is_integer() else f"{num:.1f} hours"
        return NormalizedValue(normalized=display, numeric_value=num, unit="hours")
    # Otherwise check Wh
    m = re.search(r"(\d+(?:\.\d+)?)\s*wh\b", low)
    if m:
        num = float(m.group(1))
        display = f"{int(num)} Wh" if num.is_integer() else f"{num:.1f} Wh"
        return NormalizedValue(normalized=display, numeric_value=num, unit="Wh")
    # Otherwise check mAh
    m = re.search(r"(\d+(?:,\d{3})*(?:\.\d+)?)\s*mah\b", low)
    if m:
        num = float(m.group(1).replace(",", ""))
        display = f"{int(num)} mAh"
        return NormalizedValue(normalized=display, numeric_value=num, unit="mAh")
    return NormalizedValue(normalized=_generic_clean(raw))


def normalize_price(raw: str) -> NormalizedValue:
    cleaned = raw.strip()
    currency: Optional[str] = None
    for sym, code in sorted(CURRENCY_SYMBOLS.items(), key=lambda kv: -len(kv[0])):
        if re.search(rf"(?:^|\s){re.escape(sym)}(?:\s|\d)", cleaned.lower()) or sym in cleaned.lower():
            if sym in ("$", "€", "£", "₹") and sym in cleaned:
                currency = code
                break
            elif re.search(rf"\b{re.escape(sym)}\b", cleaned.lower()):
                currency = code
                break

    m = re.search(r"(\d[\d,]*(?:\.\d{1,2})?)", cleaned)
    if m:
        amount = float(m.group(1).replace(",", ""))
        amt_str = f"{int(amount)}" if amount.is_integer() else f"{amount:.2f}"
        curr_label = currency or "CUR"
        return NormalizedValue(
            normalized=f"{curr_label} {amt_str}",
            numeric_value=amount,
            unit=curr_label,
            currency=currency,
        )
    return NormalizedValue(normalized=_generic_clean(raw))


def normalize_display(raw: str) -> NormalizedValue:
    # Normalize inch size (supports both "13.6 inch" and hyphenated "13.6-inch") + panel/res hints
    m = re.search(r"(\d{1,2}(?:\.\d+)?)\s*[\-]?\s*(?:inch|in|\")", raw, re.IGNORECASE)
    if m:
        size = float(m.group(1))
        size_str = f"{int(size)}" if size.is_integer() else f"{size:.1f}"
        panel = ""
        for p in ("OLED", "AMOLED", "LTPO", "IPS", "LCD", "Mini-LED"):
            if p.lower() in raw.lower():
                panel = f" {p}"
                break
        res = ""
        for r in ("4K", "2.8K", "3.2K", "QHD+", "QHD", "FHD+", "FHD", "1080p", "1440p"):
            if r.lower() in raw.lower():
                res = f" {r}"
                break
        norm = f'{size_str}"{panel}{res}'.strip()
        return NormalizedValue(normalized=norm, numeric_value=size, unit="inch")
    return NormalizedValue(normalized=_generic_clean(raw))


def _generic_clean(raw: str) -> str:
    return re.sub(r"\s+", " ", raw.strip()).lower()


def normalize_field_value(field_key: str, raw_value: str) -> NormalizedValue:
    key = field_key.lower()
    if key in ("ram", "storage"):
        return normalize_storage_or_ram(raw_value)
    if key == "warranty":
        return normalize_warranty(raw_value)
    if key == "battery":
        return normalize_battery(raw_value)
    if key == "price":
        return normalize_price(raw_value)
    if key == "display":
        return normalize_display(raw_value)
    if key == "model":
        m = normalize_model_number(raw_value) or _generic_clean(raw_value)
        return NormalizedValue(normalized=m)
    if key in ("name", "brand", "processor", "os"):
        clean = re.sub(r"\s+", " ", raw_value.strip())
        return NormalizedValue(normalized=clean)
    return NormalizedValue(normalized=re.sub(r"\s+", " ", raw_value.strip()))


def values_match(field_key: str, a: NormalizedValue, b: NormalizedValue) -> bool:
    """Compare two normalized values deterministically for conflict detection."""
    key = field_key.lower()
    if a.numeric_value is not None and b.numeric_value is not None and a.unit == b.unit:
        if key == "price":
            # Different currencies cannot be equated without FX rate; mark mismatch if currencies differ
            if a.currency and b.currency and a.currency != b.currency:
                return False
            return abs(a.numeric_value - b.numeric_value) < 0.01
        if key in ("ram", "storage"):
            return abs(a.numeric_value - b.numeric_value) < 0.5
        if key in ("warranty", "battery", "display"):
            return abs(a.numeric_value - b.numeric_value) < 0.05
    return a.normalized.strip().lower() == b.normalized.strip().lower()
