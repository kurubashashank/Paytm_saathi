"""
RBI & IRDAI Guideline-Aligned Insurance Suitability Engine for Paytm Saathi.

IMPORTANT COMPLIANCE BOUNDARY:
  - Educational, need-based protection guidance ONLY — NOT licensed insurance brokerage,
    underwriting, binding quotes, or regulated financial advice.
  - Grounded strictly in the authenticated user's recorded earnings/expenses
    and optional user-entered savings/age/dependents inputs.
  - Follows:
      * RBI Charter of Customer Rights — Right to Suitability & Right to Transparency
      * RBI Anti-Bundling / Explicit Informed Consent principle
      * IRDAI Standardized Products (Arogya Sanjeevani, Saral Jeevan Bima) & 30-day Free-Look Period
      * Govt. of India Social Security Schemes (PMSBY ₹20/yr, PMJJBY ₹436/yr)
"""

from __future__ import annotations

from typing import Any

from pymongo.database import Database

from app.services.analytics_service import get_gig_worker_overview

REGULATORY_CHECKLIST = [
    {
        "authority": "RBI Charter of Customer Rights",
        "principle": "Right to Suitability",
        "detail": "Suggested protection must match your actual cash flow, work risk, and understanding — never push unaffordable premiums.",
    },
    {
        "authority": "RBI Charter of Customer Rights",
        "principle": "No Forced Bundling & Explicit Consent",
        "detail": "Insurance is completely optional and never pre-selected or bundled silently with payments or loans.",
    },
    {
        "authority": "RBI Charter of Customer Rights",
        "principle": "Right to Transparency",
        "detail": "Always verify final premiums, exclusions, waiting periods, and claim rules directly with an IRDAI-registered insurer.",
    },
    {
        "authority": "IRDAI Policyholder Protection",
        "principle": "30-Day Free-Look Period",
        "detail": "For life and qualifying new individual health policies (1+ yr term), you get 30 days from receiving the policy document to review and cancel per insurer terms.",
    },
]


