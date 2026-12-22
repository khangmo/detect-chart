"""thong_ke.py - bước 3: bảng thống kê từ ket-qua/tong_hop.json.

    python -B -I thong_ke.py THU_MUC_KET_QUA
Khoảng tin cậy 95% lấy bằng bootstrap theo TUẦN (các lệnh cùng tuần được lấy lại cùng nhau, vì các mã hay đi cùng nhau).
"""
import json
import os
import random
import statistics
import sys
from datetime import datetime, timezone


def week_of(t):
    y, w, _ = datetime.fromtimestamp(t, timezone.utc).isocalendar()
    return y, w


def ci(trades, reps=4000, key="R"):
    weeks = {}
    for t in trades:
        weeks.setdefault(week_of(t["T"]), []).append(t[key])
    blocks = [(sum(v), len(v)) for v in weeks.values()]
    if len(blocks) < 8:
        return None
    rng, means = random.Random(7), []
    for _ in range(reps):
        tot = n = 0
        for _i in range(len(blocks)):
            s, c = blocks[rng.randrange(len(blocks))]
            tot, n = tot + s, n + c
        means.append(tot / n)
    means.sort()
    return means[int(0.025 * reps)], means[int(0.975 * reps)]


def max_drawdown(trades):
    peak = cum = worst = 0.0
    for t in sorted(trades, key=lambda x: x["exit_T"]):
        cum += t["R"]
        peak = max(peak, cum)
        worst = min(worst, cum - peak)
    return -worst


def row(trades):
    if not trades:
        return "0 lệnh"
    rs = sorted((t["R"] for t in trades), reverse=True)
    wins = [r for r in rs if r > 0]
    losses = [r for r in rs if r <= 0]
    top = max(1, round(len(rs) * 0.05))
    lo_hi = ci(trades)
    pf = sum(wins) / -sum(losses) if losses and sum(losses) < 0 else float("inf")
    return (f"n={len(rs):4d} thắng={len(wins) / len(rs):4.0%} TB={sum(rs) / len(rs):+.3f}R "
            f"[{lo_hi[0]:+.2f}; {lo_hi[1]:+.2f}] " if lo_hi else f"n={len(rs):4d} thắng={len(wins) / len(rs):4.0%} TB={sum(rs) / len(rs):+.3f}R [ít quá] ") + \
        (f"trung vị={statistics.median(rs):+.2f} tổng={sum(rs):+.1f} bỏ 5% lãi lớn nhất={sum(rs[top:]):+.1f} PF={pf:.2f} "
         f"sụt tối đa={max_drawdown(trades):.0f}R trước phí TB={sum(t['R_gross'] for t in trades) / len(rs):+.3f}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    out = sys.argv[1]
    with open(os.path.join(out, "tong_hop.json"), encoding="utf-8") as fh:
        data = json.load(fh)
    base = data["results"]["goc"]
    print("== Luật gốc, theo setup và thị trường ==")
    for setup in "AB":
        for kind in ("crypto", "fx", "fx15"):
            print(f"{setup} {kind:6s} {row([t for t in base if t['setup'] == setup and t['kind'] == kind])}")
    main_set = [t for t in base if t["kind"] != "fx15"]
    print(f"Gộp A+B crypto+fx  {row(main_set)}")
    print("== Theo chiều ==")
    for kind in ("crypto", "fx"):
        for d, name in ((1, "mua"), (-1, "bán")):
            print(f"{kind:6s} {name} {row([t for t in main_set if t['kind'] == kind and t['dir'] == d])}")
    print("== Theo nửa năm (ngày vào) ==")
    halves = sorted({(datetime.fromtimestamp(t['T'], timezone.utc).year, (datetime.fromtimestamp(t['T'], timezone.utc).month - 1) // 6 + 1)
                     for t in main_set})
    for y, h in halves:
        for kind in ("crypto", "fx"):
            sel = [t for t in main_set if t["kind"] == kind and (datetime.fromtimestamp(t['T'], timezone.utc).year,
                   (datetime.fromtimestamp(t['T'], timezone.utc).month - 1) // 6 + 1) == (y, h)]
            if sel:
                print(f"{y} H{h} {kind:6s} {row(sel)}")
    print("== Theo mã (luật gốc, A+B) ==")
    for kind in ("crypto", "fx"):
        for s in sorted({t["symbol"] for t in main_set if t["kind"] == kind}):
            sel = [t for t in main_set if t["kind"] == kind and t["symbol"] == s]
            print(f"{s:9s} n={len(sel):3d} tổng={sum(t['R'] for t in sel):+7.1f}R thắng={sum(t['R'] > 0 for t in sel) / len(sel):4.0%}")
    print("== Lý do thoát, loại mục tiêu, loại dừng lỗ, độ hồi ==")
    for field in ("reason", "basis", "stop_type", "depth", "setup"):
        groups = {}
        for t in main_set:
            groups.setdefault((t["kind"], str(t[field])), []).append(t)
        for k in sorted(groups):
            g = groups[k]
            if field != "setup":
                print(f"{field:9s} {k[0]:6s} {k[1]:14s} n={len(g):4d} TB={sum(x['R'] for x in g) / len(g):+.2f}R tổng={sum(x['R'] for x in g):+.1f}")
    print("== Tín hiệu bị bỏ (luật gốc) ==")
    for k, v in sorted(data["skips"]["goc"].items()):
        print(f"  {k}: {v}")
    print("== Biến thể (A+B, crypto và fx; không tính mẫu fx15) ==")
    for name, trades in data["results"].items():
        for kind in ("crypto", "fx"):
            print(f"{name:18s} {kind:6s} {row([t for t in trades if t['kind'] == kind])}")
    print("== Đối chứng: cùng cấu trúc lệnh, vào ngẫu nhiên (200 lượt) ==")
    for key, modes in sorted(data["baseline"].items()):
        g, kind = key.split("|")
        sel = [t for t in base if t["setup"] == g and t["kind"] == kind]
        actual = sum(t["R"] for t in sel) / len(sel)
        for mode, b in modes.items():
            print(f"{g} {kind:6s} {mode:9s}: tín hiệu {actual:+.3f}R · ngẫu nhiên TB {b['mean']:+.3f}R (90% trong [{b['p05']:+.2f}; "
                  f"{b['p95']:+.2f}]) · tỷ lệ lượt ngẫu nhiên >= tín hiệu: {b['share_ge_actual']:.0%}")


if __name__ == "__main__":
    main()
