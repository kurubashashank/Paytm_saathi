# Paytm Saathi — Hackathon Demo Guide (Ravi Kumar Scenario)

## Demo Persona
- **Worker:** Ravi Kumar (`WK0001`), Food Delivery Partner, Hyderabad
- **Language:** Telugu (`te`) + English code-switching
- **Provenance:** 100% `SYNTHETIC` (visible badge in header, tables, and alerts)

## 7-Step Live Walkthrough
1. **Login / Demo Access:** Select **Telugu (`te`)** and click **Ravi Kumar (`WK0001`)**.
2. **Dashboard Overview:** Note Ravi's recorded today's credits (**₹2,850.00**), expenses, pending recharge (labeled *not fraud*), and open alert count.
3. **Live Event Stream (Simulated):** Click **"Simulate ₹4,500 Debit"**. A synthetic unusual debit enters the DB, triggers `rules-v1.0`, generates an explainable alert, and updates the dashboard badge immediately.
4. **Trust Centre:** Open the alert to inspect rule points, reasons, non-fraud disclaimer, and verification tags.
5. **AI Assistant (Telugu-English):** Click the suggested chip:
   - `"Naa account lo suspicious transactions emaina unnaya?"` → Retrieves actual DB alert IDs, amounts, and reasons.
   - `"Today entha amount receive ayyindi?"` → Retrieves actual daily credit total (**₹2,850.00**).
   - `"Last one hour lo enni transactions jarigayi?"` → Computes exact count from DB timestamps.
   - `"Nenu ee transaction cheyyaledhu. Ippudu em cheyyali?"` → Returns cited safety guidance and asks confirmation before creating a grievance.
6. **Grievance Centre:** Create a complaint draft linked to the ₹4,500 transaction, optionally attach a screenshot (shows honest OCR fallback status — never claims proof of settlement), and inspect the generated `GRV-*` draft (`submitted_externally: false`).
7. **Reset for Next Judge:** Open **Settings → Reset Demo Dataset (Clean State)**.
