# Project Scope — E-commerce Web Analytics

**Tên dự án:** E-commerce Web Analytics: Marketing Performance, Customer Journey & Revenue Analysis  
**Doanh nghiệp:** Xóm Ecom Tracker — E-commerce Website Analytics  
**Vai trò thực hiện:** Web Analytics Analyst (Data Analyst Intern portfolio project)  
**Trạng thái hiện tại:** **Hoàn thành toàn bộ Phase 01–06** (riêng Phase 05 bàn giao SQL views, DAX, data model, wireframe và hướng dẫn triển khai; **không có file `.pbix`** vì môi trường không cài Power BI Desktop).

---

## 1. Tóm tắt dự án

Dự án xây dựng một quy trình phân tích web thương mại điện tử **end-to-end, có thể tái lập**, kết nối dữ liệu hành trình khách hàng từ phiên truy cập đến trang xem, đơn hàng, dòng sản phẩm và hoàn tiền. Mục tiêu không chỉ là tạo biểu đồ mà là trả lời câu hỏi kinh doanh của bốn nhóm stakeholder (CMO, Product Manager, Finance, Data Science) bằng dữ liệu thực tế, SQL có kiểm chứng và dashboard có thể ra quyết định.

Dữ liệu gồm **6 bảng nguồn**, **1.735.068 bản ghi**, **36 cột**, bao phủ **19/03/2012 – 19/03/2015** (hoàn tiền đến **01/04/2015**). Dự án được chia thành 6 phase; Phase 01 chỉ tập trung vào hiểu nghiệp vụ, kiểm tra schema, chất lượng dữ liệu, khóa và quan hệ, đồng thời chốt các định nghĩa phân tích trước khi làm sạch và mô hình hóa.

---

## 2. Bối cảnh và vấn đề kinh doanh

Cửa hàng thương mại điện tử ghi nhận lượt truy cập qua nhiều nguồn/campaign, nhiều thiết bị, sau đó một phần phiên chuyển thành đơn hàng gồm một hoặc nhiều sản phẩm; một phần dòng sản phẩm bị hoàn tiền. Ban lãnh đạo cần biết:

- Nguồn traffic và chiến dịch nào tạo ra **phiên chất lượng và doanh thu**, không chỉ lượng truy cập?
- Khách hàng **rời phễu ở bước nào** và hành vi theo thiết bị ra sao?
- Doanh thu, COGS, hoàn tiền và **net revenue** thực tế thế nào; sản phẩm nào có rủi ro hoàn tiền cao?
- Khách hàng quay lại đóng góp bao nhiêu, **LTV theo cohort** thay đổi thế nào, và attribution first-touch/last-touch khác nhau ra sao?

**Vấn đề cốt lõi:** dữ liệu có cấu trúc tốt nhưng tồn tại các bẫy phân tích có thể làm sai kết luận nếu xử lý ngây thơ — thiếu UTM tập trung ở phiên quay lại, quan sát hoàn tiền bị cắt ở cuối kỳ, `user_id` không phải định danh khách hàng thật, phễu tuyến tính đơn giản hóa hành trình, và không có chi phí marketing. Vì vậy Phase 01 ưu tiên **định nghĩa đúng, grain đúng và giới hạn đúng** trước khi tính KPI.

---

## 3. Mục tiêu dự án

1. **Hiểu dữ liệu thực tế:** xác nhận schema, grain, khóa chính/khóa ngoại, quan hệ, phạm vi thời gian và chất lượng của cả 6 bảng.
2. **Chuẩn hóa và làm sạch có kiểm chứng:** tạo bộ dữ liệu processed nhất quán, giữ nguyên dữ liệu gốc, không tự ý xóa hoặc gán lại dữ liệu thiếu.
3. **Trả lời 15 câu hỏi kinh doanh** ở 3 mức Basic, Intermediate, Advanced bằng PostgreSQL/SQL, có kiểm tra fanout, denominator và logic cửa sổ.
4. **Xây dựng dashboard Power BI 4 trang** phục vụ CMO, Product Manager, Finance và Data Science, với mô hình dữ liệu rõ ràng và DAX measure đúng grain.
5. **Chuyển kết quả thành insight và khuyến nghị** có bằng chứng, nêu rõ giới hạn, phục vụ portfolio công khai trên GitHub.

