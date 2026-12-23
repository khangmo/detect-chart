#!/usr/bin/env python3
"""analyze_gold.py - MỘT LỆNH tải và phân tích XAUUSD (vàng giao ngay), kèm lot và hình.

Chạy đúng quy trình của bộ skill cho một mã, KHÔNG thêm quy tắc vào lệnh nào:
1. fetch_gold.py: tải giá, ghi CSV vào --out-dir: giá sàn Capital.com nếu đã có thông tin đăng nhập, không thì giá chỉ số Binance;
2. chart_calc.analyze: hồ sơ gold (bộ khung 1d + 4h, vào ở 1h) hoặc --frame-set fx (4h + 1h, vào ở 15m), phí vàng;
3. xếp nhóm và kế hoạch bằng đúng hàm của scan_fx.py (CÓ KẾ HOẠCH, SẮP KÍCH HOẠT, THEO DÕI, KHÔNG VÀO ĐƯỢC, ĐỨNG NGOÀI);
4. lot: 1 lot = 100 oz, tối thiểu 0.01; báo khi mức lỗ không đủ cho lot tối thiểu;
5. --render: hình kế hoạch (nếu có kế hoạch) và ba hình khung bằng render_chart.py (cần matplotlib), vào nhận định/XAUUSD/.

    python analyze_gold.py --out-dir du_lieu_xau --equity 10000 --risk 50 --render
    python analyze_gold.py --out-dir snap --until 2026-12-23T02:00:00Z --risk 50     # đọc đúng thời điểm quá khứ
    python analyze_gold.py --out-dir du_lieu_xau --no-fetch --risk 50                 # dùng CSV có sẵn (ví dụ xuất từ sàn)
    python analyze_gold.py selftest                                                  # không cần mạng

Đầu ra trong --out-dir: m15/h1/h4/d1.csv, a.json (kết quả analyze), bao-cao.txt (báo cáo đầy đủ), ke-hoach.json (khi có kế hoạch).
Khi dùng chỉ số Binance, đó không phải giá sàn: đối chiếu với biểu đồ của bạn. Với Capital.com, phí lấy bằng spread đo được trừ khi
truyền --fee hay --spread-pips. Không đặt lệnh, không phải lời khuyên đầu tư.
Mã thoát: 0 xong · 1 lỗi dữ liệu hoặc selftest lỗi · 2 đối số sai.
"""
from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:                      # chạy bằng python -I thì thư mục của script không tự vào sys.path
    sys.path.insert(0, HERE)
import chart_calc as c  # noqa: E402
import fetch_gold  # noqa: E402
import scan_fx as s  # noqa: E402

SYMBOL = "XAUUSD"
EXAMPLE_RISK_PCT = 0.005                      # chỉ có vốn mà chưa có mức lỗ: ví dụ 0.5% vốn (chart-risk-plan, tài liệu tr.57-59)
FRAME_SETS = {"gold": ("h1", "h4", "d1"), "fx": ("m15", "h1", "h4")}
FIXTURES = os.path.join(HERE, "..", "evals", "xauusd-gold-profile-real-data", "files")


