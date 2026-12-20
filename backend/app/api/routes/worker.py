from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from pymongo.database import Database

from app.core.security import get_current_user_id
from app.db.database import get_db
from app.db.models import make_user_preference_doc, make_worker_profile_doc, utcnow
from app.services.auth_service import create_session_token
from app.services.transaction_service import log_audit

router = APIRouter(prefix="/worker", tags=["Gig Worker Profile"])

ALLOWED_WORKER_CATEGORIES = {
    "food_delivery_partner",
    "cab_auto_driver",
    "cab_driver",
    "auto_driver",
    "freelancer",
    "freelance_platform_worker",
    "independent_service_provider",
    "personal_user",
    "other",
}


class WorkerProfileUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=2, max_length=120)
    role: str | None = Field(default=None, pattern="^(PERSON|GIG_WORKER)$")
    worker_category: str | None = Field(default=None, max_length=64)
    work_platform: str | None = Field(default=None, max_length=120)
    income_sources: list[str] | None = None
    preferred_language: str | None = Field(default=None, pattern="^(te|en|hi|ta|kn)$")
    city: str | None = Field(default=None, max_length=80)
    state: str | None = Field(default=None, max_length=80)
    typical_daily_income: float | None = Field(default=None, ge=0, le=500000)
    active_hours: str | None = Field(default=None, max_length=32)
    briefing_enabled: bool | None = None
    briefing_time_ist: str | None = Field(default=None, max_length=16)
    briefing_language: str | None = Field(default=None, pattern="^(te|en|hi|ta|kn)$")
    alerts_enabled: bool | None = None
    voice_enabled: bool | None = None
    consent_csv_upload: bool | None = None
    consent_screenshot_ocr: bool | None = None


def _serialize_profile(user: dict, wp: dict | None, pref: dict | None, acct: dict | None) -> dict:
    raw_sources = wp.get("income_sources", "") if wp else ""
    sources_list = [s.strip() for s in (raw_sources or "").split("|") if s.strip()]
    return {
        "user_id": user["id"],
        "display_name": user["display_name"],
        "role": acct["role"] if acct else "GIG_WORKER",
        "mobile_masked": f"******{acct['mobile_number'][-4:]}" if acct else None,
        "email": acct["email"] if acct else None,
        "worker_category": wp["worker_category"] if wp else "food_delivery_partner",
        "work_platform": (wp.get("work_platform") or "") if wp else "",
        "income_sources": sources_list,
        "preferred_language": user.get("preferred_language", "te"),
        "city": wp.get("city", "") if wp else "",
        "state": wp.get("state", "") if wp else "",
        "typical_daily_income": float(wp.get("typical_daily_income", 0.0)) if wp else 0.0,
        "average_transaction_amount": float(wp.get("average_transaction_amount", 0.0)) if wp else 0.0,
        "active_hours": wp.get("active_hours", "08:00-22:00") if wp else "08:00-22:00",
        "usual_payment_channels": (wp["usual_payment_channels"].split("|") if (wp and wp.get("usual_payment_channels")) else ["UPI"]),
        "data_provenance": wp.get("data_provenance", "SYNTHETIC") if wp else "SYNTHETIC",
        "briefing_enabled": bool(pref.get("briefing_enabled", True)) if pref else True,
        "briefing_time_ist": pref.get("briefing_time_ist", "20:00") if pref else "20:00",
        "briefing_language": pref.get("briefing_language", user.get("preferred_language", "te")) if pref else user.get("preferred_language", "te"),
        "alerts_enabled": bool(pref.get("alerts_enabled", True)) if pref else True,
        "voice_enabled": bool(pref.get("voice_enabled", True)) if pref else True,
        "consent_csv_upload": bool(pref.get("consent_csv_upload", True)) if pref else True,
        "consent_screenshot_ocr": bool(pref.get("consent_screenshot_ocr", True)) if pref else True,
    }


@router.get("/profile")
def get_worker_profile(db: Database = Depends(get_db), user_id: str = Depends(get_current_user_id)):
    user = db["users"].find_one({"id": user_id})
    if not user:
        raise HTTPException(status_code=404, detail="Worker profile not found.")
    wp = db["worker_profiles"].find_one({"worker_id": user_id})
    pref = db["user_preferences"].find_one({"user_id": user_id})
    acct = db["auth_accounts"].find_one({"user_id": user_id})
    return _serialize_profile(user, wp, pref, acct)


