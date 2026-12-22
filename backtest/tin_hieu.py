"""tin_hieu.py - bước 1 của backtest: chạy đúng chart_calc.analyze của bộ skill tại MỌI nến đã đóng, ghi lại tín hiệu.

    python -B -I tin_hieu.py THU_MUC_DU_LIEU MA OUT.json --kind crypto|fx|fx15 --start YYYY-MM-DD

THU_MUC_DU_LIEU/MA/ có các CSV nến (crypto: d1, h4, h1; FX: d1, h4, h1, m15). Không nhìn trước: tại thời điểm T (giờ đóng của
nến vào lệnh) chỉ đưa vào analyze những nến đã đóng trước hoặc đúng T, trong cửa sổ như người dùng tải thật (khung chính và khung
vào 600 nến; bối cảnh crypto 600 nến 1d, FX toàn bộ nến 4h).

Bộ khung: crypto = 1d + 4h, vào ở 1h · fx = 4h + 1h, vào ngay trên 1h (mẫu dài) · fx15 = 4h + 1h, vào ở 15m (chỉ 2 tháng).
"""
import argparse
import bisect
import json
import os
import sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "bo-skill-doc-bieu-do", "chart-playbook", "scripts"))
import chart_calc as c  # noqa: E402

FRAMES = {"crypto": ("h4", "h1", "d1"), "fx": ("h1", "h1", "h4"), "fx15": ("h1", "m15", "h4")}
WIN = 600                      # số nến khung chính và khung vào mỗi lần đọc (mặc định fetch_klines / fetch_fx)


def load(path):
    bars = c.closed_only(c.load_ohlcv(path))
    step = c.bar_seconds(bars)
    ends = [int((t + timedelta(seconds=step)).timestamp()) for t in bars["time"]]
    return bars, ends


def cut(bars, a, z):
    return {k: (v[a:z] if isinstance(v, list) else v) for k, v in bars.items()}


def pullback_extreme(win, direction):
    """Cực trị của đợt đóng cửa sai phía ngay trước nến kích hoạt (nến cuối của cửa sổ)."""
    cl, e34, e89 = win["close"], c.ema(win["close"], 34), c.ema(win["close"], 89)

    def on_side(i):
        if e34[i] is None or e89[i] is None:
            return None
        return (cl[i] > e34[i] and cl[i] > e89[i]) if direction > 0 else (cl[i] < e34[i] and cl[i] < e89[i])

    s = len(cl) - 2
    while s - 1 >= 0 and on_side(s - 1) is False:
        s -= 1
    return min(win["low"][s:-1]) if direction > 0 else max(win["high"][s:-1])


def context_of(res, direction):
    """Các cờ 'không đuổi' và phân kỳ ngược chiều còn hiệu lực, theo mục 'Khi không dùng' của skill."""
    far = False
    for name in ("primary", "entry"):
        d = (res["frames"].get(name) or {}).get("distance") or {}
        if d.get("extended") and d.get("side") == ("ABOVE" if direction > 0 else "BELOW"):
            far = True
    against = "bearish_divergence" if direction > 0 else "bullish_convergence"
    div = any(x["type"] == against and x["status"] == "STANDING" for x in res["frames"]["primary"].get("divergences") or [])
    return far, div


