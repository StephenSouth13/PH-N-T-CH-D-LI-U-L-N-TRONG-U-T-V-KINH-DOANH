"""
BƯỚC 1 – INGEST + DATA QUALITY + CLEANING (PySpark)
---------------------------------------------------
Raw JSON (dạng cột: t,o,h,l,c,v) --> Bronze Parquet (dạng dòng) --> Silver Parquet đã làm sạch.
Các thao tác chính:
  * Đọc nhiều file JSON với schema khai báo trước (không inferSchema) + input_file_name()
  * arrays_zip + explode: chuyển mảng cột thành bản ghi theo ngày
  * Xử lý thời gian: epoch -> timestamp (múi giờ VN) -> date, year, month
  * Kiểm tra chất lượng: null, trùng lặp (ticker,date), giá <=0, high<low, close ngoài [low,high],
    ngày không thuộc lịch giao dịch, ngày bị thiếu (tạm ngừng giao dịch), outlier lợi suất theo biên độ sàn
  * Đối chiếu chéo 2 nguồn (DNSE vs VNDirect) cho rổ VN30
  * Join dữ liệu giá với bảng danh mục mã (Vietcap) + bảng ngành ICB (CSV tham chiếu)
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pyspark.sql import functions as F, Window as W, types as T
from config.config import RAW_DIR, BRONZE_DIR, SILVER_DIR, GOLD_DIR, REF_DIR, START_DATE, END_DATE
from src.common import get_spark, write_parquet, QualityLog, Timer

OHLCV_SCHEMA = T.StructType([
    T.StructField("symbol", T.StringType()),
    T.StructField("t", T.ArrayType(T.LongType())),
    T.StructField("o", T.ArrayType(T.DoubleType())),
    T.StructField("h", T.ArrayType(T.DoubleType())),
    T.StructField("l", T.ArrayType(T.DoubleType())),
    T.StructField("c", T.ArrayType(T.DoubleType())),
    T.StructField("v", T.ArrayType(T.DoubleType())),
])

def explode_ohlcv(df, source):
    """Chuyển JSON dạng cột -> dạng dòng (1 dòng = 1 mã x 1 ngày)."""
    z = df.select("symbol", F.col("_file"), F.explode(F.arrays_zip("t", "o", "h", "l", "c", "v")).alias("r"))
    return (z.select(
                F.col("symbol").alias("ticker"),
                F.to_date(F.from_unixtime(F.col("r.t"))).alias("date"),   # session TZ = Asia/Ho_Chi_Minh
                F.col("r.o").alias("open"), F.col("r.h").alias("high"),
                F.col("r.l").alias("low"), F.col("r.c").alias("close"),
                F.col("r.v").cast("long").alias("volume"),
                F.lit(source).alias("source"), F.col("_file").alias("source_file")))

def read_raw(spark, folder, source):
    df = (spark.read.schema(OHLCV_SCHEMA).option("multiLine", True).json(str(RAW_DIR / folder / "*.json"))
          .withColumn("_file", F.regexp_extract(F.input_file_name(), r"([^/]+)$", 1)))
    return explode_ohlcv(df, source)

def main():
    spark = get_spark("01_ingest_clean")
    qa = QualityLog(GOLD_DIR / "quality_report.json")

    # ---------- 1. BRONZE: đọc raw ----------
    with Timer("read raw json"):
        px = read_raw(spark, "ohlcv_dnse", "DNSE")
        ix = read_raw(spark, "index", "DNSE").withColumnRenamed("ticker", "index_code")
        vnd = read_raw(spark, "ohlcv_vnd", "VNDIRECT")
        write_parquet(px, BRONZE_DIR / "ohlcv_dnse", partition_by=None)
        write_parquet(ix, BRONZE_DIR / "index")
        write_parquet(vnd, BRONZE_DIR / "ohlcv_vnd")
    px = spark.read.parquet(str(BRONZE_DIR / "ohlcv_dnse"))
    px.printSchema()
    n_raw = px.count()
    qa.add("bronze_rows", n_raw)
    qa.add("bronze_tickers", px.select("ticker").distinct().count())
    qa.add("bronze_files", px.select("source_file").distinct().count())

    # ---------- 2. Kiểm tra chất lượng ----------
    nulls = px.select([F.sum(F.col(c).isNull().cast("int")).alias(c) for c in ["ticker", "date", "open", "high", "low", "close", "volume"]]).first().asDict()
    qa.add("null_counts", nulls)
    dup = px.groupBy("ticker", "date").count().filter("count > 1")
    qa.add("duplicate_keys", dup.count())
    rules = px.select(
        F.sum((F.col("close") <= 0).cast("int")).alias("close_le_0"),
        F.sum((F.col("high") < F.col("low")).cast("int")).alias("high_lt_low"),
        F.sum(((F.col("close") > F.col("high") * 1.0001) | (F.col("close") < F.col("low") * 0.9999)).cast("int")).alias("close_outside_range"),
        F.sum((F.col("volume") < 0).cast("int")).alias("neg_volume"),
        F.sum((F.col("volume") == 0).cast("int")).alias("zero_volume"),
        F.min("date").alias("min_date"), F.max("date").alias("max_date")).first().asDict()
    qa.add("rule_violations", rules)

    # Lịch giao dịch chuẩn = ngày làm việc (T2-T6) có >= 100 mã phát sinh dữ liệu.
    # (Không dùng trực tiếp ngày của VN-Index vì chuỗi chỉ số từ nguồn bị khuyết một số phiên.)
    cal = (px.groupBy("date").agg(F.countDistinct("ticker").alias("n"))
             .filter((F.col("n") >= 100) & (F.dayofweek("date").between(2, 6))).select("date").cache())
    qa.add("trading_sessions", cal.count())
    vni_dates = spark.read.parquet(str(BRONZE_DIR / "index")).filter("index_code = 'VNINDEX'").select("date").distinct()
    qa.add("vnindex_missing_sessions", cal.join(vni_dates, "date", "left_anti").count())
    off_cal = px.join(cal, "date", "left_anti")
    qa.add("rows_not_in_trading_calendar", off_cal.count())
    qa.add("off_calendar_examples", [str(r.date) for r in off_cal.select("date").distinct().orderBy("date").limit(10).collect()])

    # ---------- 3. CLEANING ----------
    clean = (px.join(cal, "date", "inner")                                  # bỏ ngày ngoài lịch
               .filter(F.col("date").between(START_DATE, END_DATE))
               .dropna(subset=["close"])                                    # missing close -> loại
               .dropDuplicates(["ticker", "date"])                          # trùng khoá -> giữ 1
               .filter(F.col("close") > 0)
               # sửa high/low không nhất quán: high = max(o,h,l,c), low = min(o,h,l,c)
               .withColumn("high", F.greatest("open", "high", "low", "close"))
               .withColumn("low", F.least("open", "high", "low", "close"))
               .withColumn("volume", F.when(F.col("volume") < 0, None).otherwise(F.col("volume"))))

    # Join danh mục mã + ngành (nguồn thứ 2 & 3)
    listing = (spark.read.option("multiLine", True).json(str(RAW_DIR / "listing" / "vietcap_symbols.json"))
               .filter("type = 'STOCK'")
               .select(F.col("symbol").alias("ticker"), F.col("board").alias("exchange"),
                       F.col("organName").alias("company_name"), F.col("organShortName").alias("short_name"),
                       F.col("enOrganName").alias("company_name_en"), F.col("icbCode2").alias("icb_code2")))
    icb = spark.read.option("header", True).option("dtype", "string").csv(str(REF_DIR / "icb_supersector.csv"))
    vn30 = (spark.read.option("multiLine", True).json(str(RAW_DIR / "listing" / "vietcap_vn30.json"))
            .select(F.col("symbol").alias("ticker")).withColumn("is_vn30", F.lit(True)))
    dim_ticker = (listing.join(icb, "icb_code2", "left").join(vn30, "ticker", "left")
                  .fillna({"is_vn30": False, "sector_vi": "Khác", "sector_en": "Other"}))
    clean = clean.join(F.broadcast(dim_ticker.select("ticker", "exchange")), "ticker", "inner")

    # ---------- 4. Lợi suất + outlier theo biên độ giá sàn ----------
    w = W.partitionBy("ticker").orderBy("date")
    clean = (clean.withColumn("prev_close", F.lag("close").over(w))
                  .withColumn("obs_no", F.row_number().over(w))
                  .withColumn("ret", F.col("close") / F.col("prev_close") - 1)
                  # biên độ: HOSE 7%, HNX 10%; phiên đầu niêm yết / sau tạm ngừng có thể 20-40%
                  .withColumn("limit", F.when(F.col("exchange") == "HSX", 0.07).otherwise(0.10))
                  .withColumn("is_outlier", (F.abs("ret") > F.col("limit") * 1.05 + 0.005) & (F.col("obs_no") > 1))
                  # winsorize về biên độ tối đa để không làm méo thống kê (giữ cờ để truy vết)
                  .withColumn("ret_clean", F.when(F.col("is_outlier"), F.signum("ret") * F.col("limit")).otherwise(F.col("ret")))
                  .withColumn("value_bn", F.col("close") * F.col("volume") / 1e6)   # giá (nghìn đ) x KL -> tỷ đồng
                  .withColumn("year", F.year("date")).withColumn("month", F.month("date")))
    qa.add("outlier_returns", clean.filter("is_outlier").count())
    qa.add("outlier_examples", [r.asDict() for r in clean.filter("is_outlier").orderBy(F.desc(F.abs("ret")))
                                .select("ticker", F.col("date").cast("string").alias("date"), F.round("ret", 4).alias("ret")).limit(8).collect()])

    # Ngày thiếu (tạm ngừng giao dịch): đếm phiên lịch chuẩn giữa ngày đầu & cuối của mỗi mã
    span = clean.groupBy("ticker").agg(F.min("date").alias("d0"), F.max("date").alias("d1"), F.count("*").alias("n_obs"))
    exp = span.join(cal.withColumnRenamed("date", "d"), (F.col("d") >= F.col("d0")) & (F.col("d") <= F.col("d1"))) \
              .groupBy("ticker", "n_obs").agg(F.count("*").alias("n_expected"))
    miss = exp.select(F.sum(F.col("n_expected") - F.col("n_obs")).alias("missing"), F.sum("n_expected").alias("expected")).first()
    qa.add("missing_sessions", {"missing": miss.missing, "expected": miss.expected, "pct": round(100 * miss.missing / miss.expected, 3)})

    # ---------- 5. Đối chiếu 2 nguồn cho VN30 ----------
    v = spark.read.parquet(str(BRONZE_DIR / "ohlcv_vnd")).select("ticker", "date", F.col("close").alias("close_vnd"), F.col("volume").alias("vol_vnd"))
    cmp = clean.join(v, ["ticker", "date"], "inner").withColumn("pct_diff", F.abs(F.col("close") / F.col("close_vnd") - 1))
    s = cmp.agg(F.count("*").alias("n"), F.avg("pct_diff").alias("mape"),
                F.expr("percentile_approx(pct_diff, 0.5)").alias("median"),
                F.avg((F.col("pct_diff") < 0.005).cast("int")).alias("match_0_5pct"),
                F.avg((F.col("volume") == F.col("vol_vnd")).cast("int")).alias("volume_exact")).first().asDict()
    qa.add("cross_source_vn30", {k: (round(x, 5) if isinstance(x, float) else x) for k, x in s.items()})
    write_parquet(cmp.groupBy("ticker").agg(F.count("*").alias("n"), F.avg("pct_diff").alias("mape"),
                  F.avg((F.col("pct_diff") < 0.005).cast("int")).alias("match_rate")), GOLD_DIR / "parquet" / "qa_cross_source")

    # ---------- 6. Ghi SILVER ----------
    clean = clean.drop("limit", "source_file")
    write_parquet(clean, SILVER_DIR / "prices", partition_by="year")
    write_parquet(dim_ticker, SILVER_DIR / "dim_ticker")
    ixc = (spark.read.parquet(str(BRONZE_DIR / "index")).join(cal, "date").dropDuplicates(["index_code", "date"])
           .withColumn("ret", F.col("close") / F.lag("close").over(W.partitionBy("index_code").orderBy("date")) - 1))
    write_parquet(ixc.drop("source_file"), SILVER_DIR / "index")
    n_clean = spark.read.parquet(str(SILVER_DIR / "prices")).count()
    qa.add("silver_rows", n_clean)
    qa.add("silver_tickers", clean.select("ticker").distinct().count())
    qa.add("removed_rows", n_raw - n_clean)
    qa.save()
    spark.stop()

if __name__ == "__main__":
    main()
