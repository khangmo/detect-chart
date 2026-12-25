#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tps.py - dò mẫu TPS (Thùng Phá Sảnh) trên nến đã đóng, khung 15m và 1h (bộ skill chart-*; luật của người dùng từ v1.13.0).

TPS là tên người dùng đặt; tài liệu gốc không có. Luật dưới đây do người dùng chốt ngày 25/12/2026 sau khi xem hàng trăm hình dò ra từ nến thật;
mọi cách đo (điểm xoay, dung sai, số nến) là [ADD].

Bắt buộc, tại giá đóng cửa của nến vào (khung 15m hoặc 1h), chỉ dùng nến đã đóng. Viết cho MUA; BÁN là ảnh gương:
  1. Giá trên cả EMA34 và EMA89 ở 15m, 1h và 4h (hai khung còn lại lấy nến đã đóng gần nhất, và giá vào cũng nằm trên hai EMA của nó).
  2. EMA34 trên EMA89 ở khung vào lệnh.
  3. Phá Dow 1-2-3: đáy hồi (1), đỉnh (2), đáy cao hơn (3), rồi nến đóng cửa vượt đỉnh (2) lần đầu. Đó là nến vào.
Điều kiện phụ (3), đạt từ min_optional trở lên thì liệt kê; người dùng tự quyết có vào hay không:
  - phá trend: đường qua 2 đỉnh của nhịp hồi không cắt thân nến nào cho tới nến phá (nến đóng cửa vượt đường, tối đa break_window nến trước nến vào);
  - hồi về VGT: đáy (1) chạm vùng EMA34;
  - test lại: đỉnh (2) đã vượt EMA34, đáy (3) quay về EMA34 hoặc đường vừa phá.
Dừng lỗ sát sau điểm (3), rộng sau điểm (1), cộng đệm; mục tiêu tham khảo là đỉnh neo (đỉnh trước nhịp hồi) và 2 lần khoảng cách dừng lỗ sát (2R).

    python tps.py detect --dir THU_MUC_CAP [--symbol GBPCHF] [--tz 7] [--json]       # m15.csv, h1.csv, h4.csv như fetch_fx.py ghi
    python tps.py explain --dir THU_MUC_CAP [--at "2026-12-23 22:00"] [--tf 1h]       # vì sao một nến có hay không có TPS
    python tps.py history --dir THU_MUC_CAP [--spread-pips 2] [--json]                # mọi ca trong dữ liệu đã lưu, kèm kết quả (không nhìn trước)
    python tps.py selftest

Không đặt lệnh, không bảo đảm lợi nhuận. Backtest 27/10 đến 24/12/2026 trên 24 cặp: ca đủ 3 điều kiện phụ ở 15m không hơn vào ngẫu nhiên cùng xu
hướng; ở 1h nhỉnh hơn nhưng mẫu quá nhỏ để kết luận (chart-setup-tps/SKILL.md).
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:                      # chạy bằng python -I thì thư mục của script không tự vào sys.path
    sys.path.insert(0, HERE)
import chart_calc as c  # noqa: E402

VERSION = "1.13.0"

# Mọi ngưỡng là [ADD]: bộ luật người dùng chốt, cách đo do bộ skill chọn; đơn vị ATR là ATR(14) của khung đang dò. Đổi bằng --params.
PARAMS = {
    "zz_atr": 1.0,            # điểm xoay nhỏ (đỉnh 2, đáy 3): đảo chiều từ chừng này ATR
    "lookback": 96,           # đỉnh neo cách nến vào không quá chừng này nến
    "max_p1_age": 48,         # đáy hồi (1) cách nến vào không quá chừng này nến
    "min_drop_atr": 2.0,      # nhịp hồi: giảm từ đỉnh neo tới đáy (1) ít nhất chừng này ATR
    "max_wait": 16,           # phá đỉnh (2) trong chừng này nến sau đáy (3)
    "min_gap": 8,             # hai ca cùng phía, cùng khung cách nhau ít nhất chừng này nến
    "line_min_span": 6,       # hai đỉnh của đường xu hướng cách nhau ít nhất chừng này nến
    "line_min_drop_atr": 0.4, # đường phải dốc: hai đỉnh chênh nhau ít nhất chừng này ATR
    "touch_tol_atr": 0.35,    # đỉnh được tính là chạm đường nếu cách không quá chừng này ATR (để chọn đường nhiều điểm chạm)
    "break_buf_atr": 0.05,    # nến phá đường: đóng cửa vượt đường ít nhất chừng này ATR
    "wick_tol_atr": 0.2,      # trước khi phá, râu nến chỉ được lố qua đường chừng này ATR
    "body_tol_atr": 0.05,     # trước khi phá, thân nến không được cắt qua đường quá chừng này ATR
    "break_window": 16,       # cú phá đường không cách nến vào quá chừng này nến
    "fail_tol_atr": 0.5,      # sau khi phá, không nến nào đóng cửa quay hẳn về phía cũ (phá hụt)
    "vgt_tol_atr": 0.3,       # hồi về VGT và test lại: chạm EMA34 (hoặc đường) cộng dung sai này
    "stop_buf_atr": 0.25,     # đệm sau điểm (3) (dừng lỗ sát) và sau điểm (1) (dừng lỗ rộng)
    "min_optional": 1,        # liệt kê khi đạt ít nhất chừng này trong 3 điều kiện phụ (người dùng: thiếu 1 đến 2 vẫn đưa ra)
    "ready_age": 2,           # ca còn là CÓ TPS nếu nến phá Dow cách nến cuối không quá chừng này nến của khung vào
    "passed_bars": 16,        # ca đã qua được nêu trong chừng này nến của khung vào
    "spike_atr": 3.0,         # cờ: nến vào dài hơn chừng này ATR (thường là tin tức)
}
CONDITIONS = (("trend", "Phá trend"), ("vgt", "Hồi về VGT"), ("retest", "Test lại"))
TFS = ("15m", "1h")
OTHERS = {"15m": ("1h", "4h"), "1h": ("15m", "4h")}
SEC = {"15m": 900, "1h": 3600, "4h": 14400}
SIDES = ("LONG", "SHORT")
WARMUP = 120                  # số nến đầu của nến 15m bỏ qua cho EMA ổn định
FIXTURE = os.path.join(HERE, "..", "..", "chart-setup-tps", "evals", "gbpchf-tps-user-example", "files")


