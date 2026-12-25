"""Soát chất lượng nến: thiếu, high/low vô lý, cú nhảy lạ, nến phẳng, khoảng trống ngày."""
import csv, datetime as dt, glob, os

HERE = os.path.dirname(os.path.abspath(__file__))
print("ma       nen  thieu  hl_sai  cuc_tri>10%  nhay>8%  phang  trong>7ngay  |open-close truoc| TB (% bien do)")
for p in sorted(glob.glob(os.path.join(HERE, "du-lieu", "*.csv"))):
    sym = os.path.basename(p)[:-4]
    rows = list(csv.DictReader(open(p)))
    miss = bad = ext = jump = flat = gap = 0
    prev = None
    dev, rng = [], []
    for r in rows:
        try:
            o, h, l, c = (float(r[k]) for k in ("open", "high", "low", "close"))
        except ValueError:
            miss += 1
            continue
        d = dt.date.fromisoformat(r["date"])
        bad += h < max(o, c) or l > min(o, c)
        ext += h > c * 1.1 or l < c * 0.9
        flat += h == l
        if prev:
            jump += abs(c / prev[1] - 1) > 0.08
            gap += (d - prev[0]).days > 7
            dev.append(abs(o - prev[1]))
            rng.append(h - l)
        prev = (d, c)
    print(f"{sym:8} {len(rows):5} {miss:5} {bad:6} {ext:8} {jump:10} {flat:6} {gap:8} {100 * sum(dev) / sum(rng):14.0f}")
