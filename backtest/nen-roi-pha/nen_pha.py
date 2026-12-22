"""nen_pha.py - backtest mô-típ "NÉN RỒI PHÁ" của phương pháp breakout, theo hướng BIAS của bộ skill.

ĐỊNH NGHĨA (rút từ các ảnh ví dụ EXPECTED / First-Later; CHỐT TRƯỚC khi chạy, không chỉnh theo kết quả)
  Hộp      = N = 16 nến đã đóng liền trước nến tín hiệu: biên trên = đỉnh cao nhất, biên dưới = đáy thấp nhất.
  Nén      = bề cao hộp <= K = 3.0 x ATR14 của khung vào lệnh.
  Dán biên = giá đóng cửa của nến liền trước nằm trong 35% bề cao hộp tính từ biên sắp bị phá.
  Được thử = ít nhất 2 nến có cực trị nằm trong 15% bề cao hộp tính từ biên đó.
  Phá      = nến tín hiệu ĐÓNG CỬA vượt biên theo hướng BIAS của skill (BIAS giảm: phá biên dưới để bán; BIAS tăng: phá biên trên
             để mua). Chỉ lấy nến phá đầu tiên của một chuỗi.
GIAO DỊCH (mặc định)
  Vào ở giá mở cửa nến kế tiếp. Dừng lỗ = biên đối diện của hộp cộng/trừ 0.25 ATR ("rộng"); bỏ nếu dừng lỗ < 1 ATR khung vào.
  TP1 = biên bị phá cộng/trừ 1.0 x bề cao hộp; TP2 = 1.618 x bề cao hộp (extension của hộp). Chốt 50% ở TP1 rồi dời dừng lỗ về
  điểm vào. Giữ tối đa 5 ngày. Nến chạm cả dừng lỗ lẫn mục tiêu: tính dừng lỗ. Phí như backtest setup A/B. Một lệnh mỗi mã;
  thua 3 lần liên tiếp thì nghỉ tới khi BIAS đổi.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
BT = os.path.dirname(HERE)
if BT not in sys.path:
    sys.path.insert(0, BT)
import mo_phong as m  # noqa: E402

c = m.c
DATA = os.path.join(BT, "du-lieu")
FOLDER = {"crypto": "cryptocal", "fx": "fxcal", "fx15": "fxcal"}
SYMBOLS = {"crypto": ("BTCUSDT", "ETHUSDT", "BNBUSDT", "LINKUSDT", "SOLUSDT", "XRPUSDT"),
           "fx": ("AUDUSD", "EURJPY", "EURUSD", "GBPJPY", "GBPUSD", "NZDUSD", "USDCAD", "USDCHF", "USDJPY")}
SYMBOLS["fx15"] = SYMBOLS["fx"]
START = {"crypto": "2025-10-01", "fx": "2025-04-01", "fx15": "2026-10-24"}
HOLD = {"5d": {"crypto": 5 * 24, "fx": 5 * 24 * 5 // 7, "fx15": 5 * 24 * 4 * 5 // 7}, "30d": m.MAX_BARS}
PARAMS = dict(N=16, K=3.0, hug=0.35, tol=0.15, touches=2, buf=0.25, min_stop=1.0, stop="rong", exit="E1", hold="5d", fee_k=1.0,
              pause=True, H=24)


def load_set(symbol, kind):
    px, times = m.load_px(os.path.join(DATA, FOLDER[kind]), symbol, kind)
    with open(os.path.join(HERE, "cache", f"{symbol}_{kind}.json"), encoding="utf-8") as fh:
        bars = json.load(fh)["bars"]
    return {"symbol": symbol, "kind": kind, "px": px, "times": times, "bars": bars, "atr": c.atr(px[1], px[2], px[3], 14)}


def events(S, P):
    """Mọi nến phá đầu tiên theo hướng BIAS, kèm đặc điểm hộp liền trước. Chỉ dùng nến <= k (không nhìn trước)."""
    o, h, l, cl = S["px"]
    atr, n, N = S["atr"], len(S["px"][3]), P["N"]
    out = []
    for k, T, d, _atr_p in S["bars"]:
        if not d or k < N + 16 or k + 1 >= n or atr[k] is None:
            continue
        hi, lo = max(h[k - N:k]), min(l[k - N:k])
        if not ((cl[k] < lo) if d < 0 else (cl[k] > hi)):
            continue
        hi1, lo1 = max(h[k - 1 - N:k - 1]), min(l[k - 1 - N:k - 1])
        if (cl[k - 1] < lo1) if d < 0 else (cl[k - 1] > hi1):
            continue                                       # nến trước đã phá rồi: đây chỉ là đà đi tiếp
        height = hi - lo
        if height <= 0:
            continue
        if d < 0:
            edge, opp = lo, hi
            hug = (cl[k - 1] - lo) / height
            touches = sum(1 for i in range(k - N, k) if l[i] <= lo + P["tol"] * height)
        else:
            edge, opp = hi, lo
            hug = (hi - cl[k - 1]) / height
            touches = sum(1 for i in range(k - N, k) if h[i] >= hi - P["tol"] * height)
        out.append({"k": k, "T": T, "d": d, "a": atr[k], "height": height, "edge": edge, "opp": opp, "ratio": height / atr[k],
                    "hug": hug, "touches": touches})
    return out


def dedupe(evs, N):
    """Một hộp chỉ tính một lần: bỏ sự kiện nằm trong vòng N nến sau sự kiện đã giữ (cùng nhóm). Dùng cho nghiên cứu sự kiện;
    khi giao dịch đã có luật 'một lệnh mỗi mã'."""
    out, last = [], -10 ** 9
    for e in sorted(evs, key=lambda e: e["k"]):
        if e["k"] - last > N:
            out.append(e)
            last = e["k"]
    return out


def is_main(ev, P):
    return ev["ratio"] <= P["K"] and ev["hug"] <= P["hug"] and ev["touches"] >= P["touches"]


def plan_from(S, ev, P):
    o = S["px"][0]
    k, d, a, H = ev["k"], ev["d"], ev["a"], ev["height"]
    entry = o[k + 1]
    base = ev["opp"] if P["stop"] == "rong" else (ev["opp"] + ev["edge"]) / 2
    stop = base - d * P["buf"] * a
    risk = abs(entry - stop)
    if (stop - entry) * d >= 0:
        return None, "dung_lo_sai_phia"
    if risk < P["min_stop"] * a:
        return None, "dung_lo_nho"
    if P["exit"] == "E1":
        tp1, tp2, half = ev["edge"] + d * H, ev["edge"] + d * 1.618 * H, True
    elif P["exit"] == "E2":
        tp1, tp2, half = entry + d * risk, None, False
    else:
        tp1, tp2, half = entry + d * 2 * risk, None, False
    if (tp1 - entry) * d <= 0:
        return None, "muc_tieu_sau_gia"
    return {"entry": entry, "stop": stop, "tp1": tp1, "tp2": tp2, "half": half, "risk": risk}, None


def run(S, P, evs=None):
    """Mô phỏng các lệnh của mô-típ. Trả (danh sách lệnh, đếm lý do bỏ)."""
    symbol, kind = S["symbol"], S["kind"]
    cost = c.COST_DEFAULTS[c.asset_kind(symbol)]
    pip = c.pip_size(symbol)
    fk = P["fee_k"]
    max_bars = HOLD[P["hold"]][kind]
    direction_at = {k: d for k, _T, d, _a in S["bars"]}
    evs = events(S, P) if evs is None else evs
    busy, streak, paused, pending, trades, skipped = 0, 0, None, [], [], {}

    def skip(why):
        skipped[why] = skipped.get(why, 0) + 1

    for ev in evs:
        if not is_main(ev, P):
            continue
        k = ev["k"]
        for tr in sorted([t for t in pending if t["exit_k"] <= k], key=lambda t: t["exit_k"]):
            pending.remove(tr)
            streak = streak + 1 if tr["reason"] == "dung_lo" else 0
            if P["pause"] and streak >= 3 and paused is None:
                paused = (tr["dir"], tr["exit_k"])
        if paused and any(direction_at.get(j, paused[0]) != paused[0] for j in range(paused[1], k + 1)):
            paused, streak = None, 0
        if paused:
            skip("nghi_3_lan")
            continue
        if k < busy:
            skip("dang_co_lenh")
            continue
        plan, why = plan_from(S, ev, P)
        if plan is None:
            skip(why)
            continue
        gain, j, reason = m.simulate(S["px"], k + 1, ev["d"], plan["entry"], plan["stop"], plan["tp1"], plan["tp2"], max_bars, plan["half"])
        fee = c.trade_cost(plan["entry"], cost["fee_pct_side"] * fk, cost["spread_pips"] * fk, pip)
        tr = {"symbol": symbol, "kind": kind, "dir": ev["d"], "k": k, "exit_k": j, "T": ev["T"], "exit_T": S["times"][j],
              "entry": plan["entry"], "stop": plan["stop"], "tp1": plan["tp1"], "tp2": plan["tp2"], "a": ev["a"],
              "ratio": ev["ratio"], "hug": ev["hug"], "touches": ev["touches"], "rr1": abs(plan["tp1"] - plan["entry"]) / plan["risk"],
              "R": (gain - fee) / (plan["risk"] + fee), "R_gross": gain / plan["risk"], "reason": reason, "bars": j - k}
        busy = j
        pending.append(tr)
        trades.append(tr)
    return trades, skipped


def outcome(S, k, d, a, H):
    """Từ giá mở cửa nến k+1, trong H nến: +1 nếu chạm +1 ATR trước, -1 nếu chạm -1 ATR trước (cùng nến: tính -1), 0 nếu chưa;
    kèm lãi lỗ ở nến cuối (đơn vị ATR)."""
    o, h, l, cl = S["px"]
    n = len(cl)
    entry = o[k + 1]
    end = min(n - 1, k + H)
    res = 0
    for j in range(k + 1, end + 1):
        fav = (h[j] - entry) if d > 0 else (entry - l[j])
        adv = (entry - l[j]) if d > 0 else (h[j] - entry)
        if adv >= a:
            res = -1
            break
        if fav >= a:
            res = 1
            break
    return res, (cl[end] - entry) * d / a


def fwd_range(S, k, H, a):
    """Biên độ cao-thấp của H nến sau (từ nến k+1), chia cho ATR tại nến tín hiệu: giá có 'mở rộng' không, bất kể hướng."""
    o, h, l, cl = S["px"]
    e = min(len(cl), k + 1 + H)
    return (max(h[k + 1:e]) - min(l[k + 1:e])) / a


def baseline_pool(S):
    """Mọi nến có hướng BIAS (làm nhóm đối chứng của nghiên cứu sự kiện và của vào ngẫu nhiên)."""
    n = len(S["px"][3])
    pool = {1: [], -1: []}
    for k, _T, d, _a in S["bars"]:
        if d and k + 1 < n and S["atr"][k] is not None:
            pool[d].append(k)
    return pool


def rate(arr):
    arr = np.asarray(arr)
    up, dn = int((arr == 1).sum()), int((arr == -1).sum())
    return up / (up + dn) if up + dn else float("nan")


def subsample_p(group, pool, reps=3000, seed=3):
    """Tỷ lệ chạm +1 ATR trước -1 ATR của nhóm so với các mẫu ngẫu nhiên cùng cỡ rút từ nhóm đối chứng: p một phía (nhóm cao hơn)."""
    rng = np.random.default_rng(seed)
    g, p = np.asarray(group), np.asarray(pool)
    obs = rate(g)
    hits = sum(rate(rng.choice(p, size=len(g), replace=False)) >= obs for _ in range(reps))
    return (hits + 1) / (reps + 1)
