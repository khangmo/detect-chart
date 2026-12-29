#!/usr/bin/env python3
"""quet_ky_thuat.py - khảo sát các cặp và tìm điểm vào theo từng kỹ thuật (kẻ trendline, phá trendline, phá Down, Fibo hồi, Fibo mở
rộng), KHÔNG đòi đủ mọi yếu tố như TPS: cú phá nào cũng được báo, đúng xu hướng hay không chỉ ghi chú để người dùng tự quyết.
Ngoại lệ (người dùng, 28/12/2026): cú phá sau nhịp hồi từ 80% đợt đi trước không phải điểm vào, liệt kê ở bảng riêng.
Đo bằng ky_thuat.py (cùng cách đo với tps.py). Vẽ hình từng ca và một trang HTML. Không đặt lệnh. Chưa backtest.

    python quet_ky_thuat.py                                        # 24 cặp và XAUUSD, khung 1h và 15m, mọi kỹ thuật
    python quet_ky_thuat.py --loai pha-down                        # chỉ một kỹ thuật (hoặc nhiều, ngăn bằng dấu phẩy)
    python quet_ky_thuat.py --loai fibo-hoi --pairs EUR/USD,GBPJPY
    python quet_ky_thuat.py --no-fetch --out-dir THU_MUC            # dùng nến đã tải trong THU_MUC/du-lieu
    python quet_ky_thuat.py selftest                                # không cần mạng và matplotlib

Kết quả trong ky-thuat/<ngày-giờ>/: khao-sat.md, khao-sat.json, index.html (hai bảng và hình, bấm vào hình để phóng to), hinh/.
"""
from __future__ import annotations

import argparse
import base64
import contextlib
import html
import json
import math
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import chart_calc as c  # noqa: E402
import ky_thuat as k  # noqa: E402
import render_chart as rc  # noqa: E402
import scan_fx as s  # noqa: E402
import tps  # noqa: E402

VERSION = "1.16.0"
KINDS = {"trendline": "Kẻ trendline", "pha-trendline": "Phá trendline", "pha-down": "Phá Down", "fibo-hoi": "Fibo hồi",
         "fibo-mo-rong": "Fibo mở rộng"}
ENTRY_KINDS = {"pha-trendline": "duong", "pha-down": "down"}
REJECT_NAME = {"duong": "phá đường", "down": "phá Down"}       # tên sự kiện của ky_thuat.rejected theo loại điểm vào
FRAMES = ("1h", "15m")
SIDE_VI = {"LONG": "MUA", "SHORT": "BÁN"}
ARROW = {"LONG": "↑", "SHORT": "↓"}


def is_gold(pair):
    return pair == s.GOLD


def pip_of(pair):
    return 0.1 if is_gold(pair) else (0.01 if pair.replace("/", "").upper().endswith("JPY") else 0.0001)


def fmt(v, dec):
    return "—" if v is None else f"{v:.{dec}f}"


def local(t, tz):
    return (t + timedelta(hours=tz)).strftime("%d/%m %H:%M")


# ---------------------------------------------------------------- dữ liệu

def fetch(pair, data_dir):
    script = ["fetch_gold.py"] if is_gold(pair) else ["fetch_fx.py", pair]
    frames = "h1,h4,d1" if is_gold(pair) else "m15,h1,h4"
    cmd = [sys.executable, "-B", "-I", os.path.join(HERE, script[0]), *script[1:], "--out-dir", data_dir, "--frames", frames]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    except subprocess.TimeoutExpired:
        return False, "quá thời gian chờ khi tải"
    lines = [x for x in (r.stdout or "").splitlines() if x.strip()]
    return r.returncode == 0, (lines[-1] if lines else (r.stderr or "").strip()[-200:])


def load_pair(pair, data_dir, keep_flat=False):
    """{"m15", "h1", "h4", "d1"} có trong thư mục cặp (vàng không có m15)."""
    out = {}
    for name in ("m15", "h1", "h4", "d1"):
        path = os.path.join(data_dir, name + ".csv")
        if os.path.isfile(path) and not (is_gold(pair) and name == "m15"):
            out[name] = k.load(path, 40 if name == "d1" else 100, keep_flat)
    if "h1" not in out or "h4" not in out:
        raise ValueError("thiếu nến h1 hoặc h4")
    return out


def downloaded(run_dir):
    """Các cặp mà nến trong thư mục lượt khảo sát là do script tải về (ghi ở khao-sat.json). Nến người dùng tự chép vào không có tên ở đây."""
    try:
        with open(os.path.join(run_dir, "khao-sat.json"), encoding="utf-8") as fh:
            return set(json.load(fh).get("downloaded") or [])
    except (OSError, ValueError, AttributeError, TypeError):
        return set()


def tidy_old_runs(out_dir, pairs, keep=1, log=print):
    """Như lượt quét forex (người dùng chốt ngày 24/12/2026): lượt cũ hơn cạnh out_dir chỉ giữ bảng và trang index.html (hình đã nằm trong
    trang). Xóa nến do script tải và hình rời của các cặp vừa khảo sát được. Chỉ xét thư mục tên ngày giờ đã chạy xong; đổi tên là giữ được.
    Trả về số tệp đã xóa."""
    root, name = os.path.split(os.path.abspath(out_dir))
    if keep < 1 or not s.SCAN_NAME.fullmatch(name):
        return 0
    older = sorted((n for n in os.listdir(root) if s.SCAN_NAME.fullmatch(n) and n < name
                    and os.path.isfile(os.path.join(root, n, "khao-sat.json"))), reverse=True)
    removed = 0
    for n in older[keep - 1:]:
        run = os.path.join(root, n)
        own, pics = downloaded(run), os.path.join(run, "hinh")
        doomed = [os.path.join(run, "du-lieu", p, x) for p in pairs if p in own for x in s.CANDLE_FILES]
        if os.path.isdir(pics):
            doomed += [os.path.join(pics, f) for f in os.listdir(pics) if f.endswith(".png") and f.split("_")[0] in pairs]
        for path in doomed:
            if os.path.isfile(path):
                with contextlib.suppress(OSError):              # đang mở trong chương trình khác: để lượt sau
                    os.remove(path)
                    removed += 1
        for folder in [os.path.join(run, "du-lieu", p) for p in pairs] + [os.path.join(run, "du-lieu"), pics]:
            with contextlib.suppress(OSError):                  # chỉ xóa được khi đã rỗng
                os.rmdir(folder)
    if removed:
        log(f"Dọn lượt khảo sát cũ trong {root}: xóa {removed} tệp nến và hình rời, giữ bảng và index.html (muốn giữ đủ thì --keep-scans 0).")
    return removed


