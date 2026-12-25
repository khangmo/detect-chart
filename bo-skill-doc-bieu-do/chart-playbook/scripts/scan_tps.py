#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scan_tps.py - rà soát danh sách cặp FOREX tìm mẫu TPS (Thùng Phá Sảnh) theo luật của người dùng (tps.py), khung 15m và 1h (từ v1.13.0).

Luật (người dùng chốt 25/12/2026): bắt buộc giá cùng phía EMA34/89 ở 15m, 1h, 4h; EMA34 cùng phía EMA89 ở khung vào; phá Dow. Ba điều kiện phụ
(phá trend, hồi về VGT, test lại) đạt từ 1 trở lên thì đưa ra. Người dùng tự quyết có vào hay không: những điều đáng lo (đỉnh neo gần, dừng lỗ ngắn,
quá xa EMA, phân kỳ...) chỉ ghi thành CỜ, không loại ca nào. Không đặt lệnh, không bảo đảm lợi nhuận.

    python scan_tps.py --out-dir quet-tps/20261228-0900 [--render]                 # trạng thái hiện tại của 24 cặp
    python scan_tps.py --pairs EUR/USD,GBP/JPY --out-dir quet-tps/x --no-fetch    # vài cặp, dùng nến đã tải
    python scan_tps.py --backtest --out-dir quet-tps/backtest-20261228            # tìm lại quá khứ (~60 ngày), trang xem hình index.html
    python scan_tps.py selftest

Nhóm (quét hiện tại), mỗi cặp một dòng cho mỗi khung vào:
  CÓ TPS        nến phá Dow vừa đóng (cách nến cuối không quá ready_age nến).
  CHỜ PHÁ DOW   đã có đáy 1, đỉnh 2, đáy 3 cao hơn; chờ một nến đóng cửa vượt (thủng) đỉnh 2.
  ĐÃ QUA        phá Dow cách đây vài nến: không đuổi theo.
  KHÔNG CÓ TPS  kèm lý do (chưa cùng phía EMA, EMA34 chưa đúng phía EMA89, chưa có cấu trúc).

Mã thoát: 0 xong · 1 selftest lỗi hoặc không phân tích được cặp nào · 2 đối số sai.
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:                      # chạy bằng python -I thì thư mục của script không tự vào sys.path
    sys.path.insert(0, HERE)
import chart_calc as c  # noqa: E402
import render_chart as rc  # noqa: E402  (chỉ dùng drawing_python và dọn hình cũ; nạp được cả khi không có matplotlib)
import scan_fx as sf  # noqa: E402
import tps  # noqa: E402
import tps_chart  # noqa: E402

VERSION = "1.13.0"

STAGE_ORDER = {"READY": 0, "NEAR": 1, "PASSED": 2, "OUT": 3, "ERROR": 4}
STAGE_VI = {"READY": "CÓ TPS", "NEAR": "CHỜ PHÁ DOW", "PASSED": "ĐÃ QUA (không đuổi)", "OUT": "KHÔNG CÓ TPS", "ERROR": "LỖI DỮ LIỆU"}
STATE_STAGE = {"TRIGGER": "READY", "PENDING": "NEAR", "PASSED": "PASSED", "NONE": "OUT"}
SPREAD_DEFAULT = 2.0                           # pip, như analyze; đặt spread thật bằng --spread-pips, --spread-map
BACKTEST_DAYS = 250                            # ngày nến 1h tải khi --backtest (nến 15m luôn là 59 ngày)
RANDOM_N = 200                                 # số lần vào ngẫu nhiên để đối chứng cho mỗi ca (40 lần thì trung bình còn dao động tới 0.1R)
# Đo 25/12/2026 bằng chính bộ dò này, 24 cặp, nến 27/10 đến 24/12, spread 1.5 pip (chart-setup-tps/SKILL.md). Không phải bảo đảm.
EVIDENCE = ("Backtest 27/10 đến 24/12/2026 (24 cặp, spread 1.5 pip, chốt 2R): ca đủ 3/3 ở 15m chạm 2R 33%, lỗ trung bình 0.08R, không hơn vào ngẫu "
            "nhiên cùng xu hướng; ở 1h chạm 2R 41%, lãi 0.17R so với ngẫu nhiên khoảng 0.02R, nhưng chỉ 105 ca nên chưa đủ để kết luận.")


# ---------------------------------------------------------------- xếp loại (hàm thuần, kiểm bằng selftest)

def local_time(iso_utc: str, tz: float) -> str:
    return (datetime.strptime(iso_utc, "%Y-%m-%d %H:%M") + timedelta(hours=tz)).strftime("%d/%m %H:%M")


def rr_to_anchor(x: dict, spread: float) -> float:
    """RR tới đỉnh neo sau spread, tính tại điểm vào (hoặc mốc chờ phá); âm nếu đỉnh neo đã nằm sau điểm vào."""
    d = 1 if x["side"] == "LONG" else -1
    return ((x["target"] - x["entry"]) * d - spread) / (abs(x["entry"] - x["stop"]) + spread)


