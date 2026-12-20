from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pymongo.database import Database

from app.core.security import get_demo_user_id
from app.db.database import get_db
from app.schemas import GrievanceCreateRequest, GrievanceOut, GrievanceUpdateRequest
from app.services.grievance_service import create_grievance_draft, list_grievances, update_grievance

router = APIRouter(prefix="/grievances", tags=["Grievances"])


@router.post("", response_model=GrievanceOut)
def create_grievance(
    payload: GrievanceCreateRequest,
    db: Database = Depends(get_db),
    user_id: str = Depends(get_demo_user_id),
):
    try:
        doc = create_grievance_draft(
            db=db,
            user_id=user_id,
            category=payload.category,
            user_statement=payload.user_statement,
            transaction_id=payload.transaction_id,
            evidence_notes=payload.evidence_notes,
        )
        return GrievanceOut(**doc)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("", response_model=list[GrievanceOut])
def get_grievances(
    db: Database = Depends(get_db),
    user_id: str = Depends(get_demo_user_id),
):
    return [GrievanceOut(**g) for g in list_grievances(db, user_id)]


@router.get("/{case_id}", response_model=GrievanceOut)
def get_grievance(
    case_id: str,
    db: Database = Depends(get_db),
    user_id: str = Depends(get_demo_user_id),
):
    g = db["grievances"].find_one({"case_id": case_id, "user_id": user_id})
    if not g:
        raise HTTPException(status_code=404, detail="Grievance case not found.")
    return GrievanceOut(**g)


@router.post("/{case_id}/update", response_model=GrievanceOut)
def update_grievance_case(
    case_id: str,
    payload: GrievanceUpdateRequest,
    db: Database = Depends(get_db),
    user_id: str = Depends(get_demo_user_id),
):
    try:
        return GrievanceOut(**update_grievance(db, user_id, case_id, payload.status, payload.user_statement, payload.note))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
