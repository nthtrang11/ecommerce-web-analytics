# Business Questions — 15 SQL Analyses

**Project:** E-commerce Web Analytics: Marketing Performance, Customer Journey & Revenue Analysis  
**Phase:** 01 — specification; implemented, executed and validated in Phase 04 (actual results: `reports/business_analysis.md`, outputs in `sql/analysis/outputs/`)  
**Database target:** PostgreSQL (`staging` / `analytics` schemas)  
**Currency:** USD · **Timestamps:** naive, source convention · **Snapshot:** sessions/orders through 2015-03-19; refunds through 2015-04-01

---

## 1. How to Read This Document

Each question specifies:

- **Business objective (Vietnamese):** why the stakeholder needs it.
- **Business definition and rules:** exact grain, filters, denominators, tie-breakers, and attribution rules.
- **Source tables / grain:** where the metric comes from and how fanout is avoided.
- **Expected output columns:** contract for the Phase 04 SQL result and saved CSV output.
- **SQL techniques:** required PostgreSQL skills exercised.
- **Analytical notes / limitations:** data-specific traps confirmed in Phase 01.

These are **specifications, not query results**. Actual numbers are generated in Phase 04 and documented in `reports/business_analysis.md`.

### Global conventions

1. **Missing UTM:** label as `(unattributed)` via `COALESCE(utm_source, '(unattributed)')` or the equivalent staging field. Never drop missing-UTM sessions and never infer a paid source. Keep `referer_missing` as a diagnostic flag.
2. **Rates:** return decimal ratios (e.g., `0.068334`), rounded consistently (e.g., 6 decimals); if a column ends in `_pct`, return percentage points. Use `NULLIF(denominator, 0)`.
3. **Grain:** order-level revenue/COGS from `orders`; product-level revenue/COGS from `order_items`; refunds from `order_item_refunds` pre-aggregated to `order_item_id` before joining. Never sum order totals after joining one-to-many children.
4. **Counts:** use `COUNT(DISTINCT primary key)` defensively, even where Phase 01 validated uniqueness.
5. **Dates:** all-period queries use the full snapshot. Date-filtered queries use half-open ranges `[start, end)` where possible; the final day 2015-03-19 is partial.
6. **Tie-breaking:** use deterministic ordering (`ORDER BY metric DESC, key ASC`). First-touch ties use lowest `website_session_id`; no ties were observed within a user.
7. **Output:** every query has a stable `ORDER BY`; results are saved as CSV under `sql/analysis/outputs/` in Phase 04.

### Stakeholder mapping

| Stakeholder | Questions |
|---|---|
| CMO | Q2, Q3, Q6, Q9, Q10, Q12 |
| Product Manager | Q4, Q8, Q11 |
| Finance | Q5, Q7, Q15 |
| Data Science | Q10, Q12, Q13 |
| Executive / cross-functional | Q1, Q5, Q14 |

---

## 2. BASIC

### Q1 — Total Sessions and Total Orders

**Business objective (Vietnamese):** đo quy mô tổng thể của traffic và đơn hàng, đồng thời xác lập tỷ lệ chuyển đổi nền tảng để ban lãnh đạo theo dõi.

**Business definition and rules**
- `total_sessions = COUNT(DISTINCT website_session_id)` from `website_sessions`.
- `total_orders = COUNT(DISTINCT order_id)` from `orders`.
- `conversion_rate = total_orders / total_sessions`; denominator is **all sessions**, including sessions with missing UTM.
- All-period snapshot; no date filter. Each session has at most one order (validated), but counts remain distinct defensively.

**Source tables / grain:** `website_sessions` (1 row/session), `orders` (1 row/order). No join is required; use scalar subqueries or separate aggregates.

**Expected output columns**

| Column | Definition |
|---|---|
| `total_sessions` | Distinct sessions |
| `total_orders` | Distinct orders |
| `conversion_rate` | `total_orders / NULLIF(total_sessions, 0)` |

**SQL techniques:** `SELECT`, `COUNT(DISTINCT)`, scalar subqueries, `NULLIF`, `ROUND`.

**Analytical notes / limitations**
- This is **session-level** conversion, not user-level purchase rate.
- Phase 01 baseline: 472,871 sessions; 32,313 orders; conversion 0.068334 (6.83%). These values serve as a reconciliation target for Phase 04.
- If a date filter is added later, apply the same date boundary to both tables (session start date vs order date may differ only within the session; orders always occur in the session window).

---

### Q2 — Sessions by UTM Source

**Business objective (Vietnamese):** xác định nguồn traffic nào đóng góp nhiều phiên nhất và tỷ trọng của nhóm không gắn được nguồn, làm cơ sở cho phân tích chất lượng kênh.

**Business definition and rules**
- `source_label = COALESCE(utm_source, '(unattributed)')`.
- `sessions = COUNT(DISTINCT website_session_id)` grouped by `source_label`.
- `share_of_sessions = sessions / total_sessions` (total over all groups, including `(unattributed)`).
- Rank sources by `sessions DESC, source_label ASC`; return all sources, including `(unattributed)`.

**Source tables / grain:** `website_sessions` only; 1 row/session.

**Expected output columns**

| Column | Definition |
|---|---|
| `utm_source_label` | `gsearch`, `bsearch`, `socialbook`, or `(unattributed)` |
| `sessions` | Distinct sessions in source |
| `share_of_sessions` | Sessions / all sessions |
| `source_rank` | `RANK()` by sessions descending; tie-break source label for deterministic display |

**SQL techniques:** `CASE` / `COALESCE`, `GROUP BY`, aggregate + window `SUM`, `RANK`, `ORDER BY`.

**Analytical notes / limitations**
- 83,328 sessions (17.62%) are `(unattributed)`; they must appear as a visible row, not disappear.
- `socialbook` has 10,685 sessions and 0 repeat sessions; its behavior is not comparable to channels with returning sessions.
- Traffic rank is not value rank; revenue/conversion are analyzed in Q6, Q9, Q12.

