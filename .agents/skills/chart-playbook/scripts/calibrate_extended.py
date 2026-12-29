#!/usr/bin/env python3
"""calibrate_extended.py - đo xem hai ngưỡng "quá xa EMA" của bộ skill có hợp với dữ liệu của bạn không.

Hai ngưỡng mặc định (6 ATR với EMA 89, 4 ATR với EMA 34) là [ADD], hiệu chỉnh ngày 2026-12-15 trên BTC và ETH ở H1, H4, D1:
vượt ngưỡng ở khoảng 2-9% (EMA 89) và 3-5% (EMA 34) số nến. Mẫu đó ngắn và chủ yếu là một giai đoạn giảm mạnh, nên khi
đổi mã hoặc giai đoạn hãy chạy lại bằng dữ liệu của bạn:

    python calibrate_extended.py btc_h4.csv btc_h1.csv eth_h4.csv [--th89 6 --th34 4]

Với mỗi tệp CSV (cột open, high, low, close; nên có time), in phân vị của khoảng cách |giá đóng cửa - EMA| / ATR(14),
tỷ lệ nến vượt từng ngưỡng, và giá trị hiện tại. Chọn ngưỡng sao cho cờ "quá xa" chỉ bật ở một thiểu số nến (ví dụ 3-8%):
bật quá thường xuyên thì cờ mất ý nghĩa, hiếm quá thì không bao giờ cảnh báo kịp. Chỉ dùng nến đã đóng.
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chart_calc as cc  # noqa: E402


def _q(sorted_vals, p):
    return sorted_vals[min(len(sorted_vals) - 1, int(len(sorted_vals) * p))]


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="Đo phân bố khoảng cách giá tới EMA theo ATR.")
    ap.add_argument("files", nargs="+", help="CSV nến (cột open, high, low, close; nên có time và closed)")
    ap.add_argument("--th89", type=float, default=float(cc.PARAMS["extended_ema89_atr"]))
    ap.add_argument("--th34", type=float, default=float(cc.PARAMS["extended_ema34_atr"]))
    a = ap.parse_args()
    for path in a.files:
        try:
            bars = cc.closed_only(cc.load_ohlcv(path))
        except (ValueError, OSError) as exc:
            print(f"{path}: lỗi {exc}")
            continue
        H, L, C = bars["high"], bars["low"], bars["close"]
        e34, e89, atr = cc.ema(C, 34), cc.ema(C, 89), cc.atr(H, L, C, 14)
        d34, d89 = [], []
        for i in range(len(C)):
            if e89[i] is None or atr[i] is None or not atr[i]:
                continue
            d34.append(abs(C[i] - e34[i]) / atr[i])
            d89.append(abs(C[i] - e89[i]) / atr[i])
        if len(d89) < 100:
            print(f"{path}: chỉ có {len(d89)} nến dùng được (< 100), không đủ để hiệu chỉnh")
            continue
        s34, s89 = sorted(d34), sorted(d89)
        sec = cc.bar_seconds(bars)
        span = ""
        if sec:
            span = f", ~{len(d89) * sec / 86400:.0f} ngày"
        print(f"== {path} · khung {cc.frame_label(sec)} · {len(d89)} nến{span} ==")
        for name, s, cur, th in (("EMA34", s34, d34[-1], a.th34), ("EMA89", s89, d89[-1], a.th89)):
            share = sum(1 for x in s if x > th) / len(s) * 100
            print(f"  |giá − {name}| / ATR: p50 {_q(s, .5):.1f} · p90 {_q(s, .9):.1f} · p95 {_q(s, .95):.1f} · "
                  f"p99 {_q(s, .99):.1f} · vượt ngưỡng {th:g}: {share:.1f}% số nến · hiện tại {cur:.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
