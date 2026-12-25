# Methodology — E-commerce Web Analytics

**Project:** E-commerce Web Analytics: Marketing Performance, Customer Journey & Revenue Analysis  
**Business:** Xóm Ecom Tracker — E-commerce Website Analytics  
**Status:** Phases 01–06 completed; Power BI delivered as SQL views + DAX + model/design/implementation assets + wireframes (no `.pbix`; Power BI Desktop unavailable).

---

## 1. Analytical Objective and Design Principles

The project answers four stakeholder groups' questions from one consistent data model:

- **CMO:** which sources/campaigns create valuable traffic, how attribution models differ, how returning customers contribute.
- **Product Manager:** how users move through the funnel, where they drop, how long they spend, how devices differ.
- **Finance:** gross revenue, COGS, refunds, net revenue, product-level refund risk and net revenue ranking.
- **Data Science:** customer-level structure, cohorts, LTV and attribution-ready datasets.

Principles applied throughout:

1. **Raw data is immutable.** `data/raw/` is only read; SHA-256 hashes verified against the Phase 01 profile before and after processing.
2. **Grain-first analysis.** Every metric has a declared grain and denominator; order totals are never summed after joining one-to-many children.
3. **No silent data loss or imputation.** 0 rows excluded; missing UTM values are preserved and labelled `(unattributed)`.
4. **Single source of truth for definitions.** `docs/kpi_definitions.md`; Python, SQL and DAX reconcile to the same baseline.
5. **Executed and verified.** Every phase was run: Phase 02 pipeline (119/119 checks), notebooks (executed), PostgreSQL 18.6 pipeline (62/62 database checks, 43/43 model checks), 18 SQL result sets (16 business-question outputs + 2 supplementary diagnostics), wireframes and PDF.
6. **Honest scope.** No ad spend, no customer PII, no fabricated `.pbix` or screenshots.

---

## 2. Data Understanding (Phase 01)

- Inspected all six raw CSV files directly: formats, row/column counts, dtypes, nulls, duplicates, candidate keys, foreign keys, cardinalities, date ranges, funnel structure and timing.
- Confirmed grain:
  - `website_sessions`: 1 row/session (472,871).
  - `website_pageviews`: 1 row/pageview (1,188,124); 1–7 per session, strict linear 7-step funnel.
  - `orders`: 1 row/order (32,313); `website_session_id` unique → 1 session : 0..1 order.
  - `order_items`: 1 row/product line/unit (40,025); 1–2 per order.
  - `products`: 1 row/product (4).
  - `order_item_refunds`: 1 row/refund event (1,731); at most 1 refund per item in this snapshot; 8 orders have 2 refunds on 2 items.
- Validated timeline: `sessions.created_at` = first pageview (472,871/472,871); `orders.created_at` = final `/thank-you-for-your-order` pageview (32,313/32,313).
- Validated order/item/refund reconciliation: item counts, order price/COGS totals, primary product, refund amount = item price, 0 orphan FKs.
- Identified key risks: missing UTM (83,328 sessions; 17.62%) concentrated in repeat sessions (52,329/78,553 = 66.62%); right-censored refund window (183 orders after 2015-03-16 18:11:08); partial Mar 2015; cookie-level `user_id`; linear funnel; no marketing cost; product 4 add-on lifecycle; refund anomaly for product 1 in Aug–Sep 2014.
- Deliverables: `reports/data_dictionary.md`, `reports/data_quality_report.md`, `reports/erd.png`, `reports/phase01_profile.json`, `docs/project_scope.md`, `docs/business_questions.md`, `docs/kpi_definitions.md`.

---

## 3. Data Cleaning and Processing (Phase 02)

**Code:** `python/config.py`, `python/utils/helpers.py`, `python/processing/{data_loader,data_cleaning,data_validation,export_data}.py`, `python/pipelines/run_phase02.py`.

### Cleaning decisions

