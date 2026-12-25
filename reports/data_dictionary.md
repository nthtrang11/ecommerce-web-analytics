# Data Dictionary — E-commerce Web Analytics (Phase 01)

**Project:** E-commerce Web Analytics: Marketing Performance, Customer Journey & Revenue Analysis  
**Business:** Xóm Ecom Tracker — E-commerce Website Analytics  
**Phase:** 01 — Business Understanding & Data Understanding  
**Source:** `data/raw/*.csv` (read-only; raw files are not modified in this phase)  
**Machine-readable profile:** `reports/phase01_profile.json`  
**Profile script:** `python/profiling/profile_phase01.py`

---

## 1. Scope and Conventions

This dictionary documents the **actual schema, grain, keys, observed values, and relationships** found in the six raw CSV files. No column names were assumed in advance. All raw columns already use `snake_case`; **no source column is renamed in Phase 01**. Planned Phase 02 staging names are identical to raw names (see Section 7).

| Convention | Rule used in this project |
|---|---|
| Raw data | Treated as immutable. All checks are read-only. |
| Date/time | All `created_at` values are stored as text in the CSV and parse successfully as naive timestamps (`YYYY-MM-DD HH:MM:SS`). No timezone metadata exists. |
| Currency | All `*_usd` columns are assumed to be USD. No currency column, FX conversion, tax, shipping, or discount fields exist. |
| Missing values | Empty CSV cells are read as `NULL`/`NaN`. Missing UTMs are **not** automatically treated as "direct" traffic. |
| Boolean flags | Stored as integer `0`/`1` (`is_repeat_session`, `is_primary_item`). |
| IDs | Positive, contiguous integers; primary keys are single surrogate columns. |
| Rates | Stored as decimal ratios in analysis outputs unless a column name explicitly says `pct`. |

**Dataset totals:** 6 tables · **1,735,068 rows** · **36 columns** · **9,555,681 cells** · **289,901 null cells** (all in `website_sessions` UTM/referrer columns) · **0 exact duplicate rows** · **0 duplicate primary keys** · **0 foreign-key orphans**.

---

## 2. Source Inventory

| Table | Raw file | Rows | Cols | Raw size | Primary key | Event timestamp range (UTC-naive) | Grain |
|---|---|---:|---:|---:|---|---|---|
| `website_sessions` | `website_sessions.csv` | 472,871 | 9 | 42,106,732 B (40.16 MiB) | `website_session_id` | 2012-03-19 08:04:16 → 2015-03-19 07:59:08 | One row per website session |
| `website_pageviews` | `website_pageviews.csv` | 1,188,124 | 4 | 56,915,398 B (54.28 MiB) | `website_pageview_id` | 2012-03-19 08:04:16 → 2015-03-19 07:59:32 | One row per pageview event |
| `orders` | `orders.csv` | 32,313 | 8 | 1,819,538 B (1.74 MiB) | `order_id` | 2012-03-19 10:42:46 → 2015-03-19 05:38:31 | One row per order |
| `order_items` | `order_items.csv` | 40,025 | 7 | 1,933,914 B (1.84 MiB) | `order_item_id` | 2012-03-19 10:42:46 → 2015-03-19 05:38:31 | One row per product line (one unit) in an order |
| `products` | `products.csv` | 4 | 3 | 225 B | `product_id` | 2012-03-19 08:00:00 → 2014-02-05 10:00:00 | One row per product |
| `order_item_refunds` | `order_item_refunds.csv` | 1,731 | 5 | 73,965 B (0.07 MiB) | `order_item_refund_id` | 2012-04-06 11:32:43 → 2015-04-01 18:11:08 | One row per refund event on an order item |

**File format notes:** all files are UTF-8 without BOM. `website_sessions`, `orders`, `order_items`, `products`, and `order_item_refunds` use CRLF line endings; `website_pageviews` uses LF. Full SHA-256 checksums are in `reports/data_quality_report.md`.

**Coverage:** 1,096 calendar days from 2012-03-19 through 2015-03-19 (37 calendar months). Refunds extend 13 days beyond the order window, through 2015-04-01.

---

## 3. Relationship Overview

```
products ──< order_items >── orders ──< order_item_refunds
   │                           │
   └────< orders (primary)     └── website_sessions ──< website_pageviews
                                      │
                                      └── user_id (logical customer key, no users source table)
```

