"""Sinh Power BI Project (PBIP: TMDL semantic model + report) từ star schema data/bi.
Chạy: python bi/powerbi/build_pbip.py [DataFolder]
DataFolder = đường dẫn tuyệt đối tới thư mục data/bi (có dấu \\ cuối) trên máy mở Power BI Desktop.
Mở VN_Stock_Dashboard.pbip bằng Power BI Desktop → Refresh → File › Save as → .pbix
"""
import csv, json, shutil, sys, uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BI = ROOT / "data" / "bi"
OUT = HERE / "pbip"
NAME = "VN_Stock_Dashboard"
DATA_FOLDER = sys.argv[1] if len(sys.argv) > 1 else r"C:\Users\Admin\Downloads\Bao_Kien\Nhom___DeTaiCK_DaoDuyBao_33241026123\data\bi" + "\\"

TABLES = ["dim_date", "dim_ticker", "dim_sector", "fact_market_daily", "fact_sector_daily", "fact_ticker_month",
          "fact_strategy_monthly", "kpi_sector", "kpi_ticker", "sector_year", "market_regime"]
DATE_COLS = {"date", "month_date", "period_date", "first_date", "last_date", "start_date"}
TEXT_COLS = {"ticker", "short_name", "company_name", "exchange", "icb_code2", "sector_vi", "sector_en", "ym", "period",
             "strategy", "regime", "sector_a", "sector_b", "is_vn30", "liquid"}
INT_COLS = {"year", "quarter", "month", "weekday", "cluster", "rank_in_year", "rank_sharpe", "n_days", "n_obs", "m_days", "n_holdings", "n_tickers"}
PCT_COLS = {"ret", "cagr", "ann_vol", "max_drawdown", "drawdown", "vol", "m_ret", "net_ret", "gross_ret", "turnover", "pct_up",
            "pct_above_ma200", "vnindex_dd", "dd_ew", "ret_ew", "mom_12_1", "mom_12m", "current_drawdown", "min_drawdown", "dd",
            "breadth", "liq_chg", "mkt_mom_1m", "mkt_vol", "mkt_next_ret", "excess_vs_avg_sector"}

def tag(): return str(uuid.uuid4())

def coltype(c):
    if c in DATE_COLS: return "dateTime", "type date"
    if c in TEXT_COLS: return "string", "type text"
    if c in INT_COLS: return "int64", "Int64.Type"
    return "double", "type number"

