"""Q4 – Backtest chiến lược Momentum 12-1 và Low-Volatility (rebalance tháng, sau chi phí)."""
import plotly.express as px
import streamlit as st
from utils import gold, insight, pct

st.title("📐 Backtest chiến lược")
st.caption("Universe: mã có ADTV ≥ 1 tỷ đồng/phiên, ≥ 250 phiên lịch sử. Chia 5 nhóm mỗi cuối tháng, nắm giữ 1 tháng, đồng tỉ trọng, chi phí 0,3%/chiều.")
sm, ss = gold("strategy_monthly"), gold("strategy_stats")
strats = st.multiselect("Chiến lược", ss.strategy.tolist(), default=["VN-Index", "Momentum Q5", "Momentum Q1", "Low-Vol Q1", "Universe EW"])
start = st.select_slider("Bắt đầu từ", options=sorted(sm.period.unique()), value=sorted(sm.period.unique())[0])
d = sm[sm.strategy.isin(strats) & (sm.period >= start)].copy()
d["equity_rb"] = d.groupby("strategy").net_ret.transform(lambda s: (1 + s).cumprod())
f = px.line(d, x="period", y="equity_rb", color="strategy", labels={"equity_rb": "Giá trị (1 đồng ban đầu)", "period": ""})
f.update_layout(height=430, legend_title=None); st.plotly_chart(f, use_container_width=True)
def stats(g):
    import numpy as np
    r = g.net_ret; eq = (1 + r).cumprod(); n = len(r)
    cagr = eq.iloc[-1] ** (12 / n) - 1; vol = r.std() * np.sqrt(12)
    return {"CAGR": cagr, "Vol": vol, "Sharpe": (cagr - .03) / vol, "MaxDD": (eq / eq.cummax() - 1).min(), "Tháng": n}
import pandas as pd
t = pd.DataFrame({k: stats(g) for k, g in d.groupby("strategy")}).T
st.dataframe(t.style.format({"CAGR": "{:.1%}", "Vol": "{:.1%}", "Sharpe": "{:.2f}", "MaxDD": "{:.1%}", "Tháng": "{:.0f}"}), use_container_width=True)
f2 = px.line(d, x="period", y="drawdown", color="strategy"); f2.update_layout(height=300, yaxis_tickformat=".0%", legend_title=None)
st.subheader("Drawdown"); st.plotly_chart(f2, use_container_width=True)
st.subheader("Lợi suất theo năm")
d["year"] = d.period.str[:4]
y = d.groupby(["year", "strategy"]).net_ret.apply(lambda s: (1 + s).prod() - 1).reset_index()
f3 = px.bar(y, x="year", y="net_ret", color="strategy", barmode="group"); f3.update_layout(height=350, yaxis_tickformat=".0%")
st.plotly_chart(f3, use_container_width=True)
insight("Momentum có tính đơn điệu yếu (Q5 > Q1 ≈ 5%/năm) nhưng sau phí cả Q5 và Universe EW đều thua VN-Index (chỉ số bị dẫn dắt bởi vốn hoá lớn như VIC/VHM, ngân hàng). "
        "Low-Vol Q1 có MaxDD và beta thấp nhất (beta ≈ 0,6) → phù hợp nhà đầu tư ưu tiên bảo toàn vốn. **Tránh nhóm Momentum Q1 (mã giảm mạnh 12 tháng)** – CAGR ≈ 1,5%/năm.")
