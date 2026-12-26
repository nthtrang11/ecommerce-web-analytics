"""Phase 02 cleaning and feature derivation.

Design rules (validated in Phase 01):
- Raw files are immutable; no row is dropped or overwritten.
- Source columns keep their names. Derived columns are appended and documented.
- Missing UTM values are preserved and labelled "(unattributed)"; no source is imputed.
- Monetary values are rounded to cents; timestamps are parsed to datetime.
- Pageview sequence/funnel step and time-to-next-pageview are derived within session.
- A full-refund-window flag is added to orders using the observed 16-day refund lag.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from python.config import (
    FUNNEL_STEP_BY_URL,
    FUNNEL_STEP_NAMES,
    PRODUCT_SLUG_BY_ID,
    REFUND_WINDOW_DAYS,
    UNATTRIBUTED_LABEL,
)

TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"


def _parse_timestamp(series: pd.Series, column: str = "created_at") -> pd.Series:
    parsed = pd.to_datetime(series, format=TIMESTAMP_FORMAT, errors="coerce")
    invalid = int(parsed.isna().sum())
    if invalid:
        raise ValueError(f"{column}: {invalid} timestamp values could not be parsed")
    return parsed


def _strip_text(series: pd.Series) -> pd.Series:
    return series.astype("object").where(series.isna(), series.astype("string").str.strip()).astype("object")


def _round_money(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="raise").round(2).astype("float64")


def clean_sessions(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["created_at"] = _parse_timestamp(out["created_at"])
    for col in ["website_session_id", "user_id", "is_repeat_session"]:
        out[col] = out[col].astype("int64")
    out["is_repeat_session"] = out["is_repeat_session"].astype("int8")
    for col in ["utm_source", "utm_campaign", "utm_content", "device_type", "http_referer"]:
        out[col] = _strip_text(out[col])

    out["utm_source_label"] = out["utm_source"].fillna(UNATTRIBUTED_LABEL)
    out["utm_campaign_label"] = out["utm_campaign"].fillna(UNATTRIBUTED_LABEL)
    out["utm_content_label"] = out["utm_content"].fillna(UNATTRIBUTED_LABEL)
    out["referer_missing"] = out["http_referer"].isna()

    utm_null_count = out[["utm_source", "utm_campaign", "utm_content"]].isna().sum(axis=1)
    out["traffic_tracking_status"] = np.select(
        [
            utm_null_count.eq(0),
            utm_null_count.eq(3) & out["referer_missing"],
            utm_null_count.eq(3) & ~out["referer_missing"],
        ],
        ["attributed", "unattributed_no_referrer", "unattributed_with_referrer"],
        default="partial_utm",
    )
    return out


def clean_pageviews(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["created_at"] = _parse_timestamp(out["created_at"])
    for col in ["website_pageview_id", "website_session_id"]:
        out[col] = out[col].astype("int64")
    out["pageview_url"] = _strip_text(out["pageview_url"])

    # Stable order inside a session: timestamp then surrogate pageview ID.
    out = out.sort_values(["website_session_id", "created_at", "website_pageview_id"]).reset_index(drop=True)
    out["pageview_seq"] = (out.groupby("website_session_id").cumcount() + 1).astype("int16")
    out["funnel_step"] = out["pageview_url"].map(FUNNEL_STEP_BY_URL).astype("Int16")
    out["funnel_step_name"] = out["funnel_step"].map(FUNNEL_STEP_NAMES).astype("object")
    out["next_pageview_at"] = out.groupby("website_session_id")["created_at"].shift(-1)
    seconds = (out["next_pageview_at"] - out["created_at"]).dt.total_seconds().round().astype("Int64")
    out["seconds_to_next_pageview"] = seconds
    out["is_final_pageview"] = out["next_pageview_at"].isna()
    return out


def clean_orders(df: pd.DataFrame, refund_cutoff: pd.Timestamp) -> pd.DataFrame:
    out = df.copy()
    out["created_at"] = _parse_timestamp(out["created_at"])
    for col in ["order_id", "website_session_id", "user_id", "primary_product_id", "items_purchased"]:
        out[col] = out[col].astype("int64")
    out["items_purchased"] = out["items_purchased"].astype("int16")
    out["price_usd"] = _round_money(out["price_usd"])
    out["cogs_usd"] = _round_money(out["cogs_usd"])
    out["order_date"] = out["created_at"].dt.normalize()
    out["has_full_refund_window"] = out["created_at"] <= refund_cutoff
    return out


def clean_order_items(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["created_at"] = _parse_timestamp(out["created_at"])
    for col in ["order_item_id", "order_id", "product_id", "is_primary_item"]:
        out[col] = out[col].astype("int64")
    out["is_primary_item"] = out["is_primary_item"].astype("int8")
    out["price_usd"] = _round_money(out["price_usd"])
    out["cogs_usd"] = _round_money(out["cogs_usd"])
    return out


def clean_products(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["created_at"] = _parse_timestamp(out["created_at"])
    out["product_id"] = out["product_id"].astype("int64")
    out["product_name"] = _strip_text(out["product_name"])
    out["pageview_url"] = out["product_id"].map(PRODUCT_SLUG_BY_ID).astype("object")
    return out


def clean_refunds(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["created_at"] = _parse_timestamp(out["created_at"])
    for col in ["order_item_refund_id", "order_item_id", "order_id"]:
        out[col] = out[col].astype("int64")
    out["refund_amount_usd"] = _round_money(out["refund_amount_usd"])
    return out


def clean_tables(raw: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Return processed tables with types standardized and derived columns appended."""

    refund_snapshot_max = _parse_timestamp(raw["order_item_refunds"]["created_at"]).max()
    refund_cutoff = refund_snapshot_max - pd.Timedelta(days=REFUND_WINDOW_DAYS)

    processed = {
        "website_sessions": clean_sessions(raw["website_sessions"]),
        "website_pageviews": clean_pageviews(raw["website_pageviews"]),
        "orders": clean_orders(raw["orders"], refund_cutoff),
        "order_items": clean_order_items(raw["order_items"]),
        "products": clean_products(raw["products"]),
        "order_item_refunds": clean_refunds(raw["order_item_refunds"]),
    }
    return processed


