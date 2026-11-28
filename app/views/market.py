"""Q2 – Thanh khoản thị trường: quy mô, độ tập trung, phần bù thanh khoản."""
import plotly.express as px, plotly.graph_objects as go
import streamlit as st
from utils import gold, insight, pct, COLORS

st.title("💧 Thị trường & thanh khoản")
md, lm, lq, ls = gold("market_daily"), gold("liquidity_monthly"), gold("liquidity_quintile"), gold("liquidity_sector_year")
y0, y1 = st.select_slider("Giai đoạn", options=sorted(md.date.dt.year.unique()), value=(2015, 2026))
m = md[md.date.dt.year.between(y0, y1)]
c = st.columns(4)
c[0].metric("GTGD TB/phiên", f"{m.value_bn.mean():,.0f} tỷ")
c[1].metric("Phiên cao nhất", f"{m.value_bn.max():,.0f} tỷ", m.loc[m.value_bn.idxmax(), "date"].strftime("%d/%m/%Y"))
lm2 = lm[lm.ym.str[:4].astype(int).between(y0, y1)]
c[2].metric("Tỉ trọng top 10 mã (TB)", pct(lm2.top10_share.mean()))
c[3].metric("% phiên tăng điểm (breadth TB)", pct(m.pct_up.mean()))

fig = go.Figure()
fig.add_trace(go.Scatter(x=m.date, y=m.value_bn_ma20, name="GTGD MA20 (tỷ đồng)", line=dict(color=COLORS[0])))
fig.add_trace(go.Scatter(x=m.date, y=m.pct_above_ma200 * 100, name="% mã trên MA200", yaxis="y2", line=dict(color=COLORS[2], width=1)))
fig.update_layout(height=380, yaxis2=dict(overlaying="y", side="right", title="%"), legend=dict(orientation="h"), margin=dict(t=30))
st.plotly_chart(fig, use_container_width=True)

l, r = st.columns(2)
with l:
    st.subheader("Độ tập trung thanh khoản")
    f2 = px.line(lm2, x="ym", y=["top10_share", "top30_share"], labels={"value": "tỉ trọng", "ym": ""})
    f2.update_layout(height=330, yaxis_tickformat=".0%", legend_title=None); st.plotly_chart(f2, use_container_width=True)
with r:
    st.subheader("Phần bù thanh khoản (lợi suất tháng sau)")
    metric = st.radio("Thống kê", ["avg_next_m_ret", "median_next_m_ret", "hit_rate"], horizontal=True,
                      format_func={"avg_next_m_ret": "Trung bình", "median_next_m_ret": "Trung vị", "hit_rate": "Tỉ lệ tăng"}.get)
    f3 = px.bar(lq, x=lq.liq_q.map(lambda q: f"Q{q}"), y=metric, color_discrete_sequence=[COLORS[1]], labels={"x": "Nhóm thanh khoản (Q1 thấp nhất)"})
    f3.update_layout(height=290, yaxis_tickformat=".1%"); st.plotly_chart(f3, use_container_width=True)
st.subheader("Cơ cấu thanh khoản theo ngành")
sel = st.multiselect("Năm", sorted(ls.year.unique()), default=[2018, 2021, 2026])
f4 = px.bar(ls[ls.year.isin(sel)].sort_values("share"), x="share", y="sector_vi", color="year", barmode="group", orientation="h")
f4.update_layout(height=560, xaxis_tickformat=".0%", yaxis_title=None); st.plotly_chart(f4, use_container_width=True)
insight("Thanh khoản tăng vọt giai đoạn 2021 (nhà đầu tư cá nhân mới) và 2025–2026; dòng tiền tập trung vào Ngân hàng, Bất động sản, "
        "Dịch vụ tài chính. Nhóm thanh khoản thấp nhất có lợi suất TB cao hơn nhưng trung vị ≈ 0 – phần bù này phần lớn đến từ vài mã tăng đột biến, "
        "không khai thác được với quy mô vốn lớn → **khuyến nghị: chỉ đầu tư mã có ADTV ≥ 1 tỷ đồng/phiên**.")