| Decision | Rule |
|---|---|
| Row preservation | No row deleted; 1,735,068 raw rows → 1,735,068 processed rows |
| Timestamps | Parse `created_at` as `datetime64[ns]` with format `%Y-%m-%d %H:%M:%S`; 0 parse failures |
| Money | Round to 2 decimals (`float64` in Parquet; cast to `NUMERIC(12,2)` in PostgreSQL) |
| Flags/counts | Integer types; no fabricated quantities (each order item = 1 unit) |
| UTM missing | Source columns remain NULL; add `utm_source_label`/`utm_campaign_label`/`utm_content_label` = `(unattributed)` when missing; `referer_missing`; `traffic_tracking_status` = `attributed` / `unattributed_no_referrer` / `unattributed_with_referrer` |
| Pageview sequence | Sort by `(website_session_id, created_at, website_pageview_id)`; add `pageview_seq`, canonical `funnel_step`, `funnel_step_name`; `next_pageview_at` via session `LEAD`; `seconds_to_next_pageview`; `is_final_pageview` |
| Refund maturity | `has_full_refund_window = created_at <= 2015-03-16 18:11:08` (refund snapshot max − 16-day empirical lag); 32,130 true / 183 false |
| Product URL | Explicit slug mapping by `product_id`; product 4 uses lowercase `mini-bear` |

### Validation and outputs

- `validate_processed` runs **119 checks**: row counts, PK uniqueness, duplicates, null preservation, derived-field consistency, FK integrity, timeline, order/item/refund reconciliation, refund lag, user/repeat logic, non-positive values, baseline totals. **119/119 passed.**
- Outputs: `data/processed/*.parquet` (6 tables), `reports/phase02_validation.json`, `reports/data_quality_comparison.md`.
- No raw data was modified; raw hashes verified unchanged.

---

## 4. Exploratory Data Analysis (Phase 03)

**Notebooks (executed with outputs):**

1. `notebooks/01_data_understanding.ipynb` — raw schema, nulls, keys, cardinality, date coverage, funnel structure.
2. `notebooks/02_data_cleaning.ipynb` — before/after comparison, derived fields, validation summary.
3. `notebooks/03_exploratory_data_analysis.ipynb` — traffic, behavior, conversion, revenue, refund, customer/cohort, attribution and rolling revenue; generates **17 charts** in `reports/figures/` and `reports/eda_metrics.json`.

**EDA approach:** descriptive exploration on processed Parquet; no statistical significance tests or causal claims. Each chart has a title, labelled axes/units and an interpretation in `reports/eda_report.md`. Charts cover line, bar, histogram, boxplot and heatmap requirements. Observations are explicitly marked as exploratory; Phase 04 SQL provides the formal KPI verification.

**Key exploratory findings:** see `reports/eda_report.md`; highlights include mobile conversion gap (3.09% vs 8.50%), funnel drops at Entry→Products (44.76%) and Product detail→Cart (54.83%), product 1 Aug–Sep 2014 refund spike, returning-buyer contribution concentration and UTM loss in repeat sessions.

---

## 5. PostgreSQL Database and Analytical Model (Phase 04)

**Execution:** `python python/pipelines/run_phase04.py` (embedded PostgreSQL 18.6 by default; `USE_EXTERNAL_POSTGRES=1` + `DATABASE_URL`/PG variables for an existing server). SQL scripts: `sql/01_database_setup.sql`, `02_table_creation.sql`, `03_data_validation.sql`, `modeling/01_analytics_model.sql`, `modeling/02_powerbi_views.sql`.

### 5.1 Schemas

- `raw`: exact source CSVs loaded via `COPY` (no constraints; audit layer). Row counts match raw.
- `staging`: typed, constrained tables loaded from processed Parquet via temporary CSV + `COPY`; PK/FK/CHECK/UNIQUE + targeted indexes. 62/62 validation checks passed (row counts, PK, FK, derived fields, timeline, reconciliation, maturity, baseline).
- `analytics`: star schema and summary tables:
  - `dim_date` (1,461 days, 2012-01-01–2015-12-31), `dim_product` (4), `dim_customer` (394,318 logical `user_id`s with acquisition, cohort, repeat-buyer and value attributes).
  - `fact_sessions` (472,871; order outcome rolled up), `fact_orders` (32,313), `fact_order_items` (40,025), `fact_refunds` (1,731), `fact_pageviews` (1,188,124).
  - `cohort_ltv` (703 cohort-age rows), `rolling_28d_revenue` (1,096 days).
  - 20 `pbi_*` views for Power BI (`pbi_dim_*`, `pbi_fact_*`, `pbi_cohort_ltv`, `pbi_rolling_28d_revenue`, `pbi_funnel_summary`, `pbi_url_pageviews`, `pbi_time_on_page`, `pbi_channel_performance`, `pbi_campaign_performance`, `pbi_device_performance`, `pbi_product_performance`, `pbi_attribution_comparison`, `pbi_returning_buyer_campaigns`, `pbi_monthly_performance`).

