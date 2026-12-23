#!/usr/bin/env python3
"""fetch_gold.py - tải nến XAUUSD (vàng giao ngay) công khai (CHỈ ĐỌC) rồi dựng 15m, 1h, 4h, 1d cho chart_calc.py.

HAI NGUỒN (--source, mặc định auto): đã có thông tin đăng nhập Capital.com thì lấy giá của sàn Capital.com (fetch_capital.py), chưa có thì
lấy giá chỉ số Binance. Capital.com lỗi thì báo lỗi, KHÔNG tự đổi sang Binance (mức giá hai nguồn lệch nhau).

NGUỒN binance: GIÁ CHỈ SỐ XAUUSDT của Binance Futures (indexPriceKlines), công khai, không khóa API, không tài khoản. Đây KHÔNG phải giá của
sàn/broker bạn và không phải giá giao dịch được: có thể lệch vài USD (ngày 23/12/2026 thấp hơn hợp đồng tương lai GC=F khoảng 10 USD
và cao hơn PAXGUSDT khoảng 20 USD; chưa đối chiếu được với tick giao ngay). Đối chiếu giá cuối với biểu đồ của bạn trước khi đặt mức.
Dữ liệu chỉ số có từ 10/12/2025 (khoảng một năm).

    python fetch_gold.py --out-dir du_lieu_xau                            # h1.csv, h4.csv, d1.csv (bộ khung vàng: 1d + 4h, vào lệnh 1h)
    python fetch_gold.py --out-dir du_lieu_xau --frames m15,h1,h4         # bộ khung kiểu FX (4h + 1h, vào lệnh 15m)
    python fetch_gold.py --out-dir du_lieu_xau --source binance           # ép dùng giá chỉ số Binance (hoặc capital)
    python fetch_gold.py --out-dir snap --until 2026-12-20T00:00:00Z      # chỉ dùng nến đã đóng trước thời điểm đó, không hậu kiến
    python fetch_gold.py selftest                                         # kiểm tra không cần mạng

Muốn tải VÀ phân tích (kèm lot và hình) bằng một lệnh: analyze_gold.py.

Cách dựng nến:
- Chỉ số vẫn ra nến gần phẳng khi thị trường vàng giao ngay nghỉ, làm EMA và ATR sai, nên BỎ: cuối tuần (thứ Sáu 17:00 đến Chủ nhật
  18:00 giờ New York), giờ nghỉ hằng ngày 17:00-18:00 giờ New York, và cả phiên của ngày 1/1, 25/12, Thứ Sáu Tuần Thánh. Phiên đóng sớm
  (24/12, 31/12, Lễ Tạ ơn...) chưa xử lý.
- Ngày giao dịch mở 17:00 giờ New York (có đổi giờ mùa hè của Mỹ); 4h và 1d gộp từ nến 1h đã lọc, cùng gốc với fetch_fx.py.
- Cột time là thời điểm MỞ nến (mili giây UTC); closed = 1 nếu nến đã đóng tại thời điểm tải (hoặc tại --until); cột source ghi nguồn.
- Không có khối lượng (volume = 0): bộ skill không dùng khối lượng.

Giới hạn và an toàn: chỉ gửi yêu cầu GET tới điểm cuối dữ liệu công khai của Binance (chỉ có mã XAUUSDT, khung và khoảng thời gian,
không có thông tin người dùng). Một số khu vực bị Binance Futures chặn (HTTP 451 hoặc 403): khi đó nhờ người dùng xuất CSV.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:                      # chạy bằng python -I thì thư mục của script không tự vào sys.path
    sys.path.insert(0, HERE)
import fetch_capital  # noqa: E402
import fetch_fx as fx  # noqa: E402

UA = "Mozilla/5.0 (compatible; chart-reader/1.11)"
URL = "https://fapi.binance.com/fapi/v1/indexPriceKlines"
SYMBOL = "XAUUSD"
INDEX_PAIR = "XAUUSDT"
SOURCE_ID = "binance-index-XAUUSDT"          # ghi vào cột source; chart_calc.DATA_SOURCES đổi ra nhãn cho báo cáo và hình
START_TS = int(datetime(2025, 11, 1, tzinfo=timezone.utc).timestamp())   # chỉ số có từ 10/12/2025; hỏi sớm hơn thì trả từ nến đầu
PAGE = 1500                                   # số nến tối đa một yêu cầu
MAX_PAGES = 200
M15_DAYS = 60                                 # nến 15m: 60 ngày gần nhất là đủ cho EMA 89 và hình kế hoạch
STEP = {"1h": 3600, "15m": 900}
DECIMALS = 2
DEFAULT_FRAMES = ("h1", "h4", "d1")          # bộ khung vàng: 1d bối cảnh, 4h chính, 1h vào lệnh


# ---------------------------------------------------------------- giờ thị trường vàng giao ngay

def easter_sunday(year: int) -> date:
    """Chủ nhật Phục Sinh (công thức Gregory ẩn danh), để tính Thứ Sáu Tuần Thánh."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    wd = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * wd) // 451
    month, day = divmod(h + wd - 7 * m + 114, 31)
    return date(year, month, day + 1)


