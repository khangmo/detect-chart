#!/usr/bin/env python3
"""kiem_tra_may.py - chạy một lần sau khi mang bộ skill sang máy hoặc agent khác; hoặc đóng một bản sạch để mang đi.

    python kiem_tra_may.py                     # kiểm nhanh (dưới một phút)
    python kiem_tra_may.py --day-du            # thêm chạy mọi selftest của các script (vài phút)
    python kiem_tra_may.py --khong-mang        # bỏ phần thử mạng
    python kiem_tra_may.py --dong-goi THU_MUC  # chép bản sạch (không tệp riêng của máy, không kết quả quét) vào thư mục trống

Không cần thư viện ngoài. Mã thoát 0 khi không có mục LỖI; CẢNH BÁO nghĩa là vẫn dùng được nhưng thiếu một phần.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PLAYBOOK = os.path.dirname(HERE)
ROOT = os.path.dirname(PLAYBOOK)                         # thư mục chứa các thư mục chart-*
SKILLS = ("chart-divergence-accumulation", "chart-dow-structure", "chart-fib-extension", "chart-fib-retracement", "chart-fx-grid",
          "chart-fx-scan", "chart-playbook", "chart-risk-plan", "chart-setup-breakout-retest", "chart-setup-ema-value-zone",
          "chart-setup-tps", "chart-tps-scan", "chart-trend-filter", "chart-trendline")
SELFTESTS = ("chart_calc", "tps", "scan_tps", "scan_fx", "trendline", "quet_ky_thuat", "grid_fx", "fetch_fx", "fetch_gold", "fetch_klines",
             "analyze_gold", "calibrate_flat", "render_chart")
HOSTS = (("Yahoo Finance (nến forex)", "https://query1.finance.yahoo.com/v8/finance/chart/EURUSD=X?range=1d&interval=1h"),
         ("Binance (nến crypto)", "https://api.binance.com/api/v3/ping"),
         ("Binance Futures (giá vàng)", "https://fapi.binance.com/fapi/v1/ping"))
EXTRA = ("AGENTS.md", "README.md", "check_bundle.py", "Prompt for User.txt", "vi-du-hinh")   # tệp ngoài chart-*, có thì mang theo
counts = {"ĐẠT": 0, "CẢNH BÁO": 0, "LỖI": 0}


def say(level: str, text: str) -> None:
    counts[level] += 1
    print(f"[{level}] {text}")


def run(script: str, *args: str, timeout: int = 900) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-B", "-I", os.path.join(HERE, script), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout)


def check_python() -> None:
    v = "%d.%d.%d" % sys.version_info[:3]
    if sys.version_info < (3, 8):
        say("LỖI", f"Python {v} quá cũ: cần 3.10 trở lên")
    elif sys.version_info < (3, 10):
        say("CẢNH BÁO", f"Python {v}: bộ skill mới được thử với 3.10 và 3.12")
    else:
        say("ĐẠT", f"Python {v} ({sys.executable})")


def check_folders() -> None:
    missing = [s for s in SKILLS if not os.path.isfile(os.path.join(ROOT, s, "SKILL.md"))]
    if missing:
        say("LỖI", f"thiếu {len(missing)} thư mục skill cạnh chart-playbook ({ROOT}): {', '.join(missing)}. Chép đủ cả bộ: "
                   "các skill nhắc tên nhau và cùng gọi script trong chart-playbook/scripts")
    else:
        say("ĐẠT", f"đủ {len(SKILLS)} skill trong {ROOT}")
    lost = [n for n in SELFTESTS if not os.path.isfile(os.path.join(HERE, n + ".py"))]
    if lost:
        say("LỖI", "thiếu script: " + ", ".join(n + ".py" for n in lost))


def check_drawing() -> None:
    sys.path.insert(0, HERE)
    try:
        import render_chart as rc
    except Exception as exc:                              # noqa: BLE001 - báo nguyên nhân thay vì sập
        say("LỖI", f"không nạp được render_chart.py: {type(exc).__name__}: {exc}")
        return
    if rc.HAVE_MPL:
        say("ĐẠT", "có matplotlib: vẽ được hình")
    elif rc.drawing_python():
        say("ĐẠT", f"Python này thiếu matplotlib, sẽ tự vẽ bằng {rc.drawing_python()}")
    else:
        say("CẢNH BÁO", "không có matplotlib: vẫn phân tích được nhưng không vẽ hình. Cài: python -m pip install -r "
                        f"\"{os.path.join(PLAYBOOK, 'requirements.txt')}\" (nên dùng môi trường ảo)")
    note = os.path.join(PLAYBOOK, rc.PYTHON_NOTE)
    if os.path.isfile(note):
        with open(note, encoding="utf-8-sig", errors="replace") as fh:
            target = fh.readline().strip()
        if target and not os.path.isfile(target):
            say("CẢNH BÁO", f"{note} trỏ tới đường dẫn không có trên máy này ({target}): xóa tệp đó hoặc sửa lại")


def check_analyze() -> None:
    files = os.path.join(PLAYBOOK, "evals", "usdjpy-fx-profile-real-data", "files")
    names = [os.path.join(files, f"usdjpy_{f}_2026-12-17.csv") for f in ("h1", "m15", "h4")]
    if not all(os.path.isfile(p) for p in names):
        say("CẢNH BÁO", "không có nến mẫu trong chart-playbook/evals nên bỏ qua bước chạy thử phân tích")
        return
    r = run("chart_calc.py", "analyze", "--primary", names[0], "--entry-frame", names[1], "--context", names[2], "--symbol", "USDJPY",
            "--market", "margin", "--tz", "7", "--json", timeout=120)
    try:
        ok = r.returncode == 0 and "bias" in json.loads(r.stdout)
    except ValueError:
        ok = False
    if ok:
        say("ĐẠT", "phân tích thử nến mẫu USDJPY chạy trọn")
    else:
        say("LỖI", f"phân tích thử không chạy (mã {r.returncode}): {(r.stderr or r.stdout).strip()[-300:]}")


def check_network() -> None:
    for name, url in HOSTS:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "chart-skill-check"}), timeout=15) as resp:
                resp.read(64)
            say("ĐẠT", f"tới được {name}")
        except Exception as exc:                          # noqa: BLE001 - mạng hỏng theo nhiều kiểu
            say("CẢNH BÁO", f"không tới được {name} ({type(exc).__name__}): đưa nến CSV cho script và thêm --no-fetch khi quét")


def check_selftests() -> None:
    for name in SELFTESTS:
        if not os.path.isfile(os.path.join(HERE, name + ".py")):
            continue
        try:
            r = run(name + ".py", "selftest")
        except subprocess.TimeoutExpired:
            say("LỖI", f"{name} selftest chạy quá 15 phút")
            continue
        tail = next((x for x in reversed((r.stdout + r.stderr).splitlines()) if x.strip()), "")
        if r.returncode == 0:
            say("ĐẠT", f"{name} selftest")
        elif r.returncode == 3 and name in ("render_chart", "grid_fx", "trendline"):
            say("CẢNH BÁO", f"{name} selftest bỏ qua vì thiếu matplotlib")
        else:
            say("LỖI", f"{name} selftest mã {r.returncode}: {tail[:200]}")


def pack(dest: str) -> int:
    dest = os.path.abspath(dest)
    if dest == ROOT or dest.startswith(ROOT + os.sep):
        print("Lỗi: thư mục đích không được nằm trong bộ skill")
        return 1
    if os.path.exists(dest) and (not os.path.isdir(dest) or os.listdir(dest)):
        print(f"Lỗi: {dest} đã có nội dung; chọn thư mục trống để không ghi đè")
        return 1
    skip = shutil.ignore_patterns("__pycache__", "*.pyc", "python-ve-hinh.txt", "quet-*", "bieu-do-fx", "nhận định", ".venv")
    os.makedirs(dest, exist_ok=True)
    for name in [s for s in SKILLS if os.path.isdir(os.path.join(ROOT, s))] + list(EXTRA):
        src = os.path.join(ROOT, name)
        if os.path.isdir(src):
            shutil.copytree(src, os.path.join(dest, name), ignore=skip)
        elif os.path.isfile(src):
            shutil.copyfile(src, os.path.join(dest, name))
    total = sum(len(f) for _, _, f in os.walk(dest))
    print(f"Đã đóng gói {total} tệp vào {dest}")
    print(f"Trên máy mới chạy: python \"{os.path.join('chart-playbook', 'scripts', 'kiem_tra_may.py')}\" (từ thư mục vừa chép)")
    return 0


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):                # Windows: đầu ra mặc định cp1252 không in được tiếng Việt
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="Kiểm bộ skill chart-* trên máy này, hoặc đóng gói để mang đi.")
    ap.add_argument("--day-du", action="store_true", help="chạy thêm mọi selftest (vài phút)")
    ap.add_argument("--khong-mang", action="store_true", help="bỏ phần thử mạng")
    ap.add_argument("--dong-goi", metavar="THU_MUC", help="chép bản sạch vào thư mục trống rồi thoát")
    a = ap.parse_args(argv)
    if a.dong_goi:
        return pack(a.dong_goi)
    check_python()
    check_folders()
    check_drawing()
    check_analyze()
    if not a.khong_mang:
        check_network()
    if a.day_du:
        check_selftests()
    print(f"\nKết quả: {counts['ĐẠT']} đạt, {counts['CẢNH BÁO']} cảnh báo, {counts['LỖI']} lỗi. "
          + ("Dùng được." if not counts["LỖI"] else "Sửa các mục LỖI rồi chạy lại."))
    return 1 if counts["LỖI"] else 0


if __name__ == "__main__":
    sys.exit(main())