---

## 4. Stakeholders và nhu cầu phân tích

| Stakeholder | Câu hỏi chính | Quyết định hỗ trợ | Đầu ra chính |
|---|---|---|---|
| **CMO** | Nguồn/campaign nào tạo traffic có giá trị? First-touch và last-touch khác nhau thế nào? Khách hàng quay lại đóng góp bao nhiêu? Thiết bị nào hiệu quả hơn? | Phân bổ ngân sách/ưu tiên kênh, đánh giá chất lượng traffic, nhận diện khoảng trống attribution | Q2, Q3, Q6, Q9, Q10, Q12; trang **Marketing Performance** |
| **Product Manager** | Khách hàng đi qua các trang nào? Rời phễu ở đâu? Thời gian ở lại trang bao lâu? Hành vi khác nhau theo thiết bị ra sao? | Ưu tiên cải thiện bước rơi lớn nhất, tối ưu landing/product/cart/billing | Q4, Q8, Q11; trang **Customer Journey** |
| **Finance** | Gross revenue, COGS, refunds, net revenue là bao nhiêu? Sản phẩm nào hoàn tiền cao? Sản phẩm nào tạo net revenue lớn nhất? | Đánh giá chất lượng doanh thu, quản trị hoàn tiền, ưu tiên danh mục sản phẩm | Q5, Q7, Q15; trang **Revenue & Product Performance** |
| **Data Science** | Định danh khách hàng thế nào? Cohort/LTV ra sao? Attribution và hành vi mua lặp lại thế nào? | Chuẩn bị dataset cấp khách hàng, định nghĩa feature/cohort/attribution cho phân tích nâng cao | Q10, Q12, Q13; nền tảng dữ liệu cho modeling sau này |

Ngoài ra, **Executive Overview** (trang 1) tổng hợp KPI điều hành cho ban lãnh đạo: sessions, orders, conversion rate, gross/net revenue, refund rate, xu hướng doanh thu và đơn hàng.

---

## 5. Phạm vi

### 5.1 Trong phạm vi

- Sáu bảng nguồn: `website_sessions`, `website_pageviews`, `orders`, `order_items`, `products`, `order_item_refunds`.
- Data profiling, data quality, data dictionary, ERD và tài liệu định nghĩa KPI.
- Làm sạch, chuẩn hóa kiểu dữ liệu, kiểm tra ràng buộc và xuất dữ liệu processed (Parquet) bằng Python.
- EDA bằng Python (Pandas, NumPy, Matplotlib, Seaborn) với chart có tiêu đề, nhãn trục, đơn vị và diễn giải.
- PostgreSQL: schema `raw`, `staging`, `analytics`; mô hình phân tích; 15 câu hỏi SQL; view phục vụ Power BI.
- Power BI: mô hình dữ liệu, Date table, DAX measures, thiết kế 4 trang dashboard, tài liệu triển khai. Nếu môi trường không tạo được `.pbix`, bàn giao SQL view + DAX + hướng dẫn/wireframe và **không tạo file `.pbix` giả**.
- Báo cáo cuối cùng, README portfolio, hướng dẫn tái lập.

### 5.2 Ngoài phạm vi

- Dữ liệu chi phí quảng cáo, impressions, clicks, ngân sách, ROAS, CAC, ROI (không có trong nguồn).
- Hồ sơ khách hàng (tuổi, giới tính, địa lý, tài khoản), PII, dữ liệu xuyên thiết bị.
- Thử nghiệm A/B, causal inference, predictive modeling, recommendation system.
- Phân tích lợi nhuận sau chi phí vận hành/thuế/phí; dữ liệu chỉ có COGS và refund.
- Hệ thống real-time/streaming; dữ liệu là snapshot lịch sử.
- Tự động hóa Power BI refresh/service deployment ngoài phạm vi đồ án.

---

## 6. Dữ liệu và phạm vi quan sát

