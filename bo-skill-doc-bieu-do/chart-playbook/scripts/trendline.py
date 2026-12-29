#!/usr/bin/env python3
"""trendline.py - kẻ đường xu hướng lên hình H1, H4, 15m của một cặp bất kỳ, để người dùng so với đường tự kẻ.

Dùng đúng cách dựng đường của tps.py (bộ đo chung ky_thuat.py): từ 2 điểm chạm, không nến nào đóng cửa vượt đường trước khi phá,
râu dài hơn 1 ATR bị cắt. Vẽ cả đường TRÊN (qua các đỉnh thấp dần) và đường DƯỚI (qua các đáy cao dần), ghi còn nguyên hay đã phá,
và vai trò so với bộ lọc H4. Mọi ngưỡng là [ADD], chưa hiệu chỉnh, chưa backtest.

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
import ky_thuat as k  # noqa: E402
import render_chart as rc  # noqa: E402
import scan_fx as s  # noqa: E402
import tps  # noqa: E402

VERSION = "1.16.1"

PARAMS = {                  # chỉ phần dùng để chọn và vẽ; cách dựng đường lấy nguyên từ tps.py (bộ đo chung ky_thuat.py)
    "lookback": 160,        # cửa sổ tìm điểm xoay, như tps; hình vẽ gấp đôi số này (tối đa 300 nến)
    "max_break_age": 30,    # đường đã phá: nến phá cách hiện tại không quá chừng này nến
    "far_atr": 8.0,         # đường chưa phá mà giá cách xa hơn chừng này ATR thì bỏ (không còn liên quan)
    "retest_atr": 0.30,     # sau phá, giá về cách đường chừng này ATR là đã quay lại thử
    "fail_atr": 0.50,       # sau phá, đóng cửa ngược lại quá đường chừng này ATR là phá hụt
}
TOP, BOTTOM = "TREN", "DUOI"


# ---------------------------------------------------------------- dò đường

def prepare(bars):
    """Nến đã đóng -> mảng như tps.prepare: phía mua là giá thật, phía bán là giá lật dấu (đường dưới = đường trên của giá lật)."""
    return k.prepare(bars)


def after_break(S, line, P):
    """(nến quay lại thử, nến phá hụt) sau cú phá; None khi chưa có."""
    retest = None
    for j in range(line["b"] + 1, len(S["c"])):
        v = k.value(line, j)
        if S["c"][j] < v - P["fail_atr"] * S["atr"][j]:
            return retest, j
        if retest is None and S["l"][j] <= v + P["retest_atr"] * S["atr"][j]:
            retest = j
    return retest, None


def find_lines(A, P=PARAMS):
    """Mỗi phía nhiều nhất một đường đáng xem: đường vừa phá (còn hiệu lực hoặc phá hụt trong max_break_age nến), nếu không thì đường
    còn nguyên mới nhất và gần giá. Đường từ 2 điểm chạm là đủ (người dùng chốt: không cần 3)."""
    n = len(A["LONG"]["c"])
    i = n - 1
    free = tps.merged_params({"max_leg_retr": 0})           # vẽ cả đường dọc xu hướng, không chỉ đường của nhịp hồi
    out = []
    for kind, side, sg in ((TOP, "LONG", 1), (BOTTOM, "SHORT", -1)):
        S = A[side]
        SH, SL = k.swings(S, i)
        alive, intact, dead = [], [], []                     # vừa phá còn hiệu lực, còn nguyên, đã phá hụt
        for x in k.lines(S, i, SH, SL, free):
            if x["b"] is None:
                if abs(S["c"][i] - k.value(x, i)) <= P["far_atr"] * S["atr"][i]:
                    intact.append(x)
            elif i - x["b"] <= P["max_break_age"]:
                x["retest"], x["failed"] = after_break(S, x, P)
                (dead if x["failed"] is not None else alive).append(x)
        newest = lambda xs, key: max(xs, key=key) if xs else None  # noqa: E731
        best = (newest(alive, lambda x: (x["b"], len(x["touches"]), -x["a"]))
                or newest(intact, lambda x: (x["touches"][-1][0], len(x["touches"])))
                or newest(dead, lambda x: (x["b"], len(x["touches"]))))
        if best is None:
            continue
        out.append({"kind": kind, "valid": True, "a": best["a"], "pa": sg * best["pa"], "slope": sg * best["slope"],
                    "touches": [(j, sg * p) for j, p in best["touches"]], "brk": best["b"], "retest": best.get("retest"),
                    "failed": best.get("failed")})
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
    return (f"{name} · {len(line['touches'])} điểm chạm: {pts}\n"
            f"    giá trị tại nến cuối {value(line, len(S['c']) - 1):.{dec}f} · {status(line, S, tz)}\n"
            f"    {role(line, h4_side)}")


# ---------------------------------------------------------------- hình

def draw(S, lines, title, path, tz, dec, P=PARAMS):
    plt = rc.plt
    n = len(S["c"])
    look = int(P["lookback"])                       # cửa sổ tìm điểm xoay; hình vẽ nhiều nến hơn để nhìn được xa
    lo = max(0, n - max(look, min(look * rc.DENSE, rc.MAX_BARS, n - rc.EMA_WARMUP)))
    fig, ax = plt.subplots(figsize=(14, 7.6), dpi=140)
    for key, col in (("e34", rc.C34), ("e89", rc.C89)):
        ax.plot(range(n - lo), [math.nan if v is None else v for v in S[key][lo:]], color=col, lw=1.3, zorder=2)
    colors = {TOP: rc.PURPLE, BOTTOM: rc.NAVY}
    lows, highs = min(S["l"][lo:]), max(S["h"][lo:])
    for line in lines:
        col, end = colors[line["kind"]], n - 1 + max(8, (n - lo) // 20)
        xs = [line["a"] - lo, end - lo]
        ax.plot(xs, [value(line, line["a"]), value(line, end)], color=col, lw=2.0, zorder=4)
        for num, (j, p) in enumerate(line["touches"], 1):
            ax.plot(j - lo, p, "o", ms=9, mfc="none", mec=col, mew=1.8, zorder=5)
            ax.annotate(str(num), (j - lo, p), textcoords="offset points", xytext=(0, 9 if line["kind"] == TOP else -15),
                        ha="center", color=col, fontsize=9, fontweight="bold", zorder=6)
        if line["brk"] is not None:
            up = line["kind"] == TOP
            ax.plot(line["brk"] - lo, S["c"][line["brk"]], "^" if up else "v", ms=11, color=rc.RED, zorder=6)
    pad = (highs - lows) * 0.06
    ax.set_ylim(lows - pad, highs + pad)
    ax.set_xlim(-1, n - lo + max(9, (n - lo) // 20 + 1))
    ticks = list(range(0, n - lo, max(1, (n - lo) // 10)))
    ax.set_xticks(ticks)
    ax.set_xticklabels([stamp(S, lo + x, tz) for x in ticks], fontsize=8)
    ax.yaxis.tick_right()
    ax.tick_params(axis="y", labelsize=8)
    ax.yaxis.set_major_formatter(rc.FuncFormatter(lambda v, _: f"{v:.{dec}f}"))
    ax.grid(color=rc.GRID, lw=0.8)
    ax.set_title(title, loc="left", fontsize=12, fontweight="bold", color=rc.INK)
    fig.text(0.01, 0.012, "Đường xu hướng (từ 2 điểm chạm, cùng cách dựng với TPS) · vòng tròn: điểm chạm · tam giác đỏ: nến đóng cửa "
             "phá đường · tím: qua đỉnh, xanh đậm: qua đáy · cam: EMA34, xanh: EMA89 · Không phải lời khuyên đầu tư",
             fontsize=8, color=rc.MUTED)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    rc.draw_candles(ax, range(n - lo), [(S["o"][j], S["h"][j], S["l"][j], S["c"][j]) for j in range(lo, n)],
                    [rc.UP if S["c"][j] >= S["o"][j] else rc.DOWN for j in range(lo, n)], 1)       # sau khi bố cục đã chốt
    fig.savefig(path, dpi=fig.dpi)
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


def load(path):
    bars = k.load(path, 100)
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
    lead = [(0, 70), (60, 100)]                                  # nến mở đầu để EMA và đợt đẩy có đủ dữ liệu
    shift = [(x + 60, y) for x, y in base]
    three = prepare(series(path(lead + shift[1:] + [(160, 111), (166, 115)])))
    two = prepare(series(path(lead + shift[1:5] + [(136, 114)])))
    mirror = prepare(series([200 - x for x in path(lead + shift[1:] + [(160, 111), (166, 115)])]))
    top = [x for x in find_lines(three) if x["kind"] == TOP]
    rough = [x for x in find_lines(two) if x["kind"] == TOP]
    bot = [x for x in find_lines(mirror) if x["kind"] == BOTTOM]
    checks = {
        "ba đỉnh thấp dần: đường qua 3 điểm": bool(top) and len(top[0]["touches"]) >= 3,
        "giá đóng cửa vượt đường: ghi là đã phá": bool(top) and top[0]["brk"] is not None,
        "hai đỉnh là đủ để kẻ (người dùng chốt)": bool(rough) and len(rough[0]["touches"]) == 2,
        "ảnh gương: đường qua đáy, dốc lên": bool(bot) and bot[0]["slope"] > 0,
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
            A, dec = load(csv_path)
            S = A["LONG"]
            h4_side = side_of(load(h4_path)[0]["LONG"], name) if h4_path else side_of(S, name)
            if frame == "m15" and h4_path:                      # vào trên 15m: cần cả 4h, 1h, 15m cùng chiều
                h1_side = side_of(load(os.path.join(os.path.dirname(h4_path), "h1.csv"))[0]["LONG"], name)
                h4_side = h4_side if h4_side == h1_side == side_of(S, name) else None
        except (OSError, ValueError) as exc:
            print(f"{name} {frame}: {exc}")
            failed += 1
            continue
        lines = find_lines(A)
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
