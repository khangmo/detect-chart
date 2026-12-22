#!/usr/bin/env python3
"""calibrate_flat.py - đo xem ngưỡng "EMA 89 đi ngang" của bộ skill có hợp với dữ liệu của bạn không.

Bộ lọc xu hướng chỉ cho phép mua (bán) khi giá nằm trên (dưới) cả hai EMA VÀ EMA 89 đã dốc đủ rõ trong 20 nến; dốc chưa đủ
thì coi là đi ngang và kết luận là "đứng ngoài". Hai cách đo độ dốc (cả hai là [ADD], xem references/rules-spec.yaml):
- hồ sơ crypto (mặc định): EMA 89 đổi hơn 1% trong 20 nến, tính theo phần trăm giá;
- hồ sơ FX: EMA 89 đổi hơn K lần ATR(14) trong 20 nến, tính theo biến động của chính tài sản và khung đó.
Tính theo phần trăm thì tài sản biến động nhỏ (cặp tiền, vài chục pip mỗi ngày) gần như luôn bị coi là "đi ngang"; tính theo
ATR thì một mốc dùng được cho nhiều tài sản. Chạy công cụ này trên dữ liệu của bạn trước khi tin kết luận "đứng ngoài":

    python calibrate_flat.py h4_btc.csv h4_eth.csv [--pct 1] [--atr 1] [--target-unclear 52]
    python calibrate_flat.py selftest

Với mỗi CSV (cột open, high, low, close; nên có time và closed; chỉ dùng nến đã đóng) in: số nến, ATR trung vị theo phần
trăm giá, tỷ lệ nến ở từng trạng thái (UP, DOWN, UNCLEAR) theo từng cách đo, phân vị của độ dốc |EMA89 trong 20 nến| tính theo
ATR, và độ dốc hiện tại. Cuối cùng (có từ hai tệp trở lên) in một dòng GỘP và mốc K làm tỷ lệ UNCLEAR bằng
--target-unclear (mặc định lấy đúng tỷ lệ UNCLEAR của cách đo phần trăm trên chính các tệp đó). UNCLEAR là tỷ lệ nến mà
bộ lọc bảo đứng ngoài; mốc tốt không để nó quá cao (bộ skill gần như không bao giờ cho phép vào lệnh) hay quá thấp (mọi nhịp
nhiễu đều thành xu hướng).
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chart_calc as cc  # noqa: E402


def _q(sorted_vals, p):
    return sorted_vals[min(len(sorted_vals) - 1, int(len(sorted_vals) * p))]


def series_states(bars, lookback: int, pct: float, k: float):
    """Trạng thái bộ lọc tại từng nến, theo cả hai cách đo: (danh sách trạng thái pct, trạng thái atr, |độ dốc| theo ATR,
    ATR theo phần trăm giá). Dùng đúng hàm classify_trend của chart_calc.py, nên không lệch với kết quả của `analyze`."""
    H, L, C = bars["high"], bars["low"], bars["close"]
    e34, e89, a = cc.ema(C, 34), cc.ema(C, 89), cc.atr(H, L, C, int(cc.PARAMS["atr_length"]))
    st_pct, st_atr, slope, atr_pct = [], [], [], []
    for i in range(len(C)):
        if i < lookback or e89[i] is None or e89[i - lookback] is None or e34[i] is None or not a[i]:
            continue
        st_pct.append(cc.classify_trend(C[i], e34[i], e89[i], e89[i - lookback], None, pct, None)["state"])
        st_atr.append(cc.classify_trend(C[i], e34[i], e89[i], e89[i - lookback], a[i], pct, k)["state"])
        slope.append(abs(e89[i] - e89[i - lookback]) / a[i])
        atr_pct.append(a[i] / C[i] * 100.0)
    return st_pct, st_atr, slope, atr_pct


def _share(states):
    n = len(states) or 1
    return {s: states.count(s) / n * 100 for s in ("UP", "DOWN", "UNCLEAR")}


def _fmt(sh):
    return f"UP {sh['UP']:.0f}% · DOWN {sh['DOWN']:.0f}% · UNCLEAR {sh['UNCLEAR']:.0f}%"


def k_for_target(bars_list, lookback: int, target_unclear: float) -> float:
    """Mốc K (theo ATR) làm tỷ lệ UNCLEAR gộp bằng target_unclear (%), tìm bằng chia đôi trên [0, 10]."""
    lo, hi = 0.0, 10.0
    for _ in range(40):
        mid = (lo + hi) / 2
        un = tot = 0
        for b in bars_list:
            _p, sa, _s, _ap = series_states(b, lookback, 1.0, mid)
            un += sa.count("UNCLEAR")
            tot += len(sa)
        share = un / tot * 100 if tot else 0.0
        lo, hi = (mid, hi) if share < target_unclear else (lo, mid)
    return (lo + hi) / 2


def selftest() -> int:
    fails = 0

    def check(name, ok, detail=""):
        nonlocal fails
        print(("OK   " if ok else "FAIL ") + name + (" | " + detail if detail else ""))
        if not ok:
            fails += 1

    def mk(closes):
        return {"high": [c + 0.5 for c in closes], "low": [c - 0.5 for c in closes], "close": list(closes)}

    flat = mk([100.0 + (0.3 if i % 2 else -0.3) for i in range(400)])
    sp, sa, sl, ap = series_states(flat, 20, 1.0, 1.0)
    check("chuỗi đi ngang: mọi nến UNCLEAR theo cả hai cách", set(sp) == {"UNCLEAR"} and set(sa) == {"UNCLEAR"})
    ramp = mk([100.0 + 0.5 * i for i in range(400)])
    sp, sa, sl, ap = series_states(ramp, 20, 1.0, 1.0)
    check("chuỗi tăng đều: cuối chuỗi UP theo cả hai cách", sp[-1] == "UP" and sa[-1] == "UP")
    # tài sản biến động nhỏ: tăng 0.02%/nến, ATR cỡ 0.05% giá -> cách đo phần trăm coi là phẳng, cách đo ATR coi là xu hướng
    small = mk([100.0 * (1 + 0.0002) ** i for i in range(600)])
    small = {"high": [c * 1.0003 for c in small["close"]], "low": [c * 0.9997 for c in small["close"]], "close": small["close"]}
    sp, sa, sl, ap = series_states(small, 20, 1.0, 1.0)
    check("tài sản biến động nhỏ: theo % là UNCLEAR, theo ATR là UP (đúng lý do cần hồ sơ FX)",
          sp[-1] == "UNCLEAR" and sa[-1] == "UP", f"độ dốc {sl[-1]:.2f} ATR")
    # chuỗi giả lập có nhiều chế độ độ dốc (cố định hạt giống nên lặp lại được): tỷ lệ UNCLEAR phải tăng theo K,
    # và k_for_target phải tìm đúng K cho tỷ lệ mục tiêu
    import random
    rng, px, closes = random.Random(7), 100.0, []
    for i in range(2400):
        drift = (0.0, 0.0012, -0.0012, 0.0004)[(i // 150) % 4]
        px *= 1.0 + drift + rng.gauss(0.0, 0.004)
        closes.append(px)
    mixed = mk(closes)

    def unclear_at(kk):
        sa_ = series_states(mixed, 20, 1.0, kk)[1]
        return sa_.count("UNCLEAR") / len(sa_) * 100

    check("tỷ lệ UNCLEAR tăng khi K tăng", unclear_at(0.5) < unclear_at(1.0) < unclear_at(2.0), f"{unclear_at(0.5):.0f}% < {unclear_at(1.0):.0f}% < {unclear_at(2.0):.0f}%")
    k = k_for_target([mixed], 20, 60.0)
    check("k_for_target: với K tìm được, tỷ lệ UNCLEAR đạt mục tiêu 60% (sai số dưới 1 điểm phần trăm)",
          abs(unclear_at(k) - 60.0) < 1.0 and 0.1 < k < 9.9, f"K = {k:.2f} -> {unclear_at(k):.1f}%")
    print("\nResult:", "ALL PASSED" if fails == 0 else f"{fails} FAILED")
    return 0 if fails == 0 else 1


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    if len(sys.argv) == 2 and sys.argv[1] == "selftest":
        return selftest()
    ap = argparse.ArgumentParser(description="Đo ngưỡng EMA 89 đi ngang theo phần trăm và theo ATR.")
    ap.add_argument("files", nargs="+", help="CSV nến (cột open, high, low, close; nên có time và closed)")
    ap.add_argument("--lookback", type=int, default=int(cc.PARAMS["flat_lookback"]))
    ap.add_argument("--pct", type=float, default=float(cc.PARAMS["flat_pct"]), help="ngưỡng phần trăm (cách đo của hồ sơ crypto)")
    ap.add_argument("--atr", type=float, default=1.0, help="ngưỡng K theo ATR để so sánh (cách đo của hồ sơ FX)")
    ap.add_argument("--target-unclear", type=float, help="tỷ lệ UNCLEAR (%%) muốn đạt khi gợi ý K cho nhóm tệp")
    a = ap.parse_args()
    loaded = []
    for path in a.files:
        try:
            bars = cc.closed_only(cc.load_ohlcv(path))
        except (ValueError, OSError) as exc:
            print(f"{path}: lỗi {exc}")
            continue
        sp, sa, sl, ap_ = series_states(bars, a.lookback, a.pct, a.atr)
        if len(sl) < 100:
            print(f"{path}: chỉ có {len(sl)} nến dùng được (< 100), không đủ để hiệu chỉnh")
            continue
        loaded.append((path, bars, sp, sa, sl, ap_))
        sec = cc.bar_seconds(bars)
        s = sorted(sl)
        print(f"== {path} · khung {cc.frame_label(sec)} · {len(sl)} nến · ATR trung vị {sorted(ap_)[len(ap_) // 2]:.3f}% giá ==")
        print(f"  cách đo phần trăm (|EMA89 đổi| > {a.pct:g}%/{a.lookback} nến): {_fmt(_share(sp))}")
        print(f"  cách đo ATR      (|EMA89 đổi| > {a.atr:g} ATR/{a.lookback} nến): {_fmt(_share(sa))}")
        print(f"  |EMA89 đổi trong {a.lookback} nến| / ATR: p10 {_q(s, .1):.2f} · p25 {_q(s, .25):.2f} · p50 {_q(s, .5):.2f} · "
              f"p75 {_q(s, .75):.2f} · p90 {_q(s, .9):.2f} · hiện tại {sl[-1]:.2f} "
              f"(trạng thái hiện tại: phần trăm {sp[-1]}, ATR {sa[-1]})")
    if len(loaded) >= 2:
        allp = [x for _p, _b, sp, _sa, _s, _a in loaded for x in sp]
        alla = [x for _p, _b, _sp, sa, _s, _a in loaded for x in sa]
        print(f"== GỘP {len(loaded)} tệp · {len(allp)} nến ==")
        print(f"  cách đo phần trăm: {_fmt(_share(allp))}")
        print(f"  cách đo ATR (K = {a.atr:g}): {_fmt(_share(alla))}")
        target = a.target_unclear if a.target_unclear is not None else _share(allp)["UNCLEAR"]
        k = k_for_target([b for _p, b, *_r in loaded], a.lookback, target)
        print(f"  K làm tỷ lệ UNCLEAR gộp bằng {target:.0f}%: {k:.2f} ATR/{a.lookback} nến")
    return 0


if __name__ == "__main__":
    sys.exit(main())
