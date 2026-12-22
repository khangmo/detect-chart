"""chay_tat_ca.py - chạy lại toàn bộ backtest từ nến đã lưu (khoảng 3 phút).

    python -B -I chay_tat_ca.py [THU_MUC_DU_LIEU] [THU_MUC_KET_QUA]
Mặc định: du-lieu/ và ket-qua/ cạnh tệp này. Tín hiệu trung gian ghi vào THU_MUC_KET_QUA/tin-hieu/.
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
CRYPTO = ("BTCUSDT", "ETHUSDT", "BNBUSDT", "LINKUSDT", "SOLUSDT", "XRPUSDT")
FX = ("AUDUSD", "EURJPY", "EURUSD", "GBPJPY", "GBPUSD", "NZDUSD", "USDCAD", "USDCHF", "USDJPY")
START = {"crypto": "2025-10-01", "fx": "2025-04-01", "fx15": "2026-10-24"}


def script(name, *args, stdout=None):
    return subprocess.run([sys.executable, "-B", "-I", os.path.join(HERE, name), *args], stdout=stdout).returncode


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    data = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(HERE, "du-lieu")
    out = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else os.path.join(HERE, "ket-qua")
    signals = os.path.join(out, "tin-hieu")
    os.makedirs(signals, exist_ok=True)
    jobs = [("cryptocal", s, "crypto") for s in CRYPTO] + [("fxcal", s, k) for k in ("fx", "fx15") for s in FX]

    def extract(job):
        folder, symbol, kind = job
        return script("tin_hieu.py", os.path.join(data, folder), symbol, os.path.join(signals, f"{symbol}_{kind}.json"),
                      "--kind", kind, "--start", START[kind])

    with ThreadPoolExecutor(max_workers=max(1, (os.cpu_count() or 2) - 1)) as pool:
        if any(list(pool.map(extract, jobs))):
            sys.exit("Trích tín hiệu bị lỗi, dừng.")
    if script("mo_phong.py", data, signals, out):
        sys.exit("Mô phỏng bị lỗi, dừng.")
    for name, target in (("thong_ke.py", "thong_ke.txt"), ("tien.py", "tien.txt")):
        with open(os.path.join(out, target), "w", encoding="utf-8") as fh:
            if script(name, out, stdout=fh):
                sys.exit(name + " bị lỗi, dừng.")
    chart = os.path.join(HERE if len(sys.argv) <= 2 else out, "lai-cong-don.png")
    if script("ve_bieu_do.py", out, os.path.join(data, "cryptocal", "BTCUSDT", "d1.csv"), chart):
        sys.exit("Vẽ hình bị lỗi.")
    print("Xong. Kết quả ở", out)


if __name__ == "__main__":
    main()
