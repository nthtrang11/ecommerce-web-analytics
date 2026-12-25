# KPI Definitions — E-commerce Web Analytics

**Project:** E-commerce Web Analytics: Marketing Performance, Customer Journey & Revenue Analysis  
**Phase:** 01 — definitions and baseline reconciliation; implemented in Phases 04–05 (see `reports/business_analysis.md` and `powerbi/dax_measures.md`)  
**Currency:** USD · **Snapshot:** sessions/orders through 2015-03-19; refunds through 2015-04-01 · **Baseline source:** `reports/phase01_profile.json`

---

## 1. Mục đích và quy ước chung

Tài liệu này là **nguồn định nghĩa chuẩn (single source of truth)** cho mọi KPI xuất hiện trong SQL, EDA, Power BI và báo cáo cuối. Mỗi KPI phải trả lời được bốn câu hỏi: **(1) grain nào? (2) tử số? (3) mẫu số? (4) phạm vi thời gian/bộ lọc nào?**

| Quy ước | Định nghĩa |
|---|---|
| Grain | Đơn vị quan sát nhỏ nhất của metric. Không cộng các metric khác grain trong cùng một phép tính. |
| Doanh thu | `orders.price_usd` là doanh thu gross cấp đơn; `order_items.price_usd` là doanh thu cấp dòng sản phẩm (1 đơn vị). Không cộng cả hai. |
| COGS | `orders.cogs_usd` (cấp đơn) hoặc `order_items.cogs_usd` (cấp dòng). Không hoàn tác COGS khi có refund. |
| Refund | `order_item_refunds.refund_amount_usd`; trong snapshot này mọi refund bằng đúng giá bán một dòng sản phẩm. |
| Missing UTM | Gán nhãn `(unattributed)`; không xóa, không tự động gán "direct" hoặc nguồn trả phí. |
| Tỷ lệ | Trả về số thập phân (0–1) trong SQL/CSV; khi hiển thị dạng % mới nhân 100 và ghi rõ `%`. Dùng `NULLIF(mẫu số, 0)`. |
| Thời gian | Naive timestamp theo hệ thống nguồn; không có múi giờ. Ngày 19/03/2015 và tháng 03/2015 là dữ liệu dở dang. |
| Phạm vi mặc định | Toàn bộ snapshot (all-period) cho baseline; mọi biểu đồ có bộ lọc ngày phải ghi rõ kỳ đang xem. |
| Cửa sổ refund đầy đủ | 16 ngày theo độ trễ refund tối đa quan sát được; đơn sau **2015-03-16 18:11:08** (183 đơn) chưa đủ 16 ngày theo dõi tính đến snapshot refund 2015-04-01 18:11:08. |

---

## 2. KPI Summary (Baseline toàn kỳ — dùng để đối soát)

Các giá trị dưới đây là **baseline đối soát từ dữ liệu gốc Phase 01**, chưa phải kết quả phân tích cuối. Phase 04/05 phải tái tạo đúng các giá trị này trước khi diễn giải.

