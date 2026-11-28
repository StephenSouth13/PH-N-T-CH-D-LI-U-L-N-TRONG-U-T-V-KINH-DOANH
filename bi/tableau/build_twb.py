"""
Sinh workbook Tableau đóng gói (.twbx) bằng code từ star-schema CSV trong data/bi/.
- Kết nối text-file (textscan) với ĐƯỜNG DẪN TƯƠNG ĐỐI.
- 3 dashboard: Tổng quan thị trường · Hiệu quả ngành · Chiến lược & cổ phiếu
  (KPI, bộ lọc, 8 worksheet/visual).
Chạy: python bi/tableau/build_twb.py [--version 18.1]
Workbook đã được kiểm tra cấu trúc với XSD chính thức của Tableau (tableau-document-schemas 2026.1).
"""
import argparse, csv, zipfile, shutil
from pathlib import Path
from xml.sax.saxutils import quoteattr as qa, escape

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BI = ROOT / "data" / "bi"

# ------------------------------------------------------------------ datasources
# (id, caption, csv file, {col: (datatype, role, type)} – kiểu được suy từ dữ liệu nếu không khai báo)
DS = [
    ("market", "Thị trường (ngày)", "fact_market_daily.csv"),
    ("secd", "Chỉ số ngành (ngày)", "fact_sector_daily.csv"),
    ("seck", "KPI ngành", "kpi_sector.csv"),
    ("secy", "Ngành theo năm", "sector_year.csv"),
    ("strat", "Chiến lược (tháng)", "fact_strategy_monthly.csv"),
    ("tick", "KPI cổ phiếu", "kpi_ticker.csv"),
]
DIM_INT = {"year", "liq_q", "rank_in_year", "rank_sharpe", "n_days", "n_obs", "months"}

def infer(path: Path):
    with open(path, encoding="utf-8") as f:
        r = csv.reader(f); hdr = next(r); rows = [x for _, x in zip(range(400), r)]
    out = []
    for i, h in enumerate(hdr):
        vals = [row[i] for row in rows if i < len(row) and row[i] != ""]
        def all_(fn):
            try: return all(fn(v) for v in vals) and len(vals) > 0
            except Exception: return False
        if h in ("date", "first_date", "last_date", "start_date", "period_date", "month_date"): dt = "date"
        elif all_(lambda v: v in ("true", "false")): dt = "boolean"
        elif all_(lambda v: str(int(v)) == v): dt = "integer"
        elif all_(lambda v: float(v) is not None): dt = "real"
        else: dt = "string"
        if dt in ("string", "boolean", "date") or h in DIM_INT:
            role, typ = "dimension", ("nominal" if dt in ("string", "boolean") else "ordinal")
        else:
            role, typ = "measure", "quantitative"
        out.append((h, dt, role, typ))
    return out

COLS = {}

def datasource_xml(ds_id, caption, fname, directory):
    cols = infer(BI / fname); COLS[ds_id] = {c[0]: c for c in cols}
    tbl = fname.replace(".csv", "#csv")
    rel_cols = "\n".join(f"            <column datatype='{dt}' name={qa(h)} ordinal='{i}' />" for i, (h, dt, _, _) in enumerate(cols))
    meta = "\n".join(f"""          <metadata-record class='column'>
            <remote-name>{escape(h)}</remote-name>
            <remote-type>{ {'string':129,'integer':20,'real':5,'date':7,'boolean':11}[dt] }</remote-type>
            <local-name>[{escape(h)}]</local-name>
            <parent-name>[{escape(tbl)}]</parent-name>
            <remote-alias>{escape(h)}</remote-alias>
            <ordinal>{i}</ordinal>
            <local-type>{dt}</local-type>
            <aggregation>{'Count' if dt in ('string','boolean','date') else 'Sum'}</aggregation>
            <contains-null>true</contains-null>
          </metadata-record>""" for i, (h, dt, _, _) in enumerate(cols))
    ds_cols = "\n".join(f"      <column datatype='{dt}' name='[{h}]' role='{role}' type='{typ}' />" for h, dt, role, typ in cols)
    return f"""    <datasource caption={qa(caption)} inline='true' name='federated.{ds_id}' version='18.1'>
      <connection class='federated'>
        <named-connections>
          <named-connection caption={qa(fname.replace('.csv',''))} name='textscan.{ds_id}'>
            <connection class='textscan' directory={qa(directory)} filename={qa(fname)} password='' server='' />
          </named-connection>
        </named-connections>
        <relation connection='textscan.{ds_id}' name={qa(fname)} table={qa('[' + tbl + ']')} type='table'>
          <columns character-set='UTF-8' header='yes' locale='en_US' separator=','>
{rel_cols}
          </columns>
        </relation>
        <metadata-records>
{meta}
        </metadata-records>
      </connection>
      <aliases enabled='yes' />
{ds_cols}
      <layout dim-ordering='alphabetic' measure-ordering='alphabetic' show-structure='true' />
    </datasource>"""