---

### Q3 — Device Type Distribution

**Business objective (Vietnamese):** đo cơ cấu phiên truy cập theo thiết bị để bối cảnh hóa hành vi, chuyển đổi và doanh thu theo thiết bị.

**Business definition and rules**
- `sessions = COUNT(DISTINCT website_session_id)` grouped by `device_type`.
- `pct_of_sessions = sessions / total_sessions`; total = all 472,871 sessions.
- Return all device types (`desktop`, `mobile`); order by sessions descending.

**Source tables / grain:** `website_sessions` only; 1 row/session.

**Expected output columns**

| Column | Definition |
|---|---|
| `device_type` | `desktop` or `mobile` |
| `sessions` | Distinct sessions |
| `pct_of_sessions` | Percentage of total sessions (0–100) |

**SQL techniques:** `GROUP BY`, `COUNT(DISTINCT)`, window `SUM`, `ROUND`.

**Analytical notes / limitations**
- `device_type` is a session attribute, not a user attribute; a user may switch devices, which is not observable across sessions.
- Phase 01 baseline: desktop 327,027 (69.16%), mobile 145,844 (30.84%).
- Device mix alone does not prove performance; Q9 measures revenue/conversion by device.

---

### Q4 — Top 10 URLs by Pageviews

**Business objective (Vietnamese):** xác định những trang được xem nhiều nhất để hiểu điểm tập trung traffic trong phễu nội dung.

**Business definition and rules**
- `pageviews = COUNT(DISTINCT website_pageview_id)` grouped by `pageview_url`.
- `share_of_pageviews = pageviews / total_pageviews` (all 1,188,124 pageviews).
- Order by `pageviews DESC, pageview_url ASC`; limit 10.
- Count every pageview event; do not deduplicate by session or URL within a session.

**Source tables / grain:** `website_pageviews`; 1 row/pageview event.

**Expected output columns**

| Column | Definition |
|---|---|
| `pageview_url` | Page path |
| `pageviews` | Number of pageview events |
| `share_of_pageviews` | Pageviews / all pageviews |
| `pageview_rank` | `RANK()` by pageviews descending; tie-break URL |

**SQL techniques:** `GROUP BY`, `COUNT(DISTINCT)`, window `SUM`/`RANK`, `ORDER BY`, `LIMIT`.

**Analytical notes / limitations**
- Pageviews are not unique sessions; a page can be viewed once per session in this snapshot (no repeated URL within a session), but multiple sessions hit the same URL.
- There are 16 URLs total, all part of the linear funnel. `/thank-you-for-your-order` is an order confirmation pageview, not a marketing page.
- Phase 04 saves the top 10 plus a check that shares are computed over all 16 URLs.

---

### Q5 — Total Revenue and COGS

**Business objective (Vietnamese):** xác lập doanh thu gross, giá vốn hàng bán (COGS), lợi nhuận gộp trước hoàn tiền và biên lợi nhuận gộp; đối soát hai grain doanh thu.

**Business definition and rules**
- `gross_revenue = SUM(orders.price_usd)` — order totals, before refunds.
- `total_cogs = SUM(orders.cogs_usd)` — order totals.
- `gross_profit = gross_revenue - total_cogs`.
- `gross_margin = gross_profit / NULLIF(gross_revenue, 0)`.
- Reconciliation: separately compute `SUM(order_items.price_usd)` and `SUM(order_items.cogs_usd)` and verify exact equality to the order-level totals. **Never add both grains in one metric.**

**Source tables / grain:** `orders` (order grain) as primary; `order_items` (item grain) for reconciliation only.

**Expected output columns**

| Column | Definition |
|---|---|
| `gross_revenue` | Sum of order gross revenue |
| `total_cogs` | Sum of order COGS |
| `gross_profit` | Gross revenue − COGS |
| `gross_margin` | Gross profit / gross revenue |
| `item_level_gross_revenue_check` | Sum of `order_items.price_usd` (must equal gross revenue) |
| `item_level_cogs_check` | Sum of `order_items.cogs_usd` (must equal total COGS) |

**SQL techniques:** `SUM`, arithmetic, `NULLIF`, CTE, scalar subqueries, reconciliation checks.

**Analytical notes / limitations**
- Gross revenue = before refunds. Net revenue is Q15 (and KPI definitions), not Q5.
- COGS is not reversed for refunded items in the source; gross profit here is before refunds.
- Phase 01 reconciliation: gross revenue 1,938,509.75; COGS 722,370.25; gross profit 1,216,139.50; gross margin 62.7358%. Both grains reconcile exactly.

---

## 3. INTERMEDIATE

### Q6 — Conversion Rate by UTM Source

**Business objective (Vietnamese):** so sánh hiệu quả chuyển đổi giữa các nguồn traffic và nhóm `(unattributed)`, tránh kết luận chỉ dựa trên lượng traffic.

**Business definition and rules**
- Start from **all sessions**; `LEFT JOIN orders` on `website_session_id` (validated 1 : 0..1).
- Group by `source_label = COALESCE(s.utm_source, '(unattributed)')`.
- `sessions = COUNT(DISTINCT s.website_session_id)`.
- `orders = COUNT(DISTINCT o.order_id)`.
- `conversion_rate = orders / NULLIF(sessions, 0)`.
- Do **not** join `order_items` or `refunds`; they would duplicate sessions/orders.
- Include `(unattributed)`; optionally rank by conversion rate or sessions, with deterministic tie-break.

**Source tables / grain:** `website_sessions` LEFT JOIN `orders` on `website_session_id`; both remain at session/order grain (1 : 0..1).

**Expected output columns**

| Column | Definition |
|---|---|
| `utm_source_label` | Source label including `(unattributed)` |
| `sessions` | Sessions in source |
| `orders` | Orders from those sessions |
| `conversion_rate` | Orders / sessions |
| `conversion_rate_rank` | Rank by conversion rate descending (optional, deterministic) |