| KPI | Công thức chuẩn | Grain / mẫu số | Giá trị baseline |
|---|---|---|---:|
| **Total Sessions** | `COUNT(DISTINCT website_session_id)` | Session | **472,871** |
| **Total Orders** | `COUNT(DISTINCT order_id)` | Order | **32,313** |
| **Conversion Rate** | `Total Orders / Total Sessions` | Order / session; mẫu số = tất cả phiên | **0.068334** (6.83%) |
| **Gross Revenue** | `SUM(orders.price_usd)` | Order; trước refund | **1,938,509.75 USD** |
| **Total COGS** | `SUM(orders.cogs_usd)` | Order | **722,370.25 USD** |
| **Gross Profit** (supporting) | `Gross Revenue - Total COGS` | Order | **1,216,139.50 USD** |
| **Gross Margin** (supporting) | `Gross Profit / Gross Revenue` | Order | **0.627358** (62.74%) |
| **Total Refund Amount** | `SUM(order_item_refunds.refund_amount_usd)` | Refund event / order item | **85,338.69 USD** |
| **Net Revenue** | `Gross Revenue - Total Refund Amount` | Order; sau refund | **1,853,171.06 USD** |
| **Refund Rate** (portfolio default, revenue-weighted) | `Total Refund Amount / Gross Revenue` | USD / USD | **0.044023** (4.40%) |
| **Item Refund Rate** (product primary) | `Refunded Items / Units Sold` | Order item | **0.043248** (4.32%) |
| **Order Refund Rate** (supporting) | `Orders with >=1 refund / Total Orders` | Order | **0.053322** (5.33%) |
| **Average Order Value (AOV)** | `Gross Revenue / Total Orders` | USD / order | **59.99 USD** (59.9916) |
| **Returning Customers** (repeat buyers) | Distinct `user_id` with `>= 2` orders | Customer (`user_id`) | **591 users** |
| **Returning Buyer Orders** (supporting) | Orders from returning buyers | Order | **1,208 orders** |
| **Returning Buyer Gross Revenue** (supporting) | Gross revenue from returning buyers | Order | **74,356.44 USD** (3.84% of gross) |
| **Returning Sessions** (supporting, different concept) | `COUNT(*) WHERE is_repeat_session = 1` | Session | **78,553 sessions** (16.61%) |
| **Customer LTV** | Cumulative net revenue per acquired user by cohort age | Cohort × age month; per acquired `user_id` | **Không có một con số toàn kỳ** — phụ thuộc cohort age; xem §3.12 |
| **Units Sold** (supporting) | `COUNT(order_item_id)` | Order item (1 unit/row) | **40,025** |
| **Items per Order** (supporting) | `Units Sold / Total Orders` | Item / order | **1.2387** |
| **Buyer Share of Users** (supporting) | `Ordering Users / Distinct Users` | User | **0.080382** (8.04%) |

> **Lưu ý về thuật ngữ "Refund Rate":** trong dự án có ba định nghĩa hợp lệ. Để tránh nhầm lẫn, mọi biểu đồ/báo cáo phải ghi rõ loại nào. Measure Power BI tên `Refund Rate` mặc định dùng **revenue-weighted** (`Total Refund Amount / Gross Revenue`) cho Executive Overview; phân tích sản phẩm (Q7/Q15) dùng **Item Refund Rate** làm chính và hiển thị thêm **Revenue Refund Rate**; **Order Refund Rate** chỉ dùng như chỉ tiêu bổ sung.

---

## 3. Detailed KPI Definitions

### 3.1 Total Sessions

- **Định nghĩa:** số phiên truy cập duy nhất trong kỳ.
- **Công thức:** `COUNT(DISTINCT website_session_id)` từ `website_sessions`.
- **Grain / đơn vị:** 1 dòng = 1 phiên.
- **Bộ lọc:** toàn bộ snapshot; nếu lọc ngày, dùng ngày bắt đầu phiên (`website_sessions.created_at`) một cách nhất quán.
- **Baseline:** 472,871.
- **Giới hạn:** phiên là đơn vị kỹ thuật (cookie/session), không phải người dùng duy nhất. Một `user_id` có thể có 1–4 phiên.

### 3.2 Total Orders

- **Định nghĩa:** số đơn hàng hoàn tất duy nhất trong kỳ.
- **Công thức:** `COUNT(DISTINCT order_id)` từ `orders`.
- **Grain / đơn vị:** 1 dòng = 1 đơn.
- **Baseline:** 32,313.
- **Giới hạn:** đơn hàng được ghi nhận khi có trang `/thank-you-for-your-order`; không có trạng thái hủy/thanh toán thất bại trong nguồn. Không có đơn nào trên 2 sản phẩm trong snapshot.

### 3.3 Conversion Rate

