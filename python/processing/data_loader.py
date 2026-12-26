"""
Raw CSV files are loaded read-only. Processed datasets are stored as Parquet.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from python.config import PROCESSED_FILES, RAW_FILES, TABLES
from python.utils.helpers import get_logger

LOGGER = get_logger(__name__)


def load_raw_table(table: str, raw_dir: Path | None = None) -> pd.DataFrame:
    """Load one raw CSV exactly as stored (no cleaning, no type coercion)."""

    path = Path(raw_dir) / f"{table}.csv" if raw_dir is not None else RAW_FILES[table]
    if not path.exists():
        raise FileNotFoundError(f"Raw file not found: {path}")
    df = pd.read_csv(path)
    LOGGER.info("Loaded raw %s: %s rows x %s columns", table, f"{len(df):,}", df.shape[1])
    return df


def load_raw_tables(raw_dir: Path | None = None) -> dict[str, pd.DataFrame]:
    """Load all six raw CSV tables into a dictionary keyed by table name."""

    return {table: load_raw_table(table, raw_dir) for table in TABLES}


def load_processed_table(table: str, processed_dir: Path | None = None) -> pd.DataFrame:
    """Load one processed Parquet table."""

    path = Path(processed_dir) / f"{table}.parquet" if processed_dir is not None else PROCESSED_FILES[table]
    if not path.exists():
        raise FileNotFoundError(f"Processed file not found: {path}. Run the Phase 02 pipeline first.")
    return pd.read_parquet(path)


def load_processed_tables(processed_dir: Path | None = None) -> dict[str, pd.DataFrame]:
    """Load all six processed Parquet tables."""

    frames = {table: load_processed_table(table, processed_dir) for table in TABLES}
    for table, df in frames.items():
        LOGGER.info("Loaded processed %s: %s rows x %s columns", table, f"{len(df):,}", df.shape[1])
    return frames
