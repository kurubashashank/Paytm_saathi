from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from app.core.security import get_current_user_id
from app.db.database import get_db
from app.services.insurance_service import recommend_insurance

router = APIRouter(prefix="/insurance", tags=["Insurance Fit (RBI & IRDAI Aligned)"])


@router.get("/recommendations")
def get_insurance_recommendations(
    monthly_savings: float | None = Query(default=None, ge=0, le=5000000),
    age: int | None = Query(default=None, ge=18, le=80),
    has_dependents: bool = Query(default=True),
    db: Database = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
):
    return recommend_insurance(
        db=db,
        user_id=user_id,
        monthly_savings_override=monthly_savings,
        age=age,
        has_dependents=has_dependents,
    )