def flags_for(x: dict, atr_1h, res, spread: float, params: dict) -> list:
    """Những điều đáng lo của một ca. Chỉ để người dùng cân nhắc: không loại ca nào."""
    d = 1 if x["side"] == "LONG" else -1
    out = []
    rr = rr_to_anchor(x, spread)
    if rr < 1:
        out.append(f"đỉnh neo gần: chỉ được {rr:.2f}R sau spread" if rr > 0 else "đỉnh neo đã nằm sau điểm vào")
    stop = abs(x["entry"] - x["stop"])
    if atr_1h and stop < atr_1h:
        out.append(f"dừng lỗ sát {stop / atr_1h:.1f} ATR khung 1h (dưới 1 ATR: dễ bị quét)")
    atr = x.get("atr")
    if atr:
        d89, d34 = d * (x["entry"] - x["ema89"]) / atr, d * (x["entry"] - x["ema34"]) / atr
        if d89 > c.PARAMS["extended_ema89_atr"] or d34 > c.PARAMS["extended_ema34_atr"]:
            out.append(f"giá đã xa EMA ở khung {x['tf']} (EMA34 {d34:.1f} ATR, EMA89 {d89:.1f} ATR): coi chừng đuổi giá")
    if (x.get("range_atr") or 0) > params["spike_atr"] and not x.get("pending"):
        out.append(f"nến phá Dow dài {x['range_atr']:.1f} ATR (thường là tin tức hoặc cú giật)")
    if res:
        against = "bearish_divergence" if d > 0 else "bullish_convergence"
        for dv in ((res.get("frames") or {}).get("primary") or {}).get("divergences") or []:
            if dv.get("type") == against and dv.get("status") == "STANDING":
                out.append("phân kỳ ngược hướng còn hiệu lực ở khung 1h")
                break
        bias = res.get("bias") or {}
        if bias and bias.get("side") != x["side"]:
            out.append("bộ skill chính (4h + 1h) " + ("nghiêng phía ngược lại" if bias.get("side") else "đang đứng ngoài cặp này"))
    return out


def classify(pair: str, frame_row: dict, atr_1h=None, res=None, spread_pips: float = SPREAD_DEFAULT, params: dict = None, tz: float = 7.0) -> dict:
    """Một dòng của bảng quét, từ kết quả tps.detect_pair cho một khung (frame_row)."""
    params = params or tps.PARAMS
    name = sf.display(pair) + ("" if pair in sf.CALIBRATED else "*")
    stage = STATE_STAGE[frame_row["state"]]
    row = {"pair": pair, "name": name, "tf": frame_row["tf"], "stage": stage, "side": frame_row["side"], "state": frame_row["state"], "have": None,
           "cond": None, "entry": None, "stop": None, "stop_wide": None, "target": None, "r2": None, "rr": None, "risk_pips": None, "t_signal": None,
           "age": None, "flags": [], "reason": frame_row.get("why") or "", "waiting": "", "headline": "KẾT LUẬN: KHÔNG CÓ TPS", "signal": None}
    x = frame_row.get("signal")
    if x is None:
        return row
    pip = c.pip_size(pair)
    spread = spread_pips * pip
    long_ = x["side"] == "LONG"
    row.update(have=x["have"], cond=x["cond"], entry=x["entry"], stop=x["stop"], stop_wide=x["stop_wide"], target=x["target"], r2=x["r2"],
               rr=round(rr_to_anchor(x, spread), 2), risk_pips=round(abs(x["entry"] - x["stop"]) / pip, 1), t_signal=local_time(x["t_close"], tz),
               age=x.get("age"), signal=x, flags=flags_for(x, atr_1h, res, spread, params))
    act = tps.side_text(x["side"])
    if stage == "NEAR":
        row["waiting"] = f"chờ nến {x['tf']} đóng cửa {'vượt đỉnh' if long_ else 'thủng đáy'} {sf.fp(pair, x['p2'][1])}"
    elif stage == "PASSED":
        row["waiting"] = f"đã phá Dow lúc {row['t_signal']}: không đuổi theo"
    else:
        row["waiting"] = f"nến {x['tf']} đóng lúc {row['t_signal']} đã phá Dow ở {sf.fp(pair, x['entry'])}"
    row["headline"] = f"KẾT LUẬN: TPS {act} {x['tf']} · {STAGE_VI[stage]} · đạt {x['have']}/3"
    return row


# ---------------------------------------------------------------- báo cáo

def _side(r):
    return tps.side_text(r["side"])


def _miss(r):
    return tps.missing_text(r["cond"])


