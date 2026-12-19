from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import threading
import time
from collections import defaultdict
from typing import Any, Optional

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import BACKEND_DIR, settings
from app.database import get_db

DEMO_EMAIL = "demo@verixa.local"
DEMO_PASSWORD = "verixa-demo-2026"
DEMO_NAME = "Demo Judge"

_JWT_SECRET_FILE = BACKEND_DIR / ".jwt_secret"

# Thread-safe in-memory login rate limiter (brute-force protection)
_RATE_LOCK = threading.Lock()
_FAILED_LOGINS: dict[str, list[float]] = defaultdict(list)
LOGIN_MAX_ATTEMPTS = 5
LOGIN_WINDOW_SECONDS = 300  # 5 minutes


def check_login_rate_limit(key: str) -> None:
    now = time.time()
    cutoff = now - LOGIN_WINDOW_SECONDS
    with _RATE_LOCK:
        attempts = [t for t in _FAILED_LOGINS.get(key, []) if t > cutoff]
        _FAILED_LOGINS[key] = attempts
        if len(attempts) >= LOGIN_MAX_ATTEMPTS:
            retry_after = max(1, int(LOGIN_WINDOW_SECONDS - (now - attempts[0])))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Too many failed login attempts. Try again in {retry_after} seconds.",
                headers={"Retry-After": str(retry_after)},
            )


def record_failed_login(key: str) -> None:
    now = time.time()
    with _RATE_LOCK:
        _FAILED_LOGINS[key].append(now)


def clear_failed_logins(key: str) -> None:
    with _RATE_LOCK:
        _FAILED_LOGINS.pop(key, None)


def _get_jwt_secret() -> str:
    if settings.secret_key and settings.secret_key.strip():
        if len(settings.secret_key.strip()) < 32:
            raise RuntimeError("SECRET_KEY must be at least 32 characters long.")
        return settings.secret_key.strip()
    if settings.is_production:
        raise RuntimeError("SECRET_KEY environment variable MUST be set in production.")
    if _JWT_SECRET_FILE.exists():
        val = _JWT_SECRET_FILE.read_text(encoding="utf-8").strip()
        if len(val) >= 32:
            return val
    generated = secrets.token_urlsafe(48)
    try:
        _JWT_SECRET_FILE.write_text(generated, encoding="utf-8")
    except OSError:
        pass
    return generated


def hash_password(password: str, salt: Optional[str] = None) -> str:
    use_salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), use_salt.encode("utf-8"), 200_000)
    return f"pbkdf2_sha256${use_salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, salt, hex_digest = stored_hash.split("$", 2)
        if algo != "pbkdf2_sha256":
            return False
        candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 200_000).hex()
        return hmac.compare_digest(candidate, hex_digest)
    except Exception:
        return False


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    pad = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + pad)


def create_access_token(user_id: int, email: str, expires_seconds: int = 60 * 60 * 24) -> str:
    header = {"alg": "HS256", "typ": "JWT"}
    now = int(time.time())
    payload = {"sub": str(user_id), "email": email, "iat": now, "exp": now + expires_seconds}
    h_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    p_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{h_b64}.{p_b64}".encode("ascii")
    sig = hmac.new(_get_jwt_secret().encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{h_b64}.{p_b64}.{_b64url_encode(sig)}"


def decode_access_token(token: str) -> dict[str, Any]:
    try:
        parts = token.split(".")
        if len(parts) != 3:
            raise ValueError("Invalid token format")
        h_b64, p_b64, s_b64 = parts
        header = json.loads(_b64url_decode(h_b64).decode("utf-8"))
        # Strictly enforce HS256 algorithm (prevents alg:none / algorithm confusion)
        if header.get("alg") != "HS256":
            raise ValueError("Unsupported token algorithm")
        signing_input = f"{h_b64}.{p_b64}".encode("ascii")
        expected_sig = hmac.new(_get_jwt_secret().encode("utf-8"), signing_input, hashlib.sha256).digest()
        actual_sig = _b64url_decode(s_b64)
        if not hmac.compare_digest(expected_sig, actual_sig):
            raise ValueError("Invalid token signature")
        payload = json.loads(_b64url_decode(p_b64).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            raise ValueError("Token expired")
        return payload
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        ) from exc


def extract_token_from_request(request: Request) -> Optional[str]:
    # Strictly Authorization header only (never accept tokens in URL query strings)
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    return None


def get_current_user(request: Request, db: Session = Depends(get_db)):
    from app import models

    token = extract_token_from_request(request)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Sign in or continue as Demo User.",
        )
    payload = decode_access_token(token)
    try:
        user_id = int(payload["sub"])
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Malformed token subject.") from exc

    user = db.get(models.User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account no longer exists.")
    return user


def ensure_demo_user(db: Session):
    from app import models

    demo = db.query(models.User).filter(models.User.email == DEMO_EMAIL).first()
    if demo is None:
        demo = models.User(
            email=DEMO_EMAIL,
            full_name=DEMO_NAME,
            password_hash=hash_password(DEMO_PASSWORD),
            is_demo=True,
        )
        db.add(demo)
        db.commit()
        db.refresh(demo)
    return demo


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