- **Định nghĩa:** tỷ lệ phiên tạo ra đơn hàng.
- **Công thức:** `Total Orders / Total Sessions` = `32,313 / 472,871`.
- **Mẫu số:** **tất cả phiên**, bao gồm phiên thiếu UTM (`(unattributed)`). Không loại phiên nào khỏi mẫu số tổng thể.
- **Theo nguồn (Q6):** `orders / sessions` trong từng nhóm nguồn, có dòng `(unattributed)` riêng.
- **Baseline:** 0.068334 (6.83%).
- **Giới hạn:** là session-level conversion, không phải user-level purchase rate. Mỗi phiên tối đa 1 đơn nên không có fanout; vẫn dùng `COUNT(DISTINCT)` để phòng thủ. Conversion rate không phản ánh giá trị đơn (xem AOV/Gross Revenue) và không phải ROI.

### 3.4 Gross Revenue

- **Định nghĩa:** tổng doanh thu bán hàng trước hoàn tiền.
- **Công thức:** `SUM(orders.price_usd)`; đối soát bằng `SUM(order_items.price_usd)`.
- **Grain:** order (hoặc order_item khi phân tích sản phẩm). Không cộng cả hai.
- **Baseline:** 1,938,509.75 USD.
- **Giới hạn:** không bao gồm thuế, phí vận chuyển, giảm giá (không có trong nguồn); là doanh thu gross, không phải lợi nhuận.

### 3.5 Total COGS

- **Định nghĩa:** tổng giá vốn hàng bán.
- **Công thức:** `SUM(orders.cogs_usd)`; đối soát bằng `SUM(order_items.cogs_usd)`.
- **Baseline:** 722,370.25 USD.
- **Giới hạn:** COGS không được hoàn tác khi sản phẩm bị refund trong nguồn; không có chi phí vận hành/marketing.

### 3.6 Gross Profit và Gross Margin (supporting)

- **Gross Profit** = `Gross Revenue - Total COGS` = 1,216,139.50 USD.
- **Gross Margin** = `Gross Profit / Gross Revenue` = 0.627358 (62.74%).
- **Grain:** order. Đây là lợi nhuận gộp **trước hoàn tiền** và trước chi phí vận hành/marketing; không phải lợi nhuận ròng.

### 3.7 Total Refund Amount

- **Định nghĩa:** tổng giá trị hoàn tiền trong kỳ.
- **Công thức:** `SUM(order_item_refunds.refund_amount_usd)`.
- **Grain:** refund event (trong snapshot: 1 refund = 1 order item).
- **Baseline:** 85,338.69 USD qua 1,731 refund events / 1,731 order items / 1,723 orders.
- **Giới hạn:** mọi refund trong snapshot là hoàn tiền toàn phần đúng giá trị dòng sản phẩm; không có hoàn tiền một phần. Không cộng refund trực tiếp vào bảng orders ở grain order nếu chưa tổng hợp theo `order_item_id`/`order_id`.

### 3.8 Net Revenue

- **Định nghĩa:** doanh thu còn lại sau khi trừ hoàn tiền.
- **Công thức:** `Gross Revenue - Total Refund Amount` = 1,938,509.75 − 85,338.69 = **1,853,171.06 USD**.
- **Grain:** order-level (tổng hợp) hoặc product-level (từ order_items trừ refund theo item).
- **Giới hạn:** **không phải lợi nhuận ròng**. COGS không được hoàn tác khi refund; không có chi phí marketing/vận hành/thuế. Đơn trong 183 đơn cuối có thể chưa ghi nhận đủ refund do cửa sổ quan sát 16 ngày.

### 3.9 Refund Rate (ba biến thể — luôn ghi rõ loại)

| Biến thể | Công thức | Mẫu số | Baseline | Dùng chính ở đâu |
|---|---|---|---:|---|
| **Refund Rate** (portfolio default, revenue-weighted) | `Total Refund Amount / Gross Revenue` | Doanh thu gross | 0.044023 (4.40%) | Executive Overview (DAX `Refund Rate`), Finance |
| **Item Refund Rate** (product primary) | `Refunded Items / Units Sold` = `1,731 / 40,025` | Số dòng sản phẩm bán ra | 0.043248 (4.32%) | Q7, Q15, product refund analysis |
| **Order Refund Rate** (supporting) | `Orders with >=1 refund / Total Orders` = `1,723 / 32,313` | Số đơn | 0.053322 (5.33%) | Chỉ tiêu bổ sung |