def build_report(rows, meta) -> str:
    L = [f"# Rà soát TPS (Thùng Phá Sảnh) · {meta['pairs']} cặp · khung 15m và 1h · nến đã đóng đến {meta['data_until']} ({meta['tz']})",
         f"Nguồn: Yahoo Finance (nến dựng lại, không có khối lượng, có thể lệch vài pip so với sàn của bạn). Spread giả định: {meta['spread_text']}. "
         f"Thời điểm quét: {meta['generated']}.",
         "Luật: bắt buộc giá cùng phía EMA34/89 ở 15m, 1h, 4h; EMA34 cùng phía EMA89 ở khung vào; phá Dow. Điều kiện phụ: phá trend, hồi về VGT, "
         f"test lại (đưa ra khi đạt từ {meta['min_optional']}/3). Bạn tự quyết có vào hay không; cờ chỉ để cân nhắc."]
    cnt = {k: sum(1 for r in rows if r["stage"] == k) for k in STAGE_ORDER}
    L += ["", "**Tóm tắt:** " + " · ".join(f"{STAGE_VI[k]} {cnt[k]}" for k in STAGE_ORDER if cnt[k] or k != "ERROR") + " (mỗi cặp tính riêng từng khung)"]
    if meta.get("history") is not None:
        h = meta["history"]
        L.append(f"Trong {h['days']} ngày có nến đã tải: {h['events']} ca phá Dow đạt luật trên {h['pairs']} cặp.")
    if meta.get("stale"):
        L += ["", f"> **DỮ LIỆU CŨ:** nến 15m cuối của {meta['stale']} cặp đóng cửa cách đây hơn {sf.STALE_HOURS:g} giờ (thường là cuối tuần hoặc ngày "
              "nghỉ). Không nói \"vào ngay\"; quét lại khi thị trường mở."]
    if sf.lag_line(rows):
        L += ["", sf.lag_line(rows)]
    by = {k: [r for r in rows if r["stage"] == k] for k in STAGE_ORDER}
    for key in ("READY", "NEAR"):
        if not by[key]:
            continue
        L += ["", f"## {STAGE_VI[key]} ({len(by[key])})"]
        if key == "READY":
            L += ["| Cặp | Khung | Hướng | Điều kiện phụ | Vào | SL sát | SL rộng | Đỉnh/đáy neo (RR) | 2R |", "|---|---|---|---|---|---|---|---|---|"]
            for r in by[key]:
                f = lambda v, p=r["pair"]: sf.fp(p, v)
                L.append(f"| {r['name']} | {r['tf']} | {_side(r)} | {_miss(r)} | {f(r['entry'])} | {f(r['stop'])} ({r['risk_pips']:g} pip) | {f(r['stop_wide'])} | "
                         f"{f(r['target'])} ({r['rr']}R) | {f(r['r2'])} |")
        else:
            L += ["| Cặp | Khung | Hướng | Điều kiện phụ | Chờ | SL sát | SL rộng |", "|---|---|---|---|---|---|---|"]
            for r in by[key]:
                f = lambda v, p=r["pair"]: sf.fp(p, v)
                L.append(f"| {r['name']} | {r['tf']} | {_side(r)} | {_miss(r)} | {r['waiting']} | {f(r['stop'])} | {f(r['stop_wide'])} |")
        L.append("")
        for r in by[key]:
            notes = [f"cờ: {w}" for w in r["flags"]] + ([f"hình: {r['plan_image']}"] if r.get("plan_image") else [])
            if notes:
                L.append(f"- {r['name']} {r['tf']}: " + " · ".join(notes))
    if by["PASSED"]:
        L += ["", f"## {STAGE_VI['PASSED']} ({len(by['PASSED'])})"]
        for r in by["PASSED"]:
            L.append(f"- {r['name']} {r['tf']} {_side(r)} · {_miss(r)} · {r['waiting']}" + (f" · hình: {r['plan_image']}" if r.get("plan_image") else ""))
    if by["ERROR"]:
        L += ["", f"## {STAGE_VI['ERROR']} ({len(by['ERROR'])})"]
        L += [f"- {r['name']}: {r['reason']}" for r in by["ERROR"]]
        L.append("Cặp lỗi chưa được đọc: tải lại, hoặc nhờ người dùng xuất CSV nến 15m, 1h, 4h của cặp đó.")
    if by["OUT"]:
        L += ["", f"## {STAGE_VI['OUT']} ({len(by['OUT'])} khung)"]
        groups = {}
        for r in by["OUT"]:
            groups.setdefault(r["reason"], []).append(f"{r['name']} {r['tf']}")
        L += [f"- {why}: {', '.join(names)}" for why, names in sorted(groups.items(), key=lambda kv: -len(kv[1]))]
    ex = sf.exposure_lines([r for r in rows if r["stage"] in ("READY", "NEAR")])
    if ex:
        L += ["", "## Trùng đồng tiền (CÓ TPS và CHỜ PHÁ DOW)"] + [f"- {e}" for e in ex]
        L.append("Các cặp chung một đồng tiền cùng hướng là gần như một ý tưởng: đừng cộng rủi ro vượt hạn mức (`chart-risk-plan`).")
    L += ["", "## Lưu ý",
          "- Đây là kịch bản có điều kiện, không phải lời khuyên đầu tư và không phải lệnh. Cách đo từng điều kiện là [ADD]; xem `chart-setup-tps`.",
          f"- {EVIDENCE}",
          "- Quét nhiều cặp cùng lúc càng dễ gặp ca do ngẫu nhiên. Vì sao một cặp có hay không: `python tps.py explain --dir THƯ_MỤC_CẶP [--tf 1h]`."]
    if any(r["pair"] not in sf.CALIBRATED for r in rows):
        L.append("- Dấu * = cặp chéo ngoài mẫu hiệu chỉnh của hồ sơ FX.")
    L.append("- RR đã trừ spread giả định; cặp chéo thường có spread rộng hơn, đặt spread thật (`--spread-pips`, `--spread-map`). Chưa xét tin tức, "
             "swap, trượt giá, ký quỹ. Cặp vừa dính 3 lệnh dừng lỗ liên tiếp thì nghỉ (`chart-risk-plan`).")
    return "\n".join(L)


def backtest_report(signals, meta) -> str:
    L = [f"# TPS: xem lại quá khứ · {meta['pairs']} cặp · nến {meta['first']} đến {meta['last']} ({meta['tz']})",
         f"Nguồn Yahoo Finance, spread giả định {meta['spread_pips']:g} pip. {len(signals)} ca phá Dow đạt từ {meta['min_optional']}/3 điều kiện phụ "
         "(không nhìn trước).", "", "| " + " | ".join(tps_chart.STATS_HEAD) + " |", "|" + "---|" * len(tps_chart.STATS_HEAD)]
    L += ["| " + " | ".join(tps_chart.stats_cells(r)) + " |" for r in tps_chart.stats_rows(signals)]
    L += ["", "Cách đọc: 1R, 2R là chốt lời ở 1 lần, 2 lần khoảng cách tới dừng lỗ sát; kết quả đã trừ spread. \"Vào ngẫu nhiên\" là vào ở những nến "
          "bất kỳ cũng thỏa điều kiện EMA, cùng dừng lỗ và chốt lời: ca TPS chỉ đáng gì khi hơn cột đó rõ ràng và trên đủ nhiều ca.",
          "Mẫu ngắn (nến 15m chỉ có 60 ngày), một giai đoạn thị trường, cặp chung đồng tiền không độc lập: đừng coi là bằng chứng lợi thế."]
    if meta.get("pending"):
        L += ["", "## Đang chờ phá Dow ở nến cuối"] + [f"- {tps.describe(x, meta['tz_h'], x['pair'])}" for x in meta["pending"]]
    if meta.get("errors"):
        L += ["", "## Cặp lỗi (không tính)"] + [f"- {p}: {e}" for p, e in meta["errors"]]
    return "\n".join(L)


