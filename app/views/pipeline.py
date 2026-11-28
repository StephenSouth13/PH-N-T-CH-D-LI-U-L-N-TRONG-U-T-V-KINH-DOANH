"""Kiến trúc pipeline & báo cáo chất lượng dữ liệu (đọc quality_report.json do PySpark ghi)."""
from pathlib import Path
import pandas as pd
import streamlit as st
from utils import quality, gold, ROOT

st.title("⚙️ Pipeline & chất lượng dữ liệu")
img = ROOT / "docs" / "figures" / "pipeline_architecture.png"
if img.exists(): st.image(str(img), use_container_width=True)
qa = quality()
c = st.columns(4)
c[0].metric("Bronze rows", f"{qa['bronze_rows']:,}"); c[1].metric("Silver rows", f"{qa['silver_rows']:,}")
c[2].metric("Trùng khoá đã loại", f"{qa['duplicate_keys']:,}"); c[3].metric("Outlier đã winsorize", f"{qa['outlier_returns']:,}")
c = st.columns(4)
c[0].metric("Phiên thiếu (tạm ngừng GD)", f"{qa['missing_sessions']['pct']}%"); c[1].metric("Phiên VN-Index bị khuyết ở nguồn", qa["vnindex_missing_sessions"])
x = qa["cross_source_vn30"]; c[2].metric("Khớp giá DNSE vs VNDirect (±0,5%)", f"{x['match_0_5pct']*100:.1f}%"); c[3].metric("Sai số TB tuyệt đối", f"{x['mape']*100:.2f}%")
st.subheader("Chi tiết kiểm tra")
st.json(qa, expanded=False)
st.subheader("Các bảng GOLD (output PySpark)")
files = sorted((ROOT / "data" / "gold" / "csv").glob("*.csv"))
st.dataframe(pd.DataFrame([{"bảng": f.stem, "kích thước (KB)": round(f.stat().st_size / 1024, 1)} for f in files]), hide_index=True)
t = st.selectbox("Xem nhanh bảng", [f.stem for f in files])
st.dataframe(gold(t).head(200), use_container_width=True)
