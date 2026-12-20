"""
Explainable Fraud & Anomaly Risk Engine for Paytm Saathi.

Primary production/MVP engine: Deterministic, versioned rule engine (`rules-v1.0`).
Crucial trust guarantees:
  - Never labels a transaction as confirmed fraud (`is_confirmed_fraud` is ALWAYS False).
  - Never describes the 0-100 risk_score as a probability of fraud.
  - PENDING, FAILED, and REVERSED statuses alone NEVER trigger suspicion.
  - A high-value debit to a KNOWN repeat recipient during active hours is NOT auto-flagged as HIGH_PRIORITY.
"""

from __future__ import annotations

from typing import Any

RULE_VERSION = "rules-v1.0"

RISK_DISCLAIMER = (
    "An unusual transaction alert is not confirmation of fraud. "
    "Risk score is a rule-based anomaly indicator (0–100), not a calibrated fraud probability. "
    "Verify the transaction with your bank or authorized payment provider."
)


def evaluate_transaction_risk(features: dict[str, Any]) -> dict[str, Any]:
    """Evaluate leak-free features with explainable deterministic rules."""
    reasons: list[dict[str, Any]] = []
    score = 0

    direction = (features.get("transaction_direction") or "").upper()
    status = (features.get("transaction_status") or "UNKNOWN").upper()
    amt = float(features.get("amount", 0.0))
    baseline = float(features.get("average_transaction_amount", 500.0))
    ratio = float(features.get("transaction_amount_deviation", 1.0))
    new_rec = bool(features.get("new_recipient_indicator", False))
    rec_freq = int(features.get("recipient_frequency", 0))
    tx_10m = int(features.get("transactions_in_last_10_minutes", 0))
    dup = bool(features.get("duplicate_candidate_indicator", False))
    unusual_time = bool(features.get("unusual_time_indicator", False))
    deep_night = bool(features.get("deep_night_indicator", False))
    ist_hour = features.get("ist_hour")

    # Credits are normally income — never flag as suspicious debit
    if direction == "CREDIT":
        return {
            "risk_score": 0.0,
            "risk_level": "NORMAL",
            "anomaly_detected": False,
            "fraud_suspicion": False,
            "is_confirmed_fraud": False,
            "risk_reasons": [],
            "explanation": f"Incoming credit of ₹{amt:,.2f} recorded. No unusual debit indicators detected.",
            "recommended_action": "No action required.",
            "detection_method": "RULE_BASED",
            "model_version": RULE_VERSION,
            "disclaimer": RISK_DISCLAIMER,
        }

    # Pending, Failed, and Reversed statuses are informational lifecycle states — NOT fraud!
    if status in {"PENDING", "FAILED", "REVERSED"}:
        action_map = {
            "PENDING": "Wait for bank/PSP settlement confirmation before retrying the payment.",
            "FAILED": "Check your bank statement before retrying to ensure no duplicate debit occurred.",
            "REVERSED": "Verify that the reversed amount reflects back in your official banking app.",
        }
        explain_map = {
            "PENDING": f"Payment of ₹{amt:,.2f} is currently pending confirmation. Pending status alone is not fraud.",
            "FAILED": f"Payment of ₹{amt:,.2f} failed. Failed status alone is not fraud.",
            "REVERSED": f"Payment of ₹{amt:,.2f} was reversed. Reversed status is tracked separately from fraud.",
        }
        return {
            "risk_score": 10.0 if status == "PENDING" else 5.0,
            "risk_level": "INFORMATIONAL",
            "anomaly_detected": False,
            "fraud_suspicion": False,
            "is_confirmed_fraud": False,
            "risk_reasons": [
                {
                    "code": f"STATUS_{status}",
                    "label": f"Transaction status: {status.title()}",
                    "points": 10 if status == "PENDING" else 5,
                    "detail": explain_map[status],
                }
            ],
            "explanation": explain_map[status],
            "recommended_action": action_map[status],
            "detection_method": "RULE_BASED",
            "model_version": RULE_VERSION,
            "disclaimer": RISK_DISCLAIMER,
        }

    # Rule 1: High amount deviation relative to worker baseline
    # False-positive guardrail: known repeat recipient reduces high-value score sharply!
    if ratio >= 4.0 and amt >= 1500.0:
        if new_rec:
            pts = 35
            reasons.append({
                "code": "HIGH_AMOUNT",
                "label": "Unusually high debit amount",
                "points": pts,
                "detail": f"₹{amt:,.2f} is {ratio:.1f}× higher than your average debit (₹{baseline:,.2f}).",
            })
            score += pts
        else:
            # Legitimate recurring high-value guardrail (e.g., rent/EMI to known recipient)
            pts = 15
            reasons.append({
                "code": "HIGH_AMOUNT_KNOWN_RECIPIENT",
                "label": "High value to known recipient",
                "points": pts,
                "detail": f"₹{amt:,.2f} is {ratio:.1f}× your average debit, but recipient appeared {rec_freq} time(s) before (likely rent/EMI/regular payment).",
            })
            score += pts
    elif ratio >= 2.5 and amt >= 1000.0 and new_rec:
        pts = 20
        reasons.append({
            "code": "ELEVATED_AMOUNT",
            "label": "Above-normal debit amount",
            "points": pts,
            "detail": f"₹{amt:,.2f} is {ratio:.1f}× above your average debit (₹{baseline:,.2f}).",
        })
        score += pts

    # Rule 2: New/unseen recipient
    if new_rec:
        pts = 25
        reasons.append({
            "code": "NEW_RECIPIENT",
            "label": "New or unrecognized recipient",
            "points": pts,
            "detail": "This recipient has not appeared in your earlier recorded debit history.",
        })
        score += pts

    # Rule 3: Duplicate candidate (same amount + recipient within 5 min)
    if dup:
        pts = 30
        reasons.append({
            "code": "DUPLICATE_CANDIDATE",
            "label": "Possible duplicate payment",
            "points": pts,
            "detail": f"Another debit of ₹{amt:,.2f} to the same recipient occurred within the last 5 minutes.",
        })
        score += pts

    # Rule 4: Rapid burst frequency (2+ prior debits within 10 min → 3+ total burst)
    if tx_10m >= 2:
        pts = 25
        reasons.append({
            "code": "HIGH_FREQUENCY_BURST",
            "label": "Multiple payments in a short time",
            "points": pts,
            "detail": f"{tx_10m + 1} debits occurred within a 10-minute window.",
        })
        score += pts

    # Rule 5: Unusual timing outside worker active hours
    if deep_night:
        pts = 15
        reasons.append({
            "code": "UNUSUAL_TIME",
            "label": "Late-night transaction",
            "points": pts,
            "detail": f"Occurred around {ist_hour:02d}:00 IST, outside your typical active shift hours.",
        })
        score += pts
    elif unusual_time:
        pts = 10
        reasons.append({
            "code": "UNUSUAL_TIME",
            "label": "Outside active shift hours",
            "points": pts,
            "detail": f"Occurred around {ist_hour:02d}:00 IST, outside your usual active hours.",
        })
        score += pts

    score = min(100, score)

    if score >= 60:
        level = "HIGH_PRIORITY"
        anomaly = True
        suspicion = True
        rec_action = (
            "Verify this transaction immediately in your official banking app. "
            "If you did not authorize it, contact your bank through official channels and prepare a grievance draft."
        )
    elif score >= 35:
        level = "REQUIRES_ATTENTION"
        anomaly = True
        suspicion = dup is False and (tx_10m >= 2 or (ratio >= 4.0 and new_rec))
        rec_action = (
            "Review the recipient and amount carefully. Confirm whether you made this payment before taking further action."
        )
    elif score >= 15:
        level = "INFORMATIONAL"
        anomaly = bool(new_rec or unusual_time)
        suspicion = False
        rec_action = "Keep track of this transaction. No urgent action needed if you recognize it."
    else:
        level = "NORMAL"
        anomaly = False
        suspicion = False
        rec_action = "No action required."

    if reasons:
        reason_summary = "; ".join(r["label"] for r in reasons)
        explanation = f"Flagged for review ({reason_summary}). This is an anomaly indicator, not confirmed fraud."
    else:
        explanation = f"Debit of ₹{amt:,.2f} matches your recorded spending patterns."

    return {
        "risk_score": float(score),
        "risk_level": level,
        "anomaly_detected": anomaly,
        "fraud_suspicion": suspicion,
        "is_confirmed_fraud": False,
        "risk_reasons": reasons,
        "explanation": explanation,
        "recommended_action": rec_action,
        "detection_method": "RULE_BASED",
        "model_version": RULE_VERSION,
        "disclaimer": RISK_DISCLAIMER,
    }
