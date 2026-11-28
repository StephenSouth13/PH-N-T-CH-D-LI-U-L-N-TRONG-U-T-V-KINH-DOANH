"""
BƯỚC 5 – XUẤT STAR SCHEMA cho Tableau / Power BI + dataset mẫu
--------------------------------------------------------------
data/bi/:  dim_date, dim_ticker, dim_sector, fact_ticker_month, fact_sector_daily, fact_market_daily,
           fact_strategy_monthly, fact_ticker_year, kpi_ticker, kpi_sector, sector_year, sector_corr, market_regime
data/sample/: mẫu giá ngày rổ VN30 (2024-2026) + vài file JSON gốc để chấm bài chạy nhanh.
"""
import sys, shutil
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pyspark.sql import functions as F
from config.config import SILVER_DIR, GOLD_DIR, BI_DIR, SAMPLE_DIR, RAW_DIR
from src.common import get_spark, write_csv

def gold(spark, name):
    return spark.read.parquet(str(GOLD_DIR / "parquet" / name))

def main():
    spark = get_spark("05_export_bi")
    BI_DIR.mkdir(parents=True, exist_ok=True)
    px = spark.read.parquet(str(SILVER_DIR / "prices"))
    dates = px.select("date").distinct()
    dim_date = (dates.select("date", F.year("date").alias("year"), F.quarter("date").alias("quarter"),
                             F.month("date").alias("month"), F.date_format("date", "yyyy-MM").alias("ym"),
                             F.dayofweek("date").alias("weekday"))
                .orderBy("date"))
    write_csv(dim_date, BI_DIR / "dim_date.csv")
    dim_t = spark.read.parquet(str(SILVER_DIR / "dim_ticker")).join(px.select("ticker").distinct(), "ticker") \
                 .select("ticker", "short_name", "company_name", "exchange", "icb_code2", "sector_vi", "sector_en", "is_vn30")
    write_csv(dim_t, BI_DIR / "dim_ticker.csv")
    write_csv(dim_t.groupBy("sector_vi", "sector_en", "icb_code2").agg(F.count("*").alias("n_tickers")), BI_DIR / "dim_sector.csv")
    tm = spark.read.parquet(str(SILVER_DIR / "ticker_month"))
    write_csv(tm.select("ticker", "ym", F.to_date(F.concat("ym", F.lit("-01"))).alias("month_date"), "close", "m_ret",
                        "m_value_bn", "m_adtv_bn", "m_days", "vol20", "mom_12_1", "rsi14", "drawdown", "beta250"),
              BI_DIR / "fact_ticker_month.csv")
    write_csv(gold(spark, "sector_daily").select("sector_vi", "date", "ret_ew", "idx_ew", "dd_ew", "n_stocks", "value_bn"),
              BI_DIR / "fact_sector_daily.csv")
    write_csv(gold(spark, "market_daily"), BI_DIR / "fact_market_daily.csv")
    write_csv(gold(spark, "strategy_monthly").withColumn("period_date", F.to_date(F.concat("period", F.lit("-01")))),
              BI_DIR / "fact_strategy_monthly.csv")
    write_csv(gold(spark, "ticker_year"), BI_DIR / "fact_ticker_year.csv")
    write_csv(gold(spark, "ticker_kpi"), BI_DIR / "kpi_ticker.csv")
    write_csv(gold(spark, "sector_kpi"), BI_DIR / "kpi_sector.csv")
    write_csv(gold(spark, "sector_year"), BI_DIR / "sector_year.csv")
    write_csv(gold(spark, "sector_corr"), BI_DIR / "sector_corr.csv")
    write_csv(gold(spark, "market_regime").withColumn("month_date", F.to_date(F.concat("ym", F.lit("-01")))), BI_DIR / "market_regime.csv")
    # ----- dataset mẫu -----
    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    vn30 = dim_t.filter("is_vn30").select("ticker")
    write_csv(px.join(vn30, "ticker").filter("date >= '2024-01-01'")
                .select("ticker", "date", "open", "high", "low", "close", "volume", "exchange").orderBy("ticker", "date"),
              SAMPLE_DIR / "prices_vn30_2024_2026.csv")
    rs = SAMPLE_DIR / "raw"
    for sub, names in {"ohlcv_dnse": ["FPT", "HPG", "VCB", "VNM", "SSI"], "ohlcv_vnd": ["FPT", "HPG"], "index": ["VNINDEX", "VN30"], "listing": None}.items():
        (rs / sub).mkdir(parents=True, exist_ok=True)
        files = (RAW_DIR / sub).glob("*.json") if names is None else [RAW_DIR / sub / f"{n}.json" for n in names]
        for p in files:
            if p.exists(): shutil.copy(p, rs / sub / p.name)
    shutil.copy(RAW_DIR / "_download_meta.json", rs / "_download_meta.json")
    print("BI export done ->", BI_DIR)
    spark.stop()

if __name__ == "__main__":
    main()