def merged_params(extra=None):
    p = dict(PARAMS)
    for k, v in (extra or {}).items():
        if k not in p:
            raise ValueError(f"tham số lạ: {k} (có: {', '.join(sorted(p))})")
        p[k] = type(p[k])(v)
    return p


def parse_params(text):
    """'min_optional=2,break_window=8' -> dict."""
    out = {}
    for part in (text or "").replace(" ", "").split(","):
        if not part:
            continue
        if "=" not in part:
            raise ValueError(f"sai định dạng tham số: {part!r} (cần tên=giá trị)")
        k, v = part.split("=", 1)
        out[k] = float(v) if "." in v else int(v)
    return out


# ---------------------------------------------------------------- dữ liệu

def load_pair_frames(pair_dir):
    """(m15, h1, h4) nến đã đóng trong thư mục cặp."""
    out = []
    for name in ("m15.csv", "h1.csv", "h4.csv"):
        p = os.path.join(pair_dir, name)
        if not os.path.isfile(p):
            raise ValueError(f"thiếu {name} trong {pair_dir}")
        out.append(c.closed_only(c.load_ohlcv(p)))
    return tuple(out)


def pair_lags(m15, h1, h4, tz=0.0):
    """Khung nào dừng sớm hơn khung khác (chart_calc.frame_lags); rỗng khi ba khung khớp thời điểm."""
    return c.frame_lags([("entry", "M15", m15, 900), ("primary", "H1", h1, 3600), ("context", "H4", h4, 14400)], tz)


def prepare(bars, tf):
    h, l, cl = bars["high"], bars["low"], bars["close"]
    return {"t": bars["time"], "o": bars["open"], "h": h, "l": l, "c": cl, "e34": c.ema(cl, 34), "e89": c.ema(cl, 89),
            "atr": c.atr(h, l, cl, 14), "sec": SEC[tf]}


def flip(f):
    """Đổi dấu giá: phía BÁN là phía MUA của dữ liệu đã lật, nên logic chỉ viết một lần."""
    neg = lambda xs: [None if x is None else -x for x in xs]
    return {"t": f["t"], "o": neg(f["o"]), "h": neg(f["l"]), "l": neg(f["h"]), "c": neg(f["c"]), "e34": neg(f["e34"]), "e89": neg(f["e89"]),
            "atr": f["atr"], "sec": f["sec"]}


def directions(m15, h1, h4):
    """{phía: {khung: mảng tính sẵn}}; phía SHORT đã lật dấu."""
    base = {"15m": prepare(m15, "15m"), "1h": prepare(h1, "1h"), "4h": prepare(h4, "4h")}
    return {"LONG": base, "SHORT": {k: flip(v) for k, v in base.items()}}


# ---------------------------------------------------------------- lõi dò (logic phía MUA)

def zigzag(h, l, atr, k):
    """Điểm xoay như chart_calc.zigzag nhưng ghi thêm nến xác nhận, để tại nến i chỉ dùng điểm đã xác nhận trước đó (không nhìn trước)."""
    out, direction = [], 0
    hi, lo = (0, h[0]), (0, l[0])
    for i in range(1, len(h)):
        if atr[i] is None:
            if h[i] > hi[1]:
                hi = (i, h[i])
            if l[i] < lo[1]:
                lo = (i, l[i])
            continue
        t = k * atr[i]
        if direction == 0:
            if h[i] > hi[1]:
                hi = (i, h[i])
            if l[i] < lo[1]:
                lo = (i, l[i])
            if hi[1] - l[i] >= t and hi[0] != i:
                out.append((hi[0], hi[1], "H", i))
                direction, lo = -1, (i, l[i])
            elif h[i] - lo[1] >= t and lo[0] != i:
                out.append((lo[0], lo[1], "L", i))
                direction, hi = 1, (i, h[i])
        elif direction == 1:
            if h[i] > hi[1]:
                hi = (i, h[i])
            elif hi[1] - l[i] >= t:
                out.append((hi[0], hi[1], "H", i))
                direction, lo = -1, (i, l[i])
        else:
            if l[i] < lo[1]:
                lo = (i, l[i])
            elif h[i] - lo[1] >= t:
                out.append((lo[0], lo[1], "L", i))
                direction, hi = 1, (i, h[i])
    return out


def last_closed(f, t_close):
    """Chỉ số nến cuối của khung f đã đóng trước hoặc đúng t_close; None nếu chưa có."""
    lo, hi, j = 0, len(f["t"]) - 1, None
    step = timedelta(seconds=f["sec"])
    while lo <= hi:
        m = (lo + hi) // 2
        if f["t"][m] + step <= t_close:
            j, lo = m, m + 1
        else:
            hi = m - 1
    return j


