from __future__ import annotations

import ipaddress
import json
import re
import socket
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from app.config import settings

MAX_REDIRECTS = 5
ALLOWED_SCHEMES = {"http", "https"}
BLOCKED_HOSTNAMES = {"localhost", "localhost.localdomain", "metadata.google.internal"}


class UnsafeURLError(ValueError):
    """Raised when a URL fails SSRF safety checks."""


class URLFetchError(RuntimeError):
    """Raised when a URL fetch fails or exceeds safety caps."""


@dataclass
class FetchedURLDocument:
    url: str
    final_url: str
    title: str
    raw_text: str
    published_date_meta: Optional[str] = None
    content_type: str = "text/html"
    primary_image_url: Optional[str] = None
    gallery_images: List[Dict[str, str]] = field(default_factory=list)


_UNLIKELY_IMAGE_PATTERNS = re.compile(
    r"(?:favicon|sprite|logo|brandmark|avatar|icon[_\-\./]|badge|placeholder|pixel|spacer|1x1|blank\.|banner[_\-\./]|social[_\-\./]|share[_\-\./])",
    re.IGNORECASE,
)


def _is_safe_image_url(raw_url: str, base_url: str, skip_dns_validation: bool = False) -> Optional[str]:
    """Resolve & strictly validate an extracted product image URL (never bypasses SSRF checks)."""
    candidate = (raw_url or "").strip()
    if not candidate or candidate.startswith("data:") or candidate.startswith("javascript:"):
        return None
    if candidate.startswith("//"):
        candidate = "https:" + candidate
    resolved = urljoin(base_url, candidate)
    parsed = urlparse(resolved)
    if parsed.scheme.lower() not in ALLOWED_SCHEMES or not parsed.hostname:
        return None
    ext_low = parsed.path.lower()
    if ext_low.endswith((".svg", ".ico")):
        return None
    if _UNLIKELY_IMAGE_PATTERNS.search(parsed.path):
        return None
    if skip_dns_validation:
        # Still block private/loopback/obfuscated IP literals even when DNS is skipped in unit tests
        host = parsed.hostname.lower()
        if host in BLOCKED_HOSTNAMES or host.endswith(".local"):
            return None
        try:
            if _is_blocked_ip(host):
                return None
        except ValueError:
            obf = _try_parse_obfuscated_ipv4(host)
            if obf and _is_blocked_ip(obf):
                return None
        return resolved[:1024]
    try:
        validate_url_safety(resolved)
        return resolved[:1024]
    except (UnsafeURLError, URLFetchError):
        return None


def _collect_jsonld_product_data(soup: BeautifulSoup) -> tuple[List[str], List[str]]:
    """Extract product image URLs and structured Product field lines from Schema.org JSON-LD."""
    raw_images: List[str] = []
    structured_lines: List[str] = []

    def _walk(node: Any) -> None:
        if isinstance(node, list):
            for item in node:
                _walk(item)
            return
        if not isinstance(node, dict):
            return
        ntype = node.get("@type")
        types = ntype if isinstance(ntype, list) else ([ntype] if ntype else [])
        is_product = any(str(t).lower() == "product" for t in types)
        if is_product:
            if node.get("name"):
                structured_lines.append(f"Product Name: {str(node['name']).strip()}")
            brand = node.get("brand")
            if isinstance(brand, dict) and brand.get("name"):
                structured_lines.append(f"Brand: {str(brand['name']).strip()}")
            elif isinstance(brand, str) and brand.strip():
                structured_lines.append(f"Brand: {brand.strip()}")
            if node.get("sku"):
                structured_lines.append(f"SKU: {str(node['sku']).strip()}")
            if node.get("mpn"):
                structured_lines.append(f"Model Number: {str(node['mpn']).strip()}")
            elif node.get("model"):
                structured_lines.append(f"Model Number: {str(node['model']).strip()}")
            if node.get("color"):
                structured_lines.append(f"Colour: {str(node['color']).strip()}")
            offers = node.get("offers")
            offer_obj = offers[0] if isinstance(offers, list) and offers else (offers if isinstance(offers, dict) else None)
            if offer_obj and offer_obj.get("price") is not None:
                curr = str(offer_obj.get("priceCurrency") or "").strip()
                price_str = f"{curr} {offer_obj['price']}".strip()
                structured_lines.append(f"Price: {price_str}")

            imgs = node.get("image")
            if isinstance(imgs, str):
                raw_images.append(imgs)
            elif isinstance(imgs, dict) and imgs.get("url"):
                raw_images.append(str(imgs["url"]))
            elif isinstance(imgs, list):
                for entry in imgs:
                    if isinstance(entry, str):
                        raw_images.append(entry)
                    elif isinstance(entry, dict) and entry.get("url"):
                        raw_images.append(str(entry["url"]))

        if "@graph" in node:
            _walk(node["@graph"])

    for script in soup.find_all("script", attrs={"type": re.compile(r"ld\+json", re.IGNORECASE)}):
        raw_json = script.string or script.get_text() or ""
        if not raw_json.strip():
            continue
        try:
            parsed = json.loads(raw_json)
            _walk(parsed)
        except Exception:
            continue

    return raw_images, structured_lines