# ---------------------------------------------------------------- khảo sát một cặp

def survey_pair(pair, bars, kinds, frames, spread_pips, tz, raw=None):
    """Mọi yếu tố của một cặp ở từng khung và phía, cùng các ca điểm vào. Giá trong 'cases' còn ở không gian lật dấu. raw: nến chưa bỏ nến
    đứng im, dùng cho Fibo mở rộng để khớp số của chart_calc."""
    spread = spread_pips * pip_of(pair) if not is_gold(pair) else 0.30
    H = tps.h4_prepare(bars["h4"])
    try:
        cycle = k.extension(pair, raw or bars, tz)
    except (ValueError, KeyError, ZeroDivisionError) as exc:
        cycle = {"error": str(exc)}
    out = {"pair": pair, "cycle": cycle, "price": bars["h1"]["close"][-1], "frames": {}, "cases": [], "rejected": []}
    for frame in frames:
        name = "h1" if frame == "1h" else "m15"
        if name not in bars:
            continue
        data = bars[name]
        i = len(data["close"]) - 1
        secs = c.bar_seconds(data) or (3600 if frame == "1h" else 900)
        t_close = data["time"][i] + timedelta(seconds=secs)
        gate = k.tps.h4_gate(H, t_close)["side"]
        A = k.prepare(data)
        h1_A = k.prepare(bars["h1"]) if frame == "15m" else None
        sides = {}
        for side in k.SIDES:
            S = A[side]
            el = k.elements(S, i)
            aligned = el["xu_huong"] and gate == side
            if aligned and h1_A is not None:
                aligned = k.trend_ok(h1_A[side], len(bars["h1"]["close"]) - 1)
            sides[side] = {"el": el, "aligned": bool(aligned)}
            entry_kinds = tuple(ENTRY_KINDS[x] for x in kinds if x in ENTRY_KINDS)
            plan = k.entry_plan(S, i, el, spread, entry_kinds) if entry_kinds else None
            if plan:
                out["cases"].append({"kind": "vao", "pair": pair, "frame": frame, "side": side, "plan": plan, "el": el, "i": i,
                                     "aligned": bool(aligned), "age": i - plan["b"]})
            wanted = {REJECT_NAME[x] for x in entry_kinds}
            out["rejected"] += [{"pair": pair, "frame": frame, "side": side, "event": name, "depth": depth, "age": i - b,
                                 "aligned": bool(aligned)} for name, depth, b in k.rejected(el, i) if name in wanted]
        pick = gate or next((sd for sd in k.SIDES if k.down_fresh(sides[sd]["el"], i) or sides[sd]["el"]["pha_duong"]
                             or k.rejected(sides[sd]["el"], i)), None)
        out["frames"][frame] = {"i": i, "t_close": t_close, "gate": gate, "pick": pick, "sides": sides, "n": len(data["close"])}
    return out


def context_cases(res, kinds):
    """Ca để vẽ khi chỉ hỏi kỹ thuật không có điểm vào: đường còn nguyên gần giá, nhịp hồi đang chạy, chu kỳ đã phá (mở rộng)."""
    out = []
    for frame, fr in res["frames"].items():
        for side, sd in fr["sides"].items():
            el, i = sd["el"], fr["i"]
            if fr["gate"] not in (None, side):
                continue
            if "trendline" in kinds and el["duong"]:
                out.append({"kind": "duong", "pair": res["pair"], "frame": frame, "side": side, "el": el, "i": i, "aligned": sd["aligned"],
                            "plan": None, "age": i - el["duong"]["touches"][-1][0]})
            pb = el["hoi"]
            if "fibo-hoi" in kinds and pb and not pb["broke_top"] and pb["retr_now"] >= 0.236 and pb["retr"] <= 1.0:
                out.append({"kind": "hoi", "pair": res["pair"], "frame": frame, "side": side, "el": el, "i": i, "aligned": sd["aligned"],
                            "plan": None, "age": i - pb["corr_i"]})
    cy = res.get("cycle") or {}
    if "fibo-mo-rong" in kinds and cy.get("state") == "CONFIRMED":
        side = "LONG" if cy.get("direction") == "UP" else "SHORT"
        out.append({"kind": "mo-rong", "pair": res["pair"], "frame": "4h", "side": side, "el": None, "i": None, "aligned": True,
                    "plan": None, "age": 0})
    return out


# ---------------------------------------------------------------- chữ

def pct(depth):
    return f"{int(depth * 100 + 1e-6)}%"


def line_text(el, side):
    if el["pha_duong"]:
        x = el["pha_duong"]
        return f"phá, {len(x['touches'])} điểm"
    if el["duong"]:
        return f"còn nguyên, {len(el['duong']['touches'])} điểm"
    if el.get("sau_duong"):
        return f"phá, bỏ: hồi {pct(el['sau_duong']['depth'])}"
    return "—"


def down_text(el, i, dec, side):
    d = el["down"]
    if not d or d["failed"]:
        return "—"
    if d.get("deep"):
        return f"bỏ: hồi {pct(d['depth'])}"
    if d["b"] is None:
        return f"chờ phá {k.SIGN[side] * d['h'][1]:.{dec}f}"
    ago = i - d["b"]
    return f"phá {ago} nến trước" if ago <= k.FRESH else "đã phá từ trước"


def fib_text(el):
    pb = el["hoi"]
    if not pb:
        return "—"
    if pb["retr"] > 1.0:
        return "đã lấy hết đợt trước"
    if pb["broke_top"]:
        return "đã qua đỉnh cũ"
    return f"{pb['retr_now'] * 100:.0f}% (sâu nhất {pb['retr'] * 100:.0f}%)"


