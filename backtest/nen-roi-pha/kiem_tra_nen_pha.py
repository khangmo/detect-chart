"""kiem_tra_nen_pha.py - tự kiểm bộ backtest "nén rồi phá" trước khi tin kết quả.

    python -B -I kiem_tra_nen_pha.py

1. Dữ liệu dựng tay: hộp nén + phá (bán và gương mua), chuỗi nến phá, hộp không dán biên, BIAS = 0, số liệu dừng lỗ/mục tiêu.
2. Mô phỏng trên dữ liệu dựng tay: TP1 rồi TP2, thoát 1R, nghiên cứu sự kiện (+1/-1/0).
3. Chống nhìn trước: cắt bỏ tương lai của dữ liệu thật, sự kiện và lệnh trước điểm cắt phải y hệt.
4. Tính lại độc lập từng lệnh thật bằng thuật toán khác (tìm mốc sự kiện), phải khớp lý do thoát và R.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nen_pha as np_  # noqa: E402

c, m = np_.c, np_.m
FAIL = []


def check(name, ok):
    print(("OK   " if ok else "FAIL ") + name)
    if not ok:
        FAIL.append(name)


def near(a, b, tol=1e-9):
    return abs(a - b) <= tol


def synth(last_low=True):
    """60 nến giảm đều, 16 nến hộp 140.0-141.2 (chạm đáy ở nến 3, 9, 15), nến phá đóng cửa 139.4, rồi 3 nến đi xuống."""
    o, h, l, cl = [], [], [], []
    for i in range(60):
        x = 200.0 - i
        o.append(x + 0.5), cl.append(x), h.append(x + 0.8), l.append(x - 0.3)
    lo, hi = 140.0, 141.2
    for i in range(16):
        if i in (3, 9) or (i == 15 and last_low):
            o.append(lo + 0.4), h.append(lo + 0.5), l.append(lo), cl.append(lo + 0.1)
        elif i in (1, 6, 12) or i == 15:
            o.append(hi - 0.4), h.append(hi), l.append(hi - 0.5), cl.append(hi - 0.1)
        else:
            o.append(lo + 0.7), h.append(lo + 0.9), l.append(lo + 0.4), cl.append(lo + 0.6)
    o.append(lo + 0.05), h.append(lo + 0.1), l.append(lo - 0.9), cl.append(lo - 0.6)            # nến phá: k = 76
    for (oo, hh, ll, cc) in ((139.4, 139.5, 139.0, 139.1),        # k+1: vào ở 139.4
                             (139.1, 139.2, 138.5, 138.7),        # k+2: chạm TP1
                             (138.7, 138.8, 137.0, 137.2)):       # k+3: chạm TP2 và cả 1R
        o.append(oo), h.append(hh), l.append(ll), cl.append(cc)
    return o, h, l, cl


def mirror(px):
    o, h, l, cl = px
    return [400 - x for x in o], [400 - x for x in l], [400 - x for x in h], [400 - x for x in cl]


def make_set(px, d, symbol="EURUSD", kind="fx", first=30):
    n = len(px[3])
    return {"symbol": symbol, "kind": kind, "px": px, "times": [3600 * i for i in range(n)], "atr": c.atr(px[1], px[2], px[3], 14),
            "bars": [[k, 3600 * (k + 1), d, 1.0] for k in range(first, n)]}


def synthetic_tests():
    P = dict(np_.PARAMS)
    S = make_set(synth(), -1)
    evs = np_.events(S, P)
    main = np_.dedupe([e for e in evs if np_.is_main(e, P)], P["N"])
    check("hộp nén + phá: đúng 1 sự kiện đạt chuẩn sau khử trùng, ở nến phá k=76", len(main) == 1 and main[0]["k"] == 76 and main[0]["d"] == -1)
    check("chuỗi nến phá liên tiếp trong đoạn giảm (k 33..59) không sinh sự kiện lặp", not any(33 <= e["k"] <= 59 for e in evs))
    check("sự kiện trong hộp (k 60..75) không đạt chuẩn nén-dán biên", all(not np_.is_main(e, P) for e in evs if 60 <= e["k"] <= 75))
    e = main[0]
    check("biên: thấp hộp 140.0, cao hộp 141.2, bề cao 1.2", near(e["edge"], 140.0) and near(e["opp"], 141.2) and near(e["height"], 1.2))
    check("đặc điểm: dán biên < 0.35, chạm biên >= 2", e["hug"] < 0.35 and e["touches"] >= 2)
    plan, why = np_.plan_from(S, e, P)
    a = e["a"]
    check("vào ở giá mở cửa nến kế tiếp 139.4", plan is not None and near(plan["entry"], 139.4))
    check("dừng lỗ = cao hộp + 0.25 ATR", near(plan["stop"], 141.2 + 0.25 * a))
    check("TP1 = thấp hộp - 1.0 x bề cao = 138.8; TP2 = thấp hộp - 1.618 x bề cao", near(plan["tp1"], 138.8) and near(plan["tp2"], 140.0 - 1.618 * 1.2))
    trades, skipped = np_.run(S, P)
    tr = trades[0]
    risk = plan["stop"] - 139.4
    gain = 0.5 * (139.4 - 138.8) + 0.5 * (139.4 - (140.0 - 1.618 * 1.2))
    check("lệnh bán chạm TP1 rồi TP2: lý do tp2, R thô đúng công thức", len(trades) == 1 and tr["reason"] == "tp2" and near(tr["R_gross"], gain / risk))
    P2 = dict(P, exit="E2")
    t2 = np_.run(S, P2)[0][0]
    check("thoát một lần ở 1R (E2): R thô = 1 khi chạm", t2["reason"] == "tp1" and near(t2["R_gross"], 1.0))
    P3 = dict(P, stop="giua")
    t3 = np_.plan_from(S, e, P3)[0]
    check("biến thể dừng lỗ giữa hộp: dừng lỗ = giữa hộp + 0.25 ATR", near(t3["stop"], 140.6 + 0.25 * a))
    # gương mua
    Sb = make_set(mirror(synth()), +1)
    evb = np_.dedupe([e for e in np_.events(Sb, P) if np_.is_main(e, P)], P["N"])
    check("gương (mua, phá biên trên): đúng 1 sự kiện đạt chuẩn ở k=76", len(evb) == 1 and evb[0]["k"] == 76 and evb[0]["d"] == 1)
    pb = np_.plan_from(Sb, evb[0], P)[0]
    check("gương: vào 260.6, dừng lỗ = thấp hộp - 0.25 ATR, TP1 = cao hộp + 1.0 bề cao", near(pb["entry"], 400 - 139.4) and near(pb["stop"], 400 - 141.2 - 0.25 * evb[0]["a"])
          and near(pb["tp1"], 400 - 140.0 + 1.2))
    # các điều kiện loại
    Sn = make_set(synth(last_low=False), -1)
    en = [e for e in np_.events(Sn, P) if e["k"] == 76]
    check("nến cuối của hộp đóng sát biên đối diện: không dán biên -> không đạt chuẩn", len(en) == 1 and not np_.is_main(en[0], P))
    Sz = make_set(synth(), 0)
    check("BIAS = 0: không có sự kiện", np_.events(Sz, P) == [])
    base = {"ratio": 2.0, "hug": 0.1, "touches": 2}
    check("điều kiện đạt chuẩn: nén (ratio<=3), dán biên (hug<=0.35), thử biên (>=2)",
          np_.is_main(base, P) and not np_.is_main(dict(base, ratio=3.01), P) and not np_.is_main(dict(base, hug=0.36), P)
          and not np_.is_main(dict(base, touches=1), P))
    # nghiên cứu sự kiện
    px = ([100] * 6, [100, 100.4, 100, 100, 100, 100], [100, 99.9, 99.9, 99.9, 99.9, 99.9], [100] * 6)
    check("outcome: chưa chạm +1 hay -1 ATR trong H nến -> 0", np_.outcome({"px": px}, 0, +1, 1.0, 4)[0] == 0)
    check("outcome: chạm +1 ATR trước (mua) -> +1", np_.outcome({"px": ([100, 100, 100.0, 100], [100, 100, 101.2, 100], [100, 100, 99.9, 100], [100, 100, 100.5, 100])}, 0, 1, 1.0, 3)[0] == 1)
    check("outcome: cùng nến chạm cả hai phía -> tính -1 (bi quan)", np_.outcome({"px": ([100, 100, 100.0], [100, 101.2, 100], [100, 98.9, 100], [100, 100, 100])}, 0, 1, 1.0, 2)[0] == -1)
    check("outcome: bán chạm +1 ATR (giá xuống) trước -> +1", np_.outcome({"px": ([100, 100, 100.0], [100, 100.2, 100], [100, 98.9, 100], [100, 100, 100])}, 0, -1, 1.0, 2)[0] == 1)


def truncated(S, c0):
    o, h, l, cl = S["px"]
    px = (o[:c0], h[:c0], l[:c0], cl[:c0])
    T = dict(S)
    T["px"], T["times"], T["bars"] = px, S["times"][:c0], [b for b in S["bars"] if b[0] < c0]
    T["atr"] = c.atr(px[1], px[2], px[3], 14)
    return T


def lookahead_tests(sets):
    P = dict(np_.PARAMS)
    for key in (("EURUSD", "fx"), ("BTCUSDT", "crypto"), ("GBPJPY", "fx15")):
        S = sets[key]
        c0 = int(len(S["px"][3]) * 0.6)
        T = truncated(S, c0)
        eS = [e for e in np_.events(S, P) if e["k"] <= c0 - 2]
        eT = np_.events(T, P)
        check(f"{key[0]} {key[1]}: cắt bỏ tương lai sau nến {c0}: {len(eT)} sự kiện y hệt từng số", len(eT) > 20 and eS == eT)
        tS = [(t["k"], t["exit_k"], t["R"], t["reason"]) for t in np_.run(S, P)[0] if t["exit_k"] < c0 - 2]
        tT = [(t["k"], t["exit_k"], t["R"], t["reason"]) for t in np_.run(T, P)[0] if t["exit_k"] < c0 - 2]
        check(f"{key[0]} {key[1]}: {len(tT)} lệnh trước điểm cắt y hệt", tS == tT)
        trades = np_.run(S, P)[0]
        check(f"{key[0]} {key[1]}: lệnh nào cũng vào ở giá mở cửa nến sau nến tín hiệu", all(t["entry"] == S["px"][0][t["k"] + 1] for t in trades))


def recompute(tr, S, P):
    """Tính lại một lệnh E1 bằng cách quét mốc sự kiện (khác thuật toán của m.simulate)."""
    o, h, l, cl = S["px"]
    d, entry, stop, tp1, tp2 = tr["dir"], tr["entry"], tr["stop"], tr["tp1"], tr["tp2"]
    i = tr["k"] + 1
    hold = np_.HOLD[P["hold"]][S["kind"]]
    end = min(len(cl) - 1, i + hold - 1)
    worst = lambda k: l[k] if d > 0 else h[k]  # noqa: E731
    best = lambda k: h[k] if d > 0 else l[k]   # noqa: E731
    k_stop = next((k for k in range(i, end + 1) if (worst(k) - stop) * d <= 0 or (k > i and (o[k] - stop) * d <= 0)), None)
    k_tp = next((k for k in range(i, end + 1) if (best(k) - tp1) * d >= 0), None)
    if k_stop is not None and (k_tp is None or k_stop <= k_tp):
        gain = ((o[k_stop] - entry) if k_stop > i and (o[k_stop] - stop) * d <= 0 else (stop - entry)) * d
        reason = "dung_lo"
    elif k_tp is None:
        gain, reason = (cl[end] - entry) * d, ("het_han" if end == i + hold - 1 else "con_mo")
    else:
        x1 = o[k_tp] if (o[k_tp] - tp1) * d > 0 else tp1
        half = 0.5 * (x1 - entry) * d
        if (best(k_tp) - tp2) * d >= 0:
            gain, reason = half + 0.5 * (tp2 - entry) * d, "tp2"
        elif (cl[k_tp] - entry) * d <= 0:
            gain, reason = half, "hoa_von"
        else:
            k_be = next((k for k in range(k_tp + 1, end + 1) if (worst(k) - entry) * d <= 0 or (o[k] - entry) * d <= 0), None)
            k_t2 = next((k for k in range(k_tp + 1, end + 1) if (best(k) - tp2) * d >= 0), None)
            if k_be is not None and (k_t2 is None or k_be <= k_t2):
                px = o[k_be] if (o[k_be] - entry) * d <= 0 else entry
                gain, reason = half + 0.5 * (px - entry) * d, "hoa_von"
            elif k_t2 is not None:
                px = o[k_t2] if (o[k_t2] - tp2) * d > 0 else tp2
                gain, reason = half + 0.5 * (px - entry) * d, "tp2"
            else:
                gain, reason = half + 0.5 * (cl[end] - entry) * d, ("het_han" if end == i + hold - 1 else "con_mo")
    cost = c.COST_DEFAULTS[c.asset_kind(S["symbol"])]
    fee = c.trade_cost(entry, cost["fee_pct_side"], cost["spread_pips"], c.pip_size(S["symbol"]))
    return (gain - fee) / (abs(entry - stop) + fee), reason


def independent_tests(sets):
    P = dict(np_.PARAMS)
    total = bad = 0
    for (symbol, kind), S in sets.items():
        for tr in np_.run(S, P)[0]:
            R, reason = recompute(tr, S, P)
            total += 1
            if reason != tr["reason"] or abs(R - tr["R"]) > 1e-9:
                bad += 1
                if bad <= 3:
                    print("   lệch:", symbol, kind, tr["k"], reason, tr["reason"], R, tr["R"])
    check(f"tính lại độc lập {total} lệnh (Forex 1h, Forex 15m, crypto): khớp lý do thoát và R", total > 200 and bad == 0)


def bias_regen_test():
    """Tạo lại BIAS từng nến bằng tin_hieu.run (chậm, khoảng 30 giây) và so với bản lưu trong cache/."""
    import json
    from datetime import datetime, timezone
    import tin_hieu as t
    symbol, kind = "USDJPY", "fx15"
    res = t.run(os.path.join(np_.DATA, np_.FOLDER[kind]), symbol, kind, datetime.strptime(np_.START[kind], "%Y-%m-%d").replace(tzinfo=timezone.utc))
    with open(os.path.join(HERE, "cache", f"{symbol}_{kind}.json"), encoding="utf-8") as fh:
        cached = json.load(fh)["bars"]
    check(f"BIAS {symbol} {kind}: tạo lại bằng tin_hieu.run ({len(cached)} nến) khớp bản lưu", res["bars"] == cached)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if "--bias" in sys.argv:
        bias_regen_test()
        print("Kết quả:", "ĐẠT" if not FAIL else f"{len(FAIL)} LỖI")
        return 1 if FAIL else 0
    synthetic_tests()
    sets = {}
    for kind in ("fx", "fx15", "crypto"):
        for s in np_.SYMBOLS[kind]:
            sets[(s, kind)] = np_.load_set(s, kind)
    lookahead_tests(sets)
    independent_tests(sets)
    print("Kết quả:", "ĐẠT" if not FAIL else f"{len(FAIL)} LỖI")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
