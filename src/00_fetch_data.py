"""
BƯỚC 0 – THU THẬP DỮ LIỆU (Data acquisition / landing zone)
-----------------------------------------------------------
Tải dữ liệu công khai, lưu NGUYÊN BẢN (raw JSON) vào data/raw/ để Spark xử lý ở bước sau.
Nguồn (truy cập công khai, không cần tài khoản):
  1. Vietcap (trading.vietcap.com.vn)  – danh sách mã niêm yết, sàn, tên DN, mã ngành ICB cấp 2.
  2. Vietcap – danh sách rổ VN30 hiện hành.
  3. DNSE Entrade (services.entrade.com.vn) – giá OHLCV ngày của cổ phiếu & chỉ số (nguồn chính).
  4. VNDirect dchart (dchart-api.vndirect.com.vn) – giá OHLCV rổ VN30 (nguồn thứ 2 để đối chiếu chất lượng).
Chạy:  python src/00_fetch_data.py  [--limit N]   (tôn trọng máy chủ: 4 luồng, nghỉ giữa các request)
"""
import argparse, json, sys, time, datetime as dt
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config.config import RAW_DIR, START_DATE, END_DATE, EXCHANGES, INDICES

UA = {"User-Agent": "Mozilla/5.0 (UEH BigData course project)", "Referer": "https://trading.vietcap.com.vn/"}
DNSE = "https://services.entrade.com.vn/chart-api/v2/ohlcs/{kind}"
VND = "https://dchart-api.vndirect.com.vn/dchart/history"

def ts(d: str, end=False) -> int:
    x = dt.datetime.strptime(d, "%Y-%m-%d").replace(tzinfo=dt.timezone(dt.timedelta(hours=7)))
    return int((x + dt.timedelta(days=1 if end else 0)).timestamp())

def get_json(url, params=None, retries=4):
    for i in range(retries):
        try:
            r = requests.get(url, params=params, headers=UA, timeout=30)
            r.raise_for_status()
            return r.json()
        except Exception as e:  # mạng chập chờn -> thử lại có backoff
            if i == retries - 1:
                print("  FAIL", url, params, e)
                return None
            time.sleep(2 ** i)

def save(obj, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    f, t = ts(START_DATE), ts(END_DATE, end=True)
    meta = {"downloaded_at": dt.datetime.now().isoformat(timespec="seconds"), "start": START_DATE, "end": END_DATE,
            "sources": {"listing": "https://trading.vietcap.com.vn/api/price/symbols/getAll",
                        "vn30": "https://trading.vietcap.com.vn/api/price/symbols/getByGroup?group=VN30",
                        "ohlcv": DNSE, "ohlcv_check": VND}}
    # 1) danh sách mã
    listing = get_json(meta["sources"]["listing"]); save(listing, RAW_DIR / "listing" / "vietcap_symbols.json")
    vn30 = get_json(meta["sources"]["vn30"]); save(vn30, RAW_DIR / "listing" / "vietcap_vn30.json")
    tickers = sorted({x["symbol"] for x in listing if x.get("type") == "STOCK" and x.get("board") in EXCHANGES})
    if a.limit: tickers = tickers[: a.limit]
    print(f"{len(tickers)} mã cổ phiếu trên {EXCHANGES}")
    # 2) chỉ số
    for ix in INDICES:
        j = get_json(DNSE.format(kind="index"), {"from": f, "to": t, "symbol": ix, "resolution": "1D"})
        if j: j["symbol"] = ix; save(j, RAW_DIR / "index" / f"{ix}.json")
    # 3) giá cổ phiếu (song song 4 luồng)
    def job(sym):
        out = RAW_DIR / "ohlcv_dnse" / f"{sym}.json"
        if out.exists(): return sym, -1
        j = get_json(DNSE.format(kind="stock"), {"from": f, "to": t, "symbol": sym, "resolution": "1D"})
        time.sleep(0.15)
        if j and j.get("t"):
            j["symbol"] = sym; save(j, out); return sym, len(j["t"])
        return sym, 0
    n = 0
    with ThreadPoolExecutor(4) as ex:
        for fu in as_completed([ex.submit(job, s) for s in tickers]):
            n += 1
            if n % 100 == 0: print(f"  {n}/{len(tickers)}")
    # 4) nguồn đối chiếu VNDirect cho rổ VN30
    for s in [x["symbol"] for x in (vn30 or [])]:
        out = RAW_DIR / "ohlcv_vnd" / f"{s}.json"
        if out.exists(): continue
        j = get_json(VND, {"resolution": "D", "symbol": s, "from": f, "to": t})
        if j and j.get("t"): j["symbol"] = s; save(j, out)
        time.sleep(0.2)
    save(meta, RAW_DIR / "_download_meta.json")
    print("DONE", meta["downloaded_at"])

if __name__ == "__main__":
    main()