# ---------------------------------------------------------------- measures (DAX) – theo measures.dax
MEASURES = {
 "fact_market_daily": [
  ("VNIndex Last", "CALCULATE ( LASTNONBLANKVALUE ( fact_market_daily[date], MAX ( fact_market_daily[VNINDEX] ) ) )", "#,0.00"),
  ("VNIndex First", "CALCULATE ( FIRSTNONBLANKVALUE ( fact_market_daily[date], MAX ( fact_market_daily[VNINDEX] ) ) )", "#,0.00"),
  ("VNIndex Return %", "DIVIDE ( [VNIndex Last], [VNIndex First] ) - 1", "0.0%"),
  ("VNIndex CAGR %", "VAR d0 = CALCULATE ( MIN ( fact_market_daily[date] ), NOT ISBLANK ( fact_market_daily[VNINDEX] ) )\nVAR d1 = CALCULATE ( MAX ( fact_market_daily[date] ), NOT ISBLANK ( fact_market_daily[VNINDEX] ) )\nRETURN POWER ( DIVIDE ( [VNIndex Last], [VNIndex First] ), DIVIDE ( 365.25, DATEDIFF ( d0, d1, DAY ) ) ) - 1", "0.0%"),
  ("VNIndex Max Drawdown %", "MIN ( fact_market_daily[vnindex_dd] )", "0.0%"),
  ("VN-Index Close", "AVERAGE ( fact_market_daily[VNINDEX] )", "#,0.00"),
  ("VNIndex MA200", "AVERAGE ( fact_market_daily[vnindex_ma200] )", "#,0.00"),
  ("Avg Daily Value (bn VND)", "AVERAGE ( fact_market_daily[value_bn] )", "#,0"),
  ("Total Value (bn VND)", "SUM ( fact_market_daily[value_bn] )", "#,0"),
  ("Breadth % Up", "AVERAGE ( fact_market_daily[pct_up] )", "0.0%"),
  ("% Above MA200", "AVERAGE ( fact_market_daily[pct_above_ma200] )", "0.0%"),
 ],
 "kpi_sector": [
  ("Sector CAGR %", "AVERAGE ( kpi_sector[cagr] )", "0.0%"),
  ("Sector Vol %", "AVERAGE ( kpi_sector[ann_vol] )", "0.0%"),
  ("Sector Sharpe", "AVERAGE ( kpi_sector[sharpe] )", "0.00"),
  ("Sector MaxDD %", "AVERAGE ( kpi_sector[max_drawdown] )", "0.0%"),
  ("Sector Avg Value (bn VND)", "AVERAGE ( kpi_sector[avg_daily_value_bn] )", "#,0"),
  ("Best Sector (Sharpe)", "CALCULATE ( FIRSTNONBLANK ( kpi_sector[sector_vi], 1 ), TOPN ( 1, FILTER ( kpi_sector, kpi_sector[avg_n_stocks] >= 3 ), kpi_sector[sharpe], DESC ) )", None),
 ],
 "sector_year": [
  ("Sector Year Return %", "AVERAGE ( sector_year[ret] )", "0.0%"),
  ("Sector Value (bn VND)", "SUM ( sector_year[value_bn] )", "#,0"),
 ],
 "fact_sector_daily": [("Sector Index", "AVERAGE ( fact_sector_daily[idx_ew] )", "#,0.0")],
 "fact_ticker_month": [
  ("Tickers", "DISTINCTCOUNT ( fact_ticker_month[ticker] )", "#,0"),
  ("Avg Monthly Return %", "AVERAGE ( fact_ticker_month[m_ret] )", "0.00%"),
  ("Value Traded (bn VND)", "SUM ( fact_ticker_month[m_value_bn] )", "#,0"),
  ("Avg ADTV (bn VND)", "AVERAGE ( fact_ticker_month[m_adtv_bn] )", "#,0.00"),
  ("Liquidity Share %", "DIVIDE ( [Value Traded (bn VND)], CALCULATE ( [Value Traded (bn VND)], ALL ( dim_ticker ) ) )", "0.0%"),
  ("Avg Volatility %", "AVERAGE ( fact_ticker_month[vol20] )", "0.0%"),
  ("Avg Beta", "AVERAGE ( fact_ticker_month[beta250] )", "0.00"),
 ],
 "fact_strategy_monthly": [
  ("Strategy Equity", "LASTNONBLANKVALUE ( fact_strategy_monthly[period_date], MAX ( fact_strategy_monthly[equity] ) )", "0.00"),
  ("Strategy CAGR %", "VAR n = COUNTROWS ( fact_strategy_monthly )\nVAR g = PRODUCTX ( fact_strategy_monthly, 1 + fact_strategy_monthly[net_ret] )\nRETURN IF ( n > 0, POWER ( g, DIVIDE ( 12, n ) ) - 1 )", "0.0%"),
  ("Strategy Vol %", "STDEV.S ( fact_strategy_monthly[net_ret] ) * SQRT ( 12 )", "0.0%"),
  ("Strategy Sharpe", "DIVIDE ( [Strategy CAGR %] - 0.03, [Strategy Vol %] )", "0.00"),
  ("Strategy MaxDD %", "MIN ( fact_strategy_monthly[drawdown] )", "0.0%"),
  ("Avg Turnover %", "AVERAGE ( fact_strategy_monthly[turnover] )", "0.0%"),
 ],
 "kpi_ticker": [
  ("Ticker Sharpe", "CALCULATE ( AVERAGE ( kpi_ticker[sharpe] ), kpi_ticker[liquid] = \"true\", kpi_ticker[n_obs] >= 750 )", "0.00"),
  ("Ticker CAGR %", "CALCULATE ( AVERAGE ( kpi_ticker[cagr] ), kpi_ticker[liquid] = \"true\" )", "0.0%"),
  ("Ticker Sharpe Top 15", "VAR s = [Ticker Sharpe]\nVAR r = RANKX ( FILTER ( ALLSELECTED ( dim_ticker[ticker] ), NOT ISBLANK ( [Ticker Sharpe] ) ), [Ticker Sharpe], , DESC )\nRETURN IF ( NOT ISBLANK ( s ) && r <= 15, s )", "0.00"),
  ("Liquid Tickers", "CALCULATE ( COUNTROWS ( kpi_ticker ), kpi_ticker[liquid] = \"true\" )", "#,0"),
 ],
}
RELS = [("fact_ticker_month", "ticker", "dim_ticker", "ticker"), ("kpi_ticker", "ticker", "dim_ticker", "ticker"),
        ("dim_ticker", "sector_vi", "dim_sector", "sector_vi"), ("fact_sector_daily", "sector_vi", "dim_sector", "sector_vi"),
        ("kpi_sector", "sector_vi", "dim_sector", "sector_vi"), ("sector_year", "sector_vi", "dim_sector", "sector_vi"),
        ("fact_market_daily", "date", "dim_date", "date"), ("fact_sector_daily", "date", "dim_date", "date")]