def _extract_product_images(
    soup: BeautifulSoup,
    base_url: str,
    source_title: str,
    jsonld_images: List[str],
    skip_dns_validation: bool = False,
) -> List[Dict[str, str]]:
    """Prioritize Schema.org Product -> og:image -> twitter:image; validate every URL."""
    candidates: List[tuple[str, str]] = []
    for u in jsonld_images:
        candidates.append((u, "schema.org:Product"))

    for attr_name, val_name, origin in (
        ("property", "og:image:secure_url", "og:image"),
        ("property", "og:image", "og:image"),
        ("name", "twitter:image", "twitter:image"),
        ("name", "twitter:image:src", "twitter:image"),
    ):
        for tag in soup.find_all("meta", attrs={attr_name: val_name}):
            content = tag.get("content")
            if content:
                candidates.append((str(content), origin))

    gallery: List[Dict[str, str]] = []
    seen: set[str] = set()
    for raw_u, origin in candidates:
        safe = _is_safe_image_url(raw_u, base_url, skip_dns_validation=skip_dns_validation)
        if not safe or safe in seen:
            continue
        seen.add(safe)
        gallery.append({
            "url": safe,
            "source_url": base_url,
            "source_title": source_title[:200],
            "origin": origin,
        })
        if len(gallery) >= 6:
            break
    return gallery


def _is_blocked_ip(ip_str: str) -> bool:
    ip = ipaddress.ip_address(ip_str)
    # Explicitly unwrap IPv4-mapped IPv6 addresses (e.g. ::ffff:127.0.0.1, ::ffff:169.254.169.254)
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    # Block RFC6598 carrier-grade NAT (100.64.0.0/10) as well as standard private/internal ranges
    if isinstance(ip, ipaddress.IPv4Address):
        if ip in ipaddress.ip_network("100.64.0.0/10"):
            return True
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def _try_parse_obfuscated_ipv4(hostname: str) -> Optional[str]:
    """
    Detect decimal (2130706433), hex (0x7f000001), octal (0177.0.0.1), or short-form (127.1)
    IPv4 notations using OS-consistent inet_aton / integer parsing.
    """
    h = hostname.strip()
    if not h:
        return None
    # Pure integer decimal or hex
    try:
        if h.lower().startswith("0x"):
            val = int(h, 16)
            if 0 <= val <= 0xFFFFFFFF:
                return str(ipaddress.IPv4Address(val))
        elif h.isdigit():
            val = int(h, 10)
            if 0 <= val <= 0xFFFFFFFF:
                return str(ipaddress.IPv4Address(val))
    except ValueError:
        pass
    # Dotted octal / hex / short-form IPv4
    if all(part and all(c in "0123456789abcdefABCDEFxX" for c in part) for part in h.split(".")):
        try:
            packed = socket.inet_aton(h)
            return socket.inet_ntoa(packed)
        except OSError:
            pass
    return None