| Bảng | Grain | Số dòng | Khóa chính | Quan hệ chính |
|---|---|---:|---|---|
| `website_sessions` | 1 dòng / phiên | 472,871 | `website_session_id` | 1 phiên → 1–7 pageviews; 0–1 order; `user_id` là khóa khách hàng logic |
| `website_pageviews` | 1 dòng / lượt xem trang | 1,188,124 | `website_pageview_id` | Thuộc 1 phiên; tạo thành phễu tuyến tính 7 bước |
| `orders` | 1 dòng / đơn hàng | 32,313 | `order_id` | Thuộc 1 phiên (unique); có 1–2 order items; 1 primary product |
| `order_items` | 1 dòng / dòng sản phẩm (1 đơn vị) | 40,025 | `order_item_id` | Thuộc 1 order; 1 product; có 0–1 refund trong snapshot |
| `products` | 1 dòng / sản phẩm | 4 | `product_id` | Được tham chiếu bởi `order_items`, `orders.primary_product_id` |
| `order_item_refunds` | 1 dòng / sự kiện hoàn tiền | 1,731 | `order_item_refund_id` | Thuộc 1 order item; `order_id` dư thừa nhưng nhất quán |

**Phạm vi thời gian:** sessions/pageviews từ 19/03/2012 08:04:16 đến 19/03/2015 07:59; orders/order_items từ 19/03/2012 10:42:46 đến 19/03/2015 05:38:31; refunds đến 01/04/2015 18:11:08. Có 1.096 ngày lịch, 37 tháng; ngày 19/03/2015 và tháng 03/2015 là dữ liệu dở dang.

**Nguyên tắc grain:** không join trực tiếp `orders` với `order_items`/`order_item_refunds` rồi cộng `orders.price_usd` vì sẽ nhân bản doanh thu. Doanh thu cấp đơn lấy từ `orders`; doanh thu cấp sản phẩm lấy từ `order_items`; hoàn tiền phải tổng hợp theo `order_item_id` trước khi join. `user_id` là khóa logic, không phải bảng người dùng.

Chi tiết schema, giá trị quan sát và mapping nằm trong `reports/data_dictionary.md`; ERD ở `reports/erd.png`.

---

## 7. Nguyên tắc phân tích và phân công công cụ

| Công cụ | Trách nhiệm chính | Không dùng để |
|---|---|---|
| **Python (Pandas, NumPy, Matplotlib, Seaborn, Jupyter)** | Đọc dữ liệu, profiling, làm sạch, kiểm tra chất lượng, chuẩn hóa kiểu, xuất Parquet, EDA và biểu đồ khám phá | Thay thế SQL cho câu hỏi kinh doanh cuối cùng; che giấu xử lý dữ liệu không ghi lại |
| **PostgreSQL / SQL** | Tạo schema, nạp dữ liệu, ràng buộc/index, view phân tích, trả lời 15 câu hỏi kinh doanh, kiểm tra fanout/denominator | Lặp lại các bước làm sạch cơ bản của Python |
| **Power BI** | Mô hình quan hệ, Date table, DAX measures, dashboard tương tác 4 trang, slicer/drill-through | Tạo số liệu không khớp với SQL/view; che giấu định nghĩa KPI |

**Nguyên tắc bất biến:**

1. **Không bịa số liệu.** Mọi KPI, insight và khuyến nghị phải truy xuất được từ dữ liệu và query.
2. **Không sửa dữ liệu gốc.** `data/raw/` chỉ đọc; mọi thay đổi nằm ở `data/processed/` và database.
3. **Không xóa hàng loạt vì NULL.** Thiếu UTM là dữ liệu hợp lệ nhưng chưa gán được nguồn; giữ và gắn nhãn.
4. **Không mặc định duplicate là lỗi.** Trùng timestamp khác phiên/đơn là hợp lệ; kiểm tra trên khóa.
5. **Không trộn grain.** Mỗi metric phải khai báo grain, denominator và đơn vị.
6. **Không giấu giới hạn.** Mọi kết luận về attribution, refund, cohort, LTV phải nêu rõ phạm vi và độ chín của dữ liệu.
7. **Tái lập được.** Cấu hình qua biến môi trường, không hardcode mật khẩu; script chạy lại tạo đúng kết quả.

---

## 8. Kế hoạch 6 phase và deliverables