def holidays(year: int) -> set:
    """Ngày giao dịch mà vàng giao ngay nghỉ cả phiên: 1/1, 25/12 và Thứ Sáu Tuần Thánh."""
    return {date(year, 1, 1), date(year, 12, 25), easter_sunday(year) - timedelta(days=2)}


def market_open(ts: int) -> bool:
    """Nến mở lúc ts (giây UTC) có nằm trong giờ vàng giao ngay giao dịch không. Ngày giao dịch bắt đầu 17:00 New York (vàng mở lại
    18:00) nên cộng 7 giờ vào giờ New York để ra ngày của phiên."""
    dt = datetime.fromtimestamp(ts, timezone.utc)
    ny = dt + timedelta(hours=fx.ny_offset(dt))
    if ny.hour == 17:                                          # giờ nghỉ hằng ngày (và 17:00 thứ Sáu trở đi)
        return False
    day = (ny + timedelta(hours=7)).date()
    return day.weekday() < 5 and day not in holidays(day.year)


# ---------------------------------------------------------------- tải và dựng nến

def fetch_page(interval: str, start_ms: int, end_ms: int) -> list:
    """Một yêu cầu GET công khai: nến chỉ số XAUUSDT mở trong [start_ms, end_ms], tối đa PAGE nến."""
    q = urllib.parse.urlencode({"pair": INDEX_PAIR, "interval": interval, "limit": PAGE, "startTime": start_ms, "endTime": end_ms})
    last: Exception | None = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(f"{URL}?{q}", headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=40) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if not isinstance(data, list):
                raise RuntimeError(f"Binance trả về không phải danh sách nến: {str(data)[:200]}")
            return data
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code in (400, 403, 404, 451):
                break                                          # mã sai hoặc khu vực bị chặn: thử lại vô ích
            time.sleep(2.0 * (attempt + 1))                    # 418, 429 hoặc lỗi tạm: chờ rồi thử lại
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            last = exc
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"không tải được nến {interval} của chỉ số {INDEX_PAIR} ({last}); Binance Futures có thể bị chặn ở khu vực của bạn "
                       f"(HTTP 451/403) hoặc đổi điểm cuối: nhờ người dùng xuất CSV XAUUSD (h1, h4, d1)")


def fetch_index(interval: str, start_ts: int, end_ts: int, page=None) -> list:
    """Mọi nến chỉ số mở trong [start_ts, end_ts): [(giây mở, o, h, l, c)], đã sắp xếp và bỏ trùng."""
    page = page or fetch_page
    rows: dict[int, tuple] = {}
    start_ms, end_ms = start_ts * 1000, end_ts * 1000 - 1
    for _ in range(MAX_PAGES):
        if start_ms > end_ms:
            break
        chunk = page(interval, start_ms, end_ms)
        for r in chunk:
            t = int(r[0]) // 1000
            rows[t] = (t, float(r[1]), float(r[2]), float(r[3]), float(r[4]))
        if len(chunk) < PAGE:
            break
        nxt = int(chunk[-1][0]) + 1
        if nxt <= start_ms:                                    # điểm cuối không tiến được thì dừng, đừng lặp vô hạn
            break
        start_ms = nxt
    return [rows[t] for t in sorted(rows)]


