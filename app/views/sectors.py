"""Q1 – Hiệu quả & luân chuyển ngành."""
import plotly.express as px
import streamlit as st
from utils import gold, insight, pct

st.title("🏭 Hiệu quả ngành & luân chuyển ngành")
sk, sd, sy, rp = gold("sector_kpi"), gold("sector_daily"), gold("sector_year"), gold("sector_rank_persistence")
min_n = st.sidebar.slider("Số mã TB tối thiểu trong ngành", 1, 10, 3)
sk = sk[sk.avg_n_stocks >= min_n]
secs = st.multiselect("Chọn ngành", sk.sort_values("sharpe", ascending=False).sector_vi.tolist(),
                      default=sk.sort_values("sharpe", ascending=False).sector_vi.head(5).tolist())
d = sd[sd.sector_vi.isin(secs)]
y0, y1 = st.slider("Giai đoạn", 2015, 2026, (2015, 2026))
d = d[d.date.dt.year.between(y0, y1)].copy()
d["idx"] = d.groupby("sector_vi").idx_ew.transform(lambda s: s / s.iloc[0] * 100)
f = px.line(d, x="date", y="idx", color="sector_vi", log_y=True, labels={"idx": "Chỉ số (base 100)", "date": ""})
f.update_layout(height=420, legend_title=None); st.plotly_chart(f, use_container_width=True)
l, r = st.columns([1.2, 1])
with l:
    st.subheader("Lợi suất – rủi ro")
    f2 = px.scatter(sk, x="ann_vol", y="cagr", size="avg_daily_value_bn", color="sharpe", text="sector_vi",
                    color_continuous_scale="RdYlGn", size_max=45)
    f2.update_traces(textposition="top center", textfont_size=9)
    f2.update_layout(height=470, xaxis_tickformat=".0%", yaxis_tickformat=".0%"); st.plotly_chart(f2, use_container_width=True)
with r:
    st.subheader("Bảng KPI ngành")
    st.dataframe(sk.sort_values("sharpe", ascending=False)[["sector_vi", "cagr", "ann_vol", "sharpe", "max_drawdown", "beta", "avg_n_stocks"]]
                 .style.format({"cagr": "{:.1%}", "ann_vol": "{:.1%}", "sharpe": "{:.2f}", "max_drawdown": "{:.1%}", "beta": "{:.2f}", "avg_n_stocks": "{:.0f}"})
                 .background_gradient(subset=["sharpe"], cmap="RdYlGn"), hide_index=True, use_container_width=True, height=470)
st.subheader("Bản đồ luân chuyển ngành theo năm")
mode = st.radio("Hiển thị", ["Lợi suất năm", "Thứ hạng trong năm"], horizontal=True)
h = sy[sy.sector_vi.isin(sk.sector_vi)].pivot(index="sector_vi", columns="year", values="ret" if mode == "Lợi suất năm" else "rank_in_year")
f3 = px.imshow(h, text_auto=".0%" if mode == "Lợi suất năm" else True, aspect="auto",
               color_continuous_scale="RdYlGn" if mode == "Lợi suất năm" else "RdYlGn_r", zmin=-.6 if mode == "Lợi suất năm" else None, zmax=.9 if mode == "Lợi suất năm" else None)
f3.update_layout(height=560); st.plotly_chart(f3, use_container_width=True)
st.bar_chart(rp.set_index("year").rank_corr_next_year, height=220)
best = sk.sort_values("sharpe", ascending=False).iloc[0]
insight(f"{best.sector_vi} có Sharpe cao nhất ({best.sharpe:.2f}) và drawdown thấp hơn nhiều ngành. Tương quan thứ hạng năm t với t+1 dao động từ −0,58 đến +0,72 "
        "(âm trong 2021–2024) → ngành đứng đầu năm nay thường **không** đứng đầu năm sau: nên phân bổ theo rủi ro/định giá thay vì đuổi theo ngành thắng năm trước.")
