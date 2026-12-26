# Data Quality Comparison — Before vs After Cleaning (Phase 02)

**Project:** E-commerce Web Analytics: Marketing Performance, Customer Journey & Revenue Analysis  
**Phase:** 02 — Data Cleaning & Processing  
**Raw source:** `data/raw/*.csv` (immutable)  
**Processed output:** `data/processed/*.parquet`  
**Validation evidence:** `reports/phase02_validation.json`

---

## 1. Summary

- **Validation checks:** 119/119 passed, **0 failed**.
- **Rows excluded:** 0. Every raw row is preserved in `data/processed`; no record was deleted or fabricated.
- **Duplicates removed:** 0. Raw and processed tables both contain 0 exact duplicate rows and 0 duplicate primary keys.
- **Source missing values preserved:** 289,901 raw null cells remain in their original source columns.
- **New structural NULLs:** 945,742 intentional derived NULLs on `website_pageviews` (`next_pageview_at`, `seconds_to_next_pageview`) for the final pageview of each of the 472,871 sessions. They represent the absence of a next pageview, not missing source data.
- **Refund maturity flag:** 32,130 orders have a full 16-day refund follow-up; 183 orders are after the cutoff `2015-03-16 18:11:08`.

## 2. Before / After Table Comparison

| Table | Raw rows | Processed rows | Row diff | Exact dup rows (raw → processed) | Duplicate PK (raw → processed) | Raw null cells (source cols) | Processed null cells (source cols) | Derived structural NULLs | Records excluded | Exclusion reasons | FK orphans |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| `website_sessions` | 472,871 | 472,871 | 0 | 0 → 0 | 0 → 0 | 289,901 | 289,901 | 0 | 0 | None | 0 |
| `website_pageviews` | 1,188,124 | 1,188,124 | 0 | 0 → 0 | 0 → 0 | 0 | 0 | 945,742 | 0 | None | 0 |
| `orders` | 32,313 | 32,313 | 0 | 0 → 0 | 0 → 0 | 0 | 0 | 0 | 0 | None | 0 |
| `order_items` | 40,025 | 40,025 | 0 | 0 → 0 | 0 → 0 | 0 | 0 | 0 | 0 | None | 0 |
| `products` | 4 | 4 | 0 | 0 → 0 | 0 → 0 | 0 | 0 | 0 | 0 | None | 0 |
| `order_item_refunds` | 1,731 | 1,731 | 0 | 0 → 0 | 0 → 0 | 0 | 0 | 0 | 0 | None | 0 |
| **Total** | **1,735,068** | **1,735,068** | **0** | **0 → 0** | **0 → 0** | **289,901** | **289,901** | **945,742** | **0** | — | **0** |

## 3. Missing Values and Attribution Handling

| Derived field | Count | Share of sessions | Meaning |
|---|---:|---:|---|
| `traffic_tracking_status = attributed` | 389,543 | 82.38% | All three UTM fields present. |
| `traffic_tracking_status = unattributed_no_referrer` | 39,917 | 8.44% | All UTM fields missing and no `http_referer` (direct-like). |
| `traffic_tracking_status = unattributed_with_referrer` | 43,411 | 9.18% | All UTM fields missing but a referrer exists; not safe to call direct. |

The three UTM fields are still `NULL` in their original source columns; they were not overwritten. Derived labels (`utm_source_label`, `utm_campaign_label`, `utm_content_label`) use `(unattributed)` for analysis, and `referer_missing` retains the distinction between no-referrer and referred sessions.

## 4. Derived Columns Added

| Table | Derived columns | Rule |
|---|---|---|
| `website_sessions` | `utm_source_label`, `utm_campaign_label`, `utm_content_label`, `referer_missing`, `traffic_tracking_status` | Missing UTM → `(unattributed)`; tracking status separates attributed / unattributed-no-referrer / unattributed-with-referrer. |
| `website_pageviews` | `pageview_seq`, `funnel_step`, `funnel_step_name`, `next_pageview_at`, `seconds_to_next_pageview`, `is_final_pageview` | Sequence ordered by `(website_session_id, created_at, website_pageview_id)`; funnel step mapped from validated URL table; next timestamp via session `LEAD`; final pageview has NULL time-to-next. |
| `orders` | `order_date`, `has_full_refund_window` | `order_date = created_at::date`; full-window flag = `created_at <= refund_snapshot_max - 16 days`. |
| `products` | `pageview_url` | Explicit slug mapping by `product_id`; product 4 slug uses lowercase `mini-bear`. |

## 5. Cleaning Decisions

1. **No row deletion.** All 1,735,068 source rows remain; structural integrity was already clean in Phase 01.
2. **No UTM imputation.** Missing UTM stays `NULL`; analysis labels are derived without altering source values.
3. **Type standardization.** `created_at` → `datetime64[ns]`; IDs/flags/counts → integer types; money → rounded to 2 decimals (`float64` in Parquet, cast to `NUMERIC(12,2)` in PostgreSQL).
4. **Stable ordering.** Pageviews are sorted by session, timestamp, and surrogate ID before deriving sequence and next timestamp. Raw row counts and keys are unchanged.
5. **No deduplication by timestamp.** Legitimate timestamp ties across sessions/orders remain; uniqueness is enforced on primary keys.
6. **Refund maturity flag.** Based on the empirical maximum refund lag of 16 days; 183 orders after `2015-03-16 18:11:08` are flagged for sensitivity analysis.

## 6. Referential Integrity Results

| Relationship | Orphans |
|---|---:|
| pageviews.website_session_id -> sessions | 0 |
| orders.website_session_id -> sessions | 0 |
| orders.user_id -> sessions.user_id | 0 |
| orders.primary_product_id -> products | 0 |
| order_items.order_id -> orders | 0 |
| order_items.product_id -> products | 0 |
| refunds.order_item_id -> order_items | 0 |
| refunds.order_id -> orders | 0 |

All foreign-key checks passed with 0 orphans; order/session user and refund/order consistency checks also passed.

## 7. Baseline Totals After Processing

| Metric | Value |
|---|---:|
| Sessions | 472,871 |
| Pageviews | 1,188,124 |
| Orders | 32,313 |
| Order items / units | 40,025 |
| Products | 4 |
| Refunds | 1,731 |
| Gross revenue | 1,938,509.75 USD |
| Total COGS | 722,370.25 USD |
| Total refund amount | 85,338.69 USD |
| Net revenue | 1,853,171.06 USD |
| Distinct users | 394,318 |
| Repeat buyers (>=2 orders) | 591 |

## 8. Phase 02 Status

Processed Parquet datasets exported; validation checks passed. No raw data was modified; Phase 03+ artifacts consume `data/processed/*.parquet`.