| Parent | Child | Join key | Observed cardinality | Orphan rows | Notes |
|---|---|---|---|---|---:|---|
| `website_sessions` | `website_pageviews` | `website_session_id` | 1 session → 1–7 pageviews | 0 | Every session has at least one pageview. Generic cardinality: 1 : 0..N. |
| `website_sessions` | `orders` | `website_session_id` | 1 session → 0–1 order | 0 | `orders.website_session_id` is unique: 32,313 orders across 32,313 distinct sessions. |
| `orders` | `order_items` | `order_id` | 1 order → 1–2 order items | 0 | Every order has at least one item. Generic cardinality: 1 : 0..N. |
| `order_items` | `order_item_refunds` | `order_item_id` | 1 order item → 0–1 refund | 0 | Observed snapshot only: 1,731 refunds on 1,731 distinct items. A refund-event table can support 0..N in general. |
| `orders` | `order_item_refunds` | `order_id` | 1 order → 0–2 refunds | 0 | Redundant FK; always equals the refunded item's order (0 mismatches). 8 orders have 2 refunds, on two different items. |
| `products` | `order_items` | `product_id` | 1 product → 0..N order items | 0 | All 4 products appear in order items. |
| `products` | `orders` | `primary_product_id` | 1 product → 0..N primary orders | 0 | `primary_product_id` always matches the order's single `is_primary_item = 1` line. |
| Logical `user_id` | `website_sessions` / `orders` | `user_id` | 1 user → 1–4 sessions; 0–3 orders | 0 | **No users source table exists.** `user_id` is a logical customer key shared by sessions and orders; 0 order/session user mismatches. |

The ERD is in `reports/erd.png`. Only validated relationships are shown; no relationship was invented.

---

## 4. Table Dictionaries

### 4.1 `website_sessions`

**Grain:** one row per website session.  
**Primary key:** `website_session_id`.  
**Rows:** 472,871 · **Distinct users:** 394,318.

| Column | Raw dtype | Logical type | Nulls | Distinct | Key | Description / observed values |
|---|---|---|---:|---:|---|---|
| `website_session_id` | int64 | identifier | 0 | 472,871 | PK | Surrogate session ID; contiguous 1–472,871. |
| `created_at` | object (text) | timestamp | 0 | 470,444 | — | Session start timestamp. Validated equal to the earliest pageview timestamp for all 472,871 sessions. |
| `user_id` | int64 | logical customer identifier | 0 | 394,318 | LK | Logical customer key (assumed cookie/device-level; no user table). 1–4 sessions per user. |
| `is_repeat_session` | int64 | boolean flag | 0 | 2 | — | `0` = first recorded session for that user (394,318 rows); `1` = later session (78,553 rows). Validated against chronological session sequence: 0 violations. |
| `utm_source` | object (text) | category | 83,328 | 3 | — | `gsearch` 316,035; `bsearch` 62,823; `socialbook` 10,685; `NULL` 83,328. |
| `utm_campaign` | object (text) | category | 83,328 | 4 | — | `nonbrand` 337,615; `brand` 41,243; `desktop_targeted` 5,590; `pilot` 5,095; `NULL` 83,328. |
| `utm_content` | object (text) | category | 83,328 | 6 | — | `g_ad_1` 282,706; `b_ad_1` 54,909; `g_ad_2` 33,329; `b_ad_2` 7,914; `social_ad_2` 5,590; `social_ad_1` 5,095; `NULL` 83,328. |
| `device_type` | object (text) | category | 0 | 2 | — | `desktop` 327,027 (69.16%); `mobile` 145,844 (30.84%). |
| `http_referer` | object (text) | URL / domain | 39,917 | 3 | — | `https://www.gsearch.com` 351,237; `https://www.bsearch.com` 71,032; `https://www.socialbook.com` 10,685; `NULL` 39,917. |

**Missing UTM pattern:** `utm_source`, `utm_campaign`, and `utm_content` are **all null together** (83,328 sessions; 17.62%) or all present (389,543; 82.38%); there are **0 partial-null** combinations.

