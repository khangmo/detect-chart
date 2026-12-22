"""mo_phong.py - bước 2 của backtest: mô phỏng lệnh từ tín hiệu của tin_hieu.py, thống kê và đối chứng ngẫu nhiên.

    python -B -I mo_phong.py THU_MUC_DU_LIEU THU_MUC_TIN_HIEU THU_MUC_KET_QUA

LUẬT (chốt trước khi chạy, theo skill 1.6.2; không chỉnh theo kết quả)
- Chỉ lấy tín hiệu cùng chiều BIAS (bán được cả crypto lẫn FX). Vào ở giá MỞ CỬA của nến vào lệnh kế tiếp.
- Setup A: khung vào báo TRIGGER. Dừng lỗ sát = cực trị nhịp hồi ∓ 0.3 ATR khung vào; rộng = P2 ∓ 0.25 ATR khung chính.
- Setup B: khung chính (thang chi tiết) báo TRIGGER, xét ở mỗi lần đóng nến khung chính. Dừng lỗ sát/rộng theo kế hoạch.
- Chọn dừng lỗ: phương án đầu tiên (sát rồi rộng) cách vào >= 1 ATR khung chính VÀ có mục tiêu RR >= 1 sau phí; không có thì bỏ.
- Mục tiêu do chart_calc._check_plan chọn: extension chu kỳ (TP1, TP2), nếu chưa được thì cản gần nhất, hoặc điểm cuối C1.
- Không vào khi giá quá xa EMA cùng chiều, hoặc có phân kỳ ngược chiều còn hiệu lực trên khung chính.
- Không vào khi C2 đã hồi quá 76.4% (playbook: "không ra quyết định"). Setup B còn cần khung vào lệnh cùng phía hai EMA.
  (Hai luật này được thêm sau lượt chạy đầu vì lượt đó bỏ sót; biến thể khong_bo_76 và khong_xet_khung_vao_b giữ cách cũ.)
- Chốt 50% ở TP1, dời dừng lỗ về điểm vào; phần còn lại ra ở TP2, ở hòa vốn, hoặc sau 30 ngày. Lệnh chưa chạm gì: đóng sau 30 ngày.
- Trong một nến chạm cả dừng lỗ lẫn mục tiêu: tính là dính dừng lỗ. Mở cửa nhảy qua dừng lỗ: ra ở giá mở cửa.
- Mỗi mã, mỗi setup chỉ một lệnh mở. Dính dừng lỗ 3 lần liên tiếp trên một mã: nghỉ tới khi BIAS đổi.
- Phí khứ hồi: crypto 0.1% mỗi chiều; FX 2 pip. Không tính funding, swap, trượt giá.
R = (lãi theo giá - phí) / (quãng dừng lỗ + phí): thua đủ một dừng lỗ là đúng -1R.
"""
import csv
import glob
import json
import os
import random
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "bo-skill-doc-bieu-do", "chart-playbook", "scripts"))
import chart_calc as c  # noqa: E402