def above(f, j, price=None):
    """Nến j của khung f đóng cửa trên cả EMA34 và EMA89 (và price, nếu có, cũng trên hai EMA đó)."""
    if j is None or f["e89"][j] is None:
        return False
    ok = f["c"][j] > f["e34"][j] and f["c"][j] > f["e89"][j]
    if price is not None:
        ok = ok and price > f["e34"][j] and price > f["e89"][j]
    return ok


def higher_frames_ok(others, t_close, price):
    return all(above(f, last_closed(f, t_close), price) for f in others)


def ema_order(f, i):
    return f["e89"][i] is not None and f["e34"][i] > f["e89"][i]


def structure(F, known, i, P):
    """Cấu trúc 1-2-3 tại nến i từ các điểm xoay đã xác nhận: đỉnh neo, đáy hồi, đỉnh (2), đáy cao hơn (3); None nếu chưa đủ."""
    if len(known) < 4:
        return None
    iL = len(known) - 1 if known[-1][2] == "L" else len(known) - 2
    if iL < 3:
        return None
    p3, p2, p0 = known[iL], known[iL - 1], known[iL - 2]
    if p2[2] != "H" or p0[2] != "L" or p3[1] <= p0[1]:
        return None
    if i - p3[0] > P["max_wait"] or p3[0] >= i:
        return None
    hs = [p for p in known[:iL - 2] if p[2] == "H" and p[0] >= i - P["lookback"] and p[0] < p0[0]]
    if not hs:
        return None
    a = max(hs, key=lambda p: p[1])
    p1 = min(range(a[0], p3[0] + 1), key=lambda k: F["l"][k])
    atr = F["atr"][i]
    if atr is None or i - p1 > P["max_p1_age"] or a[1] - F["l"][p1] < P["min_drop_atr"] * atr or p2[1] >= a[1]:
        return None
    return {"a": a, "p1": p1, "p2": p2, "p3": p3, "p0": p0}


def tops(h, lo, hi):
    """Đỉnh cục bộ (cao hơn 2 nến mỗi bên) trong [lo, hi]; chỉ dùng nến tới hi + 2."""
    return [k for k in range(max(lo, 2), hi + 1) if h[k] >= max(h[k - 2:k]) and h[k] > max(h[k + 1:k + 3])]


def trend_line(F, s, i, P):
    """Đường qua 2 đỉnh của nhịp hồi KHÔNG cắt nến nào cho tới nến phá; nến phá là lần đầu giá đóng cửa vượt đường, xảy ra sau đáy hồi và tối đa
    break_window nến trước nến i; sau đó không nến nào đóng cửa quay hẳn về phía cũ. Trả về đường nhiều điểm chạm và dài nhất, hoặc None."""
    h, cl, o, atr = F["h"], F["c"], F["o"], F["atr"]
    a, p1, p2 = s["a"], s["p1"], s["p2"]
    cand = sorted(set(tops(h, a[0], i - 2)) | {a[0]})
    best = None
    for b in cand:
        if b >= p1 or h[b] <= p2[1]:
            continue
        for q in cand:
            if q - b < P["line_min_span"] or h[b] - h[q] < P["line_min_drop_atr"] * atr[i]:
                continue
            slope = (h[q] - h[b]) / (q - b)
            line = lambda k, b=b, slope=slope: h[b] + slope * (k - b)
            brk, clean = None, True
            for k in range(b + 1, i + 1):
                v = line(k)
                if cl[k] > v + P["break_buf_atr"] * atr[k]:
                    brk = k
                    break
                if h[k] > v + P["wick_tol_atr"] * atr[k] or max(o[k], cl[k]) > v + P["body_tol_atr"] * atr[k]:
                    clean = False
                    break
            if not clean or brk is None or brk <= max(q, p1) or i - brk > P["break_window"]:
                continue
            if any(cl[k] < line(k) - P["fail_tol_atr"] * atr[k] for k in range(brk + 1, i + 1)):
                continue
            touches = sum(1 for t in cand if b <= t < brk and abs(h[t] - line(t)) <= P["touch_tol_atr"] * atr[t])
            key = (touches, q - b)
            if best is None or key > best[0]:
                best = (key, {"b": b, "q": q, "slope": slope, "break": brk, "touches": touches})
    return None if best is None else best[1]


def conditions(F, s, i, P):
    """Ba điều kiện phụ tại nến i và đường xu hướng (nếu có)."""
    atr = F["atr"]
    p1, p2, p3 = s["p1"], s["p2"], s["p3"]
    ln = trend_line(F, s, i, P)
    vgt = F["e34"][p1] is not None and F["l"][p1] <= F["e34"][p1] + P["vgt_tol_atr"] * atr[p1]
    crossed = p2[1] > F["e34"][p2[0]] + 0.1 * atr[p2[0]]
    back = F["l"][p3[0]] <= F["e34"][p3[0]] + P["vgt_tol_atr"] * atr[p3[0]]
    if not back and ln is not None and ln["break"] < p3[0]:
        back = F["l"][p3[0]] <= F["h"][ln["b"]] + ln["slope"] * (p3[0] - ln["b"]) + P["vgt_tol_atr"] * atr[p3[0]]
    return {"trend": ln is not None, "vgt": bool(vgt), "retest": bool(crossed and back)}, ln


