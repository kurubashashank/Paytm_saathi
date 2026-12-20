"""
CLI script to seed & import all three Paytm Saathi datasets into MongoDB.
Uses chunked reading for PaySim (470 MB) and is idempotent.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.db.database import get_database, init_db  # noqa: E402
from app.services.ingestion_service import (  # noqa: E402
    import_paysim_sample,
    import_synthetic_dataset,
    import_upi_2024_sample,
)


def main():
    db = get_database()
    init_db(db)
    print("1. Importing synthetic gig-worker dataset (first 25 workers, full risk eval for WK0001 Ravi)...")
    print("  ", import_synthetic_dataset(db, worker_limit=25, assess_worker_id="WK0001"))
    print("2. Importing UPI 2024 synthetic sample (500 rows)...")
    print("  ", import_upi_2024_sample(db, limit=500))
    print("3. Importing PaySim simulated chunk sample (500 rows)...")
    print("  ", import_paysim_sample(db, limit=500))


if __name__ == "__main__":
    main()