- **Quy tắc:** không dùng lẫn các mẫu số. Ở cấp sản phẩm trong snapshot này, Item Refund Rate và Revenue Refund Rate trùng nhau vì mọi refund đều hoàn toàn phần và mỗi sản phẩm có đơn giá cố định; đây là đặc điểm dữ liệu, không phải quy luật chung. Ở cấp tổng thể, ba tỷ lệ khác nhau (4.32% / 4.40% / 5.33%).
- **Refunded Items:** `COUNT(DISTINCT order_item_id)` trong `order_item_refunds` (hoặc `CASE WHEN refund_events > 0` sau khi pre-aggregate).
- **Giới hạn:** 183 đơn cuối sau 2015-03-16 18:11:08 chưa đủ 16 ngày theo dõi refund; nên báo cáo thêm mature-window sensitivity.

### 3.10 Average Order Value (AOV)

- **Định nghĩa:** giá trị đơn hàng trung bình theo doanh thu gross.
- **Công thức:** `Gross Revenue / Total Orders` = `1,938,509.75 / 32,313` = **59.99 USD** (59.991636).
- **Grain:** order. Không tính bằng cách chia tổng item revenue cho số item (đó là giá bán trung bình mỗi sản phẩm, không phải AOV).
- **Giới hạn:** AOV bị ảnh hưởng bởi cơ cấu sản phẩm (23.87% đơn có 2 sản phẩm) và giá sản phẩm; không phải giá trị trung bình của khách hàng.

### 3.11 Returning Customers

Khái niệm "khách quay lại" có hai cách hiểu khác nhau trong dữ liệu; **không được dùng thay thế nhau**:

| Khái niệm | Định nghĩa | Baseline | Dùng cho |
|---|---|---|---:|
| **Returning session** | `is_repeat_session = 1` (phiên không phải phiên đầu tiên của `user_id`) | 78,553 phiên (16.61% tổng phiên); 6,149 đơn (19.03% tổng đơn) | Hành vi phiên, Q1/Q3/Q9 context |
| **Returning customer / repeat buyer** (chuẩn cho Q10, DAX `Returning Customers`) | `user_id` có **≥ 2 đơn hoàn tất** trong kỳ phân tích | **591 users**; 1,208 đơn; 74,356.44 USD gross (3.84% tổng gross) | Q10, Q12, Marketing Performance |
| **Returning buyer contribution** | Tỷ trọng đơn/doanh thu của nhóm repeat buyer | 1,208 / 32,313 đơn = 3.74%; 74,356.44 / 1,938,509.75 = 3.84% | Báo cáo CMO |

- **Acquisition campaign cho returning customer:** UTM campaign của **phiên đầu tiên** (earliest `created_at`, tie-break `website_session_id`); nếu thiếu UTM → `(unattributed)`. Không lấy campaign của đơn gần nhất hay phiên quay lại.
- **Vì sao 591 users nhưng 6,149 đơn trên phiên quay lại?** Vì `is_repeat_session = 1` bao gồm mọi phiên sau phiên đầu, kể cả phiên không mua; còn repeat buyer chỉ tính người thực sự có ≥ 2 đơn. Đây là hai grain khác nhau.
- **Giới hạn:** `user_id` là khóa logic cookie/thiết bị; không xác minh được một người thật; first-session UTM thiếu 7.86% nên một phần returning customers thuộc `(unattributed)`.

### 3.12 Customer LTV

- **Định nghĩa chuẩn (primary):** giá trị doanh thu thuần tích lũy trên mỗi khách hàng được thu hút trong một cohort tháng, tại một độ tuổi cohort (cohort age month) nhất định.
- **Công thức:**
  - `cohort_month = DATE_TRUNC('month', MIN(website_sessions.created_at))` theo từng `user_id`.
  - `cohort_users = COUNT(DISTINCT user_id)` trong cohort (tất cả user, kể cả chưa mua).
  - `cohort_age_month = số tháng giữa cohort_month và tháng của order`.
  - `net_revenue(order) = orders.price_usd - tổng refund của order` (refund gán về tháng age của order, không gán theo tháng phát sinh refund).
  - `cumulative_net_revenue(cohort, age) = SUM(net_revenue)` tích lũy từ age 0 đến age hiện tại.
  - **`Customer LTV = cumulative_net_revenue / cohort_users`** (net, per acquired user).
  - Biến thể supporting: gross LTV per acquired user; net/gross LTV per buyer (`cohort_buyers`).