def recommend_insurance(
    db: Database,
    user_id: str,
    monthly_savings_override: float | None = None,
    age: int | None = None,
    has_dependents: bool = True,
) -> dict[str, Any]:
    user = db["users"].find_one({"id": user_id})
    wp = db["worker_profiles"].find_one({"worker_id": user_id})
    ov = get_gig_worker_overview(db, user_id)

    role_cat = (wp["worker_category"] if wp else "other").lower()
    is_road_worker = role_cat in {"food_delivery_partner", "cab_driver", "auto_driver", "cab_auto_driver"}
    monthly_earnings = float(ov["monthly"]["earnings"])
    monthly_expenses = float(ov["monthly"]["expenses"])
    recorded_surplus = float(ov["monthly"]["net_cash_flow"])
    fuel_month = float(ov["monthly"]["fuel_expense"])
    work_exp_month = float(ov["monthly"]["total_work_related_expense"])

    # Determine conservative savings basis (never pretend recorded cash flow == live bank savings)
    if monthly_savings_override is not None and monthly_savings_override >= 0:
        savings_basis = float(monthly_savings_override)
        savings_source = "USER_ENTERED_SAVINGS"
    else:
        savings_basis = max(0.0, recorded_surplus)
        savings_source = "RECORDED_NET_CASH_FLOW"

    # RBI Suitability Affordability Cap: conservative 5% of monthly surplus (max 8% noted)
    monthly_budget_5pct = round(savings_basis * 0.05, 2)
    annual_budget_5pct = round(monthly_budget_5pct * 12, 2)
    tight_cash_flow = savings_basis < 1500.0

    # Combined Govt. micro-insurance floor = PMSBY (₹20/yr) + PMJJBY (₹436/yr) = ₹456/yr (~₹38/month)
    recommendations: list[dict[str, Any]] = []

    # 0. Emergency buffer check when cash flow is tight / negative
    if tight_cash_flow:
        recommendations.append({
            "id": "EMERGENCY_BUFFER",
            "category": "Emergency Cash Buffer (First Step)",
            "product_reference": "Savings Account Emergency Reserve",
            "fit_level": "ESSENTIAL_FIRST",
            "indicative_annual_premium": 0,
            "indicative_monthly_cost": 0,
            "coverage_summary": "Aim for 1–3 months of essential expenses before committing to high commercial premiums.",
            "why_it_fits_you": (
                f"Your current savings basis is ₹{savings_basis:,.2f}/month (earnings ₹{monthly_earnings:,.2f} vs recorded expenses ₹{monthly_expenses:,.2f}). "
                "Under RBI's Right to Suitability, avoid expensive commercial policies until basic cash flow stabilizes; start with low-cost Govt. schemes (₹20/yr–₹436/yr)."
            ),
            "eligibility_note": "Keep emergency cash liquid in your own official bank account.",
            "official_source": "RBI Charter of Customer Rights (Right to Suitability)",
            "fits_affordability_budget": True,
        })

    # 1. PMSBY — Personal Accident (₹20/year)
    pmsby_eligible = age is None or (18 <= age <= 70)
    recommendations.append({
        "id": "PMSBY_ACCIDENT",
        "category": "Personal Accident Insurance",
        "product_reference": "PMSBY (Pradhan Mantri Suraksha Bima Yojana)",
        "fit_level": "HIGH_FIT" if is_road_worker else "RECOMMENDED",
        "indicative_annual_premium": 20,
        "indicative_monthly_cost": round(20 / 12, 2),
        "coverage_summary": "₹2 Lakh accidental death / total permanent disability; ₹1 Lakh partial permanent disability.",
        "why_it_fits_you": (
            f"Worker category '{role_cat.replace('_', ' ')}' "
            + (f"with ₹{fuel_month:,.2f}/month in recorded fuel spend indicates regular road exposure. " if fuel_month > 0 else "benefits strongly from ultra-low-cost accident protection. ")
            + "At ₹20/year, PMSBY fits virtually every budget."
        ),
        "eligibility_note": "Ages 18–70 with a participating bank/post-office savings account (annual auto-debit consent required).",
        "official_source": "Govt. of India / JanSuraksha (jansuraksha.gov.in)",
        "fits_affordability_budget": pmsby_eligible,
    })

    # 2. PMJJBY — Pure Term Life Micro-Insurance (₹436/year)
    pmjjby_eligible = age is None or (18 <= age <= 50)
    recommendations.append({
        "id": "PMJJBY_LIFE",
        "category": "Term Life Protection (Micro)",
        "product_reference": "PMJJBY (Pradhan Mantri Jeevan Jyoti Bima Yojana)",
        "fit_level": "HIGH_FIT" if (has_dependents and pmjjby_eligible) else "RECOMMENDED",
        "indicative_annual_premium": 436,
        "indicative_monthly_cost": round(436 / 12, 2),
        "coverage_summary": "₹2 Lakh life cover payable on death due to any reason.",
        "why_it_fits_you": (
            "Provides essential, ultra-affordable family income protection at ₹436/year (~₹36/month), "
            + ("well suited when you have dependents. " if has_dependents else "useful even as baseline cover. ")
            + "Check the 30-day initial lien period (except accidental death) before enrolling."
        ),
        "eligibility_note": "Ages 18–50 to join (coverage continues up to age 55); annual policy period 1 June–31 May.",
        "official_source": "Govt. of India / JanSuraksha (jansuraksha.gov.in)",
        "fits_affordability_budget": pmjjby_eligible,
    })

    # 3. Motor Vehicle Third-Party & Own-Damage (for fuel/road workers!)
    if is_road_worker or fuel_month > 0:
        est_motor_annual = 1800 if role_cat in {"food_delivery_partner", "auto_driver"} else 4500
        recommendations.append({
            "id": "MOTOR_INSURANCE",
            "category": "Vehicle / Motor Insurance",
            "product_reference": "Motor Third-Party (Statutory) / Own-Damage Cover",
            "fit_level": "HIGH_FIT",
            "indicative_annual_premium": est_motor_annual,
            "indicative_monthly_cost": round(est_motor_annual / 12, 2),
            "coverage_summary": "Covers mandatory third-party liability (required by law) and optional own-vehicle accident/theft damage.",
            "why_it_fits_you": (
                f"Detected ₹{fuel_month:,.2f} in monthly fuel spend and category '{role_cat.replace('_', ' ')}'. "
                "Third-party motor cover is legally required for operating on Indian roads; own-damage protects your earning asset."
            ),
            "eligibility_note": "Indicative figure only — actual quote depends on vehicle CC, commercial vs personal registration, age, and city (verify via IRDAI-registered insurer).",
            "official_source": "Motor Vehicles Act / IRDAI-registered general insurers",
            "fits_affordability_budget": annual_budget_5pct >= est_motor_annual,
        })

    # 4. Standardized Health Insurance — Arogya Sanjeevani
    est_health_annual = 6000
    health_fits = annual_budget_5pct >= est_health_annual
    recommendations.append({
        "id": "HEALTH_AROGYA",
        "category": "Health / Hospitalization Cover",
        "product_reference": "Arogya Sanjeevani (IRDAI Standardized Health Policy) / AB-PMJAY check",
        "fit_level": "HIGH_FIT" if health_fits else "OPTIONAL_WHEN_SURPLUS_ALLOWS",
        "indicative_annual_premium": est_health_annual,
        "indicative_monthly_cost": round(est_health_annual / 12, 2),
        "coverage_summary": "Standardized basic hospitalization cover (uniform terms across all IRDAI-registered insurers; mandatory co-pay & sub-limits apply).",
        "why_it_fits_you": (
            f"Gig workers lack employer group health cover; one hospital bill can wipe out months of earnings (avg ₹{ov['insights']['average_daily_earnings']:,.2f}/active day). "
            + ("Fits comfortably within your conservative 5% surplus budget." if health_fits else "Your 5% surplus budget is below commercial premium estimates — check AB-PMJAY govt eligibility first.")
        ),
        "eligibility_note": "Compare quotes directly from IRDAI-registered insurers. Always check waiting periods and pre-existing disease clauses. 30-day free-look period applies.",
        "official_source": "IRDAI Standardized Product Guidelines",
        "fits_affordability_budget": health_fits,
    })

    # 5. Standardized Pure Term Life — Saral Jeevan Bima (only if surplus comfortably supports!)
    est_term_annual = 7500
    saral_eligible = age is None or (18 <= age <= 65)
    term_fits = annual_budget_5pct >= est_term_annual and has_dependents and saral_eligible
    recommendations.append({
        "id": "SARAL_JEEVAN_BIMA",
        "category": "Higher Pure Term Life Cover",
        "product_reference": "Saral Jeevan Bima (IRDAI Standardized Term Plan)",
        "fit_level": "RECOMMENDED" if term_fits else "OPTIONAL_LATER",
        "indicative_annual_premium": est_term_annual,
        "indicative_monthly_cost": round(est_term_annual / 12, 2),
        "coverage_summary": "Pure term protection (typical sums ₹5 Lakh–₹25 Lakh) with uniform policy wording across insurers — no investment/ULIP lock-in.",
        "why_it_fits_you": (
            f"Annualized recorded earnings are ~₹{monthly_earnings * 12:,.0f}. Pure term cover avoids complex investment-linked policies (ULIP/endowment) that risk mis-selling."
            if term_fits
            else "Recommended only after your emergency buffer, PMSBY, PMJJBY, and basic health cover fit comfortably within your surplus."
        ),
        "eligibility_note": "Indicative estimate only — actual premium depends on age, tobacco status, sum assured, and insurer underwriting. 30-day free-look period applies.",
        "official_source": "IRDAI Standardized Product Guidelines",
        "fits_affordability_budget": term_fits,
    })

    return {
        "user_id": user_id,
        "display_name": user["display_name"] if user else user_id,
        "worker_category": role_cat,
        "financial_basis": {
            "monthly_earnings": monthly_earnings,
            "monthly_expenses": monthly_expenses,
            "recorded_net_cash_flow": recorded_surplus,
            "monthly_fuel_expense": fuel_month,
            "monthly_work_related_expense": work_exp_month,
            "effective_monthly_savings": savings_basis,
            "savings_source": savings_source,
            "conservative_monthly_insurance_budget_5pct": monthly_budget_5pct,
            "conservative_annual_insurance_budget_5pct": annual_budget_5pct,
            "tight_cash_flow": tight_cash_flow,
        },
        "inputs_used": {
            "age": age,
            "has_dependents": has_dependents,
            "monthly_savings_override": monthly_savings_override,
        },
        "recommendations": recommendations,
        "regulatory_checklist": REGULATORY_CHECKLIST,
        "disclaimer": (
            "Educational & need-based protection guidance only — NOT licensed insurance brokerage, "
            "guaranteed quotes, or regulated financial advice. Indicative premiums are illustrative estimates; "
            "verify eligibility, terms, exclusions, and final pricing directly with an IRDAI-registered insurer "
            "or participating bank. No policy is purchased or auto-enrolled by Paytm Saathi."
        ),
    }