| Phase | Mục tiêu | Deliverables chính | Trạng thái |
|---|---|---|---|
| **01 — Business & Data Understanding** | Hiểu nghiệp vụ, schema, grain, khóa, quan hệ, chất lượng dữ liệu; chốt định nghĩa/KPI ban đầu | `reports/data_dictionary.md`, `reports/data_quality_report.md`, `reports/erd.png`, `reports/phase01_profile.json`, `docs/project_scope.md`, `docs/business_questions.md`, `docs/kpi_definitions.md`, script profiling & ERD | **Hoàn thành** |
| **02 — Data Cleaning & Processing (Python)** | Làm sạch, chuẩn hóa kiểu, kiểm tra FK/logic, tạo cờ dẫn xuất, xuất Parquet, báo cáo trước/sau | `python/config.py`, `python/processing/data_loader.py`, `data_cleaning.py`, `data_validation.py`, `export_data.py`, `data/processed/*.parquet`, `reports/data_quality_comparison.md` | **Hoàn thành — 119/119 kiểm tra đạt** |
| **03 — Exploratory Data Analysis** | Khám phá traffic, hành vi, chuyển đổi, doanh thu, hoàn tiền, khách hàng; biểu đồ có diễn giải | `notebooks/01_data_understanding.ipynb`, `02_data_cleaning.ipynb`, `03_exploratory_data_analysis.ipynb`, 17 chart trong `reports/figures/`, `reports/eda_report.md` | **Hoàn thành — notebook đã execute** |
| **04 — PostgreSQL & SQL Analysis** | Tạo database/schema, nạp dữ liệu, mô hình phân tích, trả lời 15 câu hỏi, lưu kết quả | `sql/01_database_setup.sql`, `02_table_creation.sql`, `03_data_validation.sql`, `sql/modeling/`, `sql/analysis/01_basic_analysis.sql`, `02_intermediate_analysis.sql`, `03_advanced_analysis.sql`, `04_supplementary_analysis.sql`, 18 CSV output, `reports/business_analysis.md` | **Hoàn thành — PostgreSQL 18.6; 62/62 + 43/43 kiểm tra đạt** |
| **05 — Power BI Dashboard** | Mô hình dữ liệu, Date table, DAX, 4 trang dashboard, hướng dẫn triển khai | 20 SQL views `analytics.pbi_*`, `powerbi/data_model.md`, `dax_measures.md`, `dashboard_design.md`, `powerbi_implementation_guide.md`, `theme.json`, 4 wireframe trong `powerbi/screenshots/` | **Hoàn thành phần triển khai được; không có `.pbix` do thiếu Power BI Desktop** |
| **06 — Business Insights & Final Documentation** | Chuyển kết quả thành insight/khuyến nghị, hoàn thiện báo cáo và README portfolio | `reports/final_report.pdf`, `README.md`, `docs/methodology.md`, `requirements.txt`, `.gitignore`, `.env.example` | **Hoàn thành** |

**Gate nguyên tắc:** không tuyên bố hoàn thành phase nếu code chưa chạy và output chưa được kiểm chứng. Người dùng đã yêu cầu tiếp tục hoàn thành Phase 02–06; các quyết định D1–D6 được áp dụng theo đề xuất và ghi rõ trong tài liệu.

---

## 9. Giả định và giới hạn phân tích

