from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from app.core.security import get_demo_user_id
from app.db.database import get_db
from app.services.analytics_service import (
    compute_summary_for_range,
    get_daily_analytics,
    get_gig_worker_overview,
    get_monthly_analytics,
    get_weekly_analytics,
)

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/daily")
def daily_analytics(
    target_date: str | None = Query(default=None),
    db: Database = Depends(get_db),
    user_id: str = Depends(get_demo_user_id),
):
    d = date.fromisoformat(target_date) if target_date else None
    return get_daily_analytics(db, user_id, d)


@router.get("/weekly")
def weekly_analytics(
    end_date: str | None = Query(default=None),
    db: Database = Depends(get_db),
    user_id: str = Depends(get_demo_user_id),
):
    d = date.fromisoformat(end_date) if end_date else None
    return get_weekly_analytics(db, user_id, d)


@router.get("/monthly")
def monthly_analytics(
    end_date: str | None = Query(default=None),
    db: Database = Depends(get_db),
    user_id: str = Depends(get_demo_user_id),
):
    d = date.fromisoformat(end_date) if end_date else None
    return get_monthly_analytics(db, user_id, d)


@router.get("/range")
def range_analytics(
    start_date: str = Query(...),
    end_date: str = Query(...),
    db: Database = Depends(get_db),
    user_id: str = Depends(get_demo_user_id),
):
    return compute_summary_for_range(db, user_id, date.fromisoformat(start_date), date.fromisoformat(end_date))


@router.get("/gig-overview")
def gig_worker_overview(
    end_date: str | None = Query(default=None),
    db: Database = Depends(get_db),
    user_id: str = Depends(get_demo_user_id),
):
    d = date.fromisoformat(end_date) if end_date else None
    return get_gig_worker_overview(db, user_id, d)
