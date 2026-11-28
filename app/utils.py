"""Hàm dùng chung cho Streamlit app: đọc output pipeline PySpark (data/gold, data/bi, data/silver)."""
import os, json
from pathlib import Path
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.getenv("VNSTOCK_DATA_DIR", ROOT / "data"))
GOLD = DATA / "gold" / "csv"
BI = DATA / "bi"
SILVER = DATA / "silver"
COLORS = ["#0B3D91", "#0E9F9A", "#F28C28", "#D7263D", "#6C5CE7", "#8A8F98", "#2D3436", "#00B894"]

@st.cache_data(show_spinner=False)
def gold(name: str) -> pd.DataFrame:
    p = GOLD / f"{name}.csv"
    if not p.exists():
        p = BI / f"{name}.csv"
    df = pd.read_csv(p)
    for c in ("date", "first_date", "last_date", "start_date"):
        if c in df.columns:
            df[c] = pd.to_datetime(df[c])
    return df

@st.cache_data(show_spinner=False)
def bi(name: str) -> pd.DataFrame:
    df = pd.read_csv(BI / f"{name}.csv")
    for c in ("date", "month_date", "period_date"):
        if c in df.columns: df[c] = pd.to_datetime(df[c])
    return df

@st.cache_data(show_spinner=False)
def quality() -> dict:
    return json.loads((DATA / "gold" / "quality_report.json").read_text())

@st.cache_data(show_spinner=False)
def ticker_daily(ticker: str) -> pd.DataFrame | None:
    """Đọc dữ liệu ngày của 1 mã từ Parquet silver (predicate pushdown). Nếu không có (deploy cloud) -> None."""
    p = SILVER / "features"
    if not p.exists():
        return None
    import pyarrow.dataset as ds
    d = ds.dataset(p, format="parquet", partitioning="hive")
    cols = ["date", "open", "high", "low", "close", "volume", "value_bn", "ma20", "ma50", "ma200", "rsi14", "vol20", "drawdown", "beta250"]
    t = d.to_table(filter=ds.field("ticker") == ticker, columns=cols).to_pandas()
    t["date"] = pd.to_datetime(t["date"])
    return t.sort_values("date")

def pct(x, d=1):
    return "–" if pd.isna(x) else f"{x*100:.{d}f}%"

def page_setup():
    """Gọi 1 lần ở router (streamlit_app.py)."""
    st.set_page_config(page_title="VN Stock Big Data | UEH", page_icon="📈", layout="wide")
    st.markdown("""<style>
      .block-container {padding-top: 1.6rem;}
      div[data-testid="stMetric"] {background:#F4F7FB;border:1px solid #E3E8F0;border-radius:10px;padding:10px 14px;}
      .insight {background:#EEF6F6;border-left:4px solid #0E9F9A;padding:10px 14px;border-radius:6px;margin:6px 0 12px 0;}
      .warn {background:#FFF4E5;border-left:4px solid #F28C28;padding:10px 14px;border-radius:6px;}
    </style>""", unsafe_allow_html=True)
    with st.sidebar:
        st.markdown("### 📊 VN Stock Big Data")
        st.caption("HOSE + HNX · 2015 → 27/11/2026 · PySpark pipeline")
        st.caption("Quách Thành Long · UEH · Phân tích dữ liệu lớn trong đầu tư & kinh doanh")

def insight(text: str):
    st.markdown(f"<div class='insight'>💡 {text}</div>", unsafe_allow_html=True)
