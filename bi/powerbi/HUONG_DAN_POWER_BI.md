# Báo cáo Power BI: VN Stock Big Data

## 0. Mở nhanh tệp có sẵn
Tệp `VN_Stock_Dashboard.pbix` (3 trang, 11 bảng, 8 quan hệ, khoảng 37 measure DAX, theme `VNStock_theme.json`) đã được dựng và lưu bằng Power BI Desktop 2.160 (11/2026), dữ liệu nạp sẵn bên trong.

1. Mở `VN_Stock_Dashboard.pbix` bằng Power BI Desktop là xem được ngay.
2. Muốn nạp lại từ CSV: **Home › Transform data › Edit parameters**, đặt `DataFolder` = đường dẫn tuyệt đối tới thư mục `data\bi\` của dự án (có dấu `\` ở cuối), rồi bấm **Refresh**.
3. `build_pbip.py` sinh lại dự án PBIP (model TMDL + report) từ mã: `python bi/powerbi/build_pbip.py "D:\duong_dan\data\bi\\"`, mở tệp `.pbip` trong Power BI Desktop, Refresh, rồi **File › Save as › Power BI file (*.pbix)**.

Các mục dưới đây mô tả cách dựng thủ công (tham khảo).

## Dựng thủ công

> Power BI Desktop chỉ chạy trên Windows. Toàn bộ dữ liệu đầu vào đã được PySpark xử lý sẵn thành **star schema** trong `data/bi/`.
> Thời gian dựng ước tính: 30–40 phút. Kết quả lưu thành `bi/powerbi/VN_Stock_Dashboard.pbix`.

## 1. Bộ file trong thư mục này
| File | Vai trò |
|---|---|
| `load_data.pq` | Hàm Power Query đọc CSV theo tham số `DataFolder` (đường dẫn cấu hình được) |
| `measures.dax` | Measure DAX gốc (thị trường, ngành, cổ phiếu, chiến lược) |
| `VNStock_theme.json` | Theme màu/phông thống nhất với Streamlit & báo cáo |
| `model_diagram.png` | Sơ đồ quan hệ (star schema) cần dựng |

## 2. Nạp dữ liệu
1. Mở Power BI Desktop → **Home › Transform data › Manage Parameters › New parameter**: `DataFolder` (Text) = đường dẫn tuyệt đối tới `...\project\data\bi\` (có dấu `\` cuối).
2. **New Source › Blank Query › Advanced Editor**, dán nội dung `load_data.pq`, đổi tên file ở dòng cuối; đặt tên query đúng bằng tên file (không đuôi). Lặp lại cho 10 bảng:
   `dim_date, dim_ticker, dim_sector, fact_market_daily, fact_sector_daily, fact_ticker_month, fact_strategy_monthly, kpi_sector, kpi_ticker, sector_year` (tuỳ chọn: `market_regime, sector_corr, fact_ticker_year`).
3. **Close & Apply**. Kiểm tra số dòng: `fact_ticker_month` ≈ 89.764 dòng, `fact_sector_daily` ≈ 55 nghìn dòng.

## 3. Mô hình dữ liệu (Model view)
| Từ (1) | Đến (*) | Ghi chú |
|---|---|---|
| `dim_ticker[ticker]` | `fact_ticker_month[ticker]` | single direction |
| `dim_ticker[ticker]` | `kpi_ticker[ticker]` | 1–1 → đặt *Both* nếu muốn lọc 2 chiều |
| `dim_sector[sector_vi]` | `dim_ticker[sector_vi]` | snowflake ngành |
| `dim_sector[sector_vi]` | `fact_sector_daily[sector_vi]`, `kpi_sector[sector_vi]`, `sector_year[sector_vi]` | |
| `dim_date[date]` | `fact_market_daily[date]`, `fact_sector_daily[date]` | đánh dấu `dim_date` là *Date table* |

Ẩn các cột khoá ở bảng fact; đặt định dạng `%` cho các cột `*_ret, cagr, ann_vol, max_drawdown, drawdown, share`.

## 4. Measures & theme
- Tạo bảng `_Measures` (Home › Enter data › OK), rồi **New measure** cho từng dòng trong `measures.dax`.
- **View › Themes › Browse for themes** → chọn `VNStock_theme.json`.

## 5. Ba trang báo cáo (mỗi trang ≥ 4 visual, có slicer, liên kết chéo – cross-filter mặc định)
### Trang 1 – Tổng quan thị trường (trả lời Q2)
- 4 **Card**: `VNIndex Last`, `VNIndex CAGR %`, `VNIndex Max Drawdown %`, `Avg Daily Value (bn VND)`.
- **Line chart**: trục X `dim_date[date]`, Y `fact_market_daily[VNINDEX]` + `vnindex_ma200`.
- **Column chart**: X `dim_date[year]`, Y `Avg Daily Value (bn VND)`.
- **Area chart** (100% stacked): X `sector_year[year]`, Y `sector_year[value_bn]`, Legend `sector_vi` (cơ cấu thanh khoản).
- **Slicer**: `dim_date[year]` (dạng between) + `dim_date[date]`.
### Trang 2 – Hiệu quả ngành (Q1, Q3)
- **Scatter**: X `Sector Vol %`, Y `Sector CAGR %`, Size `kpi_sector[avg_daily_value_bn]`, Details `sector_vi`, Color saturation `Sector Sharpe`.
- **Bar chart**: `sector_vi` theo `Sector Sharpe` (sắp xếp giảm dần).
- **Matrix heatmap**: Rows `sector_year[sector_vi]`, Columns `sector_year[year]`, Values `Sector Year Return %` → Conditional formatting › Background color (đỏ–xanh).
- **Line chart**: `fact_sector_daily[date]` × `Sector Index`, Legend `sector_vi`.
- **Slicer**: `dim_sector[sector_vi]` (dropdown, multi-select), KPI card `Best Sector (Sharpe)`.
### Trang 3 – Chiến lược & cổ phiếu (Q4)
- **Line chart**: X `fact_strategy_monthly[period_date]`, Y `Strategy Equity`, Legend `strategy`.
- **Table**: `strategy`, `Strategy CAGR %`, `Strategy Vol %`, `Strategy Sharpe`, `Strategy MaxDD %`, `Avg Turnover %`.
- **Bar chart**: Top N = 15 `kpi_ticker[ticker]` theo `sharpe` (Filter pane › Top N), lọc `liquid = true`.
- **Slicers**: `strategy`, `dim_ticker[exchange]`, `dim_sector[sector_vi]`, `dim_ticker[is_vn30]`.

## 6. Lưu & nộp
- **File › Save as** `bi/powerbi/VN_Stock_Dashboard.pbix`; (tuỳ chọn) **File › Export › Power BI template** → `.pbit` (không kèm dữ liệu, nhẹ).
- Chụp 3 trang (Windows + Shift + S) lưu `docs/screenshots/powerbi_p1.png … p3.png` (ảnh đã được chèn sẵn vào mục 5.3 của báo cáo).