def cycle_text(cy, dec, price):
    """Các mức mở rộng còn ở phía trước giá (đã qua thì không nêu nữa)."""
    if not cy or cy.get("error"):
        return "—"
    if cy.get("state") == "DEEP_C2":
        return f"bỏ: C2 đầu chu kỳ hồi {pct(cy['depth'])}"
    if cy.get("state") != "CONFIRMED":
        return "chờ phá đỉnh/đáy cũ"
    up = cy.get("direction") == "UP"
    arrow = "↑ " if up else "↓ "
    ahead = [(x, float(v)) for x, v in (cy.get("levels") or {}).items() if float(v) > 0 and (float(v) > price) == up]
    if not ahead:
        return arrow + "đã qua hết các mức"
    return arrow + " · ".join(f"{float(x) * 100:g}: {v:.{dec}f}" for x, v in ahead[:2])


def decimals(bars):
    return bars["h1"].get("decimals", 5)


def survey_row(res, dec, kinds):
    row = [s.display(res["pair"])]
    gate4 = next((fr["gate"] for fr in res["frames"].values()), None)
    row.append({"LONG": "↑", "SHORT": "↓", None: "chưa rõ"}[gate4])
    for frame in FRAMES:
        fr = res["frames"].get(frame)
        if not fr or not fr["pick"]:
            row += ["—"] * 3
            continue
        side = fr["pick"]
        el = fr["sides"][side]["el"]
        a = ARROW[side] + " "
        cells = [line_text(el, side), down_text(el, fr["i"], dec, side), fib_text(el)]
        row += [x if x == "—" else a + x for x in cells]
    row.append(cycle_text(res.get("cycle"), dec, res["price"]))
    return row


SURVEY_HEAD = ["Cặp", "4h", "1h: trendline", "1h: Down", "1h: Fibo hồi", "15m: trendline", "15m: Down", "15m: Fibo hồi", "4h: Fibo mở rộng"]
CASE_HEAD = ["Cặp", "Khung", "Phía", "Sự kiện", "Cách đây", "Thuận xu hướng", "Vào", "Dừng lỗ", "Mục tiêu (đỉnh/đáy cũ)", "RR", "Ghi chú"]


def case_row(x, dec):
    p = x["plan"]
    sg = k.SIGN[x["side"]]
    notes = []
    if p["target"] is None:
        notes.append("đã qua đỉnh/đáy cũ")
    elif p["rr"] is not None and p["rr"] < 1:
        notes.append("RR dưới 1")
    if p["depth"] is not None and p["depth"] > 0.618:          # từ 80% thì đã bị bỏ trước khi tới đây
        notes.append(f"hồi sâu {pct(p['depth'])}")
    return [s.display(x["pair"]), x["frame"], SIDE_VI[x["side"]], " + ".join(p["events"]), f"{x['age']} nến",
            "có" if x["aligned"] else "KHÔNG", fmt(sg * p["entry"], dec), fmt(sg * p["stop"], dec),
            fmt(None if p["target"] is None else sg * p["target"], dec), "—" if p["rr"] is None else f"{p['rr']:.2f}",
            "; ".join(notes)]


def sort_cases(cases):
    return sorted(cases, key=lambda x: (not x["aligned"], x["age"], x["pair"], x["frame"]))


# ---------------------------------------------------------------- hình

