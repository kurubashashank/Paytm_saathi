import json
import sqlite3
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(r"D:\Paytym_saathi")
sys.path.insert(0, str(ROOT / "backend"))

from app.services.auth_service import create_session_token

BASE = "http://127.0.0.1:8000/api/v1"
UID_A = "GW_EC0AE34C"
UID_B = "WK0001"
TOK_A = create_session_token(UID_A, "GIG_WORKER", ttl_seconds=600)
TOK_B = create_session_token(UID_B, "GIG_WORKER", ttl_seconds=600)
IST = timezone(timedelta(hours=5, minutes=30))


def req(method, path, token=TOK_A, body=None):
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
    data = json.dumps(body).encode("utf-8") if body is not None else None
    r = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(r, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8", errors="replace"))


def main():
    results = []

    def check(cid, label, ok, ev):
        results.append({"id": cid, "test": label, "pass": bool(ok), "evidence": str(ev)[:200]})
        print(f"  [{cid}] {'PASS' if ok else 'FAIL'} | {label} -> {str(ev)[:140]}")

    print("=== PHASE 3 LIVE VERIFICATION ===")
    # 1. Profile GET + PUT persistence + restore
    st, prof = req("GET", "/worker/profile")
    check("P3-01", "GET /worker/profile (Bearer)", st == 200 and prof.get("user_id") == UID_A, prof.get("worker_category"))
    orig_platform = prof.get("work_platform", "")
    st_u, upd = req("PUT", "/worker/profile", body={"work_platform": "Swiggy / Zomato / Zepto", "income_sources": ["Delivery Payouts", "Customer Tips"], "briefing_enabled": True, "briefing_language": "te"})
    check("P3-02", "PUT /worker/profile persistence", st_u == 200 and upd.get("work_platform") == "Swiggy / Zomato / Zepto", upd.get("income_sources"))
    req("PUT", "/worker/profile", body={"work_platform": orig_platform or "Swiggy / Zomato"})

    # 2. Cross-user profile isolation
    st_b, prof_b = req("GET", "/worker/profile", token=TOK_B)
    check("P3-03", "Cross-user profile isolation", st_b == 200 and prof_b.get("user_id") == UID_B and prof_b.get("user_id") != UID_A, prof_b.get("user_id"))

    # 3. Direct SQLite ground-truth comparison for /analytics/gig-overview
    st_go, go = req("GET", "/analytics/gig-overview")
    conn = sqlite3.connect(ROOT / "data" / "paytm_saathi.db")
    cur = conn.cursor()
    rows = cur.execute("SELECT amount, transaction_direction, transaction_status, transaction_type, merchant_category, transaction_timestamp FROM transactions WHERE user_id=?", (UID_A,)).fetchall()
    conn.close()

    today_cr, wk_cr, wk_dr, wk_fuel, wk_food, pending_cnt, pending_amt = 0.0, 0.0, 0.0, 0.0, 0.0, 0, 0.0
    for amt, drc, status, tx_type, cat, ts_s in rows:
        d_ist = datetime.fromisoformat(ts_s.replace(" ", "T")).replace(tzinfo=timezone.utc).astimezone(IST).date().isoformat()
        if status == "PENDING":
            pending_cnt += 1
            pending_amt += float(amt)
        if status == "SUCCESS":
            if d_ist == "2026-12-20" and drc == "CREDIT":
                today_cr += float(amt)
            if "2026-12-14" <= d_ist <= "2026-12-20":
                if drc == "CREDIT":
                    wk_cr += float(amt)
                elif drc == "DEBIT":
                    wk_dr += float(amt)
                    if cat == "Fuel" or tx_type == "FUEL":
                        wk_fuel += float(amt)
                    if cat == "Food" or tx_type == "FOOD":
                        wk_food += float(amt)

    check("P3-04", "Today earnings == SQLite", abs(go["today"]["earnings"] - today_cr) < 0.01, f"api={go['today']['earnings']} sql={today_cr}")
    check("P3-05", "Weekly earnings == SQLite", abs(go["weekly"]["earnings"] - wk_cr) < 0.01, f"api={go['weekly']['earnings']} sql={wk_cr}")
    check("P3-06", "Weekly expenses == SQLite", abs(go["weekly"]["expenses"] - wk_dr) < 0.01, f"api={go['weekly']['expenses']} sql={wk_dr}")
    check("P3-07", "Weekly fuel expense == SQLite", abs(go["weekly"]["fuel_expense"] - wk_fuel) < 0.01, f"api={go['weekly']['fuel_expense']} sql={wk_fuel}")
    check("P3-08", "Weekly food expense == SQLite", abs(go["weekly"]["food_expense"] - wk_food) < 0.01, f"api={go['weekly']['food_expense']} sql={wk_food}")
    check("P3-09", "Pending payouts == SQLite", go["pending_payouts"]["count"] == pending_cnt and abs(go["pending_payouts"]["total_amount"] - pending_amt) < 0.01, f"api={go['pending_payouts']['count']}/₹{go['pending_payouts']['total_amount']} sql={pending_cnt}/₹{pending_amt}")
    check("P3-10", "Bilingual briefing & non-profit disclaimer", bool(go.get("daily_briefing_te")) and bool(go.get("daily_briefing_en")) and "not accounting or business profit" in go.get("profit_disclaimer", "").lower(), go["profit_disclaimer"][:80])

    # 4. All 10 required Phase 3 conversational queries (0 Sarvam credits!)
    gig_queries = [
        ("Q01", "How much did I earn today?", "INCOME_SUMMARY"),
        ("Q02", "How much did I spend on fuel this week?", "GIG_ANALYTICS"),
        ("Q03", "Which day did I earn the most?", "GIG_ANALYTICS"),
        ("Q04", "Why are my expenses increasing?", "GIG_ANALYTICS"),
        ("Q05", "How much did I receive from delivery payments?", "GIG_ANALYTICS"),
        ("Q06", "Show my pending payouts.", "GIG_ANALYTICS"),
        ("Q07", "Show my unusual expenses.", "SUSPICIOUS_SUMMARY"),
        ("Q08", "Give me my weekly financial summary.", "GIG_ANALYTICS"),
        ("Q09", "Compare this month with last month.", "GIG_ANALYTICS"),
        ("Q10", "How much money did I spend on work-related activities?", "GIG_ANALYTICS"),
    ]
    for qid, qtxt, exp_i in gig_queries:
        sq, rq = req("POST", "/assistant/query", body={"message": qtxt, "language": "en", "session_id": f"P3_TEST_{qid}"})
        ok = sq == 200 and rq.get("intent") == exp_i and len(rq.get("response_text", "")) > 10
        check(qid, f"Assistant: {qtxt}", ok, f"intent={rq.get('intent')} | {rq.get('response_text','')[:80]}")

    # 5. Original dataset preservation check
    p1 = ROOT / "PS_20174392719_1491204439457_log.csv"
    p2 = ROOT / "upi_transactions_2024.csv"
    p3 = ROOT / "data" / "synthetic" / "gig_worker_transactions.csv"
    check("P3-DS", "All 3 datasets intact on disk", p1.exists() and p2.exists() and p3.exists(), f"{p1.stat().st_size} / {p2.stat().st_size} / {p3.stat().st_size}")

    # Cleanup temp P3_TEST_* sessions
    conn = sqlite3.connect(ROOT / "data" / "paytm_saathi.db")
    conn.execute("DELETE FROM conversation_messages WHERE session_id LIKE 'P3_TEST_%'")
    conn.execute("DELETE FROM conversations WHERE session_id LIKE 'P3_TEST_%'")
    conn.commit()
    conn.close()

    passed = sum(1 for r in results if r["pass"])
    print(f"\nPHASE 3 TOTAL: {passed}/{len(results)} PASSED")
    Path(r"C:\Users\Nani\.gemini\antigravity\brain\c986c112-0144-4524-9e62-dc3f57101a12\scratch\phase3_verify_results.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