| Giả định / giới hạn | Diễn giải | Ảnh hưởng |
|---|---|---|
| `user_id` là định danh khách hàng logic | Không có bảng users; `user_id` có thể là cookie/thiết bị, không xác minh được một người thật hay xuyên thiết bị | Cohort, LTV, returning customer và attribution mang tính xấp xỉ theo `user_id` |
| Thiếu UTM = `(unattributed)` | Không tự động gán "direct" hoặc nguồn trả phí; giữ cờ `referer_missing` | 17,62% phiên không gán được nguồn; 66,62% phiên quay lại thiếu UTM |
| Thời gian là naive timestamp | Không có timezone trong nguồn | Biên ngày/tháng/cohort phụ thuộc quy ước của hệ thống nguồn |
| Tiền tệ USD | Các cột `*_usd`; không có tỷ giá, thuế, phí vận chuyển, giảm giá | KPI doanh thu là gross trước refund, không phải lợi nhuận ròng |
| Refund trong snapshot là hoàn tiền toàn phần | Mọi refund = đúng giá trị dòng sản phẩm; chưa có hoàn tiền một phần | Refund rate cấp sản phẩm theo số lượng và theo doanh thu trùng nhau trong snapshot này, nhưng khác nhau ở cấp tổng thể |
| Cửa sổ quan sát refund hữu hạn | Refund lag quan sát 2–16 ngày; 183 đơn sau cutoff 16/03/2015 18:11:08 chưa đủ 16 ngày theo dõi | Refund rate/LTV gần cuối kỳ có thể bị thấp hơn thực tế |
| Phễu tuyến tính 7 bước | Không có vòng lặp, quay lại trang, exit event; sản phẩm 4 bán add-on trước khi có trang riêng | Phân tích phễu chỉ mô tả trình tự đã ghi nhận, không suy diễn hành vi ngoài phễu |
| Không có chi phí marketing | Không có ad spend, impressions, clicks, budget | Không tính ROAS/CAC/ROI; "giá trị traffic" = chuyển đổi/doanh thu |
| Phân bố sessions/user không trơn | 13.399 user có 4 phiên, nhiều hơn ~27,6 lần số user có 3 phiên (485) | Hành vi quay lại có thể phản ánh cấu trúc dữ liệu; không suy rộng thành quy luật tự nhiên |
| COGS không hoàn tác khi refund | Không có trường hoàn nhập COGS | Net revenue = gross − refund, không phải net profit |
| Tháng 03/2015 và ngày 19/03/2015 dở dang | Dữ liệu dừng giữa ngày 19/03/2015 | Không so sánh trực tiếp với tháng/ngày đầy đủ; cohort gần đây chưa chín |
| 4 ngày không có đơn | 28/04/2012, 05–07/05/2012 không có order dù có session | Chuỗi ngày phải có calendar spine, zero-fill khi tính rolling |

Chi tiết bằng chứng ở `reports/data_quality_report.md`.

---

## 10. Tiêu chí hoàn thành và chất lượng

- **Tính đúng:** mọi KPI tổng thể khớp với baseline đối soát (gross revenue 1.938.509,75 USD; COGS 722.370,25 USD; refunds 85.338,69 USD; net revenue 1.853.171,06 USD; 472.871 sessions; 32.313 orders; 40.025 items; 1.731 refunds).
- **Tính nhất quán:** SQL, Python EDA và Power BI dùng cùng định nghĩa KPI, cùng grain, cùng xử lý `(unattributed)` và cửa sổ thời gian.
- **Không fanout:** doanh thu cấp đơn không bị nhân bản khi join order_items/refunds; mỗi metric có grain và denominator ghi rõ.
- **Truy vết:** mỗi con số trong báo cáo có query/script tạo ra; mỗi chart có title, nhãn trục, đơn vị và diễn giải.
- **Tái lập:** người khác clone repo, làm theo README, cấu hình `.env` (không commit), chạy pipeline và thu được kết quả tương đương.
- **Không bịa:** không có `.pbix` giả, không có kết quả query giả, không có insight không dựa trên dữ liệu.
- **Trình bày:** code/SQL/tài liệu kỹ thuật bằng tiếng Anh; giải thích kinh doanh và diễn giải phân tích bằng tiếng Việt.

---

## 11. Quyết định đã áp dụng (D1–D6)

| Mã | Quyết định | Đề xuất |
|---|---|---|
| **D1** | Nhãn cho phiên thiếu UTM | Dùng `(unattributed)` như một nhóm nguồn độc lập; giữ cờ `referer_missing`; không xóa, không tự gán nguồn trả phí |
| **D2** | Denominator chính cho refund rate theo sản phẩm | Chính: số item hoàn tiền / số item bán; phụ: refund amount / gross revenue; order any-refund riêng |
| **D3** | Định nghĩa "returning customer" | Returning buyer = `user_id` có ≥2 đơn hoàn tất; acquisition campaign = UTM của phiên đầu tiên; báo cáo riêng hành vi `is_repeat_session` |
| **D4** | Xử lý dữ liệu dở dang/censored | Gắn cờ ngày/tháng dở dang; báo cáo refund/LTV cả toàn kỳ và cửa sổ đã chín (cutoff 16/03/2015 18:11:08) |
| **D5** | Định nghĩa LTV | Chính: cumulative net revenue / acquired user theo cohort age; báo cáo thêm gross và per-buyer |
| **D6** | Denominator conversion tổng thể | Tất cả phiên (472.871), gồm cả `(unattributed)`; conversion theo nguồn có dòng `(unattributed)` riêng |

