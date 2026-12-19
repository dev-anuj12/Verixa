from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import auth, models
from app.config import settings
from app.main import create_app
from app.services.file_parser import parse_docx
from app.services.url_fetcher import UnsafeURLError, validate_url_safety


@pytest.fixture()
def sec_env(tmp_path: Path, monkeypatch):
    test_db = tmp_path / "sec_audit.db"
    from app import database as db_mod
    from app.services import pipeline as pipe_mod

    test_engine = db_mod._make_engine(f"sqlite:///{test_db.as_posix()}")
    TestSession = db_mod.sessionmaker(autocommit=False, autoflush=False, bind=test_engine, future=True)
    monkeypatch.setattr(db_mod, "engine", test_engine)
    monkeypatch.setattr(db_mod, "SessionLocal", TestSession)
    monkeypatch.setattr(pipe_mod, "SessionLocal", TestSession)
    monkeypatch.setattr(settings, "gemini_api_key", "")
    db_mod.init_db(test_engine, TestSession)

    app = create_app()
    with TestClient(app) as c:
        yield c, TestSession


def _reg(client: TestClient, email: str, pw: str, name: str) -> dict[str, str]:
    r = client.post("/api/auth/register", json={"email": email, "password": pw, "full_name": name})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_sec01_jwt_alg_none_and_tampered_rejected():
    """Forged 'none' algorithm JWT MUST be rejected."""
    import base64, json
    header = base64.urlsafe_b64encode(json.dumps({"alg": "none", "typ": "JWT"}).encode()).rstrip(b"=").decode()
    payload = base64.urlsafe_b64encode(json.dumps({"sub": "1", "exp": 9999999999}).encode()).rstrip(b"=").decode()
    forged = f"{header}.{payload}."
    with pytest.raises(Exception):
        auth.decode_access_token(forged)


def test_sec01_login_rate_limit_blocks_bruteforce(sec_env):
    """Repeated failed login attempts must trigger HTTP 429 rate limiting."""
    client, _ = sec_env
    _reg(client, "victim@example.com", "strongpassword123", "Victim")
    statuses = []
    for _ in range(12):
        r = client.post("/api/auth/login", json={"email": "victim@example.com", "password": "wrong"})
        statuses.append(r.status_code)
    assert 429 in statuses, f"Expected 429 rate limit on repeated failed logins, got {statuses}"


def test_sec01_query_token_rejected_on_api_endpoints(sec_env):
    """JWT in URL query string (?token=) leaks tokens in logs and must NOT be accepted."""
    client, _ = sec_env
    tok = client.post("/api/auth/demo").json()["access_token"]
    r = client.get(f"/api/history?token={tok}")
    assert r.status_code == 401, f"Expected query-string token to be rejected, got {r.status_code}"


