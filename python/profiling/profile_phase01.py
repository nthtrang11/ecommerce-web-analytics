"""Phase 01 profiling for the e-commerce web analytics raw CSV files.

• Input:
	• 6 file CSV dữ liệu thô (data/raw/*.csv, chế độ chỉ đọc)
	• Cấu hình đường dẫn và tham số dự án (python/config.py)
• Process:
	• Nạp từng file CSV gốc một lần duy nhất bằng thư viện pandas
	• Tạo mã băm toàn vẹn (SHA-256) cho từng file để khóa chống chỉnh sửa
	• Quét schema và chất lượng dữ liệu: đếm số dòng/cột, kiểu dữ liệu, giá trị thiếu (NULL), bản ghi trùng lặp (Duplicate) và độ duy nhất của khóa chính (PK)
	• Kiểm tra tính toàn vẹn khóa ngoại (FK), lực lượng quan hệ (Cardinality), dòng thời gian (Timeline) và tính toán mốc đối soát gốc (Reconciliation Baseline)
• Output:
	• File báo cáo hồ sơ dữ liệu định dạng JSON (reports/phase01_profile.json)

Run from any directory:
    python python/profiling/profile_phase01.py
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
DEFAULT_OUTPUT = PROJECT_ROOT / "reports" / "phase01_profile.json"

TABLES = [
    "website_sessions",
    "website_pageviews",
    "orders",
    "order_items",
    "products",
    "order_item_refunds",
]

PRIMARY_KEYS = {
    "website_sessions": "website_session_id",
    "website_pageviews": "website_pageview_id",
    "orders": "order_id",
    "order_items": "order_item_id",
    "products": "product_id",
    "order_item_refunds": "order_item_refund_id",
}

LOGICAL_TYPES = {
    "website_session_id": "identifier",
    "website_pageview_id": "identifier",
    "order_id": "identifier",
    "order_item_id": "identifier",
    "product_id": "identifier",
    "primary_product_id": "identifier",
    "order_item_refund_id": "identifier",
    "user_id": "logical_customer_identifier",
    "created_at": "timestamp",
    "is_repeat_session": "boolean_flag",
    "is_primary_item": "boolean_flag",
    "items_purchased": "integer_measure",
    "price_usd": "decimal_money",
    "cogs_usd": "decimal_money",
    "refund_amount_usd": "decimal_money",
    "utm_source": "category_text",
    "utm_campaign": "category_text",
    "utm_content": "category_text",
    "device_type": "category_text",
    "http_referer": "url_text",
    "pageview_url": "url_path_text",
    "product_name": "text",
}

# Observed linear funnel. Used only to validate the URL sequences found in data.
CANONICAL_FUNNEL = {
    1: ["/home", "/lander-1", "/lander-2", "/lander-3", "/lander-4", "/lander-5"],
    2: ["/products"],
    3: [
        "/the-original-mr-fuzzy",
        "/the-forever-love-bear",
        "/the-birthday-sugar-panda",
        "/the-hudson-river-mini-bear",
    ],
    4: ["/cart"],
    5: ["/shipping"],
    6: ["/billing", "/billing-2"],
    7: ["/thank-you-for-your-order"],
}

PRODUCT_SLUGS = {
    "/the-original-mr-fuzzy": 1,
    "/the-forever-love-bear": 2,
    "/the-birthday-sugar-panda": 3,
    "/the-hudson-river-mini-bear": 4,
}


def native(value: Any) -> Any:
    """Convert numpy / pandas scalar values into JSON-safe Python values."""
    if value is None:
        return None
    if isinstance(value, (pd.Timestamp, datetime)):
        return value.isoformat(sep=" ")
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        if np.isnan(value):
            return None
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, float) and np.isnan(value):
        return None
    return value


def money(value: float) -> float:
    return round(float(value), 2)


def ratio(numerator: float, denominator: float, digits: int = 6) -> float | None:
    if denominator == 0:
        return None
    return round(float(numerator) / float(denominator), digits)


def count_distribution(series: pd.Series) -> dict[str, int]:
    counts = series.value_counts().sort_index()
    return {str(native(k)): int(v) for k, v in counts.items()}


def value_distribution(series: pd.Series, dropna: bool = False) -> dict[str, int]:
    counts = series.value_counts(dropna=dropna).sort_index()
    result = {}
    for key, value in counts.items():
        label = "(missing)" if pd.isna(key) else str(key)
        result[label] = int(value)
    return result


def describe_numeric(series: pd.Series) -> dict[str, Any]:
    s = series.dropna()
    return {
        "count": int(s.size),
        "min": money(s.min()) if s.size else None,
        "p25": money(s.quantile(0.25)) if s.size else None,
        "median": money(s.median()) if s.size else None,
        "p75": money(s.quantile(0.75)) if s.size else None,
        "max": money(s.max()) if s.size else None,
        "mean": round(float(s.mean()), 6) if s.size else None,
    }


def file_metadata(path: Path) -> dict[str, Any]:
    raw = path.read_bytes()
    try:
        raw.decode("utf-8")
        encoding = "UTF-8 (decoded successfully)"
    except UnicodeDecodeError:
        encoding = "not valid UTF-8"
    crlf = raw.count(b"\r\n")
    lf = raw.count(b"\n")
    return {
        "file_name": path.name,
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "encoding": encoding,
        "bom_utf8": raw[:3] == b"\xef\xbb\xbf",
        "newline_style": "CRLF" if crlf > 0 and crlf == lf else "LF" if crlf == 0 else "mixed",
        "crlf_count": crlf,
        "lf_count": lf,
    }


def load_tables() -> tuple[dict[str, pd.DataFrame], dict[str, Any]]:
    frames: dict[str, pd.DataFrame] = {}
    load_report: dict[str, Any] = {}

    for table in TABLES:
        path = RAW_DIR / f"{table}.csv"
        meta = file_metadata(path)
        df = pd.read_csv(path)
        raw_dtypes = {col: str(dtype) for col, dtype in df.dtypes.items()}

        date_parse: dict[str, Any] = {}
        if "created_at" in df.columns:
            parsed = pd.to_datetime(
                df["created_at"], format="%Y-%m-%d %H:%M:%S", errors="coerce"
            )
            date_parse = {
                "parsed": int(parsed.notna().sum()),
                "unparsed": int(parsed.isna().sum()),
                "min": native(parsed.min()),
                "max": native(parsed.max()),
            }
            df["created_at"] = parsed

        frames[table] = df
        load_report[table] = {
            **meta,
            "rows": int(len(df)),
            "columns": int(df.shape[1]),
            "raw_pandas_dtypes": raw_dtypes,
            "date_parse": date_parse,
        }
        print(f"Loaded {table}: {len(df):,} rows x {df.shape[1]} columns")

    return frames, load_report


def profile_columns(df: pd.DataFrame, raw_dtypes: dict[str, str]) -> dict[str, Any]:
    columns: dict[str, Any] = {}
    for col in df.columns:
        s = df[col]
        non_null = s.dropna()
        info: dict[str, Any] = {
            "raw_pandas_dtype": raw_dtypes[col],
            "logical_type": LOGICAL_TYPES.get(col, "unknown"),
            "null_count": int(s.isna().sum()),
            "null_pct": ratio(int(s.isna().sum()), len(df)),
            "distinct_non_null": int(non_null.nunique()),
        }

        if pd.api.types.is_datetime64_any_dtype(s):
            info["min"] = native(non_null.min()) if len(non_null) else None
            info["max"] = native(non_null.max()) if len(non_null) else None
        elif pd.api.types.is_numeric_dtype(s):
            info["min"] = money(non_null.min()) if len(non_null) else None
            info["max"] = money(non_null.max()) if len(non_null) else None
            info["sum"] = money(non_null.sum()) if len(non_null) else None
            info["zero_count"] = int((s == 0).sum())
            info["negative_count"] = int((s < 0).sum())
            info["nonpositive_count"] = int((s <= 0).sum())
        else:
            text = non_null.astype(str)
            info["empty_string_count"] = int((text.str.len() == 0).sum())
            info["leading_trailing_whitespace_count"] = int((text != text.str.strip()).sum())
            unique_sorted = sorted(text.unique().tolist())
            info["distinct_values"] = unique_sorted[:25]
            if len(unique_sorted) > 25:
                info["distinct_values_truncated"] = True

        columns[col] = info
    return columns


def build_profile() -> dict[str, Any]:
    frames, load_report = load_tables()
    s = frames["website_sessions"]
    pv = frames["website_pageviews"]
    o = frames["orders"]
    oi = frames["order_items"]
    p = frames["products"]
    r = frames["order_item_refunds"]

    # ------------------------------------------------------------------
    # 1. Table-level profile
    # ------------------------------------------------------------------
    table_profiles: dict[str, Any] = {}
    for table, df in frames.items():
        pk = PRIMARY_KEYS[table]
        raw_dtypes = load_report[table]["raw_pandas_dtypes"]
        date_col = "created_at" if "created_at" in df.columns else None
        table_profiles[table] = {
            "rows": int(len(df)),
            "columns": int(df.shape[1]),
            "candidate_primary_key": pk,
            "pk_duplicate_count": int(df.duplicated(subset=[pk]).sum()),
            "exact_duplicate_rows": int(df.duplicated().sum()),
            "pk_min": int(df[pk].min()),
            "pk_max": int(df[pk].max()),
            "pk_contiguous": bool(df[pk].nunique() == df[pk].max() - df[pk].min() + 1),
            "pk_file_order_monotonic_increasing": bool(df[pk].is_monotonic_increasing),
            "date_min": native(df[date_col].min()) if date_col else None,
            "date_max": native(df[date_col].max()) if date_col else None,
            "column_profile": profile_columns(df, raw_dtypes),
        }

    # ------------------------------------------------------------------
    # 2. Relationship / key integrity
    # ------------------------------------------------------------------
    pk_orphans = {
        "pageviews.website_session_id -> sessions.website_session_id": int(
            (~pv["website_session_id"].isin(s["website_session_id"])).sum()
        ),
        "orders.website_session_id -> sessions.website_session_id": int(
            (~o["website_session_id"].isin(s["website_session_id"])).sum()
        ),
        "orders.user_id -> sessions.user_id": int((~o["user_id"].isin(s["user_id"])).sum()),
        "orders.primary_product_id -> products.product_id": int(
            (~o["primary_product_id"].isin(p["product_id"])).sum()
        ),
        "order_items.order_id -> orders.order_id": int(
            (~oi["order_id"].isin(o["order_id"])).sum()
        ),
        "order_items.product_id -> products.product_id": int(
            (~oi["product_id"].isin(p["product_id"])).sum()
        ),
        "order_item_refunds.order_item_id -> order_items.order_item_id": int(
            (~r["order_item_id"].isin(oi["order_item_id"])).sum()
        ),
        "order_item_refunds.order_id -> orders.order_id": int(
            (~r["order_id"].isin(o["order_id"])).sum()
        ),
    }

    pv_per_session = pv.groupby("website_session_id").size()
    orders_per_session = o.groupby("website_session_id").size()
    items_per_order = oi.groupby("order_id").size()
    refunds_per_item = r.groupby("order_item_id").size()
    refunds_per_order = r.groupby("order_id").size()
    sessions_per_user = s.groupby("user_id").size()
    orders_per_user = o.groupby("user_id").size()

    # Logical user_id consistency: is_repeat_session must be 0 for first session and 1 afterwards.
    s_order = s.sort_values(["user_id", "created_at", "website_session_id"]).copy()
    s_order["user_session_seq"] = s_order.groupby("user_id").cumcount() + 1
    s_order["expected_repeat_flag"] = (s_order["user_session_seq"] > 1).astype("int64")
    repeat_flag_violations = int(
        (s_order["is_repeat_session"] != s_order["expected_repeat_flag"]).sum()
    )
    tied_user_sessions = int(
        (s_order["created_at"] == s_order.groupby("user_id")["created_at"].shift(1)).sum()
    )

    first_sess = s.groupby("user_id")["created_at"].min().rename("first_session_at")
    first_ord = o.groupby("user_id")["created_at"].min().rename("first_order_at")
    user_first = pd.concat([first_sess, first_ord], axis=1, join="inner")

    refund_item_check = r.merge(
        oi[["order_item_id", "order_id", "created_at", "price_usd", "product_id", "is_primary_item"]],
        on="order_item_id",
        how="left",
        suffixes=("", "_item"),
        validate="many_to_one",
    )
    refund_item_check["refund_lag_days"] = (
        refund_item_check["created_at"] - refund_item_check["created_at_item"]
    ).dt.total_seconds() / 86400

    relationships = {
        "primary_key_duplicates": {
            table: table_profiles[table]["pk_duplicate_count"] for table in TABLES
        },
        "foreign_key_orphans": pk_orphans,
        "sessions_to_pageviews": {
            "cardinality_observed": "1 session -> 1..7 pageviews",
            "sessions_without_pageviews": int(len(s) - pv["website_session_id"].nunique()),
            "pageviews_without_session": int(
                (~pv["website_session_id"].isin(s["website_session_id"])).sum()
            ),
            "pageviews_per_session": {
                "min": int(pv_per_session.min()),
                "max": int(pv_per_session.max()),
                "mean": round(float(pv_per_session.mean()), 6),
                "distribution": count_distribution(pv_per_session),
            },
        },
        "sessions_to_orders": {
            "cardinality_observed": "1 session -> 0..1 order",
            "max_orders_per_session": int(orders_per_session.max()),
            "sessions_with_multiple_orders": int((orders_per_session > 1).sum()),
            "sessions_with_order": int(len(orders_per_session)),
            "orders_without_session": int(
                (~o["website_session_id"].isin(s["website_session_id"])).sum()
            ),
            "conversion_ratio": ratio(len(o), len(s)),
        },
        "orders_to_order_items": {
            "cardinality_observed": "1 order -> 1..2 order items",
            "orders_without_items": int(len(o) - oi["order_id"].nunique()),
            "items_without_order": int((~oi["order_id"].isin(o["order_id"])).sum()),
            "items_per_order": {
                "min": int(items_per_order.min()),
                "max": int(items_per_order.max()),
                "mean": round(float(items_per_order.mean()), 6),
                "distribution": count_distribution(items_per_order),
            },
        },
        "order_items_to_refunds": {
            "cardinality_observed": "1 order item -> 0..1 refund in this snapshot",
            "refund_events": int(len(r)),
            "distinct_refunded_order_items": int(r["order_item_id"].nunique()),
            "distinct_refunded_orders": int(r["order_id"].nunique()),
            "max_refunds_per_item": int(refunds_per_item.max()),
            "items_with_multiple_refunds": int((refunds_per_item > 1).sum()),
            "refunds_without_item": int(
                (~r["order_item_id"].isin(oi["order_item_id"])).sum()
            ),
            "refunds_per_order_distribution": count_distribution(refunds_per_order),
            "refund_order_id_mismatches": int(
                (refund_item_check["order_id"] != refund_item_check["order_id_item"]).sum()
            ),
        },
        "products_to_order_items_and_primary_orders": {
            "cardinality_observed": "1 product -> 0..N order items; 1 product -> 0..N primary orders",
            "products_with_order_items": int(oi["product_id"].nunique()),
            "products_with_primary_orders": int(o["primary_product_id"].nunique()),
            "order_items_without_product": int((~oi["product_id"].isin(p["product_id"])).sum()),
            "orders_without_primary_product": int(
                (~o["primary_product_id"].isin(p["product_id"])).sum()
            ),
        },
        "logical_customer_user_id": {
            "note": "user_id is a logical customer key shared by sessions and orders; no users source table exists.",
            "distinct_users": int(s["user_id"].nunique()),
            "sessions_per_user": {
                "min": int(sessions_per_user.min()),
                "max": int(sessions_per_user.max()),
                "distribution": count_distribution(sessions_per_user),
            },
            "users_with_multiple_sessions": int((sessions_per_user > 1).sum()),
            "ordering_users": int(len(orders_per_user)),
            "non_ordering_users": int(s["user_id"].nunique() - len(orders_per_user)),
            "orders_per_ordering_user": count_distribution(orders_per_user),
            "repeat_buyers_2plus_orders": int((orders_per_user >= 2).sum()),
            "first_session_repeat_flag_1": int(
                s_order.loc[s_order["user_session_seq"] == 1, "is_repeat_session"].sum()
            ),
            "repeat_flag_violations_vs_user_sequence": repeat_flag_violations,
            "tied_session_timestamps_within_user": tied_user_sessions,
            "users_with_first_order_before_first_session": int(
                (user_first["first_order_at"] < user_first["first_session_at"]).sum()
            ),
            "order_user_session_user_mismatches": int(
                o.merge(
                    s[["website_session_id", "user_id"]],
                    on="website_session_id",
                    how="left",
                    suffixes=("", "_session"),
                )
                .eval("user_id != user_id_session")
                .sum()
            ),
        },
    }

    # ------------------------------------------------------------------
    # 3. Cross-table logical consistency and reconciliation
    # ------------------------------------------------------------------
    pv_min = pv.groupby("website_session_id")["created_at"].min().rename("first_pv_at")
    pv_max = pv.groupby("website_session_id")["created_at"].max().rename("last_pv_at")
    session_times = s[["website_session_id", "created_at"]].merge(
        pv_min, on="website_session_id", how="left"
    ).merge(pv_max, on="website_session_id", how="left")
    session_times["first_pv_delta_sec"] = (
        session_times["first_pv_at"] - session_times["created_at"]
    ).dt.total_seconds()

    last_pv = (
        pv.sort_values(["website_session_id", "created_at", "website_pageview_id"])
        .groupby("website_session_id")
        .tail(1)[["website_session_id", "created_at", "pageview_url"]]
    )
    order_last_pv = o.merge(
        last_pv, on="website_session_id", how="left", suffixes=("", "_last_pv")
    )
    thank_you_pv = pv[pv["pageview_url"] == "/thank-you-for-your-order"]
    order_thank_you = o.merge(
        thank_you_pv[["website_session_id", "created_at"]],
        on="website_session_id",
        how="left",
        suffixes=("", "_thank_you"),
    )

    item_agg = oi.groupby("order_id").agg(
        n_items=("order_item_id", "size"),
        n_primary_items=("is_primary_item", "sum"),
        item_price_sum=("price_usd", "sum"),
        item_cogs_sum=("cogs_usd", "sum"),
        distinct_products=("product_id", "nunique"),
        n_secondary_items=("is_primary_item", lambda x: int((x == 0).sum())),
    )
    order_items_check = o.merge(item_agg, on="order_id", how="left", validate="one_to_one")
    primary_item_products = (
        oi.loc[oi["is_primary_item"] == 1, ["order_id", "product_id"]]
        .rename(columns={"product_id": "primary_item_product_id"})
    )
    order_items_check = order_items_check.merge(
        primary_item_products, on="order_id", how="left", validate="one_to_one"
    )

    item_created_check = oi.merge(
        o[["order_id", "created_at"]],
        on="order_id",
        how="left",
        suffixes=("", "_order"),
        validate="many_to_one",
    )

    logical_consistency = {
        "session_created_at_equals_first_pageview": int(
            (session_times["first_pv_delta_sec"] == 0).sum()
        ),
        "session_created_at_before_first_pageview": int(
            (session_times["first_pv_delta_sec"] > 0).sum()
        ),
        "session_created_at_after_first_pageview": int(
            (session_times["first_pv_delta_sec"] < 0).sum()
        ),
        "order_created_at_equals_last_pageview": int(
            (order_last_pv["created_at"] == order_last_pv["created_at_last_pv"]).sum()
        ),
        "order_last_pageview_is_thank_you": int(
            (order_last_pv["pageview_url"] == "/thank-you-for-your-order").sum()
        ),
        "order_created_at_equals_thank_you_pageview": int(
            (order_thank_you["created_at"] == order_thank_you["created_at_thank_you"]).sum()
        ),
        "thank_you_pageviews": int(len(thank_you_pv)),
        "thank_you_pageview_sessions_without_order": int(
            (~thank_you_pv["website_session_id"].isin(o["website_session_id"])).sum()
        ),
        "orders_without_thank_you_pageview": int(
            (~o["website_session_id"].isin(thank_you_pv["website_session_id"])).sum()
        ),
        "orders_items_purchased_equals_item_row_count": int(
            (order_items_check["items_purchased"] == order_items_check["n_items"]).sum()
        ),
        "orders_price_equals_sum_item_price": int(
            np.isclose(
                order_items_check["price_usd"], order_items_check["item_price_sum"], atol=0.005
            ).sum()
        ),
        "orders_cogs_equals_sum_item_cogs": int(
            np.isclose(
                order_items_check["cogs_usd"], order_items_check["item_cogs_sum"], atol=0.005
            ).sum()
        ),
        "orders_with_exactly_one_primary_item": int(
            (order_items_check["n_primary_items"] == 1).sum()
        ),
        "orders_primary_product_matches_primary_item": int(
            (
                order_items_check["primary_product_id"]
                == order_items_check["primary_item_product_id"]
            ).sum()
        ),
        "orders_with_duplicate_product_lines": int(
            (order_items_check["distinct_products"] != order_items_check["n_items"]).sum()
        ),
        "order_items_created_at_equals_order_created_at": int(
            (item_created_check["created_at"] == item_created_check["created_at_order"]).sum()
        ),
        "refunds_amount_equals_item_price": int(
            np.isclose(
                refund_item_check["refund_amount_usd"], refund_item_check["price_usd"], atol=0.005
            ).sum()
        ),
        "refunds_amount_below_item_price": int(
            (refund_item_check["refund_amount_usd"] < refund_item_check["price_usd"] - 0.005).sum()
        ),
        "refunds_amount_above_item_price": int(
            (refund_item_check["refund_amount_usd"] > refund_item_check["price_usd"] + 0.005).sum()
        ),
        "refunds_before_order": int(
            (refund_item_check["refund_lag_days"] < 0).sum()
        ),
        "refund_lag_days": {
            "min": round(float(refund_item_check["refund_lag_days"].min()), 6),
            "median": round(float(refund_item_check["refund_lag_days"].median()), 6),
            "max": round(float(refund_item_check["refund_lag_days"].max()), 6),
        },
        "pageview_timestamp_ties_global": int(pv["created_at"].duplicated().sum()),
        "pageview_timestamp_ties_within_session": int(
            pv.duplicated(subset=["website_session_id", "created_at"]).sum()
        ),
        "duplicate_pageview_url_within_session": int(
            pv.duplicated(subset=["website_session_id", "pageview_url"]).sum()
        ),
        "session_timestamp_ties_global": int(s["created_at"].duplicated().sum()),
        "order_timestamp_ties_global": int(o["created_at"].duplicated().sum()),
    }

    # ------------------------------------------------------------------
    # 4. Missing UTM / referrer analysis
    # ------------------------------------------------------------------
    s_flags = s.copy()
    s_flags["utm_missing"] = s_flags["utm_source"].isna()
    s_flags["referer_missing"] = s_flags["http_referer"].isna()
    s_flags["all_utm_missing"] = s_flags[["utm_source", "utm_campaign", "utm_content"]].isna().all(
        axis=1
    )
    s_flags["any_utm_missing"] = s_flags[["utm_source", "utm_campaign", "utm_content"]].isna().any(
        axis=1
    )

    utm_breakdown = {
        "any_utm_null": int(s_flags["any_utm_missing"].sum()),
        "all_utm_null": int(s_flags["all_utm_missing"].sum()),
        "partial_utm_null": int(
            (s_flags["any_utm_missing"] & ~s_flags["all_utm_missing"]).sum()
        ),
        "utm_missing_without_referer": int(
            (s_flags["utm_missing"] & s_flags["referer_missing"]).sum()
        ),
        "utm_missing_with_referer": int(
            (s_flags["utm_missing"] & ~s_flags["referer_missing"]).sum()
        ),
        "referer_missing_total": int(s_flags["referer_missing"].sum()),
        "utm_missing_total": int(s_flags["utm_missing"].sum()),
        "utm_missing_share_of_all_sessions": ratio(int(s_flags["utm_missing"].sum()), len(s)),
        "by_repeat_session": {
            str(k): {
                "sessions": int(v["sessions"]),
                "utm_missing": int(v["utm_missing"]),
                "utm_missing_rate": ratio(int(v["utm_missing"]), int(v["sessions"])),
                "referer_missing": int(v["referer_missing"]),
            }
            for k, v in s_flags.groupby("is_repeat_session")
            .agg(
                sessions=("website_session_id", "size"),
                utm_missing=("utm_missing", "sum"),
                referer_missing=("referer_missing", "sum"),
            )
            .iterrows()
        },
        "missing_utm_by_present_referer": value_distribution(
            s_flags.loc[s_flags["utm_missing"], "http_referer"], dropna=True
        ),
        "missing_utm_with_referer_missing": int(
            (s_flags["utm_missing"] & s_flags["referer_missing"]).sum()
        ),
        "utm_source_counts_including_missing": value_distribution(
            s_flags["utm_source"], dropna=False
        ),
        "utm_source_by_repeat_flag": {
            ("(missing)" if pd.isna(k) else str(k)): {
                "is_repeat_0": int(v.get(0, 0)),
                "is_repeat_1": int(v.get(1, 0)),
            }
            for k, v in s.groupby("utm_source", dropna=False)["is_repeat_session"]
            .value_counts()
            .unstack(fill_value=0)
            .iterrows()
        },
        "device_by_utm_missing": {
            str(k): {"utm_present": int(v[False]), "utm_missing": int(v[True])}
            for k, v in s_flags.groupby("device_type")["utm_missing"]
            .value_counts()
            .unstack(fill_value=0)
            .iterrows()
        },
    }

    # ------------------------------------------------------------------
    # 5. Funnel structure and pageview timing
    # ------------------------------------------------------------------
    pv_sorted = pv.sort_values(
        ["website_session_id", "created_at", "website_pageview_id"]
    ).reset_index(drop=True)
    pv_sorted["step"] = pv_sorted.groupby("website_session_id").cumcount() + 1
    pv_sorted["next_created_at"] = pv_sorted.groupby("website_session_id")["created_at"].shift(-1)
    pv_sorted["seconds_to_next_pageview"] = (
        pv_sorted["next_created_at"] - pv_sorted["created_at"]
    ).dt.total_seconds()
    pv_sorted["valid_canonical_step"] = [
        url in CANONICAL_FUNNEL.get(int(step), [])
        for step, url in zip(pv_sorted["step"], pv_sorted["pageview_url"])
    ]

    step_counts = (
        pv_sorted.groupby("step")["website_session_id"].nunique().reindex(range(1, 8), fill_value=0)
    )
    funnel_steps: list[dict[str, Any]] = []
    for step in range(1, 8):
        sessions_at_step = int(step_counts.loc[step])
        next_sessions = int(step_counts.loc[step + 1]) if step < 7 else None
        funnel_steps.append(
            {
                "step": step,
                "sessions": sessions_at_step,
                "urls": {
                    str(k): int(v)
                    for k, v in pv_sorted.loc[pv_sorted["step"] == step, "pageview_url"]
                    .value_counts()
                    .sort_index()
                    .items()
                },
                "next_step_sessions": next_sessions,
                "dropped_sessions": sessions_at_step - next_sessions if step < 7 else None,
                "drop_off_rate_from_step": ratio(sessions_at_step - next_sessions, sessions_at_step)
                if step < 7
                else None,
            }
        )

    paths = pv_sorted.groupby("website_session_id")["pageview_url"].apply(" > ".join)
    gap_stats = describe_numeric(pv_sorted["seconds_to_next_pageview"])
    session_duration = (
        pv_sorted.groupby("website_session_id")["created_at"].agg(lambda x: (x.max() - x.min()).total_seconds())
    )
    duration_stats = describe_numeric(session_duration)

    funnel = {
        "unique_paths": int(paths.nunique()),
        "invalid_canonical_step_rows": int((~pv_sorted["valid_canonical_step"]).sum()),
        "steps": funnel_steps,
        "pageviews_per_session": count_distribution(pv_per_session),
        "pageview_gap_seconds": {
            **gap_stats,
            "negative_count": int((pv_sorted["seconds_to_next_pageview"] < 0).sum()),
            "zero_count": int((pv_sorted["seconds_to_next_pageview"] == 0).sum()),
            "measurable_intervals": int(pv_sorted["seconds_to_next_pageview"].notna().sum()),
            "unmeasurable_final_pageviews": int(
                pv_sorted["seconds_to_next_pageview"].isna().sum()
            ),
        },
        "session_duration_seconds_last_minus_first": duration_stats,
        "top_paths": {
            str(k): int(v) for k, v in paths.value_counts().head(10).items()
        },
    }

    # ------------------------------------------------------------------
    # 6. Product timeline and time coverage / censoring
    # ------------------------------------------------------------------
    pv_product = pv[pv["pageview_url"].isin(PRODUCT_SLUGS)].copy()
    pv_product["product_id"] = pv_product["pageview_url"].map(PRODUCT_SLUGS)
    pv_product_first = pv_product.groupby("product_id")["created_at"].min()

    product_timeline: dict[str, Any] = {}
    for _, product_row in p.sort_values("product_id").iterrows():
        pid = int(product_row["product_id"])
        items_p = oi[oi["product_id"] == pid]
        primary_p = items_p[items_p["is_primary_item"] == 1]
        secondary_p = items_p[items_p["is_primary_item"] == 0]
        product_timeline[str(pid)] = {
            "product_name": product_row["product_name"],
            "product_created_at": native(product_row["created_at"]),
            "first_product_pageview_at": native(pv_product_first.get(pid)),
            "first_order_item_at": native(items_p["created_at"].min()),
            "first_primary_order_item_at": native(primary_p["created_at"].min()),
            "first_secondary_order_item_at": native(secondary_p["created_at"].min()),
            "order_items": int(len(items_p)),
            "primary_order_items": int(len(primary_p)),
            "secondary_order_items": int(len(secondary_p)),
            "pageviews": int((pv["pageview_url"] == pv_product.loc[pv_product["product_id"] == pid, "pageview_url"].iloc[0]).sum())
            if (pv_product["product_id"] == pid).any()
            else 0,
        }

    # Product page / item events before the product's catalog creation timestamp.
    pv_product_merged = pv_product.merge(
        p[["product_id", "created_at"]],
        on="product_id",
        how="left",
        suffixes=("", "_product"),
    )
    oi_product_merged = oi.merge(
        p[["product_id", "created_at"]],
        on="product_id",
        how="left",
        suffixes=("", "_product"),
    )

    orders_dates = set(o["created_at"].dt.normalize().unique())
    sessions_dates = set(s["created_at"].dt.normalize().unique())
    calendar_dates = pd.date_range(s["created_at"].min().normalize(), s["created_at"].max().normalize(), freq="D")
    missing_order_dates = [d for d in calendar_dates if d not in orders_dates]
    max_refund_lag = float(refund_item_check["refund_lag_days"].max())
    refund_snapshot_max = r["created_at"].max()
    full_window_cutoff = refund_snapshot_max - pd.Timedelta(days=max_refund_lag)
    orders_after_cutoff = o[o["created_at"] > full_window_cutoff]

    time_coverage = {
        "sessions_min": native(s["created_at"].min()),
        "sessions_max": native(s["created_at"].max()),
        "pageviews_min": native(pv["created_at"].min()),
        "pageviews_max": native(pv["created_at"].max()),
        "orders_min": native(o["created_at"].min()),
        "orders_max": native(o["created_at"].max()),
        "order_items_min": native(oi["created_at"].min()),
        "order_items_max": native(oi["created_at"].max()),
        "refunds_min": native(r["created_at"].min()),
        "refunds_max": native(r["created_at"].max()),
        "products_min": native(p["created_at"].min()),
        "products_max": native(p["created_at"].max()),
        "calendar_days_in_session_range": int(len(calendar_dates)),
        "sessions_dates_present": int(len(sessions_dates)),
        "orders_dates_present": int(len(orders_dates)),
        "orders_missing_calendar_dates": [
            {
                "date": str(d.date()),
                "sessions_on_date": int((s["created_at"].dt.normalize() == d).sum()),
            }
            for d in missing_order_dates
        ],
        "sessions_on_last_data_date": int(
            (s["created_at"].dt.normalize() == s["created_at"].max().normalize()).sum()
        ),
        "orders_on_last_data_date": int(
            (o["created_at"].dt.normalize() == o["created_at"].max().normalize()).sum()
        ),
        "refund_full_observation_cutoff": native(full_window_cutoff),
        "orders_after_full_refund_window_cutoff": int(len(orders_after_cutoff)),
        "refund_window_note": (
            "Maximum observed refund lag is used as the empirical refund observation window; "
            "orders after the cutoff have incomplete refund follow-up in this snapshot."
        ),
        "month_range": {
            "first_month": str(s["created_at"].min().to_period("M")),
            "last_month": str(s["created_at"].max().to_period("M")),
            "months": int(
                (s["created_at"].max().to_period("M") - s["created_at"].min().to_period("M")).n
                + 1
            ),
        },
    }

    # ------------------------------------------------------------------
    # 7. Baseline reconciliation totals (not final business insights)
    # ------------------------------------------------------------------
    gross_revenue = float(o["price_usd"].sum())
    total_cogs = float(o["cogs_usd"].sum())
    total_refunds = float(r["refund_amount_usd"].sum())
    refunded_orders = int(r["order_id"].nunique())
    refunded_items = int(r["order_item_id"].nunique())
    ordering_users = int(o["user_id"].nunique())
    users_with_2plus_orders = int((orders_per_user >= 2).sum())
    orders_from_2plus_buyers = int(orders_per_user[orders_per_user >= 2].sum())
    revenue_from_2plus_buyers = float(
        o[o["user_id"].isin(orders_per_user[orders_per_user >= 2].index)]["price_usd"].sum()
    )

    baseline = {
        "total_records_all_tables": int(sum(len(df) for df in frames.values())),
        "total_columns_all_tables": int(sum(df.shape[1] for df in frames.values())),
        "total_cells_all_tables": int(sum(df.size for df in frames.values())),
        "total_null_cells_all_tables": int(sum(int(df.isna().sum().sum()) for df in frames.values())),
        "total_sessions": int(len(s)),
        "total_pageviews": int(len(pv)),
        "total_orders": int(len(o)),
        "total_order_items": int(len(oi)),
        "total_products": int(len(p)),
        "total_refunds": int(len(r)),
        "total_units_purchased_on_orders": int(o["items_purchased"].sum()),
        "gross_revenue_usd": money(gross_revenue),
        "total_cogs_usd": money(total_cogs),
        "gross_profit_before_refunds_usd": money(gross_revenue - total_cogs),
        "gross_margin_before_refunds": ratio(gross_revenue - total_cogs, gross_revenue),
        "total_refund_amount_usd": money(total_refunds),
        "net_revenue_after_refunds_usd": money(gross_revenue - total_refunds),
        "conversion_rate_orders_over_sessions": ratio(len(o), len(s)),
        "average_order_value_usd": money(gross_revenue / len(o)),
        "refund_rate_item_count": ratio(refunded_items, len(oi)),
        "refund_rate_order_count_any_refund": ratio(refunded_orders, len(o)),
        "refund_rate_gross_revenue": ratio(total_refunds, gross_revenue),
        "ordering_users": ordering_users,
        "buyer_share_of_users": ratio(ordering_users, int(s["user_id"].nunique())),
        "repeat_buyers_2plus_orders": users_with_2plus_orders,
        "orders_from_repeat_buyers": orders_from_2plus_buyers,
        "gross_revenue_from_repeat_buyers_usd": money(revenue_from_2plus_buyers),
    }
    orders_with_session_flags = o.merge(
        s[["website_session_id", "is_repeat_session", "device_type"]],
        on="website_session_id",
        how="left",
        validate="many_to_one",
    )
    baseline["orders_on_repeat_sessions"] = int(
        (orders_with_session_flags["is_repeat_session"] == 1).sum()
    )
    baseline["orders_on_new_sessions"] = int(
        (orders_with_session_flags["is_repeat_session"] == 0).sum()
    )

    # ------------------------------------------------------------------
    # 8. Assemble report
    # ------------------------------------------------------------------
    profile: dict[str, Any] = {
        "meta": {
            "phase": "Phase 01 - Business Understanding & Data Understanding",
            "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "project_root": str(PROJECT_ROOT),
            "raw_directory": str(RAW_DIR),
            "currency_assumption": "All *_usd columns are USD; no currency conversion is applied.",
            "timestamp_assumption": "created_at values are naive timestamps; no timezone metadata exists in source files.",
        },
        "raw_files": load_report,
        "table_profiles": table_profiles,
        "relationships": relationships,
        "logical_consistency": logical_consistency,
        "utm_and_referer": utm_breakdown,
        "funnel": funnel,
        "product_timeline": product_timeline,
        "product_launch_checks": {
            "product_pageviews_before_product_created": int(
                (pv_product_merged["created_at"] < pv_product_merged["created_at_product"]).sum()
            ),
            "order_items_before_product_created": int(
                (oi_product_merged["created_at"] < oi_product_merged["created_at_product"]).sum()
            ),
            "primary_order_items_before_first_product_pageview": {
                str(pid): int(
                    (
                        oi.loc[
                            (oi["product_id"] == pid) & (oi["is_primary_item"] == 1),
                            "created_at",
                        ]
                        < pv_product_first.get(pid, pd.Timestamp.max)
                    ).sum()
                )
                for pid in sorted(p["product_id"].tolist())
            },
        },
        "time_coverage": time_coverage,
        "baseline_reconciliation": baseline,
        "urls": value_distribution(pv["pageview_url"]),
        "utm_combinations": {
            " | ".join(
                ["(missing)" if pd.isna(v) else str(v) for v in key]
            ): int(count)
            for key, count in s.groupby(
                ["utm_source", "utm_campaign", "utm_content", "device_type", "http_referer"],
                dropna=False,
            )
            .size()
            .sort_values(ascending=False)
            .items()
        },
    }

    return profile


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Output JSON path")
    args = parser.parse_args()

    if not RAW_DIR.exists():
        raise FileNotFoundError(f"Raw data directory not found: {RAW_DIR}")

    profile = build_profile()
    output_path = args.output if args.output.is_absolute() else PROJECT_ROOT / args.output
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(profile, indent=2, ensure_ascii=False, allow_nan=False),
        encoding="utf-8",
    )
    print(f"\nWrote profile to {output_path}")
    print(
        "Rows: {:,} | Columns: {} | Sessions: {:,} | Orders: {:,} | Gross revenue: ${:,.2f}".format(
            profile["baseline_reconciliation"]["total_records_all_tables"],
            profile["baseline_reconciliation"]["total_columns_all_tables"],
            profile["baseline_reconciliation"]["total_sessions"],
            profile["baseline_reconciliation"]["total_orders"],
            profile["baseline_reconciliation"]["gross_revenue_usd"],
        )
    )


if __name__ == "__main__":
    main()