def validate_url_safety(url: str) -> str:
    """Validate URL scheme, hostname, obfuscated IPv4/IPv6 forms, and resolved IPs against private ranges."""
    cleaned = url.strip()
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        raise UnsafeURLError(f"Only http and https URLs are allowed (got '{parsed.scheme}').")
    hostname = parsed.hostname
    if not hostname:
        raise UnsafeURLError("URL is missing a valid hostname.")
    if hostname.lower() in BLOCKED_HOSTNAMES or hostname.lower().endswith(".local"):
        raise UnsafeURLError(f"Hostname '{hostname}' is blocked for security reasons.")

    # Direct IP literal check (IPv4 & IPv6 including ::ffff:...)
    try:
        ipaddress.ip_address(hostname)
    except ValueError:
        # Check obfuscated IPv4 notations (decimal, hex, octal, short-form)
        obf_ip = _try_parse_obfuscated_ipv4(hostname)
        if obf_ip is not None:
            if _is_blocked_ip(obf_ip):
                raise UnsafeURLError(
                    f"Obfuscated address '{hostname}' resolves to blocked private/internal IP '{obf_ip}'."
                )
            return cleaned
    else:
        if _is_blocked_ip(hostname):
            raise UnsafeURLError(f"Access to private or internal IP '{hostname}' is blocked.")
        return cleaned

    try:
        addr_info = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
    except socket.gaierror as exc:
        raise URLFetchError(f"Could not resolve hostname '{hostname}': {exc}") from exc

    resolved_ips = {info[4][0] for info in addr_info if info[4]}
    if not resolved_ips:
        raise URLFetchError(f"Hostname '{hostname}' resolved to no IP addresses.")
    for ip_str in resolved_ips:
        try:
            ipaddress.ip_address(ip_str)
        except ValueError as exc:
            raise UnsafeURLError(f"Invalid resolved IP '{ip_str}'.") from exc
        if _is_blocked_ip(ip_str):
            raise UnsafeURLError(
                f"Hostname '{hostname}' resolves to blocked private/internal IP '{ip_str}'."
            )

    return cleaned


def _extract_html_text_and_meta(
    html: str,
    fallback_title: str,
    base_url: str = "",
    skip_dns_validation: bool = False,
) -> tuple[str, str, Optional[str], List[Dict[str, str]]]:
    soup = BeautifulSoup(html, "html.parser")
    title = fallback_title
    if soup.title and soup.title.string:
        title = soup.title.string.strip() or fallback_title

    pub_date: Optional[str] = None
    for attr_name in (
        ("property", "article:published_time"),
        ("property", "og:updated_time"),
        ("name", "date"),
        ("name", "pubdate"),
        ("name", "publish-date"),
        ("itemprop", "datePublished"),
    ):
        tag = soup.find("meta", attrs={attr_name[0]: attr_name[1]})
        if tag and tag.get("content"):
            pub_date = str(tag["content"]).strip()
            break

    jsonld_images, structured_lines = _collect_jsonld_product_data(soup)
    gallery = (
        _extract_product_images(soup, base_url or fallback_title, title, jsonld_images, skip_dns_validation)
        if (base_url or fallback_title.startswith("http"))
        else []
    )

    for tag in soup(["script", "style", "noscript", "svg", "iframe", "header", "footer", "nav"]):
        tag.decompose()

    text = soup.get_text(separator="\n")
    lines = [line.strip() for line in text.splitlines()]
    cleaned_lines = [line for line in lines if line]
    existing_blob = "\n".join(cleaned_lines).lower()
    for sline in structured_lines:
        label_part = sline.split(":", 1)[0].lower() + ":"
        if label_part not in existing_blob:
            cleaned_lines.insert(0, sline)
            existing_blob += "\n" + sline.lower()
    return title, "\n".join(cleaned_lines), pub_date, gallery


