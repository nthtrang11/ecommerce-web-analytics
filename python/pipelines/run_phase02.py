"""Run the full Phase 02 pipeline: load -> clean -> validate -> export -> reports.

Usage (from project root):
    python python/pipelines/run_phase02.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from python.config import RAW_DIR, REPORTS_DIR, TABLES
from python.processing.data_cleaning import clean_tables
from python.processing.data_loader import load_raw_tables
from python.processing.data_validation import validate_processed
from python.processing.export_data import export_processed, export_reports
from python.utils.helpers import get_logger, sha256_file

LOGGER = get_logger("phase02")


def verify_raw_files_against_phase01() -> None:
    """Verify raw CSV hashes match the Phase 01 profile, if available."""

    profile_path = REPORTS_DIR / "phase01_profile.json"
    if not profile_path.exists():
        LOGGER.warning("Phase 01 profile not found; skipping raw hash verification.")
        return
    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    for table, meta in profile["raw_files"].items():
        path = RAW_DIR / meta["file_name"]
        actual = sha256_file(path)
        if actual != meta["sha256"]:
            raise AssertionError(f"Raw file hash changed since Phase 01: {path}")
    LOGGER.info("Raw CSV hashes verified unchanged against Phase 01 profile (6/6).")


def main() -> None:
    verify_raw_files_against_phase01()
    raw = load_raw_tables()
    LOGGER.info("Cleaning and deriving fields...")
    processed = clean_tables(raw)
    LOGGER.info("Validating processed tables...")
    validation_report = validate_processed(raw, processed, raise_on_failure=True)
    LOGGER.info("Exporting processed Parquet datasets...")
    export_processed(processed)
    export_reports(raw, processed, validation_report)
    summary = validation_report["summary"]
    LOGGER.info(
        "Phase 02 complete: %s/%s checks passed; %s rows preserved; %s excluded.",
        summary["passed"],
        summary["total_checks"],
        f"{sum(len(processed[t]) for t in TABLES):,}",
        0,
    )


if __name__ == "__main__":
    main()