- Of the 83,328 missing-UTM sessions, **39,917** also have no `http_referer` (direct-like), while **43,411** have a referer (`gsearch` 35,202; `bsearch` 8,209) but no UTM parameters.
- Missing UTM is strongly associated with returning sessions: **52,329 of 78,553 repeat sessions (66.62%)** have missing UTM, versus **30,999 of 394,318 first sessions (7.86%)**.
- `socialbook` sessions are 100% new sessions (`is_repeat_session = 0`); this reflects the snapshot and is a limitation for repeat-session channel analysis, not a cleaning error.

**UTM / referrer / device combinations observed (17):**

| Sessions | `utm_source` | `utm_campaign` | `utm_content` | `device_type` | `http_referer` |
|---:|---|---|---|---|---|
| 195,155 | gsearch | nonbrand | g_ad_1 | desktop | https://www.gsearch.com |
| 87,551 | gsearch | nonbrand | g_ad_1 | mobile | https://www.gsearch.com |
| 47,395 | bsearch | nonbrand | b_ad_1 | desktop | https://www.bsearch.com |
| 23,284 | `NULL` | `NULL` | `NULL` | desktop | `NULL` |
| 21,150 | `NULL` | `NULL` | `NULL` | desktop | https://www.gsearch.com |
| 19,922 | gsearch | brand | g_ad_2 | desktop | https://www.gsearch.com |
| 16,633 | `NULL` | `NULL` | `NULL` | mobile | `NULL` |
| 14,052 | `NULL` | `NULL` | `NULL` | mobile | https://www.gsearch.com |
| 13,407 | gsearch | brand | g_ad_2 | mobile | https://www.gsearch.com |
| 7,514 | bsearch | nonbrand | b_ad_1 | mobile | https://www.bsearch.com |
| 7,142 | `NULL` | `NULL` | `NULL` | desktop | https://www.bsearch.com |
| 6,867 | bsearch | brand | b_ad_2 | desktop | https://www.bsearch.com |
| 5,590 | socialbook | desktop_targeted | social_ad_2 | desktop | https://www.socialbook.com |
| 4,573 | socialbook | pilot | social_ad_1 | mobile | https://www.socialbook.com |
| 1,067 | `NULL` | `NULL` | `NULL` | mobile | https://www.bsearch.com |
| 1,047 | bsearch | brand | b_ad_2 | mobile | https://www.bsearch.com |
| 522 | socialbook | pilot | social_ad_1 | desktop | https://www.socialbook.com |

---

### 4.2 `website_pageviews`

**Grain:** one row per pageview event.  
**Primary key:** `website_pageview_id`.  
**Rows:** 1,188,124 · **Sessions represented:** 472,871.

| Column | Raw dtype | Logical type | Nulls | Distinct | Key | Description / observed values |
|---|---|---|---:|---:|---|---|
| `website_pageview_id` | int64 | identifier | 0 | 1,188,124 | PK | Surrogate pageview ID; contiguous 1–1,188,124. |
| `created_at` | object (text) | timestamp | 0 | 1,171,962 | — | Pageview timestamp. 16,162 timestamp ties exist across different sessions; 0 ties within a session. |
| `website_session_id` | int64 | identifier | 0 | 472,871 | FK → `website_sessions` | Session of the pageview. 1–7 pageviews per session; 0 orphan rows. |
| `pageview_url` | object (text) | URL path | 0 | 16 | — | Page path. All 16 values belong to the observed linear funnel; no duplicate URL within a session. |

**Pageview URLs by funnel step:**

| Funnel step | URL | Pageviews | Role |
|---:|---|---:|---|
| 1 | `/home` | 137,576 | Entry / landing page |
| 1 | `/lander-1` | 47,574 | Entry / landing page |
| 1 | `/lander-2` | 131,170 | Entry / landing page |
| 1 | `/lander-3` | 79,000 | Entry / landing page |
| 1 | `/lander-4` | 9,385 | Entry / landing page |
| 1 | `/lander-5` | 68,166 | Entry / landing page |
| 2 | `/products` | 261,231 | Product listing |
| 3 | `/the-original-mr-fuzzy` | 162,525 | Product page — `product_id` 1 |
| 3 | `/the-forever-love-bear` | 26,033 | Product page — `product_id` 2 |
| 3 | `/the-birthday-sugar-panda` | 19,046 | Product page — `product_id` 3 |
| 3 | `/the-hudson-river-mini-bear` | 2,610 | Product page — `product_id` 4 |
| 4 | `/cart` | 94,953 | Cart |
| 5 | `/shipping` | 64,484 | Shipping |
| 6 | `/billing` | 3,617 | Billing variant 1 |
| 6 | `/billing-2` | 48,441 | Billing variant 2 |
| 7 | `/thank-you-for-your-order` | 32,313 | Order confirmation; one per order, same timestamp as `orders.created_at` |