- **Baseline:** không có một giá trị LTV toàn kỳ duy nhất vì LTV phụ thuộc độ tuổi cohort. Các tỷ lệ mô tả toàn kỳ (chỉ để đối soát, **không dùng làm LTV**): tổng gross / 394,318 users = 4.92 USD; tổng net / 394,318 users = 4.70 USD; tổng gross / 31,696 buyers = 61.16 USD; tổng net / 31,696 buyers = 58.47 USD.
- **Giới hạn:** cohort gần đây chưa chín; tháng 03/2015 dở dang; refund bị censor ở 183 đơn cuối; `user_id` là cookie/device-level; LTV là doanh thu, không phải lợi nhuận và chưa trừ chi phí marketing.

---

## 4. Supporting Metrics (Hành trình, Attribution, Product)

| Metric | Định nghĩa / công thức | Baseline / ghi chú |
|---|---|---|
| **Pageviews** | `COUNT(DISTINCT website_pageview_id)` | 1,188,124 |
| **Pageviews per Session** | `Pageviews / Total Sessions` | 2.5126; phân bố 1–7 pageviews/phiên |
| **Units Sold** | `COUNT(DISTINCT order_item_id)` | 40,025 (1 unit/dòng) |
| **Items per Order** | `Units Sold / Total Orders` | 1.2387; 24,601 đơn 1 item, 7,712 đơn 2 item |
| **Funnel Step Sessions (Q8)** | Số phiên duy nhất đạt bước `k` của phễu 7 bước | 472,871 → 261,231 → 210,214 → 94,953 → 64,484 → 52,058 → 32,313 |
| **Funnel Step Conversion** | `sessions(step k) / sessions(step 1)` | 100% → 55.24% → 44.45% → 20.08% → 13.64% → 11.01% → 6.83% |
| **Funnel Drop-off Rate** | `(sessions(k) - sessions(k+1)) / sessions(k)` | 44.76% / 19.53% / 54.83% / 32.09% / 19.27% / 37.93% |
| **Time on Page** | `next_pageview.created_at - current_pageview.created_at` theo session | 715,253 khoảng đo được; min 15s, median 151s, mean 156.9s, max 501s; final pageview không đo được |
| **Session Duration** | `MAX(created_at) - MIN(created_at)` theo session | median 136s, P75 400s, max 1,584s; phiên 1 pageview = 0s |
| **First-touch Orders/Revenue (Q12)** | Đơn/doanh thu gán cho UTM phiên đầu tiên của `user_id` | Chưa tính trong Phase 01; Phase 04 |
| **Last-touch Orders/Revenue (Q12)** | Đơn/doanh thu gán cho UTM của phiên tạo đơn | Chưa tính trong Phase 01; Phase 04 |
| **Rolling 28-day Revenue (Q14)** | Tổng gross revenue của ngày hiện tại + 27 ngày trước trên calendar spine | Chưa tính trong Phase 01; Phase 04 |
| **Product Net Revenue (Q15)** | `SUM(order_items.price_usd) - SUM(refund_amount_usd)` theo sản phẩm | Baseline: product 1 1,149,220.11; product 2 339,963.33; product 3 215,417.16; product 4 148,570.46 USD (tổng 1,853,171.06) |
| **Product Item Refund Rate (Q7/Q15)** | `refunded_items / units_sold` theo sản phẩm | Baseline: product 1 5.11%; product 2 2.23%; product 3 6.04%; product 4 1.28% |

**Product net revenue baseline reconciliation (từ Phase 01, dùng để kiểm tra Q15):**