def build(h1_rows, m15_rows, frames):
    """Bỏ nến giờ nghỉ rồi dựng các khung cần ghi. Trả về ({khung: [(datetime mở, o, h, l, c)]}, số nến bị bỏ theo nguồn)."""
    out: dict = {}
    dropped = {}
    if h1_rows is not None:
        kept = [r for r in h1_rows if market_open(r[0])]
        dropped["1h"] = (len(h1_rows), len(kept))
        out["h1"] = [(datetime.fromtimestamp(r[0], timezone.utc), *r[1:]) for r in kept]
        out["h4"] = fx.aggregate(kept, "4h")
        out["d1"] = fx.aggregate(kept, "1d")
    if m15_rows is not None:
        kept = [r for r in m15_rows if market_open(r[0])]
        dropped["15m"] = (len(m15_rows), len(kept))
        out["m15"] = [(datetime.fromtimestamp(r[0], timezone.utc), *r[1:]) for r in kept]
    return {f: out[f] for f in frames}, dropped


def complete_before(rows, step: int, cut_ts: int | None):
    """Với --until: chỉ giữ nến ĐÃ ĐÓNG trước mốc (nến đang chạy tại mốc đó mang giá sau mốc, tức hậu kiến)."""
    return rows if cut_ts is None else [r for r in rows if r[0] + step <= cut_ts]


# ---------------------------------------------------------------- chọn nguồn và spread của sàn

def choose_source(requested: str, env=None) -> str:
    """auto: Capital.com nếu đã có thông tin đăng nhập (tệp hoặc biến), không thì chỉ số Binance."""
    if requested != "auto":
        return requested
    return "capital" if fetch_capital.configured(env) else "binance"


