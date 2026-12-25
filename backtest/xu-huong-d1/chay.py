"""Chạy phép thử theo LUAT.md, ghi ket-qua/."""
import collections, csv, os, random

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import mo_phong as m

OUT = os.path.join(m.nen.HERE, "ket-qua")
HOLD = "2022-01-01"
lines = []


def say(s=""):
    print(s)
    lines.append(s)


def mean(v):
    return sum(v) / len(v)


def ci(trades, key="R", n=5000):
    """Khoảng 95% của trung bình, lấy mẫu lại theo khối tháng vào lệnh."""
    blocks = collections.defaultdict(list)
    for t in trades:
        blocks[t["vao"][:7]].append(t[key])
    b = [(sum(v), len(v)) for v in blocks.values()]
    rng = random.Random(1)
    res = []
    for _ in range(n):
        pick = rng.choices(b, k=len(b))
        res.append(sum(x for x, _ in pick) / sum(c for _, c in pick))
    res.sort()
    return res[int(.025 * n)], res[int(.975 * n)]


def row(name, ts):
    if not ts:
        return say(f"{name:34} 0 lệnh")
    r = [t["R"] for t in ts]
    lo, hi = ci(ts)
    say(f"{name:34} {len(ts):5} lệnh | thắng {100 * mean([x > 0 for x in r]):3.0f}% | R/lệnh {mean(r):+.3f} "
        f"[{lo:+.3f}; {hi:+.3f}] | tổng {sum(r):+7.1f}R | không swap {mean([t['R_khong_swap'] for t in ts]):+.3f} "
        f"| trước phí {mean([t['R_truoc_phi'] for t in ts]):+.3f} | giữ TB {mean([t['ngay'] for t in ts]):3.0f} ngày")


def equity(ts, risk=0.005):
    eq, peak, dd, xs, ys = 1.0, 1.0, 0.0, [], []
    for t in sorted(ts, key=lambda t: t["ra"]):
        eq += risk * t["R"] * eq
        peak = max(peak, eq)
        dd = min(dd, eq / peak - 1)
        xs.append(t["ra"])
        ys.append((eq - 1) * 100)
    return eq - 1, dd, xs, ys


def random_means(prep, ts, runs=1000):
    """Vào ngẫu nhiên: cùng số lệnh theo (mã, chiều), ngày vào trong giai đoạn kiểm, cùng cách thoát và phí."""
    pools = {}
    need = collections.Counter((t["sym"], t["dir"]) for t in ts)
    for sym, d in need:
        kind, bars, a, _ = prep[sym]
        pools[sym, d] = [m.trade(sym, kind, bars, a, i, d)["R"]
                         for i in range(m.LOOKBACK, len(bars) - 1) if a[i] and bars[i + 1][0] >= HOLD]
    rng = random.Random(2)
    total = sum(need.values())
    return sorted(sum(sum(rng.choices(pools[k], k=c)) for k, c in need.items()) / total for _ in range(runs))


def main():
    os.makedirs(OUT, exist_ok=True)
    prep = m.prepare()
    port = m.portfolio(prep)
    sig = m.all_signals(prep)
    hold = [t for t in port if t["vao"] >= HOLD]

    say("== GIAI ĐOẠN KIỂM (vào lệnh từ 2022), danh mục trần 10 lệnh: số liệu quyết định ==")
    row("Tất cả", hold)
    lo, _ = ci(hold)
    rnd = random_means(prep, hold)
    real = mean([t["R"] for t in hold])
    p95 = rnd[int(.95 * len(rnd))]
    beat = 100 * mean([real > x for x in rnd])
    say(f"Vào ngẫu nhiên, 1000 lượt: trung bình {mean(rnd):+.3f}, phân vị 95 {p95:+.3f}; luật thật {real:+.3f} hơn {beat:.1f}% số lượt")
    c1, c2 = real > 0 and lo > 0, real > p95
    say(f"Tiêu chí 1 (R > 0, cận dưới > 0): {'ĐẠT' if c1 else 'KHÔNG ĐẠT'}")
    say(f"Tiêu chí 2 (hơn phân vị 95 ngẫu nhiên): {'ĐẠT' if c2 else 'KHÔNG ĐẠT'}")
    say(f"KẾT LUẬN: {'ĐẬU' if c1 and c2 else 'KHÔNG ĐẬU'}")
    tot, dd, _, _ = equity(hold)
    say(f"Vốn (0,5%/lệnh, tính trên lệnh đã đóng): {100 * tot:+.1f}% | sụt sâu nhất {100 * dd:.1f}% | "
        f"còn mở cuối kỳ: {sum(t['ly_do'] == 'con-mo' for t in hold)}")

    say("\n== Tách nhỏ, giai đoạn kiểm (chỉ để tham khảo) ==")
    for name, f in (("forex", lambda t: t["kind"] == "fx"), ("vàng", lambda t: t["kind"] == "gold"),
                    ("crypto", lambda t: t["kind"] == "crypto"), ("mua", lambda t: t["dir"] > 0), ("bán", lambda t: t["dir"] < 0)):
        row(name, [t for t in hold if f(t)])
    for y in sorted({t["vao"][:4] for t in hold}):
        row(y, [t for t in hold if t["vao"][:4] == y])
    best = sorted((t["R"] for t in hold), reverse=True)
    k = max(1, len(best) // 20)
    say(f"5% lệnh lãi nhất ({k} lệnh): {sum(best[:k]):+.1f}R; phần còn lại: {sum(best[k:]):+.1f}R")

    say("\n== Trước 2022 (tham khảo) ==")
    past = [t for t in port if t["vao"] < HOLD]
    row("Tất cả", past)
    for name in ("fx", "gold", "crypto"):
        row(name, [t for t in past if t["kind"] == name])

    say("\n== Mọi tín hiệu, không trần danh mục (tham khảo) ==")
    row("từ 2022", [t for t in sig if t["vao"] >= HOLD])
    row("trước 2022", [t for t in sig if t["vao"] < HOLD])

    with open(os.path.join(OUT, "tom_tat.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    with open(os.path.join(OUT, "lenh.csv"), "w", newline="") as f:
        cols = "sym kind dir vao ra gia_vao gia_ra ly_do ngay R R_khong_swap R_truoc_phi".split()
        w = csv.DictWriter(f, cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(port)

    fig, ax = plt.subplots(figsize=(11, 5))
    groups = collections.defaultdict(list)
    for t in port:
        groups[{"fx": "forex", "gold": "vàng", "crypto": "crypto"}[t["kind"]]].append(t)
    for name, ts in (("cả danh mục", port), *groups.items()):
        cum, xs, ys = 0, [], []
        for t in sorted(ts, key=lambda t: t["ra"]):
            cum += t["R"]
            xs.append(m.dt.date.fromisoformat(t["ra"]))
            ys.append(cum)
        ax.plot(xs, ys, label=name, lw=2 if name == "cả danh mục" else 1)
    ax.axvline(m.dt.date.fromisoformat(HOLD), color="grey", ls="--")
    ax.axhline(0, color="black", lw=.6)
    ax.set_title("Lãi lỗ cộng dồn (R, sau phí và swap). Bên phải đường đứt: giai đoạn kiểm")
    ax.legend()
    ax.grid(alpha=.3)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "lai-cong-don.png"), dpi=110)


if __name__ == "__main__":
    main()
