#!/usr/bin/env python3
"""trendline.py - kẻ đường xu hướng lên hình H1, H4 của một cặp bất kỳ, để người dùng so với đường tự kẻ.

Khác tps.py: tps.py chỉ tìm đường của nhịp hồi trên 15m để dò mẫu TPS. Lệnh này vẽ cả hai loại đường trên khung bất kỳ:
đường TRÊN (qua các đỉnh thấp dần) và đường DƯỚI (qua các đáy cao dần), mỗi đường ghi HỢP LỆ (từ 3 điểm chạm) hoặc NHÁP (2 điểm,
chỉ để theo dõi), còn nguyên hay đã phá, và vai trò so với bộ lọc H4. Mọi ngưỡng là [ADD], chưa hiệu chỉnh, chưa backtest.

    python trendline.py --pairs EUR/USD,XAUUSD                  # tải nến rồi vẽ H1 và H4 vào trendline/<ngày-giờ>/
    python trendline.py --pairs USDJPY --frames h1
    python trendline.py --csv duong/dan/h1.csv --name BTCUSDT   # nến của bạn (cột time, open, high, low, close)
    python trendline.py selftest                                # không cần mạng và matplotlib
"""
from __future__ import annotations

import argparse
import contextlib
import math
import os
import subprocess
import sys
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import chart_calc as c  # noqa: E402
import render_chart as rc  # noqa: E402
import scan_fx as s  # noqa: E402

VERSION = "1.12.4"

PARAMS = {
    "lookback": 150,        # số nến nhìn lại (cũng là số nến vẽ lên hình)
    "pivot_atr": 2.0,       # điểm xoay: đảo chiều từ chừng này ATR(14)
    "wick_cap_atr": 1.0,    # râu dài hơn chừng này ATR quá thân nến bị cắt (râu bất thường)
    "touch_tol_atr": 0.35,  # điểm xoay cách đường không quá chừng này ATR là chạm
    "close_tol_atr": 0.10,  # trước khi phá, không nến nào đóng cửa vượt đường quá chừng này ATR
    "break_buf_atr": 0.05,  # phá: đóng cửa vượt đường ít nhất chừng này ATR
    "min_span": 8,          # hai điểm neo cách nhau ít nhất chừng này nến
    "min_move_atr": 1.5,    # từ điểm neo tới điểm chạm cuối đường phải dốc ít nhất chừng này ATR (không thì là cản ngang)
    "max_age": 60,          # đường chưa phá: điểm chạm cuối cách hiện tại không quá chừng này nến
    "max_break_age": 30,    # đường đã phá: nến phá cách hiện tại không quá chừng này nến
    "far_atr": 8.0,         # đường chưa phá mà giá cách xa hơn chừng này ATR thì bỏ (không còn liên quan)
    "retest_atr": 0.30,     # sau phá, giá về cách đường chừng này ATR là đã quay lại thử
    "fail_atr": 0.50,       # sau phá, đóng cửa ngược lại quá đường chừng này ATR là phá hụt
}
TOP, BOTTOM = "TREN", "DUOI"


# ---------------------------------------------------------------- dò đường

def prepare(bars, P=PARAMS):
    """Nến đã đóng -> mảng tính sẵn; hc, lc là đỉnh đáy đã cắt râu bất thường."""
    h, l, o, cl = bars["high"], bars["low"], bars["open"], bars["close"]
    atr = c.atr(h, l, cl, 14)
    cap = P["wick_cap_atr"]
    hc = [x if a is None else min(x, max(op, cc) + cap * a) for x, op, cc, a in zip(h, o, cl, atr)]
    lc = [x if a is None else max(x, min(op, cc) - cap * a) for x, op, cc, a in zip(l, o, cl, atr)]
    return {"t": bars["time"], "o": o, "h": h, "l": l, "c": cl, "hc": hc, "lc": lc, "atr": atr,
            "e34": c.ema(cl, 34), "e89": c.ema(cl, 89)}


def pivots(S, P=PARAMS):
    thr = [None if a is None else P["pivot_atr"] * a for a in S["atr"]]
    conf, _ = c.zigzag(S["hc"], S["lc"], thr)
    return conf


def _flip(S):
    """Lật dấu giá: đường dưới của dữ liệu thật là đường trên của dữ liệu lật, nên logic chỉ viết một lần."""
    neg = lambda xs: [None if x is None else -x for x in xs]  # noqa: E731
    return {**S, "o": neg(S["o"]), "h": neg(S["l"]), "l": neg(S["h"]), "c": neg(S["c"]), "hc": neg(S["lc"]), "lc": neg(S["hc"])}