def parse_args(argv):
    ap = argparse.ArgumentParser(prog="analyze_gold.py", description="Tải và phân tích XAUUSD bằng một lệnh, kèm lot và hình.")
    ap.add_argument("--out-dir", required=True, help="thư mục ghi CSV và kết quả")
    ap.add_argument("--equity", type=float, help="vốn (USD)")
    ap.add_argument("--risk", type=float, help="mức lỗ chấp nhận mỗi lệnh (USD); chỉ có --equity thì lấy 0.5%% vốn làm ví dụ")
    ap.add_argument("--market", choices=("margin", "spot"), default="margin", help="margin (mặc định, bán khống được) hoặc spot")
    ap.add_argument("--tz", type=float, default=7.0, help="múi giờ hiển thị so với UTC (mặc định 7)")
    ap.add_argument("--frame-set", choices=("gold", "fx"), default="gold", help="gold: 1d + 4h, vào 1h (mặc định); fx: 4h + 1h, vào 15m")
    ap.add_argument("--entry-on-primary", action="store_true", help="vào lệnh ngay trên khung chính (kiểu swing)")
    ap.add_argument("--render", action="store_true", help="vẽ hình kế hoạch và ba hình khung (cần matplotlib)")
    ap.add_argument("--plan-only", action="store_true", help="chỉ vẽ hình kế hoạch")
    ap.add_argument("--keep", type=int, help="chuyển cho render_chart.py: số bộ hình mới nhất giữ lại")
    ap.add_argument("--no-fetch", action="store_true", help="dùng CSV đã có trong --out-dir (m15/h1/h4/d1.csv)")
    ap.add_argument("--source", choices=("auto", "binance", "capital"), default="auto",
                    help="nguồn tải: auto (mặc định) là Capital.com nếu đã có thông tin đăng nhập, không thì chỉ số Binance")
    ap.add_argument("--until", help="chỉ dùng nến đã đóng đến thời điểm này (ISO, không ghi múi giờ thì là UTC)")
    ap.add_argument("--fee", type=float, help="phí mỗi chiều, %% giá trị lệnh (mặc định 0.005)")
    ap.add_argument("--spread-pips", type=float, help="spread và hoa hồng khứ hồi, pip vàng = 0.10 USD/oz (mặc định 0)")
    a = ap.parse_args(argv)
    if (a.equity is not None and a.equity <= 0) or (a.risk is not None and a.risk <= 0):
        ap.error("--equity và --risk phải dương")
    if (a.fee is not None and a.fee < 0) or (a.spread_pips is not None and a.spread_pips < 0):
        ap.error("--fee và --spread-pips không được âm")
    if a.until and a.no_fetch:
        ap.error("--until chỉ dùng khi tải (bỏ --no-fetch), vì CSV có sẵn không được cắt lại")
    return a


