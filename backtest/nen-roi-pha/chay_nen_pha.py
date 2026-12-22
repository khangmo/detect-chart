"""chay_nen_pha.py - chạy toàn bộ backtest "nén rồi phá" và ghi kết quả.

    python -B -I chay_nen_pha.py
Ghi ket-qua/tong_hop.txt, ket-qua/lenh_chinh.csv. Mọi tham số của luật chính nằm ở nen_pha.PARAMS (đã chốt trước khi chạy).
Các bảng độ nhạy và biến thể chỉ để xem kết luận có đổi không, KHÔNG dùng để chọn tham số.
"""
import csv
import os
import random
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nen_pha as np_  # noqa: E402
import thong_ke as ts  # noqa: E402

m, c = np_.m, np_.c
KINDS = ("fx", "fx15", "crypto")
NAME = {"fx": "Forex, nến 1h (9 cặp, 04/2025-12/2026)", "fx15": "Forex, nến 15m (9 cặp, chỉ ~2 tháng)",
        "crypto": "Crypto, nến 1h (6 mã, 10/2025-12/2026)"}
LINES = []


def out(s=""):
    print(s)
    LINES.append(s)


def summ(trades):
    if not trades:
        return "0 lệnh"
    R = [t["R"] for t in trades]
    n = len(R)
    ci = ts.ci(trades)
    ci_s = f"[{ci[0]:+.2f};{ci[1]:+.2f}]" if ci else "[ít quá]"
    return (f"n={n:4d} thắng={sum(r > 0 for r in R) / n:4.0%} dính SL={sum(t['reason'] == 'dung_lo' for t in trades) / n:4.0%} "
            f"TB={sum(R) / n:+.3f}R {ci_s} tổng={sum(R):+7.1f}R · trước phí TB={sum(t['R_gross'] for t in trades) / n:+.3f}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    P0 = dict(np_.PARAMS)
    sets = {(s, k): np_.load_set(s, k) for k in KINDS for s in np_.SYMBOLS[k]}
    NS = (10, 16, 24)
    EV = {}
    for key, S in sets.items():
        for N in NS:
            EV[(key, N)] = [dict(e, key=key) for e in np_.events(S, dict(P0, N=N))]

    def trades_of(kind, **over):
        P = dict(P0, **over)
        tr, sk = [], {}
        for s in np_.SYMBOLS[kind]:
            t, k = np_.run(sets[(s, kind)], P, EV[((s, kind), P["N"])])
            tr += t
            for a, b in k.items():
                sk[a] = sk.get(a, 0) + b
        return tr, sk

    out("== LUẬT CHÍNH (chốt trước khi chạy) ==")
    out("hộp N=16 nến · nén: bề cao <= 3.0 ATR · dán biên: <= 35% · biên được thử >= 2 lần (15%) · phá: nến ĐÓNG CỬA vượt biên theo BIAS skill")
    out("vào ở mở cửa nến kế · dừng lỗ = biên đối diện ∓ 0.25 ATR (bỏ nếu < 1 ATR) · TP1 = 1.0 x bề cao hộp, TP2 = 1.618 x (chốt 50% rồi hòa vốn)")
    out("giữ tối đa 5 ngày · phí như setup A/B (crypto 0.1%/chiều, FX 2 pip) · một lệnh mỗi mã · thua 3 lần liên tiếp nghỉ tới khi BIAS đổi")
    main_trades = {}
    out("\n== 1. KẾT QUẢ CHÍNH ==")
    for kind in KINDS:
        tr, sk = trades_of(kind)
        main_trades[kind] = tr
        evs_all = [e for s in np_.SYMBOLS[kind] for e in EV[((s, kind), 16)]]
        n_main = sum(np_.is_main(e, P0) for e in evs_all)
        out(f"\n{NAME[kind]}")
        out(f"  nến phá đầu tiên theo BIAS: {len(evs_all)} · đạt mô-típ nén+dán biên+thử biên: {n_main} · thành lệnh: {len(tr)} · bỏ vì: {sk}")
        out("  cả hai chiều  " + summ(tr))
        for d, nm in ((1, "mua"), (-1, "bán")):
            out(f"  chỉ {nm:3s}       " + summ([t for t in tr if t["dir"] == d]))
        reasons = {r: sum(t["reason"] == r for t in tr) for r in sorted({t["reason"] for t in tr})}
        rr = sorted(t["rr1"] for t in tr)
        out(f"  thoát: {reasons} · RR dự kiến tới TP1 (trước phí) trung vị {rr[len(rr) // 2]:.2f} · giữ trung vị {sorted(t['bars'] for t in tr)[len(tr) // 2]} nến")
        if kind != "fx15":
            per = {s: sum(t["R"] for t in tr if t["symbol"] == s) for s in np_.SYMBOLS[kind]}
            out("  theo mã (tổng R): " + " ".join(f"{s}:{v:+.1f}" for s, v in per.items()))
    allt = main_trades["fx"] + main_trades["crypto"]
    with open(os.path.join(HERE, "ket-qua", "lenh_chinh.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["symbol", "kind", "dir", "T", "exit_T", "entry", "stop", "tp1", "tp2", "ratio", "hug", "touches",
                                           "rr1", "R", "R_gross", "reason", "bars"], extrasaction="ignore")
        w.writeheader()
        for t in sorted(main_trades["fx"] + main_trades["fx15"] + main_trades["crypto"], key=lambda t: t["T"]):
            w.writerow(t)

    out("\n== 2. ĐỐI CHỨNG NGẪU NHIÊN: cùng chiều BIAS, cùng khoảng cách dừng lỗ và mục tiêu (theo ATR), giờ vào chọn bừa (200 lượt) ==")
    pools = {key: np_.baseline_pool(S) for key, S in sets.items()}
    for kind in KINDS:
        tr = main_trades[kind]
        if not tr:
            continue
        rng = random.Random(5)
        max_bars = np_.HOLD[P0["hold"]][kind]
        res = []
        for _ in range(200):
            tot = nstop = nwin = 0
            for t in tr:
                key = (t["symbol"], kind)
                S = sets[key]
                pool = pools[key][t["dir"]]
                k2 = pool[rng.randrange(len(pool))]
                scale = S["atr"][k2] / t["a"]
                entry, d = S["px"][0][k2 + 1], t["dir"]
                stop = entry - d * abs(t["entry"] - t["stop"]) * scale
                tp1 = entry + d * abs(t["tp1"] - t["entry"]) * scale
                tp2 = entry + d * abs(t["tp2"] - t["entry"]) * scale if t["tp2"] is not None else None
                gain, _j, reason = m.simulate(S["px"], k2 + 1, d, entry, stop, tp1, tp2, max_bars, True)
                cost = c.COST_DEFAULTS[c.asset_kind(t["symbol"])]
                fee = c.trade_cost(entry, cost["fee_pct_side"], cost["spread_pips"], c.pip_size(t["symbol"]))
                r = (gain - fee) / (abs(entry - stop) + fee)
                tot += r
                nstop += reason == "dung_lo"
                nwin += r > 0
            res.append((tot / len(tr), nwin / len(tr), nstop / len(tr)))
        a = np.array(res)
        actual = sum(t["R"] for t in tr) / len(tr)
        out(f"  {NAME[kind]}: tín hiệu TB {actual:+.3f}R (thắng {sum(t['R'] > 0 for t in tr) / len(tr):.0%}, SL {sum(t['reason'] == 'dung_lo' for t in tr) / len(tr):.0%}) · "
            f"ngẫu nhiên TB {a[:, 0].mean():+.3f}R (90% trong {np.quantile(a[:, 0], .05):+.2f}..{np.quantile(a[:, 0], .95):+.2f}; thắng {a[:, 1].mean():.0%}, SL {a[:, 2].mean():.0%}) · "
            f"tỷ lệ lượt ngẫu nhiên >= tín hiệu: {np.mean(a[:, 0] >= actual):.0%}")

    out("\n== 3. NGHIÊN CỨU SỰ KIỆN: sau nến phá, giá chạm +1 ATR trước hay -1 ATR trước (24 nến, vào ở mở cửa nến kế, không phí) ==")
    out("   so từng nhóm với MỌI nến có cùng BIAS cùng chiều (nhóm đối chứng); p = tỷ lệ mẫu ngẫu nhiên cùng cỡ và cùng cơ cấu chiều đạt >= nhóm")
    H = P0["H"]
    for kind in KINDS:
        base = {1: [], -1: []}
        base_rng = []
        for s in np_.SYMBOLS[kind]:
            key = (s, kind)
            S = sets[key]
            for d in (1, -1):
                for k in pools[key][d]:
                    base[d].append(np_.outcome(S, k, d, S["atr"][k], H)[0])
                    base_rng.append(np_.fwd_range(S, k, H, S["atr"][k]))
        base = {d: np.array(v) for d, v in base.items()}
        evs = [e for s in np_.SYMBOLS[kind] for e in EV[((s, kind), P0["N"])]]
        groups = {"mô-típ: nén + dán biên + thử biên": [e for e in evs if np_.is_main(e, P0)],
                  "nén nhưng không dán biên / ít thử": [e for e in evs if e["ratio"] <= P0["K"] and not np_.is_main(e, P0)],
                  "không nén (hộp rộng > 3 ATR)": [e for e in evs if e["ratio"] > P0["K"]],
                  "mọi nến phá đầu tiên": evs}
        out(f"\n  {NAME[kind]}")
        for d in (1, -1):
            out(f"    đối chứng chiều {'mua' if d > 0 else 'bán'} (mọi nến có BIAS): n={len(base[d])} chạm +1 trước {np.mean(base[d] == 1):.1%}, -1 trước {np.mean(base[d] == -1):.1%}, "
                f"chưa chạm {np.mean(base[d] == 0):.1%} → tỷ lệ +1/(+1 và -1) = {np_.rate(base[d]):.1%}")
        out(f"    biên độ cao-thấp {H} nến sau của MỌI nến có BIAS (đối chứng): trung vị {np.median(base_rng):.1f} ATR")
        for name, evs_g in groups.items():
            by_d = {}
            fin = []
            rngs = []
            for d in (1, -1):
                ev_d = [e for e in evs_g if e["d"] == d]
                kept = []
                for s in np_.SYMBOLS[kind]:                      # khử trùng theo từng mã
                    kept += np_.dedupe([e for e in ev_d if e["key"][0] == s], P0["N"])
                oc = [np_.outcome(sets[e["key"]], e["k"], d, e["a"], H) for e in kept]
                rngs += [np_.fwd_range(sets[e["key"]], e["k"], H, e["a"]) for e in kept]
                by_d[d] = np.array([x[0] for x in oc], dtype=int)
                fin += [x[1] for x in oc]
            allo = np.concatenate([by_d[1], by_d[-1]])
            if len(allo) < 5:
                out(f"    {name:36s} n={len(allo)} (ít quá)")
                continue
            reps_rate, p = [], 0
            rng = np.random.default_rng(3)
            obs = np_.rate(allo)
            hits = 0
            for _ in range(2000):
                samp = np.concatenate([rng.choice(base[d], size=len(by_d[d]), replace=False) for d in (1, -1) if len(by_d[d])])
                r = np_.rate(samp)
                reps_rate.append(r)
                hits += r >= obs
            out(f"    {name:36s} n={len(allo):4d} (mua {len(by_d[1])}, bán {len(by_d[-1])}) +1 trước {np.mean(allo == 1):.1%} · -1 trước {np.mean(allo == -1):.1%} · "
                f"chưa chạm {np.mean(allo == 0):.1%} → +1/(+1,-1) = {obs:.1%} (ngẫu nhiên {np.mean(reps_rate):.1%}) p={(hits + 1) / 2001:.3f} · lãi lỗ cuối kỳ TB {np.mean(fin):+.2f} ATR "
                f"· biên độ {H} nến sau: trung vị {np.median(rngs):.1f} ATR")

    out("\n== 3b. LIỀU LƯỢNG: chia MỌI nến phá đầu tiên thành 3 nhóm theo độ nén (bề cao hộp / ATR); nén hơn có theo hướng tốt hơn không? ==")
    for kind in KINDS:
        base = {1: [], -1: []}
        for s_ in np_.SYMBOLS[kind]:
            key = (s_, kind)
            for d in (1, -1):
                base[d] += [np_.outcome(sets[key], k, d, sets[key]["atr"][k], H)[0] for k in pools[key][d]]
        base = {d: np.array(v) for d, v in base.items()}
        kept = []
        for s_ in np_.SYMBOLS[kind]:
            for d in (1, -1):
                kept += np_.dedupe([e for e in EV[((s_, kind), P0["N"])] if e["d"] == d and e["key"][0] == s_], P0["N"])
        ratios = np.array([e["ratio"] for e in kept])
        q1, q2 = np.quantile(ratios, [1 / 3, 2 / 3])
        out(f"  {NAME[kind]}: mốc 1/3 = {q1:.2f} ATR, 2/3 = {q2:.2f} ATR")
        for lab, sel in (("nén nhất", ratios <= q1), ("giữa", (ratios > q1) & (ratios <= q2)), ("rộng nhất", ratios > q2)):
            grp = [e for e, f in zip(kept, sel) if f]
            by_d = {d: np.array([np_.outcome(sets[e["key"]], e["k"], d, e["a"], H)[0] for e in grp if e["d"] == d], dtype=int) for d in (1, -1)}
            allo = np.concatenate([by_d[1], by_d[-1]])
            rng = np.random.default_rng(3)
            obs = np_.rate(allo)
            sims = [np_.rate(np.concatenate([rng.choice(base[d], size=len(by_d[d]), replace=False) for d in (1, -1) if len(by_d[d])])) for _ in range(2000)]
            out(f"    {lab:10s} n={len(allo):4d} +1 trước {np.mean(allo == 1):.1%} · -1 trước {np.mean(allo == -1):.1%} → +1/(+1,-1) = {obs:.1%} "
                f"(ngẫu nhiên {np.mean(sims):.1%}) p={(sum(x >= obs for x in sims) + 1) / 2001:.3f}")

    out("\n== 4. ĐỘ NHẠY: đổi N (số nến của hộp) và K (độ nén) quanh giá trị chính; chỉ để xem kết luận có đổi không ==")
    for kind in ("fx", "crypto"):
        out(f"  {NAME[kind]}  (mỗi ô: số lệnh, TB R sau phí)")
        for N in NS:
            cells = []
            for K in (2.5, 3.0, 4.0):
                tr, _ = trades_of(kind, N=N, K=K)
                cells.append(f"K={K}: n={len(tr):3d} {sum(t['R'] for t in tr) / max(len(tr), 1):+.3f}R")
            out(f"    N={N:2d}  " + " | ".join(cells))

    out("\n== 5. BIẾN THỂ (mỗi dòng đổi MỘT thứ so với luật chính) ==")
    variants = [("luật chính", {}), ("dừng lỗ giữa hộp (chặt hơn)", dict(stop="giua")), ("thoát một lần ở 1R", dict(exit="E2")),
                ("thoát một lần ở 2R", dict(exit="E3")), ("giữ tối đa 30 ngày", dict(hold="30d")),
                ("không nghỉ sau 3 lần thua", dict(pause=False)), ("chỉ cần nén (bỏ dán biên, thử biên)", dict(hug=9.9, touches=0)),
                ("không tính phí", dict(fee_k=0.0)), ("phí bằng một nửa", dict(fee_k=0.5))]
    for kind in ("fx", "crypto"):
        out(f"  {NAME[kind]}")
        for name, over in variants:
            tr, _ = trades_of(kind, **over)
            out(f"    {name:38s} " + summ(tr))
    out("\n== 6. BỘ LỌC XU HƯỚNG ĐƠN GIẢN THAY CHO BIAS CỦA SKILL (giá ngoài cả hai EMA 34/89 và EMA34 đúng phía EMA89, trên khung vào lệnh) ==")
    out("   để loại trừ khả năng BIAS (cần hai khung đồng thuận) đang chặn mất cơ hội; mọi thứ khác giữ nguyên")
    for kind in KINDS:
        alt = {}
        for s_ in np_.SYMBOLS[kind]:
            S = sets[(s_, kind)]
            cl = S["px"][3]
            e34, e89 = c.ema(cl, 34), c.ema(cl, 89)

            def dir_at(k):
                if e34[k] is None or e89[k] is None:
                    return 0
                return 1 if (cl[k] > e34[k] and cl[k] > e89[k] and e34[k] > e89[k]) else -1 if (cl[k] < e34[k] and cl[k] < e89[k] and e34[k] < e89[k]) else 0
            S2 = dict(S, bars=[[k, T, dir_at(k), a] for k, T, _d, a in S["bars"]])
            alt[s_] = S2
        tr, evs_all = [], []
        for s_ in np_.SYMBOLS[kind]:
            ev = [dict(e, key=(s_, kind)) for e in np_.events(alt[s_], P0)]
            evs_all += ev
            tr += np_.run(alt[s_], P0, ev)[0]
        base = {1: [], -1: []}
        for s_ in np_.SYMBOLS[kind]:
            for d, ks in np_.baseline_pool(alt[s_]).items():
                base[d] += [np_.outcome(alt[s_], k, d, alt[s_]["atr"][k], H)[0] for k in ks]
        base = {d: np.array(v) for d, v in base.items()}
        grp = []
        for s_ in np_.SYMBOLS[kind]:
            for d in (1, -1):
                grp += np_.dedupe([e for e in evs_all if e["key"][0] == s_ and e["d"] == d and np_.is_main(e, P0)], P0["N"])
        by_d = {d: np.array([np_.outcome(alt[e["key"][0]], e["k"], d, e["a"], H)[0] for e in grp if e["d"] == d], dtype=int) for d in (1, -1)}
        allo = np.concatenate([by_d[1], by_d[-1]])
        rng = np.random.default_rng(3)
        obs = np_.rate(allo)
        sims = [np_.rate(np.concatenate([rng.choice(base[d], size=len(by_d[d]), replace=False) for d in (1, -1) if len(by_d[d])])) for _ in range(2000)]
        out(f"  {NAME[kind]}")
        out("    giao dịch  " + summ(tr))
        out(f"    nghiên cứu sự kiện, mô-típ: n={len(allo)} +1/(+1,-1) = {obs:.1%} (ngẫu nhiên {np.mean(sims):.1%}) p={(sum(x >= obs for x in sims) + 1) / 2001:.3f}")
    with open(os.path.join(HERE, "ket-qua", "tong_hop.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(LINES) + "\n")


if __name__ == "__main__":
    main()