def _eval(S, swings, i, j, P):
    """Đường qua hai đỉnh (i, j) của phía trên. None nếu không dùng được."""
    (a, pa), (b_, pb) = i, j
    hc, cl, atr = S["hc"], S["c"], S["atr"]
    n = len(cl)
    if b_ - a < P["min_span"] or pb >= pa:
        return None
    slope = (pb - pa) / (b_ - a)

    def line(x):
        return pa + slope * (x - a)

    brk = None
    for k in range(a + 1, n):
        if atr[k] is None:
            continue
        if k <= b_:
            if cl[k] > line(k) + P["close_tol_atr"] * atr[k]:
                return None                                   # có nến đóng cửa vượt đường ngay giữa hai điểm neo
        elif cl[k] > line(k) + P["break_buf_atr"] * atr[k]:
            brk = k
            break
    end = brk if brk is not None else n
    if any(hc[k] > pa for k in range(a + 1, end)):
        return None                                           # điểm neo không còn là đỉnh
    touches = [(k, p) for k, p in swings if a <= k < end and atr[k] is not None and abs(p - line(k)) <= P["touch_tol_atr"] * atr[k]]
    ks = [k for k, _ in touches]
    if a not in ks or b_ not in ks:
        return None
    last = touches[-1][0]
    if atr[last] is None or (pa - touches[-1][1]) / atr[last] < P["min_move_atr"]:
        return None
    res = {"a": a, "slope": slope, "pa": pa, "touches": touches, "brk": brk, "retest": None, "failed": None}
    if brk is None:
        if n - 1 - last > P["max_age"] or abs(cl[-1] - line(n - 1)) > P["far_atr"] * atr[-1]:
            return None
    else:
        if n - 1 - brk > P["max_break_age"] or brk - last > P["max_age"]:
            return None
        for k in range(brk + 1, n):
            if cl[k] < line(k) - P["fail_atr"] * atr[k]:
                res["failed"] = k
                break
            if res["retest"] is None and S["l"][k] <= line(k) + P["retest_atr"] * atr[k]:
                res["retest"] = k
    return res


def find_lines(S, P=PARAMS):
    """Nhiều nhất một đường HỢP LỆ và một đường NHÁP cho mỗi phía."""
    n = len(S["c"])
    lo = max(0, n - int(P["lookback"]))
    conf = pivots(S, P)
    out = []
    for kind, data, sign in ((TOP, S, 1), (BOTTOM, _flip(S), -1)):
        swings = [(k, sign * p) for k, p, t in conf if t == ("H" if sign == 1 else "L") and k >= lo]
        found = []
        for x, first in enumerate(swings):
            for second in swings[x + 1:]:
                r = _eval(data, swings, first, second, P)
                if r:
                    found.append(r)
        solid = [r for r in found if len(r["touches"]) >= 3]
        draft = [r for r in found if len(r["touches"]) == 2]
        key = lambda r: (r["touches"][-1][0], len(r["touches"]), r["touches"][-1][0] - r["a"])  # noqa: E731
        best = max(solid, key=key) if solid else None
        rough = max(draft, key=key) if draft else None
        if rough and best and rough["touches"][-1][0] <= best["touches"][-1][0]:
            rough = None                                      # đường hợp lệ đã mới bằng hoặc hơn thì không cần đường nháp
        for r, valid in ((best, True), (rough, False)):
            if r is None:
                continue
            slope, pa, a = r["slope"] * sign, r["pa"] * sign, r["a"]
            out.append({"kind": kind, "valid": valid, "a": a, "pa": pa, "slope": slope,
                        "touches": [(k, sign * p) for k, p in r["touches"]], "brk": r["brk"], "retest": r["retest"], "failed": r["failed"]})
    return out


def value(line, k):
    return line["pa"] + line["slope"] * (k - line["a"])


def side_of(S, pair="EURUSD"):
    """Phía của bộ lọc trên một khung, đúng quy tắc của bộ skill (chart_calc.trend_state): giá đóng cửa cùng phía cả hai EMA VÀ EMA 89 dốc
    cùng chiều, theo hồ sơ của loại tài sản. LONG, SHORT hoặc None (chưa rõ)."""
    profile = c.resolve_profile("auto", pair)[0]
    with c._ParamScope(dict(c.PROFILES[profile])):
        atr_now = S["atr"][-1]
        r = c.trend_state(S["c"], flat_lookback=int(c.PARAMS["flat_lookback"]), flat_pct=float(c.PARAMS["flat_pct"]),
                          atr_value=atr_now, flat_atr=c.PARAMS["flat_atr"])
    return {"UP": "LONG", "DOWN": "SHORT"}.get(r["state"])