ENTRY_FRAME = {"crypto": "h1", "fx": "h1", "fx15": "m15"}
MAX_BARS = {"crypto": 30 * 24, "fx": 30 * 24 * 5 // 7, "fx15": 30 * 24 * 4 * 5 // 7}

VARIANTS = {   # tên: (cách chọn dừng lỗ, chốt nửa, lọc phân kỳ, nghỉ sau 3 lần, hệ số phí, hệ số hạn giữ lệnh)
    "goc": ("auto", True, True, True, 1.0, 1.0),
    "chot_het_tp1": ("auto", False, True, True, 1.0, 1.0),
    "khong_loc_phan_ky": ("auto", True, False, True, 1.0, 1.0),
    "khong_nghi_3_lan": ("auto", True, True, False, 1.0, 1.0),
    "dung_lo_sat": ("tight", True, True, True, 1.0, 1.0),
    "dung_lo_rong": ("wide", True, True, True, 1.0, 1.0),
    "phi_mot_nua": ("auto", True, True, True, 0.5, 1.0),
    "khong_phi": ("auto", True, True, True, 0.0, 1.0),
    "han_10_ngay": ("auto", True, True, True, 1.0, 1 / 3),      # thêm sau khi chạy thử: kết quả có phụ thuộc hạn giữ không
    "han_60_ngay": ("auto", True, True, True, 1.0, 2.0),
    "bi_quan_trong_nen": ("auto", True, True, True, 1.0, 1.0),  # nến chạm TP1 mà cũng chạm điểm vào: coi phần còn lại đã hòa vốn
    "khong_bo_76": ("auto", True, True, True, 1.0, 1.0),
    "khong_xet_khung_vao_b": ("auto", True, True, True, 1.0, 1.0),
    "chi_hoi_nong": ("auto", True, True, True, 1.0, 1.0),       # chỉ vào khi C2 hồi <= 50% (lựa chọn "đứng ngoài" khi hồi sâu)
}


def simulate(px, idx, d, entry, stop, tp1, tp2, max_bars, half, pess=False):
    """Trả (lãi theo giá trên 1 đơn vị, chỉ số nến thoát, lý do)."""
    o, h, l, cl = px
    got, pos, cur, hit1 = 0.0, 1.0, stop, False
    for j in range(idx, len(o)):
        if (o[j] - cur) * d <= 0 and j > idx:
            return got + pos * (o[j] - entry) * d, j, "hoa_von" if hit1 else "dung_lo"
        if ((l[j] if d > 0 else h[j]) - cur) * d <= 0:
            return got + pos * (cur - entry) * d, j, "hoa_von" if hit1 else "dung_lo"
        fav = h[j] if d > 0 else l[j]
        if not hit1 and (fav - tp1) * d >= 0:
            x = o[j] if (o[j] - tp1) * d > 0 else tp1
            if not half:
                return (x - entry) * d, j, "tp1"
            got, pos, hit1, cur = 0.5 * (x - entry) * d, 0.5, True, entry
            if pess and ((l[j] if d > 0 else h[j]) - entry) * d <= 0:
                return got, j, "hoa_von"
            if tp2 is not None and (fav - tp2) * d >= 0:
                return got + pos * (tp2 - entry) * d, j, "tp2"
            if (cl[j] - entry) * d <= 0:                      # chạm TP1 rồi đóng cửa lại quá điểm vào: phần còn lại hòa vốn
                return got, j, "hoa_von"
            continue
        if hit1 and tp2 is not None and (fav - tp2) * d >= 0:
            x = o[j] if (o[j] - tp2) * d > 0 else tp2
            return got + pos * (x - entry) * d, j, "tp2"
        if j - idx + 1 >= max_bars:
            return got + pos * (cl[j] - entry) * d, j, "het_han"
    return got + pos * (cl[-1] - entry) * d, len(o) - 1, "con_mo"


def plan_targets(sig, entry, stop, cost_of):
    """Mục tiêu đúng như chart_calc._check_plan chọn cho một điểm vào và dừng lỗ."""
    b_detail = {"plan": sig["plan"], "status": {"state": sig["b_state"]}}
    legs = {"state": "OK" if sig["plan"] else "NO_C1", "direction": sig["legs_dir"]}
    pc = c._check_plan({"entry": entry, "stop": stop}, b_detail, legs, sig["cycle"], cost_of)
    t = pc.get("targets")
    if t and t["tp1"]:
        return t["tp1"]["price"], (t["tp2"]["price"] if t["tp2"] else None), "chu_ky"
    for key, basis in (("obstacle_target", "can"), ("c1_end_target", "c1")):
        if pc.get(key) and pc[key]["usable"]:
            return pc[key]["price"], None, basis
    return None


def pick_plan(sig, entry, mode, cost_of):
    d, atr_p = sig["dir"], sig["atr_p"]
    plan_stops = (sig["plan"] or {}).get("stops") or {}
    if sig["setup"] == "A":
        tight = sig["extreme"] - d * 0.3 * sig["atr_e"]
    else:
        tight = plan_stops.get("tight")
    options = [("sat", tight), ("rong", plan_stops.get("wide"))]
    if mode == "tight":
        options = options[:1]
    elif mode == "wide":
        options = options[1:]
    for name, stop in options:
        if stop is None or (entry - stop) * d <= 0:
            continue
        if mode == "auto" and abs(entry - stop) < atr_p:
            continue
        tg = plan_targets(sig, entry, stop, cost_of)
        if tg:
            return name, stop, tg
    return None


def run_symbol(data, px, times, variant):
    mode, half, use_div, use_pause, fee_k, hold_k = VARIANTS[variant]
    symbol, kind = data["symbol"], data["kind"]
    cost = c.COST_DEFAULTS[c.asset_kind(symbol)]
    pip = c.pip_size(symbol)

    def cost_of(price):
        return c.trade_cost(price, cost["fee_pct_side"] * fee_k, cost["spread_pips"] * fee_k, pip)

    direction_at = {row[0]: row[2] for row in data["bars"]}
    busy, streak, paused, pending, trades, skipped = {"A": 0, "B": 0}, 0, None, [], [], {}

    def skip(why):
        skipped[why] = skipped.get(why, 0) + 1

    for sig in data["signals"]:
        k = sig["k"]
        for tr in sorted([t for t in pending if t["exit_k"] <= k], key=lambda t: t["exit_k"]):
            pending.remove(tr)
            streak = streak + 1 if tr["reason"] == "dung_lo" else 0
            if use_pause and streak >= 3 and paused is None:
                paused = (tr["dir"], tr["exit_k"])
        if paused and any(direction_at.get(j, paused[0]) != paused[0] for j in range(paused[1], k + 1)):
            paused, streak = None, 0
        if paused:
            skip("nghi_sau_3_lan")
            continue
        if sig["far"]:
            skip("qua_xa_ema")
            continue
        if use_div and sig["div"]:
            skip("phan_ky_nguoc")
            continue
        if variant != "khong_bo_76" and sig["depth"] == "REVERSAL_RISK":
            skip("hoi_qua_76")
            continue
        if variant == "chi_hoi_nong" and sig["depth"] != "SHALLOW":
            skip("khong_phai_hoi_nong")
            continue
        if sig["setup"] == "B" and variant != "khong_xet_khung_vao_b":
            cl, d = px[3][max(0, k - 599):k + 1], sig["dir"]
            if not all((cl[-1] - c.ema(cl, n)[-1]) * d > 0 for n in (34, 89)):
                skip("khung_vao_nguoc")
                continue
        if k < busy[sig["setup"]]:
            skip("dang_co_lenh")
            continue
        idx = k + 1
        if idx >= len(px[0]):
            continue
        entry = px[0][idx]
        got = pick_plan(sig, entry, mode, cost_of)
        if not got:
            skip("khong_dat_chuan")
            continue
        stop_name, stop, (tp1, tp2, basis) = got
        d = sig["dir"]
        gain, j, reason = simulate(px, idx, d, entry, stop, tp1, tp2, int(MAX_BARS[kind] * hold_k), half, variant == "bi_quan_trong_nen")
        fee, risk = cost_of(entry), abs(entry - stop)
        tr = {"symbol": symbol, "kind": kind, "setup": sig["setup"], "dir": d, "k": k, "exit_k": j, "T": sig["T"],
              "exit_T": times[j], "entry": entry, "stop": stop, "stop_type": stop_name, "tp1": tp1, "tp2": tp2, "basis": basis,
              "R": (gain - fee) / (risk + fee), "R_gross": gain / risk, "reason": reason, "bars": j - idx + 1,
              "atr_p": sig["atr_p"], "depth": sig["depth"]}
        busy[sig["setup"]] = j
        pending.append(tr)
        trades.append(tr)
    return trades, skipped


def load_px(data_dir, symbol, kind):
    bars = c.closed_only(c.load_ohlcv(os.path.join(data_dir, symbol, ENTRY_FRAME[kind] + ".csv")))
    return (bars["open"], bars["high"], bars["low"], bars["close"]), [int(t.timestamp()) for t in bars["time"]]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    data_root, sig_dir, out_dir = sys.argv[1], sys.argv[2], sys.argv[3]
    os.makedirs(out_dir, exist_ok=True)
    sets = []
    for path in sorted(glob.glob(os.path.join(sig_dir, "*.json"))):
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        folder = "cryptocal" if data["kind"] == "crypto" else "fxcal"
        px, times = load_px(os.path.join(data_root, folder), data["symbol"], data["kind"])
        sets.append((data, px, times))
    results, skips = {}, {}
    for variant in VARIANTS:
        results[variant], skips[variant] = [], {}
        for data, px, times in sets:
            trades, skipped = run_symbol(data, px, times, variant)
            results[variant] += trades
            for key, n in skipped.items():
                skips[variant][(data["kind"], key)] = skips[variant].get((data["kind"], key), 0) + n
    fields = ["symbol", "kind", "setup", "dir", "T", "exit_T", "entry", "stop", "stop_type", "tp1", "tp2", "basis", "R", "R_gross",
              "reason", "bars", "depth"]
    for variant, trades in results.items():
        with open(os.path.join(out_dir, f"lenh_{variant}.csv"), "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
            w.writeheader()
            for tr in sorted(trades, key=lambda t: t["T"]):
                row = dict(tr)
                for key in ("T", "exit_T"):
                    row[key] = datetime.fromtimestamp(tr[key], timezone.utc).strftime("%Y-%m-%d %H:%M")
                w.writerow(row)

    # đối chứng: cùng cấu trúc lệnh (khoảng cách dừng lỗ, mục tiêu theo ATR khung chính), thời điểm vào chọn ngẫu nhiên
    rng = random.Random(20261218)
    by_key = {(data["symbol"], data["kind"]): (data, px) for data, px, _t in sets}
    pools = {}
    for (symbol, kind), (data, px) in by_key.items():
        usable = [(k, d, a) for k, _T, d, a in data["bars"] if k + 1 < len(px[0]) and a]
        pools[(symbol, kind)] = {1: [x for x in usable if x[1] == 1], -1: [x for x in usable if x[1] == -1], 0: usable}
    baseline = {}
    for group, keep in (("A", lambda t: t["setup"] == "A"), ("B", lambda t: t["setup"] == "B")):
        for kind in ("crypto", "fx", "fx15"):
            trades = [t for t in results["goc"] if keep(t) and t["kind"] == kind]
            if not trades:
                continue
            means = {"cung_bias": [], "bat_ky": []}
            for _ in range(200):
                for mode in means:
                    total = 0.0
                    for t in trades:
                        data, px = by_key[(t["symbol"], kind)]
                        pool = pools[(t["symbol"], kind)][t["dir"] if mode == "cung_bias" else 0]
                        k, _d, atr_p = pool[rng.randrange(len(pool))]
                        entry = px[0][k + 1]
                        d = t["dir"]
                        dist = lambda price: abs(price - t["entry"]) / t["atr_p"] * atr_p  # noqa: E731
                        stop = entry - d * dist(t["stop"])
                        tp1 = entry + d * dist(t["tp1"])
                        tp2 = entry + d * dist(t["tp2"]) if t["tp2"] is not None else None
                        gain, _j, _r = simulate(px, k + 1, d, entry, stop, tp1, tp2, MAX_BARS[kind], True)
                        cost = c.COST_DEFAULTS[c.asset_kind(t["symbol"])]
                        fee = c.trade_cost(entry, cost["fee_pct_side"], cost["spread_pips"], c.pip_size(t["symbol"]))
                        total += (gain - fee) / (abs(entry - stop) + fee)
                    means[mode].append(total / len(trades))
            actual = sum(t["R"] for t in trades) / len(trades)
            baseline[f"{group}|{kind}"] = {mode: {"mean": sum(v) / len(v), "p05": sorted(v)[10], "p95": sorted(v)[189],
                                                  "share_ge_actual": sum(1 for x in v if x >= actual) / len(v)}
                                           for mode, v in means.items()}
    with open(os.path.join(out_dir, "tong_hop.json"), "w", encoding="utf-8") as fh:
        json.dump({"results": {v: t for v, t in results.items()},
                   "skips": {v: {f"{k[0]}|{k[1]}": n for k, n in s.items()} for v, s in skips.items()},
                   "baseline": baseline}, fh)
    for variant, trades in results.items():
        print(variant, len(trades), "lệnh; tổng R sau phí", round(sum(t["R"] for t in trades), 1))


if __name__ == "__main__":
    main()
