"""tien.py - đổi kết quả R ra % vốn đúng theo cách tính khối lượng của skill (rủi ro 0,5% vốn/lệnh, crypto tối đa 10% vốn/lệnh).

    python -B -I tien.py ket-qua
Số chính tính theo mức lỗ cố định trên vốn ban đầu (đúng skill), kèm số lãi kép để so. FX: hồ sơ fx của skill không đặt trần, nên khối lượng danh nghĩa có thể gấp vài lần vốn.
"""
import csv
import os
import statistics
import sys

RISK, CAP, FEE_ROUND = 0.005, 0.10, 0.002      # 0,5% vốn; trần 10% vốn; phí crypto 0,1% x 2 chiều

sys.stdout.reconfigure(encoding="utf-8")
with open(os.path.join(sys.argv[1], "lenh_goc.csv"), encoding="utf-8") as fh:
    trades = sorted(csv.DictReader(fh), key=lambda t: t["exit_T"])
for kind, label in (("crypto", "Crypto (trần 10% vốn/lệnh)"), ("fx", "Forex (không trần)")):
    rows = [t for t in trades if t["kind"] == kind]
    cum = peak = dd = 0.0
    risks, notionals, capped = [], [], 0
    by_dir = {"1": 0.0, "-1": 0.0}
    equity, low, low_at, wiped = 1.0, 0.0, "-", None
    for t in rows:
        entry = float(t["entry"])
        loss_pct = abs(entry - float(t["stop"])) / entry + (FEE_ROUND if kind == "crypto" else 2 * (0.01 if t["symbol"].endswith("JPY") else 0.0001) / entry)   # FX: spread 2 pip
        notional = RISK / loss_pct
        if kind == "crypto" and notional > CAP:
            notional, capped = CAP, capped + 1
        risk = notional * loss_pct
        money = float(t["R"]) * risk
        equity *= 1 + money
        cum += money
        if cum < low:
            low, low_at = cum, t["exit_T"][:10]
        if wiped is None and cum <= -1.0:
            wiped = t["exit_T"][:10]
        by_dir[t["dir"]] += money
        peak = max(peak, cum)
        dd = max(dd, peak - cum)
        risks.append(risk)
        notionals.append(notional)
    print(f"{label}: {len(rows)} lệnh · lãi lỗ {cum:+.1%} vốn (mua {by_dir['1']:+.1%}, bán {by_dir['-1']:+.1%}) · sụt tối đa {dd:.1%} · "
          f"thấp nhất {low:+.1%} ({low_at}) · " + (f"hết sạch vốn từ {wiped} · " if wiped else "") +
          f"nếu rủi ro theo vốn hiện tại (lãi kép): {equity - 1:+.1%} · "
          f"rủi ro thật trung vị {statistics.median(risks):.2%}/lệnh · khối lượng trung vị {statistics.median(notionals):.0%} vốn, "
          f"lớn nhất {max(notionals):.0%}" + (f" · {capped} lệnh bị trần cắt" if capped else ""))
