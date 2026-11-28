"""Q5 – Spark MLlib: dự báo xác suất vượt trung vị & phân cụm chế độ thị trường (K-Means)."""
import plotly.express as px, plotly.graph_objects as go
import streamlit as st
from utils import gold, insight, pct, COLORS

st.title("🤖 Machine Learning & chế độ thị trường")
tab1, tab2 = st.tabs(["Dự báo cổ phiếu (phân loại)", "Chế độ thị trường (K-Means)"])
with tab1:
    mm, mq, fi, ls = gold("ml_model_metrics"), gold("ml_quintile_summary"), gold("ml_feature_importance"), gold("ml_latest_scores")
    st.caption("Nhãn = 1 nếu lợi suất tháng sau > trung vị universe. Train: 2016–12/2022, Test: 01/2023–10/2026 (chia theo thời gian).")
    c = st.columns(3)
    best = mm.dropna(subset=["auc_train"]).sort_values("auc_test").iloc[-1]
    c[0].metric("Mô hình tốt nhất", best.model); c[1].metric("AUC test", f"{best.auc_test:.3f}", f"{best.auc_test-0.5:+.3f} vs ngẫu nhiên")
    c[2].metric("Chênh lệch Q5–Q1 (lũy kế test)", pct(mq.cum_ret.iloc[-1] - mq.cum_ret.iloc[0]))
    l, r = st.columns(2)
    with l:
        st.dataframe(mm.style.format({"auc_train": "{:.3f}", "auc_test": "{:.3f}", "accuracy_test": "{:.3f}"}, na_rep="–"), hide_index=True, use_container_width=True)
        f = px.bar(fi.head(int(st.slider("Số đặc trưng", 5, 25, 12))).iloc[::-1], x="importance", y="feature", orientation="h", color_discrete_sequence=[COLORS[1]])
        f.update_layout(height=380); st.plotly_chart(f, use_container_width=True)
    with r:
        f2 = px.bar(mq, x=mq.p_q.map(lambda q: f"Q{q}"), y="cum_ret", text_auto=".0%", color="cum_ret", color_continuous_scale="RdYlGn", labels={"x": "Nhóm xác suất"})
        f2.add_hline(y=mq.vnindex_cum_ret.iloc[0], line_dash="dash", annotation_text="VN-Index")
        f2.update_layout(height=330, yaxis_tickformat=".0%", coloraxis_showscale=False); st.plotly_chart(f2, use_container_width=True)
        st.markdown("**Top 15 điểm xác suất tháng gần nhất** (tham khảo học thuật)")
        st.dataframe(ls.head(15).style.format({"p": "{:.3f}", "mom_12_1": "{:.2f}", "vol20": "{:.2f}", "rsi14": "{:.2f}"}), hide_index=True, use_container_width=True, height=300)
    insight("AUC ≈ 0,54: khả năng dự báo lợi suất 1 tháng rất yếu – phù hợp giả thuyết thị trường hiệu quả dạng yếu. Tuy vậy, xếp hạng theo xác suất vẫn tạo chênh lệch kinh tế "
            "(Q5 lũy kế +57% vs Q1 −21% trên tập test). Biến động thị trường và biến động/drawdown riêng lẻ là các đặc trưng quan trọng nhất (lưu ý: điểm số là thứ hạng phần trăm trong tháng).")
with tab2:
    rg, rp, sil = gold("market_regime"), gold("regime_profile"), gold("regime_silhouette")
    cmap = {"Suy giảm / hoảng loạn": COLORS[3], "Đi ngang / tích luỹ": COLORS[5], "Hồi phục từ đáy": COLORS[2], "Tăng trưởng / bùng nổ thanh khoản": COLORS[1]}
    fig = go.Figure(go.Scatter(x=rg.ym, y=rg.vni, line=dict(color="black", width=1), name="VN-Index"))
    for k, c in cmap.items():
        s = rg[rg.regime == k]; fig.add_trace(go.Scatter(x=s.ym, y=s.vni, mode="markers", marker=dict(color=c, size=9), name=k))
    fig.update_layout(height=420, legend=dict(orientation="h")); st.plotly_chart(fig, use_container_width=True)
    st.dataframe(rp[["regime", "months", "mkt_mom_1m", "mkt_vol", "breadth", "pct_above_ma200", "dd", "liq_chg", "avg_next_m_ret"]]
                 .style.format({c: "{:.1%}" for c in ["mkt_mom_1m", "mkt_vol", "breadth", "pct_above_ma200", "dd", "liq_chg", "avg_next_m_ret"]}), hide_index=True, use_container_width=True)
    st.line_chart(sil.set_index("k").silhouette, height=200)
    cur = rg.iloc[-1]
    insight(f"Chế độ tháng gần nhất ({cur.ym}): **{cur.regime}**. Sau các tháng 'Suy giảm / hoảng loạn', lợi suất TB tháng kế tiếp lại dương (hiệu ứng hồi phục) – "
            "gợi ý chiến lược giải ngân dần khi thị trường bán tháo thay vì bán đuổi.")
