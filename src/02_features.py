"""
BƯỚC 2 – FEATURE ENGINEERING bằng Window Functions (PySpark)
-------------------------------------------------------------
Tạo các chỉ báo kỹ thuật & rủi ro cho từng mã theo ngày, join với VN-Index và ngành:
  log return, MA20/50/200, biến động 20 phiên (annualized), RSI14, ADTV20, drawdown từ đỉnh,
  momentum 1/3/6/12 tháng, beta trượt 250 phiên so với VN-Index.
Sau đó gộp theo tháng (month-end snapshot) -> bảng ticker_month dùng cho backtest & ML.
"""
import sys, math
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pyspark.sql import functions as F, Window as W
from config.config import SILVER_DIR, TRADING_DAYS
from src.common import get_spark, write_parquet, Timer

def main():
    spark = get_spark("02_features")
    px = spark.read.parquet(str(SILVER_DIR / "prices"))
    dim = spark.read.parquet(str(SILVER_DIR / "dim_ticker")).select("ticker", "sector_vi", "sector_en", "is_vn30")
    mkt = (spark.read.parquet(str(SILVER_DIR / "index")).filter("index_code = 'VNINDEX'")
           .select("date", F.col("ret").alias("mkt_ret"), F.col("close").alias("vnindex")))

    w = W.partitionBy("ticker").orderBy("date")
    def roll(n):  # khung trượt n phiên gần nhất (gồm phiên hiện tại)
        return w.rowsBetween(-(n - 1), 0)

    df = (px.join(F.broadcast(dim), "ticker", "left").join(mkt, "date", "left")
            .withColumn("log_ret", F.log1p("ret_clean"))
            .withColumn("ma20", F.avg("close").over(roll(20)))
            .withColumn("ma50", F.avg("close").over(roll(50)))
            .withColumn("ma200", F.avg("close").over(roll(200)))
            .withColumn("vol20", F.stddev("ret_clean").over(roll(20)) * math.sqrt(TRADING_DAYS))
            .withColumn("adtv20", F.avg("value_bn").over(roll(20)))
            .withColumn("gain", F.greatest(F.col("ret_clean"), F.lit(0.0)))
            .withColumn("loss", F.greatest(-F.col("ret_clean"), F.lit(0.0)))
            .withColumn("rsi14", 100 - 100 / (1 + F.avg("gain").over(roll(14)) / F.nullif(F.avg("loss").over(roll(14)), F.lit(0.0))))
            # chỉ số giá tích luỹ từ lợi suất đã làm sạch (tránh méo do outlier)
            .withColumn("cum_idx", F.exp(F.sum(F.coalesce("log_ret", F.lit(0.0))).over(w.rowsBetween(W.unboundedPreceding, 0))))
            .withColumn("peak", F.max("cum_idx").over(w.rowsBetween(W.unboundedPreceding, 0)))
            .withColumn("drawdown", F.col("cum_idx") / F.col("peak") - 1))
    for name, n in [("mom_1m", 21), ("mom_3m", 63), ("mom_6m", 126), ("mom_12m", 250)]:
        df = df.withColumn(name, F.col("cum_idx") / F.lag("cum_idx", n).over(w) - 1)
    # beta trượt 250 phiên: Cov(r_i, r_m) / Var(r_m)
    r250 = roll(250)
    df = (df.withColumn("xy", F.col("ret_clean") * F.col("mkt_ret"))
            .withColumn("beta250", (F.avg("xy").over(r250) - F.avg("ret_clean").over(r250) * F.avg("mkt_ret").over(r250)) /
                        (F.avg(F.col("mkt_ret") ** 2).over(r250) - F.avg("mkt_ret").over(r250) ** 2))
            .withColumn("beta250", F.when(F.count("mkt_ret").over(r250) >= 120, F.col("beta250")))
            .withColumn("dist_ma200", F.col("close") / F.col("ma200") - 1)
            .drop("gain", "loss", "xy", "peak", "prev_close"))
    with Timer("write features"):
        write_parquet(df, SILVER_DIR / "features", partition_by="year")
    df = spark.read.parquet(str(SILVER_DIR / "features"))

    # ---------- Month-end snapshot ----------
    df = df.withColumn("ym", F.date_format("date", "yyyy-MM"))
    wm = W.partitionBy("ticker", "ym").orderBy(F.desc("date"))
    agg = df.groupBy("ticker", "ym").agg(
        F.sum("log_ret").alias("m_logret"), F.sum("value_bn").alias("m_value_bn"),
        F.avg("value_bn").alias("m_adtv_bn"), F.count("*").alias("m_days"),
        F.sum((F.col("volume") == 0).cast("int")).alias("m_zero_vol_days"))
    last = (df.withColumn("rn", F.row_number().over(wm)).filter("rn = 1")
              .select("ticker", "ym", "date", "exchange", "sector_vi", "sector_en", "is_vn30", "close", "cum_idx",
                      "vol20", "adtv20", "rsi14", "drawdown", "mom_1m", "mom_3m", "mom_6m", "mom_12m", "beta250",
                      "dist_ma200", "obs_no"))
    tm = (last.join(agg, ["ticker", "ym"])
              .withColumn("m_ret", F.expm1("m_logret"))
              .withColumn("next_m_ret", F.lead("m_ret").over(W.partitionBy("ticker").orderBy("ym")))
              # momentum 12-1: lợi suất 12 tháng bỏ tháng gần nhất (Jegadeesh & Titman 1993)
              .withColumn("mom_12_1", (1 + F.col("mom_12m")) / (1 + F.col("mom_1m")) - 1))
    write_parquet(tm, SILVER_DIR / "ticker_month")
    print("ticker_month rows:", spark.read.parquet(str(SILVER_DIR / "ticker_month")).count())
    spark.stop()

if __name__ == "__main__":
    main()