**SQL techniques:** `LEFT JOIN`, `COUNT(DISTINCT)`, `CASE`/`COALESCE`, `GROUP BY`, `NULLIF`, window `RANK`.

**Analytical notes / limitations**
- `(unattributed)` is a data-quality bucket, not a marketing channel; its conversion rate reflects mixed returning/direct-like traffic.
- Missing UTM is concentrated in repeat sessions (66.62%); channel conversion comparisons are biased by tracking loss. Report this caveat with the result.
- No ad spend exists, so conversion rate is not ROI/ROAS.

---

### Q7 — Refund Rate by Product

**Business objective (Vietnamese):** xác định sản phẩm nào có tỷ lệ hoàn tiền và giá trị hoàn tiền cao, phục vụ quyết định chất lượng sản phẩm và chính sách hoàn tiền.

**Business definition and rules**
- Base grain: `order_items` (one unit per row). Join `products` for names.
- Pre-aggregate refunds in a CTE by `order_item_id`:
  - `refund_amount = SUM(refund_amount_usd)`
  - `refund_events = COUNT(*)`
  - `refunded_item_flag = 1` if any refund event exists.
- `LEFT JOIN` the pre-aggregated refunds to `order_items`; do not join raw refunds directly if multiple refund events per item are possible.
- Group by product:
  - `items_sold = COUNT(DISTINCT oi.order_item_id)`
  - `refunded_items = COUNT(DISTINCT CASE WHEN rf.refund_events > 0 THEN oi.order_item_id END)`
  - `refund_events = SUM(COALESCE(rf.refund_events, 0))`
  - `gross_revenue = SUM(oi.price_usd)`
  - `refund_amount = SUM(COALESCE(rf.refund_amount, 0))`
  - **`item_refund_rate = refunded_items / NULLIF(items_sold, 0)` — primary definition**
  - `revenue_refund_rate = refund_amount / NULLIF(gross_revenue, 0)` — secondary definition
  - `net_revenue = gross_revenue - refund_amount`
- Return all products with `items_sold > 0` (use `HAVING`); order by `item_refund_rate DESC, product_id ASC`.

**Source tables / grain:** `order_items` (unit line) + `products` (many-to-one) + pre-aggregated `order_item_refunds` (item grain). Product refund analysis must not use `orders.price_usd` joined to items.

**Expected output columns**

| Column | Definition |
|---|---|
| `product_id`, `product_name` | Product identifiers |
| `items_sold` | Order-item units sold |
| `refunded_items` | Distinct order items with ≥1 refund |
| `refund_events` | Number of refund events |
| `item_refund_rate` | Refunded items / items sold (primary) |
| `gross_revenue` | Sum of item selling prices |
| `refund_amount` | Sum of refund amounts |
| `revenue_refund_rate` | Refund amount / gross revenue (secondary) |
| `net_revenue` | Gross revenue − refund amount |

**SQL techniques:** CTE, pre-aggregation, `LEFT JOIN`, `CASE WHEN`, `COALESCE`, `NULLIF`, `GROUP BY`, `HAVING`, window `RANK` (optional ranking).

**Analytical notes / limitations**
- Refund-rate denominator must always be stated. Portfolio rates differ by denominator: item-count 4.32%, order any-refund 5.33%, gross-revenue 4.40%. Per product in this snapshot, item-count rate equals revenue rate because every refund is a full-price unit refund and each product has a constant unit price; this equality is data-specific, not a general rule.
- Final 183 orders after 2015-03-16 18:11:08 have incomplete 16-day refund follow-up; run a mature-window sensitivity check or flag it.
- Product 4 has mostly secondary/add-on units (4,437 of 5,018); product-level refund rate includes all units regardless of primary/secondary. Report both if primary-only is requested.
- `orders.primary_product_id` is not the right source for product refund rates; use `order_items.product_id`.

---

### Q8 — URL Sequence Funnel

**Business objective (Vietnamese):** đo số phiên duy nhất đi qua từng bước của phễu và xác định bước làm mất nhiều phiên nhất (tuyệt đối và theo tỷ lệ).

**Business definition and rules**
- Sessionize pageviews: order by `website_session_id`, `created_at`, `website_pageview_id`; assign `step = ROW_NUMBER() OVER (PARTITION BY website_session_id ORDER BY created_at, website_pageview_id)`.
- Map each pageview to the validated 7-step funnel (using `CASE` on `pageview_url` or the observed step; verify both agree):
  1. Entry: `/home`, `/lander-1`, `/lander-2`, `/lander-3`, `/lander-4`, `/lander-5`
  2. `/products`
  3. Product detail: `/the-original-mr-fuzzy`, `/the-forever-love-bear`, `/the-birthday-sugar-panda`, `/the-hudson-river-mini-bear`
  4. `/cart`
  5. `/shipping`
  6. Billing: `/billing` or `/billing-2`
  7. `/thank-you-for-your-order`
- Because every session follows a strict prefix of this sequence (validated), sessions reaching step `k` = `COUNT(DISTINCT website_session_id)` with a pageview at step `k` (equivalently `MAX(step) >= k`). Use one consistent definition and document it.
- `drop_off_sessions(k → k+1) = sessions(k) - sessions(k+1)`.
- `drop_off_rate(k → k+1) = drop_off_sessions / NULLIF(sessions(k), 0)`.
- `pct_of_step1 = sessions(k) / sessions(step 1)`.
- Use `LAG(sessions)` over step to compute previous step and drop-off.

**Source tables / grain:** `website_pageviews`; window over sessions; output one row per funnel step.

**Expected output columns**

| Column | Definition |
|---|---|
| `step` | 1–7 |
| `step_name` | Entry, Products, Product detail, Cart, Shipping, Billing, Thank you |
| `sessions` | Distinct sessions reaching this step |
| `previous_step_sessions` | `LAG(sessions)` by step |
| `dropped_sessions` | Previous step sessions − current step sessions |
| `drop_off_rate` | Dropped / previous step sessions |
| `pct_of_step1_sessions` | Current sessions / step 1 sessions |

