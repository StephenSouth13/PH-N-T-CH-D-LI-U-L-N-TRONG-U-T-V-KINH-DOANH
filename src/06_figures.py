"""
BƯỚC 6 – XUẤT HÌNH ẢNH CHO BÁO CÁO/SLIDE (đọc bảng GOLD đã tính bằng Spark; chỉ vẽ, không tính lại KPI)
"""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt, matplotlib.dates as mdates, seaborn as sns
import pyarrow.parquet as pq
from config.config import GOLD_DIR, SILVER_DIR, ROOT

OUT = ROOT / "docs" / "figures"; OUT.mkdir(parents=True, exist_ok=True)
G = lambda n: pd.read_csv(GOLD_DIR / "csv" / f"{n}.csv")
NAVY, TEAL, ORANGE, RED, GREY = "#0B3D91", "#0E9F9A", "#F28C28", "#D7263D", "#8A8F98"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titleweight": "bold", "axes.titlesize": 12, "figure.dpi": 110, "savefig.dpi": 160,
                     "axes.grid": True, "grid.alpha": .25})
def save(fig, name):
    fig.tight_layout(); fig.savefig(OUT / f"{name}.png", bbox_inches="tight"); plt.close(fig); print("fig", name)
pct = matplotlib.ticker.PercentFormatter(1.0)