**Sequence structure:** 120 unique URL paths; every session's pageviews follow a prefix of the 7-step funnel (`entry → /products → product page → /cart → /shipping → /billing or /billing-2 → /thank-you-for-your-order`). There are 0 rows violating this canonical sequence, 0 sessions with repeated URLs, and 0 sessions with zero pageviews. This is a linear funnel snapshot, not a general website clickstream with loops or exit events.

**Product 4 URL note:** `/the-hudson-river-mini-bear` maps to `product_name = "The Hudson River Mini bear"` (lowercase "bear"). This is a slug/name convention, not a data error.

---

### 4.3 `orders`

**Grain:** one row per order.  
**Primary key:** `order_id`.  
**Rows:** 32,313 · **Ordering users:** 31,696.

| Column | Raw dtype | Logical type | Nulls | Distinct | Key | Description / observed values |
|---|---|---|---:|---:|---|---|
| `order_id` | int64 | identifier | 0 | 32,313 | PK | Surrogate order ID; contiguous 1–32,313. |
| `created_at` | object (text) | timestamp | 0 | 32,299 | — | Order timestamp. Equals the last pageview timestamp and the `/thank-you-for-your-order` pageview timestamp for all 32,313 orders. 14 ties across different orders are legitimate. |
| `website_session_id` | int64 | identifier | 0 | 32,313 | FK → `website_sessions`; UNIQUE | Session that produced the order. Every session has at most one order; 0 orphans. |
| `user_id` | int64 | logical customer identifier | 0 | 31,696 | LK | Customer placing the order. Matches the session's `user_id` for all 32,313 orders. 0 order/session user mismatches. |
| `primary_product_id` | int64 | identifier | 0 | 4 | FK → `products` | Main product of the order. Matches the order's single `is_primary_item = 1` order item for all orders. |
| `items_purchased` | int64 | integer measure | 0 | 2 | — | Number of item lines/units: `1` 24,601 orders; `2` 7,712 orders. Sum = 40,025; equals `order_items` row count for every order. |
| `price_usd` | float64 | decimal money (order total) | 0 | 10 | — | Gross order revenue in USD (sum of item prices, before refunds). Range 29.99–109.98; total **1,938,509.75**. Equals sum of `order_items.price_usd` for every order. |
| `cogs_usd` | float64 | decimal money (order total) | 0 | 10 | — | Cost of goods sold for the order in USD. Range 9.49–41.98; total **722,370.25**. Equals sum of `order_items.cogs_usd` for every order. |

**Orders by primary product:** product 1 — 23,861; product 2 — 4,803; product 3 — 3,068; product 4 — 581.

**Grain warning:** `orders.price_usd` and `orders.cogs_usd` are **order totals**. Do not sum them after joining to `order_items` or `order_item_refunds` without pre-aggregating the child table to order grain.

---

### 4.4 `order_items`

**Grain:** one row per product line (one unit) within an order.  
**Primary key:** `order_item_id`.  
**Rows:** 40,025 · **Orders represented:** 32,313.

| Column | Raw dtype | Logical type | Nulls | Distinct | Key | Description / observed values |
|---|---|---|---:|---:|---|---|
| `order_item_id` | int64 | identifier | 0 | 40,025 | PK | Surrogate order-item ID; contiguous 1–40,025. |
| `created_at` | object (text) | timestamp | 0 | 32,299 | — | Equals the parent order's `created_at` for all 40,025 rows. |
| `order_id` | int64 | identifier | 0 | 32,313 | FK → `orders` | Parent order. 1–2 rows per order (24,601 orders with 1 item; 7,712 with 2 items). 0 orphans. |
| `product_id` | int64 | identifier | 0 | 4 | FK → `products` | Product purchased. No order contains the same product twice. 0 orphans. |
| `is_primary_item` | int64 | boolean flag | 0 | 2 | — | `1` = primary product of the order (32,313 rows; exactly one per order); `0` = additional/secondary item (7,712 rows). |
| `price_usd` | float64 | decimal money (unit line) | 0 | 4 | — | Unit selling price of the product in USD: 49.99 / 59.99 / 45.99 / 29.99 for products 1–4. Total across lines = **1,938,509.75**. |
| `cogs_usd` | float64 | decimal money (unit line) | 0 | 4 | — | Unit cost of goods sold in USD: 19.49 / 22.49 / 14.49 / 9.49 for products 1–4. Total across lines = **722,370.25**. |

