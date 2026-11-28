"""Vẽ sơ đồ kiến trúc pipeline (docs/figures/pipeline_architecture.png)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from config.config import ROOT

fig, ax = plt.subplots(figsize=(15, 6.6)); ax.set_xlim(0, 15); ax.set_ylim(0, 6.6); ax.axis("off")
plt.rcParams["font.family"] = "DejaVu Sans"
def box(x, y, w, h, title, body, color):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.15", fc=color, ec="#1f2d3d", lw=1.2, alpha=.95))
    ax.text(x + w / 2, y + h - .28, title, ha="center", va="top", fontsize=10.5, weight="bold", color="white")
    ax.text(x + w / 2, y + h - .75, body, ha="center", va="top", fontsize=8.2, color="white", linespacing=1.45)
def arrow(x1, y1, x2, y2):
    ax.annotate("", (x2, y2), (x1, y1), arrowprops=dict(arrowstyle="-|>", lw=1.6, color="#1f2d3d"))
ax.text(7.5, 6.4, "Kiến trúc pipeline: Data → PySpark → Analytics → Dashboard → Streamlit → Insight", ha="center", fontsize=13, weight="bold", color="#0B3D91")
box(.2, 3.2, 2.4, 2.8, "1. NGUỒN DỮ LIỆU", "DNSE Entrade API\n(OHLCV 711 mã + 4 chỉ số)\nVietcap API\n(danh mục, sàn, ICB, VN30)\nVNDirect dchart\n(đối chiếu VN30)\nICB mapping (CSV)", "#5B6C80")
box(3.0, 3.2, 2.2, 2.8, "2. RAW / LANDING", "00_fetch_data.py\nJSON gốc ~81 MB\n≈ 760 file\n_download_meta.json\n(URL + ngày tải)", "#6C5CE7")
box(5.6, 3.2, 2.5, 2.8, "3. BRONZE → SILVER", "01_ingest_clean.py\nschema · explode arrays\nnull/dup/outlier/lịch GD\njoin listing + ICB\nđối chiếu 2 nguồn\nParquet (partition year)", "#0B3D91")
box(8.5, 3.2, 2.5, 2.8, "4. FEATURES / GOLD", "02_features.py: Window\n(MA, RSI, vol, beta, DD,\nmomentum, month-end)\n03_analytics.py:\nSpark SQL, groupBy, rank,\ncorr, backtest → Parquet+CSV", "#0E9F9A")
box(11.4, 3.2, 3.4, 2.8, "5. ML (Spark MLlib)", "04_ml.py\nLogReg · RandomForest · GBT\n(train ≤2022 / test ≥2023)\nK-Means market regime\n→ ml_*, regime_* tables", "#F28C28")
box(1.2, .25, 3.2, 2.3, "6a. TABLEAU", "05_export_bi.py → star schema\ndata/bi/*.csv (đường dẫn tương đối)\nVN_Stock_Dashboard.twb\nKPI · filter · 5 visual", "#E15759")
box(5.0, .25, 3.2, 2.3, "6b. POWER BI", "cùng star schema\nDAX measures + theme JSON\nhướng dẫn dựng .pbix", "#D4A017")
box(8.8, .25, 3.0, 2.3, "7. STREAMLIT", "app/streamlit_app.py\n8 trang · filter · Plotly\nđọc gold/silver Parquet/CSV", "#D7263D")
box(12.3, .25, 2.5, 2.3, "8. INSIGHT", "Trả lời Q1–Q5\nKhuyến nghị đầu tư\nBáo cáo + slide", "#2D3436")
arrow(2.6, 4.6, 3.0, 4.6); arrow(5.2, 4.6, 5.6, 4.6); arrow(8.1, 4.6, 8.5, 4.6); arrow(11.0, 4.6, 11.4, 4.6)
arrow(9.75, 3.2, 2.8, 2.55); arrow(9.75, 3.2, 6.6, 2.55); arrow(9.75, 3.2, 10.3, 2.55); arrow(13.1, 3.2, 10.8, 2.55)
arrow(11.8, 1.4, 12.3, 1.4)
fig.savefig(ROOT / "docs" / "figures" / "pipeline_architecture.png", dpi=170, bbox_inches="tight"); print("ok")
