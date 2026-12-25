"""Central configuration for the e-commerce web analytics project.

Database credentials are read from environment variables (or a local .env file
loaded by python-dotenv when available). Never hardcode passwords in source.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

try:  # python-dotenv is optional; environment variables work without it.
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # pragma: no cover - optional convenience
    pass

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
REPORTS_DIR = PROJECT_ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"
DOCS_DIR = PROJECT_ROOT / "docs"
SQL_DIR = PROJECT_ROOT / "sql"
SQL_OUTPUT_DIR = SQL_DIR / "analysis" / "outputs"
POWERBI_DIR = PROJECT_ROOT / "powerbi"
NOTEBOOKS_DIR = PROJECT_ROOT / "notebooks"

TABLES = [
    "website_sessions",
    "website_pageviews",
    "orders",
    "order_items",
    "products",
    "order_item_refunds",
]

DATABASE_DBNAME = os.getenv("PGDATABASE", "ecommerce_web_analytics")

RAW_FILES = {table: RAW_DIR / f"{table}.csv" for table in TABLES}
PROCESSED_FILES = {table: PROCESSED_DIR / f"{table}.parquet" for table in TABLES}

# Phase 01 validated row counts. Used as a guard against accidental row loss.
EXPECTED_RAW_ROWS = {
    "website_sessions": 472_871,
    "website_pageviews": 1_188_124,
    "orders": 32_313,
    "order_items": 40_025,
    "products": 4,
    "order_item_refunds": 1_731,
}

# Observed refund lag in the snapshot is 2-16 days (Phase 01 profile).
# Orders after (refund snapshot max - this window) lack a full follow-up window.
REFUND_WINDOW_DAYS = 16

UNATTRIBUTED_LABEL = "(unattributed)"

PRODUCT_SLUG_BY_ID = {
    1: "/the-original-mr-fuzzy",
    2: "/the-forever-love-bear",
    3: "/the-birthday-sugar-panda",
    4: "/the-hudson-river-mini-bear",
}
PRODUCT_ID_BY_SLUG = {slug: pid for pid, slug in PRODUCT_SLUG_BY_ID.items()}

# Observed linear funnel in this snapshot (validated in Phase 01: 0 violations).
FUNNEL_STEP_BY_URL = {
    "/home": 1,
    "/lander-1": 1,
    "/lander-2": 1,
    "/lander-3": 1,
    "/lander-4": 1,
    "/lander-5": 1,
    "/products": 2,
    "/the-original-mr-fuzzy": 3,
    "/the-forever-love-bear": 3,
    "/the-birthday-sugar-panda": 3,
    "/the-hudson-river-mini-bear": 3,
    "/cart": 4,
    "/shipping": 5,
    "/billing": 6,
    "/billing-2": 6,
    "/thank-you-for-your-order": 7,
}
FUNNEL_STEP_NAMES = {
    1: "Entry",
    2: "Products",
    3: "Product detail",
    4: "Cart",
    5: "Shipping",
    6: "Billing",
    7: "Thank you",
}


def database_config() -> dict[str, Any]:
    """Return PostgreSQL connection settings from environment variables.

    DATABASE_URL takes precedence. Individual PG* variables are used otherwise.
    No password is hardcoded; the default empty password is only suitable for a
    local trust-authenticated development server.
    """

    database_url = os.getenv("DATABASE_URL")
    return {
        "database_url": database_url,
        "host": os.getenv("PGHOST", "localhost"),
        "port": int(os.getenv("PGPORT", "5432")),
        "dbname": os.getenv("PGDATABASE", "ecommerce_web_analytics"),
        "user": os.getenv("PGUSER", "postgres"),
        "password": os.getenv("PGPASSWORD", ""),
    }


def database_dsn() -> str:
    """Build a libpq connection string / URL for psycopg."""

    cfg = database_config()
    if cfg["database_url"]:
        return cfg["database_url"]
    password = cfg["password"]
    auth = f"{cfg['user']}:{password}" if password else cfg["user"]
    return f"postgresql://{auth}@{cfg['host']}:{cfg['port']}/{cfg['dbname']}"