def q(n): return f"'{n}'" if any(ch in n for ch in " %()&-.") else n

def table_tmdl(t):
    cols = next(csv.reader(open(BI / f"{t}.csv", encoding="utf-8")))
    L = [f"table {t}", f"\tlineageTag: {tag()}", ""]
    for name, expr, fmt in MEASURES.get(t, []):
        lines = expr.split("\n")
        if len(lines) == 1:
            L.append(f"\tmeasure {q(name)} = {expr}")
        else:
            L.append(f"\tmeasure {q(name)} =")
            L += [f"\t\t\t{x}" for x in lines]
        if fmt: L.append(f"\t\tformatString: {fmt}")
        L += [f"\t\tlineageTag: {tag()}", ""]
    for c in cols:
        dt, _ = coltype(c)
        L.append(f"\tcolumn {q(c)}")
        L.append(f"\t\tdataType: {dt}")
        if dt == "dateTime": L.append("\t\tformatString: yyyy-mm-dd")
        elif c in PCT_COLS: L.append("\t\tformatString: 0.00%")
        elif dt == "int64": L.append("\t\tformatString: 0")
        L.append(f"\t\tlineageTag: {tag()}")
        L.append(f"\t\tsummarizeBy: {'none' if dt in ('string','dateTime') or c in INT_COLS else 'sum'}")
        L.append(f"\t\tsourceColumn: {c}")
        L += ["", "\t\tannotation SummarizationSetBy = Automatic", ""]
    types = ", ".join('{"%s", %s}' % (c, coltype(c)[1]) for c in cols)
    m = ["let",
         f'    Source = Csv.Document(File.Contents(DataFolder & "{t}.csv"), [Delimiter = ",", Columns = {len(cols)}, Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
         "    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
         f"    Typed = Table.TransformColumnTypes(Promoted, {{{types}}}, \"en-US\")",
         "in", "    Typed"]
    L.append(f"\tpartition {t} = m")
    L.append("\t\tmode: import")
    L.append("\t\tsource =")
    L += [f"\t\t\t\t{x}" for x in m]
    L += ["", "\tannotation PBI_ResultType = Table", ""]
    return "\n".join(L)

def build_model(base):
    d = base / f"{NAME}.SemanticModel"; (d / "definition" / "tables").mkdir(parents=True)
    (d / "definition.pbism").write_text(json.dumps({"version": "4.0", "settings": {}}, indent=2))
    (d / "definition" / "database.tmdl").write_text("database\n\tcompatibilityLevel: 1567\n\n")
    order = json.dumps(["DataFolder"] + TABLES)
    (d / "definition" / "model.tmdl").write_text(
        "model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tsourceQueryCulture: en-US\n"
        "\tdataAccessOptions\n\t\tlegacyRedirects\n\t\treturnErrorValuesAsNull\n\n"
        f"annotation PBI_QueryOrder = {order}\n\nannotation __PBI_TimeIntelligenceEnabled = 0\n\n"
        + "".join(f"ref table {t}\n" for t in TABLES) + "\n")
    esc = DATA_FOLDER.replace('"', '""')
    (d / "definition" / "expressions.tmdl").write_text(
        f'expression DataFolder = "{esc}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n'
        f"\tlineageTag: {tag()}\n\n\tannotation PBI_ResultType = Text\n\n")
    rel = []
    for a, ac, b, bc in RELS:
        rel += [f"relationship {tag()}", f"\tfromColumn: {a}.{ac}", f"\ttoColumn: {b}.{bc}", ""]
    (d / "definition" / "relationships.tmdl").write_text("\n".join(rel) + "\n")
    for t in TABLES:
        (d / "definition" / "tables" / f"{t}.tmdl").write_text(table_tmdl(t) + "\n")