def fetch_url_safely(
    url: str,
    timeout_seconds: Optional[float] = None,
    max_bytes: Optional[int] = None,
    transport: Optional[httpx.BaseTransport] = None,
    skip_dns_validation: bool = False,
) -> FetchedURLDocument:
    """Fetch a public HTTP/HTTPS URL with timeout, byte cap, redirect validation, and SSRF protection."""
    timeout = timeout_seconds if timeout_seconds is not None else settings.url_fetch_timeout_seconds
    cap = max_bytes if max_bytes is not None else settings.max_url_fetch_bytes

    current_url = url.strip()
    if not skip_dns_validation:
        current_url = validate_url_safety(current_url)

    headers = {
        "User-Agent": "VERIXA-Verifier/1.0 (Product Information Verification Tool)",
        "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.1",
    }

    with httpx.Client(timeout=timeout, follow_redirects=False, transport=transport) as client:
        for _hop in range(MAX_REDIRECTS + 1):
            try:
                with client.stream("GET", current_url, headers=headers) as response:
                    if response.status_code in (301, 302, 303, 307, 308):
                        location = response.headers.get("location")
                        if not location:
                            raise URLFetchError(f"Redirect ({response.status_code}) missing Location header.")
                        next_url = urljoin(current_url, location)
                        if not skip_dns_validation:
                            next_url = validate_url_safety(next_url)
                        current_url = next_url
                        continue

                    if response.status_code >= 400:
                        raise URLFetchError(
                            f"HTTP {response.status_code} error when fetching {current_url}."
                        )

                    content_length = response.headers.get("content-length")
                    if content_length and content_length.isdigit() and int(content_length) > cap:
                        raise URLFetchError(
                            f"Response size exceeds the {cap // (1024 * 1024)} MB safety limit."
                        )

                    content_type = (response.headers.get("content-type") or "text/html").split(";")[0].strip().lower()
                    if content_type not in ("text/html", "application/xhtml+xml", "text/plain", "application/json"):
                        raise URLFetchError(
                            f"Unsupported content type '{content_type}' from URL."
                        )

                    chunks = bytearray()
                    for chunk in response.iter_bytes():
                        chunks.extend(chunk)
                        if len(chunks) > cap:
                            raise URLFetchError(
                                f"Response body exceeded the {cap // (1024 * 1024)} MB safety limit."
                            )

                    charset = response.encoding or "utf-8"
                    try:
                        decoded = chunks.decode(charset, errors="replace")
                    except LookupError:
                        decoded = chunks.decode("utf-8", errors="replace")

                    gallery: List[Dict[str, str]] = []
                    if "html" in content_type:
                        title, raw_text, pub_date, gallery = _extract_html_text_and_meta(
                            decoded,
                            current_url,
                            base_url=current_url,
                            skip_dns_validation=skip_dns_validation,
                        )
                    else:
                        title = current_url
                        raw_text = decoded.strip()
                        pub_date = None

                    if not raw_text:
                        raise URLFetchError("Fetched URL contained no readable text content.")

                    return FetchedURLDocument(
                        url=url,
                        final_url=current_url,
                        title=title[:255],
                        raw_text=raw_text,
                        published_date_meta=pub_date,
                        content_type=content_type,
                        primary_image_url=gallery[0]["url"] if gallery else None,
                        gallery_images=gallery,
                    )
            except (UnsafeURLError, URLFetchError):
                raise
            except httpx.TimeoutException as exc:
                raise URLFetchError(f"Request timed out after {timeout}s.") from exc
            except httpx.RequestError as exc:
                raise URLFetchError(f"Network error while fetching URL: {exc}") from exc

    raise URLFetchError(f"Exceeded maximum redirects ({MAX_REDIRECTS}).")