def measured_spread(path: str, last: int = 200):
    """Spread trung vị (USD/oz) của các nến đã đóng trong CSV của Capital.com (cột source và spread). Nguồn khác thì None: cột
    spread của nguồn khác (ví dụ xuất từ MT5, tính bằng point) không chắc cùng đơn vị."""
    try:
        with open(path, newline="", encoding="utf-8-sig") as fh:
            rows = list(csv.DictReader(fh))
    except OSError:
        return None
    vals = []
    for r in rows:
        if str(r.get("source") or "").startswith(fetch_capital.SOURCE_PREFIX) and str(r.get("closed", "1")) == "1" and r.get("spread"):
            try:
                vals.append(float(r["spread"]))
            except ValueError:
                pass
    vals = sorted(v for v in vals[-last:] if v >= 0)
    if not vals:
        return None
    n = len(vals)
    return vals[n // 2] if n % 2 else (vals[n // 2 - 1] + vals[n // 2]) / 2


# ---------------------------------------------------------------- tự kiểm tra (không cần mạng)

def selftest() -> int:
    fails = 0

    def check(name: str, ok: bool, detail: str = "") -> None:
        nonlocal fails
        print(("OK   " if ok else "FAIL ") + name + (" | " + detail if detail else ""))
        if not ok:
            fails += 1

    U = lambda *a: int(datetime(*a, tzinfo=timezone.utc).timestamp())  # noqa: E731
    check("Phục Sinh 2025, 2026, 2027 là 20/4, 5/4, 28/3",
          (easter_sunday(2025), easter_sunday(2026), easter_sunday(2027)) == (date(2025, 4, 20), date(2026, 4, 5), date(2027, 3, 28)))
    check("ngày nghỉ cả phiên 2026: 1/1, 3/4 (Thứ Sáu Tuần Thánh), 25/12", holidays(2026) == {date(2026, 1, 1), date(2026, 4, 3), date(2026, 12, 25)})
    # mùa đông (New York = UTC-5): thứ Sáu 18/12/2026 và Chủ nhật 20/12
    check("mùa đông: thứ Sáu 16:00 New York còn mở, 17:00 đóng", market_open(U(2026, 12, 18, 21)) and not market_open(U(2026, 12, 18, 22)))
    check("cuối tuần: thứ Bảy và Chủ nhật trước 18:00 New York đóng; Chủ nhật 18:00 mở",
          not market_open(U(2026, 12, 19, 12)) and not market_open(U(2026, 12, 20, 12)) and not market_open(U(2026, 12, 20, 22))
          and market_open(U(2026, 12, 20, 23)))
    check("giờ nghỉ hằng ngày 17:00-18:00 New York (thứ Hai 21/12)",
          not market_open(U(2026, 12, 21, 22, 30)) and market_open(U(2026, 12, 21, 23)) and market_open(U(2026, 12, 21, 21, 45)))
    # mùa hè (New York = UTC-4): thứ Sáu 17/7/2026
    check("mùa hè: thứ Sáu 16:45 New York (20:45 UTC) còn mở, 21:00 UTC đóng; Chủ nhật 22:00 UTC (18:00 NY) mở",
          market_open(U(2026, 7, 17, 20, 45)) and not market_open(U(2026, 7, 17, 21)) and market_open(U(2026, 7, 19, 22)))
    check("Giáng sinh 2026 (thứ Sáu): tối thứ Năm 24/12 và cả ngày 25/12 đóng; 25/12/2025 (thứ Năm) tối đã mở lại phiên 26/12",
          not market_open(U(2026, 12, 24, 23)) and not market_open(U(2026, 12, 25, 15)) and market_open(U(2025, 12, 25, 23))
          and not market_open(U(2025, 12, 25, 15)))
    check("Thứ Sáu Tuần Thánh 3/4/2026: phiên bắt đầu 18:00 thứ Năm đóng, chiều thứ Năm còn mở",
          not market_open(U(2026, 4, 2, 22)) and market_open(U(2026, 4, 2, 19)))
    # phân trang: điểm cuối giả trả tối đa PAGE nến mỗi lần
    series = [[(U(2026, 3, 2) + 3600 * i) * 1000, "1", "2", "0.5", "1.5", "0"] for i in range(3200)]
    calls = []

    def fake_page(interval, start_ms, end_ms):
        calls.append(start_ms)
        return [r for r in series if start_ms <= r[0] <= end_ms][:PAGE]

    got = fetch_index("1h", U(2026, 3, 1), U(2026, 3, 2) + 3600 * 3200, page=fake_page)
    check("phân trang: 3.200 nến qua 3 yêu cầu, đủ và đúng thứ tự", len(got) == 3200 and len(calls) == 3 and got[0][0] == series[0][0] // 1000
          and all(y[0] - x[0] == 3600 for x, y in zip(got, got[1:])), f"{len(got)} nến, {len(calls)} yêu cầu")
    stuck = fetch_index("1h", U(2026, 3, 1), U(2026, 3, 2) + 3600 * 3200, page=lambda *_: series[:PAGE])
    check("phân trang: điểm cuối không tiến được thì dừng, không lặp vô hạn", len(stuck) == PAGE, str(len(stuck)))
    check("hết dữ liệu (trả rỗng) thì dừng ngay", fetch_index("1h", 0, 10_000, page=lambda *_: []) == [])
    # lọc giờ nghỉ và gộp: từ thứ Sáu 15:00 UTC 18/12 đến thứ Hai 21/12 06:00 UTC (nến chỉ số vẫn ra suốt cuối tuần)
    base = U(2026, 12, 18, 15)
    h1 = [(base + 3600 * i, 100.0 + i, 101.0 + i, 99.0 + i, 100.5 + i) for i in range(64)]
    built, drop = build(h1, None, ("h1", "h4", "d1"))
    open_hours = [datetime.fromtimestamp(r[0].timestamp(), timezone.utc) for r in built["h1"]]
    check("bỏ nến cuối tuần: từ thứ Sáu 22:00 UTC đến Chủ nhật 22:59 UTC không còn nến nào; nến mở lại đầu tiên là Chủ nhật 23:00 UTC",
          not any(datetime(2026, 12, 18, 22, tzinfo=timezone.utc) <= t < datetime(2026, 12, 20, 23, tzinfo=timezone.utc) for t in open_hours)
          and open_hours[7] == datetime(2026, 12, 20, 23, tzinfo=timezone.utc), str(drop))
    d1 = built["d1"]
    check("gộp 1d: ngày FX thứ Sáu đóng ở 22:00 UTC, ngày thứ Hai bắt đầu từ 22:00 UTC Chủ nhật, không có nến thứ Bảy",
          len(d1) == 2 and d1[0][0] == datetime(2026, 12, 17, 22, tzinfo=timezone.utc) and d1[1][0] == datetime(2026, 12, 20, 22, tzinfo=timezone.utc)
          and d1[1][1] == h1[56][1], str([b[0].isoformat() for b in d1]))
    check("gộp 4h: mở lại Chủ nhật 23:00 UTC thuộc nến 4h mở 22:00 UTC",
          any(b[0] == datetime(2026, 12, 20, 22, tzinfo=timezone.utc) and b[1] == h1[56][1] for b in built["h4"]),
          str([b[0].strftime("%d %H") for b in built["h4"]]))
    check("chỉ ghi khung được chọn", list(build(h1, h1[:4], ("m15", "h4"))[0]) == ["m15", "h4"])
    check("--until: bỏ nến chưa đóng tại mốc (không lấy giá sau mốc); không có --until thì giữ cả nến đang chạy",
          len(complete_before(h1, 3600, base + 3 * 3600)) == 3 and len(complete_before(h1, 3600, base + 3 * 3600 + 1800)) == 3
          and len(complete_before(h1, 3600, None)) == 64)
    # CSV có cột source, và chart_calc đọc lại đúng
    import tempfile

    import chart_calc as c
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "h1.csv")
        now = datetime(2026, 12, 18, 21, 30, tzinfo=timezone.utc)
        fx.write_csv(p, built["h1"][:7], timedelta(hours=1), now, DECIMALS, SOURCE_ID)
        with open(p, encoding="utf-8") as fh:
            lines = fh.read().strip().split("\n")
        bars = c.load_ohlcv(p)
        check("write_csv: cột source, 2 số lẻ, nến chưa đóng có closed = 0; load_ohlcv đọc lại được nguồn",
              lines[0].endswith(",closed,source") and lines[1].endswith(f",1,{SOURCE_ID}") and lines[-1].endswith(f",0,{SOURCE_ID}")
              and ",100.00,101.00,99.00,100.50," in lines[1] and bars["source"] == SOURCE_ID and SOURCE_ID in c.DATA_SOURCES)
    with tempfile.TemporaryDirectory() as td:
        env = {"CAPITAL_ENV_FILE": os.path.join(td, "cap.env")}
        before = choose_source("auto", env)
        with open(env["CAPITAL_ENV_FILE"], "w", encoding="utf-8") as fh:
            fh.write("CAPITAL_API_KEY=x\n")
        check("--source auto: chưa có thông tin Capital.com thì binance, có tệp thì capital; chọn tay thì giữ nguyên",
              before == "binance" and choose_source("auto", env) == "capital" and choose_source("binance", env) == "binance"
              and choose_source("capital", {"CAPITAL_ENV_FILE": os.path.join(td, "khong-co")}) == "capital")
        p = os.path.join(td, "h1.csv")
        head = "time,open,high,low,close,volume,closed,source,spread\n"
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(head + "".join(f"{i},1,1,1,1,0,1,capital-com-GOLD-bid,{s}\n" for i, s in enumerate((0.3, 0.9, 0.5)))
                     + "3,1,1,1,1,0,0,capital-com-GOLD-bid,9.9\n")
        q = os.path.join(td, "mt5.csv")
        with open(q, "w", encoding="utf-8") as fh:
            fh.write(head + "0,1,1,1,1,0,1,mt5,35\n")
        check("spread đo được: trung vị các nến đã đóng của Capital.com (0.50); nguồn khác hoặc thiếu tệp thì None",
              measured_spread(p) == 0.5 and measured_spread(q) is None and measured_spread(os.path.join(td, "khong")) is None,
              str(measured_spread(p)))
    print("\nResult:", "ALL PASSED" if fails == 0 else f"{fails} FAILED")
    return 0 if fails == 0 else 1