def _now(until):
    if not until:
        return datetime.now(timezone.utc)
    d = datetime.fromisoformat(until.replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def run(a, log=print) -> dict:
    """Tải (nếu cần), phân tích, xếp nhóm, tính lot, ghi tệp và vẽ hình. Trả về dict kết quả; lỗi dữ liệu thì ValueError/OSError."""
    risk, example = a.risk, False
    if risk is None and a.equity is not None:
        risk, example = a.equity * EXAMPLE_RISK_PCT, True
    frames_dl = FRAME_SETS[a.frame_set]
    if not a.no_fetch:
        argv = (["--out-dir", a.out_dir, "--frames", ",".join(frames_dl), "--source", a.source]
                + (["--until", a.until] if a.until else []))
        if fetch_gold.main(argv) != 0:
            raise ValueError("không tải được nến vàng (xem thông báo của fetch_gold.py ở trên)")
    asset_class = a.frame_set                              # hồ sơ gold hoặc fx; phí vẫn là phí vàng
    paths = c.resolve_frame_files(a.out_dir, SYMBOL, asset_class, {}, a.entry_on_primary)
    frames = tuple(c.closed_only(c.load_ohlcv(p)) if p else None for p in (paths["primary"], paths["entry"], paths["context"]))
    ov = {}
    if a.fee is not None:
        ov["fee_pct_side"] = a.fee
    if a.spread_pips is not None:
        ov["spread_pips"] = a.spread_pips
    spread = None
    if not ov:                                             # nến Capital.com có spread thật: dùng nó thay cho phí giả định
        spread = fetch_gold.measured_spread(paths["entry"] or paths["primary"])
        if spread is not None:
            ov = {"fee_pct_side": 0.0, "spread_pips": round(spread / c.GOLD_PIP, 2)}
    res = c.analyze(*frames, SYMBOL, a.market, a.tz, {"entry": None, "stop": None, "equity": a.equity, "risk": risk},
                    asset_class=asset_class, overrides=ov)
    if spread is not None:
        c.mark_measured_cost(res, "Capital.com")
    a_json = os.path.join(a.out_dir, "a.json")
    with open(a_json, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1, default=str)
    report = c.format_report(res)
    with open(os.path.join(a.out_dir, "bao-cao.txt"), "w", encoding="utf-8") as fh:
        fh.write(report + "\n")

    def plan_fn(entry, stop):
        plan = {"entry": entry, "stop": stop, "equity": None, "risk": None}
        return c.analyze(*frames, SYMBOL, a.market, a.tz, plan, asset_class=asset_class, overrides=ov).get("plan_check")

    row = s.classify(SYMBOL, res, lambda: s.a_trigger_check(a.out_dir, a_json), _now(a.until), plan_fn,
                     lambda hypo=False: s.a_ref_check(a.out_dir, a_json, hypo))
    row["name"] = SYMBOL
    if row.get("chart_plan"):
        row["chart_plan"]["name"] = SYMBOL
    lots = s.apply_gold_lots(row, res, risk, example) if risk is not None else []       # hàm lot dùng chung với lượt quét
    plan = row.get("chart_plan")
    kh = os.path.join(a.out_dir, "ke-hoach.json")
    if plan:
        with open(kh, "w", encoding="utf-8") as fh:
            json.dump(plan, fh, ensure_ascii=False, indent=1, default=str)
    elif os.path.isfile(kh):
        os.remove(kh)                                      # kế hoạch của lần chạy trước không còn đúng với a.json mới
    images, render_note = render(a, a_json, kh if plan else None, row["headline"], log)
    return {"res": res, "report": report, "row": row, "plan": plan, "lots": lots, "risk": risk, "example": example, "spread": spread,
            "images": images, "render_note": render_note, "kh": kh if plan else None, "a_json": a_json}


def render(a, a_json: str, kh, headline: str, log=print):
    """Vẽ bằng render_chart.py (tiến trình riêng như scan_fx.py). Trả về (đường dẫn hình, ghi chú khi không vẽ được)."""
    if not (a.render or a.plan_only):
        return [], ""
    keep = [] if a.keep is None else ["--keep", str(a.keep)]
    base = [sys.executable, "-B", "-I", os.path.join(HERE, "render_chart.py")]
    jobs = []
    if kh:
        jobs.append(base + ["plan", "--spec", kh, "--analysis", a_json, "--dir", a.out_dir] + keep)
    if a.render and not a.plan_only:
        jobs.append(base + ["auto", "--analysis", a_json, "--dir", a.out_dir, "--headline", headline] + keep)
    images = []
    for cmd in jobs:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
        if p.returncode == 3:
            return images, "không vẽ được hình: Python đang dùng không có matplotlib (python -m pip install matplotlib, nên dùng môi trường ảo)"
        if p.returncode != 0:
            return images, f"lỗi vẽ hình (mã {p.returncode}): {(p.stderr or '').strip()[-300:]}"
        images += [ln.strip() for ln in (p.stdout or "").splitlines() if ln.strip().lower().endswith(".png")]
    return images, "" if jobs else "không có kế hoạch để vẽ (--plan-only)"


def summary(out: dict, a) -> str:
    res, row = out["res"], out["row"]
    src = (res.get("data_source") or {}).get("label") or "CSV không ghi nguồn"
    age = row.get("age_hours")
    L = ["", "== XAUUSD: tóm tắt ==", f"{row['headline']}",
         f"nhóm: {s.STAGE_VI[row['stage']]} · giá đóng cửa nến vào lệnh cuối {s.fp(SYMBOL, row['price'])} lúc {row['last_time']} (UTC{a.tz:+g})",
         f"nguồn giá: {src}"]
    if out["spread"] is not None:
        L.append(f"phí: spread trung vị {out['spread']:.2f} USD/oz đo từ nến Capital.com (chưa gồm phí qua đêm)")
    if age is not None and age > s.STALE_HOURS and not a.until:
        L.append(f"DỮ LIỆU CŨ: nến cuối đóng cách đây {age:.1f} giờ (cuối tuần, giờ nghỉ hoặc CSV cũ): không vào lệnh theo số này, chạy lại khi "
                 "thị trường mở")
    L.append(f"xu hướng: {row['trend']}")
    L.append(f"đang chờ: {row['waiting']}")
    for w in row["warnings"]:
        L.append(f"cảnh báo: {w}")
    if out["plan"]:
        L.append("kế hoạch: " + "; ".join(s._chart_lines(SYMBOL, out["plan"])))
    else:
        L.append(f"không vẽ kế hoạch: {row.get('chart_skip') or row.get('reason') or 'không có setup đang chờ'}")
    if out["risk"] is None:
        L.append("lot: chưa tính vì không có --risk (mức lỗ, USD) hay --equity")
    else:
        ex = " (ví dụ 0.5% vốn, hãy đặt mức lỗ thật bằng --risk)" if out["example"] else ""
        L.append(f"lot (mức lỗ {out['risk']:g} USD{ex}, 1 lot = 100 oz, tối thiểu 0.01): "
                 + (" · ".join(s.lot_line(n, lt) for n, _p, lt in out["lots"]) if out["lots"] else
                    f"chưa có điểm vào; dừng lỗ xa tối đa cho 0.01 lot là {res['gold_min_lot']['max_stop']:.2f} USD"))
    if out["images"]:
        L.append("hình: " + " · ".join(out["images"]))
    if out["render_note"]:
        L.append(out["render_note"])
    L.append(f"tệp: {out['a_json']} · {os.path.join(a.out_dir, 'bao-cao.txt')}" + (f" · {out['kh']}" if out["kh"] else ""))
    L.append("Kịch bản có điều kiện theo bộ quy tắc, không phải lời khuyên đầu tư; backtest cơ học chưa thấy lợi thế và chưa có backtest "
             "riêng cho vàng.")
    return "\n".join(L)


# ---------------------------------------------------------------- tự kiểm tra (không cần mạng)

def selftest() -> int:
    fails = 0

    def check(name: str, ok: bool, detail: str = "") -> None:
        nonlocal fails
        print(("OK   " if ok else "FAIL ") + name + (" | " + detail if detail else ""))
        if not ok:
            fails += 1

    files = {k: os.path.join(FIXTURES, f"xauusd_{k}_2026-12-23.csv") for k in ("d1", "h4", "h1")}
    if not all(os.path.isfile(p) for p in files.values()):
        print("FAIL thiếu dữ liệu vàng đã lưu trong evals/xauusd-gold-profile-real-data/files")
        return 1

    def go(out_dir, *extra):
        with contextlib.redirect_stdout(io.StringIO()):
            out = run(parse_args(["--out-dir", out_dir, "--no-fetch", *extra]), log=lambda *_: None)
        return out, summary(out, parse_args(["--out-dir", out_dir, "--no-fetch", *extra]))

    old_cwd = os.getcwd()
    with tempfile.TemporaryDirectory() as tmp:
        d = os.path.join(tmp, "xau")
        os.makedirs(d)
        for k, p in files.items():
            shutil.copyfile(p, os.path.join(d, f"{k}.csv"))
        out, text = go(d, "--equity", "10000", "--risk", "50")
        res, row, plan = out["res"], out["row"], out["plan"]
        check("hồ sơ gold, margin, khung D1 bối cảnh + H4 chính + H1 vào lệnh, nến đến 09:00 23/12 (UTC+7), BIAS bán",
              res["asset_class"]["profile"] == "gold" and res["market"] == "margin" and res["data_until"] == "2026-12-23 09:00"
              and res["frame_set"]["matches"] and res["frames"]["context"]["label"] == "D1" and res["frames"]["entry"]["label"] == "H1"
              and res["bias"]["bias"] == "SHORT_ONLY", f"{res['data_until']} {res['bias']['bias']}")
        check("nguồn: cờ đầu nói giá chỉ số, không phải giá sàn; tóm tắt nêu nguồn",
              "GIÁ CHỈ SỐ" in res["flags"][0] and "nguồn giá: chỉ số Binance XAUUSDT (không phải giá sàn)" in text)
        check("xếp nhóm CÓ KẾ HOẠCH (setup B kích hoạt), A đang chờ nhịp hồi; tên mã XAUUSD không có dấu *",
              row["stage"] == "READY" and row["name"] == "XAUUSD" and {x["setup"]: x["state"] for x in row["setups"]} ==
              {"A": "WAIT_PULLBACK", "B": "TRIGGER"}, f"{row['stage']} {[(x['setup'], x['state']) for x in row['setups']]}")
        lots = {n: lt for n, _p, lt in out["lots"]}
        check("lot mức lỗ 50: dừng lỗ sát được 0.01 lot; dừng lỗ rộng không đủ cho lot tối thiểu; thẻ và tóm tắt nêu cả hai",
              lots["sát"]["fits"] and lots["sát"]["lots"] == 0.01 and not lots["rộng"]["fits"]
              and "rộng: KHÔNG đủ cho 0.01 lot" in plan["card_extra"][0] and "sát: 0.01 lot" in text and "banner" not in plan,
              plan["card_extra"][0] if plan else "")
        tg = [(round(t["price"], 2), list(t["rr"])) for t in plan["targets"]]
        check("hình chỉ vẽ phương án vào được: còn dừng lỗ sát, mục tiêu chính 161.8% 3506.84 rồi 261.8%; kết luận nói chỉ sát đủ lot",
              [o["name"] for o in plan["stops"]] == ["sát"] and plan["main"] == {"sát": 0} and tg == [(3506.84, ["sát"]), (2317.96, ["sát"])]
              and "chỉ dừng lỗ sát đủ lot 0.01" in row["headline"] and "Hình chỉ vẽ phương án vào được" in plan["card_extra"][0],
              f"{tg} | {row['headline']}")
        import render_chart as rc
        check("tệp ra: a.json, bao-cao.txt, ke-hoach.json hợp lệ để vẽ; giá vàng 2 số lẻ",
              all(os.path.isfile(os.path.join(d, f)) for f in ("a.json", "bao-cao.txt", "ke-hoach.json")) and rc.validate_plan(plan) == []
              and "vùng test 3604.94–3631.74" in row["waiting"] and "3604.94000" not in row["waiting"], row["waiting"][:120])
        out0, _t0 = go(d)
        full = out0["plan"] or {}
        stops = {o["name"]: o["price"] for o in full.get("stops", [])}
        check("kế hoạch đầy đủ (chưa đặt mức lỗ): vào 3603.14, dừng lỗ sát 3638.45 và rộng 3729.69, mục tiêu 3506.84 và 2317.96",
              full and abs(full["entry"]["price"] - 3603.14) < 0.01 and abs(stops.get("sát", 0) - 3638.45) < 0.01
              and abs(stops.get("rộng", 0) - 3729.69) < 0.01 and [round(t["price"], 2) for t in full["targets"]] == [3506.84, 2317.96],
              f"{stops}")
        out2, text2 = go(d, "--risk", "20")
        check("mức lỗ 20: không dừng lỗ nào đủ cho 0.01 lot -> kết luận và banner nói rõ",
              not any(lt["fits"] for _n, _p, lt in out2["lots"]) and "KHÔNG đủ lot tối thiểu" in out2["row"]["headline"]
              and "KHÔNG đủ cho lot tối thiểu" in out2["plan"]["banner"] and "KHÔNG đủ cho 0.01 lot" in text2, out2["row"]["headline"])
        out3, text3 = go(d, "--equity", "10000")
        check("chỉ có vốn: lấy ví dụ 0.5% (50 USD) và nói đó là ví dụ",
              out3["example"] and out3["risk"] == 50.0 and "ví dụ 0.5% vốn" in text3 and "ví dụ 0.5% vốn" in out3["plan"]["card_extra"][0])
        out4, text4 = go(d)
        check("không có vốn hay mức lỗ: không tính lot, nói vì sao",
              out4["lots"] == [] and "chưa tính" in text4 and "card_extra" not in out4["plan"] and "gold_min_lot" not in out4["res"])
        out5, text5 = go(d, "--risk", "50", "--market", "spot")
        check("spot: không bán khống nên đứng ngoài, không kế hoạch, xóa ke-hoach.json cũ; vẫn nêu trần dừng lỗ của 0.01 lot",
              out5["row"]["stage"] == "OUT" and out5["plan"] is None and not os.path.isfile(os.path.join(d, "ke-hoach.json"))
              and "dừng lỗ xa tối đa cho 0.01 lot" in text5 and "không vẽ kế hoạch" in text5, out5["row"]["headline"])
        out6, _t6 = go(d, "--risk", "50", "--entry-on-primary")
        check("vào lệnh ngay trên khung chính: khung vào = H4",
              out6["res"]["frame_set"]["entry_on_primary"] and out6["res"]["frames"]["entry"]["label"] == "H4")
        d2 = os.path.join(tmp, "cap")                          # cùng nến, ghi như của Capital.com, spread 0.50 USD/oz
        os.makedirs(d2)
        for k, p in files.items():
            with open(p, encoding="utf-8") as fh:
                lines = fh.read().strip().split("\n")
            si = lines[0].split(",").index("source")
            body = [ln.split(",") for ln in lines[1:]]
            with open(os.path.join(d2, f"{k}.csv"), "w", encoding="utf-8") as fh:
                fh.write(lines[0] + ",spread\n" + "".join(",".join(r[:si] + ["capital-com-GOLD-bid"] + r[si + 1:] + ["0.50"]) + "\n"
                                                           for r in body))
        out9, text9 = go(d2, "--risk", "50")
        cost9 = out9["res"]["costs"]
        check("nguồn Capital.com: phí là spread đo được (5 pip = 0.50 USD/oz), ghi rõ 'đo từ Capital.com'; nguồn và cờ đầu nói giá sàn",
              cost9["spread_pips"] == 5.0 and cost9["fee_pct_side"] == 0.0 and "đo từ Capital.com" in cost9["text"]
              and "spread trung vị 0.50 USD/oz" in text9 and "Capital.com" in out9["res"]["flags"][0]
              and "nguồn giá: Capital.com GOLD" in text9, cost9["text"])
        out10, text10 = go(d2, "--risk", "50", "--spread-pips", "3")
        check("đã truyền --spread-pips thì dùng số đó, không dùng spread đo được",
              out10["res"]["costs"]["spread_pips"] == 3.0 and "đo từ" not in out10["res"]["costs"]["text"]
              and "spread trung vị" not in text10, out10["res"]["costs"]["text"])
        for bad, why in (((["--risk", "0"], "mức lỗ 0")), (["--until", "2026-12-23T02:00:00Z"], "--until với --no-fetch"),
                         (["--fee", "-1"], "phí âm")):
            try:
                with contextlib.redirect_stderr(io.StringIO()):
                    parse_args(["--out-dir", d, "--no-fetch", *bad])
                check(f"từ chối {why}", False)
            except SystemExit:
                check(f"từ chối {why}", True)
        if importlib.util.find_spec("matplotlib") is None:
            print("BỎ QUA: không có matplotlib nên không kiểm phần vẽ hình.")
        else:
            try:
                os.chdir(tmp)                              # hình vào nhận định/XAUUSD/ của thư mục tạm
                out7, _t7 = go(d, "--risk", "50", "--render")
                names = sorted(os.listdir(os.path.join(tmp, "nhận định", "XAUUSD")))
                sig = all(open(os.path.join(tmp, "nhận định", "XAUUSD", n), "rb").read(8) == b"\x89PNG\r\n\x1a\n" for n in names)
                check("--render: hình kế hoạch 4h (_ke-hoach) và ba hình khung 4h, 1h, 1d trong nhận định/XAUUSD/",
                      not out7["render_note"] and len(out7["images"]) == 4 and sig
                      and names == ["XAUUSD_20261223-0900_1d.png", "XAUUSD_20261223-0900_1h.png", "XAUUSD_20261223-0900_4h.png",
                                    "XAUUSD_20261223-0900_4h_ke-hoach.png"], f"{names} {out7['render_note']}")
                shutil.rmtree(os.path.join(tmp, "nhận định"))
                out8, _t8 = go(d, "--risk", "50", "--plan-only")
                check("--plan-only: đúng một hình kế hoạch", len(out8["images"]) == 1 and out8["images"][0].endswith("_4h_ke-hoach.png"),
                      str(out8["images"]))
            finally:
                os.chdir(old_cwd)
    print("\nResult:", "ALL PASSED" if fails == 0 else f"{fails} FAILED")
    return 0 if fails == 0 else 1


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["selftest"]:
        return selftest()
    a = parse_args(argv)
    try:
        out = run(a)
    except (ValueError, KeyError, OSError) as exc:
        print("Lỗi:", exc)
        return 1
    print()
    print(out["report"])
    print(summary(out, a))
    return 0


if __name__ == "__main__":
    sys.exit(main())
