from __future__ import annotations

import logging
from typing import Generator

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import DEFAULT_FEATURE_FLAGS, settings

logger = logging.getLogger("verixa.db")


def _make_engine(database_url: str) -> Engine:
    if database_url.startswith("postgres://"):
        database_url = "postgresql://" + database_url[len("postgres://") :]
    if (
        database_url.startswith("postgresql://")
        and ".render.com" in database_url
        and "sslmode=" not in database_url
    ):
        sep = "&" if "?" in database_url else "?"
        database_url = f"{database_url}{sep}sslmode=require"
    connect_args = {}
    engine_kwargs: dict = {"future": True, "pool_pre_ping": True}
    if database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    engine = create_engine(database_url, connect_args=connect_args, **engine_kwargs)

    if database_url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


engine = _make_engine(settings.database_url)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _apply_additive_migrations(target_engine: Engine) -> None:
    """Safely add new v2 columns to existing tables without dropping or rewriting data."""
    insp = inspect(target_engine)
    existing_tables = set(insp.get_table_names())

    additions: dict[str, list[tuple[str, str]]] = {
        "app_settings": [
            ("min_review_count", "INTEGER NOT NULL DEFAULT 5"),
            ("feature_flags_json", "JSON"),
        ],
        "products": [
            ("owner_id", "INTEGER"),
            ("primary_image_url", "VARCHAR(1024)"),
            ("primary_image_attribution", "VARCHAR(512)"),
            ("gallery_images_json", "JSON"),
            ("price_display", "VARCHAR(120)"),
            ("colour", "VARCHAR(120)"),
            ("region_variant", "VARCHAR(120)"),
        ],
        "analysis_history": [
            ("owner_id", "INTEGER"),
        ],
        "comparisons": [
            ("owner_id", "INTEGER"),
        ],
        "sources": [
            ("sha256_hash", "VARCHAR(64)"),
            ("mime_type", "VARCHAR(120)"),
            ("size_bytes", "INTEGER"),
            ("uploaded_at", "TIMESTAMP" if not target_engine.dialect.name.startswith("sqlite") else "DATETIME"),
        ],
    }

    with target_engine.begin() as conn:
        for table, cols in additions.items():
            if table not in existing_tables:
                continue
            existing_cols = {c["name"] for c in insp.get_columns(table)}
            for col_name, col_ddl in cols:
                if col_name not in existing_cols:
                    logger.info("Additive migration: adding %s.%s", table, col_name)
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_ddl}"))


def init_db(target_engine: Engine | None = None, target_session_maker=None) -> None:
    import time
    from sqlalchemy.exc import OperationalError
    from app import auth, models  # noqa: F401

    eng = target_engine or engine
    sess_cls = target_session_maker or SessionLocal

    last_exc: Exception | None = None
    for attempt in range(3):
        try:
            Base.metadata.create_all(bind=eng)
            _apply_additive_migrations(eng)
            last_exc = None
            break
        except OperationalError as exc:
            last_exc = exc
            logger.warning("Database init attempt %d/3 failed (%s); retrying...", attempt + 1, exc)
            time.sleep(2)
    if last_exc is not None:
        raise last_exc

    with sess_cls() as db:
        demo = auth.ensure_demo_user(db)

        # Backfill any pre-v2 unowned rows to the seeded demo user (additive only)
        db.query(models.Product).filter(models.Product.owner_id.is_(None)).update(
            {"owner_id": demo.id}, synchronize_session=False
        )
        db.query(models.AnalysisHistory).filter(models.AnalysisHistory.owner_id.is_(None)).update(
            {"owner_id": demo.id}, synchronize_session=False
        )
        db.query(models.Comparison).filter(models.Comparison.owner_id.is_(None)).update(
            {"owner_id": demo.id}, synchronize_session=False
        )

        existing = db.get(models.AppSettings, 1)
        if existing is None:
            db.add(
                models.AppSettings(
                    id=1,
                    freshness_threshold_days=settings.default_freshness_days,
                    min_review_count=settings.default_min_review_count,
                    feature_flags_json=dict(DEFAULT_FEATURE_FLAGS),
                )
            )
        else:
            merged_flags = dict(DEFAULT_FEATURE_FLAGS)
            if existing.feature_flags_json:
                merged_flags.update(existing.feature_flags_json)
            existing.feature_flags_json = merged_flags
            if not existing.min_review_count:
                existing.min_review_count = settings.default_min_review_count
        db.commit()