def role(line, h4_side):
    """Câu đọc đường theo bộ lọc H4."""
    up = line["kind"] == TOP                                    # đường trên bị phá là phá LÊN
    want = "LONG" if up else "SHORT"
    if not line["valid"]:
        return "đường nháp: chỉ theo dõi, chưa làm tín hiệu"
    if h4_side is None:
        return "khung lọc chưa đồng thuận: bỏ qua"
    if h4_side == want:
        return f"đường nhịp hồi, thuận H4: phá {'lên' if up else 'xuống'} rồi quay lại thử mới {'mua' if up else 'bán'}"
    return f"đường dọc xu hướng H4: phá {'lên' if up else 'xuống'} chỉ để cảnh báo hoặc thoát lệnh {'bán' if up else 'mua'}, không đánh ngược"


def status(line, S, tz):
    if line["brk"] is None:
        return "còn nguyên"
    ago = len(S["c"]) - 1 - line["brk"]
    text = f"đã phá lúc {stamp(S, line['brk'], tz)} ({ago} nến trước)"
    if line["failed"] is not None:
        return text + ", sau đó PHÁ HỤT"
    return text + (", đã quay lại thử" if line["retest"] is not None else ", chưa quay lại thử")


def stamp(S, k, tz):
    t = S["t"][k]
    return f"nến {k}" if t is None else (t + timedelta(hours=tz)).strftime("%d/%m %H:%M")


def describe(line, S, h4_side, tz, dec):
    name = "Đường trên (qua đỉnh)" if line["kind"] == TOP else "Đường dưới (qua đáy)"
    pts = " → ".join(f"{stamp(S, k, tz)} ({p:.{dec}f})" for k, p in line["touches"])
    return (f"{name} · {'HỢP LỆ' if line['valid'] else 'NHÁP'} {len(line['touches'])} điểm: {pts}\n"
            f"    giá trị tại nến cuối {value(line, len(S['c']) - 1):.{dec}f} · {status(line, S, tz)}\n"
            f"    {role(line, h4_side)}")


# ---------------------------------------------------------------- hình

