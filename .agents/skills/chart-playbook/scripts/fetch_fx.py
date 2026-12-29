#!/usr/bin/env python3
"""fetch_fx.py - tải nến FX công khai (CHỈ ĐỌC) từ Yahoo Finance rồi dựng khung 15m, 1h, 4h (và 1d tùy chọn) cho chart_calc.py.

Binance chỉ có crypto, còn ngoại hối (USDJPY, EURUSD, ...) thì không. Script này lấy nến 1h và 15m từ điểm cuối biểu đồ công
khai của Yahoo Finance (không khóa API, không tài khoản) rồi dựng nến 4h và 1d theo phiên FX.

Bộ khung của FX là 4h (nền), 1h (chính), 15m (vào lệnh); khác bộ khung của crypto (1d, 4h, 1h). Mặc định script ghi đúng ba khung
của FX. Muốn thêm 1d làm bối cảnh xa hơn thì dùng --frames.

    python fetch_fx.py USDJPY --out-dir du_lieu_usdjpy                          # m15.csv, h1.csv, h4.csv
    python fetch_fx.py USDJPY --out-dir du_lieu_usdjpy --frames h1,h4,d1        # chọn khung khác (bộ khung kiểu crypto)
    python fetch_fx.py EURUSD --out-dir snap --until 2026-12-10T00:00:00Z       # tái tạo dữ liệu đúng thời điểm, không dùng hậu kiến
    python fetch_fx.py selftest                                                 # kiểm tra không cần mạng

Cách dựng nến (quan trọng khi đối chiếu với biểu đồ của bạn):
- Ngày FX mở lúc 17:00 giờ New York (có đổi giờ mùa hè của Mỹ), nến 1d kéo dài 24 giờ từ đó.
- Nến 4h bắt đầu ở 17:00, 21:00, 01:00, 05:00, 09:00, 13:00 giờ New York (mùa đông Mỹ: 22:00, 02:00, 06:00, 10:00, 14:00,
  18:00 UTC; mùa hè: 21:00, 01:00, 05:00, 09:00, 13:00, 17:00 UTC). Gốc 17:00 là quy ước phổ biến của các nền tảng FX; mới đối
  chiếu nến 1d với OANDA (EMA khớp tới số lẻ thứ hai), chưa đối chiếu nến 4h, 1h, 15m với sàn nào.
- Nến 1h và 15m lấy thẳng từ Yahoo (không dựng lại); nến 4h và 1d gộp từ nến 1h.
- Cột time là thời điểm MỞ nến theo mili giây UTC; cột closed = 1 nếu nến đã đóng tại thời điểm tải (hoặc tại --until).

Giới hạn và an toàn:
- Chỉ gửi yêu cầu GET tới điểm cuối dữ liệu công khai của Yahoo (chỉ có mã dạng USDJPY=X, khung và khoảng thời gian;
  không có thông tin người dùng). Mã chỉ gồm 6 chữ cái in hoa (cặp tiền, ví dụ EURUSD, GBPJPY). Đã thử với 9 cặp: USDJPY,
  EURUSD, GBPUSD, AUDUSD, USDCAD, USDCHF, NZDUSD, EURJPY, GBPJPY. Vàng, bạc và chỉ số KHÔNG có dưới dạng XAUUSD=X trên điểm
  cuối này (trả 404): vàng XAUUSD dùng fetch_gold.py hoặc analyze_gold.py (giá chỉ số của Binance); bạc và chỉ số thì nhờ người
  dùng xuất CSV.
- Đây là điểm cuối KHÔNG chính thức: có thể đổi, giới hạn tần suất hoặc chặn mà không báo trước. Khi đó nhờ người dùng xuất CSV.
- Yahoo chỉ có nến 1h trong khoảng 730 ngày gần nhất và nến 15m trong 60 ngày gần nhất (hỏi xa hơn thì trả lỗi 422). Vì vậy 4h
  và 1d là do script dựng lại, và KHÔNG tái tạo được thời điểm cũ hơn khoảng 56 ngày cho khung 15m (--until quá xa thì script báo lỗi).
- FX là thị trường phi tập trung: mỗi nguồn có giá hơi khác nhau (thường vài pip), và không có khối lượng (cột volume = 0).
- Mặc định cắt m15.csv và h1.csv còn 600 nến cuối; h4.csv (khung chu kỳ của FX) và d1.csv giữ toàn bộ vì đầu chu kỳ Fibo extension
  có thể cách đây nhiều tháng (chỉ 600 nến 4h thì có lúc ra điểm neo khác). Dùng --limit 0 để giữ hết mọi khung.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

UA = "Mozilla/5.0 (compatible; chart-reader/1.4)"
PAIR_RE = re.compile(r"^[A-Z]{6}$")
MAX_DAYS = 725            # Yahoo chỉ cho khoảng 730 ngày với nến 1h
MAX_DAYS_15M = 59         # Yahoo chỉ cho nến 15m trong 60 ngày gần nhất (xa hơn trả HTTP 422)
MIN_15M_SPAN = 3 * 86400  # cần ít nhất ~3 ngày nến 15m trước --until để EMA 89 có nền (96 nến/ngày, ~200 nến trở lên)
FRAMES = ("m15", "h1", "h4", "d1")                    # thứ tự chuẩn khi ghi và khi in
DEFAULT_FRAMES = ("m15", "h1", "h4")                  # bộ khung FX: 4h nền, 1h chính, 15m vào lệnh
FRAME_LEN = {"m15": timedelta(minutes=15), "h1": timedelta(hours=1), "h4": timedelta(hours=4), "d1": timedelta(days=1)}


# ---------------------------------------------------------------- giờ phiên FX

def _nth_sunday(year: int, month: int, n: int) -> datetime:
    d = datetime(year, month, 1, tzinfo=timezone.utc)
    first = d + timedelta(days=(6 - d.weekday()) % 7)
    return first + timedelta(days=7 * (n - 1))


def ny_offset(dt_utc: datetime) -> int:
    """Chênh lệch giờ New York so với UTC: -4 mùa hè, -5 mùa đông. Mỹ đổi giờ từ Chủ nhật thứ hai của tháng 3 (02:00 giờ
    địa phương = 07:00 UTC) đến Chủ nhật đầu tiên của tháng 11 (02:00 giờ địa phương = 06:00 UTC)."""
    start = _nth_sunday(dt_utc.year, 3, 2).replace(hour=7)
    end = _nth_sunday(dt_utc.year, 11, 1).replace(hour=6)
    return -4 if start <= dt_utc < end else -5


def bucket_start(hour_start: datetime, kind: str) -> datetime:
    """Thời điểm mở (UTC) của nến 4h hoặc 1d chứa nến 1h bắt đầu ở hour_start. Gốc phiên FX = 17:00 New York."""
    off = ny_offset(hour_start)
    fx = hour_start + timedelta(hours=off + 7)          # 17:00 New York trở thành 00:00 của ngày FX
    day0 = fx.replace(hour=0, minute=0, second=0, microsecond=0)
    start_fx = day0 if kind == "1d" else day0 + timedelta(hours=4 * (fx.hour // 4))
    return start_fx - timedelta(hours=off + 7)


def decimals_for(pair: str) -> int:
    """Số chữ số thập phân khi ghi giá: cặp có JPY quy ước 3 (0.001), còn lại 5 (0.00001)."""
    return 3 if pair.endswith("JPY") or pair.startswith("JPY") else 5


# ---------------------------------------------------------------- tải và dựng nến

def fetch_chart(pair: str, interval: str, days: int, now_ts: int) -> dict:
    """Một yêu cầu GET tới điểm cuối biểu đồ công khai của Yahoo: interval là 1h hoặc 15m; chỉ gửi mã và khoảng thời gian."""
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{pair}=X"
           f"?interval={interval}&period1={now_ts - days * 86400}&period2={now_ts}&includePrePost=false")
    last: Exception | None = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=40) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code in (404, 400, 422):
                break                                         # mã không có hoặc khoảng thời gian không được phép: thử lại cũng vô ích
            time.sleep(2.0 * (attempt + 1))                   # 429 hoặc lỗi tạm: chờ rồi thử lại
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            last = exc
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"không tải được dữ liệu {interval} ({last}); Yahoo có thể đã chặn hoặc giới hạn tần suất, "
                       f"hãy nhờ người dùng xuất CSV")


def fetch_hourly(pair: str, days: int, now_ts: int) -> dict:
    return fetch_chart(pair, "1h", days, now_ts)


def bar_rows(payload: dict, step: int):
    """Trả về (các nến [(thời điểm_mở_epoch, o, h, l, c)] đã sắp xếp, meta), mỗi nến dài `step` giây (3600 cho 1h, 900 cho 15m).
    Bỏ dòng rỗng; gộp các điểm cùng một nến (nến cuối của Yahoo có thể mang dấu thời gian giữa nến)."""
    err = (payload.get("chart") or {}).get("error")
    if err:
        raise RuntimeError(f"Yahoo báo lỗi: {err.get('description') or err}")
    res = payload["chart"]["result"][0]
    ts = res["timestamp"]
    q = res["indicators"]["quote"][0]
    merged: dict[int, list[float]] = {}
    for i, t in enumerate(ts):
        o, h, l, c = (q[k][i] for k in ("open", "high", "low", "close"))
        if None in (o, h, l, c):
            continue
        hs = t - t % step
        if hs in merged:
            b = merged[hs]
            b[1], b[2], b[3] = max(b[1], h), min(b[2], l), c
        else:
            merged[hs] = [o, h, l, c]
    return sorted((hs, *v) for hs, v in merged.items()), res.get("meta", {})


def hourly_rows(payload: dict):
    return bar_rows(payload, 3600)


def aggregate(rows, kind: str):
    """Gộp nến 1h thành nến 4h hoặc 1d theo phiên FX: [(thời điểm mở UTC, o, h, l, c)]."""
    out: dict[datetime, list[float]] = {}
    for hs, o, h, l, c in rows:
        st = bucket_start(datetime.fromtimestamp(hs, timezone.utc), kind)
        if st in out:
            b = out[st]
            b[1], b[2], b[3] = max(b[1], h), min(b[2], l), c
        else:
            out[st] = [o, h, l, c]
    return [(st, *v) for st, v in sorted(out.items())]


def trim_bars(frame: str, bars, limit: int):
    """h4 (khung chu kỳ) và d1 giữ toàn bộ; các khung nhỏ giữ limit nến cuối (0 = giữ hết)."""
    return bars[-limit:] if limit > 0 and frame not in ("h4", "d1") else bars


def complete_before(rows, step: int, cut_ts: int | None):
    """Với --until: chỉ giữ nến ĐÃ ĐÓNG trước mốc (nến đang chạy tại mốc đó mang giá sau mốc, tức hậu kiến)."""
    return rows if cut_ts is None else [r for r in rows if r[0] + step <= cut_ts]


def write_csv(path: str, bars, length: timedelta, now: datetime, dec: int, source: str | None = None) -> None:
    """source (fetch_gold.py dùng): thêm cột source để analyze và hình ghi đúng nguồn giá; bỏ trống thì tệp như cũ."""
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        extra = [source] if source else []
        w.writerow(["time", "open", "high", "low", "close", "volume", "closed"] + (["source"] if source else []))
        for st, o, h, l, c in bars:
            w.writerow([int(st.timestamp() * 1000), f"{o:.{dec}f}", f"{h:.{dec}f}", f"{l:.{dec}f}", f"{c:.{dec}f}", 0,
                        1 if st + length <= now else 0] + extra)


def parse_frames(text: str):
    """'m15,h1,h4' -> ('m15', 'h1', 'h4') theo thứ tự chuẩn, bỏ trùng; khung lạ thì ValueError."""
    want = [t.strip().lower() for t in text.split(",") if t.strip()]
    bad = [t for t in want if t not in FRAMES]
    if bad or not want:
        raise ValueError("--frames chỉ nhận " + ", ".join(FRAMES) + (f" (không hiểu: {', '.join(bad)})" if bad else ""))
    return tuple(f for f in FRAMES if f in want)


def m15_window_ok(until_ts: int, real_now: int) -> bool:
    """Yahoo chỉ có nến 15m trong 60 ngày gần nhất tính từ hôm nay: --until phải đủ gần để còn >= MIN_15M_SPAN dữ liệu trước nó."""
    return until_ts - (real_now - MAX_DAYS_15M * 86400) >= MIN_15M_SPAN


# ---------------------------------------------------------------- tự kiểm tra (không cần mạng)

def selftest() -> int:
    fails = 0

    def check(name: str, ok: bool, detail: str = "") -> None:
        nonlocal fails
        print(("OK   " if ok else "FAIL ") + name + (" | " + detail if detail else ""))
        if not ok:
            fails += 1

    U = lambda *a: datetime(*a, tzinfo=timezone.utc)  # noqa: E731
    # đổi giờ mùa hè của Mỹ năm 2026: bắt đầu 08/03 (07:00 UTC), kết thúc 01/11 (06:00 UTC)
    check("ny_offset: 08/03/2026 06:59 UTC còn giờ mùa đông (-5)", ny_offset(U(2026, 3, 8, 6, 59)) == -5)
    check("ny_offset: 08/03/2026 07:00 UTC đã sang giờ mùa hè (-4)", ny_offset(U(2026, 3, 8, 7, 0)) == -4)
    check("ny_offset: 01/11/2026 05:59 UTC còn giờ mùa hè (-4)", ny_offset(U(2026, 11, 1, 5, 59)) == -4)
    check("ny_offset: 01/11/2026 06:00 UTC đã về giờ mùa đông (-5)", ny_offset(U(2026, 11, 1, 6, 0)) == -5)
    check("ny_offset: giữa tháng 7 là -4, giữa tháng 12 là -5", ny_offset(U(2026, 7, 15, 12)) == -4 and ny_offset(U(2026, 12, 15, 12)) == -5)
    # mùa đông: nến 4h mở lúc 22, 02, 06, 10, 14, 18 UTC; nến 1d mở lúc 22:00 UTC
    check("4h mùa đông: 03:00 UTC thuộc nến mở 02:00 UTC", bucket_start(U(2026, 12, 17, 3), "4h") == U(2026, 12, 17, 2))
    check("4h mùa đông: 21:00 UTC vẫn thuộc nến mở 18:00 UTC", bucket_start(U(2026, 12, 16, 21), "4h") == U(2026, 12, 16, 18))
    check("4h mùa đông: 22:00 UTC mở nến mới", bucket_start(U(2026, 12, 16, 22), "4h") == U(2026, 12, 16, 22))
    check("1d mùa đông: 03:00 UTC ngày 17 thuộc ngày FX mở 22:00 UTC ngày 16", bucket_start(U(2026, 12, 17, 3), "1d") == U(2026, 12, 16, 22))
    check("1d mùa đông: 21:00 UTC ngày 17 vẫn thuộc ngày FX cũ", bucket_start(U(2026, 12, 17, 21), "1d") == U(2026, 12, 16, 22))
    # mùa hè: nến 4h mở lúc 21, 01, 05, 09, 13, 17 UTC; nến 1d mở lúc 21:00 UTC
    check("4h mùa hè: 05:30 UTC thuộc nến mở 05:00 UTC", bucket_start(U(2026, 7, 22, 5, 30), "4h") == U(2026, 7, 22, 5))
    check("1d mùa hè: 21:00 UTC mở ngày FX mới", bucket_start(U(2026, 7, 22, 21), "1d") == U(2026, 7, 22, 21))
    check("1d mùa hè: 20:59 UTC còn thuộc ngày FX cũ", bucket_start(U(2026, 7, 22, 20), "1d") == U(2026, 7, 21, 21))
    # phiên mở tuần: Chủ nhật 17:00 New York (22:00 UTC mùa đông) thuộc ngày FX của thứ Hai
    check("mở tuần: Chủ nhật 22:00 UTC mở nến 1d và 4h mới", bucket_start(U(2026, 12, 13, 22), "1d") == U(2026, 12, 13, 22)
          and bucket_start(U(2026, 12, 13, 22), "4h") == U(2026, 12, 13, 22))
    # gộp nến: 48 nến 1h liên tiếp từ 22:00 UTC (mùa đông), giá tăng dần 1 đơn vị mỗi giờ
    base = int(U(2026, 12, 14, 22).timestamp())
    rows = [(base + 3600 * i, 100.0 + i, 100.5 + i, 99.5 + i, 100.2 + i) for i in range(48)]
    h4 = aggregate(rows, "4h")
    d1 = aggregate(rows, "1d")
    check("gộp 48 nến 1h thành 12 nến 4h và 2 nến 1d", len(h4) == 12 and len(d1) == 2, f"{len(h4)} / {len(d1)}")
    b0 = h4[0]
    check("nến 4h đầu: mở = mở của giờ đầu, đóng = đóng của giờ thứ tư, cao nhất, thấp nhất đúng",
          b0[0] == U(2026, 12, 14, 22) and b0[1] == 100.0 and abs(b0[4] - 103.2) < 1e-9 and abs(b0[2] - 103.5) < 1e-9
          and abs(b0[3] - 99.5) < 1e-9)
    check("nến 1d đầu gồm 24 giờ: đóng = đóng của giờ thứ 24", abs(d1[0][4] - 123.2) < 1e-9 and d1[1][0] == U(2026, 12, 15, 22))
    # xử lý payload của Yahoo: bỏ dòng rỗng, gộp hai điểm cùng một giờ
    t0 = int(U(2026, 12, 17, 2).timestamp())
    payload = {"chart": {"result": [{"timestamp": [t0, t0 + 3540, t0 + 3600, t0 + 7200], "meta": {"symbol": "TEST"},
                                     "indicators": {"quote": [{"open": [1.0, 1.1, None, 2.0], "high": [1.2, 1.3, None, 2.5],
                                                               "low": [0.9, 1.0, None, 1.9], "close": [1.1, 1.25, None, 2.2]}]}}],
                         "error": None}}
    rr, meta = hourly_rows(payload)
    check("hourly_rows: bỏ dòng rỗng và gộp hai điểm cùng giờ (mở đầu, đóng cuối, cao nhất, thấp nhất)",
          len(rr) == 2 and rr[0] == (t0, 1.0, 1.3, 0.9, 1.25) and rr[1][0] == t0 + 7200 and meta.get("symbol") == "TEST")
    try:
        hourly_rows({"chart": {"result": None, "error": {"description": "No data"}}})
        check("hourly_rows: báo lỗi khi Yahoo trả lỗi", False)
    except RuntimeError:
        check("hourly_rows: báo lỗi khi Yahoo trả lỗi", True)
    # nến 15m: các điểm trong cùng một khung 15 phút gộp lại, điểm trễ dấu thời gian giữa nến (nến đang chạy) rơi về đầu nến
    q0 = int(U(2026, 12, 17, 2, 45).timestamp())
    p15 = {"chart": {"result": [{"timestamp": [q0, q0 + 840, q0 + 900, q0 + 1800, q0 + 2700], "meta": {"symbol": "T15"},
                                 "indicators": {"quote": [{"open": [10.0, 10.2, 10.4, None, 11.0], "high": [10.3, 10.5, 10.6, None, 11.2],
                                                           "low": [9.9, 10.1, 10.3, None, 10.9], "close": [10.2, 10.4, 10.5, None, 11.1]}]}}],
                     "error": None}}
    r15, _m = bar_rows(p15, 900)
    check("bar_rows 15m: gộp hai điểm cùng nến 15 phút, bỏ dòng rỗng, mốc mở chia hết cho 900 giây",
          len(r15) == 3 and r15[0] == (q0, 10.0, 10.5, 9.9, 10.4) and r15[1][0] == q0 + 900 and r15[2][0] == q0 + 2700
          and all(r[0] % 900 == 0 for r in r15), str(r15[0]))
    # khung cần ghi
    check("parse_frames: mặc định của FX là m15,h1,h4; thứ tự chuẩn, bỏ trùng",
          parse_frames(",".join(DEFAULT_FRAMES)) == ("m15", "h1", "h4") and parse_frames("h4, M15 ,h4") == ("m15", "h4"))
    check("parse_frames: bộ khung kiểu crypto h1,h4,d1 vẫn chọn được", parse_frames("d1,h4,h1") == ("h1", "h4", "d1"))
    many = list(range(3000))
    check("trim_bars: m15, h1 giữ 600 nến cuối; h4, d1 giữ toàn bộ; 0 thì giữ hết",
          len(trim_bars("m15", many, 600)) == 600 and trim_bars("h1", many, 600)[-1] == 2999 and len(trim_bars("h4", many, 600)) == 3000
          and len(trim_bars("d1", many, 600)) == 3000 and len(trim_bars("h1", many, 0)) == 3000)
    for bad in ("m5", "", "h4,w1"):
        try:
            parse_frames(bad)
            check(f"parse_frames: từ chối '{bad}'", False)
        except ValueError:
            check(f"parse_frames: từ chối '{bad}'", True)
    # giới hạn 60 ngày của nến 15m
    rn = int(U(2026, 12, 18, 3).timestamp())
    check("m15_window_ok: --until cách hôm nay 10 ngày thì tái tạo được, cách 58 ngày thì không (Yahoo chỉ giữ 60 ngày)",
          m15_window_ok(rn - 10 * 86400, rn) and not m15_window_ok(rn - 58 * 86400, rn) and m15_window_ok(rn, rn))
    # cờ closed và định dạng CSV
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "x.csv")
        now = U(2026, 12, 15, 3, 30)                        # đang ở giữa nến 4h thứ hai (02:00-06:00 UTC)
        write_csv(p, h4[:2], timedelta(hours=4), now, 3)
        with open(p, encoding="utf-8") as fh:
            lines = fh.read().strip().split("\n")
        check("write_csv: tiêu đề, thời điểm mili giây, 3 số lẻ, khối lượng 0",
              lines[0] == "time,open,high,low,close,volume,closed" and lines[1].startswith(f"{int(U(2026, 12, 14, 22).timestamp() * 1000)},100.000,")
              and lines[1].split(",")[5] == "0")
        check("write_csv: nến 4h đã kết thúc thì closed = 1, nến đang chạy thì closed = 0",
              lines[1].endswith(",1") and lines[2].endswith(",0"))
        p2 = os.path.join(td, "q.csv")
        write_csv(p2, [(datetime.fromtimestamp(r[0], timezone.utc), *r[1:]) for r in r15], FRAME_LEN["m15"], U(2026, 12, 17, 3, 20), 5)
        with open(p2, encoding="utf-8") as fh:
            ql = fh.read().strip().split("\n")
        check("write_csv m15: nến 02:45 và 03:00 đã đóng lúc 03:20, nến 03:30 chưa mở nên cũng closed = 0",
              ql[1].endswith(",1") and ql[2].endswith(",1") and ql[3].endswith(",0"), str(ql[1:]))
    check("decimals_for: cặp có JPY 3 số lẻ, còn lại 5",
          (decimals_for("USDJPY"), decimals_for("EURJPY"), decimals_for("EURUSD"), decimals_for("GBPCHF")) == (3, 3, 5, 5))
    check("PAIR_RE: nhận 6 chữ hoa, từ chối mã khác", bool(PAIR_RE.match("GBPUSD")) and not PAIR_RE.match("GBP/USD")
          and not PAIR_RE.match("btcusdt1") and not PAIR_RE.match("EURUSD=X"))
    # --until (v1.12.2), chạy cả main() với dữ liệu giả: giá nhảy từ 1.10 lên 1.25 ngay sau mốc, giá bây giờ là 1.25
    import contextlib
    import io
    base = int(time.time()) // 3600 * 3600
    mark = base - 300 * 3600 + 1800                                       # mốc nằm giữa một nến 1h: nến đó chưa đóng nên phải bị bỏ

    def fake_chart(pair_, interval, days, now_ts_):
        ts = [base - (900 - k) * 3600 for k in range(900)]
        px = [1.10 if t + 3600 <= mark else 1.25 for t in ts]
        return {"chart": {"error": None, "result": [{"timestamp": ts, "indicators": {"quote": [{"open": px, "high": px, "low": px, "close": px}]},
                                                     "meta": {"symbol": "EURUSD=X", "regularMarketPrice": 1.25, "exchangeTimezoneName": "Europe/London"}}]}}
    real_chart, globals()["fetch_chart"] = fetch_chart, fake_chart
    try:
        with tempfile.TemporaryDirectory() as td:
            def go(*extra):
                said = io.StringIO()
                with contextlib.redirect_stdout(said):
                    rc = main(["EURUSD", "--out-dir", td, "--frames", "h1,h4", *extra])
                return rc, said.getvalue()
            rc0, t0 = go("--until", "hôm qua")
            check("--until sai dạng: báo lỗi gọn (mã 1), không sập và không ghi tệp nào", rc0 == 1 and "--until không đúng định dạng ISO" in t0 and not os.listdir(td), t0)
            rc1, t1 = go("--until", datetime.fromtimestamp(mark, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
            got = {}
            for name in ("h1", "h4"):
                with open(os.path.join(td, name + ".csv"), encoding="utf-8") as fh:
                    got[name] = [ln.split(",") for ln in fh.read().strip().split("\n")[1:]]
            check("--until: không có nến đang chạy tại mốc, không giá nào sau mốc lọt vào CSV 1h và 4h, không in giá hiện tại",
                  rc1 == 0 and int(got["h1"][-1][0]) // 1000 + 3600 <= mark and got["h1"][-1][6] == "1" and all(float(x[4]) == 1.10 for v in got.values() for x in v)
                  and "1.25" not in t1 and "giá hiện tại" not in t1 and "dựng lại thời điểm" in t1, t1)
            rc2, t2 = go()
            check("không có --until thì vẫn in giá hiện tại như cũ", rc2 == 0 and "giá hiện tại 1.25" in t2, t2)
    finally:
        globals()["fetch_chart"] = real_chart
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
    if argv == ["selftest"]:
        return selftest()
    ap = argparse.ArgumentParser(description="Tải nến FX công khai (chỉ đọc) và dựng 15m, 1h, 4h (1d tùy chọn).")
    ap.add_argument("pair", help="ví dụ USDJPY, EURUSD, GBPUSD (hoặc selftest)")
    ap.add_argument("--out-dir", required=True, help="thư mục ghi m15.csv, h1.csv, h4.csv (và d1.csv nếu chọn)")
    ap.add_argument("--frames", default=",".join(DEFAULT_FRAMES),
                    help="các khung cần ghi, cách nhau bởi dấu phẩy, chọn trong m15,h1,h4,d1 (mặc định m15,h1,h4: bộ khung FX)")
    ap.add_argument("--days", type=int, default=700, help=f"số ngày lịch của dữ liệu 1h (tối đa {MAX_DAYS}); nến 15m luôn lấy {MAX_DAYS_15M} ngày")
    ap.add_argument("--until", help="chỉ dùng dữ liệu đến thời điểm này (ISO, UTC); mặc định là hiện tại")
    ap.add_argument("--limit", type=int, default=600, help="giữ bấy nhiêu nến cuối cho m15 và h1 (0 = giữ hết); h4 và d1 luôn giữ toàn bộ")
    ap.add_argument("--decimals", type=int, help="số chữ số thập phân khi ghi giá (mặc định theo cặp)")
    a = ap.parse_args(argv)
    pair = a.pair.upper()
    if pair in ("XAUUSD", "XAUUSDT"):
        print("Vàng không có trên Yahoo (XAUUSD=X trả 404): chạy fetch_gold.py (chỉ tải) hoặc analyze_gold.py (tải và phân tích).")
        return 1
    if not PAIR_RE.match(pair):
        print("Mã không hợp lệ: cần 6 chữ cái in hoa, ví dụ USDJPY.")
        return 1
    try:
        frames = parse_frames(a.frames)
    except ValueError as exc:
        print("Lỗi:", exc)
        return 1
    if not 30 <= a.days <= MAX_DAYS:
        print(f"--days phải từ 30 đến {MAX_DAYS}.")
        return 1
    real_now = int(time.time())
    cut = None
    if a.until:
        try:
            d = datetime.fromisoformat(a.until.replace("Z", "+00:00"))
        except ValueError:
            print(f"Lỗi: --until không đúng định dạng ISO (ví dụ 2026-12-10T00:00:00Z): {a.until}")
            return 1
        d = d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        cut = min(int(d.timestamp()), real_now)
    now_ts = real_now if cut is None else cut
    now = datetime.fromtimestamp(now_ts, timezone.utc)
    need_m15 = "m15" in frames
    need_h1 = any(f in frames for f in ("h1", "h4", "d1"))
    if need_m15 and not m15_window_ok(now_ts, real_now):
        print(f"Lỗi: Yahoo chỉ có nến 15m trong {MAX_DAYS_15M + 1} ngày gần nhất, nên không tái tạo được thời điểm {a.until} cho khung 15m. "
              f"Dùng --until gần hơn, bỏ m15 khỏi --frames, hoặc nhờ người dùng xuất CSV 15m.")
        return 1
    dec = a.decimals if a.decimals is not None else decimals_for(pair)
    fmt = lambda dt: dt.strftime("%Y-%m-%d %H:%M")  # noqa: E731
    data: dict = {}
    meta: dict = {}
    try:
        if need_h1:
            rows_h1, meta = hourly_rows(fetch_hourly(pair, a.days, real_now))
            rows_h1 = [r for r in complete_before(rows_h1, 3600, cut) if r[0] < now_ts]
            if len(rows_h1) < 200:
                print(f"Quá ít nến 1h ({len(rows_h1)}); mã có thể không có trên Yahoo hoặc khoảng thời gian quá ngắn.")
                return 1
            data["h1"] = [(datetime.fromtimestamp(r[0], timezone.utc), *r[1:]) for r in rows_h1]
            data["h4"] = aggregate(rows_h1, "4h")
            data["d1"] = aggregate(rows_h1, "1d")
        if need_m15:
            rows_15, meta15 = bar_rows(fetch_chart(pair, "15m", MAX_DAYS_15M, real_now), 900)
            meta = meta or meta15
            rows_15 = [r for r in complete_before(rows_15, 900, cut) if r[0] < now_ts]
            if len(rows_15) < 200:
                print(f"Quá ít nến 15m ({len(rows_15)}); mã có thể không có trên Yahoo hoặc khoảng thời gian quá ngắn.")
                return 1
            data["m15"] = [(datetime.fromtimestamp(r[0], timezone.utc), *r[1:]) for r in rows_15]
    except (RuntimeError, KeyError, IndexError, TypeError) as exc:
        print("Lỗi:", exc)
        return 1
    os.makedirs(a.out_dir, exist_ok=True)
    price = (f"giá hiện tại {meta.get('regularMarketPrice')}" if cut is None else     # dựng lại quá khứ: in giá bây giờ là lộ hậu kiến
             f"dựng lại thời điểm {fmt(now)} UTC, chỉ dùng nến đã đóng trước đó")
    print(f"{pair} (Yahoo {meta.get('symbol')}, múi giờ sàn {meta.get('exchangeTimezoneName')}): {price}")
    unclosed = []
    for f in frames:
        bars = data[f]
        total = len(bars)
        bars = trim_bars(f, bars, a.limit)
        write_csv(os.path.join(a.out_dir, f"{f}.csv"), bars, FRAME_LEN[f], now, dec)
        extra = ""
        if f in ("m15", "h1"):
            step = 900 if f == "m15" else 3600
            ts = [int(b[0].timestamp()) for b in data[f]]
            gaps = sum(1 for x, y in zip(ts, ts[1:]) if step < y - x <= 3 * 3600)
            flat = sum(1 for b in data[f] if b[1] == b[2] == b[3] == b[4])
            extra = f" · khe hở trong phiên (tới 3 giờ): {gaps} · nến phẳng O=H=L=C: {flat}"
        print(f"{f}: {total} nến ({len(bars)} nến được ghi), {fmt(data[f][0][0])} đến {fmt(data[f][-1][0])} UTC{extra}")
        unclosed.append(f"{f} {sum(1 for b in bars if b[0] + FRAME_LEN[f] > now)}")
    print("nến chưa đóng: " + ", ".join(unclosed) + f" (chart_calc.py sẽ bỏ nến chưa đóng); đã ghi vào {a.out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