def test_sec01_idor_across_every_endpoint(sec_env):
    """User B MUST get 404/403 on EVERY resource belonging to User A."""
    client, _ = sec_env
    hdr_a = _reg(client, "usera@example.com", "passwordA123", "User A")
    hdr_b = _reg(client, "userb@example.com", "passwordB123", "User B")

    loaded = client.post("/api/samples/load", headers=hdr_a).json()
    aero = next(x for x in loaded if "Aero 14" in x["product_name"])
    aid, pid = aero["id"], aero["product_id"]

    certs = client.get(f"/api/analyses/{aid}/certifications", headers=hdr_a).json()["items"]
    cid = certs[0]["id"]
    snaps = client.get(f"/api/products/{pid}/snapshots", headers=hdr_a).json()["items"]
    s1, s2 = snaps[1]["id"], snaps[0]["id"]
    vault_items = client.get("/api/vault", headers=hdr_a).json()["items"]
    vid = vault_items[0]["id"]

    # Every read/write/download/delete endpoint must deny User B
    endpoints = [
        ("GET", f"/api/history/{aid}"),
        ("DELETE", f"/api/history/{aid}"),
        ("POST", "/api/verify", {"analysis_id": aid}),
        ("GET", f"/api/report/{aid}"),
        ("GET", f"/api/analyses/{aid}/identity"),
        ("GET", f"/api/products/{pid}/snapshots"),
        ("GET", f"/api/products/{pid}/snapshots/diff?from={s1}&to={s2}"),
        ("GET", f"/api/analyses/{aid}/conditions"),
        ("GET", f"/api/analyses/{aid}/network"),
        ("GET", f"/api/analyses/{aid}/limitations"),
        ("GET", f"/api/analyses/{aid}/certifications"),
        ("POST", f"/api/certifications/{cid}/manual-record", {"cert_number": "R-41098234"}),
        ("GET", f"/api/analyses/{aid}/complaints"),
        ("GET", f"/api/analyses/{aid}/steps"),
        ("GET", f"/api/vault/{vid}/download"),
        ("DELETE", f"/api/vault/{vid}"),
    ]
    for entry in endpoints:
        method, path = entry[0], entry[1]
        json_body = entry[2] if len(entry) > 2 else None
        resp = client.request(method, path, headers=hdr_b, json=json_body)
        assert resp.status_code in (403, 404), f"IDOR LEAK on {method} {path}: got {resp.status_code}"

    # Verify User A's analysis still exists intact
    assert client.get(f"/api/history/{aid}", headers=hdr_a).status_code == 200


@pytest.mark.parametrize(
    "ssrf_url",
    [
        "http://2130706433/",            # decimal 127.0.0.1
        "http://0x7f000001/",            # hex 127.0.0.1
        "http://0177.0.0.1/",            # octal 127.0.0.1
        "http://127.1/",                 # short-form loopback
        "http://[::1]/",                 # IPv6 loopback
        "http://[::ffff:127.0.0.1]/",    # IPv4-mapped IPv6 loopback
        "http://[::ffff:169.254.169.254]/latest/meta-data/",  # IPv4-mapped metadata
        "http://0.0.0.0/",               # unspecified
    ],
)
def test_sec02_ssrf_blocks_obfuscated_and_ipv6_addresses(ssrf_url: str):
    with pytest.raises(UnsafeURLError):
        validate_url_safety(ssrf_url)


def test_sec03_docx_zip_bomb_rejected(tmp_path: Path):
    """DOCX whose uncompressed XML exceeds safe decompression ratio/size cap MUST be rejected."""
    bomb_path = tmp_path / "bomb.docx"
    with zipfile.ZipFile(bomb_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        # Write 60 MB of repetitive zeros compressed down to a few KB
        zf.writestr("word/document.xml", "<w:document>" + ("A" * (60 * 1024 * 1024)) + "</w:document>")
    with pytest.raises(ValueError, match="size|bomb|limit|exceed"):
        parse_docx(bomb_path)


def test_sec03_vault_download_forces_safe_content_type_and_nosniff(sec_env):
    """Uploading HTML disguised as .txt must be downloaded as text/plain attachment with nosniff."""
    client, _ = sec_env
    hdr = _reg(client, "safe@example.com", "password123", "Safe")
    up = client.post(
        "/api/vault",
        headers=hdr,
        data={"title": "Tricky HTML", "item_type": "other"},
        files={"file": ("evil.html.txt", b"<script>alert(1)</script>", "text/html")},
    )
    assert up.status_code == 201
    vid = up.json()["id"]

    dl = client.get(f"/api/vault/{vid}/download", headers=hdr)
    assert dl.status_code == 200
    assert dl.headers.get("x-content-type-options") == "nosniff"
    assert "text/html" not in (dl.headers.get("content-type") or "").lower()
    assert "attachment" in (dl.headers.get("content-disposition") or "").lower()


def test_sec04_security_headers_present(sec_env):
    client, _ = sec_env
    r = client.get("/api/health")
    assert r.headers.get("x-content-type-options") == "nosniff"
    assert r.headers.get("x-frame-options") == "DENY"
    assert r.headers.get("referrer-policy") == "no-referrer"