def draw(S, lines, title, path, tz, dec, P=PARAMS):
    plt, Rect = rc.plt, rc.Rectangle
    n = len(S["c"])
    lo = max(0, n - int(P["lookback"]))
    fig, ax = plt.subplots(figsize=(14, 7.6), dpi=140)
    tiny = (max(S["h"][lo:]) - min(S["l"][lo:])) * 0.0008
    for k in range(lo, n):
        x, up = k - lo, S["c"][k] >= S["o"][k]
        col = rc.UP if up else rc.DOWN
        ax.vlines(x, S["l"][k], S["h"][k], color=col, lw=1.0, zorder=3)
        a, b = sorted((S["o"][k], S["c"][k]))
        ax.add_patch(Rect((x - 0.31, a), 0.62, max(b - a, tiny), fc=col, ec=col, lw=0.5, zorder=3))
    for key, col in (("e34", rc.C34), ("e89", rc.C89)):
        ax.plot(range(n - lo), [math.nan if v is None else v for v in S[key][lo:]], color=col, lw=1.3, zorder=2)
    colors = {TOP: rc.PURPLE, BOTTOM: rc.NAVY}
    lows, highs = min(S["l"][lo:]), max(S["h"][lo:])
    for line in lines:
        col, end = colors[line["kind"]], n - 1 + 8
        xs = [line["a"] - lo, end - lo]
        ax.plot(xs, [value(line, line["a"]), value(line, end)], color=col, lw=2.0 if line["valid"] else 1.4,
                ls="-" if line["valid"] else (0, (5, 4)), zorder=4)
        for num, (k, p) in enumerate(line["touches"], 1):
            ax.plot(k - lo, p, "o", ms=9, mfc="none", mec=col, mew=1.8, zorder=5)
            ax.annotate(str(num), (k - lo, p), textcoords="offset points", xytext=(0, 9 if line["kind"] == TOP else -15),
                        ha="center", color=col, fontsize=9, fontweight="bold", zorder=6)
        if line["brk"] is not None:
            up = line["kind"] == TOP
            ax.plot(line["brk"] - lo, S["c"][line["brk"]], "^" if up else "v", ms=11, color=rc.RED, zorder=6)
    pad = (highs - lows) * 0.06
    ax.set_ylim(lows - pad, highs + pad)
    ax.set_xlim(-1, n - lo + 9)
    ticks = list(range(0, n - lo, max(1, (n - lo) // 10)))
    ax.set_xticks(ticks)
    ax.set_xticklabels([stamp(S, lo + x, tz) for x in ticks], fontsize=8)
    ax.yaxis.tick_right()
    ax.tick_params(axis="y", labelsize=8)
    ax.yaxis.set_major_formatter(rc.FuncFormatter(lambda v, _: f"{v:.{dec}f}"))
    ax.grid(color=rc.GRID, lw=0.8)
    ax.set_title(title, loc="left", fontsize=12, fontweight="bold", color=rc.INK)
    fig.text(0.01, 0.012, "Đường liền: HỢP LỆ (từ 3 điểm) · đường đứt: NHÁP (2 điểm) · vòng tròn: điểm chạm · tam giác đỏ: nến đóng cửa "
             "phá đường · tím: qua đỉnh, xanh đậm: qua đáy · cam: EMA34, xanh: EMA89 · Không phải lời khuyên đầu tư",
             fontsize=8, color=rc.MUTED)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path)
    plt.close(fig)


# ---------------------------------------------------------------- chạy

def fetch(pair, data_dir):
    script = ["fetch_gold.py"] if pair == s.GOLD else ["fetch_fx.py", pair]
    cmd = [sys.executable, "-B", "-I", os.path.join(HERE, script[0]), *script[1:], "--out-dir", data_dir, "--frames", "h1,h4" if pair == s.GOLD else "m15,h1,h4"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    except subprocess.TimeoutExpired:
        return False, "quá thời gian chờ khi tải"
    lines = [ln for ln in (r.stdout or "").splitlines() if ln.strip()]
    return r.returncode == 0, (lines[-1] if lines else (r.stderr or "").strip()[-200:])


def drop_flat(bars):
    """Bỏ nến đứng im (cao = thấp): ngày lễ, cuối tuần nguồn giá vẫn ghi vài nến như vậy, có khi lệch giá và thành cú phá giả."""
    keep = [i for i, (h, l) in enumerate(zip(bars["high"], bars["low"])) if h > l]
    return {**bars, **{k: [bars[k][i] for i in keep] for k in ("time", "open", "high", "low", "close", "volume", "closed")}}


def load(path):
    bars = drop_flat(c.closed_only(c.load_ohlcv(path)))
    if len(bars["close"]) < 100:
        raise ValueError(f"{path}: chỉ có {len(bars['close'])} nến đã đóng, cần từ 100")
    return prepare(bars), bars["decimals"]


def selftest() -> int:
    def series(closes):
        o = [closes[0]] + closes[:-1]
        return {"time": [None] * len(closes), "open": o, "close": closes, "high": [max(a, b) + 0.2 for a, b in zip(o, closes)],
                "low": [min(a, b) - 0.2 for a, b in zip(o, closes)]}

    def path(points):
        out = []
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            out += [y0 + (y1 - y0) * (x - x0) / (x1 - x0) for x in range(x0, x1)]
        return out + [points[-1][1]]

    base = [(0, 100), (30, 130), (42, 112), (54, 124), (66, 106), (78, 118), (90, 100)]
    three = prepare(series(path(base + [(100, 111), (106, 115)])))
    two = prepare(series(path(base[:5] + [(76, 114)])))
    mirror = prepare(series([200 - x for x in path(base + [(100, 111), (106, 115)])]))
    top = [x for x in find_lines(three) if x["kind"] == TOP]
    rough = [x for x in find_lines(two) if x["kind"] == TOP]
    bot = [x for x in find_lines(mirror) if x["kind"] == BOTTOM]
    checks = {
        "ba đỉnh thấp dần: đường HỢP LỆ": bool(top) and top[0]["valid"] and len(top[0]["touches"]) >= 3,
        "giá đóng cửa vượt đường: ghi là đã phá": bool(top) and top[0]["brk"] is not None,
        "hai đỉnh: chỉ là đường NHÁP": bool(rough) and not rough[0]["valid"] and len(rough[0]["touches"]) == 2,
        "ảnh gương: đường qua đáy, dốc lên, hợp lệ": bool(bot) and bot[0]["valid"] and bot[0]["slope"] > 0,
        "đường nháp không được gọi là tín hiệu": bool(rough) and "nháp" in role(rough[0], "LONG"),
        "ngược H4 thì chỉ cảnh báo": bool(top) and "không đánh ngược" in role(top[0], "SHORT"),
    }
    for name, ok in checks.items():
        print(("OK   " if ok else "FAIL ") + name)
    return 0 if all(checks.values()) else 1


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(AttributeError, ValueError):
            stream.reconfigure(encoding="utf-8", errors="replace")
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv == ["selftest"]:
        return selftest()
    ap = argparse.ArgumentParser(description="Kẻ đường xu hướng lên hình H1, H4.")
    ap.add_argument("--pairs", help="ví dụ EUR/USD,USDJPY,XAUUSD")
    ap.add_argument("--csv", help="một tệp nến của bạn thay cho --pairs")
    ap.add_argument("--name", default="", help="tên ghi trên hình khi dùng --csv")
    ap.add_argument("--frames", default="h1,h4", help="h4, h1, m15 (mặc định h1,h4; thêm m15 khi vào lệnh trên 15m, chỉ cặp tiền)")
    ap.add_argument("--out-dir", help="thư mục ghi hình (mặc định trendline/<ngày-giờ>)")
    ap.add_argument("--no-fetch", action="store_true", help="dùng nến đã tải trong OUT_DIR/du-lieu")
    ap.add_argument("--tz", type=float, default=7.0)
    a = ap.parse_args(argv)
    if bool(a.pairs) == bool(a.csv):
        ap.error("cần đúng một trong --pairs hoặc --csv")
    frames = [f.strip().lower() for f in a.frames.split(",") if f.strip()]
    if not a.csv and (not frames or set(frames) - {"m15", "h1", "h4"}):
        ap.error("--frames chỉ nhận m15, h1, h4")
    if not rc.HAVE_MPL:
        other = rc.drawing_python()
        if other and os.path.abspath(other) != os.path.abspath(sys.executable):
            return subprocess.run([other, "-B", "-I", os.path.abspath(__file__), *argv]).returncode
        print("Không có matplotlib: python -m pip install matplotlib (nên dùng môi trường ảo).", file=sys.stderr)
        return 3
    rc.setup_mpl()
    out_dir = a.out_dir or os.path.join("trendline", datetime.now().strftime("%Y%m%d-%H%M"))
    os.makedirs(out_dir, exist_ok=True)

    jobs = []                                                   # (tên, nhãn khung, tệp nến, tệp nến H4 để lọc)
    failed = 0
    if a.csv:
        jobs.append((a.name or os.path.splitext(os.path.basename(a.csv))[0], "", a.csv, None))
    else:
        try:
            pairs = s.parse_pairs(a.pairs, gold=True)
        except ValueError as exc:
            print("Lỗi:", exc, file=sys.stderr)
            return 2
        for pair in pairs:
            data_dir = os.path.join(out_dir, "du-lieu", pair)
            if not a.no_fetch:
                ok, msg = fetch(pair, data_dir)
                if not ok:
                    print(f"{pair}: LỖI tải: {msg}")
                    failed += 1
                    continue
            jobs += [(pair, f, os.path.join(data_dir, f + ".csv"), os.path.join(data_dir, "h4.csv")) for f in frames
                     if not (pair == s.GOLD and f == "m15")]

    done = 0
    for name, frame, csv_path, h4_path in jobs:
        try:
            S, dec = load(csv_path)
            h4_side = side_of(load(h4_path)[0], name) if h4_path else side_of(S, name)
            if frame == "m15" and h4_path:                      # vào trên 15m: cần cả 4h, 1h, 15m cùng chiều
                h1_side = side_of(load(os.path.join(os.path.dirname(h4_path), "h1.csv"))[0], name)
                h4_side = h4_side if h4_side == h1_side == side_of(S, name) else None
        except (OSError, ValueError) as exc:
            print(f"{name} {frame}: {exc}")
            failed += 1
            continue
        lines = find_lines(S)
        shown = s.display(name) if not a.csv else name
        gate = {"LONG": "chỉ canh mua", "SHORT": "chỉ canh bán", None: "chưa rõ hướng"}[h4_side]
        title = f"{shown} {frame.upper()} · bộ lọc {('H4+H1+M15' if frame == 'm15' else 'H4') if h4_path else 'của chính khung này'}: {gate} · nến đã đóng đến {stamp(S, len(S['c']) - 1, a.tz)} (giờ mở, UTC+{a.tz:g})"
        out = os.path.join(out_dir, "_".join(x for x in (name.replace("/", ""), frame) if x) + ".png")
        draw(S, lines, title, out, a.tz, dec)
        done += 1
        print(f"\n== {title}\n   hình: {os.path.abspath(out)}")
        if not lines:
            print("   Không có đường nào đủ điều kiện (cũng là một kết quả: đừng ép kẻ).")
        for line in lines:
            print("   " + describe(line, S, h4_side, a.tz, dec))
    print(f"\nXong: {done} hình" + (f", {failed} lỗi" if failed else "") + f" · {os.path.abspath(out_dir)}")
    return 0 if done else 1


if __name__ == "__main__":
    sys.exit(main())
