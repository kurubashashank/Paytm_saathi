"""
Policy & Guidance Retrieval Service (Grounded RAG placeholder with approved reference passages).

Every guidance item carries a source title and version so the assistant and grievance
workflow never fabricate policy timelines or promise automatic reversals.
"""

from __future__ import annotations

from typing import Any

POLICY_PASSAGES: list[dict[str, Any]] = [
    {
        "id": "POL-UPI-UNAUTH-01",
        "category": "UNAUTHORIZED_TRANSACTION",
        "title": "Unauthorized Electronic Payment — Immediate Safety Steps",
        "source": "General Indian Digital Payment Safety Guidance (Reference Draft)",
        "version": "v1.0-mvp",
        "keywords": ["unauthorized", "fraud", "scam", "cheyyaledhu", "did not", "unrecognized", "stolen", "hacked"],
        "guidance": (
            "1. Immediately check the transaction in your official bank/UPI app. "
            "2. Do NOT share your UPI PIN, OTP, password, or remote-access permissions with anyone claiming to help recover funds. "
            "3. Report unauthorized debits promptly through your bank's official customer care, app dispute portal, or official cybercrime helpline (1930 / cybercrime.gov.in in India). "
            "4. Keep the transaction reference (UTR/RRN), date, amount, and recipient details ready."
        ),
        "next_steps": [
            "Verify the debit in your official banking app.",
            "Do not share UPI PIN, OTP, or screen-share access.",
            "Contact your bank's official helpline immediately to report and request guidance.",
            "Save the UTR/reference number, timestamp, and any communication screenshots.",
            "Prepare and review the grievance draft before submitting through an official bank/PSP channel.",
        ],
    },
    {
        "id": "POL-UPI-PENDING-01",
        "category": "PENDING_UPI",
        "title": "Pending UPI Transactions",
        "source": "General Indian Digital Payment Safety Guidance (Reference Draft)",
        "version": "v1.0-mvp",
        "keywords": ["pending", "stuck", "processing", "waiting"],
        "guidance": (
            "A pending transaction means settlement confirmation has not yet been recorded. "
            "Avoid making duplicate payments immediately. Check the latest status inside your official bank or UPI app "
            "and use its official 'Help / Report Issue' option if status remains unresolved."
        ),
        "next_steps": [
            "Wait and re-check status in your official banking/UPI app before retrying.",
            "Do not trust edited payment screenshots as proof of credit or settlement.",
            "Note the transaction reference number (UTR/RRN) if you raise a dispute.",
        ],
    },
    {
        "id": "POL-UPI-DUP-01",
        "category": "DUPLICATE_PAYMENT",
        "title": "Possible Duplicate Debit Handling",
        "source": "General Indian Digital Payment Safety Guidance (Reference Draft)",
        "version": "v1.0-mvp",
        "keywords": ["duplicate", "twice", "double", "two times", "repeat"],
        "guidance": (
            "Verify whether both debits settled successfully in your bank statement (not just pending). "
            "If both settled to a known merchant, share both reference numbers with the merchant or raise a duplicate-payment inquiry through your official bank/PSP app."
        ),
        "next_steps": [
            "Compare both reference numbers, timestamps, and statuses in your official bank statement.",
            "Confirm if one transaction is PENDING or REVERSED before escalating.",
            "Submit both UTRs through your bank/PSP's official support channel if both debited.",
        ],
    },
    {
        "id": "POL-UPI-FAIL-01",
        "category": "FAILED_TRANSACTION",
        "title": "Failed / Debited-Not-Credited Transactions",
        "source": "General Indian Digital Payment Safety Guidance (Reference Draft)",
        "version": "v1.0-mvp",
        "keywords": ["failed", "reversed", "refund", "debited but not credited", "fail"],
        "guidance": (
            "A failed transaction is not fraud. If your account was debited for a failed transfer, "
            "banks and PSPs typically reconcile or auto-reverse failed debits per their official timelines. "
            "Check your bank statement for any reversal entry before filing a complaint."
        ),
        "next_steps": [
            "Check your official bank statement for a reversal/refund entry matching the amount.",
            "Keep the failed transaction reference number ready.",
            "Raise a dispute in your official bank/UPI app if the debit is not reconciled.",
        ],
    },
    {
        "id": "POL-GRIEVANCE-GEN-01",
        "category": "GENERAL_PAYMENT_ISSUE",
        "title": "Preparing a Payment Grievance",
        "source": "Paytm Saathi Evidence Checklist (Reference Draft)",
        "version": "v1.0-mvp",
        "keywords": ["complaint", "grievance", "raise", "dispute", "help", "support", "ela"],
        "guidance": (
            "Paytm Saathi helps organize your transaction details and draft a complaint for your review. "
            "Saathi does NOT submit complaints directly to banks, PSPs, or NPCI in this MVP — "
            "always submit through your official bank or payment provider channel."
        ),
        "next_steps": [
            "Select the affected transaction in Paytm Saathi.",
            "Verify the amount, date, recipient, and reference number against your official bank statement.",
            "Add your clear factual description of what happened.",
            "Copy or export the complaint draft and submit it through your bank/PSP official support channel.",
        ],
    },
]


def retrieve_policy_for_category(category: str) -> dict[str, Any]:
    cat = (category or "").upper().replace(" ", "_")
    for p in POLICY_PASSAGES:
        if p["category"] in cat or cat in p["category"]:
            return p
    if "UNAUTH" in cat or "SUSPIC" in cat:
        return POLICY_PASSAGES[0]
    if "PENDING" in cat:
        return POLICY_PASSAGES[1]
    if "DUP" in cat:
        return POLICY_PASSAGES[2]
    if "FAIL" in cat or "DEBITED_BUT" in cat:
        return POLICY_PASSAGES[3]
    return POLICY_PASSAGES[4]


def retrieve_policy_for_query(query: str) -> dict[str, Any]:
    q = (query or "").lower()
    best = POLICY_PASSAGES[4]
    best_score = 0
    for p in POLICY_PASSAGES:
        score = sum(1 for kw in p["keywords"] if kw in q)
        if score > best_score:
            best_score = score
            best = p
    return best
