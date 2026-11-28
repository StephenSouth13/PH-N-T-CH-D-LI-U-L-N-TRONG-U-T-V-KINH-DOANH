"""Tiện ích dùng chung: khởi tạo SparkSession, ghi Parquet/CSV, log chất lượng dữ liệu."""
import sys, json, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config.config import SPARK_CONF, GOLD_DIR  # noqa: E402
from pyspark.sql import SparkSession, DataFrame  # noqa: E402

def get_spark(app: str) -> SparkSession:
    b = SparkSession.builder.appName(app).master("local[*]")
    for k, v in SPARK_CONF.items():
        b = b.config(k, v)
    spark = b.getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    return spark

def write_parquet(df: DataFrame, path: Path, partition_by=None, mode="overwrite"):
    w = df.write.mode(mode)
    if partition_by:
        w = w.partitionBy(partition_by)
    w.parquet(str(path))

def write_csv(df: DataFrame, path: Path):
    """Ghi 1 file CSV duy nhất (coalesce(1)) – chỉ dùng cho bảng đã tổng hợp, kích thước nhỏ."""
    tmp = Path(str(path) + "_tmp")
    df.coalesce(1).write.mode("overwrite").option("header", True).csv(str(tmp))
    part = next(tmp.glob("part-*.csv"))
    path.parent.mkdir(parents=True, exist_ok=True)
    part.replace(path)
    for f in tmp.iterdir():
        f.unlink()
    tmp.rmdir()

def save_gold(df: DataFrame, name: str, csv=True):
    """Lưu bảng gold dưới dạng Parquet (+ CSV để BI/Streamlit đọc)."""
    write_parquet(df, GOLD_DIR / "parquet" / name)
    if csv:
        write_csv(df, GOLD_DIR / "csv" / f"{name}.csv")

class QualityLog:
    """Ghi nhận các chỉ số chất lượng dữ liệu vào data/gold/quality_report.json."""
    def __init__(self, path: Path):
        self.path = path
        self.items = json.loads(path.read_text()) if path.exists() else {}
    def add(self, key, value):
        self.items[key] = value
        print(f"[QA] {key}: {value}")
    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.items, ensure_ascii=False, indent=2, default=str))

class Timer:
    def __init__(self, label): self.label = label
    def __enter__(self): self.t = time.time(); return self
    def __exit__(self, *a): print(f"[TIME] {self.label}: {time.time()-self.t:.1f}s")