CSV_HEAD = ["cặp", "khung", "phía", "nến đóng (giờ địa phương)", "điều kiện phụ (trên 3)", "thiếu", "giá vào", "SL sát", "SL rộng", "đỉnh/đáy neo",
            "rủi ro pip", "kết quả 1R", "kết quả 2R", "kết quả tới neo", "hình"]


def write_csv(path, signals, tz, images):
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(CSV_HEAD)
        for x in sorted(signals, key=lambda x: (x["t_close"], x["pair"]), reverse=True):
            dec = 3 if c.pip_size(x["pair"]) >= 0.009 else 5
            miss = "; ".join(n for k, n in tps.CONDITIONS if not x["cond"][k])
            w.writerow([x["pair"], x["tf"], tps.side_text(x["side"]), local_time(x["t_close"], tz), x["have"], miss, round(x["entry"], dec),
                        round(x["stop"], dec), round(x["stop_wide"], dec), round(x["target"], dec), round(x["risk_pips"], 1),
                        tps_chart.OUTCOME[x["res_r1"]], tps_chart.OUTCOME[x["res_r2"]], tps_chart.OUTCOME[x["res_anchor"]],
                        images.get((x["pair"], x["tf"], x["side"], x["t"]), "")])


# ---------------------------------------------------------------- tải, vẽ