### 5.2 Modeling decisions

- Each fact has one active date role: sessions → `session_date_key`, orders/order items → `order_date_key`, refunds → `refund_date_key`, pageviews → `pageview_date_key`. Alternate date keys are attributes only.
- Refunds pre-aggregated to order/item grain before joining to prevent fanout. `fact_refunds` remains refund-event grain for timing/lag.
- `fact_pageviews` denormalizes session attributes (device, source, tracking status) to avoid a direct pageview↔session relationship in Power BI.
- `dim_customer` derives from `user_id`; no users source table. Acquisition = first recorded session. Repeat buyer = ≥2 orders.
- Model validation: **43/43 checks passed**, including fact totals, dim counts, cohort net sum 1,853,171.06, rolling peak 151,775.71 on 2014-12-24, and view row counts.

### 5.3 SQL analysis methodology (Q1–Q15)

All queries are in `sql/analysis/01_basic_analysis.sql`, `02_intermediate_analysis.sql`, `03_advanced_analysis.sql`, plus two supplementary refund diagnostics in `04_supplementary_analysis.sql`; actual outputs in `sql/analysis/outputs/` (18 result sets). Method highlights:

| Question | Method / rule |
|---|---|
| Q1 | Distinct sessions/orders; conversion denominator = all sessions |
| Q2/Q3 | Source/device mix with window shares; `(unattributed)` included |
| Q4 | Top 10 URLs by pageviews; shares over all 1,188,124 pageviews |
| Q5 | Order-level gross revenue/COGS; item-level sums as reconciliation checks only |
| Q6 | Sessions LEFT JOIN orders on unique session id; conversion per source incl. `(unattributed)` |
| Q7 | Refund pre-aggregation by item; primary `item_refund_rate = refunded items / items sold`; secondary revenue rate |
| Q8 | `ROW_NUMBER` pageview sequence; 7-step funnel; `LAG` previous step; drop-off |
| Q9 | Session→order 1:0..1; revenue by device at order grain; no raw item join |
| Q10 | Returning buyer = user with ≥2 orders; acquisition = campaign of first session; `ROW_NUMBER` for order sequence; `HAVING` |
| Q11 | Sessionization with `LEAD`; time-on-page = next timestamp − current timestamp; final pageview NULL; outlier rule > 1,800s excluded (0 observed) |
| Q12 | First-touch via `FIRST_VALUE` over user's sessions; last-touch via `LAST_VALUE` on order-session channel; no non-direct substitution; both models reconcile |
| Q13 | Cohort month from first session; calendar spine cohort × observable age; refunds assigned to order's cohort age; cumulative net revenue window; LTV per acquired user (primary) and per buyer |
| Q14 | Daily order-grain revenue on complete 1,096-day calendar spine; rolling 28-day window `ROWS BETWEEN 27 PRECEDING AND CURRENT ROW`; partial final day flagged |
| Q15 | Product item-level gross − pre-aggregated refunds = net; COGS not reversed; `RANK` by net revenue; margin context |

Cross-question reconciliation passed: totals, funnel, device, returning, attribution, cohort, rolling and product outputs all match the baseline. Full results and Vietnamese interpretations: `reports/business_analysis.md`.

---

## 6. Power BI Methodology (Phase 05)

**Environment check:** Power BI Desktop is not installed; therefore no `.pbix` was created and no fake PBIX/screenshot was produced.

Delivered instead:

- 20 SQL views `analytics.pbi_*` for Import mode.
- `powerbi/data_model.md`: star schema, 13 relationships, forbidden/ambiguous relationships, date roles, filter-context semantics, validation targets.
- `powerbi/dax_measures.md`: DAX measures for all required KPIs plus supporting refund, product, journey, attribution and rolling measures; format strings; reconciliation checklist.
- `powerbi/dashboard_design.md`: four-page layout, visual field mapping, interactions, tooltips, drill-through, accessibility, QA checklist.
- `powerbi/powerbi_implementation_guide.md`: step-by-step connection, import, relationships, date table, measures, pages, validation, save/publish/refresh, troubleshooting.
- `powerbi/theme.json`: consistent theme.
- `powerbi/screenshots/page1…page4_*_wireframe.png`: four **wireframes built from actual project data**, explicitly labelled "WIREFRAME · NOT A POWER BI SCREENSHOT". Generator: `python/pipelines/build_wireframes.py`.

