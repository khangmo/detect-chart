#!/usr/bin/env python3
"""fetch_klines.py - tải nến công khai (CHỈ ĐỌC) từ Binance về CSV cho chart_calc.py. Tùy chọn, không bắt buộc.

Dùng khi người dùng chỉ đưa tên mã hoặc một biểu đồ (ví dụ TradingView, vốn vẽ bằng canvas nên không đọc được giá
trị nến) mà agent cần dữ liệu để chạy `chart_calc.py analyze`. Không đụng vào biểu đồ của người dùng.

Bộ khung của crypto là 1d + 4h (đọc xu hướng chính) và 1h (vào lệnh): một lệnh tải đủ ba khung vào một thư mục, đặt tên
d1.csv, h4.csv, h1.csv để `chart_calc.py analyze --dir THU_MUC` tự chọn đúng vai trò. (Cặp tiền FX dùng fetch_fx.py, bộ khung 4h, 1h, 15m.)

    python fetch_klines.py BTCUSDT --out-dir du_lieu                       # d1.csv, h4.csv, h1.csv (mỗi khung 600 nến)
    python fetch_klines.py BTCUSDT 4h --limit 600 --out btcusdt_h4.csv
    python fetch_klines.py BTCUSDT 1h --limit 600 --out btcusdt_h1.csv
    python fetch_klines.py BTCUSDT 4h --limit 600 --until 2026-12-15T04:00:00Z --out snapshot_h4.csv   # không dùng hậu kiến
    python fetch_klines.py selftest                                        # kiểm tra không cần mạng

Giới hạn và an toàn:
- Chỉ gửi yêu cầu GET tới điểm cuối dữ liệu thị trường công khai của Binance (không khóa API, không tài khoản,
  không thông tin người dùng; chỉ có tên mã, khung và số nến). Mã chỉ gồm chữ hoa và số.
- Cột `closed` = 1 nếu nến đã đóng tại thời điểm tải (hoặc tại --until). chart_calc.py bỏ các nến có closed = 0.
- Nguồn là một sàn, không phải mọi sàn: giá có thể lệch nhẹ so với biểu đồ của người dùng trên sàn khác.
- Cặp không có trên Binance thì không tải được; khi đó nhờ người dùng xuất CSV (cột time, open, high, low, close).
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
import urllib.parse
import urllib.request
from datetime import datetime, timezone

BASES = ("https://data-api.binance.vision", "https://api.binance.com")
INTERVALS = {"1m", "3m", "5m", "15m", "30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d", "3d", "1w"}
SYMBOL_RE = re.compile(r"^[A-Z0-9]{3,20}$")
FRAME_FILES = (("1d", "d1.csv"), ("4h", "h4.csv"), ("1h", "h1.csv"))   # bộ khung crypto: 1d + 4h đọc xu hướng chính, 1h vào lệnh


def _parse_until(text: str) -> int:
    s = text.strip()
    if s.isdigit():
        v = int(s)
        return v if v > 10**11 else v * 1000
    d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return int(d.timestamp() * 1000)


def fetch(symbol: str, interval: str, limit: int, until_ms: int | None):
    query = {"symbol": symbol, "interval": interval, "limit": str(limit)}
    if until_ms is not None:
        # endTime của Binance tính theo thời điểm MỞ nến và bao gồm biên; trừ 1 ms để không lấy nến mở đúng lúc `until`
        query["endTime"] = str(until_ms - 1)
    last: Exception | None = None
    for base in BASES:
        url = f"{base}/api/v3/klines?{urllib.parse.urlencode(query)}"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "chart-reader/1.1"})
            with urllib.request.urlopen(req, timeout=25) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            last = exc
    raise RuntimeError(f"không tải được dữ liệu ({last}); hãy nhờ người dùng xuất CSV") from last


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv == ["selftest"]:
        return selftest()
    ap = argparse.ArgumentParser(description="Tải nến công khai từ Binance (chỉ đọc) về CSV.")
    ap.add_argument("symbol", help="ví dụ BTCUSDT (hoặc selftest)")
    ap.add_argument("interval", nargs="?", help="ví dụ 15m, 1h, 4h, 1d; bỏ trống khi dùng --out-dir (tải đủ bộ khung crypto 1d, 4h, 1h)")
    ap.add_argument("--limit", type=int, default=600, help="số nến, 1..1000 (mặc định 600)")
    ap.add_argument("--until", help="chỉ lấy nến đã đóng tới thời điểm này (ISO hoặc mili giây); mặc định là hiện tại")
    ap.add_argument("--out", help="tệp CSV đầu ra (một khung)")
    ap.add_argument("--out-dir", help="thư mục ghi d1.csv, h4.csv, h1.csv: bộ khung crypto (dùng thay cho khung và --out)")
    a = ap.parse_args(argv)
    symbol = a.symbol.upper()
    if not SYMBOL_RE.match(symbol):
        print("Mã không hợp lệ (chỉ chữ hoa và số).")
        return 1
    if a.out_dir:
        if a.interval or a.out:
            print("Dùng --out-dir một mình (tải 1d, 4h, 1h), hoặc khung kèm --out (một khung), không dùng lẫn.")
            return 1
        jobs = [(iv, os.path.join(a.out_dir, name)) for iv, name in FRAME_FILES]
        os.makedirs(a.out_dir, exist_ok=True)
    else:
        if not a.interval or not a.out:
            print("Thiếu khung hoặc --out. Ví dụ: fetch_klines.py BTCUSDT 4h --out h4.csv, hoặc fetch_klines.py BTCUSDT --out-dir du_lieu")
            return 1
        if a.interval not in INTERVALS:
            print("Khung không hợp lệ. Dùng một trong: " + ", ".join(sorted(INTERVALS)))
            return 1
        jobs = [(a.interval, a.out)]
    if not 1 <= a.limit <= 1000:
        print("--limit phải từ 1 đến 1000.")
        return 1
    try:
        until_ms = _parse_until(a.until) if a.until else None
    except (ValueError, OverflowError):
        print(f"Lỗi: --until không đúng định dạng ISO (ví dụ 2026-12-15T04:00:00Z) hay mili giây: {a.until}")
        return 1
    for iv, out in jobs:
        rc = download(symbol, iv, a.limit, until_ms, out)
        if rc:
            return rc
    return 0


def download(symbol: str, interval: str, limit: int, until_ms: int | None, out: str) -> int:
    real_now = int(time.time() * 1000)
    now_ms = real_now if until_ms is None else min(until_ms, real_now)  # nến chưa đóng tại thời điểm này thì closed = 0
    try:
        raw = fetch(symbol, interval, limit, until_ms)
    except RuntimeError as exc:
        print("Lỗi:", exc)
        return 1
    rows = [k for k in raw if until_ms is None or int(k[6]) <= until_ms]
    if not rows:
        print("Không có nến nào.")
        return 1
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["time", "open", "high", "low", "close", "volume", "closed"])
        for k in rows:
            w.writerow([int(k[0]), k[1], k[2], k[3], k[4], k[5], 1 if int(k[6]) < now_ms else 0])
    n_open = sum(1 for k in rows if int(k[6]) >= now_ms)
    first = datetime.fromtimestamp(int(rows[0][0]) / 1000, timezone.utc).strftime("%Y-%m-%d %H:%M")
    last_t = datetime.fromtimestamp(int(rows[-1][0]) / 1000, timezone.utc).strftime("%Y-%m-%d %H:%M")
    print(f"{symbol} {interval}: {len(rows)} nến, mở từ {first} đến {last_t} UTC; "
          f"{n_open} nến chưa đóng (chart_calc.py sẽ bỏ); đã ghi {out}")
    return 0


def selftest() -> int:
    """Kiểm tra không cần mạng: chạy main() thật, chỉ thay hàm tải bằng nến giả."""
    import contextlib
    import io
    import tempfile
    fails = 0

    def check(name, cond, extra=""):
        nonlocal fails
        print(("OK   " if cond else "FAIL ") + name + ("" if cond else f"  [{extra}]"))
        fails += 0 if cond else 1

    def ms(*x):
        return int(datetime(*x, tzinfo=timezone.utc).timestamp() * 1000)

    four = ms(2026, 12, 15, 4)
    check("_parse_until: ISO có Z, có múi giờ, không ghi múi giờ (UTC), mili giây và giây đều ra cùng một mốc",
          {_parse_until(x) for x in ("2026-12-15T04:00:00Z", "2026-12-15T11:00:00+07:00", "2026-12-15T04:00:00", str(four), str(four // 1000))} == {four})

    def fake(symbol, interval, limit, until_ms):                          # 10 nến, nến cuối đang chạy lúc 05:30 ngày 15/12/2026
        step = {"1h": 3600000, "4h": 14400000, "1d": 86400000}[interval]
        first = ms(2026, 12, 15, 5, 30) // step * step - 9 * step
        return [[first + k * step, "100.0", "101.0", "99.0", "100.5", "7", first + (k + 1) * step - 1] for k in range(10)]

    def go(*argv):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            rc = main(list(argv))
        return rc, said.getvalue()
    real, globals()["fetch"] = fetch, fake
    try:
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "h4.csv")
            rc, said = go("BTCUSDT", "4h", "--out", p, "--until", "hôm qua")
            check("--until sai dạng: báo lỗi gọn (mã 1), không sập và không ghi tệp", rc == 1 and "--until không đúng định dạng" in said and not os.path.exists(p), said)
            rc, said = go("BTCUSDT", "4h", "--out", p, "--until", "2026-12-15T04:00:00Z")
            with open(p, encoding="utf-8") as fh:
                rows = [ln.split(",") for ln in fh.read().strip().split("\n")]
            check("--until 04:00: nến cuối là nến 00:00–04:00 đã đóng, nến đang chạy tại mốc bị bỏ",
                  rc == 0 and rows[0] == ["time", "open", "high", "low", "close", "volume", "closed"] and int(rows[-1][0]) == ms(2026, 12, 15) and rows[-1][6] == "1", said)
            rc, said = go("BTCUSDT", "--out-dir", os.path.join(td, "bo"), "--until", "2026-12-15T04:00:00Z")
            check("--out-dir: ghi đủ d1.csv, h4.csv, h1.csv", rc == 0 and sorted(os.listdir(os.path.join(td, "bo"))) == ["d1.csv", "h1.csv", "h4.csv"], said)
            check("mã, khung hoặc --limit không hợp lệ: báo lỗi (mã 1)",
                  [go("BTC/USDT", "4h", "--out", p)[0], go("BTCUSDT", "7h", "--out", p)[0], go("BTCUSDT", "4h", "--out", p, "--limit", "0")[0]] == [1, 1, 1])
    finally:
        globals()["fetch"] = real
    print("\nResult:", "ALL PASSED" if fails == 0 else f"{fails} FAILED")
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
