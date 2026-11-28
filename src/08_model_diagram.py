"""Vẽ sơ đồ star schema cho BI (bi/powerbi/model_diagram.png)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import pandas as pd
from config.config import ROOT, BI_DIR
T = {"dim_date": (1.6, 5.6, "#6C5CE7"), "dim_ticker": (8.0, 5.6, "#6C5CE7"), "dim_sector": (12.8, 5.6, "#6C5CE7"),
     "fact_market_daily": (0, 0.3, "#0B3D91"), "fact_sector_daily": (3.25, 0.3, "#0B3D91"), "fact_ticker_month": (6.5, 0.3, "#0B3D91"),
     "kpi_ticker": (9.75, 0.3, "#0E9F9A"), "kpi_sector": (13.0, 0.3, "#0E9F9A"), "sector_year": (16.25, 0.3, "#0E9F9A"),
     "fact_strategy_monthly": (16.6, 5.6, "#F28C28")}
fig, ax = plt.subplots(figsize=(15, 9)); ax.set_xlim(-0.3, 19.8); ax.set_ylim(-0.2, 10.2); ax.axis("off")
pos = {}
for n, (x, y, c) in T.items():
    cols = list(pd.read_csv(BI_DIR / f"{n}.csv", nrows=1).columns)[:7]
    h = 0.42 * (len(cols) + 1) + .1
    ax.add_patch(FancyBboxPatch((x, y), 3.0, h, boxstyle="round,pad=0.02", fc="white", ec=c, lw=2))
    ax.add_patch(FancyBboxPatch((x, y + h - .42), 3.0, .42, boxstyle="round,pad=0.02", fc=c, ec=c))
    ax.text(x + 1.5, y + h - .21, n, ha="center", va="center", color="white", weight="bold", fontsize=9)
    for i, cname in enumerate(cols):
        ax.text(x + .12, y + h - .65 - i * .42, cname, fontsize=7.5, va="center")
    pos[n] = (x + 1.5, y, y + h)
def link(a, b):
    xa, _, ya = pos[b]; xb, yb0, yb1 = pos[a]
    ax.annotate("", (xa, ya), (xb, yb0), arrowprops=dict(arrowstyle="-|>", color="#555", lw=1.2))
for a, b in [("dim_date", "fact_market_daily"), ("dim_date", "fact_sector_daily"), ("dim_ticker", "fact_ticker_month"),
             ("dim_ticker", "kpi_ticker"), ("dim_sector", "kpi_sector"), ("dim_sector", "sector_year"), ("dim_sector", "fact_sector_daily")]:
    link(a, b)
ax.annotate("", (pos["dim_ticker"][0] + 1.5, pos["dim_ticker"][2] - .5), (pos["dim_sector"][0] - 1.5, pos["dim_sector"][2] - .5),
            arrowprops=dict(arrowstyle="-|>", color="#555", lw=1.2, ls="--"))
ax.text(18.1, 5.3, "(bảng độc lập – backtest)", ha="center", fontsize=8, color="#F28C28")
ax.text(9.7, 9.9, "Star schema cho Tableau / Power BI (data/bi) – mũi tên: 1 → nhiều", ha="center", fontsize=13, weight="bold", color="#0B3D91")
for p in [ROOT / "bi" / "powerbi" / "model_diagram.png", ROOT / "docs" / "figures" / "f23_star_schema.png"]:
    fig.savefig(p, dpi=150, bbox_inches="tight")
print("ok")