# ------------------------------------------------------------------ worksheets
def ci(ds, deriv, col, kind):
    """tên column-instance, ví dụ [sum:value_bn:qk]"""
    pre = {"None": "none", "Sum": "sum", "Avg": "avg", "Day-Trunc": "tdy", "Year": "yr", "Month-Trunc": "tmn", "Attribute": "attr", "Max": "max", "Min": "min"}[deriv]
    return f"[{pre}:{col}:{kind}]"

def ref(ds, inst):
    return f"[federated.{ds}].{inst}"

def worksheet(name, ds, rows, cols, mark, enc=None, filters=None, title=None, sort=None):
    """rows/cols: list of (deriv, col, kind). enc: {'color': (deriv,col,kind), 'size':..., 'text':..., 'label':...}"""
    enc = enc or {}; filters = filters or []
    used = {}
    for d, c, k in list(rows) + list(cols) + list(enc.values()) + [(f[0], f[1], f[2]) for f in filters]:
        used[ci(ds, d, c, k)] = (d, c, k)
    deps_cols = sorted({c for (_, c, _) in used.values()})
    dcol = []
    for c in deps_cols:
        h, dt, role, typ = COLS[ds][c]
        dcol.append(f"            <column datatype='{dt}' name='[{c}]' role='{role}' type='{typ}' />")
    inst = []
    for nm, (d, c, k) in sorted(used.items()):
        t = {"nk": "nominal", "ok": "ordinal", "qk": "quantitative"}[k]
        inst.append(f"            <column-instance column='[{c}]' derivation='{d}' name='{nm}' pivot='key' type='{t}' />")
    fx = []
    for (d, c, k, fclass, extra) in filters:
        r = ref(ds, ci(ds, d, c, k))
        if fclass == "categorical":
            fx.append(f"""          <filter class='categorical' column='{r}' filter-group='{extra}'>
            <groupfilter function='level-members' level='{ci(ds, d, c, k)}' user:ui-enumeration='all' user:ui-marker='enumerate' />
          </filter>""")
        else:  # quantitative range on continuous date / number
            fx.append(f"""          <filter class='quantitative' column='{r}' included-values='in-range' filter-group='{extra}' />""")
    enc_x = "".join(f"<{k.rstrip('0123456789')} column='{ref(ds, ci(ds, *v))}' />" for k, v in enc.items())
    sort_x = ""
    if sort:
        (sd, sc, sk), (md, mc, mk), direction = sort
        sort_x = f"\n          <computed-sort column='{ref(ds, ci(ds, sd, sc, sk))}' direction='{direction}' using='{ref(ds, ci(ds, md, mc, mk))}' />"
    shelf = lambda lst: " / ".join(ref(ds, ci(ds, *x)) for x in lst) if lst else ""
    shelf_x = lambda tag, lst: f"<{tag}>{shelf(lst)}</{tag}>" if lst else f"<{tag} />"
    ttl = f"""
      <layout-options>
        <title>
          <formatted-text>
            <run bold='true' fontsize='12'>{escape(title or name)}</run>
          </formatted-text>
        </title>
      </layout-options>"""
    return f"""    <worksheet name={qa(name)}>{ttl}
      <table>
        <view>
          <datasources>
            <datasource caption={qa(dict((d[0], d[1]) for d in DS)[ds])} name='federated.{ds}' />
          </datasources>
          <datasource-dependencies datasource='federated.{ds}'>
{chr(10).join(dcol)}
{chr(10).join(inst)}
          </datasource-dependencies>
{chr(10).join(fx)}{sort_x}
          <aggregation value='true' />
        </view>
        <style />
        <panes>
          <pane selection-relaxation-option='selection-relaxation-allow'>
            <view>
              <breakdown value='auto' />
            </view>
            <mark class='{mark}' />
            {('<encodings>' + enc_x + '</encodings>') if enc_x else ''}
          </pane>
        </panes>
        {shelf_x('rows', rows)}
        {shelf_x('cols', cols)}
      </table>
      <simple-id uuid='{{{uid(name)}}}' />
    </worksheet>"""

import hashlib, uuid
def uid(s):
    return str(uuid.UUID(hashlib.md5(s.encode()).hexdigest())).upper()