Các đề xuất trên đã được áp dụng thống nhất trong Phase 02–06 và ghi rõ trong `docs/kpi_definitions.md`, `docs/business_questions.md`, `reports/business_analysis.md`, SQL comments và DAX measures.

---

## 12. Rủi ro và biện pháp giảm thiểu

| Rủi ro | Mức độ | Biện pháp |
|---|---|---|
| Kết luận marketing sai do thiếu UTM | Cao | Tách `(unattributed)`, không drop; so sánh có/không có nhóm này; nêu giới hạn trong mọi báo cáo |
| Tính trùng doanh thu do join 1-n | Cao | Quy tắc grain; CTE pre-aggregate; kiểm tra tổng đối soát ở từng bước |
| Refund/LTV gần cuối kỳ bị thấp | Cao | Cờ maturity, cutoff 16 ngày, báo cáo sensitivity |
| Hiểu nhầm `user_id` là khách hàng thật | Trung bình | Ghi rõ giả định cookie/device-level trong KPI, cohort, attribution |
| Không có ad spend nhưng CMO muốn ROI | Trung bình | Định vị rõ phạm vi: conversion/revenue value, không phải ROAS/CAC |
| Dashboard không tái lập được do thiếu PBIX | Trung bình | Chuẩn bị SQL view, DAX, hướng dẫn từng bước, wireframe; chỉ nhận là PBIX khi thực sự tạo được |
| Sai lệch số giữa Python, SQL, Power BI | Trung bình | Dùng baseline đối soát; automated reconciliation; ghi rõ filter/denominator |
| Lộ thông tin cấu hình database | Thấp | Dùng `.env`, `.env.example`, `.gitignore`; không hardcode mật khẩu |

---

## 13. Trạng thái dự án sau Phase 06

**Đã hoàn thành và kiểm chứng:**

- **Phase 01:** khảo sát 6 file CSV, xác nhận grain/khóa/quan hệ/cardinality; Data Dictionary, Data Quality Report, ERD, Project Scope, Business Questions, KPI Definitions; raw files không thay đổi (SHA-256 khớp).
- **Phase 02:** pipeline làm sạch tạo 6 Parquet trong `data/processed/`; 119/119 kiểm tra đạt; 0 bản ghi bị loại; báo cáo so sánh trước/sau `reports/data_quality_comparison.md`.
- **Phase 03:** 3 notebook đã execute với output; 17 biểu đồ trong `reports/figures/`; `reports/eda_report.md` và `reports/eda_metrics.json`.
- **Phase 04:** PostgreSQL 18.6 thực thi đầy đủ `raw` → `staging` → `analytics`; 62/62 kiểm tra database, 43/43 kiểm tra analytics model; 18 result sets SQL (Q1–Q15 + Q11b + 2 truy vấn chẩn đoán bổ sung) lưu trong `sql/analysis/outputs/`; `reports/business_analysis.md`.
- **Phase 05:** 20 views `analytics.pbi_*`; `powerbi/data_model.md`, `dax_measures.md`, `dashboard_design.md`, `powerbi_implementation_guide.md`, `theme.json`; 4 wireframe dùng dữ liệu thật trong `powerbi/screenshots/` (ghi rõ là wireframe, không phải ảnh Power BI).
- **Phase 06:** `reports/final_report.pdf`, `README.md`, `docs/methodology.md`, `requirements.txt`, `.gitignore`, `.env.example`, `data/README.md`.

**Không có trong bàn giao:** file `powerbi/ecommerce_web_analytics.pbix` và ảnh chụp Power BI thật — do môi trường không cài Power BI Desktop; không tạo file giả. Hướng dẫn dựng PBIX nằm trong `powerbi/powerbi_implementation_guide.md`.
