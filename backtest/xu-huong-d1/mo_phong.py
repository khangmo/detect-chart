"""Mô phỏng đúng LUAT.md: phá kênh đóng cửa 100 ngày, dừng 3 ATR(20), dừng kéo theo 3 ATR."""
import datetime as dt

import nen
from tai_du_lieu import CRYPTO, FX, GOLD

LOOKBACK, ATR_N, K = 100, 20, 3.0
MAX_OPEN = 10
SYMBOLS = [(s, "fx") for s in FX] + [(s, "gold") for s in GOLD] + [(s, "crypto") for s in CRYPTO]
SWAP_PER_DAY = {"fx": 0.02 / 365, "gold": 0.02 / 365, "crypto": 0.0003}


def atr(bars, n=ATR_N):
    """ATR kiểu Wilder; None khi chưa đủ n nến."""
    out, a, trs = [], None, []
    for i, (_, _, h, l, c) in enumerate(bars):
        pc = bars[i - 1][4] if i else c
        tr = max(h - l, abs(h - pc), abs(l - pc))
        if a is None:
            trs.append(tr)
            if len(trs) == n:
                a = sum(trs) / n
        else:
            a = (a * (n - 1) + tr) / n
        out.append(a)
    return out


def signals(bars, atrs):
    """+1 / -1 / 0 cho mỗi nến: đóng cửa vượt mọi giá đóng cửa của LOOKBACK nến trước."""
    out = [0] * len(bars)
    closes = [b[4] for b in bars]
    for i in range(LOOKBACK, len(bars)):
        if atrs[i] is None:
            continue
        w = closes[i - LOOKBACK:i]
        out[i] = 1 if closes[i] > max(w) else -1 if closes[i] < min(w) else 0
    return out


def costs(sym, kind, entry, exit_):
    if kind == "fx":
        return 2 * (0.01 if sym.endswith("JPY") else 0.0001)
    if kind == "gold":
        return 0.00005 * (entry + exit_)
    return 0.001 * (entry + exit_)


def trade(sym, kind, bars, atrs, i, d):
    """Tín hiệu ở nến i, chiều d. Vào ở open nến i+1. Trả dict, hoặc None nếu không còn nến."""
    if i + 1 >= len(bars) or not atrs[i]:
        return None
    entry = bars[i + 1][1]
    risk = K * atrs[i]
    stop = entry - d * risk
    best = None
    for j in range(i + 1, len(bars)):
        _, o, h, l, c = bars[j]
        if j > i + 1 and d * (o - stop) <= 0:        # mở cửa đã vượt mức dừng
            exit_, why = o, "dung-gap"
            break
        if (l <= stop if d > 0 else h >= stop):
            exit_, why = stop, "dung"
            break
        best = c if best is None else (max(best, c) if d > 0 else min(best, c))
        new = best - d * K * atrs[j]
        stop = max(stop, new) if d > 0 else min(stop, new)   # hiệu lực từ nến sau
    else:
        j, exit_, why = len(bars) - 1, bars[-1][4], "con-mo"
    d_in, d_out = bars[i + 1][0], bars[j][0]
    days = (dt.date.fromisoformat(d_out) - dt.date.fromisoformat(d_in)).days
    gross = d * (exit_ - entry)
    fee = costs(sym, kind, entry, exit_)
    swap = SWAP_PER_DAY[kind] * days * entry
    return dict(sym=sym, kind=kind, dir=d, i=i, j=j, vao=d_in, ra=d_out, gia_vao=entry, gia_ra=exit_, ly_do=why,
                ngay=days, R=(gross - fee - swap) / risk, R_khong_swap=(gross - fee) / risk, R_truoc_phi=gross / risk)


def prepare(data=None):
    """{sym: (kind, bars, atrs, sig)}; data: {sym: bars} để kiểm thử, bỏ trống thì đọc du-lieu/."""
    out = {}
    for sym, kind in SYMBOLS:
        bars = data[sym] if data is not None else nen.load(sym, kind)[0]
        a = atr(bars)
        out[sym] = (kind, bars, a, signals(bars, a))
    return out


def all_signals(prep):
    """Mọi tín hiệu, chỉ luật một lệnh mỗi mã (không trần danh mục)."""
    res = []
    for sym, (kind, bars, a, sig) in prep.items():
        free_from = 0
        for i, d in enumerate(sig):
            if d and i >= free_from:
                t = trade(sym, kind, bars, a, i, d)
                if t:
                    res.append(t)
                    free_from = t["j"] if t["ly_do"] != "con-mo" else len(bars)
    return sorted(res, key=lambda t: t["vao"])


def portfolio(prep, max_open=MAX_OPEN):
    """Danh mục tối đa max_open lệnh; cùng ngày thì ưu tiên theo thứ tự SYMBOLS."""
    cands = []
    for order, (sym, (kind, bars, a, sig)) in enumerate(prep.items()):
        cands += [(bars[i + 1][0], order, sym, i, d) for i, d in enumerate(sig[:-1]) if d]
    opened, taken = {}, []                      # sym -> lệnh đang mở
    for day, _, sym, i, d in sorted(cands):
        for s in [s for s, t in opened.items() if t["ly_do"] != "con-mo" and t["ra"] < day]:
            del opened[s]
        if sym in opened or len(opened) >= max_open:
            continue
        kind, bars, a, _ = prep[sym]
        t = trade(sym, kind, bars, a, i, d)
        if t:
            opened[sym] = t
            taken.append(t)
    return taken
