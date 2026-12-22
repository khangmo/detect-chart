"""kiem_tra_backtest.py - tự kiểm bộ backtest trước khi tin kết quả.

    python -B -I kiem_tra_backtest.py THU_MUC_DU_LIEU

1. Mô phỏng lệnh trên nến dựng tay (dừng lỗ, TP1 rồi hòa vốn, TP1 rồi TP2, cùng nến, nhảy giá, hết hạn, chiều bán).
2. Chống nhìn trước: cắt bỏ tương lai của dữ liệu rồi chạy lại; mọi quyết định trước điểm cắt phải y hệt từng số.
3. Lệnh nào cũng vào sau khi nến tín hiệu đóng.
"""
import json
import os
import sys
import tempfile
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mo_phong as m  # noqa: E402
import tin_hieu as t  # noqa: E402

FAIL = []


def check(name, ok):
    print(("OK   " if ok else "FAIL ") + name)
    if not ok:
        FAIL.append(name)


def bars(rows):
    return tuple([list(x) for x in zip(*rows)])      # (open, high, low, close)


def sim_tests():
    s = lambda rows, d=1, stop=90.0, tp1=110.0, tp2=130.0, mx=100, half=True: m.simulate(bars(rows), 0, d, 100.0, stop, tp1, tp2, mx, half)
    check("dính dừng lỗ: -10", s([(100, 101, 99, 100), (100, 101, 89, 90)]) == (-10.0, 1, "dung_lo"))
    check("TP1 rồi về hòa vốn: 0.5 x 10", s([(100, 112, 99, 111), (111, 112, 99, 100)]) == (5.0, 1, "hoa_von"))
    check("TP1 rồi TP2: 0.5 x 10 + 0.5 x 30", s([(100, 112, 99, 111), (111, 131, 108, 130)]) == (20.0, 1, "tp2"))
    check("cùng nến chạm cả dừng lỗ và TP1: tính dừng lỗ", s([(100, 115, 85, 100)]) == (-10.0, 0, "dung_lo"))
    check("mở cửa nhảy qua dừng lỗ: ra ở giá mở cửa", s([(100, 101, 99, 100), (80, 82, 79, 81)]) == (-20.0, 1, "dung_lo"))
    check("nhảy qua TP1: chốt 50% ở giá mở 115, phần còn lại tính theo giá đóng cuối 112",
          s([(100, 101, 99, 100), (115, 116, 108, 112)], tp2=None) == (13.5, 1, "con_mo"))
    check("chạm TP1 rồi đóng cửa lại dưới điểm vào trong cùng nến: phần còn lại hòa vốn", s([(100, 111, 95, 98)]) == (5.0, 0, "hoa_von"))
    check("chốt hết ở TP1", s([(100, 111, 99, 110)], half=False) == (10.0, 0, "tp1"))
    check("hết hạn: đóng ở giá đóng cửa", s([(100, 101, 99, 100), (100, 102, 99, 101), (101, 103, 100, 102)], mx=2) == (1.0, 1, "het_han"))
    check("chiều bán đối xứng: dừng lỗ 110", s([(100, 101, 99, 100), (100, 111, 99, 108)], d=-1, stop=110.0, tp1=90.0, tp2=70.0)
          == (-10.0, 1, "dung_lo"))
    check("chiều bán: TP1 rồi TP2", s([(100, 101, 89, 90), (90, 91, 69, 71)], d=-1, stop=110.0, tp1=90.0, tp2=70.0) == (20.0, 1, "tp2"))


def cut_csv(src, dst, until, step):
    with open(src, encoding="utf-8") as fh:
        head, *rows = fh.read().splitlines()
    keep = [r for r in rows if int(r.split(",")[0]) / 1000 + step <= until]
    with open(dst, "w", encoding="utf-8", newline="") as fh:
        fh.write("\n".join([head] + keep) + "\n")


def lookahead_test(data_root, tmp):
    for kind, folder, symbol, start, until in (("crypto", "cryptocal", "ETHUSDT", "2026-09-01", "2026-10-15"),
                                               ("fx", "fxcal", "EURUSD", "2026-09-01", "2026-10-15")):
        t0 = datetime.strptime(start, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        cutoff = datetime.strptime(until, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()
        src = os.path.join(data_root, folder)
        dst = os.path.join(tmp, kind)
        os.makedirs(os.path.join(dst, symbol), exist_ok=True)
        for name, step in (("d1", 86400), ("h4", 14400), ("h1", 3600)):
            cut_csv(os.path.join(src, symbol, name + ".csv"), os.path.join(dst, symbol, name + ".csv"), cutoff, step)
        full = t.run(src, symbol, kind, t0)
        part = t.run(dst, symbol, kind, t0)
        lim = part["bars"][-1][1]
        fb = [r for r in full["bars"] if r[1] <= lim]
        fs = [x for x in full["signals"] if x["T"] <= lim]
        dumps = lambda v: json.dumps(v, sort_keys=True, default=str)  # noqa: E731
        check(f"{kind} {symbol}: cắt bỏ tương lai sau {until}, {len(part['bars'])} quyết định và {len(part['signals'])} tín hiệu y hệt",
              len(part["bars"]) > 500 and dumps(fb) == dumps(part["bars"]) and dumps(fs) == dumps(part["signals"]))
        px, times = m.load_px(src, symbol, kind)
        trades, _ = m.run_symbol(full, px, times, "goc")
        check(f"{kind} {symbol}: {len(trades)} lệnh đều vào ở nến mở sau khi nến tín hiệu đóng",
              all(times[tr["k"] + 1] >= tr["T"] and tr["entry"] == px[0][tr["k"] + 1] for tr in trades))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sim_tests()
    with tempfile.TemporaryDirectory() as tmp:          # thư mục tạm do chính tệp này tạo và dọn
        lookahead_test(sys.argv[1], tmp)
    print("Kết quả:", "ĐẠT" if not FAIL else f"{len(FAIL)} LỖI")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