def pack(tf, side, F, s, i, cond, ln, P, pending=False):
    """Đóng gói một ca về giá thật. pending: chưa phá đỉnh (2), mốc vào là chính đỉnh đó."""
    sg = 1 if side == "LONG" else -1
    iso = lambda k: F["t"][k].strftime("%Y-%m-%d %H:%M")
    point = lambda k, price: [k, sg * price, iso(k)]
    entry = s["p2"][1] if pending else F["c"][i]
    stop = F["l"][s["p3"][0]] - P["stop_buf_atr"] * F["atr"][i]
    wide = F["l"][s["p1"]] - P["stop_buf_atr"] * F["atr"][i]
    out = {"tf": tf, "side": side, "i": i, "t": iso(i), "t_close": (F["t"][i] + timedelta(seconds=F["sec"])).strftime("%Y-%m-%d %H:%M"),
           "pending": pending, "cond": cond, "have": sum(cond.values()),
           "a": point(s["a"][0], s["a"][1]), "p1": point(s["p1"], F["l"][s["p1"]]), "p2": point(s["p2"][0], s["p2"][1]),
           "p3": point(s["p3"][0], F["l"][s["p3"][0]]),
           "entry": sg * entry, "stop": sg * stop, "stop_wide": sg * wide, "target": sg * s["a"][1], "r2": sg * (entry + 2 * (entry - stop)),
           "atr": F["atr"][i], "range_atr": (F["h"][i] - F["l"][i]) / F["atr"][i],
           "ema34": sg * F["e34"][i], "ema89": sg * F["e89"][i], "line": None}
    if ln is not None:
        out["line"] = {"b": point(ln["b"], F["h"][ln["b"]]), "q": point(ln["q"], F["h"][ln["q"]]), "slope": sg * ln["slope"],
                       "break": ln["break"], "break_t": iso(ln["break"]), "touches": ln["touches"]}
    return out


def scan_frame(D, tf, side, P, warm_from):
    """Đi từng nến của khung tf (chỉ dùng dữ liệu tới nến đó). Trả về (các ca đã phá Dow, ca đang chờ ở nến cuối hoặc None,
    chỉ số các nến đạt hai điều kiện bắt buộc về EMA). D là mảng của một phía (SHORT đã lật dấu); warm_from: giờ mở UTC, chỉ xét từ đó."""
    F = D[tf]
    others = [D[o] for o in OTHERS[tf]]
    n = len(F["c"])
    piv = zigzag(F["h"], F["l"], F["atr"], P["zz_atr"]) if n else []
    known, ptr, seen, last_i = [], 0, set(), -10 ** 9
    signals, aligned, pending = [], [], None
    start = next((i for i, t in enumerate(F["t"]) if t >= warm_from), n)
    for i in range(max(start, WARMUP if n > WARMUP else 0), n):
        while ptr < len(piv) and piv[ptr][3] <= i:
            known.append(piv[ptr])
            ptr += 1
        t_close = F["t"][i] + timedelta(seconds=F["sec"])
        price = F["c"][i]
        order = ema_order(F, i)
        m1 = order and above(F, i) and higher_frames_ok(others, t_close, price)
        if m1:
            aligned.append(i)
        s = structure(F, known, i, P)
        if s is None:
            continue
        p2 = s["p2"][1]
        broke_before = any(F["c"][k] > p2 for k in range(s["p3"][0], i))
        if i == n - 1 and not broke_before and price <= p2 and order and higher_frames_ok(others, t_close, None):
            cond, ln = conditions(F, s, i, P)
            pending = pack(tf, side, F, s, i, cond, ln, P, pending=True)
        if not price > p2 or broke_before or price >= s["a"][1] or not m1:
            continue
        key = (s["a"][0], s["p1"])
        if key in seen or i - last_i < P["min_gap"]:
            continue
        seen.add(key)
        last_i = i
        cond, ln = conditions(F, s, i, P)
        signals.append(pack(tf, side, F, s, i, cond, ln, P))
    return signals, pending, aligned


def warm_start(m15_times):
    """Chỉ xét từ khi nến 15m đã đủ WARMUP nến (cả khung 1h cũng bắt đầu từ mốc đó, để 15m kiểm được cho ca 1h)."""
    return m15_times[min(WARMUP, len(m15_times) - 1)]


def why_nothing(D, tf, side_ok, P):
    """Một câu nói vì sao khung tf không có ca nào đáng nêu ở nến cuối."""
    F = D["LONG"][tf]
    n = len(F["c"])
    if not side_ok:
        return "giá không cùng một phía EMA34/89 ở cả 15m, 1h, 4h"
    Fs = D[side_ok][tf]
    if not ema_order(Fs, n - 1):
        return f"EMA34 chưa {'trên' if side_ok == 'LONG' else 'dưới'} EMA89 ở khung {tf}"
    return "chưa có cấu trúc 1-2-3 đang chờ hoặc vừa phá Dow"


def aligned_side(D, tf):
    """Phía mà giá đang cùng phía hai EMA ở hai khung còn lại tại nến cuối của khung tf: 'LONG', 'SHORT' hoặc None."""
    n = len(D["LONG"][tf]["c"])
    if not n:
        return None
    t_close = D["LONG"][tf]["t"][n - 1] + timedelta(seconds=SEC[tf])
    for side in SIDES:
        F = D[side][tf]
        if above(F, n - 1) and higher_frames_ok([D[side][o] for o in OTHERS[tf]], t_close, F["c"][n - 1]):
            return side
    return None


