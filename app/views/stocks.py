"""Tra cứu từng cổ phiếu: giá, MA, RSI, drawdown + bảng KPI có bộ lọc."""
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
from utils import gold, bi, ticker_daily, pct, COLORS

st.title("🔎 Tra cứu cổ phiếu")
tk = gold("ticker_kpi")
c = st.columns(5)
ex = c[0].multiselect("Sàn", ["HSX", "HNX"], default=["HSX", "HNX"])
sec = c[1].multiselect("Ngành", sorted(tk.sector_vi.dropna().unique()))
liq = c[2].number_input("ADTV tối thiểu (tỷ đồng)", 0.0, 500.0, 1.0, 0.5)
yrs = c[3].slider("Số năm dữ liệu tối thiểu", 0, 10, 3)
vn30 = c[4].checkbox("Chỉ rổ VN30")
f = tk[tk.exchange.isin(ex) & (tk.avg_value_bn >= liq) & (tk.n_obs >= yrs * 250)]
if sec: f = f[f.sector_vi.isin(sec)]
if vn30: f = f[f.is_vn30]
st.caption(f"{len(f)} mã thoả điều kiện")
st.dataframe(f.sort_values("sharpe", ascending=False)[["ticker", "exchange", "sector_vi", "cagr", "ann_vol", "sharpe", "max_drawdown", "beta250", "mom_12m", "avg_value_bn", "last_close"]]
             .style.format({"cagr": "{:.1%}", "ann_vol": "{:.1%}", "sharpe": "{:.2f}", "max_drawdown": "{:.1%}", "beta250": "{:.2f}", "mom_12m": "{:.1%}", "avg_value_bn": "{:,.1f}", "last_close": "{:,.2f}"}),
             hide_index=True, use_container_width=True, height=300)
t = st.selectbox("Chọn mã", f.sort_values("avg_value_bn", ascending=False).ticker.tolist() or tk.ticker.tolist())
d = ticker_daily(t)
row = tk[tk.ticker == t].iloc[0]
k = st.columns(5)
k[0].metric("Giá gần nhất (nghìn đ)", f"{row.last_close:,.2f}"); k[1].metric("CAGR", pct(row.cagr)); k[2].metric("Sharpe", f"{row.sharpe:.2f}")
k[3].metric("Max drawdown", pct(row.max_drawdown)); k[4].metric("Beta 250 phiên", f"{row.beta250:.2f}")
if d is not None:
    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, row_heights=[.6, .2, .2], vertical_spacing=.03)
    fig.add_trace(go.Candlestick(x=d.date, open=d.open, high=d.high, low=d.low, close=d.close, name=t), 1, 1)
    for ma, col in [("ma20", COLORS[2]), ("ma50", COLORS[1]), ("ma200", COLORS[3])]:
        fig.add_trace(go.Scatter(x=d.date, y=d[ma], name=ma.upper(), line=dict(color=col, width=1)), 1, 1)
    fig.add_trace(go.Scatter(x=d.date, y=d.rsi14, name="RSI14", line=dict(color=COLORS[4], width=1)), 2, 1)
    fig.add_hline(y=70, line_dash="dot", row=2, col=1); fig.add_hline(y=30, line_dash="dot", row=2, col=1)
    fig.add_trace(go.Scatter(x=d.date, y=d.drawdown, name="Drawdown", fill="tozeroy", line=dict(color=COLORS[3], width=1)), 3, 1)
    fig.update_layout(height=700, xaxis_rangeslider_visible=False, legend=dict(orientation="h"))
    st.plotly_chart(fig, use_container_width=True)
else:
    m = bi("fact_ticker_month"); m = m[m.ticker == t]
    st.info("Bản deploy rút gọn: hiển thị dữ liệu tháng (dữ liệu ngày nằm ở data/silver khi chạy pipeline đầy đủ).")
    st.line_chart(m.set_index("month_date").close)
st.subheader("Lợi suất theo năm")
ty = bi("fact_ticker_year"); ty = ty[ty.ticker == t]
st.bar_chart(ty.set_index("year").ret)