**No quantity column exists.** Each row represents one unit; `orders.items_purchased` equals the number of rows per order, which validates this interpretation. Product-level line counts are in Section 4.5.

**Grain warning:** `order_items.price_usd` and `order_items.cogs_usd` are **unit line amounts**. They are the correct source for product-level revenue/COGS; sum them only at order-item grain.

---

### 4.5 `products`

**Grain:** one row per product.  
**Primary key:** `product_id`.  
**Rows:** 4.

| Column | Raw dtype | Logical type | Nulls | Distinct | Key | Description / observed values |
|---|---|---|---:|---:|---|---|
| `product_id` | int64 | identifier | 0 | 4 | PK | Product identifier 1–4. |
| `created_at` | object (text) | timestamp | 0 | 4 | — | Product creation timestamp in the catalog. All product pageviews and order items occur after this timestamp (0 violations). |
| `product_name` | object (text) | text | 0 | 4 | — | Display name; no leading/trailing whitespace. |

**Product catalog and observed activity:**

| `product_id` | `product_name` | `created_at` | Pageview URL slug | Pageviews | Primary items | Secondary items | Total items | Refunds | Refund amount (USD) |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|
| 1 | The Original Mr. Fuzzy | 2012-03-19 08:00:00 | `/the-original-mr-fuzzy` | 162,525 | 23,861 | 365 | 24,226 | 1,237 | 61,837.63 |
| 2 | The Forever Love Bear | 2013-01-06 13:00:00 | `/the-forever-love-bear` | 26,033 | 4,803 | 993 | 5,796 | 129 | 7,738.71 |
| 3 | The Birthday Sugar Panda | 2013-12-12 09:00:00 | `/the-birthday-sugar-panda` | 19,046 | 3,068 | 1,917 | 4,985 | 301 | 13,842.99 |
| 4 | The Hudson River Mini bear | 2014-02-05 10:00:00 | `/the-hudson-river-mini-bear` | 2,610 | 581 | 4,437 | 5,018 | 64 | 1,919.36 |

**Product 4 lifecycle note:** product 4 enters the catalog and is sold as a secondary/add-on item from **2014-02-05 11:02:39** (4,437 secondary lines), while its own product page first appears on **2014-12-05 14:28:49** and its first primary sale occurs on **2014-12-06 15:24:52** (581 primary lines). No primary sale occurs before the first product pageview. This is a business lifecycle pattern, not a referential error; funnel analyses should not expect a product-4 pageview for add-on purchases.

---

### 4.6 `order_item_refunds`

**Grain:** one row per refund event on an order item.  
**Primary key:** `order_item_refund_id`.  
**Rows:** 1,731 · **Refunded order items:** 1,731 · **Refunded orders:** 1,723.

| Column | Raw dtype | Logical type | Nulls | Distinct | Key | Description / observed values |
|---|---|---|---:|---:|---|---|
| `order_item_refund_id` | int64 | identifier | 0 | 1,731 | PK | Surrogate refund ID; contiguous 1–1,731. |
| `created_at` | object (text) | timestamp | 0 | 1,731 | — | Refund timestamp; unique. Always after the order/item timestamp; observed lag 2.0–16.0 days (median 9.25 days). |
| `order_item_id` | int64 | identifier | 0 | 1,731 | FK → `order_items` | Refunded order item. Unique in this snapshot: at most one refund event per order item. 0 orphans. |
| `order_id` | int64 | identifier | 0 | 1,723 | FK → `orders` | Parent order; redundant with the refunded item's `order_id`. 0 mismatches. 1,715 orders have 1 refunded item; 8 orders have 2 refunded items. |
| `refund_amount_usd` | float64 | decimal money | 0 | 4 | — | Refund amount in USD. Equals the full unit price of the refunded item for all 1,731 rows (no partial or over-refunds). Total **85,338.69**. Values: 29.99 (64), 45.99 (301), 49.99 (1,237), 59.99 (129). |

