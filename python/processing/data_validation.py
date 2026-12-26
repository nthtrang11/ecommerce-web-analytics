"""Validation checks for Phase 02 processed datasets."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from python.config import EXPECTED_RAW_ROWS, TABLES
from python.processing.data_cleaning import cleaning_metadata

PRIMARY_KEYS = {
    "website_sessions": "website_session_id",
    "website_pageviews": "website_pageview_id",
    "orders": "order_id",
    "order_items": "order_item_id",
    "products": "product_id",
    "order_item_refunds": "order_item_refund_id",
}


def _result(
    checks: list[dict[str, Any]],
    name: str,
    category: str,
    expected: Any,
    actual: Any,
    passed: bool,
    details: str = "",
) -> None:
    checks.append(
        {
            "check_name": name,
            "category": category,
            "expected": expected,
            "actual": actual,
            "passed": bool(passed),
            "details": details,
        }
    )


def _eq(
    checks: list[dict[str, Any]],
    name: str,
    category: str,
    expected: Any,
    actual: Any,
    details: str = "",
) -> None:
    if isinstance(expected, float) or isinstance(actual, float):
        passed = bool(np.isclose(float(expected), float(actual), atol=0.005))
    else:
        passed = bool(expected == actual)
    _result(checks, name, category, expected, actual, passed, details)


def validate_processed(
    raw: dict[str, pd.DataFrame],
    processed: dict[str, pd.DataFrame],
    *,
    raise_on_failure: bool = True,
) -> dict[str, Any]:
    """Run structural, referential, reconciliation and derived-field checks."""

    checks: list[dict[str, Any]] = []
    s = processed["website_sessions"]
    pv = processed["website_pageviews"]
    o = processed["orders"]
    oi = processed["order_items"]
    p = processed["products"]
    r = processed["order_item_refunds"]

    # ------------------------------------------------------------------
    # Row counts and duplicates
    # ------------------------------------------------------------------
    for table in TABLES:
        raw_rows = int(len(raw[table]))
        proc_rows = int(len(processed[table]))
        _eq(checks, f"{table}: processed rows equal raw rows", "row_count", raw_rows, proc_rows)
        _eq(checks, f"{table}: raw rows equal Phase 01 expected", "row_count", EXPECTED_RAW_ROWS[table], raw_rows)
        pk = PRIMARY_KEYS[table]
        _eq(checks, f"{table}: primary key duplicates", "primary_key", 0, int(processed[table][pk].duplicated().sum()))
        _eq(checks, f"{table}: primary key nulls", "primary_key", 0, int(processed[table][pk].isna().sum()))
        _eq(checks, f"{table}: exact duplicate rows", "duplicate", 0, int(processed[table].duplicated().sum()))

    # ------------------------------------------------------------------
    # Types and timestamps
    # ------------------------------------------------------------------
    for table in TABLES:
        df = processed[table]
        _eq(checks, f"{table}: created_at parsed without NaT", "timestamp", 0, int(df["created_at"].isna().sum()))
        _result(
            checks,
            f"{table}: created_at is datetime",
            "dtype",
            "datetime64",
            str(df["created_at"].dtype),
            str(df["created_at"].dtype).startswith("datetime64"),
        )
    _eq(checks, "website_sessions: created_at min", "timestamp", "2012-03-19 08:04:16", str(s["created_at"].min()))
    _eq(checks, "order_item_refunds: created_at max", "timestamp", "2015-04-01 18:11:08", str(r["created_at"].max()))

    # ------------------------------------------------------------------
    # Missing values and derived fields
    # ------------------------------------------------------------------
    for col in ["utm_source_label", "utm_campaign_label", "utm_content_label", "traffic_tracking_status", "referer_missing"]:
        _eq(checks, f"website_sessions: derived {col} has no nulls", "missing", 0, int(s[col].isna().sum()))
    for col in ["utm_source", "utm_campaign", "utm_content", "http_referer"]:
        _eq(
            checks,
            f"website_sessions: raw null count preserved in {col}",
            "missing",
            int(raw["website_sessions"][col].isna().sum()),
            int(s[col].isna().sum()),
        )
    status_counts = s["traffic_tracking_status"].value_counts().to_dict()
    _eq(checks, "website_sessions: attributed sessions", "derived", 389_543, int(status_counts.get("attributed", 0)))
    _eq(
        checks,
        "website_sessions: unattributed_no_referrer sessions",
        "derived",
        39_917,
        int(status_counts.get("unattributed_no_referrer", 0)),
    )
    _eq(
        checks,
        "website_sessions: unattributed_with_referrer sessions",
        "derived",
        43_411,
        int(status_counts.get("unattributed_with_referrer", 0)),
    )
    _eq(checks, "website_sessions: partial UTM sessions", "derived", 0, int(status_counts.get("partial_utm", 0)))
    _eq(checks, "website_sessions: referer_missing count", "derived", 39_917, int(s["referer_missing"].sum()))
    _eq(checks, "website_sessions: distinct users", "derived", 394_318, int(s["user_id"].nunique()))

    for col in ["pageview_seq", "funnel_step", "funnel_step_name", "is_final_pageview"]:
        _eq(checks, f"website_pageviews: derived {col} has no nulls", "missing", 0, int(pv[col].isna().sum()))
    _eq(checks, "website_pageviews: unmapped funnel URLs", "derived", 0, int(pv["funnel_step"].isna().sum()))
    _eq(
        checks,
        "website_pageviews: pageview_seq equals canonical funnel_step",
        "derived",
        0,
        int((pv["pageview_seq"].astype("int64") != pv["funnel_step"].astype("int64")).sum()),
    )
    _eq(
        checks,
        "website_pageviews: duplicate URL within a session",
        "derived",
        0,
        int(pv.duplicated(subset=["website_session_id", "pageview_url"]).sum()),
    )
    _eq(
        checks,
        "website_pageviews: final pageviews equal session count",
        "derived",
        len(s),
        int(pv["is_final_pageview"].sum()),
    )
    _eq(
        checks,
        "website_pageviews: measurable intervals",
        "derived",
        715_253,
        int(pv["seconds_to_next_pageview"].notna().sum()),
    )
    gaps = pv["seconds_to_next_pageview"].dropna()
    _eq(checks, "website_pageviews: negative pageview gaps", "derived", 0, int((gaps < 0).sum()))
    _eq(checks, "website_pageviews: minimum gap seconds", "derived", 15, int(gaps.min()))
    _eq(checks, "website_pageviews: maximum gap seconds", "derived", 501, int(gaps.max()))

    for col in ["order_date", "has_full_refund_window"]:
        _eq(checks, f"orders: derived {col} has no nulls", "missing", 0, int(o[col].isna().sum()))
    _eq(checks, "products: derived pageview_url has no nulls", "missing", 0, int(p["pageview_url"].isna().sum()))

    # ------------------------------------------------------------------
    # Referential integrity
    # ------------------------------------------------------------------
    fk_checks = {
        "pageviews.website_session_id -> sessions": int((~pv["website_session_id"].isin(s["website_session_id"])).sum()),
        "orders.website_session_id -> sessions": int((~o["website_session_id"].isin(s["website_session_id"])).sum()),
        "orders.user_id -> sessions.user_id": int((~o["user_id"].isin(s["user_id"])).sum()),
        "orders.primary_product_id -> products": int((~o["primary_product_id"].isin(p["product_id"])).sum()),
        "order_items.order_id -> orders": int((~oi["order_id"].isin(o["order_id"])).sum()),
        "order_items.product_id -> products": int((~oi["product_id"].isin(p["product_id"])).sum()),
        "refunds.order_item_id -> order_items": int((~r["order_item_id"].isin(oi["order_item_id"])).sum()),
        "refunds.order_id -> orders": int((~r["order_id"].isin(o["order_id"])).sum()),
    }
    for name, orphans in fk_checks.items():
        _eq(checks, f"FK orphans: {name}", "referential_integrity", 0, orphans)

    order_user_check = o.merge(
        s[["website_session_id", "user_id"]], on="website_session_id", how="left", suffixes=("", "_session")
    )
    _eq(
        checks,
        "orders.user_id equals session user_id mismatches",
        "referential_integrity",
        0,
        int((order_user_check["user_id"] != order_user_check["user_id_session"]).sum()),
    )
    refund_item_check = r.merge(
        oi[["order_item_id", "order_id", "created_at", "price_usd"]],
        on="order_item_id",
        how="left",
        suffixes=("", "_item"),
    )
    _eq(
        checks,
        "refunds.order_id equals item order_id mismatches",
        "referential_integrity",
        0,
        int((refund_item_check["order_id"] != refund_item_check["order_id_item"]).sum()),
    )

    # ------------------------------------------------------------------
    # Business logic and reconciliation
    # ------------------------------------------------------------------
    pv_min = pv.groupby("website_session_id")["created_at"].min().rename("first_pv_at")
    pv_max = pv.groupby("website_session_id")["created_at"].max().rename("last_pv_at")
    session_times = s[["website_session_id", "created_at"]].merge(pv_min, on="website_session_id", how="left").merge(
        pv_max, on="website_session_id", how="left"
    )
    _eq(
        checks,
        "sessions.created_at equals first pageview",
        "business_logic",
        len(s),
        int((session_times["created_at"] == session_times["first_pv_at"]).sum()),
    )

    last_pv = (
        pv.sort_values(["website_session_id", "created_at", "website_pageview_id"])
        .groupby("website_session_id")
        .tail(1)[["website_session_id", "created_at", "pageview_url"]]
    )
    order_last_pv = o.merge(last_pv, on="website_session_id", how="left", suffixes=("", "_last_pv"))
    _eq(
        checks,
        "orders.created_at equals last pageview",
        "business_logic",
        len(o),
        int((order_last_pv["created_at"] == order_last_pv["created_at_last_pv"]).sum()),
    )
    _eq(
        checks,
        "orders last pageview is thank-you",
        "business_logic",
        len(o),
        int((order_last_pv["pageview_url"] == "/thank-you-for-your-order").sum()),
    )
    _eq(
        checks,
        "orders.website_session_id is unique",
        "business_logic",
        0,
        int(o["website_session_id"].duplicated().sum()),
    )

    item_agg = oi.groupby("order_id").agg(
        n_items=("order_item_id", "size"),
        n_primary=("is_primary_item", "sum"),
        item_price=("price_usd", "sum"),
        item_cogs=("cogs_usd", "sum"),
        n_products=("product_id", "nunique"),
    )
    primary_items = oi.loc[oi["is_primary_item"] == 1, ["order_id", "product_id"]].rename(
        columns={"product_id": "primary_item_product_id"}
    )
    order_check = o.merge(item_agg, on="order_id", how="left").merge(primary_items, on="order_id", how="left")
    _eq(
        checks,
        "orders.items_purchased equals item row count",
        "business_logic",
        len(o),
        int((order_check["items_purchased"] == order_check["n_items"]).sum()),
    )
    _eq(
        checks,
        "orders.price_usd equals sum item price",
        "business_logic",
        len(o),
        int(np.isclose(order_check["price_usd"], order_check["item_price"], atol=0.005).sum()),
    )
    _eq(
        checks,
        "orders.cogs_usd equals sum item cogs",
        "business_logic",
        len(o),
        int(np.isclose(order_check["cogs_usd"], order_check["item_cogs"], atol=0.005).sum()),
    )
    _eq(
        checks,
        "orders with exactly one primary item",
        "business_logic",
        len(o),
        int((order_check["n_primary"] == 1).sum()),
    )
    _eq(
        checks,
        "orders.primary_product_id matches primary item",
        "business_logic",
        len(o),
        int((order_check["primary_product_id"] == order_check["primary_item_product_id"]).sum()),
    )
    _eq(
        checks,
        "orders with duplicate product lines",
        "business_logic",
        0,
        int((order_check["n_products"] != order_check["n_items"]).sum()),
    )
    item_order_ts = oi.merge(o[["order_id", "created_at"]], on="order_id", how="left", suffixes=("", "_order"))
    _eq(
        checks,
        "order_items.created_at equals order created_at",
        "business_logic",
        len(oi),
        int((item_order_ts["created_at"] == item_order_ts["created_at_order"]).sum()),
    )

    _eq(
        checks,
        "refund amount equals item price",
        "business_logic",
        len(r),
        int(np.isclose(refund_item_check["refund_amount_usd"], refund_item_check["price_usd"], atol=0.005).sum()),
    )
    _eq(
        checks,
        "refunds dated before their order",
        "business_logic",
        0,
        int((refund_item_check["created_at"] < refund_item_check["created_at_item"]).sum()),
    )
    refund_lag_days = (
        refund_item_check["created_at"] - refund_item_check["created_at_item"]
    ).dt.total_seconds() / 86400
    _eq(checks, "refund lag minimum days", "business_logic", 2.0, round(float(refund_lag_days.min()), 4))
    _eq(checks, "refund lag maximum days", "business_logic", 16.0, round(float(refund_lag_days.max()), 4))

    _eq(checks, "orders: has_full_refund_window True", "derived", 32_130, int(o["has_full_refund_window"].sum()))
    _eq(checks, "orders: has_full_refund_window False", "derived", 183, int((~o["has_full_refund_window"]).sum()))
    _eq(
        checks,
        "orders after full refund cutoff count",
        "derived",
        183,
        int((o["created_at"] > pd.Timestamp("2015-03-16 18:11:08")).sum()),
    )

    # User / repeat-session logic
    s_sorted = s.sort_values(["user_id", "created_at", "website_session_id"]).copy()
    s_sorted["seq"] = s_sorted.groupby("user_id").cumcount() + 1
    expected_repeat = (s_sorted["seq"] > 1).astype("int8")
    _eq(
        checks,
        "is_repeat_session matches user session sequence",
        "business_logic",
        0,
        int((s_sorted["is_repeat_session"].astype("int64") != expected_repeat.astype("int64")).sum()),
    )
    orders_per_user = o.groupby("user_id").size()
    _eq(
        checks,
        "repeat buyers with >=2 orders",
        "derived",
        591,
        int((orders_per_user >= 2).sum()),
    )

    # Non-positive values
    for name, series in {
        "orders.price_usd": o["price_usd"],
        "orders.cogs_usd": o["cogs_usd"],
        "order_items.price_usd": oi["price_usd"],
        "order_items.cogs_usd": oi["cogs_usd"],
        "order_item_refunds.refund_amount_usd": r["refund_amount_usd"],
    }.items():
        _eq(checks, f"{name}: non-positive values", "numeric", 0, int((series <= 0).sum()))

    # Baseline totals
    gross = round(float(o["price_usd"].sum()), 2)
    cogs = round(float(o["cogs_usd"].sum()), 2)
    refunds = round(float(r["refund_amount_usd"].sum()), 2)
    _eq(checks, "baseline: total sessions", "baseline", 472_871, int(len(s)))
    _eq(checks, "baseline: total orders", "baseline", 32_313, int(len(o)))
    _eq(checks, "baseline: total order items", "baseline", 40_025, int(len(oi)))
    _eq(checks, "baseline: total refunds", "baseline", 1_731, int(len(r)))
    _eq(checks, "baseline: gross revenue USD", "baseline", 1_938_509.75, gross)
    _eq(checks, "baseline: total COGS USD", "baseline", 722_370.25, cogs)
    _eq(checks, "baseline: total refund amount USD", "baseline", 85_338.69, refunds)
    _eq(checks, "baseline: net revenue USD", "baseline", 1_853_171.06, round(gross - refunds, 2))
    _eq(
        checks,
        "baseline: item-level gross revenue USD",
        "baseline",
        1_938_509.75,
        round(float(oi["price_usd"].sum()), 2),
    )
    _eq(
        checks,
        "baseline: item-level COGS USD",
        "baseline",
        722_370.25,
        round(float(oi["cogs_usd"].sum()), 2),
    )

    failed = [c for c in checks if not c["passed"]]
    summary = {
        "total_checks": len(checks),
        "passed": len(checks) - len(failed),
        "failed": len(failed),
        "all_passed": len(failed) == 0,
    }
    report = {
        "summary": summary,
        "metadata": cleaning_metadata(raw, processed),
        "baseline": {
            "sessions": int(len(s)),
            "pageviews": int(len(pv)),
            "orders": int(len(o)),
            "order_items": int(len(oi)),
            "products": int(len(p)),
            "refunds": int(len(r)),
            "gross_revenue_usd": gross,
            "total_cogs_usd": cogs,
            "total_refund_amount_usd": refunds,
            "net_revenue_usd": round(gross - refunds, 2),
            "distinct_users": int(s["user_id"].nunique()),
            "repeat_buyers": int((orders_per_user >= 2).sum()),
        },
        "checks": checks,
    }
    if failed and raise_on_failure:
        names = "; ".join(c["check_name"] for c in failed[:10])
        raise AssertionError(f"{len(failed)} Phase 02 validation check(s) failed: {names}")
    return report