def detect_pair(m15, h1, h4, P=None, D=None):
    """Trạng thái hiện tại của một cặp ở từng khung vào. Mỗi phần tử: tf, state (TRIGGER, PENDING, PASSED, NONE), side, signal (ca tương ứng), why."""
    P = P or PARAMS
    D = D or directions(m15, h1, h4)
    warm = warm_start(m15["time"])
    out = []
    for tf in TFS:
        latest, pend = None, None
        for side in SIDES:
            sigs, pending, _aligned = scan_frame(D[side], tf, side, P, warm)
            n = len(D[side][tf]["c"])
            for s in reversed(sigs):
                if s["have"] >= P["min_optional"]:
                    s["age"] = n - 1 - s["i"]
                    if latest is None or s["age"] < latest["age"]:
                        latest = s
                    break
            if pending is not None and pending["have"] >= P["min_optional"]:
                pend = pending
        row = {"tf": tf, "state": "NONE", "side": None, "signal": None, "why": ""}
        if latest is not None and latest["age"] <= P["ready_age"]:
            row.update(state="TRIGGER", side=latest["side"], signal=latest)
        elif pend is not None:
            row.update(state="PENDING", side=pend["side"], signal=pend)
        elif latest is not None and latest["age"] <= P["passed_bars"]:
            row.update(state="PASSED", side=latest["side"], signal=latest)
        else:
            row["why"] = why_nothing(D, tf, aligned_side(D, tf), P)
        out.append(row)
    return out


# ---------------------------------------------------------------- kết quả quá khứ

def simulate(M, start_t, stop, target):
    """Chạy trên nến 15m từ sau giờ vào: ('win' | 'loss' | 'open', giờ). Một nến chạm cả hai thì tính dừng lỗ trước. M, stop, target cùng phía."""
    lo, hi = 0, len(M["t"])
    while lo < hi:
        m = (lo + hi) // 2
        if M["t"][m] < start_t:
            lo = m + 1
        else:
            hi = m
    for k in range(lo, len(M["t"])):
        if M["l"][k] <= stop:
            return "loss", M["t"][k]
        if M["h"][k] >= target:
            return "win", M["t"][k]
    return "open", None


def net_r(res, risk, dist, spread):
    """Kết quả theo R sau spread (R = khoảng cách dừng lỗ cộng spread); None khi chưa ngã ngũ."""
    if res == "win":
        return (dist - spread) / (risk + spread)
    return -1.0 if res == "loss" else None


def history(pair, m15, h1, h4, P=None, spread_pips=2.0, random_n=0, D=None):
    """Mọi ca đã phá Dow trong dữ liệu (đạt từ min_optional điều kiện phụ), kèm kết quả 1R, 2R và tới đỉnh neo, không nhìn trước. random_n > 0: thêm
    đối chứng vào ngẫu nhiên tại các nến cũng đạt điều kiện EMA, cùng khoảng cách dừng lỗ và chốt lời (khóa rnd_*)."""
    P = P or PARAMS
    D = D or directions(m15, h1, h4)
    warm = warm_start(m15["time"])
    pip = c.pip_size(pair)
    spread = spread_pips * pip
    out = []
    for side in SIDES:
        M = D[side]["15m"]
        sg = 1 if side == "LONG" else -1
        for tf in TFS:
            sigs, _pending, aligned = scan_frame(D[side], tf, side, P, warm)
            F = D[side][tf]
            picked = []
            for x in sigs:
                if x["have"] < P["min_optional"]:
                    continue
                t_close = F["t"][x["i"]] + timedelta(seconds=F["sec"])
                entry, stop, target = sg * x["entry"], sg * x["stop"], sg * x["target"]
                risk = entry - stop
                dist = {"anchor": target - entry, "r1": risk, "r2": 2 * risk}
                for name, td in dist.items():
                    res, when = simulate(M, t_close, stop, entry + td)
                    x["res_" + name] = res
                    x["R_" + name] = net_r(res, risk, td, spread)
                    if name == "anchor":
                        x["outcome_t"] = when.strftime("%Y-%m-%d %H:%M") if when else None
                x["rr"] = (target - entry - spread) / (risk + spread)
                x["risk_pips"] = risk / pip
                x["pair"] = pair
                picked.append((x, risk, dist))
                out.append(x)
            if random_n:
                rnd = random.Random(f"{pair}{tf}{side}")
                for x, risk, dist in picked:
                    bars = rnd.sample(aligned, min(random_n, len(aligned)))
                    for name, td in dist.items():
                        rs = []
                        for i in bars:
                            e = F["c"][i]
                            res, _ = simulate(M, F["t"][i] + timedelta(seconds=F["sec"]), e - risk, e + td)
                            r = net_r(res, risk, td, spread)
                            if r is not None:
                                rs.append(r)
                        x["rnd_" + name] = sum(rs) / len(rs) if rs else None
    out.sort(key=lambda x: (x["t_close"], x["tf"]))
    return out


# ---------------------------------------------------------------- dòng lệnh

def local(s, tz):
    if not s:
        return "?"
    return (datetime.strptime(s, "%Y-%m-%d %H:%M") + timedelta(hours=tz)).strftime("%d/%m %H:%M")


def price_text(pair, x):
    return f"{x:.3f}" if c.pip_size(pair or "EURUSD") >= 0.009 else f"{x:.5f}"


def side_text(side):
    return "MUA" if side == "LONG" else "BÁN"


def missing_text(cond):
    miss = [name.lower() for k, name in CONDITIONS if not cond[k]]
    return "đủ 3/3" if not miss else f"đạt {3 - len(miss)}/3 (thiếu {', '.join(miss)})"