**SQL techniques:** CTE, `ROW_NUMBER`, `CASE`, conditional aggregation, `LAG`, window functions, `NULLIF`.

**Analytical notes / limitations**
- Phase 01 structural baseline: step counts 472,871 → 261,231 → 210,214 → 94,953 → 64,484 → 52,058 → 32,313; 120 paths; 0 invalid canonical step rows. Largest absolute loss: step 1 → 2 (211,640). Largest conditional drop: step 3 → 4 (54.83%).
- The data has **no loops, no revisits, and no exit pages**; the funnel describes recorded steps only. Do not claim general browsing behavior.
- `/billing` and `/billing-2` are two variants of step 6; keep a separate diagnostic breakdown by variant if useful, but count them together at step 6.
- Product 4 add-on purchases do not generate a product-4 pageview; funnel step 3 counts only product-page views.
- All-period funnel; if date-filtered later, apply the filter to a consistent event scope before computing step sessions. Sessions can cross midnight (observed max duration 1,584 seconds), so filtering on session start date vs pageview date must be chosen and documented explicitly.

---

### Q9 — Revenue by Device Type

**Business objective (Vietnamese):** so sánh doanh thu, đơn hàng, chuyển đổi và giá trị đơn trung bình giữa desktop và mobile mà không nhân bản doanh thu của đơn nhiều sản phẩm.

**Business definition and rules**
- Base: `website_sessions s LEFT JOIN orders o ON s.website_session_id = o.website_session_id` (validated 1 : 0..1).
- Group by `s.device_type`.
- `sessions = COUNT(DISTINCT s.website_session_id)`; `orders = COUNT(DISTINCT o.order_id)`.
- `conversion_rate = orders / NULLIF(sessions, 0)`.
- `gross_revenue = SUM(COALESCE(o.price_usd, 0))` — order-level totals, each order counted once.
- `aov = SUM(COALESCE(o.price_usd, 0)) / NULLIF(orders, 0)`.
- `share_of_gross_revenue = gross_revenue / SUM(gross_revenue) OVER ()`.
- If item-level units are added, pre-aggregate `order_items` by `order_id` in a CTE and join that to orders; **never** join raw `order_items` and then sum `o.price_usd`.

**Source tables / grain:** `website_sessions` + `orders` at 1 : 0..1; optional pre-aggregated `order_items` at order grain.

**Expected output columns**

| Column | Definition |
|---|---|
| `device_type` | desktop / mobile |
| `sessions` | Sessions on device |
| `orders` | Orders on device |
| `conversion_rate` | Orders / sessions |
| `gross_revenue` | Gross order revenue on device |
| `aov` | Gross revenue / orders |
| `share_of_gross_revenue` | Device revenue / total gross revenue |

**SQL techniques:** CTE, `LEFT JOIN`, `COUNT(DISTINCT)`, `SUM`, `COALESCE`, window `SUM`, `NULLIF`.

**Analytical notes / limitations**
- Device is captured per session; a user's cross-device behavior is not observable.
- Revenue is gross before refunds; net revenue by device is not required in Q9 and would need pre-aggregated refunds by order.
- Compare both conversion and AOV; a device can have lower conversion but higher AOV or vice versa. Do not conclude performance from volume alone.

---

### Q10 — Campaign Contribution to Returning Customers

**Business objective (Vietnamese):** xác định chiến dịch thu hút khách hàng quay lại mua lặp lại, đo đóng góp đơn hàng/doanh thu của nhóm này và tỷ trọng của họ trong tổng doanh thu.

**Business definition and rules (attribution rules are explicit)**

1. **Customer identity:** `user_id` (logical cookie/device-level key; no users table).
2. **Returning customer / repeat buyer:** a user with **≥ 2 completed orders** in the full snapshot (`HAVING COUNT(DISTINCT order_id) >= 2`). Do not use `is_repeat_session = 1` as the definition of a returning customer; that flag describes a returning session.
3. **Acquisition campaign:** the `utm_campaign` (and optionally `utm_source` / `utm_content`) of the customer's **first recorded session**:
   - `ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY created_at ASC, website_session_id ASC) = 1`.
   - If UTM is missing, acquisition campaign = `(unattributed)`. Do not backfill from later sessions.
   - Phase 01 confirmed 0 tied session timestamps within a user; the `website_session_id` tie-break is still required for determinism.
4. **Orders and revenue:** all orders belonging to the returning customer; gross revenue = `SUM(orders.price_usd)` at order grain.
5. **Repeat orders:** orders after the customer's first order; use `ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY created_at, order_id)` and flag `order_seq > 1`.
6. **Contribution metrics:**
   - `returning_customers` = distinct returning buyers attributed to the acquisition campaign.
   - `returning_orders` = all their orders; `repeat_orders` = orders with `order_seq > 1`.
   - `returning_gross_revenue` = gross revenue of all their orders; `repeat_gross_revenue` = gross revenue of repeat orders.
   - `avg_revenue_per_returning_customer = returning_gross_revenue / returning_customers`.
   - `share_of_returning_customer_revenue = returning_gross_revenue / total returning-customer gross revenue`.
   - `share_of_total_gross_revenue = returning_gross_revenue / total gross revenue (all orders)`.
7. Output all acquisition campaigns including `(unattributed)`; order by `returning_gross_revenue DESC, acquisition_campaign ASC`.

**Source tables / grain:** `website_sessions` (first-session attribution), `orders` (order grain, repeat sequence). If campaign/source/content combination is used, define the label explicitly; the primary output uses campaign with `(unattributed)`.

**Expected output columns**

| Column | Definition |
|---|---|
| `acquisition_campaign` | First-session campaign or `(unattributed)` |
| `returning_customers` | Distinct repeat buyers acquired by campaign |
| `returning_orders` | All orders from those buyers |
| `repeat_orders` | Orders after each buyer's first order |
| `returning_gross_revenue` | Gross revenue from all those orders |
| `repeat_gross_revenue` | Gross revenue from repeat orders |
| `avg_revenue_per_returning_customer` | Returning gross revenue / returning customers |
| `share_of_returning_customer_revenue` | Share of all returning-customer gross revenue |
| `share_of_total_gross_revenue` | Share of all gross revenue |

