"""Tự kiểm: ca dựng tay, không nhìn trước, tính lại độc lập."""
import datetime as dt

import mo_phong as m
import nen

fails = 0


def check(name, ok):
    global fails
    fails += not ok
    print("OK  " if ok else "SAI ", name)


def mk(rows):
    d0 = dt.date(2020, 1, 1)
    return [((d0 + dt.timedelta(i)).isoformat(), *r) for i, r in enumerate(rows)]


# --- dừng kéo theo: ATR = 1, vào 100, dừng 97; đóng 110 -> dừng 107; nến sau thủng 107
base = [(100, 100.5, 99.5, 100)] * 2
b = mk(base + [(100, 110.2, 99.8, 110), (109, 109.5, 106, 108)])
t = m.trade("EURUSD", "fx", b, [1] * len(b), 1, 1)
check("dừng kéo theo thoát ở 107", t["ly_do"] == "dung" and t["gia_ra"] == 107 and abs(t["R_truoc_phi"] - 7 / 3) < 1e-9)
b = mk(base + [(100, 110.2, 99.8, 110), (105, 105.5, 104, 105)])
t = m.trade("EURUSD", "fx", b, [1] * len(b), 1, 1)
check("mở cửa dưới mức dừng thì thoát ở giá mở", t["ly_do"] == "dung-gap" and t["gia_ra"] == 105)
b = mk(base + [(100, 100.2, 96, 99)])
t = m.trade("EURUSD", "fx", b, [1] * len(b), 1, 1)
check("dừng ban đầu 97 = -1R trước phí", t["gia_ra"] == 97 and abs(t["R_truoc_phi"] + 1) < 1e-9)
b = mk(base + [(100, 100.2, 89.8, 90), (91, 94, 90.5, 93)])
t = m.trade("EURUSD", "fx", b, [1] * len(b), 1, -1)
check("lệnh bán gương: dừng kéo theo ở 93", t["gia_ra"] == 93)
check("JPY dùng pip 0.01", m.costs("USDJPY", "fx", 150, 150) == 0.02)
check("nến fx: close = open nến kế", nen.clean([("a", 100, 101, 99, 100), ("b", 102, 103, 101, 102)], "fx")[0] == [("a", 100, 102, 99, 102)])

# --- dữ liệu thật
prep = m.prepare()
full = m.portfolio(prep)

# không nhìn trước: cắt dữ liệu sau mốc, mọi lệnh đã đóng trước mốc và mọi điểm vào trước mốc giữ nguyên
for cut in ("2015-06-01", "2023-03-15"):
    cutp = m.prepare({s: [x for x in v[1] if x[0] < cut] for s, v in prep.items()})
    part = m.portfolio(cutp)
    key = lambda t: (t["sym"], t["dir"], t["vao"], t["gia_vao"])
    check(f"cắt ở {cut}: điểm vào y hệt", [key(t) for t in part] == [key(t) for t in full if t["vao"] < cut])
    closed = [(key(t), t["ra"], t["gia_ra"]) for t in part if t["ly_do"] != "con-mo"]
    want = {(key(t), t["ra"], t["gia_ra"]) for t in full}
    check(f"cắt ở {cut}: lệnh đã đóng y hệt ({len(closed)} lệnh)", all(c in want for c in closed))

# tính lại độc lập bằng công thức đỉnh chạy
bad = 0
for t in full:
    _, bars, a, _ = prep[t["sym"]]
    d, s = t["dir"], t["i"] + 1
    risk = 3 * a[t["i"]]
    levels, peak = [t["gia_vao"] - d * risk], None
    for k in range(s, t["j"]):
        peak = d * bars[k][4] if peak is None else max(peak, d * bars[k][4])
        levels.append(d * (peak - 3 * a[k]))
    stop = d * max(d * x for x in levels)
    o, h, l, c = bars[t["j"]][1:]
    if t["ly_do"] == "con-mo":
        exit_ = c
    else:
        exit_ = o if d * (o - stop) <= 0 else stop
        bad += not d * ((l if d > 0 else h) - stop) <= 0
    bad += abs(exit_ - t["gia_ra"]) > 1e-9 * max(1, abs(exit_))
check(f"tính lại độc lập {len(full)} lệnh khớp giá ra", bad == 0)

# trần danh mục và một lệnh mỗi mã
over = dup = 0
for t in full:
    live = [u for u in full if u is not t and u["vao"] <= t["vao"] and (u["ly_do"] == "con-mo" or u["ra"] >= t["vao"])]
    over += sum(1 for u in live if u["vao"] < t["vao"]) >= m.MAX_OPEN
    dup += any(u["sym"] == t["sym"] for u in live)
check("không vượt trần 10 lệnh", over == 0)
check("không có hai lệnh cùng mã chồng nhau", dup == 0)

print("ĐẠT TẤT CẢ" if not fails else f"{fails} PHÉP SAI")
raise SystemExit(bool(fails))