def describe(x, tz=7.0, pair=""):
    """Một dòng tiếng Việt cho một ca (giờ là giờ đóng cửa nến, theo tz)."""
    f = lambda v: price_text(pair, v)
    long_ = x["side"] == "LONG"
    head = f"{pair} {x['tf']} {side_text(x['side'])} · {missing_text(x['cond'])}".strip()
    if x["pending"]:
        body = f"chờ nến đóng cửa {'vượt đỉnh' if long_ else 'thủng đáy'} {f(x['p2'][1])}"
    else:
        body = f"nến đóng {local(x['t_close'], tz)} phá Dow, vào {f(x['entry'])}"
    body += f" · dừng lỗ sát {f(x['stop'])}, rộng {f(x['stop_wide'])} · {'đỉnh' if long_ else 'đáy'} neo {f(x['target'])} · 2R {f(x['r2'])}"
    return f"{head} · {body}"


def explain(m15, h1, h4, P=None, tf="15m", t_open=None, tz=7.0, pair=""):
    """Vì sao một nến của khung tf có hay không có ca TPS: từng phía, từng điều kiện bắt buộc, cấu trúc và ba điều kiện phụ."""
    P = P or PARAMS
    D = directions(m15, h1, h4)
    F0 = D["LONG"][tf]
    if t_open is None:
        i = len(F0["c"]) - 1
    else:
        i = next((k for k, t in enumerate(F0["t"]) if t == t_open), None)
        if i is None:
            raise ValueError(f"không có nến {tf} mở đúng giờ đó trong dữ liệu")
    t_close = F0["t"][i] + timedelta(seconds=SEC[tf])
    lines = [f"nến {tf} mở {local(F0['t'][i].strftime('%Y-%m-%d %H:%M'), tz)}, đóng {local(t_close.strftime('%Y-%m-%d %H:%M'), tz)} (UTC{tz:+g}), "
             f"giá đóng cửa {price_text(pair, F0['c'][i])}"]
    for side in SIDES:
        F = D[side][tf]
        price = F["c"][i]
        rel = "trên" if side == "LONG" else "dưới"
        frames = [(tf, above(F, i))] + [(o, above(D[side][o], last_closed(D[side][o], t_close), price)) for o in OTHERS[tf]]
        ok = all(v for _n, v in frames)
        lines.append(f"{side_text(side)}: giá {rel} hai EMA: " + ", ".join(f"{n} {'có' if v else 'không'}" for n, v in frames)
                     + f" · EMA34 {rel} EMA89 ở {tf}: {'có' if ema_order(F, i) else 'không'}")
        if not ok or not ema_order(F, i):
            continue
        piv = [p for p in zigzag(F["h"], F["l"], F["atr"], P["zz_atr"]) if p[3] <= i]
        s = structure(F, piv, i, P)
        if s is None:
            lines.append("  chưa có cấu trúc 1-2-3 (đỉnh neo, đáy hồi, đỉnh 2, đáy 3 cao hơn)")
            continue
        p2 = s["p2"][1]
        before = any(F["c"][k] > p2 for k in range(s["p3"][0], i))
        state = ("đã phá đỉnh 2 từ nến trước" if before else "nến này phá đỉnh 2" if price > p2 else "chưa phá đỉnh 2")
        if price >= s["a"][1]:
            state += ", đã vượt đỉnh neo"
        cond, ln = conditions(F, s, i, P)
        sg = 1 if side == "LONG" else -1
        lines.append(f"  đỉnh neo {price_text(pair, sg * s['a'][1])} · (1) {price_text(pair, sg * F['l'][s['p1']])} · (2) {price_text(pair, sg * p2)} · "
                     f"(3) {price_text(pair, sg * F['l'][s['p3'][0]])} · {state}")
        lines.append("  điều kiện phụ: " + ", ".join(f"{name} {'có' if cond[k] else 'không'}" for k, name in CONDITIONS))
        if ln:
            lines.append(f"  đường xu hướng qua {local(F['t'][ln['b']].strftime('%Y-%m-%d %H:%M'), tz)} và "
                         f"{local(F['t'][ln['q']].strftime('%Y-%m-%d %H:%M'), tz)} ({ln['touches']} điểm chạm), bị phá ở nến "
                         f"{local(F['t'][ln['break']].strftime('%Y-%m-%d %H:%M'), tz)}")
        else:
            lines.append("  không có đường qua 2 đỉnh nào vừa không cắt nến vừa bị phá gần đây")
    return lines