**SQL techniques:** CTE, `ROW_NUMBER` (first session, order sequence), `FIRST_VALUE` (optional), joins, `CASE`, `HAVING`, window `SUM`, `NULLIF`.

**Analytical notes / limitations**
- Phase 01 baseline: 591 repeat buyers, 1,208 orders, 74,356.44 USD gross (3.84% of total gross revenue). These are all-period descriptive values, not yet campaign-attributed results.
- First-session UTM is missing for 30,999 of 394,318 first sessions (7.86%); some returning customers will necessarily fall into `(unattributed)`. That is a finding, not a reason to drop them.
- A returning buyer's first order may occur in a later session; acquisition is still the first recorded session. This is a deliberate first-touch acquisition rule.
- Alternative "repeat-session lens" (`is_repeat_session = 1`) gives 6,149 orders / 78,553 sessions, but 66.62% of repeat sessions lack UTM. Report it separately as session behavior, not as returning-customer contribution.
- No marketing cost, so contribution is revenue-based; no causality.

---

## 4. ADVANCED

### Q11 — Time on Page using Sessionization

**Business objective (Vietnamese):** đo thời gian khách hàng dành cho từng trang trong phễu để đánh giá mức độ tương tác và bối cảnh hóa điểm rơi, thay vì chỉ đếm lượt xem.

**Business definition and rules**

1. **Sessionize pageviews:** partition by `website_session_id`, order by `created_at ASC, website_pageview_id ASC`; assign `pageview_seq`.
2. **Next event:** `next_pageview_at = LEAD(created_at) OVER (PARTITION BY website_session_id ORDER BY created_at, website_pageview_id)`.
3. **Time on page:** `seconds_on_page = EXTRACT(EPOCH FROM (next_pageview_at - created_at))` for non-final pageviews.
4. **Final pageview:** `next_pageview_at IS NULL` → `seconds_on_page` is **undefined (NULL)**, not zero. There are 472,871 final pageviews and 715,253 measurable intervals.
5. **Session duration:** `MAX(created_at) - MIN(created_at)` per session (not the sum of dwell times; single-page sessions have duration 0).
6. **Outlier rule:** define and report an explicit rule before aggregation. Observed intervals range 15–501 seconds with no negative/zero values. Use a defensible cap (e.g., exclude intervals above 30 minutes or above the 99.5th percentile) and report how many intervals are excluded; never trim silently. Robust statistics (median, p90) should accompany the mean.
7. **Mapping:** aggregate by funnel step and/or `pageview_url`; attach step name. Optionally keep `/billing` vs `/billing-2` separate.

**Time-on-page assumption (must be documented in the query and report):** the gap between consecutive pageviews approximates time spent on the previous page, including network/server latency and time before the next recorded pageview. It does not measure time after the final pageview, exit intent, tab visibility, or idle time. Timestamps are naive (no timezone).

**Source tables / grain:** `website_pageviews`; pageview event grain → sessionized intervals → aggregated by page/step.

**Expected output columns (page/step-level result)**

| Column | Definition |
|---|---|
| `step` / `step_name` | Funnel step (optional) |
| `pageview_url` | Page path (or grouped billing variants) |
| `measurable_intervals` | Non-final pageviews with a next pageview |
| `sessions_with_interval` | Distinct sessions contributing intervals |
| `avg_seconds_on_page` | Mean seconds (after documented outlier rule) |
| `median_seconds_on_page` | Median seconds |
| `p90_seconds_on_page` | 90th percentile seconds |
| `final_pageviews_unmeasured` | Pageviews at this page with no next event |

Optional session-level output: `sessions`, `avg_session_duration_seconds`, `median_session_duration_seconds`, `p90_session_duration_seconds`, `max_session_duration_seconds`, `single_page_sessions`.

**SQL techniques:** CTE, `LEAD`, `LAG` (for validation/previous step), `ROW_NUMBER`, `EXTRACT(EPOCH ...)`, `percentile_cont`, `FILTER`, date/time functions, window functions.

**Analytical notes / limitations**
- Final pageviews cannot have time-on-page; the 32,313 `/thank-you-for-your-order` pageviews are final and share the order timestamp, so post-purchase dwell is not measurable.
- Phase 01 observed interval stats: min 15s, P25 86s, median 151s, mean 156.9s, P75 220s, max 501s; max session duration 1,584s (26.4 min). No negative/zero intervals.
- Do not sum page-level average times to infer session duration; sessions with one pageview have no intervals.

---

### Q12 — First-touch vs Last-touch Attribution

**Business objective (Vietnamese):** so sánh cách gán công trạng chuyển đổi/doanh thu cho kênh theo mô hình first-touch và last-touch, nhằm nhận diện kênh nào thu hút khách hàng mới so với kênh chốt đơn.

**Business definition and rules**

1. **Scope and unit:** all completed orders in the snapshot (32,313); attribution unit = order; credit metrics = 1 order and `orders.price_usd` gross revenue. Channel = `utm_source` with `(unattributed)`; optionally campaign-level variant.
2. **First-touch attribution:**
   - For each `user_id`, identify the first recorded session by `ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY created_at ASC, website_session_id ASC) = 1` (or `FIRST_VALUE` with the same ordering and frame).
   - Channel = that session's `utm_source`, or `(unattributed)` if missing.
   - Every order of that user receives the user's first-touch channel, regardless of which session produced the order.
3. **Last-touch attribution:**
   - For each order, take the `utm_source` of the order's session (`orders.website_session_id`). This is the last recorded session/touch before conversion because an order occurs at the end of its session, each session has at most one order, and `orders.created_at` equals the final thank-you pageview.
   - If the order session has missing UTM, channel = `(unattributed)`.
   - Do not substitute an earlier attributed session; that would be a different model ("last attributed touch") and must be labeled as such if ever added.
