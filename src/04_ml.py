"""
BƯỚC 4 – MACHINE LEARNING với Spark MLlib (phần nâng cao / bonus)
-----------------------------------------------------------------
Q5a. Phân loại: dự báo xác suất một cổ phiếu có lợi suất tháng kế tiếp CAO HƠN TRUNG VỊ thị trường
     (Logistic Regression, Random Forest, GBT) – chia train/test THEO THỜI GIAN để tránh look-ahead bias.
     Đánh giá: AUC-ROC, accuracy + đánh giá kinh tế (danh mục top 20% xác suất cao nhất).
Q5b. Phân cụm chế độ thị trường (market regime) bằng K-Means trên đặc trưng tháng của thị trường.
"""
import sys, math
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pyspark.sql import functions as F, Window as W
from pyspark.ml import Pipeline
from pyspark.ml.feature import VectorAssembler, StringIndexer, OneHotEncoder, StandardScaler, Imputer
from pyspark.ml.classification import LogisticRegression, RandomForestClassifier, GBTClassifier
from pyspark.ml.evaluation import BinaryClassificationEvaluator, MulticlassClassificationEvaluator
from pyspark.ml.clustering import KMeans
from pyspark.ml.evaluation import ClusteringEvaluator
from pyspark.ml.functions import vector_to_array
from config.config import SILVER_DIR, GOLD_DIR, RISK_FREE
from src.common import get_spark, save_gold

SPLIT = "2022-12"      # train: tháng hình thành <= 12/2022 ; test: 01/2023 trở đi
NUM = ["mom_1m", "mom_3m", "mom_6m", "mom_12_1", "vol20", "rsi14", "drawdown", "beta250", "dist_ma200",
       "log_adtv", "m_zero_vol_days", "mkt_mom_1m", "mkt_vol"]

