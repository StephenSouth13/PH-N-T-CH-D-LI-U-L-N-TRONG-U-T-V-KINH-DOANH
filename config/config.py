"""Cấu hình đường dẫn & tham số dùng chung cho toàn bộ pipeline.
Có thể ghi đè bằng biến môi trường: VNSTOCK_DATA_DIR, VNSTOCK_START, VNSTOCK_END.
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.getenv("VNSTOCK_DATA_DIR", ROOT / "data"))
RAW_DIR = DATA_DIR / "raw"            # landing zone: JSON gốc từ API
BRONZE_DIR = DATA_DIR / "bronze"      # Parquet sau khi đọc & chuẩn hoá schema
SILVER_DIR = DATA_DIR / "silver"      # Parquet đã làm sạch + feature
GOLD_DIR = DATA_DIR / "gold"          # bảng phân tích/KPI (Parquet + CSV)
BI_DIR = DATA_DIR / "bi"              # star-schema CSV cho Tableau / Power BI
SAMPLE_DIR = DATA_DIR / "sample"
REF_DIR = ROOT / "config"             # bảng tham chiếu tĩnh (ICB mapping)

START_DATE = os.getenv("VNSTOCK_START", "2015-01-01")
END_DATE = os.getenv("VNSTOCK_END", "2026-11-27")
EXCHANGES = ["HSX", "HNX"]            # sàn HOSE (HSX) và HNX
INDICES = ["VNINDEX", "VN30", "HNX", "HNX30"]
RISK_FREE = float(os.getenv("RISK_FREE", "0.03"))  # lãi suất phi rủi ro năm (~ TPCP 1-5 năm)
TRADING_DAYS = 250

SPARK_CONF = {
    "spark.driver.memory": os.getenv("SPARK_DRIVER_MEMORY", "2g"),
    "spark.sql.shuffle.partitions": os.getenv("SPARK_SHUFFLE_PARTITIONS", "16"),
    "spark.sql.session.timeZone": "Asia/Ho_Chi_Minh",
    "spark.sql.adaptive.enabled": "true",
}