SHEETS = []
def build_sheets():
    S = SHEETS
    yrf = ("None", "year", "ok", "categorical", 1)
    S.append(("KPI thị trường", worksheet("KPI thị trường", "market", [], [], "Text",
              enc={"text": ("Max", "VNINDEX", "qk"), "text2": ("Avg", "value_bn", "qk")}, filters=[yrf],
              title="VN-Index cao nhất & GTGD TB/phiên (tỷ đồng)")))
    S.append(("VN-Index", worksheet("VN-Index", "market", [("Avg", "VNINDEX", "qk")], [("Day-Trunc", "date", "qk")], "Line",
              filters=[yrf], title="Diễn biến VN-Index")))
    S.append(("Thanh khoản", worksheet("Thanh khoản", "market", [("Sum", "value_bn", "qk")], [("Month-Trunc", "date", "qk")], "Bar",
              filters=[yrf], title="Giá trị giao dịch theo tháng (tỷ đồng)")))
    S.append(("Rủi ro – lợi suất ngành", worksheet("Rủi ro – lợi suất ngành", "seck", [("Sum", "cagr", "qk")], [("Sum", "ann_vol", "qk")], "Circle",
              enc={"color": ("Sum", "sharpe", "qk"), "size": ("Sum", "avg_daily_value_bn", "qk"), "text": ("None", "sector_vi", "nk")},
              filters=[("None", "sector_vi", "nk", "categorical", 2)], title="CAGR vs biến động theo ngành (màu = Sharpe)")))
    S.append(("Sharpe ngành", worksheet("Sharpe ngành", "seck", [("None", "sector_vi", "nk")], [("Sum", "sharpe", "qk")], "Bar",
              enc={"color": ("Sum", "sharpe", "qk")}, filters=[("None", "sector_vi", "nk", "categorical", 2)],
              sort=(("None", "sector_vi", "nk"), ("Sum", "sharpe", "qk"), "DESC"), title="Xếp hạng Sharpe ngành")))
    S.append(("Chỉ số ngành", worksheet("Chỉ số ngành", "secd", [("Avg", "idx_ew", "qk")], [("Day-Trunc", "date", "qk")], "Line",
              enc={"color": ("None", "sector_vi", "nk")}, filters=[("None", "sector_vi", "nk", "categorical", 3)],
              title="Chỉ số ngành đồng tỉ trọng (base 100)")))
    S.append(("Luân chuyển ngành", worksheet("Luân chuyển ngành", "secy", [("None", "sector_vi", "nk")], [("None", "year", "ok")], "Square",
              enc={"color": ("Sum", "ret", "qk"), "text": ("Sum", "ret", "qk")}, filters=[("None", "sector_vi", "nk", "categorical", 4)],
              title="Heatmap lợi suất năm theo ngành")))
    S.append(("Đường vốn chiến lược", worksheet("Đường vốn chiến lược", "strat", [("Avg", "equity", "qk")], [("Month-Trunc", "period_date", "qk")], "Line",
              enc={"color": ("None", "strategy", "nk")}, filters=[("None", "strategy", "nk", "categorical", 5)],
              title="Giá trị danh mục (1 đồng, sau phí)")))
    S.append(("Top cổ phiếu", worksheet("Top cổ phiếu", "tick", [("None", "ticker", "nk")], [("Sum", "sharpe", "qk")], "Bar",
              enc={"color": ("None", "sector_vi", "nk")},
              filters=[("None", "exchange", "nk", "categorical", 6), ("None", "sector_vi", "nk", "categorical", 7), ("None", "liquid", "nk", "categorical", 8)],
              sort=(("None", "ticker", "nk"), ("Sum", "sharpe", "qk"), "DESC"), title="Sharpe từng cổ phiếu (lọc sàn/ngành/thanh khoản)")))

# ------------------------------------------------------------------ dashboards
def zone(id_, x, y, w, h, name=None, typ=None, param=None, mode=None):
    a = f"h='{h}' id='{id_}' w='{w}' x='{x}' y='{y}'"
    if name: a = f"{a} name={qa(name)}"
    if typ: a += f" type-v2='{typ}'"
    if param: a += f" param={qa(param)}"
    if mode: a += f" mode='{mode}'"
    return f"            <zone {a} />"

def dashboard(name, title, sheet_zones, filter_zones):
    zs, i = [], 3
    for (sn, x, y, w, h) in sheet_zones:
        zs.append(zone(i, x, y, w, h, name=sn)); i += 1
    for (sn, param, x, y, w, h, mode) in filter_zones:
        zs.append(zone(i, x, y, w, h, name=sn, typ="filter", param=param, mode=mode)); i += 1
    return f"""    <dashboard name={qa(name)}>
      <layout-options>
        <title>
          <formatted-text>
            <run bold='true' fontsize='16'>{escape(title)}</run>
          </formatted-text>
        </title>
      </layout-options>
      <style />
      <size maxheight='900' maxwidth='1500' minheight='900' minwidth='1500' />
      <zones>
        <zone h='100000' id='1' type-v2='layout-basic' w='100000' x='0' y='0'>
          <zone h='100000' id='2' param='vert' type-v2='layout-flow' w='100000' x='0' y='0'>
{chr(10).join(zs)}
          </zone>
        </zone>
      </zones>
      <simple-id uuid='{{{uid(name)}}}' />
    </dashboard>"""