4. **Tie-breaking:**
   - First-touch: earliest session `created_at`; ties broken by lowest `website_session_id` (0 ties within a user were observed).
   - Last-touch: order session is unique per order; no tie. `LAST_VALUE` with an explicit frame can be used as an equivalent check.
5. **No fractional/multi-touch credit, no data-driven attribution, no spend-based weighting.**
6. **Outputs:** aggregate first-touch and last-touch results separately by channel, then `FULL OUTER JOIN` on channel so channels present in only one model are retained (including `(unattributed)`). Compute order/revenue differences and shares. Order by `first_touch_revenue DESC, last_touch_revenue DESC, channel ASC`.

**Source tables / grain:** `website_sessions` (first-touch), `orders` (order grain, last-touch session), both keyed by `user_id` / `website_session_id`.

**Expected output columns**

| Column | Definition |
|---|---|
| `channel` | UTM source or `(unattributed)` |
| `first_touch_orders` | Orders credited under first-touch |
| `first_touch_revenue` | Gross revenue credited under first-touch |
| `first_touch_order_share` | First-touch orders / all orders |
| `first_touch_revenue_share` | First-touch revenue / all gross revenue |
| `last_touch_orders` | Orders credited under last-touch |
| `last_touch_revenue` | Gross revenue credited under last-touch |
| `last_touch_order_share` | Last-touch orders / all orders |
| `last_touch_revenue_share` | Last-touch revenue / all gross revenue |
| `order_delta` | `last_touch_orders - first_touch_orders` |
| `revenue_delta` | `last_touch_revenue - first_touch_revenue` |

Optional campaign-level version: same structure grouped by `utm_campaign`.

**SQL techniques:** CTE, `ROW_NUMBER`, `FIRST_VALUE`, `LAST_VALUE` (explicit frame), `CASE`, `FULL OUTER JOIN`, window `SUM`, `NULLIF`.

**Analytical notes / limitations**
- Phase 01: 30,999 of 394,318 first sessions (7.86%) lack UTM; 52,329 of 78,553 repeat sessions (66.62%) lack UTM. Therefore `(unattributed)` is expected to receive much more last-touch credit than first-touch credit. That difference is partly a tracking-loss artifact, not proof that "direct" closes sales.
- First-touch and last-touch totals must reconcile: each model's order counts sum to 32,313 and revenue sums to 1,938,509.75. Verify both before reporting.
- No marketing cost; revenue credit is not profit or causal impact.
- Only `utm_source` and `(unattributed)` are in scope; organic search is not separately identifiable beyond referer/source labels present in the data.

---

### Q13 — Cohort LTV by First-session Month

**Business objective (Vietnamese):** theo dõi giá trị tích lũy của từng nhóm khách hàng theo tháng thu hút đầu tiên, so sánh cohort ở cùng độ tuổi và đánh giá chất lượng tăng trưởng theo thời gian.

**Business definition and rules**

1. **Customer identity:** `user_id` (logical cookie/device-level key). One user belongs to exactly one acquisition cohort.
2. **Acquisition month:** `cohort_month = DATE_TRUNC('month', MIN(created_at))` over all sessions of the user. No session is excluded; a user with no order still counts as an acquired user in the cohort size.
3. **Cohort users:** `COUNT(DISTINCT user_id)` in the cohort (all users, buyers and non-buyers). `cohort_buyers` = distinct users with ≥1 order.
4. **Revenue recognition:** assign each order to the customer's cohort and to `cohort_age_month = number of months between cohort_month and DATE_TRUNC('month', order.created_at)` (0 = acquisition month, 1 = next month, ...).
   - `gross_revenue = SUM(orders.price_usd)` at order grain.
   - `refunds`: pre-aggregate refunds to order level (join refunds via `order_item_id`), then assign refunds to the **order's** cohort age month so net revenue reflects the final value of orders acquired in that month. State this rule explicitly; do not assign refunds to the refund month for this LTV definition.
   - `net_revenue = gross_revenue - refunds`.
   - If the business wants cash/refund-timing recognition, create a separately labeled variant; do not mix definitions.
5. **Calendar spine:** generate all cohort-month × age-month combinations from 0 up to the maximum observable age (up to 36 months) so zero-revenue months are present; fill missing orders/refunds with 0.
6. **Cumulative metrics:** `SUM(net_revenue) OVER (PARTITION BY cohort_month ORDER BY cohort_age_month ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)`; same for gross.
   - `cumulative_ltv_per_user = cumulative_net_revenue / NULLIF(cohort_users, 0)` — **primary LTV**.
   - `cumulative_ltv_per_buyer = cumulative_net_revenue / NULLIF(cohort_buyers, 0)` — supporting.
   - Also return cumulative gross LTV per user as supporting.
7. **Output:** all cohort months and ages; order by cohort_month, cohort_age_month.

**Source tables / grain:** `website_sessions` (first-session month), `orders` (order revenue), `order_items` + `order_item_refunds` (net revenue). All joins must preserve order/item grain before aggregation.

**Expected output columns**

| Column | Definition |
|---|---|
| `cohort_month` | First-session month (YYYY-MM-01) |
| `cohort_age_month` | Months since acquisition (0, 1, 2, …) |
| `cohort_users` | All distinct users in cohort |
| `cohort_buyers` | Distinct users with ≥1 order |
| `orders` | Orders in cohort at this age |
| `gross_revenue` | Gross order revenue at this age |
| `refunds` | Refunds allocated to orders at this age |
| `net_revenue` | Gross revenue − refunds |
| `cumulative_gross_revenue` | Running gross revenue by cohort age |
| `cumulative_net_revenue` | Running net revenue by cohort age |
| `cumulative_ltv_per_user` | Cumulative net revenue / cohort users (primary) |
| `cumulative_ltv_per_buyer` | Cumulative net revenue / cohort buyers (supporting) |

