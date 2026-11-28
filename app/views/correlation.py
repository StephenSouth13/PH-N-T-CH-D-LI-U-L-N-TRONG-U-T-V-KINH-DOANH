"""Q3 – Tương quan ngành, beta & hiệu quả đa dạng hoá trong khủng hoảng."""
import plotly.express as px
import streamlit as st
from utils import gold, insight, pct

st.title("🧩 Tương quan & khủng hoảng")
cr, cs, cc, sk = gold("sector_corr"), gold("sector_corr_summary"), gold("sector_crisis"), gold("sector_kpi")
keep = sk[sk.avg_n_stocks >= 3].sector_vi
period = st.selectbox("Giai đoạn", ["Toàn kỳ", "Bình thường", "2018 điều chỉnh", "2020 COVID-19", "2022 thắt chặt"])
m = cr[(cr.period == period) & cr.sector_a.isin(keep) & cr.sector_b.isin(keep)].pivot(index="sector_a", columns="sector_b", values="corr")
l, r = st.columns([1.5, 1])
with l:
    f = px.imshow(m, text_auto=".2f", color_continuous_scale="RdBu_r", zmin=-1, zmax=1, aspect="auto")
    f.update_layout(height=620); st.plotly_chart(f, use_container_width=True)
with r:
    st.subheader("Tương quan TB giữa các cặp ngành")
    f2 = px.bar(cs.sort_values("avg_pairwise_corr"), x="period", y="avg_pairwise_corr", text_auto=".2f", color="avg_pairwise_corr", color_continuous_scale="OrRd")
    f2.update_layout(height=300, coloraxis_showscale=False); st.plotly_chart(f2, use_container_width=True)
    st.subheader("Beta ngành so với VN-Index")
    st.dataframe(sk[sk.avg_n_stocks >= 3].sort_values("beta", ascending=False)[["sector_vi", "beta", "corr_mkt"]]
                 .style.format({"beta": "{:.2f}", "corr_mkt": "{:.2f}"}), hide_index=True, use_container_width=True, height=290)
st.subheader("Mức giảm theo ngành trong từng cú sốc")
p = st.radio("Cú sốc", cc.period.unique().tolist(), horizontal=True)
d = cc[(cc.period == p) & cc.sector_vi.isin(keep)].sort_values("sector_ret")
f3 = px.bar(d, x="sector_ret", y="sector_vi", orientation="h", color="beta", color_continuous_scale="Reds", text_auto=".1%")
f3.add_vline(x=d.vnindex_ret.iloc[0], line_dash="dash", annotation_text=f"VN-Index {pct(d.vnindex_ret.iloc[0])}")
f3.update_layout(height=520, xaxis_tickformat=".0%", yaxis_title=None); st.plotly_chart(f3, use_container_width=True)
insight("Tương quan TB giữa các ngành tăng từ ~0,52 lúc bình thường lên ~0,73–0,75 trong COVID-19 và 2022: rủi ro hệ thống chiếm ưu thế, "
        "đa dạng hoá ngành chỉ giảm được một phần rủi ro. Năm 2022 nhóm Xây dựng, Dịch vụ tài chính, Bất động sản (beta > 1,2) giảm 64–69% so với −38% của VN-Index; "
        "Tiện ích, Ngân hàng, Bảo hiểm phòng thủ tốt hơn → **khuyến nghị: kết hợp phòng hộ (tiền mặt/trái phiếu, giảm tỉ trọng ngành beta cao) khi thị trường vào chế độ suy giảm**.")