def fetch_full(pair: str, out_dir: str, timeout: int = 600):
    """Tải trọn dữ liệu cho --backtest: mọi nến 15m (59 ngày) và BACKTEST_DAYS ngày nến 1h; 4h dựng từ 1h."""
    d = os.path.join(out_dir, pair)
    os.makedirs(d, exist_ok=True)
    cmd = [sys.executable, "-B", "-I", os.path.join(HERE, "fetch_fx.py"), pair, "--out-dir", d, "--days", str(BACKTEST_DAYS), "--limit", "0"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, "quá thời gian chờ khi tải"
    lines = [ln for ln in (r.stdout or "").strip().splitlines() if ln.strip()]
    return r.returncode == 0, (lines[-1] if lines else (r.stderr or "").strip()[-200:])


def fetch_all(pairs, out_dir, one, workers, log):
    log(f"Tải nến {len(pairs)} cặp từ Yahoo Finance (GET công khai, {workers} luồng)...")
    msgs = {}
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        for pair, (ok, msg) in zip(pairs, pool.map(lambda p: one(p, out_dir), pairs)):
            msgs[pair] = (ok, msg)
            if not ok:
                log(f"  {pair}: LỖI tải: {msg}")
    return msgs


def draw_job(job: dict, out_dir: str, log=print):
    """Vẽ bằng tps_chart. Python đang dùng thiếu matplotlib thì gọi Python khác có (như render_chart). Trả về danh sách đã vẽ, None nếu không vẽ được."""
    if not job["items"]:
        return []
    if tps_chart.have_matplotlib():
        return tps_chart.run_job(job, log=log)
    python = rc.drawing_python()
    if not python:
        log("Không vẽ được hình: không có Python nào có matplotlib (python -m pip install matplotlib, nên dùng môi trường ảo).")
        return None
    path = os.path.join(out_dir, "tps-ve.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(job, fh, ensure_ascii=False, default=str)
    r = subprocess.run([python, "-B", "-I", os.path.join(HERE, "tps_chart.py"), path], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=3600)
    os.remove(path)
    if r.returncode != 0:
        log(f"Lỗi vẽ hình (mã {r.returncode}): {(r.stderr or '').strip()[-300:]}")
        return None
    return [ln.strip() for ln in (r.stdout or "").splitlines() if ln.strip().lower().endswith(".png")]


def render_rows(rows, out_dir, tz, spread_pips, keep=None, log=print):
    """Hình cho ca CÓ TPS, CHỜ PHÁ DOW, ĐÃ QUA vào nhận định/<MÃ>/ (tên có đuôi _tps, mỗi cặp giữ bộ mới nhất như render_chart)."""
    items, stamps = [], {}
    for r in rows:
        if r["stage"] not in ("READY", "NEAR", "PASSED") or r.get("signal") is None:
            continue
        stamp = stamps[r["pair"]] = r["stamp"]
        path = os.path.join(rc.default_out_dir(r["pair"]), f"{rc.safe_symbol(r['pair'])}_{stamp}_{r['tf']}_tps.png")
        items.append({"pair": r["pair"], "signal": r["signal"], "path": path, "row": r})
    done = draw_job({"data_dir": out_dir, "tz": tz, "spread_pips": spread_pips,
                     "items": [{k: it[k] for k in ("pair", "signal", "path")} for it in items]}, out_dir, log)
    if done is None:
        return
    for it in items:
        it["row"]["plan_image"] = it["path"]
        log(f"  {it['row']['name']} {it['row']['tf']}: {it['path']}")
    keep = rc.DEFAULT_KEEP if keep is None else keep
    for pair, stamp in stamps.items():
        rc.prune_old_sets(rc.default_out_dir(pair), pair, keep, protect=stamp)


# ---------------------------------------------------------------- hai chế độ chạy

def run_scan(pairs, out_dir, fetch=True, market="margin", tz=7.0, spread=None, spread_map=None, workers=3, render=False, keep=None, params=None,
             now=None, log=print):
    """Quét trạng thái hiện tại: trả về (rows, meta, báo cáo) và ghi tps.md, tps.json, tps-ke-hoach.json."""
    os.makedirs(out_dir, exist_ok=True)
    spread_map = spread_map or {}
    now = now or datetime.now(timezone.utc)
    P = tps.merged_params(params)
    msgs = fetch_all(pairs, out_dir, sf.fetch_pair, workers, log) if fetch else {}
    rows, events, days = [], 0, set()
    for pair in pairs:
        pdir = os.path.join(out_dir, pair)
        err = {"pair": pair, "name": sf.display(pair), "tf": "-", "stage": "ERROR", "side": None, "flags": [], "signal": None}
        try:
            sf.drop_old_plan(pdir, "tps-ke-hoach.json")
            if fetch and not msgs.get(pair, (False, ""))[0]:
                rows.append(dict(err, reason="không tải được nến: " + msgs[pair][1]))
                continue
            m15, h1, h4 = tps.load_pair_frames(pdir)
            D = tps.directions(m15, h1, h4)
            frames = tps.detect_pair(m15, h1, h4, P, D)
            sp = spread_map.get(pair, spread)
            sp = SPREAD_DEFAULT if sp is None else sp
            res = None
            if any(f["signal"] is not None for f in frames):
                res, _note, _fr = sf.analyze_pair(pair, pdir, market, tz, {"spread_pips": sp})
                with open(os.path.join(pdir, "a.json"), "w", encoding="utf-8") as fh:
                    json.dump(res, fh, ensure_ascii=False, indent=1, default=str)
                with open(os.path.join(pdir, "bao-cao.txt"), "w", encoding="utf-8") as fh:
                    fh.write(c.format_report(res) + "\n")
            atr_1h = D["LONG"]["1h"]["atr"][-1]
            last = m15["time"][-1] + timedelta(minutes=15)
            lag = "; ".join(g["text"] for g in tps.pair_lags(m15, h1, h4, tz))
            found = []
            for f in frames:
                row = classify(pair, f, atr_1h, res, sp, P, tz)
                row.update(stamp=(last + timedelta(hours=tz)).strftime("%Y%m%d-%H%M"), last_time=(last + timedelta(hours=tz)).strftime("%Y-%m-%d %H:%M"),
                           age_hours=round((now - last).total_seconds() / 3600.0, 2), frame_lag=lag if f["tf"] == "15m" else "")
                rows.append(row)
                if row["signal"] is not None:
                    found.append({k: row[k] for k in ("tf", "stage", "side", "signal", "flags")})
            if found:
                with open(os.path.join(pdir, "tps-ke-hoach.json"), "w", encoding="utf-8") as fh:
                    json.dump({"version": VERSION, "pair": pair, "items": found}, fh, ensure_ascii=False, indent=1, default=str)
            hist = tps.history(pair, m15, h1, h4, P, sp, D=D)
            events += len(hist)
            days |= {t.date() for t in m15["time"]}
        except Exception as exc:                              # noqa: BLE001  - một cặp lỗi không được làm sập cả lượt quét
            rows.append(dict(err, reason=f"không phân tích được: {type(exc).__name__}: {exc}"))
    ok = [r for r in rows if r["stage"] != "ERROR"]
    times = sorted(r["last_time"] for r in ok)
    sp_used = sorted({spread_map.get(p, spread) for p in pairs}, key=lambda x: (x is None, x))
    meta = {"pairs": len(pairs), "data_until": times[-1] if times else "?", "tz": f"UTC{tz:+g}", "market": market, "min_optional": P["min_optional"],
            "stale": len({r["pair"] for r in ok if r.get("age_hours", 0) > sf.STALE_HOURS}),
            "spread_text": ", ".join(f"{SPREAD_DEFAULT:g} pip mặc định" if s is None else f"{s:g} pip" for s in sp_used) + " khứ hồi",
            "generated": now.astimezone(timezone(timedelta(hours=tz))).strftime("%Y-%m-%d %H:%M"),
            "downloaded": sorted(sf.downloaded_pairs(out_dir) | {p for p, (good, _m) in msgs.items() if good}),
            "history": {"events": events, "days": len(days), "pairs": len({r["pair"] for r in ok})} if ok else None}
    rows.sort(key=lambda r: (STAGE_ORDER[r["stage"]], pairs.index(r["pair"]), r["tf"]))
    if render:
        render_rows(rows, out_dir, tz, spread_map.get("*", spread if spread is not None else SPREAD_DEFAULT), keep, log)
    report = build_report(rows, meta)
    with open(os.path.join(out_dir, "tps.md"), "w", encoding="utf-8") as fh:
        fh.write(report + "\n")
    with open(os.path.join(out_dir, "tps.json"), "w", encoding="utf-8") as fh:
        json.dump({"version": VERSION, "meta": meta, "params": P, "rows": rows}, fh, ensure_ascii=False, indent=1, default=str)
    return rows, meta, report


def run_backtest(pairs, out_dir, fetch=True, tz=7.0, spread=None, spread_map=None, workers=3, params=None, random_n=RANDOM_N, log=print):
    """Tìm lại mọi ca trong dữ liệu (~60 ngày), ghi tps.md, tps.json, tin-hieu.csv; có matplotlib thì thêm hinh/ và index.html."""
    os.makedirs(out_dir, exist_ok=True)
    spread_map = spread_map or {}
    P = tps.merged_params(params)
    msgs = fetch_all(pairs, out_dir, fetch_full, workers, log) if fetch else {}
    signals, pending, errors, firsts, lasts, days = [], [], [], [], [], set()
    for pair in pairs:
        pdir = os.path.join(out_dir, pair)
        try:
            if fetch and not msgs.get(pair, (False, ""))[0]:
                errors.append((pair, "không tải được nến: " + msgs[pair][1]))
                continue
            m15, h1, h4 = tps.load_pair_frames(pdir)
            D = tps.directions(m15, h1, h4)
            sp = spread_map.get(pair, spread)
            sp = SPREAD_DEFAULT if sp is None else sp
            hist = tps.history(pair, m15, h1, h4, P, sp, random_n, D)
            signals += hist
            pending += [dict(f["signal"], pair=pair) for f in tps.detect_pair(m15, h1, h4, P, D) if f["state"] == "PENDING"]
            start = tps.warm_start(m15["time"])
            firsts.append(start)
            lasts.append(m15["time"][-1])
            days |= {t.date() for t in m15["time"] if t >= start}
            log(f"  {pair}: {len(hist)} ca")
        except Exception as exc:                              # noqa: BLE001
            errors.append((pair, f"{type(exc).__name__}: {exc}"))
    local = lambda t: (t + timedelta(hours=tz)).strftime("%d/%m/%Y")
    meta = {"pairs": len(pairs) - len(errors), "first": local(min(firsts)) if firsts else "?", "last": local(max(lasts)) if lasts else "?",
            "days": len(days), "tz": f"UTC{tz:+g}", "tz_h": tz, "spread_pips": SPREAD_DEFAULT if spread is None else spread,
            "min_optional": P["min_optional"], "pending": pending, "errors": errors}
    items, images = [], {}
    for x in signals + pending:
        stamp = (datetime.strptime(x["t"], "%Y-%m-%d %H:%M") + timedelta(hours=tz)).strftime("%Y%m%d-%H%M")
        tail = "cho" if x.get("pending") else f"du{x['have']}"
        rel = f"hinh/{x['pair']}_{stamp}_{x['tf']}_{x['side']}_{tail}.png"
        items.append({"pair": x["pair"], "signal": x, "path": os.path.join(out_dir, rel)})
        if not x.get("pending"):
            images[(x["pair"], x["tf"], x["side"], x["t"])] = rel
    drawn = draw_job({"data_dir": out_dir, "tz": tz, "spread_pips": meta["spread_pips"], "items": items}, out_dir, log) if items else []
    if drawn is None:
        images = {}
    write_csv(os.path.join(out_dir, "tin-hieu.csv"), signals, tz, images)
    if drawn is not None and items:
        tps_chart.gallery(os.path.join(out_dir, "index.html"), items, signals, meta, tz)
    report = backtest_report(signals, meta)
    with open(os.path.join(out_dir, "tps.md"), "w", encoding="utf-8") as fh:
        fh.write(report + "\n")
    with open(os.path.join(out_dir, "tps.json"), "w", encoding="utf-8") as fh:
        json.dump({"version": VERSION, "mode": "backtest", "meta": meta, "params": P, "signals": signals}, fh, ensure_ascii=False, default=str)
    return signals, meta, report


# ---------------------------------------------------------------- tự kiểm tra (không cần mạng)

def selftest() -> int:
    fails = 0

    def check(name, cond, extra=""):
        nonlocal fails
        print(("OK   " if cond else "FAIL ") + name + ("" if cond else f"  [{extra}]"))
        fails += 0 if cond else 1

    fx = os.path.normpath(tps.FIXTURE)
    if not os.path.isfile(os.path.join(fx, "m15.csv")):
        print("BỎ QUA: không thấy dữ liệu mẫu chart-setup-tps/evals/gbpchf-tps-user-example/files, không chạy selftest của scan_tps.")
        return 0
    m15, h1, h4 = tps.load_pair_frames(fx)
    t_close = datetime(2026, 12, 23, 16, 0, tzinfo=timezone.utc)          # nến 1h mở 15:00 UTC (22:00 giờ VN) đóng cửa
    now = t_close + timedelta(minutes=1)
    at = lambda h: tps.cut_at(m15, h1, h4, t_close + timedelta(hours=h))  # noqa: E731
    frame_1h = lambda frames, P=None: next(f for f in tps.detect_pair(*frames, P) if f["tf"] == "1h")
    ready, near, passed = frame_1h(at(0)), frame_1h(at(-1)), frame_1h(at(0), tps.merged_params({"ready_age": -1}))
    atr = tps.directions(*at(0))["LONG"]["1h"]["atr"][-1]
    r = classify("GBPCHF", ready, atr, None, 1.5)
    check("nến phá Dow vừa đóng: CÓ TPS, đủ 3/3, giờ 23:00 (UTC+7)", r["stage"] == "READY" and r["have"] == 3 and r["t_signal"] == "23/12 23:00", str(r["stage"]))
    check("cờ: đỉnh neo gần (dưới 1R) được nêu nhưng ca vẫn đưa ra", any("đỉnh neo" in w for w in r["flags"]) and r["rr"] < 1, str(r["flags"]))
    n = classify("GBPCHF", near, atr, None, 1.5)
    check("một nến trước: CHỜ PHÁ DOW, nêu mức phải thủng", n["stage"] == "NEAR" and "thủng đáy 1.10411" in n["waiting"], n["waiting"])
    p = classify("GBPCHF", passed, atr, None, 1.5)
    check("ca đã quá tuổi CÓ TPS: ĐÃ QUA, dặn không đuổi", p["stage"] == "PASSED" and "không đuổi" in p["waiting"], p["waiting"])
    out = classify("GBPCHF", {"tf": "15m", "state": "NONE", "side": None, "signal": None, "why": "thử lý do"})
    check("không có ca: KHÔNG CÓ TPS kèm lý do", out["stage"] == "OUT" and out["reason"] == "thử lý do" and out["name"].endswith("*"))
    res = {"bias": {"side": None}, "frames": {"primary": {"divergences": [{"type": "bullish_convergence", "status": "STANDING"}]}}}
    fl = classify("GBPCHF", ready, atr, res, 1.5)["flags"]
    check("cờ từ analyze: phân kỳ ngược hướng (bán) và bộ skill chính đứng ngoài", any("phân kỳ" in w for w in fl) and any("đứng ngoài" in w for w in fl), str(fl))
    meta = {"pairs": 1, "data_until": "2026-12-23 23:00", "tz": "UTC+7", "min_optional": 1, "stale": 0, "spread_text": "1.5 pip khứ hồi",
            "generated": "2026-12-23 23:01", "history": {"events": 3, "days": 10, "pairs": 1}}
    rep = build_report([r, n, p, out], meta)
    check("báo cáo đủ nhóm, ghi người dùng tự quyết và mức bằng chứng",
          all(s in rep for s in ("## CÓ TPS (1)", "## CHỜ PHÁ DOW (1)", "## ĐÃ QUA (không đuổi) (1)", "## KHÔNG CÓ TPS (1 khung)", "Bạn tự quyết", "Backtest")),
          rep[:200])
    tmp = tempfile.mkdtemp(prefix="scan_tps_")
    cwd = os.getcwd()
    try:
        pdir = os.path.join(tmp, "nguon", "GBPCHF")
        os.makedirs(pdir)
        until_ms = int(t_close.timestamp() * 1000)
        for name, step in (("m15", 900), ("h1", 3600), ("h4", 14400)):
            sf.cut_csv(os.path.join(fx, name + ".csv"), os.path.join(pdir, name + ".csv"), until_ms, step)
        os.chdir(tmp)                                                       # hình vẽ vào nhận định/ trong thư mục tạm
        can_draw = tps_chart.have_matplotlib() or rc.drawing_python()
        shutil.copytree(os.path.join(tmp, "nguon"), os.path.join(tmp, "quet"))
        rows, m, text = run_scan(["GBPCHF"], os.path.join(tmp, "quet"), fetch=False, spread=1.5, now=now, render=bool(can_draw), log=lambda *a: None)
        h = next(x for x in rows if x["tf"] == "1h")
        check("đầu cuối trên nến thật cắt ở nến phá Dow: GBP/CHF 1h CÓ TPS; ghi tps.md, tps.json, tps-ke-hoach.json",
              h["stage"] == "READY" and all(os.path.isfile(os.path.join(tmp, "quet", x)) for x in ("tps.md", "tps.json"))
              and os.path.isfile(os.path.join(tmp, "quet", "GBPCHF", "tps-ke-hoach.json")) and "CÓ TPS" in text, str(h.get("stage")))
        check("đầu cuối: đếm số ca trong dữ liệu đã tải", (m["history"] or {}).get("events", 0) >= 1, str(m["history"]))
        if can_draw:
            img = h.get("plan_image") or ""
            check("đầu cuối: hình _1h_tps.png nằm trong nhận định/GBPCHF, tên khớp mẫu dọn hình", bool(img) and os.path.isfile(img) and os.path.getsize(img) > 30_000
                  and rc.IMG_RE.match(os.path.basename(img)) is not None, img)
        else:
            print("BỎ QUA: không có matplotlib nên không kiểm phần vẽ hình.")
        def fake_fetch(pair, out_dir, timeout=300):
            shutil.copytree(os.path.join(tmp, "nguon", pair), os.path.join(out_dir, pair), dirs_exist_ok=True)
            return True, ""
        real_fetch, sf.fetch_pair = sf.fetch_pair, fake_fetch
        try:
            for name in ("20261223-2300", "20261223-2315"):
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    main(["--pairs", "GBPCHF", "--out-dir", os.path.join(tmp, "luot", name)])
        finally:
            sf.fetch_pair = real_fetch
        old_ = sorted(os.listdir(os.path.join(tmp, "luot", "20261223-2300", "GBPCHF")))
        new_ = sorted(os.listdir(os.path.join(tmp, "luot", "20261223-2315", "GBPCHF")))
        check("hai lượt quét liên tiếp: lượt cũ chỉ còn tóm tắt và kế hoạch", {"m15.csv", "h1.csv", "h4.csv", "a.json"} <= set(new_)
              and not set(old_) - {"tps-ke-hoach.json"}, f"{old_} {new_}")
        shutil.copytree(os.path.join(tmp, "nguon"), os.path.join(tmp, "loi"))
        os.remove(os.path.join(tmp, "loi", "GBPCHF", "h1.csv"))
        rows_x = run_scan(["GBPCHF"], os.path.join(tmp, "loi"), fetch=False, now=now, log=lambda *a: None)[0]
        check("thiếu nến của một cặp: LỖI DỮ LIỆU, không làm sập lượt quét", rows_x[0]["stage"] == "ERROR" and "h1.csv" in rows_x[0]["reason"])
        shutil.copytree(os.path.join(tmp, "nguon"), os.path.join(tmp, "bt"))
        sigs, bm, brep = run_backtest(["GBPCHF"], os.path.join(tmp, "bt"), fetch=False, spread=1.5, random_n=5, log=lambda *a: None)
        check("--backtest: ghi tps.md có bảng thống kê, tin-hieu.csv đủ số ca", len(sigs) >= 1 and "| 1h · 3/3 |" in brep
              and sum(1 for _ in open(os.path.join(tmp, "bt", "tin-hieu.csv"), encoding="utf-8-sig")) == len(sigs) + 1, str(len(sigs)))
        if can_draw:
            page = os.path.join(tmp, "bt", "index.html")
            html_ = open(page, encoding="utf-8").read() if os.path.isfile(page) else ""
            pngs = os.listdir(os.path.join(tmp, "bt", "hinh")) if os.path.isdir(os.path.join(tmp, "bt", "hinh")) else []
            check("--backtest: index.html có bộ lọc và popup phóng to, mỗi ca một hình", 'id="lb"' in html_ and "id='m'" in html_
                  and len(pngs) == len(sigs) + len(bm["pending"]) and html_.count("<figure") == len(pngs), f"{len(pngs)} {len(sigs)}")
    finally:
        os.chdir(cwd)
        shutil.rmtree(tmp, ignore_errors=True)
    print()
    print("Result: " + ("ALL PASSED" if not fails else f"{fails} FAILED"))
    return 1 if fails else 0


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["selftest"]:
        return selftest()
    ap = argparse.ArgumentParser(description="Rà soát danh sách cặp FOREX tìm mẫu TPS (Thùng Phá Sảnh), khung 15m và 1h.")
    ap.add_argument("--pairs", help="danh sách cặp, cách nhau bởi dấu phẩy hoặc khoảng trắng (mặc định: 24 cặp của người dùng)")
    ap.add_argument("--out-dir", required=True, help="thư mục cho lượt quét này")
    ap.add_argument("--backtest", action="store_true", help="tìm lại mọi ca trong quá khứ (nến 15m 59 ngày), ghi trang xem hình index.html và tin-hieu.csv")
    ap.add_argument("--no-fetch", action="store_true", help="không tải; dùng nến đã có trong --out-dir/<CẶP>/ (m15.csv, h1.csv, h4.csv)")
    ap.add_argument("--tz", type=float, default=7.0, help="múi giờ hiển thị so với UTC (mặc định 7)")
    ap.add_argument("--spread-pips", type=float, help=f"spread khứ hồi (pip) cho mọi cặp (mặc định {SPREAD_DEFAULT:g})")
    ap.add_argument("--spread-map", default="", help="spread riêng từng cặp, ví dụ GBPNZD=4,EURNZD=3.5 (thắng --spread-pips)")
    ap.add_argument("--workers", type=int, default=3, help="số luồng tải song song (mặc định 3)")
    ap.add_argument("--params", default="", help="ghi đè ngưỡng, ví dụ min_optional=2 (xem PARAMS trong tps.py)")
    ap.add_argument("--render", action="store_true", help="quét hiện tại: vẽ hình cho ca CÓ TPS, CHỜ PHÁ DOW, ĐÃ QUA vào nhận định/<MÃ>/ (cần matplotlib)")
    ap.add_argument("--keep", type=int, default=None, help="số bộ hình mới nhất giữ lại cho mỗi cặp ở nhận định/<MÃ>/ (mặc định 1; 0 là không dọn)")
    ap.add_argument("--keep-scans", type=int, default=sf.KEEP_SCANS, help="số lượt quét mới nhất còn giữ nến và kết quả chi tiết (mặc định 1; 0 là không dọn)")
    ap.add_argument("--json", action="store_true", help="in kết quả JSON thay vì báo cáo văn bản")
    a = ap.parse_args(argv)
    try:
        pairs = sf.parse_pairs(a.pairs) if a.pairs else list(sf.FX_PAIRS)      # TPS chỉ quét cặp tiền, không quét vàng
        spread_map = sf.parse_spread_map(a.spread_map)
        params = tps.parse_params(a.params)
        tps.merged_params(params)
        if (a.spread_pips is not None and a.spread_pips < 0) or (a.keep is not None and a.keep < 0) or a.keep_scans < 0:
            raise ValueError("--spread-pips, --keep và --keep-scans không được âm")
    except ValueError as exc:
        print("Lỗi:", exc)
        return 2
    err = lambda *x: print(*x, file=sys.stderr)
    if a.backtest:
        signals, meta, report = run_backtest(pairs, a.out_dir, fetch=not a.no_fetch, tz=a.tz, spread=a.spread_pips, spread_map=spread_map,
                                             workers=a.workers, params=params, log=err)
        print(json.dumps({"version": VERSION, "meta": meta, "signals": signals}, ensure_ascii=False, default=str) if a.json else report)
        page = os.path.join(a.out_dir, "index.html")
        err(f"\nĐã ghi vào {os.path.abspath(a.out_dir)}: tps.md, tps.json, tin-hieu.csv" + (", index.html (mở để xem hình)" if os.path.isfile(page) else ""))
        return 0 if meta["pairs"] else 1
    rows, meta, report = run_scan(pairs, a.out_dir, fetch=not a.no_fetch, tz=a.tz, spread=a.spread_pips, spread_map=spread_map, workers=a.workers,
                                  render=a.render, keep=a.keep, params=params, log=err)
    print(json.dumps({"version": VERSION, "meta": meta, "rows": rows}, ensure_ascii=False, indent=1, default=str) if a.json else report)
    err(f"\nĐã ghi vào {os.path.abspath(a.out_dir)}: tps.md, tps.json và thư mục từng cặp.")
    sf.tidy_old_scans(a.out_dir, sorted({r["pair"] for r in rows if r["stage"] != "ERROR"}), a.keep_scans, log=err)
    return 0 if any(r["stage"] != "ERROR" for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