def cleaning_metadata(raw: dict[str, pd.DataFrame], processed: dict[str, pd.DataFrame]) -> dict[str, Any]:
    """Return key facts about derived columns for reports and validation."""

    refund_snapshot_max = processed["order_item_refunds"]["created_at"].max()
    cutoff = refund_snapshot_max - pd.Timedelta(days=REFUND_WINDOW_DAYS)
    sessions = processed["website_sessions"]
    pageviews = processed["website_pageviews"]
    orders = processed["orders"]
    return {
        "refund_window_days": REFUND_WINDOW_DAYS,
        "refund_snapshot_max": refund_snapshot_max.isoformat(sep=" "),
        "refund_full_window_cutoff": cutoff.isoformat(sep=" "),
        "orders_with_full_refund_window": int(orders["has_full_refund_window"].sum()),
        "orders_without_full_refund_window": int((~orders["has_full_refund_window"]).sum()),
        "traffic_tracking_status_counts": {
            str(k): int(v) for k, v in sessions["traffic_tracking_status"].value_counts().sort_index().items()
        },
        "utm_source_label_counts": {
            str(k): int(v) for k, v in sessions["utm_source_label"].value_counts().sort_index().items()
        },
        "pageviews_with_funnel_step": int(pageviews["funnel_step"].notna().sum()),
        "pageviews_measurable_intervals": int(pageviews["seconds_to_next_pageview"].notna().sum()),
        "pageviews_final_unmeasured": int(pageviews["is_final_pageview"].sum()),
        "orders_on_last_day": int((orders["created_at"].dt.normalize() == orders["created_at"].max().normalize()).sum()),
    }
