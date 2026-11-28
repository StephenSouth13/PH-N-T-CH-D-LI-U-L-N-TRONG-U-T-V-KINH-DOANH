"""
BƯỚC 3 – ANALYTICS / KPI (PySpark DataFrame API + Spark SQL + Window)
---------------------------------------------------------------------
Trả lời 4 câu hỏi phân tích (Q1–Q4), xuất bảng GOLD (Parquet + CSV):
  Q1 Ngành nào có lợi suất điều chỉnh rủi ro tốt nhất? Luân chuyển ngành theo năm?
     -> sector_daily, sector_kpi, sector_year, ticker_kpi, ticker_year
  Q2 Thanh khoản tập trung thế nào & có "phần bù thanh khoản" không?
     -> market_daily, liquidity_monthly, liquidity_quintile
  Q3 Tương quan giữa các ngành, beta, hiệu quả đa dạng hoá khi khủng hoảng?
     -> sector_corr (toàn kỳ / khủng hoảng / bình thường), sector_beta
  Q4 Chiến lược momentum 12-1 & low-volatility có vượt VN-Index không?
     -> strategy_monthly, strategy_stats
"""
import sys, math
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pyspark.sql import functions as F, Window as W
from pyspark.ml.feature import VectorAssembler
from pyspark.ml.stat import Correlation
from config.config import SILVER_DIR, GOLD_DIR, RISK_FREE, TRADING_DAYS
from src.common import get_spark, save_gold, Timer

MIN_ADTV = 1.0       # ngưỡng thanh khoản tối thiểu (tỷ đồng/phiên) để vào "universe đầu tư được"
COST = 0.003         # chi phí giao dịch 1 chiều (phí + thuế + trượt giá) ~0.3%
CRISES = {"2018 điều chỉnh": ("2018-04-09", "2018-07-05"), "2020 COVID-19": ("2020-01-20", "2020-03-31"),
          "2022 thắt chặt": ("2022-04-05", "2022-11-16")}

