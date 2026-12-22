"""ve_bieu_do.py - hình lãi lỗ cộng dồn của luật gốc, kèm giá BTC cùng giai đoạn để thấy bối cảnh thị trường.

    python -B -I ve_bieu_do.py ket-qua BTCUSDT_d1.csv hinh.png
Màu: ba ô đầu của bảng màu mặc định (xanh dương, cam, xanh ngọc), mỗi đường có nhãn chữ ở cuối.
"""
import csv
import os
import sys
from datetime import datetime, timezone

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

INK, MUTED, GRID = "#191919", "#666666", "#ececec"
SERIES = (("Crypto, lệnh bán", "#257de0", "crypto", -1), ("Crypto, lệnh mua", "#f47230", "crypto", 1),
          ("Forex, cả mua và bán", "#00b894", "fx", 0))


def day(s):
    return datetime.strptime(s[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)


def main():
    res, btc, out = sys.argv[1], sys.argv[2], sys.argv[3]
    with open(os.path.join(res, "lenh_goc.csv"), encoding="utf-8") as fh:
        trades = list(csv.DictReader(fh))
    start = day(min(t["T"] for t in trades))
    end = day(max(t["exit_T"] for t in trades))
    fig, (ax, axp) = plt.subplots(2, 1, figsize=(11, 6.6), dpi=150, sharex=True, gridspec_kw={"height_ratios": [3.2, 1]})
    fig.patch.set_facecolor("white")
    ends = []
    for name, color, kind, direction in SERIES:
        rows = sorted((t for t in trades if t["kind"] == kind and (direction == 0 or int(t["dir"]) == direction)),
                      key=lambda t: t["exit_T"])
        xs, ys, total = [start], [0.0], 0.0
        for t in rows:
            total += float(t["R"])
            xs.append(day(t["exit_T"]))
            ys.append(total)
        xs.append(end)
        ys.append(total)
        ax.plot(xs, ys, color=color, lw=2, drawstyle="steps-post", solid_joinstyle="round", label=name)
        ends.append((total, name, color, len(rows)))
    for total, name, color, n in ends:
        ax.plot([end], [total], "o", ms=6, color=color, mec="white", mew=1.5, zorder=5)
        ax.annotate(f"{name}\n{total:+.0f}R · {n} lệnh", (end, total), xytext=(10, 0), textcoords="offset points", va="center",
                    fontsize=9, color=INK, annotation_clip=False)
    ax.axhline(0, color="#9a9a9a", lw=1)
    ax.set_ylabel("R cộng dồn (1R = mức lỗ một lệnh)", color=MUTED, fontsize=9)
    ax.legend(loc="upper left", frameon=False, fontsize=9, labelcolor=INK)
    with open(btc, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    px = [(datetime.fromtimestamp(int(r["time"]) / 1000, timezone.utc), float(r["close"])) for r in rows]
    px = [(t, v) for t, v in px if start <= t <= end]
    axp.plot([t for t, _ in px], [v for _, v in px], color=MUTED, lw=1.5)
    axp.set_ylabel("Giá BTC (USDT)", color=MUTED, fontsize=9)
    c0 = day(min(t["T"] for t in trades if t["kind"] == "crypto"))       # crypto bắt đầu muộn hơn Forex: đo giá từ mốc đó
    base = next(v for t, v in px if t >= c0)
    for a in (ax, axp):
        a.axvline(c0, color="#b0b0b0", lw=1, ls=(0, (3, 3)), zorder=0)
    axp.annotate(f"bắt đầu thử crypto {c0:%m/%Y}", (c0, min(v for _, v in px)), xytext=(5, 0), textcoords="offset points",
                 va="bottom", fontsize=8.5, color=MUTED)
    axp.annotate(f"{px[-1][1] / base - 1:+.0%} từ {c0:%m/%Y}", (px[-1][0], px[-1][1]), xytext=(10, 0), textcoords="offset points",
                 va="center", fontsize=9, color=INK, annotation_clip=False)
    axp.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _p: f"{v / 1000:.0f}K"))
    for a in (ax, axp):
        a.grid(axis="y", color=GRID, lw=0.8)
        a.set_axisbelow(True)
        a.tick_params(colors=MUTED, labelsize=9, length=0)
        for side in ("top", "right", "left"):
            a.spines[side].set_visible(False)
        a.spines["bottom"].set_color("#cfcfcf")
    axp.xaxis.set_major_locator(mdates.MonthLocator(bymonth=(1, 3, 5, 7, 9, 11)))
    axp.xaxis.set_major_formatter(mdates.DateFormatter("%m/%Y"))
    fig.suptitle("Luật gốc sau phí: Forex lỗ; crypto chỉ lãi nhờ lệnh bán trong lúc giá rơi", x=0.07, ha="left", fontsize=13,
                 color=INK, fontweight="bold")
    fig.text(0.07, 0.915, "Lãi lỗ cộng dồn theo ngày đóng lệnh. Crypto: 6 mã, từ 10/2025. Forex: 9 cặp, từ 04/2025. "
                          "Chưa tính trượt giá, funding, swap.", fontsize=9, color=MUTED)
    fig.subplots_adjust(left=0.07, right=0.83, top=0.88, bottom=0.07, hspace=0.08)
    fig.savefig(out, dpi=150)
    print(out)


if __name__ == "__main__":
    main()