**SQL techniques:** CTE, `MIN`, `DATE_TRUNC`, `generate_series` / calendar spine, `LEFT JOIN`, `COUNT(DISTINCT)`, conditional aggregation, cumulative window `SUM` with `ROWS UNBOUNDED PRECEDING`, date arithmetic.

**Analytical notes / limitations**
- 37 calendar months (2012-03 through 2015-03). March 2015 is partial through March 19; cohorts from late 2014 onward have short follow-up. **Never compare cumulative LTV across cohorts at different ages without aligning cohort age** (use the cohort-age curve or a fixed age such as month 6).
- Refund snapshot cutoff: orders after 2015-03-16 18:11:08 lack full 16-day refund follow-up; recent cohorts' net LTV may be slightly understated.
- `user_id` is cookie/device-level; users who clear cookies or switch devices may appear as new cohorts. LTV is revenue-based, not profit, and excludes marketing cost.
- 591 of 31,696 ordering users have 2+ orders, so repeat-purchase contribution is concentrated; per-user LTV is much lower than per-buyer LTV (Phase 01 snapshot: total gross / all users = 4.92 USD vs total gross / ordering users = 61.16 USD — descriptive ratios only, not cohort LTV).
- No discount/tax/shipping adjustments exist.

---

### Q14 — Rolling 28-day Revenue

**Business objective (Vietnamese):** làm mượt biến động doanh thu theo ngày để nhìn xu hướng trung hạn và phát hiện thay đổi mức doanh thu mà không bị nhiễu bởi từng ngày lẻ.

**Business definition and rules**

1. **Daily aggregate:** `order_date = DATE_TRUNC('day', orders.created_at)`; `daily_orders = COUNT(DISTINCT order_id)`; `daily_gross_revenue = SUM(orders.price_usd)`. Order grain; each order counted once. No joins to items/refunds.
2. **Calendar spine:** `generate_series` from the first order date (2012-03-19) to the last order date (2015-03-19) by 1 day = 1,096 days. `LEFT JOIN` daily aggregates; `COALESCE` missing orders/revenue to 0. Four dates have zero orders and must appear as zeros.
3. **Rolling 28-day window:** `SUM(daily_gross_revenue) OVER (ORDER BY calendar_date ROWS BETWEEN 27 PRECEDING AND CURRENT ROW)`; same for orders. This includes the current day + 27 prior days = 28 calendar days. The first 27 rows have a partial window; add `day_number` / `is_full_28d_window = (day_number >= 28)` or `COUNT(*) OVER (...)` to flag.
4. **Partial final day:** 2015-03-19 is partial (151 sessions, 12 orders); keep it in the series but flag `is_partial_day` and do not interpret the last rolling point as a full-day value.
5. Return one row per calendar date, ordered ascending.

**Source tables / grain:** `orders` (daily aggregate) + generated calendar spine.

**Expected output columns**

| Column | Definition |
|---|---|
| `calendar_date` | Calendar day |
| `daily_orders` | Orders on date (0 on no-order days) |
| `daily_gross_revenue` | Gross revenue on date (0 on no-order days) |
| `rolling_28d_orders` | Sum of daily orders over current + previous 27 days |
| `rolling_28d_gross_revenue` | Sum of daily gross revenue over current + previous 27 days |
| `is_full_28d_window` | True when 28 calendar rows are available |
| `is_partial_day` | True for 2015-03-19 (optional flag) |

**SQL techniques:** `generate_series` / date functions, CTE, `LEFT JOIN`, `COALESCE`, window `SUM` with `ROWS BETWEEN 27 PRECEDING AND CURRENT ROW`, `COUNT` window, `LAG`/`LEAD` (optional validation), `CASE`.

**Analytical notes / limitations**
- Missing order dates: 2012-04-28, 2012-05-05, 2012-05-06, 2012-05-07. Skipping the calendar spine would create incorrect windows.
- The rolling series is **gross revenue**, before refunds; a net variant would require a separate pre-aggregated refund daily series and must be labeled distinctly.
- The last day is partial; do not drop it silently. Present it with a flag and exclude/annotate it when comparing rolling endpoints.
- Timezone is naive; day boundaries depend on source convention.

---

### Q15 — Net Revenue by Product after Refunds

**Business objective (Vietnamese):** tính doanh thu thuần sau hoàn tiền theo từng sản phẩm, xếp hạng sản phẩm theo net revenue và cung cấp bức tranh gross – refund – COGS cho Finance.

**Business definition and rules**

1. **Base grain:** `order_items` (one unit per row) joined to `products`.
2. **Refund pre-aggregation CTE:** group `order_item_refunds` by `order_item_id`:
   - `refund_amount = SUM(refund_amount_usd)`
   - `refund_events = COUNT(*)`
3. `LEFT JOIN` to `order_items`; do not join raw refunds directly.
4. Aggregate by product:
   - `units_sold = COUNT(DISTINCT oi.order_item_id)`
   - `refunded_items = COUNT(DISTINCT CASE WHEN rf.refund_events > 0 THEN oi.order_item_id END)`
   - `gross_revenue = SUM(oi.price_usd)`
   - `total_cogs = SUM(oi.cogs_usd)`
   - `refund_amount = SUM(COALESCE(rf.refund_amount, 0))`
   - `net_revenue = gross_revenue - refund_amount`
   - `gross_profit_after_refunds = net_revenue - total_cogs` (conservative: COGS is not reversed on refunds in the source)
   - `net_margin = gross_profit_after_refunds / NULLIF(net_revenue, 0)` — label as net-revenue margin after COGS, not profit margin after opex.
   - `item_refund_rate = refunded_items / NULLIF(units_sold, 0)`
   - `revenue_refund_rate = refund_amount / NULLIF(gross_revenue, 0)`
   - `net_revenue_rank = RANK() OVER (ORDER BY net_revenue DESC)`; tie-break product_id for deterministic display.
5. Use `HAVING SUM(oi.price_usd) > 0` (or `COUNT(*) > 0`) so products without sales are not ranked. All 4 products have sales in this snapshot.