def draw(case, res, bars, path, tz, dec):
    plt, Rect = rc.plt, rc.Rectangle
    frame = case["frame"]
    data = bars["h4" if frame == "4h" else ("h1" if frame == "1h" else "m15")]
    n = len(data["close"])
    o, h, l, cl, tm = data["open"], data["high"], data["low"], data["close"], data["time"]
    side, sg, el = case["side"], k.SIGN[case["side"]], case["el"]
    lo = max(0, n - 120)
    anchors = []
    if el:
        for ln in (el["pha_duong"], el["duong"]):
            if ln:
                anchors.append(ln["a"])
        if el["hoi"]:
            anchors.append(el["hoi"]["leg_i"])
    if anchors:
        lo = max(0, min(lo, max(min(anchors) - 5, n - 200)))
    cy = res.get("cycle") or {}
    points = []                                                  # ba điểm neo chu kỳ (chỉ khi vẽ hình mở rộng)
    if case["kind"] == "mo-rong":
        stamps = [(t + timedelta(hours=tz)).strftime("%Y-%m-%d %H:%M") for t in tm]
        for key, label in (("p0", "0 · đầu chu kỳ"), ("p1", "1"), ("p2", "2")):
            pt = cy.get(key) or {}
            if pt.get("t") in stamps:
                points.append((stamps.index(pt["t"]), float(pt["price"]), label))
        if points:
            lo = max(0, min(min(i for i, _, _ in points) - 16, lo))
    fig, ax = plt.subplots(figsize=(13, 7.2), dpi=120)
    tiny = (max(h[lo:]) - min(l[lo:])) * 0.0008
    for i in range(lo, n):
        col = rc.UP if cl[i] >= o[i] else rc.DOWN
        ax.vlines(i - lo, l[i], h[i], color=col, lw=0.9, zorder=3)
        a, b = sorted((o[i], cl[i]))
        ax.add_patch(Rect((i - lo - 0.31, a), 0.62, max(b - a, tiny), fc=col, ec=col, lw=0.4, zorder=3))
    for series, col in ((c.ema(cl, 34), rc.C34), (c.ema(cl, 89), rc.C89)):
        ax.plot(range(n - lo), [math.nan if v is None else v for v in series[lo:]], color=col, lw=1.2, zorder=2)
    right = n - lo + 2
    levels = []                                                  # (giá, nhãn, màu, kiểu nét, từ x)

    if el:
        line = el["pha_duong"] or el["duong"]
        if line:
            xs = [line["a"], min(n - 1 + 4, (line["b"] or n - 1) + 8)]
            ax.plot([x - lo for x in xs], [sg * k.value(line, x) for x in xs], color=rc.PURPLE, lw=1.8, zorder=4)
            for num, (i, p) in enumerate(line["touches"], 1):
                ax.plot(i - lo, sg * p, "o", ms=8, mfc="none", mec=rc.PURPLE, mew=1.6, zorder=5)
            if line["b"] is not None:
                ax.plot(line["b"] - lo, cl[line["b"]], "^" if sg > 0 else "v", ms=11, color=rc.PURPLE, zorder=6)
                ax.annotate("phá đường", (line["b"] - lo, cl[line["b"]]), textcoords="offset points", xytext=(6, 16 * sg),
                            ha="left", color=rc.PURPLE, fontsize=9, fontweight="bold")
        d = el["down"]
        if case.get("dow"):
            b, level, done = case["dow"]
            ax.hlines(sg * level, b - lo, right, colors=rc.NAVY, linestyles=(0, (6, 3)), lw=1.3, zorder=4)
            levels.append((sg * level, "Down (TPS): đã hình thành" if done else f"Down (TPS): chờ đóng cửa {'vượt' if sg > 0 else 'thủng'}", rc.NAVY))
        if d and not d["failed"] and not d.get("deep"):         # nhịp hồi từ 80%: không vẽ như một Down
            low_of, high_of = (l, h) if sg > 0 else (h, l)
            for label, (i, _), series, dy in (("1", d["l1"], low_of, -14), ("2", d["h"], high_of, 8), ("3", d["l2"], low_of, -14)):
                if i >= lo:
                    ax.annotate(label, (i - lo, series[i]), textcoords="offset points", xytext=(0, dy * sg), ha="center",
                                color=rc.NAVY, fontsize=11, fontweight="bold", zorder=6)
            level = sg * d["h"][1]
            ax.hlines(level, d["h"][0] - lo, right, colors=rc.NAVY, linestyles=(0, (6, 3)), lw=1.3, zorder=4)
            levels.append((level, "Down", rc.NAVY))
            if d["b"] is not None:
                ax.plot(d["b"] - lo, cl[d["b"]], "D", ms=8, color=rc.NAVY, zorder=6)
        pb = el["hoi"]
        if pb and pb["retr"] <= 1.0:
            for x, v in pb["levels"].items():
                price = sg * v
                ax.hlines(price, pb["a"] - lo, right, colors=rc.MUTED, linestyles=(0, (1, 3)), lw=1.0, zorder=1)
                levels.append((price, f"hồi {x * 100:g}", rc.MUTED))
            shift = 22 if d and not d["failed"] and d["h"][0] == pb["a"] else 9      # không đè lên số của Down
            ax.annotate("đỉnh neo" if sg > 0 else "đáy neo", (pb["a"] - lo, sg * pb["top"]), textcoords="offset points",
                        xytext=(0, shift * sg), ha="center", color=rc.MUTED, fontsize=9)
    plan = case["plan"]
    if plan:
        for price, label, col in ((sg * plan["entry"], "Vào", "#1565c0"), (sg * plan["stop"], "Dừng lỗ", rc.RED),
                                  (None if plan["target"] is None else sg * plan["target"], "Mục tiêu", "#2e7d32")):
            if price is None:
                continue
            ax.hlines(price, plan["b"] - lo, right, colors=col, lw=1.6, zorder=5)
            levels.append((price, f"{label} {price:.{dec}f}" + (f" · RR {plan['rr']:.2f}" if label == "Mục tiêu" and plan["rr"] else ""), col))

    lows, highs = min(l[lo:]), max(h[lo:])
    span = highs - lows
    if cy.get("state") == "CONFIRMED":
        up = cy.get("direction") == "UP"
        ahead = [float(v) for v in (cy.get("levels") or {}).values() if float(v) > 0 and (float(v) > cl[-1]) == up]
        wanted = (min(ahead) if up else max(ahead)) if ahead and case["kind"] == "mo-rong" else None
        for x, v in (cy.get("levels") or {}).items():
            v = float(v)
            if v == wanted or lows - span * 0.35 <= v <= highs + span * 0.35:
                ax.hlines(v, 0, right, colors="#8e24aa", linestyles=(0, (8, 4)), lw=1.0, zorder=1)
                levels.append((v, f"mở rộng {float(x) * 100:g}: {v:.{dec}f}" + (" (mức kế tiếp)" if v == wanted else ""), "#8e24aa"))
        for i, price, label in points:
            ax.plot(i - lo, price, "o", ms=9, mfc="none", mec="#8e24aa", mew=1.8, zorder=6)
            ax.annotate(label, (i - lo, price), textcoords="offset points", xytext=(0, 10), ha="center", color="#8e24aa",
                        fontsize=10, fontweight="bold", zorder=6)
        if wanted is not None:
            highs, lows = max(highs, wanted), min(lows, wanted)
    top = max([highs] + [p for p, _, _ in levels if p <= highs + span * 0.6])
    bottom = min([lows] + [p for p, _, _ in levels if p >= lows - span * 0.6])
    ax.set_autoscale_on(False)
    pad = (top - bottom) * 0.06
    ax.set_ylim(bottom - pad, top + pad)
    ax.set_xlim(-1, right + max(16, int((n - lo) * 0.22)))
    gap, used = (top - bottom) * 0.028, []
    rank = {"#1565c0": 0, rc.RED: 0, "#2e7d32": 0, rc.NAVY: 1, "#8e24aa": 2, rc.MUTED: 3}   # nhãn sát nhau: vào, dừng lỗ, mục tiêu được giữ
    for price, label, col in sorted(levels, key=lambda z: rank.get(z[2], 1)):
        if bottom - pad <= price <= top + pad and all(abs(price - u) > gap for u in used):
            used.append(price)
            ax.text(right + 0.5, price, label, va="center", fontsize=8.5, color=col, zorder=7)
    ticks = list(range(0, n - lo, max(1, (n - lo) // 10)))
    ax.set_xticks(ticks)
    ax.set_xticklabels([local(tm[lo + x], tz) for x in ticks], fontsize=8)
    ax.yaxis.tick_right()
    ax.tick_params(axis="y", labelsize=8)
    ax.yaxis.set_major_formatter(rc.FuncFormatter(lambda v, _: f"{v:.{dec}f}"))
    ax.grid(color=rc.GRID, lw=0.7)
    what = " + ".join(plan["events"]) if plan else {"duong": "đường xu hướng", "hoi": "Fibo hồi", "mo-rong": "Fibo mở rộng",
                                                     "tong-hop": "TPS, đủ yếu tố (chỉ để xem)"}[case["kind"]]
    gate = "" if case["kind"] in ("mo-rong", "tong-hop") else (" · thuận xu hướng" if case["aligned"] else " · KHÔNG thuận xu hướng")
    closed = tm[-1] + timedelta(seconds=c.bar_seconds(data) or {"4h": 14400, "1h": 3600}.get(frame, 900))
    ax.set_title(f"{s.display(case['pair'])} {frame} · {SIDE_VI[side]} · {what}{gate} · nến đã đóng đến {local(closed, tz)} (UTC+{tz:g})",
                 loc="left", fontsize=11.5, fontweight="bold", color=rc.INK)
    fig.text(0.01, 0.01, "Tím: đường xu hướng · xanh đậm: Down (1-2-3) · chấm xám: Fibo hồi · tím đứt: Fibo mở rộng (chu kỳ khung lớn) · "
             "cam: EMA34, xanh: EMA89 · Kịch bản có điều kiện, không phải lời khuyên đầu tư", fontsize=7.5, color=rc.MUTED)
    fig.tight_layout(rect=(0, 0.025, 1, 1))
    fig.savefig(path)
    plt.close(fig)


def overview(pair, pdir, side, out, tz, frame="15m"):
    """Hình đủ yếu tố đi kèm một ca TPS: đúng đường của TPS, thêm Down, Fibo hồi và Fibo mở rộng. Chỉ hiển thị, không lọc thêm."""
    bars = load_pair(pair, pdir)                                  # bỏ nến đứng im, đúng như tps.py đọc
    data = bars["h1" if frame == "1h" else "m15"]
    S = k.prepare(data)[side]
    i = len(data["close"]) - 1
    el = k.elements(S, i)
    r = tps.detect_at(S, i, k.P)
    if "a" in r:                                             # lấy đúng đường TPS đã chọn để hai hình không lệch nhau
        same = [x for x in k.lines(S, i, el["SH"], el["SL"]) if x["a"] == r["a"] and x["j"] == r["j"]]
        if same:
            el["pha_duong"], el["duong"] = (same[0], None) if same[0]["b"] is not None else (None, same[0])
            el["hoi"] = k.pullback(S, i, same[0]["a"])
    el["down"] = None                                        # trên hình TPS chỉ có mức Dow của chính TPS, tránh hai "Down" khác nhau
    case = {"kind": "tong-hop", "pair": pair, "frame": frame, "side": side, "el": el, "i": i, "plan": None, "aligned": True, "age": 0}
    if r.get("post_break_high") is not None and r.get("state") in ("BROKEN", "TESTING", "TRIGGER", "PASSED"):
        case["dow"] = (r["b"], r["post_break_high"], r["state"] in ("TRIGGER", "PASSED"))
    draw(case, {"cycle": k.extension(pair, load_pair(pair, pdir, keep_flat=True), tz)}, bars, out, tz, decimals(bars))


def overview_main(argv) -> int:
    ap = argparse.ArgumentParser(prog="quet_ky_thuat.py tps-hinh", description="Hình đủ yếu tố cho một cặp đang có TPS.")
    ap.add_argument("--dir", required=True, help="thư mục cặp có m15.csv, h1.csv, h4.csv")
    ap.add_argument("--pair", required=True)
    ap.add_argument("--side", required=True, choices=k.SIDES)
    ap.add_argument("--frame", default="15m", choices=FRAMES)
    ap.add_argument("--out", required=True)
    ap.add_argument("--tz", type=float, default=7.0)
    a = ap.parse_args(argv)
    if not rc.HAVE_MPL:
        other = rc.drawing_python()
        if other and os.path.abspath(other) != os.path.abspath(sys.executable):
            return subprocess.run([other, "-B", "-I", os.path.abspath(__file__), "tps-hinh", *argv]).returncode
        print("Không có matplotlib: python -m pip install matplotlib.", file=sys.stderr)
        return 3
    rc.setup_mpl()
    try:
        overview(a.pair, a.dir, a.side, a.out, a.tz, a.frame)
    except (OSError, ValueError, KeyError) as exc:
        print(f"Lỗi dữ liệu: {exc}", file=sys.stderr)
        return 2
    print(os.path.abspath(a.out))
    return 0


# ---------------------------------------------------------------- trang và báo cáo

PAGE = """<!doctype html>
<html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Khảo sát kỹ thuật {when}</title>
<style>
body{{margin:0;padding:0 14px 30px;background:#f4f5f7;color:#1a1f2b;font-family:"Segoe UI",Arial,sans-serif}}
h1{{font-size:20px;margin:14px 0 4px}} h2{{font-size:16px;margin:22px 0 8px}} .note{{font-size:13px;color:#555;margin:0 0 6px}}
.wrap{{overflow-x:auto;background:#fff;border:1px solid #d8dbe2;border-radius:6px}}
table{{border-collapse:collapse;width:100%;font-size:12.5px}} th,td{{border-bottom:1px solid #e6e8ee;padding:5px 8px;text-align:left;white-space:nowrap}}
th{{background:#eef0f4;position:sticky;top:0}} tr.off td{{color:#8a8f99}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(420px,1fr));gap:10px}}
figure{{margin:0;background:#fff;border:1px solid #d8dbe2;border-radius:6px;overflow:hidden}}
figure img{{display:block;width:100%;cursor:zoom-in}} figcaption{{font-size:12px;padding:5px 8px;color:#444}}
#box{{position:fixed;inset:0;background:rgba(10,12,16,.95);display:none;z-index:9}} #box.on{{display:block}}
#box img{{position:absolute;inset:36px 0 0;margin:auto;max-width:100%;max-height:calc(100% - 36px);cursor:zoom-out}}
#cap{{position:absolute;top:8px;left:12px;color:#fff;font-size:14px}}
</style></head><body>
<h1>Khảo sát kỹ thuật: {kinds}</h1>
<p class="note">{note}</p>
<h2>Điểm vào tìm được ({n_cases})</h2>{cases}
<h2>Khảo sát từng cặp</h2>{survey}
<h2>Hình ({n_fig})</h2><div class="grid">{figures}</div>
<div id="box" role="dialog" aria-modal="true"><span id="cap"></span><img alt=""></div>
<script>
const ims=[...document.querySelectorAll("figure img")],box=document.getElementById("box"),big=box.querySelector("img"),cap=document.getElementById("cap");
let at=0;
function show(i){{at=(i+ims.length)%ims.length;big.src=ims[at].src;cap.textContent=ims[at].alt+"   (← → đổi hình · Esc đóng)";box.classList.add("on");document.body.style.overflow="hidden";}}
function hide(){{box.classList.remove("on");document.body.style.overflow="";}}
ims.forEach((im,i)=>im.addEventListener("click",()=>show(i)));
box.addEventListener("click",hide);
document.addEventListener("keydown",e=>{{if(!box.classList.contains("on"))return;
if(e.key==="Escape")hide();else if(e.key==="ArrowLeft")show(at-1);else if(e.key==="ArrowRight")show(at+1);}});
</script>
</body></html>
"""


def table_html(head, rows, off=None):
    esc = html.escape
    th = "".join(f"<th>{esc(x)}</th>" for x in head)
    grey = ' class="off"'                                    # ca ngược xu hướng in mờ
    body = "".join("<tr" + (grey if off and off[i] else "") + ">" + "".join(f"<td>{esc(str(v))}</td>" for v in r) + "</tr>"
                   for i, r in enumerate(rows))
    if not rows:
        body = f"<tr><td colspan=\"{len(head)}\">Không có.</td></tr>"
    return f"<div class=\"wrap\"><table><tr>{th}</tr>{body}</table></div>"


REJECT_HEAD = ["Cặp", "Khung", "Phía", "Sự kiện", "Cách đây", "Thuận xu hướng", "Nhịp hồi"]
REJECT_TITLE = "Bỏ vì nhịp hồi từ 80% (Down không còn giá trị)"


def reject_rows(results):
    found = sort_cases([x for r in results for x in r["rejected"]])
    return [[s.display(x["pair"]), x["frame"], SIDE_VI[x["side"]], x["event"], f"{x['age']} nến", "có" if x["aligned"] else "KHÔNG",
             pct(x["depth"])] for x in found]


def build_page(kinds, note, when, case_rows, off, survey_rows, figures, rejected=()):
    esc = html.escape
    figs = "".join(f'<figure><img src="{src}" alt="{esc(cap)}" loading="lazy"><figcaption>{esc(cap)}</figcaption></figure>' for cap, src in figures)
    cases = table_html(CASE_HEAD, case_rows, off)
    if rejected:
        cases += f"<h2>{esc(REJECT_TITLE)} ({len(rejected)})</h2>" + table_html(REJECT_HEAD, list(rejected))
    return PAGE.format(when=esc(when), kinds=esc(", ".join(KINDS[x] for x in kinds)), note=esc(note), n_cases=len(case_rows),
                       cases=cases, survey=table_html(SURVEY_HEAD, survey_rows), n_fig=len(figures),
                       figures=figs or "<p>Không có hình.</p>")


def data_uri(path):
    with contextlib.suppress(ImportError, OSError):
        from PIL import Image
        with Image.open(path) as im:
            im.convert("RGB").convert("P", palette=Image.ADAPTIVE, colors=256).save(path, optimize=True)
    with open(path, "rb") as fh:
        return "data:image/png;base64," + base64.b64encode(fh.read()).decode("ascii")


def md_table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(v).replace("|", "/") for v in r) + " |" for r in rows]
    return "\n".join(out)


# ---------------------------------------------------------------- chạy

def selftest() -> int:
    def series(closes):
        o = [closes[0]] + closes[:-1]
        t0 = datetime(2026, 1, 5)
        return {"time": [t0 + timedelta(hours=i) for i in range(len(closes))], "open": o, "close": closes,
                "high": [max(a, b) + 0.2 for a, b in zip(o, closes)], "low": [min(a, b) - 0.2 for a, b in zip(o, closes)]}

    def path(points):
        out = []
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            out += [y0 + (y1 - y0) * (x - x0) / (x1 - x0) for x in range(x0, x1)]
        return out + [points[-1][1]]

    # đà tăng, nhịp hồi 3 đỉnh thấp dần (130, 125, 120), đáy cao dần 112 -> 114, phá đường rồi phá Down
    shape = [(0, 80), (100, 100), (130, 130), (142, 117), (154, 125), (166, 112), (178, 120), (188, 114), (196, 124), (198, 126)]
    closes = path(shape)
    bars = series(closes)
    A = k.prepare(bars)
    i = len(closes) - 1
    el = k.elements(A["LONG"], i)
    mir = k.prepare(series([250 - x for x in closes]))
    elm = k.elements(mir["SHORT"], i)
    plan = k.entry_plan(A["LONG"], i, el, 0.0)
    cut = k.prepare({x: v[:i - 3] for x, v in bars.items()})["LONG"]
    early, early_full = k.elements(cut, i - 4), k.elements(A["LONG"], i - 4)
    # cùng hình nhịp hồi nhưng đợt đẩy bắt đầu từ đáy 104: hồi về 108 là lấy lại 85% đợt đẩy
    deep_bars = series(path([(0, 80), (70, 118), (100, 104), (130, 130), (142, 108), (154, 121), (166, 109), (178, 119), (188, 110),
                             (196, 122), (198, 125)]))
    eld = k.elements(k.prepare(deep_bars)["LONG"], i)
    pland = k.entry_plan(k.prepare(deep_bars)["LONG"], i, eld, 0.0)
    checks = {
        "đường xu hướng từ 2 điểm trở lên, vừa phá": bool(el["pha_duong"]) and len(el["pha_duong"]["touches"]) >= 2,
        "phá Down 1-2-3 được nhận ra": k.down_fresh(el, i) and el["down"]["l2"][1] > el["down"]["l1"][1],
        "Fibo hồi đo đợt đẩy rồi đo nhịp hồi": bool(el["hoi"]) and 0.3 < el["hoi"]["retr"] < 0.75
        and el["hoi"]["levels"][0.382] > el["hoi"]["levels"][0.618],
        "điểm vào: dừng lỗ dưới giá vào, có lý do": bool(plan) and plan["stop"] < plan["entry"] and "phá Down" in plan["events"],
        "ảnh gương: phía bán ra đúng như phía mua": k.down_fresh(elm, i) and bool(elm["pha_duong"])
        and abs((elm["down"]["h"][1] + 250) - el["down"]["h"][1]) < 1e-6,
        "không nhìn trước: cắt nến phía sau không đổi kết quả": early["down"] == early_full["down"]
        and [x["b"] for x in [early["pha_duong"]] if x] == [x["b"] for x in [early_full["pha_duong"]] if x],
        "nhịp hồi 85%: phá Down và phá đường bị bỏ, không thành điểm vào": bool(eld["down"] and eld["down"]["deep"])
        and not k.down_fresh(eld, i) and pland is None and "phá Down" in [x[0] for x in k.rejected(eld, i)],
    }
    files = os.path.join(os.path.dirname(HERE), "..", "chart-setup-tps", "evals", "eurjpy-tps-from-real-candles", "files")
    if os.path.isfile(os.path.join(files, "m15.csv")):
        m15 = k.load(os.path.join(files, "m15.csv"))
        S = k.prepare(m15)["LONG"]
        j = len(m15["close"]) - 1
        r = tps.detect_at(S, j, k.P)
        SH, SL = k.swings(S, j)
        same = [x for x in k.lines(S, j, SH, SL) if x["a"] == r.get("a") and x["b"] == r.get("b")]
        checks["nến thật EUR/JPY: đường của TPS cũng là đường của bộ đo chung"] = r.get("state") == "TRIGGER" and bool(same)
    with tempfile.TemporaryDirectory() as tmp:
        def run_dir(n, own=("EURUSD",)):
            for f in ("du-lieu/EURUSD/h1.csv", "du-lieu/EURUSD/cua-toi.csv", "du-lieu/GBPUSD/h1.csv", "hinh/EURUSD_1h_MUA_vao.png", "index.html"):
                path = os.path.join(tmp, n, *f.split("/"))
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write("x")
            with open(os.path.join(tmp, n, "khao-sat.json"), "w", encoding="utf-8") as fh:
                json.dump({"downloaded": list(own)}, fh)

        def have(n):
            return sorted(os.path.relpath(os.path.join(d, f), os.path.join(tmp, n)).replace(os.sep, "/")
                          for d, _dirs, files in os.walk(os.path.join(tmp, n)) for f in files)
        for n in ("20261227-0800", "20261228-0800"):
            run_dir(n)
        full = have("20261228-0800")
        gone = tidy_old_runs(os.path.join(tmp, "20261228-0800"), ["EURUSD", "GBPUSD"], 1, lambda *_: None)
        checks["dọn lượt cũ: bỏ nến do script tải và hình rời, giữ bảng, trang, tệp riêng và nến tự chép"] = (
            gone == 2 and have("20261228-0800") == full
            and have("20261227-0800") == ["du-lieu/EURUSD/cua-toi.csv", "du-lieu/GBPUSD/h1.csv", "index.html", "khao-sat.json"])
    page = build_page(["pha-down"], "ghi <chú>", "2026", [["a<b"] + [""] * 10], [True], [], [("hình", "data:x")])
    checks["trang: thoát ký tự, có phóng to hình"] = "a&lt;b" in page and 'id="box"' in page and 'class="off"' in page
    for name, ok in checks.items():
        print(("OK   " if ok else "FAIL ") + name)
    print("Result: " + ("ALL PASSED" if all(checks.values()) else "FAILED"))
    return 0 if all(checks.values()) else 1


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(AttributeError, ValueError):
            stream.reconfigure(encoding="utf-8", errors="replace")
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv == ["selftest"]:
        return selftest()
    if argv[:1] == ["tps-hinh"]:
        return overview_main(argv[1:])
    ap = argparse.ArgumentParser(description="Khảo sát các cặp và tìm điểm vào theo từng kỹ thuật (không đòi đủ mọi yếu tố).")
    ap.add_argument("--loai", default="tat-ca", help="tat-ca (mặc định) hoặc: " + ", ".join(KINDS))
    ap.add_argument("--pairs", help="ví dụ EUR/USD,GBPJPY,XAUUSD (mặc định đủ 24 cặp và XAUUSD)")
    ap.add_argument("--frames", default="1h,15m", help="1h, 15m (mặc định cả hai; vàng chỉ 1h)")
    ap.add_argument("--out-dir", help="thư mục ghi kết quả (mặc định ky-thuat/<ngày-giờ>)")
    ap.add_argument("--no-fetch", action="store_true", help="dùng nến đã tải trong OUT_DIR/du-lieu")
    ap.add_argument("--khong-hinh", action="store_true", help="chỉ bảng, không vẽ hình (không cần matplotlib)")
    ap.add_argument("--keep-scans", type=int, default=1, help="số lượt mới nhất còn giữ nến và hình rời (mặc định 1; 0 là không dọn)")
    ap.add_argument("--max-hinh", type=int, default=60, help="vẽ nhiều nhất chừng này hình (ca thuận xu hướng và mới nhất trước)")
    ap.add_argument("--spread-pips", type=float, default=1.5)
    ap.add_argument("--tz", type=float, default=7.0)
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args(argv)
    kinds = list(KINDS) if a.loai.strip() == "tat-ca" else [x.strip() for x in a.loai.split(",") if x.strip()]
    if not kinds or set(kinds) - set(KINDS):
        ap.error("--loai chỉ nhận tat-ca hoặc " + ", ".join(KINDS))
    frames = [x.strip().lower() for x in a.frames.split(",") if x.strip()]
    if not frames or set(frames) - set(FRAMES):
        ap.error("--frames chỉ nhận 1h, 15m")
    want_fig = not a.khong_hinh
    if want_fig and not rc.HAVE_MPL:
        other = rc.drawing_python()
        if other and os.path.abspath(other) != os.path.abspath(sys.executable):
            return subprocess.run([other, "-B", "-I", os.path.abspath(__file__), *argv]).returncode
        print("Không có matplotlib nên chỉ lập bảng (cài: python -m pip install matplotlib).", file=sys.stderr)
        want_fig = False
    try:
        pairs = s.parse_pairs(a.pairs, gold=True) if a.pairs else list(s.WATCHLIST)
    except ValueError as exc:
        print("Lỗi:", exc, file=sys.stderr)
        return 2
    now = datetime.now()
    out_dir = a.out_dir or os.path.join("ky-thuat", now.strftime("%Y%m%d-%H%M"))
    data_dir = os.path.join(out_dir, "du-lieu")
    os.makedirs(out_dir, exist_ok=True)
    failed, fetched = {}, downloaded(out_dir)
    if not a.no_fetch:
        print(f"Tải nến {len(pairs)} mã...", flush=True)
        with ThreadPoolExecutor(max_workers=max(1, a.workers)) as pool:
            for pair, (ok, msg) in zip(pairs, pool.map(lambda p: fetch(p, os.path.join(data_dir, p)), pairs)):
                if ok:
                    fetched.add(pair)
                else:
                    failed[pair] = msg
    results, bars_of = [], {}
    for pair in pairs:
        if pair in failed:
            continue
        try:
            pdir = os.path.join(data_dir, pair)
            bars_of[pair] = load_pair(pair, pdir)
            results.append(survey_pair(pair, bars_of[pair], kinds, frames, a.spread_pips, a.tz, load_pair(pair, pdir, keep_flat=True)))
        except (OSError, ValueError, KeyError) as exc:
            failed[pair] = str(exc)
    if not results:
        print("Lỗi: không có cặp nào đọc được nến. " + "; ".join(f"{p}: {m}" for p, m in list(failed.items())[:5]), file=sys.stderr)
        return 1

    entry_only = any(x in ENTRY_KINDS for x in kinds)
    cases = sort_cases([x for r in results for x in r["cases"]])
    by_pair = {r["pair"]: r for r in results}
    case_rows = [case_row(x, decimals(bars_of[x["pair"]])) for x in cases]
    survey_rows = [survey_row(r, decimals(bars_of[r["pair"]]), kinds) for r in results]
    rejected = reject_rows(results)
    drawn = cases if entry_only else sort_cases([x for r in results for x in context_cases(r, kinds)])
    last = max((fr["t_close"] for r in results for fr in r["frames"].values()), default=None)
    note = (f"Nến đã đóng đến {local(last, a.tz) if last else '?'} (UTC+{a.tz:g}), dựng lúc {now:%d/%m/%Y %H:%M}. "
            "Khác TPS: không đòi đủ mọi yếu tố, cột 'Thuận xu hướng' chỉ để bạn cân nhắc (giá cùng phía EMA34/89 ở khung vào, 4h, và 1h khi vào 15m). "
            "Vào ở giá đóng cửa nến phá, dừng lỗ sau đáy/đỉnh gần nhất, RR đã trừ spread. Cú phá sau nhịp hồi từ 80% đợt đi trước thì bỏ: "
            "Down đó không còn giá trị. Chưa backtest, không phải lời khuyên đầu tư.")
    if failed:
        note += " Lỗi dữ liệu: " + ", ".join(sorted(failed)) + "."

    figures = []
    if want_fig:
        rc.setup_mpl()
        os.makedirs(os.path.join(out_dir, "hinh"), exist_ok=True)
        for x in drawn[:max(0, a.max_hinh)]:
            pair, res, bars = x["pair"], by_pair[x["pair"]], bars_of[x["pair"]]
            name = f"{pair.replace('/', '')}_{x['frame']}_{SIDE_VI[x['side']].replace('Á', 'A')}_{x['kind']}.png"
            path = os.path.join(out_dir, "hinh", name)
            try:
                draw(x, res, bars, path, a.tz, decimals(bars))
            except Exception as exc:  # noqa: BLE001 - một hình lỗi không làm mất cả trang
                print(f"  {pair} {x['frame']}: không vẽ được: {type(exc).__name__}: {exc}")
                continue
            what = " + ".join(x["plan"]["events"]) if x["plan"] else x["kind"]
            figures.append((f"{s.display(pair)} {x['frame']} {SIDE_VI[x['side']]} · {what}"
                            f"{'' if x['aligned'] else ' · không thuận xu hướng'}", data_uri(path)))

    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(build_page(kinds, note, now.strftime("%Y-%m-%d %H:%M"), case_rows, [not x["aligned"] for x in cases], survey_rows, figures,
                            rejected))
    md = [f"# Khảo sát kỹ thuật: {', '.join(KINDS[x] for x in kinds)}", "", note, "", f"## Điểm vào ({len(cases)})", "",
          md_table(CASE_HEAD, case_rows) if case_rows else "Không có cú phá mới.", ""]
    if rejected:
        md += [f"## {REJECT_TITLE} ({len(rejected)})", "", md_table(REJECT_HEAD, rejected), ""]
    md += ["## Từng cặp", "", md_table(SURVEY_HEAD, survey_rows)]
    with open(os.path.join(out_dir, "khao-sat.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")
    with open(os.path.join(out_dir, "khao-sat.json"), "w", encoding="utf-8") as fh:
        json.dump({"version": VERSION, "kinds": kinds, "cases": [dict(zip(CASE_HEAD, r)) for r in case_rows],
                   "survey": [dict(zip(SURVEY_HEAD, r)) for r in survey_rows], "rejected": [dict(zip(REJECT_HEAD, r)) for r in rejected],
                   "failed": failed, "downloaded": sorted(fetched)}, fh, ensure_ascii=False, indent=1)
    tidy_old_runs(out_dir, [r["pair"] for r in results], a.keep_scans)
    good = sum(x["aligned"] for x in cases)
    print(f"Xong: {len(results)} cặp, {len(cases)} điểm vào ({good} thuận xu hướng), {len(figures)} hình"
          + (f", bỏ {len(rejected)} cú phá vì nhịp hồi từ 80%" if rejected else "")
          + (f", {len(failed)} cặp lỗi" if failed else ""))
    for r in case_rows[:12]:
        print("  " + " | ".join(str(v) for v in r[:10]))
    print(os.path.abspath(os.path.join(out_dir, "index.html")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
