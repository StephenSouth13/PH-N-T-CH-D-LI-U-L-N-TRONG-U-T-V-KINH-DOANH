"""Trang tổng quan (Q1–Q5 tóm tắt)."""
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
from utils import gold, quality, insight, pct, COLORS


st.title("🏠 Tổng quan thị trường chứng khoán Việt Nam 2015–2026")
st.caption("Dữ liệu: 711 mã HOSE + HNX, giá ngày OHLCV (DNSE), danh mục & ngành ICB (Vietcap), đối chiếu VNDirect. Xử lý toàn bộ bằng PySpark.")

qa, md, sk, ss = quality(), gold("market_daily"), gold("sector_kpi"), gold("strategy_stats")
c = st.columns(5)
c[0].metric("Số dòng dữ liệu (silver)", f"{qa['silver_rows']:,}")
c[1].metric("Số mã cổ phiếu", qa["silver_tickers"])
c[2].metric("Số phiên giao dịch", f"{qa['trading_sessions']:,}")
vn = md.dropna(subset=["VNINDEX"])
cagr = (vn.VNINDEX.iloc[-1] / vn.VNINDEX.iloc[0]) ** (365.25 / (vn.date.iloc[-1] - vn.date.iloc[0]).days) - 1
c[3].metric("VN-Index CAGR", pct(cagr), f"{vn.VNINDEX.iloc[-1]:,.0f} điểm")
c[4].metric("Max drawdown VN-Index", pct(vn.vnindex_dd.min()))

yr = st.slider("Khoảng năm", int(md.date.dt.year.min()), int(md.date.dt.year.max()), (2015, 2026))
m = md[(md.date.dt.year >= yr[0]) & (md.date.dt.year <= yr[1])]
fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[.68, .32], vertical_spacing=.04)
fig.add_trace(go.Scatter(x=m.date, y=m.VNINDEX, name="VN-Index", line=dict(color=COLORS[0])), 1, 1)
fig.add_trace(go.Scatter(x=m.date, y=m.vnindex_ma200, name="MA200", line=dict(color=COLORS[2], dash="dot")), 1, 1)
fig.add_trace(go.Bar(x=m.date, y=m.value_bn / 1000, name="GTGD (nghìn tỷ)", marker_color=COLORS[1]), 2, 1)
fig.update_layout(height=520, margin=dict(l=10, r=10, t=30, b=10), legend=dict(orientation="h", y=1.05))
st.plotly_chart(fig, use_container_width=True)

l, r = st.columns(2)
with l:
    st.subheader("Xếp hạng ngành theo Sharpe")
    t = sk[sk.avg_n_stocks >= 3].sort_values("sharpe", ascending=False)[["sector_vi", "cagr", "ann_vol", "sharpe", "max_drawdown"]]
    st.dataframe(t.style.format({"cagr": "{:.1%}", "ann_vol": "{:.1%}", "sharpe": "{:.2f}", "max_drawdown": "{:.1%}"}),
                 hide_index=True, use_container_width=True, height=360)
with r:
    st.subheader("Chiến lược vs VN-Index (2016–2026)")
    st.dataframe(ss[["strategy", "cagr", "ann_vol", "sharpe", "max_drawdown"]].style.format(
        {"cagr": "{:.1%}", "ann_vol": "{:.1%}", "sharpe": "{:.2f}", "max_drawdown": "{:.1%}"}), hide_index=True, use_container_width=True, height=360)

st.subheader("Insight chính")
best = sk[sk.avg_n_stocks >= 3].sort_values("sharpe", ascending=False).iloc[0]
cs = gold("sector_corr_summary").set_index("period").avg_pairwise_corr
insight(f"**Q1 – Ngành:** {best.sector_vi} dẫn đầu về lợi suất điều chỉnh rủi ro (Sharpe {best.sharpe:.2f}, CAGR {pct(best.cagr)}). "
        "Thứ hạng ngành đảo chiều mạnh qua các năm → luân chuyển ngành khó 'đuổi theo' nếu chỉ nhìn năm trước.")
lm = gold("liquidity_monthly")
insight(f"**Q2 – Thanh khoản:** top 10 mã chiếm trung bình {pct(lm.top10_share.mean())} giá trị giao dịch; nhóm kém thanh khoản có lợi suất TB cao hơn "
        "nhưng trung vị ≈ 0 và khó giao dịch thực tế.")
insight(f"**Q3 – Đa dạng hoá:** tương quan TB giữa các ngành tăng từ {cs['Bình thường']:.2f} (bình thường) lên {cs['2022 thắt chặt']:.2f} (2022) – "
        "đa dạng hoá theo ngành mất tác dụng đúng lúc cần nhất.")
insight("**Q4 – Chiến lược:** momentum 12-1 & low-vol sau phí không vượt VN-Index; Low-Vol giảm rủi ro (MDD nhỏ nhất). "
        "**Q5 – ML:** mô hình có tín hiệu yếu (AUC≈0,54) nhưng nhóm xác suất cao nhất vẫn vượt nhóm thấp nhất rõ rệt.")
st.caption("⚠️ Chỉ phục vụ mục đích học thuật, không phải khuyến nghị đầu tư.")