def run(data_dir, symbol, kind, start):
    pn, en, cn = FRAMES[kind]
    base = os.path.join(data_dir, symbol)
    primary, p_end = load(os.path.join(base, pn + ".csv"))
    entry, e_end = (primary, p_end) if en == pn else load(os.path.join(base, en + ".csv"))
    context, c_end = load(os.path.join(base, cn + ".csv"))
    ctx_win = WIN if kind == "crypto" else len(context["close"])
    ctx_min = 250 if kind == "crypto" else 300
    t0 = int(start.timestamp())
    bars_out, signals, prev_np, n_calls = [], [], None, 0
    cache = {}
    real_frame_report, real_cycle = c.frame_report, c.cycle_anchors

    def frame_report(bars, tz, with_scales=True):        # khung bối cảnh chỉ đổi khi có nến mới: nhớ lại cho đỡ tính
        if bars["path"] != context["path"]:
            return real_frame_report(bars, tz, with_scales)
        key = ("f", len(bars["close"]), bars["time"][-1], with_scales)
        if key not in cache:
            cache[key] = real_frame_report(bars, tz, with_scales)
        return cache[key]

    def cycle_anchors(bars, raw, direction):
        key = ("c", len(bars["close"]), bars["time"][-1], direction)
        if key not in cache:
            cache[key] = real_cycle(bars, raw, direction)
        return cache[key]

    c.frame_report, c.cycle_anchors = frame_report, cycle_anchors
    for k in range(len(entry["close"])):
        T = e_end[k]
        np_ = bisect.bisect_right(p_end, T)
        nc = bisect.bisect_right(c_end, T)
        new_primary = np_ != prev_np
        prev_np = np_
        if T <= t0 or np_ < 300 or nc < ctx_min:
            continue
        P = cut(primary, max(0, np_ - WIN), np_)
        E = P if en == pn else cut(entry, max(0, k + 1 - WIN), k + 1)
        C = cut(context, max(0, nc - ctx_win), nc)
        assert p_end[np_ - 1] <= T and c_end[nc - 1] <= T and e_end[k] == T          # không nhìn trước
        res = c.analyze(P, E, C, symbol, "margin", 0.0)
        n_calls += 1
        bias = res["bias"]["bias"]
        direction = 1 if bias == "LONG_ONLY" else (-1 if bias == "SHORT_ONLY" else 0)
        atr_p = res["frames"]["primary"]["atr14"]
        bars_out.append([k, T, direction, atr_p])
        if not direction:
            continue
        b = res["setups"]["B"]["detail"]
        sa = res["setups"].get("A") or {}
        legs_dir = res["frames"]["primary"]["scales"]["detail"]["legs"].get("direction")
        found = []
        if sa.get("state") == "TRIGGER":
            found.append("A")
        if new_primary and (b.get("status") or {}).get("state") == "TRIGGER" and legs_dir == ("UP" if direction > 0 else "DOWN"):
            found.append("B")
        for setup in found:
            far, div = context_of(res, direction)
            cyc = res.get("cycle")
            signals.append({"setup": setup, "k": k, "T": T, "dir": direction, "close": entry["close"][k], "atr_p": atr_p,
                            "atr_e": res["frames"]["entry"]["atr14"], "extreme": pullback_extreme(E, direction) if setup == "A" else None,
                            "plan": b.get("plan") or None, "b_state": (b.get("status") or {}).get("state"), "legs_dir": legs_dir,
                            "cycle": {"frame": cyc["frame"], "reached": cyc["reached"]} if cyc else None,
                            "far": far, "div": div, "depth": res["frames"]["primary"].get("depth_robustness", {}).get("class_used")})
    c.frame_report, c.cycle_anchors = real_frame_report, real_cycle
    return {"symbol": symbol, "kind": kind, "calls": n_calls, "bars": bars_out, "signals": signals}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("data_dir")
    ap.add_argument("symbol")
    ap.add_argument("out")
    ap.add_argument("--kind", choices=tuple(FRAMES), required=True)
    ap.add_argument("--start", required=True)
    a = ap.parse_args()
    res = run(a.data_dir, a.symbol, a.kind, datetime.strptime(a.start, "%Y-%m-%d").replace(tzinfo=timezone.utc))
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, default=str)
    n = {s: sum(1 for x in res["signals"] if x["setup"] == s) for s in "AB"}
    print(f"{a.symbol} {a.kind}: {res['calls']} lần phân tích, tín hiệu A={n['A']} B={n['B']}")


if __name__ == "__main__":
    main()
