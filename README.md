# Rủi ro, lợi suất, thanh khoản và chiến lược đầu tư trên TTCK Việt Nam (2015–2026) với PySpark

Đề tài cuối kỳ học phần **Phân tích dữ liệu lớn trong đầu tư và kinh doanh** (UEH), Nhóm ___
Đào Duy Bảo, 33241026123 (nhóm trưởng) · Mạnh Hồ Kiên, 33241026046

Pipeline: dữ liệu từ API công khai → PySpark (raw, bronze, silver, gold) → Spark SQL, MLlib → Power BI, Tableau, Streamlit.

| Chỉ tiêu | Giá trị (từ `data/gold/quality_report.json`) |
|---|---|
| Bản ghi giá ngày | 1.739.930 (bronze) → 1.739.243 (silver) |
| Số mã | 711 (412 HOSE, 299 HNX) và 4 chỉ số VNINDEX, VN30, HNX, HNX30 |
| Giai đoạn | 05/01/2015 đến 27/11/2026, 2.971 phiên |
| Nguồn | DNSE Entrade (OHLCV điều chỉnh), Vietcap (niêm yết, ICB, VN30), VNDirect (đối chiếu chéo), chuẩn ICB |

## Nội dung gói nộp
```
Nhom___DeTaiCK_DaoDuyBao_33241026123/
├── report/      BaoCao_DeTaiCK.pdf, BaoCao_DeTaiCK.docx (font Montserrat, mục lục, danh mục hình/bảng, APA)
├── slides/      ThuyetTrinh_DeTaiCK.pptx (20 slide, có ghi chú), KichBan_ThuyetTrinh_10phut.md
├── src/         00_fetch_data → 01_ingest_clean → 02_features → 03_analytics → 04_ml → 05_export_bi
│                06_figures, 07_architecture_diagram, 08_model_diagram, common.py
├── notebooks/   01_EDA_PySpark.ipynb (bản .html đã chạy sẵn kết quả)
├── app/         Ứng dụng Streamlit 8 trang: streamlit_app.py, utils.py, views/
├── bi/powerbi/  VN_Stock_Dashboard.pbix (3 trang), measures.dax, load_data.pq, VNStock_theme.json,
│                build_pbip.py, model_diagram.png, HUONG_DAN_POWER_BI.md
├── bi/tableau/  VN_Stock_Dashboard.twbx (3 dashboard, đóng gói kèm dữ liệu), build_twb.py
├── data/
│   ├── gold/    csv/ (bảng KPI, backtest, ML) và quality_report.json
│   ├── bi/      star schema 13 CSV cho Power BI, Tableau
│   └── sample/  mẫu VN30 2024–2026 và vài JSON gốc để chạy thử
├── docs/        figures/ (hình trong báo cáo), screenshots/ (Streamlit, Power BI)
├── config/      config.py, icb_supersector.csv
├── run_pipeline.sh
└── requirements.txt
```
Dữ liệu raw, bronze, silver (khoảng 420 MB) không kèm trong gói; chạy `run_pipeline.sh` để tải và xử lý lại từ đầu.

## Cài đặt
Python 3.10 trở lên, **Java 17 hoặc 21** (đặt `JAVA_HOME`), RAM từ 4 GB.
```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```
Trên Windows, Spark cần `winutils.exe` và `hadoop.dll` (biến `HADOOP_HOME`) để ghi Parquet, hoặc chạy trong WSL2.

## Chạy pipeline
```bash
bash run_pipeline.sh                 # tải dữ liệu mới từ API (khoảng 4 phút) và xử lý (khoảng 3 phút)
SKIP_FETCH=1 bash run_pipeline.sh    # dùng data/raw đã có
WITH_DOCS=1 bash run_pipeline.sh     # vẽ lại hình và đóng gói lại workbook Tableau
```
Mỗi bước chạy riêng được, ví dụ `python src/03_analytics.py`. Đổi thư mục dữ liệu bằng biến `VNSTOCK_DATA_DIR`.

**Hướng dẫn tải dữ liệu:** các endpoint được ghi trong `data/sample/raw/_download_meta.json`, ví dụ
`https://services.entrade.com.vn/chart-api/v2/ohlcs/stock?symbol=FPT&resolution=1D&from=<unix>&to=<unix>` và
`https://trading.vietcap.com.vn/api/price/symbols/getAll`. `src/00_fetch_data.py` tải toàn bộ tự động.

## Ứng dụng Streamlit
```bash
streamlit run app/streamlit_app.py
```
Tám trang: Tổng quan, Thị trường và thanh khoản, Hiệu quả ngành, Tra cứu cổ phiếu, Tương quan và khủng hoảng, Backtest, ML và chế độ thị trường, Pipeline và chất lượng dữ liệu.
Ứng dụng chỉ cần `data/gold` và `data/bi`; khi không có `data/silver`, trang Tra cứu cổ phiếu tự dùng dữ liệu tháng.
Triển khai Streamlit Community Cloud: đẩy thư mục lên GitHub, chọn `app/streamlit_app.py` làm entry point, Python 3.11 trở lên.

## Power BI
Mở `bi/powerbi/VN_Stock_Dashboard.pbix`. Khi dự án nằm ở thư mục khác `C:\Users\Admin\Downloads\Bao_Kien\...`, vào **Transform data › Edit parameters**, sửa `DataFolder` thành đường dẫn tới `data\bi\` rồi bấm **Refresh**. Chi tiết trong `bi/powerbi/HUONG_DAN_POWER_BI.md`.

## Tableau
Mở `bi/tableau/VN_Stock_Dashboard.twbx` bằng Tableau Desktop hoặc Tableau Public (2018.1 trở lên). Ba dashboard: Thị trường, Ngành và luân chuyển, Chiến lược.

## Giới hạn
Thiên lệch sống sót (API không trả lịch sử mã đã huỷ niêm yết); giá trị giao dịch tính bằng giá điều chỉnh nhân khối lượng nên thấp hơn thực tế ở các năm xa. Kết quả phục vụ mục đích học thuật, không phải khuyến nghị đầu tư.

## Tuyên bố GenAI
Nhóm có dùng công cụ GenAI để hỗ trợ viết mã và soạn thảo; phạm vi sử dụng và cách kiểm chứng được trình bày trong mục “Tuyên bố sử dụng công cụ GenAI” của báo cáo.