**Source tables / grain:** `order_items` (unit line) + `products` + pre-aggregated `order_item_refunds` (item grain).

**Expected output columns**

| Column | Definition |
|---|---|
| `product_id`, `product_name` | Product identifiers |
| `units_sold` | Units (order-item rows) sold |
| `gross_revenue` | Sum of item selling prices |
| `total_cogs` | Sum of item COGS |
| `refund_amount` | Sum of refund amounts |
| `net_revenue` | Gross revenue − refund amount |
| `gross_profit_after_refunds` | Net revenue − COGS (COGS not reversed) |
| `net_margin` | Gross profit after refunds / net revenue |
| `item_refund_rate` | Refunded items / units sold |
| `revenue_refund_rate` | Refund amount / gross revenue |
| `net_revenue_rank` | Rank by net revenue descending |

**SQL techniques:** CTE, pre-aggregation, `LEFT JOIN`, `CASE`, `COALESCE`, `NULLIF`, `HAVING`, window `RANK`, `ORDER BY`.

**Analytical notes / limitations**
- Product revenue includes both primary and secondary items; product 4 has 4,437 secondary units and 581 primary units. Do not use `orders.primary_product_id` for product revenue/refund totals.
- All refunds in this snapshot are full-price unit refunds; no partial refunds. Net revenue is not net profit: COGS is not reversed, and there is no marketing/opex/tax/shipping cost.
- Final 183 orders have incomplete refund follow-up; run a mature-window sensitivity check or clearly flag the all-period vs mature-period results.
- Product 3's item refund rate (6.04%) and product 1's (5.11%) are higher than the portfolio item rate (4.32%); product 3 is the highest. These are Phase 01 descriptive baselines; Phase 04 verifies with SQL and Phase 06 interprets with business context.
- Order of ranking must be by `net_revenue`, not `gross_revenue`; show both so Finance can see where refunds change the ranking.

---

## 5. SQL Technique Coverage Matrix

| Required SQL skill | Questions where it is exercised |
|---|---|
| `SELECT`, `WHERE`, `GROUP BY`, `HAVING` | All; `HAVING` explicitly Q7, Q10, Q15 |
| `JOIN` (inner/left/full) | Q6, Q7, Q8, Q9, Q10, Q12, Q13, Q14, Q15 |
| `CASE WHEN` | Q2, Q6, Q7, Q8, Q10, Q12, Q13, Q15 |
| CTE (`WITH`) | Q7–Q15 |
| Subqueries | Q1, Q5 (scalar), Q8, Q10, Q12, Q13 |
| Window functions | Q2, Q3, Q4, Q8, Q9, Q10, Q11, Q12, Q13, Q14, Q15 |
| `ROW_NUMBER` | Q8 (pageview step), Q10 (first session, order sequence), Q12 (first session) |
| `RANK` | Q2, Q4, Q15 |
| `LAG` | Q8 (previous step), Q11 (validation/previous step), Q14 (optional validation) |
| `LEAD` | Q11 (next pageview timestamp) |
| `FIRST_VALUE` | Q12 (first-touch channel) |
| `LAST_VALUE` | Q12 (last-touch verification, explicit frame) |
| Date and time functions | Q8, Q11, Q13, Q14 |
| Rolling aggregation | Q14 |
| Sessionization | Q8 (sequence), Q11 (pageview sessionization) |
| Funnel analysis | Q8 |
| Cohort analysis | Q13 |
| Attribution analysis | Q10, Q12 |

---

## 6. Output and Validation Contract for Phase 04

- Every SQL file (`01_basic_analysis.sql`, `02_intermediate_analysis.sql`, `03_advanced_analysis.sql`) contains the query for each question with comments explaining non-obvious logic.
- Every query is executed against PostgreSQL; results are saved under `sql/analysis/outputs/` with one CSV per question (or per result set where a question returns two).
- `reports/business_analysis.md` documents, for each question: business objective, business definition, SQL logic, expected output columns, actual result, and Vietnamese business interpretation.
- Reconciliation checks required before reporting:
  - Q1: 472,871 sessions; 32,313 orders; 0.068334 conversion.
  - Q2: sessions by source including `(unattributed)` sum to 472,871.
  - Q3: device percentages sum to 100%.
  - Q4: top 10 pageviews ≤ 1,188,124; shares use total pageviews.
  - Q5: gross revenue 1,938,509.75; COGS 722,370.25; item reconciliation exact.
  - Q6: orders sum across source labels = 32,313.
  - Q7 / Q15: item counts sum to 40,025; gross revenue sums to 1,938,509.75; refunds sum to 85,338.69; net revenue sums to 1,853,171.06.
  - Q8: step 1 = 472,871; step 7 = 32,313; monotonic non-increasing sessions.
  - Q9: device revenue sums to 1,938,509.75; sessions sum to 472,871.
  - Q10: returning buyer count = 591; returning orders = 1,208; returning gross revenue = 74,356.44 (before campaign split).
  - Q12: each attribution model sums to 32,313 orders and 1,938,509.75 revenue.
  - Q13: cohort users sum to 394,318; cumulative gross revenue at final age across cohorts = 1,938,509.75; cumulative net revenue = 1,853,171.06 (subject to calendar-spine completeness).
  - Q14: sum of daily gross revenue = 1,938,509.75; 1,096 calendar rows; zero-order dates present.
  - Q15: gross revenue 1,938,509.75; refunds 85,338.69; net revenue 1,853,171.06; 4 products.

---

## 7. Status

This document is the **Phase 01 specification** for the 15 SQL analyses. The queries were implemented in `sql/analysis/01_basic_analysis.sql`, `02_intermediate_analysis.sql`, and `03_advanced_analysis.sql`, executed against PostgreSQL 18.6, and validated (62/62 database checks; 43/43 analytics-model checks). Actual results and Vietnamese business interpretation are in `reports/business_analysis.md`; CSV outputs are in `sql/analysis/outputs/`.
