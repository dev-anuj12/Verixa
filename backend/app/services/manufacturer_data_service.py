from __future__ import annotations

from typing import Optional

from app.services.url_fetcher import URLFetchError, UnsafeURLError, fetch_url_safely


def fetch_manufacturer_source(
    manufacturer_url: Optional[str],
    brand: Optional[str],
    model_number: Optional[str],
) -> tuple[Optional[dict[str, str]], Optional[str]]:
    """
    Retrieve additional specifications from a user-supplied official manufacturer URL
    using VERIXA's SSRF-safe fetcher. Never fabricates manufacturer datasheets.
    """
    if not manufacturer_url or not manufacturer_url.strip():
        return None, (
            f"No official manufacturer URL provided for {brand or 'this product'} "
            f"{model_number or ''}. Invoice details are recorded as purchase evidence only."
        ).strip()

    try:
        doc = fetch_url_safely(manufacturer_url.strip())
        return {
            "url": doc.final_url,
            "title": doc.title,
            "raw_text": doc.raw_text,
            "published_date": doc.published_date_meta or "",
            "primary_image_url": doc.primary_image_url or "",
        }, None
    except (UnsafeURLError, URLFetchError) as exc:
        return None, f"Could not fetch manufacturer URL ({manufacturer_url}): {exc}"