**Refund semantics in this snapshot:** every refund is a full refund of one order item's selling price. `refunds.order_item_id` is unique **in this snapshot**, but the physical table grain is a refund event; future data could contain multiple/partial refunds per item. The 8 orders with two refunds involve two different order items. Refund counts by product: product 1 — 1,237 ($61,837.63); product 2 — 129 ($7,738.71); product 3 — 301 ($13,842.99); product 4 — 64 ($1,919.36).

---

## 5. Key and Relationship Rules

1. **Primary keys:** each table's surrogate ID is unique, non-null, contiguous, and monotonically increasing in raw file order. No duplicate primary keys or exact duplicate rows were found.
2. **Foreign keys:** all child foreign keys resolve to a parent row; 0 orphan rows across all relationships listed in Section 3.
3. **Orders ↔ sessions:** `orders.website_session_id` is unique. In this snapshot a session produces **0 or 1 order**, never multiple orders. Any query joining sessions to orders must not assume fanout; still count distinct keys defensively.
4. **Orders ↔ order_items:** an order has **1 or 2** order items. `orders.price_usd`, `orders.cogs_usd`, and `orders.items_purchased` are order-level totals/counts; `order_items.price_usd` and `order_items.cogs_usd` are unit-level amounts. Summing both grains in one metric double-counts revenue/COGS.
5. **Order items ↔ refunds:** join refunds to order items on `order_item_id`; pre-aggregate refunds per item before joining if multiple refund events are possible. `order_item_refunds.order_id` is redundant but 100% consistent and should be used only for validation/convenience.
6. **Products ↔ orders / order items:** `orders.primary_product_id` identifies the main product; `order_items.product_id` identifies every purchased product (primary and secondary). Use `order_items` for product revenue and units; use `primary_product_id` only for primary-product analysis.
7. **Logical customer key:** `user_id` is shared by `website_sessions` and `orders`. It is **not** backed by a source `users` table. Customer-level analyses (cohorts, LTV, attribution) must derive a customer dimension from these two tables and treat `user_id` as a cookie/device-level identity assumption.

---

## 6. Date Coverage and Time Boundaries

| Table | Minimum `created_at` | Maximum `created_at` | Notes |
|---|---|---|---|
| `website_sessions` | 2012-03-19 08:04:16 | 2015-03-19 07:59:08 | 1,096 distinct dates; every calendar day has sessions. Last date is partial (151 sessions). |
| `website_pageviews` | 2012-03-19 08:04:16 | 2015-03-19 07:59:32 | Same window as sessions; last pageview 24 seconds after the last session start. |
| `orders` | 2012-03-19 10:42:46 | 2015-03-19 05:38:31 | 1,092 distinct dates; 4 calendar dates without orders (see below). Last date is partial (12 orders). |
| `order_items` | 2012-03-19 10:42:46 | 2015-03-19 05:38:31 | Same as orders; timestamps equal parent order timestamps. |
| `order_item_refunds` | 2012-04-06 11:32:43 | 2015-04-01 18:11:08 | Extends 13 days beyond the order window, providing a refund tail for late orders. |
| `products` | 2012-03-19 08:00:00 | 2014-02-05 10:00:00 | Catalog creation timestamps; all precede related activity. |

- **No-order calendar dates:** 2012-04-28 (40 sessions), 2012-05-05 (49), 2012-05-06 (58), 2012-05-07 (136). These are real zero-order days, not missing rows. Daily/rolling analyses must use a calendar spine.
- **Partial final date:** 2015-03-19 has 151 sessions and 12 orders; 2015-03 month is partial through March 19. Do not compare it directly with full months.
- **Refund right-censoring:** observed refund lag is 2–16 days. Using the maximum observed lag, orders after **2015-03-16 18:11:08** (183 orders) do not have a full 16-day refund follow-up before the refund snapshot ends at 2015-04-01 18:11:08. Refund rates/LTV including these orders may be slightly understated.
- **Timezone:** timestamps are naive; no timezone column or documentation exists. Day/month boundaries assume the source system's timestamp convention. Do not apply timezone conversion without a business decision.

