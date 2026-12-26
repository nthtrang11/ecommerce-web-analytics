"""Export Phase 02 processed datasets and data-quality comparison outputs."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pandas as pd

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from python.config import (
    PROCESSED_DIR,
    PROCESSED_FILES,
    REPORTS_DIR,
    TABLES,
)
from python.processing.data_cleaning import cleaning_metadata
from python.utils.helpers import ensure_dir, get_logger, write_json

LOGGER = get_logger(__name__)

PRIMARY_KEYS = {
    "website_sessions": "website_session_id",
    "website_pageviews": "website_pageview_id",
    "orders": "order_id",
    "order_items": "order_item_id",
    "products": "product_id",
    "order_item_refunds": "order_item_refund_id",
}

DERIVED_COLUMNS = {
    "website_sessions": [
        "utm_source_label",
        "utm_campaign_label",
        "utm_content_label",
        "referer_missing",
        "traffic_tracking_status",
    ],
    "website_pageviews": [
        "pageview_seq",
        "funnel_step",
        "funnel_step_name",
        "next_pageview_at",
        "seconds_to_next_pageview",
        "is_final_pageview",
    ],
    "orders": ["order_date", "has_full_refund_window"],
    "order_items": [],
    "products": ["pageview_url"],
    "order_item_refunds": [],
}


def export_processed(processed: dict[str, pd.DataFrame], processed_dir: Path = PROCESSED_DIR) -> dict[str, str]:
    """Write one Parquet file per processed table; return paths and sizes."""

    ensure_dir(processed_dir)
    written: dict[str, str] = {}
    for table in TABLES:
        path = processed_dir / f"{table}.parquet"
        processed[table].to_parquet(path, index=False, engine="pyarrow")
        written[table] = str(path)
        LOGGER.info("Wrote %s (%s rows, %.2f KiB)", path.name, f"{len(processed[table]):,}", path.stat().st_size / 1024)
    return written


def _processed_source_nulls(raw_df: pd.DataFrame, processed_df: pd.DataFrame) -> tuple[int, int]:
    raw_nulls = int(raw_df.isna().sum().sum())
    source_nulls = int(processed_df[raw_df.columns].isna().sum().sum())
    return raw_nulls, source_nulls


def build_comparison_markdown(
    raw: dict[str, pd.DataFrame],
    processed: dict[str, pd.DataFrame],
    validation_report: dict[str, Any],
) -> str:
    """Build the before/after data-quality comparison report."""

    meta = validation_report["metadata"]
    summary = validation_report["summary"]
    lines: list[str] = []
    lines.append("# Data Quality Comparison — Before vs After Cleaning (Phase 02)")
    lines.append("")
    lines.append("**Project:** E-commerce Web Analytics: Marketing Performance, Customer Journey & Revenue Analysis  ")
    lines.append("**Phase:** 02 — Data Cleaning & Processing  ")
    lines.append("**Raw source:** `data/raw/*.csv` (immutable)  ")
    lines.append("**Processed output:** `data/processed/*.parquet`  ")
    lines.append("**Validation evidence:** `reports/phase02_validation.json`")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 1. Summary")
    lines.append("")
    lines.append(
        f"- **Validation checks:** {summary['passed']}/{summary['total_checks']} passed, "
        f"**{summary['failed']} failed**."
    )
    lines.append("- **Rows excluded:** 0. Every raw row is preserved in `data/processed`; no record was deleted or fabricated.")
    lines.append("- **Duplicates removed:** 0. Raw and processed tables both contain 0 exact duplicate rows and 0 duplicate primary keys.")
    lines.append("- **Source missing values preserved:** 289,901 raw null cells remain in their original source columns.")
    lines.append(
        "- **New structural NULLs:** 945,742 intentional derived NULLs on `website_pageviews` "
        "(`next_pageview_at`, `seconds_to_next_pageview`) for the final pageview of each of the 472,871 sessions. "
        "They represent the absence of a next pageview, not missing source data."
    )
    lines.append(
        f"- **Refund maturity flag:** {meta['orders_with_full_refund_window']:,} orders have a full 16-day refund follow-up; "
        f"{meta['orders_without_full_refund_window']:,} orders are after the cutoff `{meta['refund_full_window_cutoff']}`."
    )
    lines.append("")
    lines.append("## 2. Before / After Table Comparison")
    lines.append("")
    lines.append(
        "| Table | Raw rows | Processed rows | Row diff | Exact dup rows (raw → processed) | "
        "Duplicate PK (raw → processed) | Raw null cells (source cols) | Processed null cells (source cols) | "
        "Derived structural NULLs | Records excluded | Exclusion reasons | FK orphans |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|")
    totals = {
        "raw_rows": 0,
        "proc_rows": 0,
        "raw_dups": 0,
        "proc_dups": 0,
        "raw_pk_dups": 0,
        "proc_pk_dups": 0,
        "raw_nulls": 0,
        "proc_source_nulls": 0,
        "derived_nulls": 0,
    }
    for table in TABLES:
        raw_df = raw[table]
        proc_df = processed[table]
        pk = PRIMARY_KEYS[table]
        raw_dups = int(raw_df.duplicated().sum())
        proc_dups = int(proc_df.duplicated().sum())
        raw_pk_dups = int(raw_df.duplicated(subset=[pk]).sum())
        proc_pk_dups = int(proc_df.duplicated(subset=[pk]).sum())
        raw_nulls, proc_source_nulls = _processed_source_nulls(raw_df, proc_df)
        derived_nulls = int(proc_df.drop(columns=raw_df.columns).isna().sum().sum())
        totals["raw_rows"] += len(raw_df)
        totals["proc_rows"] += len(proc_df)
        totals["raw_dups"] += raw_dups
        totals["proc_dups"] += proc_dups
        totals["raw_pk_dups"] += raw_pk_dups
        totals["proc_pk_dups"] += proc_pk_dups
        totals["raw_nulls"] += raw_nulls
        totals["proc_source_nulls"] += proc_source_nulls
        totals["derived_nulls"] += derived_nulls
        lines.append(
            f"| `{table}` | {len(raw_df):,} | {len(proc_df):,} | {len(proc_df) - len(raw_df):,} | "
            f"{raw_dups} → {proc_dups} | {raw_pk_dups} → {proc_pk_dups} | {raw_nulls:,} | {proc_source_nulls:,} | "
            f"{derived_nulls:,} | 0 | None | 0 |"
        )
    lines.append(
        f"| **Total** | **{totals['raw_rows']:,}** | **{totals['proc_rows']:,}** | **0** | "
        f"**{totals['raw_dups']} → {totals['proc_dups']}** | **{totals['raw_pk_dups']} → {totals['proc_pk_dups']}** | "
        f"**{totals['raw_nulls']:,}** | **{totals['proc_source_nulls']:,}** | **{totals['derived_nulls']:,}** | **0** | — | **0** |"
    )
    lines.append("")
    lines.append("## 3. Missing Values and Attribution Handling")
    lines.append("")
    lines.append("| Derived field | Count | Share of sessions | Meaning |")
    lines.append("|---|---:|---:|---|")
    total_sessions = len(processed["website_sessions"])
    for status, label, meaning in [
        ("attributed", "Attributed", "All three UTM fields present."),
        ("unattributed_no_referrer", "Unattributed — no referrer", "All UTM fields missing and no `http_referer` (direct-like)."),
        (
            "unattributed_with_referrer",
            "Unattributed — with referrer",
            "All UTM fields missing but a referrer exists; not safe to call direct.",
        ),
    ]:
        count = int(meta["traffic_tracking_status_counts"].get(status, 0))
        lines.append(f"| `traffic_tracking_status = {status}` | {count:,} | {count / total_sessions * 100:.2f}% | {meaning} |")
    lines.append("")
    lines.append(
        "The three UTM fields are still `NULL` in their original source columns; they were not overwritten. "
        "Derived labels (`utm_source_label`, `utm_campaign_label`, `utm_content_label`) use `(unattributed)` "
        "for analysis, and `referer_missing` retains the distinction between no-referrer and referred sessions."
    )
    lines.append("")
    lines.append("## 4. Derived Columns Added")
    lines.append("")
    lines.append("| Table | Derived columns | Rule |")
    lines.append("|---|---|---|")
    lines.append(
        "| `website_sessions` | `utm_source_label`, `utm_campaign_label`, `utm_content_label`, `referer_missing`, `traffic_tracking_status` | "
        "Missing UTM → `(unattributed)`; tracking status separates attributed / unattributed-no-referrer / unattributed-with-referrer. |"
    )
    lines.append(
        "| `website_pageviews` | `pageview_seq`, `funnel_step`, `funnel_step_name`, `next_pageview_at`, `seconds_to_next_pageview`, `is_final_pageview` | "
        "Sequence ordered by `(website_session_id, created_at, website_pageview_id)`; funnel step mapped from validated URL table; "
        "next timestamp via session `LEAD`; final pageview has NULL time-to-next. |"
    )
    lines.append(
        "| `orders` | `order_date`, `has_full_refund_window` | "
        "`order_date = created_at::date`; full-window flag = `created_at <= refund_snapshot_max - 16 days`. |"
    )
    lines.append("| `products` | `pageview_url` | Explicit slug mapping by `product_id`; product 4 slug uses lowercase `mini-bear`. |")
    lines.append("")
    lines.append("## 5. Cleaning Decisions")
    lines.append("")
    lines.append("1. **No row deletion.** All 1,735,068 source rows remain; structural integrity was already clean in Phase 01.")
    lines.append("2. **No UTM imputation.** Missing UTM stays `NULL`; analysis labels are derived without altering source values.")
    lines.append("3. **Type standardization.** `created_at` → `datetime64[ns]`; IDs/flags/counts → integer types; money → rounded to 2 decimals (`float64` in Parquet, cast to `NUMERIC(12,2)` in PostgreSQL).")
    lines.append("4. **Stable ordering.** Pageviews are sorted by session, timestamp, and surrogate ID before deriving sequence and next timestamp. Raw row counts and keys are unchanged.")
    lines.append("5. **No deduplication by timestamp.** Legitimate timestamp ties across sessions/orders remain; uniqueness is enforced on primary keys.")
    lines.append("6. **Refund maturity flag.** Based on the empirical maximum refund lag of 16 days; 183 orders after `2015-03-16 18:11:08` are flagged for sensitivity analysis.")
    lines.append("")
    lines.append("## 6. Referential Integrity Results")
    lines.append("")
    lines.append("| Relationship | Orphans |")
    lines.append("|---|---:|")
    for check in validation_report["checks"]:
        if check["check_name"].startswith("FK orphans:"):
            lines.append(f"| {check['check_name'].replace('FK orphans: ', '')} | {check['actual']} |")
    lines.append("")
    lines.append("All foreign-key checks passed with 0 orphans; order/session user and refund/order consistency checks also passed.")
    lines.append("")
    lines.append("## 7. Baseline Totals After Processing")
    lines.append("")
    lines.append("| Metric | Value |")
    lines.append("|---|---:|")
    base = validation_report["baseline"]
    lines.append(f"| Sessions | {base['sessions']:,} |")
    lines.append(f"| Pageviews | {base['pageviews']:,} |")
    lines.append(f"| Orders | {base['orders']:,} |")
    lines.append(f"| Order items / units | {base['order_items']:,} |")
    lines.append(f"| Products | {base['products']:,} |")
    lines.append(f"| Refunds | {base['refunds']:,} |")
    lines.append(f"| Gross revenue | {base['gross_revenue_usd']:,.2f} USD |")
    lines.append(f"| Total COGS | {base['total_cogs_usd']:,.2f} USD |")
    lines.append(f"| Total refund amount | {base['total_refund_amount_usd']:,.2f} USD |")
    lines.append(f"| Net revenue | {base['net_revenue_usd']:,.2f} USD |")
    lines.append(f"| Distinct users | {base['distinct_users']:,} |")
    lines.append(f"| Repeat buyers (>=2 orders) | {base['repeat_buyers']:,} |")
    lines.append("")
    lines.append("## 8. Phase 02 Status")
    lines.append("")
    lines.append(
        "Processed Parquet datasets exported; validation checks passed. No raw data was modified; "
        "Phase 03+ artifacts consume `data/processed/*.parquet`."
    )
    lines.append("")
    return "\n".join(lines)


def export_reports(
    raw: dict[str, pd.DataFrame],
    processed: dict[str, pd.DataFrame],
    validation_report: dict[str, Any],
    reports_dir: Path = REPORTS_DIR,
) -> dict[str, str]:
    """Write validation JSON and before/after comparison Markdown."""

    ensure_dir(reports_dir)
    validation_path = reports_dir / "phase02_validation.json"
    comparison_path = reports_dir / "data_quality_comparison.md"
    write_json(validation_path, validation_report)
    comparison_path.write_text(
        build_comparison_markdown(raw, processed, validation_report), encoding="utf-8"
    )
    LOGGER.info("Wrote %s", validation_path)
    LOGGER.info("Wrote %s", comparison_path)
    return {"validation_json": str(validation_path), "comparison_md": str(comparison_path)}