# ---------------------------------------------------------------- report (legacy report.json)
ALIAS = {}
def src(entity):
    return ALIAS.setdefault(entity, "t" + str(len(ALIAS)))

def sel(kind, entity, prop):
    s = src(entity)
    expr = {"SourceRef": {"Source": s}}
    if kind == "m": return {"Measure": {"Expression": expr, "Property": prop}, "Name": f"{entity}.{prop}"}
    return {"Column": {"Expression": expr, "Property": prop}, "Name": f"{entity}.{prop}"}

def L(v): return {"Literal": {"Value": v}}
def lit(v): return {"expr": {"Literal": {"Value": v}}}

def title(text, show=True):
    return {"title": [{"properties": {"show": lit("true" if show else "false"), "text": lit(f"'{text}'"), "fontColor": {"solid": {"color": lit("'#0B3D91'")}}, "fontSize": lit("11D")}}]}

N = [0]
def visual(vtype, x, y, w, h, roles, title_text=None, objects=None, order=None):
    """roles: dict role -> list of (kind, entity, prop)"""
    global ALIAS
    ALIAS = {}
    N[0] += 1
    selects, projections = [], {}
    seen = set()
    for role, items in roles.items():
        projections[role] = []
        for kind, ent, prop in items:
            s = sel(kind, ent, prop)
            if s["Name"] not in seen:
                selects.append(s); seen.add(s["Name"])
            projections[role].append({"queryRef": s["Name"]} | ({"active": True} if vtype == "slicer" else {}))
    pq = {"Version": 2, "From": [{"Name": a, "Entity": e, "Type": 0} for e, a in ALIAS.items()], "Select": selects}
    if order:
        kind, ent, prop, direction = order
        s = sel(kind, ent, prop)
        key = "Measure" if kind == "m" else "Column"
        pq["OrderBy"] = [{"Direction": direction, "Expression": {key: s[key]}}]
        pq["From"] = [{"Name": a, "Entity": e, "Type": 0} for e, a in ALIAS.items()]
    sv = {"visualType": vtype, "projections": projections, "prototypeQuery": pq, "drillFilterOtherVisuals": True}
    if objects: sv["objects"] = objects
    if title_text: sv["vcObjects"] = title(title_text)
    name = f"v{N[0]:03d}{uuid.uuid4().hex[:12]}"
    pos = {"x": x, "y": y, "z": N[0], "width": w, "height": h}
    cfg = {"name": name, "layouts": [{"id": 0, "position": pos}], "singleVisual": sv}
    return {"x": x, "y": y, "z": N[0], "width": w, "height": h, "config": json.dumps(cfg, ensure_ascii=False), "filters": "[]"}

def textbox(text, x, y, w, h, size="17pt", color="#0B3D91", sub=None):
    N[0] += 1
    paras = [{"textRuns": [{"value": text, "textStyle": {"fontWeight": "bold", "fontSize": size, "color": color}}]}]
    if sub: paras.append({"textRuns": [{"value": sub, "textStyle": {"fontSize": "10pt", "color": "#5A6B7B"}}]})
    sv = {"visualType": "textbox", "drillFilterOtherVisuals": True, "objects": {"general": [{"properties": {"paragraphs": paras}}]}}
    cfg = {"name": f"t{N[0]:03d}{uuid.uuid4().hex[:12]}", "layouts": [{"id": 0, "position": {"x": x, "y": y, "z": N[0], "width": w, "height": h}}], "singleVisual": sv}
    return {"x": x, "y": y, "z": N[0], "width": w, "height": h, "config": json.dumps(cfg, ensure_ascii=False), "filters": "[]"}

def slicer(ent, prop, x, y, w, h, mode="Dropdown", ttl=None):
    obj = {"data": [{"properties": {"mode": lit(f"'{mode}'")}}], "header": [{"properties": {"show": lit("false")}}]}
    if mode == "Basic":
        obj["selection"] = [{"properties": {"singleSelect": lit("false")}}]
    return visual("slicer", x, y, w, h, {"Values": [("c", ent, prop)]}, ttl, obj)

def card(ent, meas, x, y, w=230, h=110):
    return visual("card", x, y, w, h, {"Values": [("m", ent, meas)]}, None,
                  {"labels": [{"properties": {"fontSize": lit("24D"), "color": {"solid": {"color": lit("'#0B3D91'")}}}}],
                   "categoryLabels": [{"properties": {"show": lit("true"), "fontSize": lit("10D")}}]})