# ---------------------------------------------------------------- dòng lệnh

def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["selftest"]:
        return selftest()
    ap = argparse.ArgumentParser(prog="fetch_gold.py", description="Tải nến XAUUSD công khai (giá chỉ số XAUUSDT của Binance, chỉ đọc).")
    ap.add_argument("symbol", nargs="?", default=SYMBOL, help="chỉ nhận XAUUSD (mặc định)")
    ap.add_argument("--out-dir", required=True, help="thư mục ghi CSV")
    ap.add_argument("--frames", default=",".join(DEFAULT_FRAMES),
                    help="các khung cần ghi, chọn trong m15,h1,h4,d1 (mặc định h1,h4,d1: bộ khung vàng; m15,h1,h4: bộ khung kiểu FX)")
    ap.add_argument("--until", help="chỉ dùng nến đã đóng đến thời điểm này (ISO, không ghi múi giờ thì là UTC); mặc định là hiện tại")
    ap.add_argument("--limit", type=int, default=600, help="giữ bấy nhiêu nến cuối cho m15 và h1 (0 = giữ hết); h4 và d1 giữ toàn bộ")
    ap.add_argument("--source", choices=("auto", "binance", "capital"), default="auto",
                    help="auto (mặc định): Capital.com nếu đã có thông tin đăng nhập, không thì chỉ số Binance")
    a = ap.parse_args(argv)
    if a.symbol.split(":")[-1].upper().replace("/", "") != SYMBOL:
        print(f"Script này chỉ tải {SYMBOL}; cặp tiền dùng fetch_fx.py, crypto dùng fetch_klines.py.")
        return 1
    try:
        frames = fx.parse_frames(a.frames)
    except ValueError as exc:
        print("Lỗi:", exc)
        return 1
    real_now = int(time.time())
    cut = None
    if a.until:
        try:
            d = datetime.fromisoformat(a.until.replace("Z", "+00:00"))
        except ValueError:
            print(f"Lỗi: --until không đúng định dạng ISO: {a.until}")
            return 1
        d = d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        cut = min(int(d.timestamp()), real_now)
    now_ts = real_now if cut is None else cut
    now = datetime.fromtimestamp(now_ts, timezone.utc)
    if choose_source(a.source) == "capital":
        try:
            return fetch_capital.download(a.out_dir, frames, None if cut is None else now, a.limit)
        except fetch_capital.CapitalError as exc:
            print(f"Lỗi Capital.com: {exc}. Không tự đổi sang nguồn khác vì mức giá sẽ lệch; muốn dùng giá chỉ số Binance thì thêm "
                  f"--source binance (lượt quét: --gold-source binance).")
            return 1
    if a.source == "auto":
        print("(Chưa có thông tin đăng nhập Capital.com nên dùng giá chỉ số Binance; cách thêm: references/capital-com.md.)")
    try:
        h1_rows = m15_rows = None
        if any(f in frames for f in ("h1", "h4", "d1")):
            h1_rows = complete_before(fetch_index("1h", START_TS, now_ts + (0 if cut else 1)), 3600, cut)
            if len(h1_rows) < 200:
                print(f"Quá ít nến 1h ({len(h1_rows)}) trước mốc yêu cầu; chỉ số chỉ có từ 10/12/2025.")
                return 1
        if "m15" in frames:
            m15_rows = complete_before(fetch_index("15m", now_ts - M15_DAYS * 86400, now_ts + (0 if cut else 1)), 900, cut)
            if len(m15_rows) < 200:
                print(f"Quá ít nến 15m ({len(m15_rows)}) trước mốc yêu cầu; chỉ số chỉ có từ 10/12/2025.")
                return 1
    except (RuntimeError, KeyError, IndexError, TypeError, ValueError) as exc:
        print("Lỗi:", exc)
        return 1
    data, dropped = build(h1_rows, m15_rows, frames)
    os.makedirs(a.out_dir, exist_ok=True)
    print(f"{SYMBOL} = GIÁ CHỈ SỐ {INDEX_PAIR} của Binance (công khai, chỉ đọc): KHÔNG phải giá của sàn/broker bạn, có thể lệch vài USD.")
    print("  " + " · ".join(f"nến {k} của chỉ số: {n} → giữ {m} trong giờ vàng giao ngay" for k, (n, m) in dropped.items()))
    unclosed, last_close = [], None
    for f in frames:
        bars = data[f]
        total = len(bars)
        bars = fx.trim_bars(f, bars, a.limit)
        if not bars:
            print(f"{f}: không có nến nào trong giờ giao dịch")
            return 1
        fx.write_csv(os.path.join(a.out_dir, f"{f}.csv"), bars, fx.FRAME_LEN[f], now, DECIMALS, SOURCE_ID)
        done = [b for b in bars if b[0] + fx.FRAME_LEN[f] <= now]
        print(f"{f}: {total} nến ({len(bars)} nến được ghi), {bars[0][0]:%Y-%m-%d %H:%M} đến {bars[-1][0]:%Y-%m-%d %H:%M} UTC")
        unclosed.append(f"{f} {len(bars) - len(done)}")
        if done and f in ("m15", "h1"):                        # giá của khung nhỏ nhất được ghi (frames theo thứ tự m15, h1, h4, d1)
            last_close = last_close or (done[-1][4], done[-1][0] + fx.FRAME_LEN[f])
    print("nến chưa đóng: " + ", ".join(unclosed) + f" (chart_calc.py sẽ bỏ nến chưa đóng); đã ghi vào {a.out_dir}")
    if last_close:
        print(f"giá đóng cửa của nến đã đóng cuối: {last_close[0]:.2f} (đóng lúc {last_close[1]:%Y-%m-%d %H:%M} UTC)")
    if cut is None and not market_open(real_now):
        print("Thị trường vàng giao ngay đang nghỉ (cuối tuần, giờ nghỉ hằng ngày hoặc ngày lễ): dữ liệu là của phiên trước.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
