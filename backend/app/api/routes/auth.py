from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from pymongo.database import Database

from app.core.security import get_demo_user_id
from app.db.database import get_db
from app.services.auth_service import login_account, register_account, request_email_otp
from app.services.email_service import email_status

router = APIRouter(prefix="/auth", tags=["Authentication"])


class SendOTPRequest(BaseModel):
    role: str = Field(..., pattern="^(PERSON|GIG_WORKER)$")
    email: str = Field(..., min_length=11, max_length=180)


class RegisterRequest(BaseModel):
    role: str = Field(..., pattern="^(PERSON|GIG_WORKER)$")
    display_name: str = Field(..., min_length=2, max_length=120)
    mobile_number: str = Field(..., min_length=10, max_length=15)
    email: str = Field(..., min_length=11, max_length=180)
    safety_pin: str = Field(..., pattern=r"^\d{4}$")
    otp_code: str = Field(..., pattern=r"^\d{6}$")
    preferred_language: str = Field(default="te", max_length=10)
    worker_category: str = Field(default="food_delivery_partner", max_length=64)
    pin_acknowledged_permanent: bool = Field(default=True)


class LoginRequest(BaseModel):
    role: str = Field(..., pattern="^(PERSON|GIG_WORKER)$")
    mobile_number: str = Field(..., min_length=10, max_length=15)
    email: str = Field(..., min_length=11, max_length=180)
    safety_pin: str = Field(..., pattern=r"^\d{4}$")
    otp_code: str = Field(..., pattern=r"^\d{6}$")


@router.get("/email-status")
def get_email_status():
    return email_status()


@router.post("/send-otp")
def send_otp(payload: SendOTPRequest, db: Database = Depends(get_db)):
    try:
        return request_email_otp(db=db, role=payload.role, email=payload.email)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@router.post("/register")
def register(payload: RegisterRequest, db: Database = Depends(get_db)):
    if not payload.pin_acknowledged_permanent:
        raise HTTPException(
            status_code=400,
            detail="Please confirm you understand that your 4-digit Saathi App Safety PIN cannot be changed later.",
        )
    try:
        return register_account(
            db=db,
            role=payload.role,
            display_name=payload.display_name,
            mobile_number=payload.mobile_number,
            email=payload.email,
            safety_pin=payload.safety_pin,
            otp_code=payload.otp_code,
            preferred_language=payload.preferred_language,
            worker_category=payload.worker_category,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail=str(exc))


@router.post("/login")
def login(payload: LoginRequest, db: Database = Depends(get_db)):
    try:
        return login_account(
            db=db,
            role=payload.role,
            mobile_number=payload.mobile_number,
            email=payload.email,
            safety_pin=payload.safety_pin,
            otp_code=payload.otp_code,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail=str(exc))


@router.get("/me")
def get_me(db: Database = Depends(get_db), user_id: str = Depends(get_demo_user_id)):
    user = db["users"].find_one({"id": user_id})
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    acct = db["auth_accounts"].find_one({"user_id": user_id})
    wp = db["worker_profiles"].find_one({"worker_id": user_id})
    return {
        "user_id": user["id"],
        "display_name": user["display_name"],
        "role": acct["role"] if acct else "GIG_WORKER",
        "mobile_masked": f"******{acct['mobile_number'][-4:]}" if acct else None,
        "email": acct["email"] if acct else None,
        "preferred_language": user.get("preferred_language", "te"),
        "worker_category": wp["worker_category"] if wp else "gig_worker",
        "pin_immutable": acct.get("pin_immutable", True) if acct else True,
        "is_demo": user.get("is_demo", True),
    }


@router.post("/change-pin")
def change_pin_blocked():
    """Explicitly enforces permanent immutability of the 4-digit Saathi App Safety PIN."""
    raise HTTPException(
        status_code=403,
        detail="PIN_IMMUTABLE: Your 4-digit Paytm Saathi App Safety PIN is permanently locked once set and cannot be changed.",
    )