| Product | Units sold | Gross revenue | Refunds | Net revenue | Item refund rate |
|---:|---:|---:|---:|---:|---:|
| 1 | 24,226 | 1,211,057.74 | 61,837.63 | 1,149,220.11 | 5.11% |
| 2 | 5,796 | 347,702.04 | 7,738.71 | 339,963.33 | 2.23% |
| 3 | 4,985 | 229,260.15 | 13,842.99 | 215,417.16 | 6.04% |
| 4 | 5,018 | 150,489.82 | 1,919.36 | 148,570.46 | 1.28% |
| **Total** | **40,025** | **1,938,509.75** | **85,338.69** | **1,853,171.06** | **4.32%** |

---

## 5. Reconciliation Targets for SQL, EDA and Power BI

Mọi công cụ phải cho cùng kết quả trên toàn bộ snapshot (sai số làm tròn tối đa 0.01 USD hoặc 0.0001 cho tỷ lệ):

| Check | Target |
|---|---:|
| Sessions | 472,871 |
| Orders | 32,313 |
| Order items / units | 40,025 |
| Refunds | 1,731 |
| Gross revenue | 1,938,509.75 USD |
| Total COGS | 722,370.25 USD |
| Total refund amount | 85,338.69 USD |
| Net revenue | 1,853,171.06 USD |
| Conversion rate | 0.068334 |
| AOV | 59.99 USD |
| Refund Rate (revenue-weighted) | 0.044023 |
| Item Refund Rate | 0.043248 |
| Order Refund Rate | 0.053322 |
| Returning customers (2+ orders) | 591 |
| Returning buyer orders | 1,208 |
| Returning buyer gross revenue | 74,356.44 USD |
| Product net revenue sum | 1,853,171.06 USD |
| Funnel step 1 / step 7 | 472,871 / 32,313 |
| Calendar days in rolling series | 1,096 |
| Distinct users | 394,318 |

**Filter-context rule:** nếu dashboard lọc theo ngày, tất cả KPI phải dùng cùng cửa sổ thời gian. Với đơn hàng, lọc theo ngày đơn (`orders.created_at`); với phiên, theo ngày phiên; với refund, theo ngày refund hoặc ngày đơn tùy phân tích — phải ghi rõ. Khi lọc refund theo ngày refund, Net Revenue của một kỳ có thể không khớp Gross Revenue trừ refund của cùng kỳ đơn hàng; Phase 05 cần chốt cách filter trong mô hình Power BI và ghi chú trên dashboard.

---

## 6. Power BI Measure Contract (Phase 05)

Tên measure dưới đây là hợp đồng với Phase 05; DAX chi tiết sẽ nằm trong `powerbi/dax_measures.md`.

| Measure | Grain / logic chuẩn | Giá trị baseline toàn kỳ | Trang sử dụng |
|---|---|---:|---|
| `Total Sessions` | `DISTINCTCOUNT(website_session_id)` | 472,871 | Tất cả |
| `Total Orders` | `DISTINCTCOUNT(order_id)` | 32,313 | Tất cả |
| `Conversion Rate` | `DIVIDE([Total Orders], [Total Sessions])` | 6.83% | Executive, Marketing |
| `Gross Revenue` | `SUM(orders.price_usd)` | 1,938,509.75 USD | Executive, Revenue |
| `Total COGS` | `SUM(orders.cogs_usd)` | 722,370.25 USD | Revenue |
| `Total Refund Amount` | `SUM(refunds.refund_amount_usd)` (pre-aggregated/related đúng grain) | 85,338.69 USD | Executive, Revenue |
| `Net Revenue` | `[Gross Revenue] - [Total Refund Amount]` | 1,853,171.06 USD | Executive, Revenue |
| `Refund Rate` | `DIVIDE([Total Refund Amount], [Gross Revenue])` — revenue-weighted portfolio default | 4.40% | Executive, Revenue |
| `Item Refund Rate` | `DIVIDE([Refunded Items], [Units Sold])` | 4.32% | Revenue / Product |
| `Order Refund Rate` | `DIVIDE([Refunded Orders], [Total Orders])` | 5.33% | Tooltip/supporting |
| `Average Order Value` | `DIVIDE([Gross Revenue], [Total Orders])` | 59.99 USD | Executive, Marketing |
| `Returning Customers` | Distinct `user_id` with `>= 2` orders in context | 591 | Marketing |
| `Customer LTV` | Cumulative net revenue / cohort users by cohort age; cần cohort/age context | Không có một số toàn kỳ; xem §3.12 | Executive, Marketing/DS |
| `Returning Sessions` | `COUNT` sessions where `is_repeat_session = 1` | 78,553 | Marketing (tooltip) |
| `Returning Buyer Revenue` | Gross revenue from users with `>= 2` orders | 74,356.44 USD | Marketing |
| `Funnel Sessions` | Distinct sessions reaching each funnel step | Xem §4 | Customer Journey |
| `Funnel Drop-off Rate` | `(step k - step k+1) / step k` | Xem §4 | Customer Journey |
| `Avg Time on Page (sec)` | Average seconds between consecutive pageviews (exclude final pageview) | 156.9s overall; theo trang ở Phase 04 | Customer Journey |
| `Rolling 28d Revenue` | 28-day rolling sum of gross revenue on calendar spine | Phase 04 | Executive, Revenue |

