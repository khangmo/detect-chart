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


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="Tải nến công khai từ Binance (chỉ đọc) về CSV.")
    ap.add_argument("symbol", help="ví dụ BTCUSDT")
    ap.add_argument("interval", nargs="?", help="ví dụ 15m, 1h, 4h, 1d; bỏ trống khi dùng --out-dir (tải đủ bộ khung crypto 1d, 4h, 1h)")
    ap.add_argument("--limit", type=int, default=600, help="số nến, 1..1000 (mặc định 600)")
    ap.add_argument("--until", help="chỉ lấy nến đã đóng tới thời điểm này (ISO hoặc mili giây); mặc định là hiện tại")
    ap.add_argument("--out", help="tệp CSV đầu ra (một khung)")
    ap.add_argument("--out-dir", help="thư mục ghi d1.csv, h4.csv, h1.csv: bộ khung crypto (dùng thay cho khung và --out)")
    a = ap.parse_args()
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
    until_ms = _parse_until(a.until) if a.until else None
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


if __name__ == "__main__":
    sys.exit(main())
