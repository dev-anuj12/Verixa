from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import auth, models
from app.config import DEFAULT_FEATURE_FLAGS, settings
from app.database import get_db
from app.routes import _build_analysis_detail
from app.services.explore_service import (
    compare_explore_listings,
    explore_search,
    get_explore_product_detail,
)
from app.services.pipeline import run_analysis_pipeline
from app.services.product_report_service import build_provenance_layers
from app.services.shopping_source_adapters import get_all_adapters

router = APIRouter(prefix="/api/explore", tags=["explore"])


def _require_explore_flag(db: Session) -> None:
    row = db.get(models.AppSettings, 1)
    flags = dict(DEFAULT_FEATURE_FLAGS)
    if row and row.feature_flags_json:
        flags.update(row.feature_flags_json)
    if not flags.get("FEATURE_EXPLORE", True):
        raise HTTPException(
            status_code=503,
            detail="Feature 'FEATURE_EXPLORE' is currently disabled in Settings.",
        )


class ExploreCompareRequest(BaseModel):
    listing_ids: List[int] = Field(..., min_length=2, max_length=4)


class ExploreVerifyRequest(BaseModel):
    listing_ids: List[int] = Field(..., min_length=1, max_length=4)
    category: str = Field(default="laptop", max_length=64)
    manufacturer_url: Optional[str] = Field(default=None, max_length=1024)


@router.get("/sources")
def explore_sources(
    db: Session = Depends(get_db),
    _current_user: models.User = Depends(auth.get_current_user),
):
    _require_explore_flag(db)
    sources = []
    for adapter in get_all_adapters():
        cov = adapter.availability()
        sources.append(
            {
                "platform": cov.platform,
                "display_name": cov.display_name,
                "available": cov.available,
                "status": cov.status,
                "message": cov.message,
                "required_env_vars": cov.required_env_vars,
            }
        )
    sources.append(
        {
            "platform": "direct_urls",
            "display_name": "Official Manufacturer & Permitted Retailer URLs",
            "available": True,
            "status": "ready",
            "message": "Fetch live product specs, pricing, and images from permitted HTTP/HTTPS URLs.",
            "required_env_vars": [],
        }
    )
    return {"sources": sources}


@router.get("/search")
def search_explore(
    q: str = Query(..., min_length=2, max_length=500),
    category: Optional[str] = Query(default="all", max_length=64),
    brand: Optional[str] = Query(default=None, max_length=120),
    min_price: Optional[float] = Query(default=None, ge=0, le=10_000_000),
    max_price: Optional[float] = Query(default=None, ge=0, le=10_000_000),
    retailer: Optional[str] = Query(default=None, max_length=120),
    availability: Optional[str] = Query(default=None, max_length=64),
    sort: str = Query(default="relevance", max_length=32),
    direct_urls: Optional[str] = Query(default=None, max_length=2000),
    include_demo: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    _require_explore_flag(db)
    urls = [u.strip() for u in (direct_urls or "").split(",") if u.strip()][:6]
    return explore_search(
        db=db,
        owner_id=current_user.id,
        query=q,
        category=category,
        brand=brand,
        min_price=min_price,
        max_price=max_price,
        retailer=retailer,
        availability=availability,
        sort=sort,
        direct_urls=urls,
        include_demo=include_demo,
    )


@router.get("/product/{listing_id}")
def get_explore_product(
    listing_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    _require_explore_flag(db)
    detail = get_explore_product_detail(db, current_user.id, listing_id)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"Explore listing #{listing_id} not found.")
    return detail


@router.post("/compare")
def compare_explore(
    payload: ExploreCompareRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    _require_explore_flag(db)
    try:
        return compare_explore_listings(db, current_user.id, payload.listing_ids)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/verify", status_code=201)
def verify_from_explore(
    payload: ExploreVerifyRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user),
):
    """Run the full existing VERIXA verification pipeline on selected Explore listing(s)."""
    _require_explore_flag(db)
    listings = (
        db.query(models.ShoppingListing)
        .filter(
            models.ShoppingListing.id.in_(payload.listing_ids),
            models.ShoppingListing.owner_id == current_user.id,
        )
        .all()
    )
    if len(listings) != len(payload.listing_ids):
        raise HTTPException(status_code=404, detail="One or more requested listings not found.")

    primary = listings[0]
    is_demo = any(l.is_demo for l in listings)
    cat = payload.category if payload.category in ("laptop", "smartphone", "other") else "laptop"

    product = models.Product(
        owner_id=current_user.id,
        name=primary.title[:255],
        brand=primary.brand,
        model_number=primary.model_number or primary.sku,
        category=cat,
        primary_image_url=primary.image_url,
        primary_image_attribution=f"{primary.platform}" if primary.image_url else None,
        gallery_images_json=[
            {
                "url": primary.image_url,
                "source_url": primary.product_url,
                "source_title": primary.platform,
                "origin": "explore_listing",
            }
        ]
        if primary.image_url
        else None,
        price_display=f"INR {int(primary.price_inr):,}" if primary.price_inr is not None else None,
        colour=primary.colour,
        region_variant=primary.region_variant,
        is_sample=is_demo,
    )
    db.add(product)
    db.flush()

    app_settings = db.get(models.AppSettings, 1)
    threshold = app_settings.freshness_threshold_days if app_settings else settings.default_freshness_days

    analysis = models.AnalysisHistory(
        owner_id=current_user.id,
        product_id=product.id,
        status="queued",
        mode="gemini" if settings.has_gemini_key else "local_demo",
        is_sample=is_demo,
        progress_message="Queued from Explore...",
        freshness_threshold_days=threshold,
    )
    db.add(analysis)
    db.flush()

    for l in listings:
        if l.product_url and not l.is_demo:
            db.add(
                models.Source(
                    product_id=product.id,
                    analysis_id=analysis.id,
                    source_type="url",
                    title=f"{l.platform} — {l.title[:60]}",
                    url=l.product_url,
                    raw_text=l.raw_text,
                    fetch_status="pending",
                    reliability_category="Seller",
                    is_sample=l.is_demo,
                )
            )
        else:
            db.add(
                models.Source(
                    product_id=product.id,
                    analysis_id=analysis.id,
                    source_type="manual",
                    title=f"{l.platform} Listing ({'DEMO DATA' if l.is_demo else 'Retrieved'})",
                    url=l.product_url,
                    raw_text=l.raw_text,
                    fetch_status="ok",
                    reliability_category="Seller",
                    is_sample=l.is_demo,
                )
            )

    if payload.manufacturer_url and payload.manufacturer_url.strip():
        db.add(
            models.Source(
                product_id=product.id,
                analysis_id=analysis.id,
                source_type="url",
                title="Official Manufacturer Source",
                url=payload.manufacturer_url.strip(),
                fetch_status="pending",
                reliability_category="Manufacturer",
                is_sample=False,
            )
        )

    db.commit()
    run_analysis_pipeline(analysis.id, is_rerun=False)
    db.expire_all()
    detail = _build_analysis_detail(db, analysis.id, current_user.id)
    out = detail.model_dump()
    out["provenance_layers"] = build_provenance_layers(detail)
    return out