---

## 7. Source-to-Staging Column Mapping (Planned for Phase 02)

**Rule:** raw column names are preserved exactly in `staging`; no renaming. Phase 01 does not create processed files. Planned conversions are type/logic standardization only.

| Raw table | Raw columns (all preserved with identical names in staging) | Planned type / derivation |
|---|---|---|
| `website_sessions` | `website_session_id`, `created_at`, `user_id`, `is_repeat_session`, `utm_source`, `utm_campaign`, `utm_content`, `device_type`, `http_referer` | IDs/flags → integer; `created_at` → timestamp; text trimmed (no whitespace issues found); missing UTMs preserved as `NULL` plus derived attribution-status fields (e.g., `(unattributed)` label, no-referrer flag). |
| `website_pageviews` | `website_pageview_id`, `created_at`, `website_session_id`, `pageview_url` | IDs → integer; `created_at` → timestamp; URL values unchanged. |
| `orders` | `order_id`, `created_at`, `website_session_id`, `user_id`, `primary_product_id`, `items_purchased`, `price_usd`, `cogs_usd` | IDs/counts → integer; `created_at` → timestamp; money → `NUMERIC(12,2)`; order-level grain unchanged. |
| `order_items` | `order_item_id`, `created_at`, `order_id`, `product_id`, `is_primary_item`, `price_usd`, `cogs_usd` | IDs/flags → integer; `created_at` → timestamp; money → `NUMERIC(12,2)`; unit-line grain unchanged. |
| `products` | `product_id`, `created_at`, `product_name` | ID → integer; `created_at` → timestamp; name unchanged. |
| `order_item_refunds` | `order_item_refund_id`, `created_at`, `order_item_id`, `order_id`, `refund_amount_usd` | IDs → integer; `created_at` → timestamp; money → `NUMERIC(12,2)`; refund-event grain unchanged. |

No missing columns are fabricated. Any derived column (for example `utm_source_label` or `refunded_item_flag`) must be documented as derived in Phase 02, not presented as source data.

---

## 8. Known Analytical Limitations (Summary)

Full evidence and planned handling are in `reports/data_quality_report.md`.

- **Unattributed traffic:** 83,328 sessions (17.62%) have no UTM; 52,329 of them are repeat sessions. Dropping them would bias marketing analyses; labeling them as "direct" would misclassify 43,411 sessions that still have a referer. Planned label: `(unattributed)`, with a separate referer-missing indicator.
- **Identity:** `user_id` is a logical cookie/device-level key, not a verified person or account. Cross-device behavior is not observable.
- **Refund window:** refund snapshot is right-censored for the final 183 orders; March 2015 is partial.
- **Linear funnel:** pageviews form a strict 7-step funnel with no loops/revisits and no exit events; product 4 add-on sales occur without its own product pageview.
- **No marketing cost:** no ad spend, impressions, clicks, or channel cost fields exist. Conversion and revenue value can be analyzed; ROAS, CAC, and marketing ROI cannot.
- **No profit after refunds:** COGS is not reversed on refunded items in the source; net revenue is not net profit.

---

## 9. Related Phase 01 Deliverables

| File | Purpose |
|---|---|
| `reports/phase01_profile.json` | Machine-readable profile: schema, nulls, keys, relationships, funnel, UTM breakdown, time coverage, baseline reconciliation. |
| `reports/data_quality_report.md` | Detailed quality findings, issue register, evidence, planned handling, open decisions. |
| `reports/erd.png` | ERD of all six source tables with actual columns, PK/FK/LK badges, and observed cardinalities. |
| `docs/project_scope.md` | Scope, stakeholders, assumptions, phase plan, and review decisions. |
| `docs/business_questions.md` | 15 stakeholder questions with definitions, outputs, SQL technique coverage, and caveats. |
| `docs/kpi_definitions.md` | KPI formulas, grains, denominators, baseline reconciliation values, and dashboard mapping. |
| `python/profiling/profile_phase01.py` | Reproducible read-only profiling script. |
| `python/profiling/build_erd.py` | Reproducible ERD generator. |
