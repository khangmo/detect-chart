"""Đối chiếu nến forex đã sửa với nến ngày dựng từ nến 1h (backtest/du-lieu/fxcal)."""
import collections, csv, datetime as dt, os
import nen

SYMS = "EURUSD GBPUSD USDCAD USDJPY EURJPY AUDUSD GBPJPY NZDUSD USDCHF".split()
med = lambda v: round(sorted(v)[len(v) // 2], 1)

for s in SYMS:
    pip = 0.01 if "JPY" in s else 1e-4
    ref = {}
    for r in csv.DictReader(open(os.path.join(nen.HERE, "..", "du-lieu", "fxcal", s, "d1.csv"))):
        d = (dt.datetime.fromtimestamp(int(r["time"]) / 1000, dt.timezone.utc) + dt.timedelta(hours=7)).date()
        if d.weekday() < 5:
            ref[d.isoformat()] = [float(r[k]) for k in ("open", "high", "low", "close")]
    bars, _ = nen.load(s, "fx")
    by = collections.defaultdict(list)
    for d, *v in bars:
        if d in ref:
            by[dt.date.fromisoformat(d).weekday()].append([abs(a - b) / pip for a, b in zip(v, ref[d])])
    wd = collections.Counter(dt.date.fromisoformat(b[0]).weekday() for b in bars)
    print(s, "sai số trung vị pip O/H/L/C T2..T6:",
          " | ".join("/".join(str(med([e[i] for e in by[w]])) for i in range(4)) for w in range(5)),
          "| số nến theo thứ:", sorted(wd.items()))