DASH = [
    ("1. Tổng quan thị trường", "Thị trường chứng khoán Việt Nam 2015–2026 – VN-Index & thanh khoản",
     [("KPI thị trường", 0, 0, 78000, 16000), ("VN-Index", 0, 16000, 100000, 44000), ("Thanh khoản", 0, 60000, 100000, 40000)],
     [("VN-Index", "[federated.market].[none:year:ok]", 78000, 0, 22000, 16000, "checkdropdown")]),
    ("2. Hiệu quả ngành", "Q1 – Ngành nào có lợi suất điều chỉnh rủi ro tốt nhất? Luân chuyển ngành",
     [("Rủi ro – lợi suất ngành", 0, 0, 50000, 50000), ("Sharpe ngành", 50000, 0, 32000, 50000), ("Chỉ số ngành", 0, 50000, 50000, 50000), ("Luân chuyển ngành", 50000, 50000, 50000, 50000)],
     [("Sharpe ngành", "[federated.seck].[none:sector_vi:nk]", 82000, 0, 18000, 50000, "checkdropdown")]),
    ("3. Chiến lược & cổ phiếu", "Q4 – Backtest chiến lược & sàng lọc cổ phiếu",
     [("Đường vốn chiến lược", 0, 0, 60000, 100000), ("Top cổ phiếu", 60000, 0, 40000, 70000)],
     [("Đường vốn chiến lược", "[federated.strat].[none:strategy:nk]", 60000, 70000, 13000, 30000, "checklist"),
      ("Top cổ phiếu", "[federated.tick].[none:exchange:nk]", 73000, 70000, 13000, 30000, "checklist"),
      ("Top cổ phiếu", "[federated.tick].[none:sector_vi:nk]", 86000, 70000, 14000, 30000, "checkdropdown")]),
]

def windows():
    out = []
    for n, _ in SHEETS:
        out.append(f"""    <window class='worksheet' name={qa(n)}>
      <cards>
        <edge name='left'>
          <strip size='160'>
            <card type='pages' />
            <card type='filters' />
            <card type='marks' />
          </strip>
        </edge>
        <edge name='top'>
          <strip size='2147483647'>
            <card type='columns' />
          </strip>
          <strip size='2147483647'>
            <card type='rows' />
          </strip>
        </edge>
      </cards>
      <simple-id uuid='{{{uid("w" + n)}}}' />
    </window>""")
    for d in DASH:
        mx = "maximized='true' " if d is DASH[0] else ""
        out.append(f"""    <window class='dashboard' {mx}name={qa(d[0])}>
      <viewpoints />
      <active id='-1' />
      <simple-id uuid='{{{uid("w" + d[0])}}}' />
    </window>""")
    return "\n".join(out)

def build(directory: str, version: str, manifest: bool):
    COLS.clear(); SHEETS.clear()
    dss = "\n".join(datasource_xml(i, c, f, directory) for i, c, f in DS)
    build_sheets()
    expl = "  <explain-data enabled-for-viewer='true' extreme-values-enabled-for-all='true'>\n    <explanation-types />\n  </explain-data>\n" if manifest else ""
    man = "  <document-format-change-manifest>\n    <ManifestByVersion />\n  </document-format-change-manifest>\n" if manifest else ""
    return f"""<?xml version='1.0' encoding='utf-8' ?>
<!-- Sinh tự động bởi bi/tableau/build_twb.py – Nhóm ___ UEH, đề tài cuối kỳ Phân tích dữ liệu lớn -->
<workbook original-version='{version}' source-build='0.0.0 (0000.0.0.0)' source-platform='win' version='{version}' xmlns:user='http://www.tableausoftware.com/xml/user'>
{man}  <preferences>
    <preference name='ui.encoding.shelf.height' value='24' />
    <preference name='ui.shelf.height' value='26' />
  </preferences>
  <datasources>
{dss}
  </datasources>
  <worksheets>
{chr(10).join(s for _, s in SHEETS)}
  </worksheets>
  <dashboards>
{chr(10).join(dashboard(*d) for d in DASH)}
  </dashboards>
  <windows source-height='30'>
{windows()}
  </windows>
{expl}</workbook>
"""

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--version", default="18.1")
    a = ap.parse_args()
    # .twbx đóng gói: workbook + Data/bi/*.csv (đường dẫn tương đối trong gói)
    twb = build("Data/bi", a.version, False)
    with zipfile.ZipFile(HERE / "VN_Stock_Dashboard.twbx", "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("VN_Stock_Dashboard.twb", twb)
        for _, _, f in DS:
            z.write(BI / f, f"Data/bi/{f}")
    print("OK ->", HERE)