def main():
    spark = get_spark("03_analytics")
    f = spark.read.parquet(str(SILVER_DIR / "features"))
    ix = spark.read.parquet(str(SILVER_DIR / "index"))
    tm = spark.read.parquet(str(SILVER_DIR / "ticker_month"))
    f.createOrReplaceTempView("features"); ix.createOrReplaceTempView("idx"); tm.createOrReplaceTempView("tm")

    # ===== universe: mã có ADTV20 phiên trước >= 1 tỷ & đã giao dịch >= 60 phiên =====
    w = W.partitionBy("ticker").orderBy("date")
    f = f.withColumn("elig", (F.lag("adtv20").over(w) >= MIN_ADTV) & (F.col("obs_no") > 60))
    f.createOrReplaceTempView("f")

    # ---------------- Q2: thị trường & thanh khoản ----------------
    with Timer("market_daily"):
        breadth = spark.sql("""
            SELECT date, COUNT(*) AS n_traded, SUM(value_bn) AS value_bn,
                   AVG(CASE WHEN ret_clean > 0 THEN 1.0 ELSE 0.0 END) AS pct_up,
                   SUM(CASE WHEN close > ma200 THEN 1 ELSE 0 END) / COUNT(ma200) AS pct_above_ma200
            FROM features WHERE obs_no > 1 GROUP BY date""")
        idx_wide = (ix.filter(F.col("index_code").isin("VNINDEX", "VN30", "HNX"))
                      .groupBy("date").pivot("index_code", ["VNINDEX", "VN30", "HNX"]).agg(F.first("close")))
        md = idx_wide.join(breadth, "date", "left")
        wd = W.orderBy("date").rowsBetween(W.unboundedPreceding, 0)
        md = (md.withColumn("vnindex_dd", F.col("VNINDEX") / F.max("VNINDEX").over(wd) - 1)
                .withColumn("vnindex_ma200", F.avg("VNINDEX").over(W.orderBy("date").rowsBetween(-199, 0)))
                .withColumn("value_bn_ma20", F.avg("value_bn").over(W.orderBy("date").rowsBetween(-19, 0)))
                .withColumn("year", F.year("date")).orderBy("date"))
        save_gold(md, "market_daily")

    liq = spark.sql("""
        WITH m AS (SELECT ticker, ym, sector_vi, m_value_bn,
                          RANK() OVER (PARTITION BY ym ORDER BY m_value_bn DESC) AS rk,
                          SUM(m_value_bn) OVER (PARTITION BY ym) AS tot FROM tm)
        SELECT ym, ROUND(MAX(tot),1) AS market_value_bn, COUNT(*) AS n_tickers,
               SUM(CASE WHEN rk <= 10 THEN m_value_bn END) / MAX(tot) AS top10_share,
               SUM(CASE WHEN rk <= 30 THEN m_value_bn END) / MAX(tot) AS top30_share,
               SUM(POW(m_value_bn / tot, 2)) AS hhi
        FROM m GROUP BY ym ORDER BY ym""")
    save_gold(liq, "liquidity_monthly")
    liq_sector = spark.sql("""
        SELECT SUBSTR(ym,1,4) AS year, sector_vi, SUM(m_value_bn) AS value_bn FROM tm GROUP BY 1,2""")
    wy = W.partitionBy("year")
    save_gold(liq_sector.withColumn("share", F.col("value_bn") / F.sum("value_bn").over(wy)), "liquidity_sector_year")
    # phần bù thanh khoản: chia 5 nhóm theo ADTV tháng t, đo lợi suất tháng t+1
    lq = (tm.filter("next_m_ret IS NOT NULL AND m_adtv_bn > 0 AND obs_no > 60 AND m_days >= 10")
            .withColumn("liq_q", F.ntile(5).over(W.partitionBy("ym").orderBy("m_adtv_bn"))))
    lqs = (lq.groupBy("liq_q").agg(F.count("*").alias("n_obs"), F.avg("next_m_ret").alias("avg_next_m_ret"),
                                   F.expr("percentile_approx(next_m_ret,0.5)").alias("median_next_m_ret"),
                                   F.stddev("next_m_ret").alias("std_next_m_ret"), F.avg("m_adtv_bn").alias("avg_adtv_bn"),
                                   F.avg((F.col("next_m_ret") > 0).cast("double")).alias("hit_rate"))
              .orderBy("liq_q"))
    save_gold(lqs, "liquidity_quintile")

    # ---------------- Q1: hiệu quả ngành ----------------
    with Timer("sector_daily"):
        sd = (f.filter("elig AND ret_clean IS NOT NULL AND sector_vi IS NOT NULL")
                .groupBy("sector_vi", "date").agg(F.avg("ret_clean").alias("ret_ew"),
                                                  (F.sum(F.col("ret_clean") * F.col("adtv20")) / F.sum("adtv20")).alias("ret_lw"),
                                                  F.count("*").alias("n_stocks"), F.sum("value_bn").alias("value_bn")))
        ws = W.partitionBy("sector_vi").orderBy("date")
        sd = (sd.withColumn("idx_ew", F.exp(F.sum(F.log1p("ret_ew")).over(ws.rowsBetween(W.unboundedPreceding, 0))) * 100)
                .withColumn("dd_ew", F.col("idx_ew") / F.max("idx_ew").over(ws.rowsBetween(W.unboundedPreceding, 0)) - 1)
                .join(ix.filter("index_code='VNINDEX'").select("date", F.col("ret").alias("mkt_ret")), "date", "left"))
        save_gold(sd, "sector_daily")
    sd = spark.read.parquet(str(GOLD_DIR / "parquet" / "sector_daily"))
    sd.createOrReplaceTempView("sd")
    sk = spark.sql(f"""
        SELECT sector_vi, MIN(date) AS start_date, COUNT(*) AS n_days, ROUND(AVG(n_stocks),1) AS avg_n_stocks,
               EXP(AVG(LN(1+ret_ew)) * {TRADING_DAYS}) - 1 AS cagr,
               STDDEV(ret_ew) * SQRT({TRADING_DAYS}) AS ann_vol,
               MIN(dd_ew) AS max_drawdown,
               COVAR_SAMP(ret_ew, mkt_ret) / VAR_SAMP(mkt_ret) AS beta,
               CORR(ret_ew, mkt_ret) AS corr_mkt,
               AVG(value_bn) AS avg_daily_value_bn
        FROM sd GROUP BY sector_vi""")
    sk = (sk.withColumn("sharpe", (F.col("cagr") - RISK_FREE) / F.col("ann_vol"))
            .withColumn("calmar", F.col("cagr") / F.abs("max_drawdown"))
            .withColumn("rank_sharpe", F.rank().over(W.orderBy(F.desc("sharpe")))))
    save_gold(sk, "sector_kpi")
    sy = spark.sql(f"""
        WITH y AS (SELECT sector_vi, YEAR(date) AS year, EXP(SUM(LN(1+ret_ew))) - 1 AS ret,
                          STDDEV(ret_ew)*SQRT({TRADING_DAYS}) AS vol, AVG(n_stocks) AS n_stocks, SUM(value_bn) AS value_bn
                   FROM sd GROUP BY sector_vi, YEAR(date))
        SELECT *, RANK() OVER (PARTITION BY year ORDER BY ret DESC) AS rank_in_year,
               ret - AVG(ret) OVER (PARTITION BY year) AS excess_vs_avg_sector
        FROM y WHERE n_stocks >= 3   -- loại ngành-năm có < 3 mã đủ thanh khoản (tránh nhiễu do 1–2 mã)
        ORDER BY year, rank_in_year""")
    save_gold(sy, "sector_year")
    # tính bền vững của luân chuyển ngành: tương quan hạng năm t với năm t+1
    syp = spark.read.parquet(str(GOLD_DIR / "parquet" / "sector_year"))
    pers = (syp.alias("a").join(syp.alias("b"), (F.col("a.sector_vi") == F.col("b.sector_vi")) & (F.col("b.year") == F.col("a.year") + 1))
                .groupBy(F.col("a.year").alias("year")).agg(F.corr("a.rank_in_year", "b.rank_in_year").alias("rank_corr_next_year")))
    save_gold(pers.orderBy("year"), "sector_rank_persistence")

    # ---------------- KPI từng mã ----------------
    tk = spark.sql(f"""
        SELECT ticker, FIRST(exchange) AS exchange, FIRST(sector_vi) AS sector_vi, FIRST(is_vn30) AS is_vn30,
               MIN(date) AS first_date, MAX(date) AS last_date, COUNT(*) AS n_obs,
               EXP(AVG(log_ret) * {TRADING_DAYS}) - 1 AS cagr, STDDEV(ret_clean)*SQRT({TRADING_DAYS}) AS ann_vol,
               MIN(drawdown) AS max_drawdown, AVG(value_bn) AS avg_value_bn,
               MAX_BY(close, date) AS last_close, MAX_BY(mom_12m, date) AS mom_12m, MAX_BY(beta250, date) AS beta250,
               MAX_BY(rsi14, date) AS rsi14, MAX_BY(drawdown, date) AS current_drawdown,
               SUM(CAST(is_outlier AS INT)) AS n_outliers
        FROM features WHERE obs_no > 1 GROUP BY ticker""")
    tk = (tk.withColumn("sharpe", (F.col("cagr") - RISK_FREE) / F.col("ann_vol"))
            .withColumn("liquid", F.col("avg_value_bn") >= MIN_ADTV))
    save_gold(tk, "ticker_kpi")
    ty = spark.sql(f"""
        SELECT ticker, year, FIRST(sector_vi) AS sector_vi, FIRST(exchange) AS exchange,
               EXP(SUM(log_ret)) - 1 AS ret, STDDEV(ret_clean)*SQRT({TRADING_DAYS}) AS vol,
               MIN(drawdown) AS min_drawdown, SUM(value_bn) AS value_bn, AVG(value_bn) AS adtv_bn, COUNT(*) AS n_days
        FROM features WHERE obs_no > 1 GROUP BY ticker, year""")
    save_gold(ty, "ticker_year")

    # ---------------- Q3: tương quan ngành ----------------
    wide = sd.groupBy("date").pivot("sector_vi").agg(F.first("ret_ew")).na.drop()
    sectors = [c for c in wide.columns if c != "date"]
    va = VectorAssembler(inputCols=sectors, outputCol="v")
    rows = []
    periods = {"Toàn kỳ": None, **CRISES}
    for name, rng in periods.items():
        d = wide if rng is None else wide.filter(F.col("date").between(*rng))
        m = Correlation.corr(va.transform(d), "v", "pearson").head()[0].toArray()
        for i, a in enumerate(sectors):
            for j, b in enumerate(sectors):
                rows.append((name, a, b, float(m[i, j])))
    # giai đoạn "bình thường" = ngoài các cửa sổ khủng hoảng
    cond = None
    for a, b in CRISES.values():
        c = F.col("date").between(a, b); cond = c if cond is None else (cond | c)
    m = Correlation.corr(va.transform(wide.filter(~cond)), "v").head()[0].toArray()
    for i, a in enumerate(sectors):
        for j, b in enumerate(sectors):
            rows.append(("Bình thường", a, b, float(m[i, j])))
    corr = spark.createDataFrame(rows, "period string, sector_a string, sector_b string, corr double")
    save_gold(corr, "sector_corr")
    avgc = corr.filter("sector_a < sector_b").groupBy("period").agg(F.avg("corr").alias("avg_pairwise_corr"))
    save_gold(avgc, "sector_corr_summary")
    # beta ngành trong khủng hoảng vs toàn kỳ
    rows = []
    for name, (a, b) in CRISES.items():
        rows.append(sd.filter(F.col("date").between(a, b)).groupBy("sector_vi")
                      .agg((F.exp(F.sum(F.log1p("ret_ew"))) - 1).alias("sector_ret"),
                           (F.exp(F.sum(F.log1p("mkt_ret"))) - 1).alias("vnindex_ret"),
                           (F.covar_samp("ret_ew", "mkt_ret") / F.var_samp("mkt_ret")).alias("beta"))
                      .withColumn("period", F.lit(name)))
    cr = rows[0]
    for r in rows[1:]: cr = cr.unionByName(r)
    save_gold(cr, "sector_crisis")

    # ---------------- Q4: backtest momentum & low-vol ----------------
    uni = (tm.filter(f"m_adtv_bn >= {MIN_ADTV} AND obs_no >= 250 AND m_days >= 10 AND next_m_ret IS NOT NULL")
             .filter("mom_12_1 IS NOT NULL AND vol20 IS NOT NULL"))
    wq = W.partitionBy("ym")
    uni = (uni.withColumn("mom_q", F.ntile(5).over(wq.orderBy("mom_12_1")))
              .withColumn("lowvol_q", F.ntile(5).over(wq.orderBy("vol20"))))
    save_gold(uni.select("ticker", "ym", "sector_vi", "mom_12_1", "vol20", "mom_q", "lowvol_q", "next_m_ret"), "strategy_holdings", csv=False)
    ports = []
    for q in range(1, 6):
        ports.append(uni.filter(f"mom_q = {q}").withColumn("strategy", F.lit(f"Momentum Q{q}")))
    ports.append(uni.filter("lowvol_q = 1").withColumn("strategy", F.lit("Low-Vol Q1")))
    ports.append(uni.withColumn("strategy", F.lit("Universe EW")))
    allp = ports[0]
    for p in ports[1:]: allp = allp.unionByName(p)
    # turnover: tỉ lệ mã mới so với tháng trước -> trừ chi phí 2 chiều
    allp = allp.select("strategy", "ym", "ticker", "next_m_ret")
    prev = allp.select("strategy", F.col("ticker"), F.date_format(F.add_months(F.to_date(F.concat("ym", F.lit("-01"))), 1), "yyyy-MM").alias("ym"), F.lit(1).alias("held_prev"))
    allp = allp.join(prev, ["strategy", "ym", "ticker"], "left")
    sm = (allp.groupBy("strategy", "ym").agg(F.avg("next_m_ret").alias("gross_ret"), F.count("*").alias("n_holdings"),
                                             (1 - F.sum(F.coalesce("held_prev", F.lit(0))) / F.count("*")).alias("turnover"))
              .withColumn("net_ret", F.col("gross_ret") - 2 * COST * F.col("turnover")))
    # VN-Index tháng kế tiếp làm benchmark
    vnm = (ix.filter("index_code='VNINDEX'").withColumn("ym", F.date_format("date", "yyyy-MM"))
             .groupBy("ym").agg(F.max_by("close", "date").alias("c")).withColumn("next_c", F.lead("c").over(W.orderBy("ym")))
             .select("ym", (F.col("next_c") / F.col("c") - 1).alias("gross_ret")).filter("gross_ret IS NOT NULL")
             .withColumn("strategy", F.lit("VN-Index")).withColumn("n_holdings", F.lit(None).cast("long"))
             .withColumn("turnover", F.lit(0.0)).withColumn("net_ret", F.col("gross_ret")))
    first_ym = sm.agg(F.min("ym")).first()[0]
    sm = sm.unionByName(vnm.filter(F.col("ym") >= first_ym).select(sm.columns))
    # ym = tháng hình thành danh mục; lợi suất thuộc tháng kế tiếp -> period = ym + 1
    sm = sm.withColumn("period", F.date_format(F.add_months(F.to_date(F.concat("ym", F.lit("-01"))), 1), "yyyy-MM"))
    wsm = W.partitionBy("strategy").orderBy("period")
    sm = (sm.withColumn("equity", F.exp(F.sum(F.log1p("net_ret")).over(wsm.rowsBetween(W.unboundedPreceding, 0))))
            .withColumn("drawdown", F.col("equity") / F.max("equity").over(wsm.rowsBetween(W.unboundedPreceding, 0)) - 1))
    save_gold(sm.orderBy("strategy", "period"), "strategy_monthly")
    sm = spark.read.parquet(str(GOLD_DIR / "parquet" / "strategy_monthly"))
    bench = sm.filter("strategy='VN-Index'").select("period", F.col("net_ret").alias("b"))
    st = (sm.join(bench, "period").groupBy("strategy").agg(
            F.count("*").alias("months"), (F.exp(F.avg(F.log1p("net_ret")) * 12) - 1).alias("cagr"),
            (F.stddev("net_ret") * math.sqrt(12)).alias("ann_vol"), F.min("drawdown").alias("max_drawdown"),
            F.avg((F.col("net_ret") > F.col("b")).cast("double")).alias("win_rate_vs_vnindex"),
            F.avg("turnover").alias("avg_turnover"), F.avg("n_holdings").alias("avg_holdings"),
            (F.covar_samp("net_ret", "b") / F.var_samp("b")).alias("beta"), F.max_by("equity", "period").alias("final_equity"))
          .withColumn("sharpe", (F.col("cagr") - RISK_FREE) / F.col("ann_vol")))
    save_gold(st.orderBy(F.desc("sharpe")), "strategy_stats")
    spark.stop()

if __name__ == "__main__":
    main()