def _when(text, fmt, flag, shape):
    try:
        return datetime.strptime(text.strip(), fmt).replace(tzinfo=timezone.utc)
    except ValueError:
        raise ValueError(f"{flag} cần dạng {shape} (đang là '{text}')") from None


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="Dò mẫu TPS (Thùng Phá Sảnh) trên nến đã đóng của một cặp, khung 15m và 1h.")
    sub = ap.add_subparsers(dest="cmd")
    for name, help_ in (("detect", "trạng thái hiện tại"), ("explain", "vì sao một nến có hay không có TPS"), ("history", "mọi ca trong dữ liệu đã lưu")):
        q = sub.add_parser(name, help=help_)
        q.add_argument("--dir", required=True, help="thư mục có m15.csv, h1.csv, h4.csv")
        q.add_argument("--symbol", default="", help="tên cặp, để đúng số chữ số và pip (mặc định lấy tên thư mục)")
        q.add_argument("--tz", type=float, default=7.0)
        q.add_argument("--params", default="", help="ghi đè ngưỡng, ví dụ min_optional=2")
        if name == "explain":
            q.add_argument("--tf", choices=TFS, default="15m")
            q.add_argument("--at", help="giờ MỞ của nến cần xét theo --tz, dạng 'YYYY-MM-DD HH:MM'; bỏ trống = nến cuối")
        else:
            q.add_argument("--json", action="store_true")
        if name == "history":
            q.add_argument("--spread-pips", type=float, default=2.0)
    sub.add_parser("selftest", help="kiểm tra bằng nến thật đã lưu, không cần mạng")
    a = ap.parse_args(argv)
    if a.cmd == "selftest":
        return selftest()
    if a.cmd not in ("detect", "history", "explain"):
        ap.print_help()
        return 2
    try:
        P = merged_params(parse_params(a.params))
        at = _when(a.at, "%Y-%m-%d %H:%M", "--at", "'YYYY-MM-DD HH:MM'") if a.cmd == "explain" and a.at else None
        m15, h1, h4 = load_pair_frames(a.dir)
        pair = a.symbol or os.path.basename(os.path.normpath(a.dir))
        pair = pair.replace("/", "").upper()
        for g in pair_lags(m15, h1, h4, a.tz):
            print(f"CẢNH BÁO: dữ liệu lệch thời điểm, {g['text']}: tải lại ba khung cùng lúc", file=sys.stderr)
        if a.cmd == "explain":
            t_open = at - timedelta(hours=a.tz) if at else None
            print("\n".join(explain(m15, h1, h4, P, a.tf, t_open, a.tz, pair)))
            return 0
    except (ValueError, OSError) as exc:
        print("Lỗi:", exc)
        return 2
    if a.cmd == "detect":
        rows = detect_pair(m15, h1, h4, P)
        if a.json:
            print(json.dumps({"version": VERSION, "pair": pair, "frames": rows}, ensure_ascii=False, indent=1))
            return 0
        for r in rows:
            if r["signal"] is None:
                print(f"{pair} {r['tf']}: không có TPS ({r['why']})")
            else:
                label = {"TRIGGER": "CÓ TPS", "PENDING": "CHỜ PHÁ DOW", "PASSED": "ĐÃ QUA (không đuổi)"}[r["state"]]
                print(f"{label} · {describe(r['signal'], a.tz, pair)}")
        return 0
    events = history(pair, m15, h1, h4, P, a.spread_pips)
    if a.json:
        print(json.dumps({"version": VERSION, "pair": pair, "signals": events}, ensure_ascii=False, indent=1))
    else:
        res = {"win": "chạm", "loss": "dính dừng lỗ", "open": "chưa ngã ngũ"}
        print(f"{pair}: {len(events)} ca phá Dow đạt từ {P['min_optional']}/3 điều kiện phụ (spread {a.spread_pips:g} pip)")
        for x in events:
            print(f"  {describe(x, a.tz, pair)} · sau đó 1R {res[x['res_r1']]}, 2R {res[x['res_r2']]}")
    return 0


# ---------------------------------------------------------------- tự kiểm tra (không cần mạng)

# Ca người dùng vẽ: GBP/CHF 1h BÁN, nến mở 23/12/2026 15:00 UTC (22:00 giờ VN).
FIXTURE_TIME = "2026-12-23 15:00"


def mirror_frame(f, k=4.0):
    """Khung nến lật gương quanh k (giá' = k - giá): giảm thành tăng. Mọi quy tắc bất biến khi tịnh tiến giá, nên kết quả phải đối xứng."""
    g = dict(f)
    g["open"] = [k - x for x in f["open"]]
    g["high"] = [k - x for x in f["low"]]
    g["low"] = [k - x for x in f["high"]]
    g["close"] = [k - x for x in f["close"]]
    return g


def head_frame(f, n):
    """Chỉ n nến đầu của khung (dùng để chứng minh bộ dò không nhìn trước)."""
    return {key: (val[:n] if isinstance(val, list) else val) for key, val in f.items()}


def cut_at(m15, h1, h4, t_close):
    """Ba khung chỉ còn các nến đã đóng cửa tới t_close (UTC)."""
    out = []
    for f, tf in ((m15, "15m"), (h1, "1h"), (h4, "4h")):
        n = sum(1 for t in f["time"] if t + timedelta(seconds=SEC[tf]) <= t_close)
        out.append(head_frame(f, n))
    return tuple(out)


