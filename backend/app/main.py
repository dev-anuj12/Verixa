from __future__ import annotations

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.config import UPLOAD_DIR, settings, validate_startup_config
from app.database import SessionLocal, init_db
from app.routes import router as api_router
from app.routes_v2 import router as api_v2_router
from app.routes_v3 import router as api_v3_router
from app.exploration_routes import router as explore_router
from app.schemas import HealthResponse

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("verixa")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    init_db()
    # Pass 2 fix: mark any orphaned in-progress jobs left behind by a prior crash/restart as failed
    from app import models
    with SessionLocal() as db:
        stuck = (
            db.query(models.AnalysisHistory)
            .filter(models.AnalysisHistory.status.in_(("queued", "collecting", "extracting", "verifying")))
            .all()
        )
        for row in stuck:
            row.status = "failed"
            row.error_message = "Verification interrupted by server restart. Click Re-run to try again."
            row.progress_message = "Interrupted."
        if stuck:
            db.commit()
            logger.warning("Recovered %d stuck analysis job(s) on startup.", len(stuck))
    for w in validate_startup_config(settings):
        logger.warning("Config check: %s", w)
    logger.info(
        "VERIXA backend started (mode=%s, model=%s)",
        "gemini" if settings.has_gemini_key else "local_demo",
        settings.gemini_model,
    )
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="VERIXA API",
        description="Evidence-based product information verifier.",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=["X-Total-Count"],
    )

    @app.middleware("http")
    async def security_headers_middleware(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(_request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=422,
            content={
                "error": "Validation error",
                "detail": str(exc.errors()[0].get("msg")) if exc.errors() else "Invalid request payload",
                "code": "VALIDATION_ERROR",
            },
        )

    @app.exception_handler(Exception)
    async def generic_exception_handler(_request: Request, exc: Exception):
        logger.exception("Unhandled exception: %s", exc)
        return JSONResponse(
            status_code=500,
            content={
                "error": "Internal server error",
                "detail": "An unexpected error occurred while processing the request.",
                "code": "INTERNAL_ERROR",
            },
        )

    @app.get("/api/health", response_model=HealthResponse, tags=["system"])
    def health_check():
        db_status = "ok"
        try:
            with SessionLocal() as db:
                db.execute(text("SELECT 1"))
        except Exception:
            db_status = "error"
        return HealthResponse(
            status="ok" if db_status == "ok" else "degraded",
            mode="gemini" if settings.has_gemini_key else "local_demo",
            gemini_configured=settings.has_gemini_key,
            gemini_model=settings.gemini_model if settings.has_gemini_key else None,
            database=db_status,
        )

    app.include_router(api_router)
    app.include_router(api_v2_router)
    app.include_router(api_v3_router)
    app.include_router(explore_router)

    return app


app = create_app()
