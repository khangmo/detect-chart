"""Đọc và làm sạch nến D1 theo LUAT.md."""
import csv, os

HERE = os.path.dirname(os.path.abspath(__file__))


def clean(rows, kind):
    """rows: [(date, o, h, l, c)] đủ giá. kind: fx | gold | crypto. Trả (nến, số nến bị sửa high/low)."""
    if kind == "fx":  # close thật của ngày d = open của nến kế tiếp
        rows = [(d, o, h, l, n[1]) for (d, o, h, l, _), n in zip(rows, rows[1:])]
    out, fixed = [], 0
    for d, o, h, l, c in rows:
        H, L = max(h, o, c), min(l, o, c)
        if kind != "crypto":
            if H > c * 1.1:
                H = max(o, c)
            if L < c * 0.9:
                L = min(o, c)
        # với fx, nới cho bao được close mới là việc thường, không tính là sửa
        fixed += (H, L) != (h, l) and kind != "fx"
        out.append((d, o, H, L, c))
    return out, fixed


def load(sym, kind, folder=os.path.join(HERE, "du-lieu")):
    rows = []
    with open(os.path.join(folder, sym + ".csv")) as f:
        for r in csv.DictReader(f):
            if all(r[k] for k in ("open", "high", "low", "close")):
                rows.append((r["date"], *(float(r[k]) for k in ("open", "high", "low", "close"))))
    return clean(rows, kind)