def selftest():
    fails = 0

    def check(name, cond, extra=""):
        nonlocal fails
        print(("OK   " if cond else "FAIL ") + name + ("" if cond else f"  [{extra}]"))
        fails += 0 if cond else 1

    check("PARAMS: mọi giá trị là số", all(isinstance(v, (int, float)) for v in PARAMS.values()))
    check("parse_params và merged_params: ép đúng kiểu, không đổi PARAMS gốc",
          parse_params("min_optional=2, break_window=8") == {"min_optional": 2, "break_window": 8}
          and merged_params({"min_optional": 2.0})["min_optional"] == 2 and PARAMS["min_optional"] == 1)
    bad = []
    for fn, arg in ((merged_params, {"khong_co": 1}), (parse_params, "min_optional")):
        try:
            fn(arg)
            bad.append(False)
        except ValueError:
            bad.append(True)
    check("tham số lạ hoặc sai định dạng thì ValueError", all(bad))
    d = os.path.normpath(FIXTURE)
    if not os.path.isfile(os.path.join(d, "m15.csv")):
        print("BỎ QUA: không thấy dữ liệu mẫu chart-setup-tps/evals/gbpchf-tps-user-example/files, không chạy phần dữ liệu thật.")
        print("\nResult: " + ("ALL PASSED" if not fails else f"{fails} FAILED"))
        return 1 if fails else 0
    m15, h1, h4 = load_pair_frames(d)
    hist = history("GBPCHF", m15, h1, h4, spread_pips=1.5)
    mine = [x for x in hist if x["tf"] == "1h" and x["side"] == "SHORT" and x["t"] == FIXTURE_TIME]
    x = mine[0] if mine else {}
    check("GBP/CHF 1h BÁN 23/12 (ca người dùng vẽ) được nhận, đủ 3/3 điều kiện phụ", bool(x) and x["have"] == 3, str(x.get("cond")))
    check("điểm vào, đỉnh 2, đáy 3, điểm 1 và đỉnh neo đúng số đã đối chiếu",
          bool(x) and abs(x["entry"] - 1.10372) < 5e-5 and abs(x["p2"][1] - 1.10411) < 5e-5 and abs(x["p3"][1] - 1.10584) < 5e-5
          and abs(x["p1"][1] - 1.10751) < 5e-5 and abs(x["target"] - 1.10337) < 5e-5, str({k: x.get(k) for k in ("entry", "p2", "p3")}))
    check("bán: dừng lỗ sát dưới dừng lỗ rộng, cả hai trên điểm vào; 2R nằm dưới điểm vào",
          bool(x) and x["entry"] < x["stop"] < x["stop_wide"] and x["r2"] < x["entry"])
    check("EMA34 dưới EMA89 và giá dưới cả hai tại nến vào", bool(x) and x["entry"] < x["ema34"] < x["ema89"])
    ln = (x or {}).get("line") or {}
    if ln:
        i0, b0, price0 = x["i"], ln["b"][0], ln["b"][1]
        crossed = [k for k in range(b0 + 1, ln["break"]) if min(h1["open"][k], h1["close"][k]) < price0 + ln["slope"] * (k - b0) - 0.05 * x["atr"]]
        check("đường xu hướng không cắt thân nến nào trước nến phá, phá trước hoặc tại nến vào", not crossed and ln["break"] <= i0, str(crossed[:5]))
    else:
        check("có đường xu hướng cho ca này", False)
    # không nhìn trước
    t_close = datetime.strptime(x["t_close"], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc) if x else None
    if t_close:
        a15, a1, a4 = cut_at(m15, h1, h4, t_close)
        now = detect_pair(a15, a1, a4)
        h1row = next(r for r in now if r["tf"] == "1h")
        check("cắt dữ liệu ở nến phá Dow: trạng thái CÓ TPS đúng ca đó, mức giá không đổi (không nhìn trước)",
              h1row["state"] == "TRIGGER" and h1row["signal"]["t"] == FIXTURE_TIME and abs(h1row["signal"]["entry"] - x["entry"]) < 1e-9
              and h1row["signal"]["cond"] == x["cond"], str(h1row.get("state")))
        b15, b1, b4 = cut_at(m15, h1, h4, t_close - timedelta(hours=1))
        before = next(r for r in detect_pair(b15, b1, b4) if r["tf"] == "1h")
        check("một nến trước đó: CHỜ PHÁ DOW với đúng mức đỉnh 2 làm mốc", before["state"] == "PENDING" and before["side"] == "SHORT"
              and abs(before["signal"]["p2"][1] - x["p2"][1]) < 1e-9, str(before.get("state")))
        after = next(r for r in detect_pair(a15, a1, a4, merged_params({"ready_age": -1})) if r["tf"] == "1h")
        check("ca đã quá tuổi CÓ TPS thì thành ĐÃ QUA (không đuổi)", after["state"] == "PASSED" and after["signal"]["t"] == FIXTURE_TIME, str(after.get("state")))
        # lật gương: phải ra đúng ca MUA
        rows = detect_pair(mirror_frame(a15), mirror_frame(a1), mirror_frame(a4))
        mr = next(r for r in rows if r["tf"] == "1h")
        check("lật gương: ra CÓ TPS phía MUA tại đúng nến đó, mức giá đối xứng", mr["state"] == "TRIGGER" and mr["side"] == "LONG"
              and abs(mr["signal"]["entry"] - (4.0 - x["entry"])) < 1e-9 and abs(mr["signal"]["stop"] - (4.0 - x["stop"])) < 1e-9, str(mr.get("state")))
        check("đòi đủ 3/3 thì ca đủ 3/3 vẫn còn", next(r for r in detect_pair(a15, a1, a4, merged_params({"min_optional": 3})) if r["tf"] == "1h")["state"] == "TRIGGER")
        lines = explain(a15, a1, a4, None, "1h", None, 7.0, "GBPCHF")
        check("explain nêu điều kiện EMA, cấu trúc 1-2-3 và đường xu hướng", any(s.startswith("BÁN: giá dưới hai EMA") for s in lines)
              and any("(2)" in s for s in lines) and any(s.strip().startswith("đường xu hướng") for s in lines), "\n".join(lines))
        check("describe: BÁN nói 'thủng đáy', MUA nói 'vượt đỉnh'", "thủng đáy" in describe(before["signal"], 7.0, "GBPCHF")
              and "vượt đỉnh" in describe(dict(before["signal"], side="LONG"), 7.0, "GBPCHF"))
    check("history: mỗi ca đều đạt từ 1/3 điều kiện phụ, có kết quả 1R, 2R", bool(hist) and all(e["have"] >= 1 and e["res_r2"] in ("win", "loss", "open")
          for e in hist), str(len(hist)))
    check("history với đối chứng ngẫu nhiên: khóa rnd_r2 được ghi", any(e.get("rnd_r2") is not None for e in history("GBPCHF", m15, h1, h4, random_n=5)))
    check("pair_lags: ba khung cắt cùng lúc thì không báo; khung 4h thiếu 12 nến thì báo đúng khung đó",
          pair_lags(m15, h1, h4) == [] and [g["label"] for g in pair_lags(m15, h1, head_frame(h4, len(h4["close"]) - 12))] == ["H4"])
    print()
    print("Result: " + ("ALL PASSED" if not fails else f"{fails} FAILED"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