def main():
    md = G("market_daily"); md["date"] = pd.to_datetime(md["date"])
    # 1. chỉ số
    fig, ax = plt.subplots(2, 1, figsize=(10, 6), sharex=True, gridspec_kw={"height_ratios": [2.2, 1]})
    for c, col in [("VNINDEX", NAVY), ("VN30", TEAL), ("HNX", ORANGE)]:
        s = md.set_index("date")[c].dropna(); ax[0].plot(s.index, s / s.iloc[0] * 100, label=c, color=col, lw=1.3)
    ax[0].set_title("Chỉ số VN-Index, VN30, HNX (chuẩn hoá = 100 tại ngày đầu có dữ liệu)"); ax[0].legend()
    ax[1].fill_between(md["date"], md["vnindex_dd"], 0, color=RED, alpha=.35); ax[1].set_title("Drawdown của VN-Index"); ax[1].yaxis.set_major_formatter(pct)
    save(fig, "f01_indices")
    # 2. thanh khoản
    fig, ax = plt.subplots(figsize=(10, 3.8))
    ax.plot(md["date"], md["value_bn_ma20"] / 1000, color=NAVY); ax.set_ylabel("nghìn tỷ đồng/phiên")
    ax.set_title("Giá trị giao dịch khớp lệnh HOSE+HNX (trung bình trượt 20 phiên)")
    ax2 = ax.twinx(); ax2.plot(md["date"], md["n_traded"], color=GREY, lw=.6, alpha=.6); ax2.set_ylabel("số mã có giao dịch"); ax2.grid(False)
    save(fig, "f02_liquidity")
    lm = G("liquidity_monthly"); lm["d"] = pd.to_datetime(lm["ym"])
    fig, ax = plt.subplots(figsize=(10, 3.6))
    ax.plot(lm["d"], lm["top10_share"], color=RED, label="Top 10 mã"); ax.plot(lm["d"], lm["top30_share"], color=NAVY, label="Top 30 mã")
    ax.yaxis.set_major_formatter(pct); ax.legend(); ax.set_title("Mức độ tập trung thanh khoản: tỉ trọng giá trị GD của top 10/30 mã")
    save(fig, "f03_concentration")
    # 4. phân phối lợi suất
    t = pq.read_table(SILVER_DIR / "prices", columns=["ret", "ret_clean", "exchange"]).to_pandas().dropna()
    fig, ax = plt.subplots(1, 2, figsize=(10, 3.6))
    ax[0].hist(t["ret"].clip(-.5, .5), bins=200, color=GREY); ax[0].set_yscale("log"); ax[0].set_title("Lợi suất ngày THÔ (log scale)")
    ax[1].hist(t["ret_clean"], bins=120, color=TEAL); ax[1].set_yscale("log"); ax[1].set_title("Sau xử lý outlier (winsorize theo biên độ)")
    for a in ax: a.xaxis.set_major_formatter(pct)
    save(fig, "f04_return_dist")
    # 5. chỉ số ngành
    sd = G("sector_daily"); sd["date"] = pd.to_datetime(sd["date"])
    sk = G("sector_kpi").sort_values("sharpe", ascending=False)
    piv = sd.pivot(index="date", columns="sector_vi", values="idx_ew")
    fig, ax = plt.subplots(figsize=(10, 5))
    top = sk.sector_vi.head(5).tolist(); bot = sk[sk.avg_n_stocks >= 3].sector_vi.tail(3).tolist()
    keep = set(sk[sk.avg_n_stocks >= 3].sector_vi)
    for c in piv.columns:
        if c not in keep: continue
        if c in top: ax.plot(piv.index, piv[c], lw=1.6, label=c)
        elif c in bot: ax.plot(piv.index, piv[c], lw=1.2, ls="--", label=c)
        else: ax.plot(piv.index, piv[c], lw=.5, color="#cccccc")
    ax.set_yscale("log"); ax.set_title("Chỉ số ngành đồng tỉ trọng (base 100) – nổi bật 5 ngành Sharpe cao nhất & 3 thấp nhất"); ax.legend(ncol=2, fontsize=8)
    save(fig, "f05_sector_index")
    # 6. risk-return
    s2 = sk[sk.avg_n_stocks >= 3]
    fig, ax = plt.subplots(figsize=(9, 5.5))
    sc = ax.scatter(s2.ann_vol, s2.cagr, s=s2.avg_daily_value_bn / s2.avg_daily_value_bn.max() * 1200 + 30, c=s2.sharpe, cmap="RdYlGn", edgecolor="k", alpha=.85)
    for _, r in s2.iterrows(): ax.annotate(r.sector_vi, (r.ann_vol, r.cagr), fontsize=8, xytext=(4, 4), textcoords="offset points")
    ax.axhline(0.03, color=GREY, ls=":", lw=1); ax.text(s2.ann_vol.min(), 0.033, "lãi suất phi rủi ro 3%", fontsize=8, color=GREY)
    ax.xaxis.set_major_formatter(pct); ax.yaxis.set_major_formatter(pct); plt.colorbar(sc, label="Sharpe")
    ax.set_xlabel("Biến động năm hoá"); ax.set_ylabel("CAGR"); ax.set_title("Lợi suất – rủi ro theo ngành 2015–2026 (kích thước = thanh khoản)")
    save(fig, "f06_risk_return")
    # 7. sharpe & mdd
    fig, ax = plt.subplots(1, 2, figsize=(11, 5), sharey=True)
    s3 = s2.sort_values("sharpe")
    ax[0].barh(s3.sector_vi, s3.sharpe, color=[TEAL if v > 0 else RED for v in s3.sharpe]); ax[0].set_title("Sharpe ratio")
    ax[1].barh(s3.sector_vi, s3.max_drawdown, color=ORANGE); ax[1].set_title("Max drawdown"); ax[1].xaxis.set_major_formatter(pct)
    save(fig, "f07_sector_sharpe_mdd")
    # 8. heatmap năm
    sy = G("sector_year"); sy = sy[sy.sector_vi.isin(s2.sector_vi)]
    hm = sy.pivot(index="sector_vi", columns="year", values="ret").loc[s2.sector_vi]
    fig, ax = plt.subplots(figsize=(11, 6))
    sns.heatmap(hm, annot=True, fmt=".0%", cmap="RdYlGn", center=0, vmin=-.6, vmax=.9, ax=ax, cbar_kws={"format": pct}, annot_kws={"size": 7})
    ax.set_title("Lợi suất năm theo ngành – bản đồ luân chuyển ngành (2026 tính đến 27/11)"); ax.set_xlabel(""); ax.set_ylabel("")
    save(fig, "f08_sector_heatmap")
    rp = G("sector_rank_persistence")
    fig, ax = plt.subplots(figsize=(9, 3.4))
    ax.bar(rp.year.astype(str) + "→" + (rp.year + 1).astype(str), rp.rank_corr_next_year, color=[TEAL if v > 0 else RED for v in rp.rank_corr_next_year])
    ax.set_title("Tương quan thứ hạng ngành năm t với năm t+1 (Spearman-like)"); ax.axhline(0, color="k", lw=.6); plt.xticks(rotation=30)
    save(fig, "f09_rank_persistence")
    # 10. tương quan
    cr = G("sector_corr"); full = cr[cr.period == "Toàn kỳ"].pivot(index="sector_a", columns="sector_b", values="corr")
    keep = [x for x in s2.sector_vi if x in full.index]; full = full.loc[keep, keep]
    fig, ax = plt.subplots(figsize=(10, 8))
    sns.heatmap(full, cmap="coolwarm", vmin=0, vmax=1, annot=True, fmt=".2f", annot_kws={"size": 6}, ax=ax)
    ax.set_title("Ma trận tương quan lợi suất ngày giữa các ngành (2015–2026)"); ax.set_xlabel(""); ax.set_ylabel("")
    save(fig, "f10_corr_matrix")
    cs = G("sector_corr_summary")
    order = ["Bình thường", "Toàn kỳ", "2018 điều chỉnh", "2020 COVID-19", "2022 thắt chặt"]
    cs = cs.set_index("period").loc[order].reset_index()
    fig, ax = plt.subplots(figsize=(8, 3.6))
    ax.bar(cs.period, cs.avg_pairwise_corr, color=[TEAL, NAVY, ORANGE, RED, RED])
    for i, v in enumerate(cs.avg_pairwise_corr): ax.text(i, v + .01, f"{v:.2f}", ha="center")
    ax.set_ylim(0, .9); ax.set_title("Tương quan trung bình giữa các cặp ngành: bình thường vs khủng hoảng")
    save(fig, "f11_corr_by_period")
    cc = G("sector_crisis"); cc = cc[cc.sector_vi.isin(s2.sector_vi)]
    p = cc.pivot(index="sector_vi", columns="period", values="sector_ret")
    p = p.loc[p.mean(axis=1).sort_values().index]
    fig, ax = plt.subplots(figsize=(10, 6)); p.plot.barh(ax=ax, color=[ORANGE, RED, NAVY], width=.8)
    for per, col in zip(p.columns, [ORANGE, RED, NAVY]):
        ax.axvline(cc[cc.period == per].vnindex_ret.iloc[0], color=col, ls="--", lw=1)
    ax.xaxis.set_major_formatter(pct); ax.set_title("Mức giảm của từng ngành trong 3 giai đoạn khủng hoảng (vạch đứt = VN-Index)")
    save(fig, "f12_crisis")
    # 13. thanh khoản – lợi suất
    lq = G("liquidity_quintile")
    fig, ax = plt.subplots(1, 2, figsize=(10, 3.6))
    ax[0].bar(lq.liq_q.astype(str), lq.avg_next_m_ret, color=NAVY); ax[0].set_title("TB lợi suất tháng sau theo nhóm thanh khoản")
    ax[0].yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=1)); ax[0].set_xlabel("Q1 = kém thanh khoản nhất")
    ax[1].bar(lq.liq_q.astype(str), lq.hit_rate, color=TEAL); ax[1].set_ylim(.4, .55); ax[1].set_title("Tỉ lệ tháng tăng (hit rate)"); ax[1].yaxis.set_major_formatter(pct)
    save(fig, "f13_liquidity_premium")
    ls = G("liquidity_sector_year"); ls = ls[ls.sector_vi.isin(s2.sector_vi.head(19))]
    pv = ls.pivot(index="year", columns="sector_vi", values="share").fillna(0)
    pv = pv[pv.mean().sort_values(ascending=False).index]
    fig, ax = plt.subplots(figsize=(10, 4.8))
    pv.plot.area(ax=ax, cmap="tab20", lw=0); ax.yaxis.set_major_formatter(pct); ax.legend(fontsize=7, ncol=2, bbox_to_anchor=(1, 1))
    ax.set_title("Cơ cấu giá trị giao dịch theo ngành qua các năm"); ax.set_xlim(pv.index.min(), pv.index.max())
    save(fig, "f14_liquidity_sector")
    # 15. backtest
    sm = G("strategy_monthly"); sm["d"] = pd.to_datetime(sm["period"])
    fig, ax = plt.subplots(figsize=(10, 5))
    cols = {"VN-Index": "k", "Universe EW": GREY, "Momentum Q5": RED, "Momentum Q1": ORANGE, "Low-Vol Q1": TEAL, "Momentum Q3": NAVY}
    for k, c in cols.items():
        s = sm[sm.strategy == k]; ax.plot(s.d, s.equity, color=c, lw=2 if k == "VN-Index" else 1.3, label=k)
    ax.set_title("Đường giá trị danh mục (1 đồng đầu tư, sau chi phí 0,3%/chiều)"); ax.legend()
    save(fig, "f15_equity")
    ss = G("strategy_stats").sort_values("sharpe")
    fig, ax = plt.subplots(1, 3, figsize=(12, 4), sharey=True)
    ax[0].barh(ss.strategy, ss.cagr, color=NAVY); ax[0].set_title("CAGR"); ax[0].xaxis.set_major_formatter(pct)
    ax[1].barh(ss.strategy, ss.sharpe, color=TEAL); ax[1].set_title("Sharpe")
    ax[2].barh(ss.strategy, ss.max_drawdown, color=RED); ax[2].set_title("Max drawdown"); ax[2].xaxis.set_major_formatter(pct)
    save(fig, "f16_strategy_stats")
    # 17-18. ML
    mm = G("ml_model_metrics"); mq = G("ml_quintile_summary"); fi = G("ml_feature_importance").head(12)
    fig, ax = plt.subplots(1, 2, figsize=(11, 3.8))
    ax[0].bar(mm.model.str.replace("Baseline (luôn đoán lớp đa số)", "Baseline"), mm.auc_test, color=[NAVY, TEAL, ORANGE, GREY])
    ax[0].set_ylim(.45, .6); ax[0].set_title("AUC trên tập kiểm tra (2023–2026)"); ax[0].tick_params(axis="x", labelsize=8)
    for i, v in enumerate(mm.auc_test): ax[0].text(i, v + .003, f"{v:.3f}", ha="center")
    ax[1].bar("Q" + mq.p_q.astype(str), mq.cum_ret, color=[RED, ORANGE, GREY, TEAL, NAVY]); ax[1].axhline(mq.vnindex_cum_ret.iloc[0], color="k", ls="--", label="VN-Index")
    ax[1].yaxis.set_major_formatter(pct); ax[1].legend(); ax[1].set_title("Lợi suất tích luỹ theo nhóm xác suất dự báo (test)")
    save(fig, "f17_ml_eval")
    fig, ax = plt.subplots(figsize=(8, 4.2)); f2 = fi.iloc[::-1]
    ax.barh(f2.feature, f2.importance, color=TEAL); ax.set_title("Mức độ quan trọng của đặc trưng (Random Forest)")
    save(fig, "f18_feature_importance")
    rg = G("market_regime"); rg["d"] = pd.to_datetime(rg["ym"])
    colors = {"Suy giảm / hoảng loạn": RED, "Đi ngang / tích luỹ": GREY, "Hồi phục từ đáy": ORANGE, "Tăng trưởng / bùng nổ thanh khoản": TEAL}
    fig, ax = plt.subplots(figsize=(10, 4.2)); ax.plot(rg.d, rg.vni, color="k", lw=1)
    for k, c in colors.items():
        s = rg[rg.regime == k]; ax.scatter(s.d, s.vni, color=c, s=28, label=k, zorder=3)
    ax.legend(fontsize=8); ax.set_title("Chế độ thị trường (K-Means, k=4) trên VN-Index theo tháng")
    save(fig, "f19_regimes")
    sil = G("regime_silhouette")
    fig, ax = plt.subplots(figsize=(5, 3)); ax.plot(sil.k, sil.silhouette, marker="o", color=NAVY); ax.set_xlabel("k"); ax.set_title("Silhouette theo số cụm k")
    save(fig, "f20_silhouette")
    # 21. chất lượng dữ liệu
    qa = json.loads((GOLD_DIR / "quality_report.json").read_text())
    items = {"Trùng khoá (ticker,date)": qa["duplicate_keys"], "Close ngoài [Low,High]": qa["rule_violations"]["close_outside_range"],
             "Outlier lợi suất (winsorize)": qa["outlier_returns"], "Phiên KL = 0": qa["rule_violations"]["zero_volume"],
             "Phiên thiếu (tạm ngừng GD)": qa["missing_sessions"]["missing"]}
    fig, ax = plt.subplots(figsize=(8, 3.2)); ax.barh(list(items), list(items.values()), color=[RED, ORANGE, ORANGE, GREY, NAVY]); ax.set_xscale("log")
    for i, v in enumerate(items.values()): ax.text(v * 1.1, i, f"{v:,}", va="center", fontsize=8)
    ax.set_title(f"Vấn đề chất lượng dữ liệu phát hiện trên {qa['bronze_rows']:,} dòng"); save(fig, "f21_quality")
    # 22. top mã
    tk = G("ticker_kpi"); tk = tk[(tk.liquid) & (tk.n_obs >= 750)].nlargest(15, "sharpe")
    fig, ax = plt.subplots(figsize=(8, 4.5)); t2 = tk.iloc[::-1]
    ax.barh(t2.ticker + " · " + t2.sector_vi, t2.sharpe, color=NAVY); ax.set_title("Top 15 cổ phiếu Sharpe cao nhất (ADTV ≥ 1 tỷ, ≥ 3 năm dữ liệu)")
    save(fig, "f22_top_tickers")

if __name__ == "__main__":
    main()