@router.put("/profile")
def update_worker_profile(
    payload: WorkerProfileUpdateRequest,
    db: Database = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
):
    user = db["users"].find_one({"id": user_id})
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    wp = db["worker_profiles"].find_one({"worker_id": user_id})
    if not wp:
        wp = make_worker_profile_doc(worker_id=user_id, worker_category="food_delivery_partner", data_provenance="USER_REGISTERED")
        db["worker_profiles"].insert_one(wp)

    pref = db["user_preferences"].find_one({"user_id": user_id})
    if not pref:
        pref = make_user_preference_doc(user_id=user_id, preferred_language=user.get("preferred_language", "te"))
        db["user_preferences"].insert_one(pref)

    now = utcnow()
    user_updates: dict = {"updated_at": now}
    wp_updates: dict = {"updated_at": now}
    pref_updates: dict = {"updated_at": now}

    if payload.display_name is not None:
        user["display_name"] = payload.display_name.strip()
        user_updates["display_name"] = user["display_name"]
    if payload.preferred_language is not None:
        user["preferred_language"] = payload.preferred_language
        user_updates["preferred_language"] = payload.preferred_language
        pref["preferred_language"] = payload.preferred_language
        pref_updates["preferred_language"] = payload.preferred_language
    if payload.worker_category is not None:
        cat = payload.worker_category.strip().lower()
        if cat not in ALLOWED_WORKER_CATEGORIES:
            raise HTTPException(status_code=400, detail=f"Invalid worker_category '{cat}'.")
        wp["worker_category"] = cat
        wp_updates["worker_category"] = cat

    acct = db["auth_accounts"].find_one({"user_id": user_id})
    refreshed_token: str | None = None
    role_changed_meta: dict | None = None
    if payload.role is not None and acct and payload.role != acct["role"]:
        conflict = db["auth_accounts"].find_one({
            "mobile_number": acct["mobile_number"],
            "role": payload.role,
            "user_id": {"$ne": user_id},
        })
        if conflict:
            raise HTTPException(
                status_code=409,
                detail=f"A {payload.role.replace('_', ' ').title()} account already exists for this mobile number. Please sign out and log into that account.",
            )
        old_role = acct["role"]
        acct["role"] = payload.role
        db["auth_accounts"].update_one({"user_id": user_id}, {"$set": {"role": payload.role}})
        role_changed_meta = {"from_role": old_role, "to_role": payload.role}
        if payload.role == "PERSON" and payload.worker_category is None:
            wp["worker_category"] = "personal_user"
            wp_updates["worker_category"] = "personal_user"
        elif payload.role == "GIG_WORKER" and wp["worker_category"] == "personal_user":
            wp["worker_category"] = "food_delivery_partner"
            wp_updates["worker_category"] = "food_delivery_partner"
        refreshed_token = create_session_token(user_id, acct["role"])

    if payload.work_platform is not None:
        wp["work_platform"] = payload.work_platform.strip()
        wp_updates["work_platform"] = wp["work_platform"]
    if payload.income_sources is not None:
        wp["income_sources"] = "|".join(s.strip() for s in payload.income_sources if s.strip())[:200]
        wp_updates["income_sources"] = wp["income_sources"]
    if payload.city is not None:
        wp["city"] = payload.city.strip()
        wp_updates["city"] = wp["city"]
    if payload.state is not None:
        wp["state"] = payload.state.strip()
        wp_updates["state"] = wp["state"]
    if payload.typical_daily_income is not None:
        wp["typical_daily_income"] = round(float(payload.typical_daily_income), 2)
        wp_updates["typical_daily_income"] = wp["typical_daily_income"]
    if payload.active_hours is not None:
        wp["active_hours"] = payload.active_hours.strip()
        wp_updates["active_hours"] = wp["active_hours"]

    for key in ("briefing_enabled", "briefing_time_ist", "briefing_language", "alerts_enabled", "voice_enabled", "consent_csv_upload", "consent_screenshot_ocr"):
        val = getattr(payload, key)
        if val is not None:
            pref[key] = val
            pref_updates[key] = val

    db["users"].update_one({"id": user_id}, {"$set": user_updates})
    db["worker_profiles"].update_one({"worker_id": user_id}, {"$set": wp_updates})
    db["user_preferences"].update_one({"user_id": user_id}, {"$set": pref_updates})

    log_audit(db, user_id, "WORKER_PROFILE_UPDATED", "worker_profile", user_id, {
        "worker_category": wp["worker_category"],
        "work_platform": wp.get("work_platform"),
        "role": acct["role"] if acct else None,
    })
    if role_changed_meta:
        log_audit(db, user_id, "ROLE_CHANGED", "auth_account", user_id, role_changed_meta, actor_type="SECURITY")

    out = _serialize_profile(user, wp, pref, acct)
    if refreshed_token:
        out["refreshed_token"] = refreshed_token
    return out