def heat_objects(meas_ref):
    rule = {"FillRule": {"Input": {"Measure": {"Expression": {"SourceRef": {"Entity": "sector_year"}}, "Property": "Sector Year Return %"}},
            "FillRule": {"linearGradient3": {"min": {"color": L("'#D7263D'")}, "mid": {"color": L("'#FFFFFF'")}, "max": {"color": L("'#0E9F9A'")},
                                             "nullColoringStrategy": {"strategy": L("'asZero'")}}}}}
    return {"values": [{"properties": {"backColor": {"solid": {"color": {"expr": rule}}}},
                        "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": meas_ref}}]}

def build_report(base):
    d = base / f"{NAME}.Report"; rr = d / "StaticResources" / "RegisteredResources"; rr.mkdir(parents=True)
    shutil.copy(HERE / "VNStock_theme.json", rr / "VNStock_theme.json")
    (d / "definition.pbir").write_text(json.dumps({"version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}}, indent=2))
    P1 = [textbox("Tổng quan thị trường chứng khoán Việt Nam 2015–2026", 20, 10, 900, 78, sub="Q2 · Nguồn: pipeline PySpark (data/bi) · VN-Index, thanh khoản và cơ cấu ngành"),
          slicer("dim_date", "year", 960, 10, 300, 70, "Between", "Năm"),
          card("fact_market_daily", "VNIndex Last", 20, 90), card("fact_market_daily", "VNIndex CAGR %", 270, 90),
          card("fact_market_daily", "VNIndex Max Drawdown %", 520, 90), card("fact_market_daily", "Avg Daily Value (bn VND)", 770, 90),
          card("fact_market_daily", "% Above MA200", 1020, 90, 240),
          visual("lineChart", 20, 215, 760, 250, {"Category": [("c", "dim_date", "date")], "Y": [("m", "fact_market_daily", "VN-Index Close"), ("m", "fact_market_daily", "VNIndex MA200")]}, "VN-Index và MA200"),
          visual("clusteredColumnChart", 800, 215, 460, 250, {"Category": [("c", "dim_date", "year")], "Y": [("m", "fact_market_daily", "Avg Daily Value (bn VND)")]}, "Giá trị giao dịch bình quân/phiên theo năm (tỷ đồng)"),
          visual("hundredPercentStackedAreaChart", 20, 480, 1240, 225, {"Category": [("c", "sector_year", "year")], "Series": [("c", "sector_year", "sector_vi")], "Y": [("m", "sector_year", "Sector Value (bn VND)")]}, "Cơ cấu giá trị giao dịch theo ngành (ngành có ≥ 3 mã thanh khoản)")]
    P2 = [textbox("Hiệu quả rủi ro – lợi suất và luân chuyển ngành", 20, 10, 700, 78, sub="Q1, Q3 · Chỉ số ngành đồng tỉ trọng, 04/2015–11/2026"),
          slicer("dim_sector", "sector_vi", 740, 10, 280, 70, "Dropdown", "Ngành"),
          card("kpi_sector", "Best Sector (Sharpe)", 1040, 5, 220, 80),
          visual("scatterChart", 20, 90, 610, 300, {"Category": [("c", "dim_sector", "sector_vi")], "X": [("m", "kpi_sector", "Sector Vol %")], "Y": [("m", "kpi_sector", "Sector CAGR %")], "Size": [("m", "kpi_sector", "Sector Avg Value (bn VND)")]}, "Bản đồ lợi suất – rủi ro theo ngành"),
          visual("clusteredBarChart", 650, 90, 610, 300, {"Category": [("c", "dim_sector", "sector_vi")], "Y": [("m", "kpi_sector", "Sector Sharpe")]}, "Sharpe ratio theo ngành", order=("m", "kpi_sector", "Sector Sharpe", 2)),
          visual("pivotTable", 20, 405, 700, 300, {"Rows": [("c", "dim_sector", "sector_vi")], "Columns": [("c", "sector_year", "year")], "Values": [("m", "sector_year", "Sector Year Return %")]}, "Lợi suất năm theo ngành (heatmap)", heat_objects("sector_year.Sector Year Return %") | {"subTotals": [{"properties": {"rowSubtotals": lit("false"), "columnSubtotals": lit("false")}}]}),
          visual("lineChart", 740, 405, 520, 300, {"Category": [("c", "dim_date", "date")], "Series": [("c", "dim_sector", "sector_vi")], "Y": [("m", "fact_sector_daily", "Sector Index")]}, "Chỉ số ngành (base 100)")]
    P3 = [textbox("Chiến lược đầu tư và cổ phiếu", 20, 10, 520, 78, sub="Q4 · Backtest hằng tháng sau phí 0,3%/chiều, 2016–2026"),
          slicer("fact_strategy_monthly", "strategy", 560, 10, 230, 70, "Dropdown", "Chiến lược"),
          slicer("dim_ticker", "exchange", 800, 10, 150, 70, "Dropdown", "Sàn"),
          slicer("dim_sector", "sector_vi", 960, 10, 170, 70, "Dropdown", "Ngành"),
          slicer("dim_ticker", "is_vn30", 1140, 10, 120, 70, "Dropdown", "VN30"),
          visual("lineChart", 20, 90, 760, 330, {"Category": [("c", "fact_strategy_monthly", "period_date")], "Series": [("c", "fact_strategy_monthly", "strategy")], "Y": [("m", "fact_strategy_monthly", "Strategy Equity")]}, "Giá trị danh mục (1 đồng ban đầu, sau phí)"),
          visual("tableEx", 800, 90, 460, 330, {"Values": [("c", "fact_strategy_monthly", "strategy"), ("m", "fact_strategy_monthly", "Strategy CAGR %"), ("m", "fact_strategy_monthly", "Strategy Vol %"),
                                                        ("m", "fact_strategy_monthly", "Strategy Sharpe"), ("m", "fact_strategy_monthly", "Strategy MaxDD %"), ("m", "fact_strategy_monthly", "Avg Turnover %")]}, "Thống kê hiệu quả chiến lược", {"total": [{"properties": {"totals": lit("false")}}]}),
          visual("clusteredBarChart", 20, 435, 760, 270, {"Category": [("c", "dim_ticker", "ticker")], "Y": [("m", "kpi_ticker", "Ticker Sharpe Top 15")]}, "Top 15 cổ phiếu theo Sharpe (ADTV ≥ 1 tỷ, ≥ 3 năm dữ liệu)", order=("m", "kpi_ticker", "Ticker Sharpe Top 15", 2)),
          card("kpi_ticker", "Liquid Tickers", 800, 435, 225, 130), card("fact_ticker_month", "Avg ADTV (bn VND)", 1035, 435, 225, 130),
          card("kpi_ticker", "Ticker CAGR %", 800, 575, 225, 130), card("fact_ticker_month", "Avg Volatility %", 1035, 575, 225, 130)]
    sections = []
    for i, (nm, vis) in enumerate([("Tổng quan thị trường", P1), ("Hiệu quả ngành", P2), ("Chiến lược & cổ phiếu", P3)]):
        sections.append({"name": f"ReportSection{i+1:02d}{uuid.uuid4().hex[:8]}", "displayName": nm, "displayOption": 1, "width": 1280, "height": 720,
                         "config": "{}", "filters": "[]", "ordinal": i, "visualContainers": vis})
    cfg = {"version": "5.43", "themeCollection": {"customTheme": {"name": "VNStock_theme.json", "version": "5.43", "type": 2}},
           "activeSectionIndex": 0, "defaultDrillFilterOtherVisuals": True,
           "settings": {"useNewFilterPaneExperience": True, "allowChangeFilterTypes": True, "useStylableVisualContainerHeader": True, "exportDataMode": 1}}
    rep = {"config": json.dumps(cfg), "layoutOptimization": 0,
           "resourcePackages": [{"resourcePackage": {"name": "RegisteredResources", "type": 1, "items": [{"type": 202, "path": "VNStock_theme.json", "name": "VNStock_theme.json"}], "disabled": False}}],
           "sections": sections, "filters": "[]"}
    (d / "report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")

def main():
    if OUT.exists(): shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    build_model(OUT); build_report(OUT)
    (OUT / f"{NAME}.pbip").write_text(json.dumps({"version": "1.0", "artifacts": [{"report": {"path": f"{NAME}.Report"}}], "settings": {"enableAutoRecovery": True}}, indent=2))
    (OUT / ".gitignore").write_text("**/.pbi/localSettings.json\n**/.pbi/cache.abf\n")
    print("PBIP ->", OUT, "| DataFolder =", DATA_FOLDER)

if __name__ == "__main__":
    main()