**DAX cautions (for Phase 05):**

- `Total Sessions` and `Total Orders` must be evaluated on their own fact tables; avoid `COUNTROWS` on a joined flattened table.
- Do not compute `Gross Revenue` from a table joined to order items or refunds; use the order-grain fact or pre-aggregated view.
- `Total Refund Amount` must be filterable consistently with orders; if the Power BI model relates refunds at order-item grain, use pre-aggregated SQL views or carefully defined relationships to avoid double counting.
- `Returning Customers` must count `user_id` values with ≥2 distinct orders in the current filter context; do not use `COUNTROWS` of repeat sessions.
- `Refund Rate` is revenue-weighted; label `Item Refund Rate` separately on the product page.
- `Customer LTV` must display cohort age; a single all-period card would be misleading. Use cohort curves or a selected cohort-age matrix.
- Every card/visual tooltip should state the denominator (e.g., "Orders / all sessions; includes unattributed").

---

## 7. Dashboard Page Mapping (Phase 05)

| Page | KPI chính | Supporting visuals | Slicers / filters |
|---|---|---|---|
| **1. Executive Overview** | Total Sessions, Total Orders, Conversion Rate, Gross Revenue, Net Revenue, Refund Rate | Revenue trend, Orders trend, AOV, Gross Margin, COGS | Date range, device, source label |
| **2. Marketing Performance** | Sessions by UTM source, Conversion Rate by source, Revenue by campaign, First-touch vs Last-touch, Returning Customer contribution, Device distribution | Returning buyer revenue share, unattributed share, source × device matrix | Date, source/campaign, device |
| **3. Customer Journey** | Pageviews by URL, Funnel sessions, Funnel drop-off, Time on Page, Session behavior | Step conversion, billing variant split, device-based behavior | Date, device, entry page/lander |
| **4. Revenue & Product Performance** | Gross Revenue by product, Net Revenue by product, Refund Rate by product (Item Refund Rate + Revenue Refund Rate), COGS | Product ranking by net revenue, revenue trend, refund amount, units sold | Date, product, primary/secondary item flag |

Chi tiết thiết kế, DAX và hướng dẫn triển khai sẽ được tạo ở Phase 05; Phase 01 chỉ khóa định nghĩa và hợp đồng measure.

---

## 8. Version and Review Notes

- **Phiên bản:** Phase 01 baseline (definitions frozen for review).
- **Điểm cần stakeholder xác nhận:** D1 nhãn `(unattributed)`; D2 refund-rate variants; D3 returning customer = repeat buyer (≥2 orders); D4 cửa sổ mature 16 ngày; D5 LTV net per acquired user; D6 conversion denominator = tất cả phiên.
- **Nguyên tắc cập nhật:** nếu định nghĩa thay đổi sau review, cập nhật đồng thời `docs/kpi_definitions.md`, `docs/business_questions.md`, `reports/data_quality_report.md`, SQL comments, DAX measures và README; ghi rõ lý do và ngày thay đổi.
