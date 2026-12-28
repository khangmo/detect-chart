#!/usr/bin/env python3
"""ky_thuat.py - bộ đo chung cho các kỹ thuật: điểm xoay, đường xu hướng, phá đường, phá Down, Fibo hồi, Fibo mở rộng.

Đo bằng đúng cách của tps.py (cùng điểm xoay, cùng luật đường: từ 2 điểm chạm, không nến nào đóng cửa vượt đường trước khi phá,
râu dài hơn 1 ATR bị cắt), nên TPS và các lệnh riêng không ra hai kết quả khác nhau trên cùng một biểu đồ. Fibo mở rộng lấy theo
chu kỳ của chart_calc (neo từ đầu chu kỳ trên khung lớn, chỉ sau khi đã phá). Mọi hàm chỉ dùng nến đã đóng tới nến i.
Logic viết cho phía mua; phía bán là phía mua của dữ liệu đã lật dấu (giá trong kết quả cũng ở không gian đó, nhân SIGN để ra giá thật).
Khác TPS ở chỗ không đòi đủ mọi yếu tố: mỗi kỹ thuật được báo riêng, việc đúng xu hướng hay không chỉ ghi chú.
Mọi ngưỡng là [ADD], chưa hiệu chỉnh, chưa backtest.
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import chart_calc as c  # noqa: E402
import tps  # noqa: E402

VERSION = "1.16.0"
P = tps.PARAMS
FRESH = 8               # một cú phá còn "mới" trong chừng này nến
FAIL_ATR = 0.5          # sau khi phá đường, đóng cửa lùi quá đường chừng này ATR là phá hụt
FIB = (0.382, 0.5, 0.618, 0.764)
SIDES = ("LONG", "SHORT")
SIGN = {"LONG": 1, "SHORT": -1}


# ---------------------------------------------------------------- dữ liệu

drop_flat = tps.drop_flat          # một định nghĩa duy nhất, dùng chung với TPS


def load(path, min_bars=100, keep_flat=False):
    """Nến đã đóng, bỏ nến đứng im như tps.py. keep_flat: giữ lại, đúng như chart_calc.py đọc (Fibo mở rộng khớp số của nó)."""
    bars = c.closed_only(c.load_ohlcv(path))
    if not keep_flat:
        bars = drop_flat(bars)
    if len(bars["close"]) < min_bars:
        raise ValueError(f"{path}: chỉ có {len(bars['close'])} nến đã đóng, cần từ {min_bars}")
    return bars


def prepare(bars):
    """{"LONG": mảng, "SHORT": mảng lật dấu} đúng như tps.prepare."""
    return tps.prepare(bars, P)


# ---------------------------------------------------------------- điểm xoay, đường xu hướng

def swings(S, i):
    """(đỉnh xoay, đáy xoay) đã xác nhận trong cửa sổ nhìn lại tới nến i: [(chỉ số, giá)]."""
    lo = max(0, i - P["lookback"] + 1)
    atr = S["atr"]
    thr = [None if atr[k] is None else P["pivot_atr"] * atr[k] for k in range(lo, i + 1)]
    piv, _ = c.zigzag(S["hc"][lo:i + 1], S["lc"][lo:i + 1], thr)
    return [(lo + k, p) for k, p, kd in piv if kd == "H"], [(lo + k, p) for k, p, kd in piv if kd == "L"]


def value(line, k):
    return line["pa"] + line["slope"] * (k - line["a"])


def lines(S, i, SH, SL, params=None):
    """Mọi đường xu hướng của nhịp hồi hợp lệ tại nến i (luật của tps._eval_line): còn nguyên (b None) hoặc đã phá (b). Thử mọi đỉnh xoay
    làm đỉnh neo (TPS chỉ thử 4 đỉnh cao nhất), nên đây là tập rộng hơn của cùng một loại đường."""
    out = []
    for a, pa in SH:
        for j, pj in SH:
            if j <= a or pj >= pa:
                continue
            r = tps._eval_line(S, i, a, pa, j, pj, SH, SL, params or P)
            if r is None:
                continue
            b, failed = r["b"], None
            line = {"a": a, "pa": pa, "j": j, "slope": r["slope"], "touches": r["touches"], "b": b}
            if b is not None:
                failed = next((k for k in range(b + 1, i + 1) if S["c"][k] < value(line, k) - FAIL_ATR * S["atr"][k]), None)
            line["failed"] = failed
            out.append(line)
    return out


def pick_lines(found, i):
    """(đường vừa phá còn hiệu lực, đường còn nguyên) đáng xem nhất; None khi không có."""
    broken = [x for x in found if x["b"] is not None and i - x["b"] <= FRESH and x["failed"] is None]
    intact = [x for x in found if x["b"] is None]
    pha = max(broken, key=lambda x: (len(x["touches"]), x["b"], -x["a"])) if broken else None
    con = max(intact, key=lambda x: (x["touches"][-1][0], len(x["touches"]))) if intact else None
    return pha, con


# ---------------------------------------------------------------- Down, Fibo

def dow(S, i, SH, SL):
    """Cấu trúc Down 1-2-3 mới nhất của nhịp hồi: đáy (1), đỉnh (2), đáy cao hơn (3), rồi nến đóng cửa vượt đỉnh (2) = phá Down.
    Đỉnh (2) phải thấp hơn một đỉnh trước đó (đang hồi). b None là chưa phá. failed: sau khi phá đã đóng cửa thủng đáy (3)."""
    for l2 in reversed(SL[-3:]):
        highs = [x for x in SH if x[0] < l2[0]]
        if not highs:
            continue
        h = highs[-1]
        lows = [x for x in SL if x[0] < h[0]]
        if not lows or not l2[1] > lows[-1][1]:
            continue
        l1 = lows[-1]
        above = [x for x in SH if x[0] < l1[0] and x[1] > h[1]]
        if not above:
            continue
        anchor = max(above, key=lambda x: x[1])
        b = next((k for k in range(l2[0] + 1, i + 1) if S["c"][k] > h[1]), None)
        failed = b is not None and any(S["c"][k] < l2[1] for k in range(b + 1, i + 1))
        return {"l1": l1, "h": h, "l2": l2, "a": anchor, "b": b, "failed": failed}
    return None


def pullback(S, i, anchor):
    """Fibo hồi của nhịp hồi đang diễn ra: đợt đẩy (đáy lớn trước đỉnh neo -> đỉnh neo, cùng cách đo với tps) và đã hồi bao nhiêu."""
    if anchor is None or anchor >= i:
        return None
    leg_i, start = tps._leg_start(S, anchor, P)
    top = S["h"][anchor]
    atr = S["atr"][i]
    if atr is None or top - start < P["min_drop_atr"] * atr:
        return None
    corr_i = min(range(anchor + 1, i + 1), key=lambda k: S["l"][k])
    size = top - start
    broke = any(S["c"][k] > top for k in range(corr_i, i + 1))
    return {"leg_i": leg_i, "start": start, "a": anchor, "top": top, "corr_i": corr_i, "corr": S["l"][corr_i],
            "retr": (top - S["l"][corr_i]) / size, "retr_now": (top - S["c"][i]) / size, "broke_top": broke,
            "levels": {x: top - x * size for x in FIB}}


def trend_ok(S, i):
    """Giá cùng phía cả hai EMA và EMA34 không nằm ngược EMA89 quá dung sai (như tps), ở khung đang xét."""
    e34, e89, atr, cl = S["e34"][i], S["e89"][i], S["atr"][i], S["c"][i]
    return bool(e89 is not None and atr is not None and cl > e34 and cl > e89 and e34 >= e89 - P["ema_order_tol_atr"] * atr)


def mark_depth(S, i, x, anchor):
    """Người dùng (28/12/2026): nhịp hồi lấy lại từ 80% đợt đẩy trở lên thì Down (hay đường của nhịp hồi) đó không có giá trị. Ghi độ
    hồi tới nến phá vào x["depth"] và cờ x["deep"]."""
    pb = pullback(S, x["b"] if x["b"] is not None else i, anchor)
    x["depth"] = pb["retr"] if pb else None
    x["deep"] = c.down_too_deep(x["depth"])


def elements(S, i):
    """Mọi yếu tố của một phía tại nến i. Đường vừa phá sau nhịp hồi quá sâu nằm riêng ở sau_duong, không phải điểm vào."""
    SH, SL = swings(S, i)
    found = lines(S, i, SH, SL)
    for x in found:
        if x["b"] is not None and i - x["b"] <= FRESH and x["failed"] is None:
            mark_depth(S, i, x, x["a"])
    pha, con = pick_lines([x for x in found if not x.get("deep")], i)
    sau = pick_lines([x for x in found if x.get("deep")], i)[0]
    d = dow(S, i, SH, SL)
    if d:
        mark_depth(S, i, d, d["a"][0])
    line = pha or sau or con
    anchor = line["a"] if line else (d["a"][0] if d else (max(SH, key=lambda x: x[1])[0] if SH else None))
    return {"SH": SH, "SL": SL, "pha_duong": pha, "duong": con, "sau_duong": sau, "down": d, "hoi": pullback(S, i, anchor),
            "xu_huong": trend_ok(S, i)}


def down_fresh(el, i):
    d = el["down"]
    return bool(d and d["b"] is not None and i - d["b"] <= FRESH and not d["failed"] and not d.get("deep"))


def rejected(el, i):
    """Cú phá còn mới nhưng bị bỏ vì nhịp hồi từ 80%: [(tên, độ hồi, nến phá)]."""
    out = []
    if el.get("sau_duong"):
        out.append(("phá đường", el["sau_duong"]["depth"], el["sau_duong"]["b"]))
    d = el["down"]
    if d and d.get("deep") and d["b"] is not None and i - d["b"] <= FRESH and not d["failed"]:
        out.append(("phá Down", d["depth"], d["b"]))
    return out


def entry_plan(S, i, el, spread, kinds=("duong", "down")):
    """Điểm vào từ cú phá mới nhất (đường xu hướng hoặc Down), None khi không có. Vào ở giá đóng cửa nến phá, dừng lỗ sát sau đáy
    (bán: đỉnh) gần nhất, rộng sau đáy nhịp hồi, mục tiêu là đỉnh (đáy) neo. spread: cùng đơn vị giá."""
    events = []
    if "duong" in kinds and el["pha_duong"]:
        events.append(("phá đường", el["pha_duong"]["b"]))
    if "down" in kinds and down_fresh(el, i):
        events.append(("phá Down", el["down"]["b"]))
    if not events:
        return None
    b = max(k for _, k in events)
    entry, buf, pb = S["c"][b], P["stop_buf_atr"] * S["atr"][b], el["hoi"]
    if any(n == "phá Down" for n, _ in events):
        low = S["l"][el["down"]["l2"][0]]
    else:
        since = [x for x in el["SL"] if x[0] <= b and (pb is None or x[0] > pb["a"])]
        low = S["l"][since[-1][0]] if since else (pb["corr"] if pb else min(S["l"][max(0, b - 10):b + 1]))
    stop = low - buf
    wide = (min(pb["corr"], low) if pb else low) - buf
    target = pb["top"] if pb and pb["top"] > entry else None
    rr = (target - entry - spread) / (entry - stop + spread) if target is not None and entry > stop else None
    depths = [(el["pha_duong"] if n == "phá đường" else el["down"]).get("depth") for n, _ in events]
    return {"events": [n for n, _ in events], "b": b, "entry": entry, "stop": stop, "stop_wide": wide, "target": target, "rr": rr,
            "depth": max((x for x in depths if x is not None), default=None)}


# ---------------------------------------------------------------- Fibo mở rộng (khung lớn)

def extension(pair, frames, tz=7.0):
    """Chu kỳ Fibo mở rộng đúng như chart_calc (FX: khung bối cảnh 4h; vàng: 1d). frames: {"h1":..., "m15":..., "h4":..., "d1":...}.
    Trả về dict chu kỳ (direction, state, p0, p1, p2, levels) hoặc None khi không đủ dữ liệu."""
    gold = pair.replace("/", "").upper().startswith("XAU")
    primary, entry, context = (frames.get("h4"), frames.get("h1"), frames.get("d1")) if gold else (frames.get("h1"), frames.get("m15"), frames.get("h4"))
    if primary is None or context is None:
        return None
    res = c.analyze(primary, entry, context, pair, "margin", tz, {"entry": None, "stop": None, "equity": None, "risk": None})
    return res.get("cycle")