def main():
    spark = get_spark("04_ml")
    tm = spark.read.parquet(str(SILVER_DIR / "ticker_month"))
    md = spark.read.parquet(str(GOLD_DIR / "parquet" / "market_daily"))
    # ----- đặc trưng thị trường theo tháng -----
    mm = (md.withColumn("ym", F.date_format("date", "yyyy-MM"))
            .withColumn("r", F.col("VNINDEX") / F.lag("VNINDEX").over(W.orderBy("date")) - 1)
            .groupBy("ym").agg(F.max_by("VNINDEX", "date").alias("vni"), (F.stddev("r") * math.sqrt(250)).alias("mkt_vol"),
                               F.avg("pct_up").alias("breadth"), F.max_by("pct_above_ma200", "date").alias("pct_above_ma200"),
                               F.avg("value_bn").alias("adv_bn"), F.min("vnindex_dd").alias("dd"))
            .withColumn("mkt_mom_1m", F.col("vni") / F.lag("vni").over(W.orderBy("ym")) - 1)
            .withColumn("mkt_next_ret", F.lead("vni").over(W.orderBy("ym")) / F.col("vni") - 1)
            .withColumn("liq_chg", F.col("adv_bn") / F.avg("adv_bn").over(W.orderBy("ym").rowsBetween(-12, -1)) - 1))
    mm.cache()

    # ===================== Q5a: phân loại =====================
    df = (tm.filter("m_adtv_bn >= 1 AND obs_no >= 250 AND m_days >= 10 AND next_m_ret IS NOT NULL")
            .join(mm.select("ym", "mkt_mom_1m", "mkt_vol", "mkt_next_ret"), "ym")
            .filter("mkt_next_ret IS NOT NULL")
            .withColumn("log_adtv", F.log1p("m_adtv_bn"))
            # nhãn: lợi suất tháng sau cao hơn TRUNG VỊ cắt ngang của universe (loại bỏ yếu tố thị trường chung)
            .withColumn("xs_median", F.expr("percentile_approx(next_m_ret, 0.5)").over(W.partitionBy("ym")))
            .withColumn("label", (F.col("next_m_ret") > F.col("xs_median")).cast("double"))
            .fillna({"sector_vi": "Khác"}))
    # chuẩn hoá cắt ngang: đổi đặc trưng cổ phiếu sang thứ hạng phần trăm trong tháng (giảm phi dừng theo thời gian)
    for c in [x for x in NUM if not x.startswith("mkt_")]:
        df = df.withColumn(c, F.percent_rank().over(W.partitionBy("ym").orderBy(F.col(c).asc_nulls_first())))
    train, test = df.filter(F.col("ym") <= SPLIT), df.filter(F.col("ym") > SPLIT)
    print("train", train.count(), "test", test.count())
    imp = Imputer(inputCols=NUM, outputCols=[c + "_i" for c in NUM], strategy="median")
    si = StringIndexer(inputCols=["sector_vi", "exchange"], outputCols=["sec_ix", "exc_ix"], handleInvalid="keep")
    oh = OneHotEncoder(inputCols=["sec_ix", "exc_ix"], outputCols=["sec_oh", "exc_oh"])
    va = VectorAssembler(inputCols=[c + "_i" for c in NUM] + ["sec_oh", "exc_oh"], outputCol="raw", handleInvalid="keep")
    sc = StandardScaler(inputCol="raw", outputCol="features", withMean=True, withStd=True)
    models = {
        "Logistic Regression": LogisticRegression(maxIter=50, regParam=0.01, elasticNetParam=0.0),
        "Random Forest": RandomForestClassifier(numTrees=150, maxDepth=6, seed=42, subsamplingRate=0.8),
        "Gradient Boosted Trees": GBTClassifier(maxIter=60, maxDepth=4, stepSize=0.05, seed=42),
    }
    auc = BinaryClassificationEvaluator(metricName="areaUnderROC")
    accm = MulticlassClassificationEvaluator(metricName="accuracy")
    res, feat_names = [], None
    best_name, best_auc, best_pred = None, -1, None
    for name, clf in models.items():
        pipe = Pipeline(stages=[imp, si, oh, va, sc, clf]).fit(train)
        pred = pipe.transform(test).withColumn("p", vector_to_array("probability")[1])
        a, acc = auc.evaluate(pred), accm.evaluate(pred)
        a_tr = auc.evaluate(pipe.transform(train))
        res.append((name, float(a_tr), float(a), float(acc)))
        print(f"{name}: AUC train={a_tr:.3f} test={a:.3f} acc={acc:.3f}")
        if hasattr(pipe.stages[-1], "featureImportances") and name == "Random Forest":
            attrs = pred.schema["raw"].metadata["ml_attr"]["attrs"]
            names = sorted([x for v in attrs.values() for x in v], key=lambda x: x["idx"])
            imps = pipe.stages[-1].featureImportances.toArray()
            fi = spark.createDataFrame([(n["name"].replace("_i", "") if n["name"].endswith("_i") else n["name"], float(imps[n["idx"]])) for n in names], "feature string, importance double")
            save_gold(fi.orderBy(F.desc("importance")), "ml_feature_importance")
        if a > best_auc:
            best_name, best_auc, best_pred = name, a, pred
    base = test.agg(F.avg("label")).first()[0]
    res.append(("Baseline (luôn đoán lớp đa số)", None, 0.5, float(max(base, 1 - base))))
    save_gold(spark.createDataFrame(res, "model string, auc_train double, auc_test double, accuracy_test double"), "ml_model_metrics")
    # Đánh giá kinh tế: mỗi tháng chọn 20% mã có xác suất cao nhất (mô hình tốt nhất)
    bp = best_pred.withColumn("p_q", F.ntile(5).over(W.partitionBy("ym").orderBy("p")))
    econ = (bp.groupBy("ym", "p_q").agg(F.avg("next_m_ret").alias("ret"), F.first("mkt_next_ret").alias("vnindex_ret"),
                                        F.count("*").alias("n")).withColumn("model", F.lit(best_name)))
    save_gold(econ.orderBy("ym", "p_q"), "ml_quintile_returns")
    es = (econ.groupBy("p_q").agg(F.avg("ret").alias("avg_m_ret"), F.avg("vnindex_ret").alias("avg_vnindex_m_ret"),
                                  F.avg((F.col("ret") > F.col("vnindex_ret")).cast("double")).alias("win_rate"),
                                  (F.exp(F.sum(F.log1p("ret"))) - 1).alias("cum_ret"),
                                  (F.exp(F.sum(F.log1p("vnindex_ret"))) - 1).alias("vnindex_cum_ret")).orderBy("p_q"))
    save_gold(es, "ml_quintile_summary")
    # điểm xác suất mới nhất cho từng mã (dùng trên Streamlit – "watchlist" tham khảo)
    latest = best_pred.agg(F.max("ym")).first()[0]
    save_gold(best_pred.filter(F.col("ym") == latest).select("ticker", "ym", "sector_vi", "p", "mom_12_1", "vol20", "rsi14")
              .orderBy(F.desc("p")), "ml_latest_scores")

    # ===================== Q5b: K-Means market regime =====================
    feats = ["mkt_mom_1m", "mkt_vol", "breadth", "pct_above_ma200", "dd", "liq_chg"]
    reg = mm.na.drop(subset=feats)
    va2 = VectorAssembler(inputCols=feats, outputCol="raw")
    sc2 = StandardScaler(inputCol="raw", outputCol="features", withMean=True, withStd=True)
    prep = Pipeline(stages=[va2, sc2]).fit(reg)
    X = prep.transform(reg).cache()
    sil = []
    for k in range(2, 7):
        m = KMeans(k=k, seed=7, maxIter=100).fit(X)
        sil.append((k, float(ClusteringEvaluator().evaluate(m.transform(X)))))
    save_gold(spark.createDataFrame(sil, "k int, silhouette double"), "regime_silhouette")
    K = 4  # chọn 4 cụm: cân bằng giữa silhouette và khả năng diễn giải kinh tế (xem báo cáo)
    km = KMeans(k=K, seed=7, maxIter=100).fit(X)
    out = km.transform(X).withColumnRenamed("prediction", "cluster")
    prof = out.groupBy("cluster").agg(*[F.avg(c).alias(c) for c in feats], F.count("*").alias("months"),
                                      F.avg("mkt_next_ret").alias("avg_next_m_ret"))
    # đặt tên cụm theo quy tắc diễn giải kinh tế dựa trên tâm cụm (centroid):
    #   lợi suất tháng thấp nhất -> suy giảm; tỉ lệ mã trên MA200 cao nhất -> tăng trưởng;
    #   trong 2 cụm còn lại: drawdown sâu hơn -> hồi phục từ đáy; còn lại -> đi ngang
    P = {r.cluster: r for r in prof.collect()}
    lab = {}
    c_bear = min(P, key=lambda c: P[c].mkt_mom_1m); lab[c_bear] = "Suy giảm / hoảng loạn"
    rest = [c for c in P if c not in lab]
    c_bull = max(rest, key=lambda c: P[c].pct_above_ma200); lab[c_bull] = "Tăng trưởng / bùng nổ thanh khoản"
    rest = [c for c in P if c not in lab]
    if len(rest) == 2:
        c_rec = min(rest, key=lambda c: P[c].dd); lab[c_rec] = "Hồi phục từ đáy"
        lab[[c for c in rest if c != c_rec][0]] = "Đi ngang / tích luỹ"
    for c in P: lab.setdefault(c, f"Regime {c}")
    rows = [(c, lab[c]) for c in P]
    mp = spark.createDataFrame(rows, "cluster int, regime string")
    save_gold(prof.join(mp, "cluster"), "regime_profile")
    save_gold(out.join(mp, "cluster").select("ym", "vni", "regime", "cluster", *feats, "mkt_next_ret").orderBy("ym"), "market_regime")
    spark.stop()

if __name__ == "__main__":
    main()
