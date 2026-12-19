from __future__ import annotations

import re
from typing import Optional, Tuple

from app.services.file_parser import find_page_for_snippet


def verify_verbatim_snippet(
    raw_text: str,
    snippet: Optional[str],
    pages_json: Optional[list[dict[str, object]]] = None,
) -> Tuple[bool, Optional[str], Optional[int]]:
    """
    Verify that `snippet` exists verbatim in `raw_text`.
    First attempts exact substring match. If whitespace differs (e.g., line wrap),
    attempts a whitespace-collapsed regex match and returns the exact slice from `raw_text`.
    Returns (is_valid, canonical_snippet_from_source, page_number).
    """
    if not raw_text or not snippet:
        return False, None, None

    cleaned = snippet.strip()
    if len(cleaned) < 2:
        return False, None, None

    # 1. Exact verbatim substring match
    if cleaned in raw_text:
        page = find_page_for_snippet(pages_json, cleaned)
        return True, cleaned, page

    # 2. Whitespace-normalized match returning exact slice from raw_text
    tokens = [re.escape(tok) for tok in cleaned.split()]
    if not tokens:
        return False, None, None
    pattern = r"\s+".join(tokens)
    match = re.search(pattern, raw_text)
    if match:
        exact_slice = raw_text[match.start() : match.end()].strip()
        if exact_slice:
            page = find_page_for_snippet(pages_json, exact_slice)
            return True, exact_slice, page

    return False, None, None
