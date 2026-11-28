"""
Router của ứng dụng Streamlit – VN Stock Big Data Analytics.
Chạy:  streamlit run app/streamlit_app.py
App ĐỌC output của pipeline PySpark (data/gold/csv, data/bi, data/silver) – không chạy Spark khi demo.
"""
import streamlit as st
from utils import page_setup

page_setup()
pages = [
    st.Page("views/overview.py", title="Tổng quan", icon="🏠", default=True),
    st.Page("views/market.py", title="Thị trường & thanh khoản (Q2)", icon="💧"),
    st.Page("views/sectors.py", title="Hiệu quả ngành (Q1)", icon="🏭"),
    st.Page("views/stocks.py", title="Tra cứu cổ phiếu", icon="🔎"),
    st.Page("views/correlation.py", title="Tương quan & khủng hoảng (Q3)", icon="🧩"),
    st.Page("views/backtest.py", title="Backtest chiến lược (Q4)", icon="📐"),
    st.Page("views/ml.py", title="ML & chế độ thị trường (Q5)", icon="🤖"),
    st.Page("views/pipeline.py", title="Pipeline & chất lượng dữ liệu", icon="⚙️"),
]
st.navigation(pages).run()