**Key DAX semantics:** Executive measures use `pbi_fact_orders` for gross/COGS/order-cohort refund/net and `pbi_fact_sessions` for sessions/orders/conversion; product measures use `pbi_fact_order_items`; `Total Refund Amount` is order-cohort (not refund-date cash) to preserve `Gross − Refund = Net` in date filters. `Refund Rate` = revenue-weighted; `Item Refund Rate` = product primary; `Order Refund Rate` = supporting. `Customer LTV` is guarded to require one cohort and one cohort-age in context.

---

## 7. Business Insights & Recommendations (Phase 06)

Final insights and recommendations are in `reports/final_report.pdf` and `README.md`. Evidence rules:

- Every metric/insight traces to `sql/analysis/outputs/`, `reports/eda_metrics.json`, or validation JSON.
- Recommendations distinguish **evidence** from **hypothesis**; e.g., the Aug–Sep 2014 product-1 refund spike is flagged for investigation, not assigned a cause.
- Attribution findings are described as model/tracking differences, not causal ROI.
- Limitations (missing UTM, censoring, partial periods, cookie identity, linear funnel, no marketing cost, COGS not reversed) accompany the relevant recommendations.

---

## 8. Reproducibility

```bash
# 1) Environment
python -m pip install -r requirements.txt

# 2) Phase 01 profiling + ERD (optional re-run)
python python/profiling/profile_phase01.py
python python/profiling/build_erd.py

# 3) Phase 02 processing + validation + comparison report
python python/pipelines/run_phase02.py

# 4) Phase 03 notebooks (build + execute) and EDA report assets
python python/pipelines/build_notebooks.py

# 5) Phase 04 PostgreSQL (embedded by default) + all SQL outputs
python python/pipelines/run_phase04.py

# 6) Phase 05 wireframes and Phase 06 PDF report
python python/pipelines/build_wireframes.py
python python/pipelines/build_final_report.py
```

- Database credentials are read from environment variables / `.env` (see `.env.example`); no passwords are hardcoded.
- Embedded PostgreSQL data lives outside the repository (`%TEMP%/opencode/pgdata_ecommerce` on this machine); for Power BI Desktop use `python python/db/start_embedded_pg.py` or a standard PostgreSQL server.
- All generated artifacts are deterministic except timestamps in `phase01_profile.json` and query elapsed times in `phase04_query_outputs.json`.

---

## 9. Tools and Versions

| Tool | Version / use |
|---|---|
| Python | 3.13.1 |
| Pandas / NumPy | 2.2.3 / 2.2.3 |
| Matplotlib / Seaborn | 3.10.7 / 0.13.2 |
| PyArrow | 21.0.0 |
| Jupyter (nbformat / nbclient / ipykernel) | 5.10.4 / 0.10.4 / 7.1.0 |
| PostgreSQL | 18.6 (embedded server via `embedded-postgres` 18.6.3) |
| psycopg | 3.3.10 (`psycopg[binary]`) |
| Power BI Desktop | Not installed — no PBIX generated |
| PDF rendering | Microsoft Edge headless (`--print-to-pdf`) from HTML/CSS report source |
| PyMuPDF | PDF page/text verification |

---

## 10. Known Limitations

1. **Attribution loss:** 17.62% sessions missing UTM; 66.62% of repeat sessions missing UTM. `(unattributed)` is a data-quality bucket, not a channel.
2. **Refund right-censoring:** 183 orders after 2015-03-16 18:11:08 lack a full 16-day refund follow-up; all-period refund rates/LTV for recent cohorts may be slightly understated.
3. **Partial periods:** 2015-03-19 and March 2015 are partial; rolling 28-day endpoint and 2015-03 cohort are immature.
4. **Customer identity:** `user_id` is a logical cookie/device-level key; no user table, demographics or cross-device identity.
5. **No marketing cost:** no ad spend/impressions; no ROAS/CAC/ROI or causal lift.
6. **No profit after opex:** COGS is not reversed on refunds; no tax, shipping, discounts or operating expenses; net revenue ≠ net profit.
7. **Linear funnel:** no loops/revisits/exit events; product 4 add-on sales lack product-4 pageviews.
8. **Refund reasons:** no reason codes; product-1 Aug–Sep 2014 anomaly requires operational investigation.
9. **Power BI:** implementation assets delivered, but `.pbix` and real Power BI screenshots require Power BI Desktop.
