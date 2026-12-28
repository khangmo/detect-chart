#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scan_tps.py - rà soát danh sách cặp FOREX để tìm mẫu TPS (Thùng Phá Sảnh) theo bộ skill chart-* (từ v1.10).

TPS là tên người dùng đặt cho ca hội tụ hiếm của ba cách vào lệnh (phá cản Dow, phá trendline, vùng giá trị EMA); định nghĩa và các ngưỡng
[ADD] nằm ở tps.py và chart-setup-tps/SKILL.md. Script làm bốn việc, KHÔNG đặt lệnh và KHÔNG đổi quy tắc của scan_fx.py:
  1. tải nến công khai của từng cặp bằng fetch_fx.py (Yahoo Finance, chỉ đọc), cùng cách với scan_fx.py;
  2. dò TPS trên nến 15m đã đóng, lọc theo xu hướng 4h (tps.py);
  3. với cặp có TPS (hoặc đang hình thành), chạy chart_calc.analyze để lấy khung 1h (ATR, quá xa EMA, phân kỳ) rồi lập kế hoạch có điều kiện:
     điểm vào, hai dừng lỗ (sát: sau cực trị lần test; rộng: sau cực trị nhịp hồi), mục tiêu đầu là đỉnh neo (đỉnh trước nhịp hồi), RR sau spread;
  4. ghi tps.md, tps.json, kế hoạch vẽ (tps-ke-hoach.json) và tùy chọn vẽ hình (render_chart.py plan).

    python scan_tps.py --out-dir quet-tps/20261222-1400                      # quét 24 cặp mặc định, múi giờ UTC+7
    python scan_tps.py --pairs EUR/USD,GBP/JPY --out-dir quet-tps/nho         # chỉ vài cặp
    python scan_tps.py --out-dir quet-tps/x --no-fetch                       # dùng lại nến đã tải trong thư mục đó (vd. thư mục của lượt quét scan_fx)
    python scan_tps.py --out-dir quet-tps/x --render                         # vẽ hình kế hoạch TPS (cần matplotlib), lưu vào nhận định/<MÃ>/
    python scan_tps.py --out-dir quet-tps/x --params min_touches=2,leave_atr=0.3     # nới ngưỡng dò (tên tham số: python tps.py detect --help)
    python scan_tps.py --out-dir quet-tps/x --min-stop-atr 0                 # chấp nhận cả dừng lỗ ngắn kiểu TPS (mặc định 1: quy tắc của bộ skill)
    python scan_tps.py selftest                                              # kiểm tra, không cần mạng

Các nhóm kết quả (từ gần điểm vào nhất tới xa nhất):
  CÓ TPS · CÓ KẾ HOẠCH          nến kích hoạt (đóng cửa vượt mức Dow sau lần test lại) vừa đóng cửa, RR sau spread đạt chuẩn, không bị chặn.
  TPS SẮP KÍCH HOẠT            đã phá đường và đang test lại hộp, chờ một nến đóng cửa vượt (thủng) mức Dow.
  THEO DÕI                     đường xu hướng đã đủ điểm chạm và giá đã về VGT (chờ nến phá), hoặc đã phá và chờ quay lại test.
  KÍCH HOẠT NHƯNG KHÔNG VÀO ĐƯỢC   đã kích hoạt nhưng RR chưa đạt chuẩn, dừng lỗ ngắn hơn 1 ATR 1h, quá xa EMA hoặc phân kỳ ngược hướng.
  ĐÃ QUA                       TPS kích hoạt cách đây vài giờ: không đuổi theo.
  KHÔNG CÓ TPS                 4h giữa hai EMA, hoặc 4h có hướng nhưng chưa có đường nào đủ điều kiện (nhóm đông nhất, kết quả bình thường).
Kết quả là kịch bản có điều kiện, không phải lời khuyên đầu tư. TPS rất hiếm và CHƯA có thống kê: bản dò này tìm thấy 6 lần trong 686 ngày-cặp nến 15m đã lưu
(cỡ 0.26 lần mỗi cặp mỗi tháng; số lần của chính dữ liệu đã tải được in trong báo cáo); backtest cơ học của bộ quy tắc chính chưa thấy lợi thế (chart-playbook/references/backtest-summary.md).

Mã thoát: 0 xong · 1 selftest lỗi hoặc không phân tích được cặp nào · 2 đối số sai.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:                      # chạy bằng python -I thì thư mục của script không tự vào sys.path
    sys.path.insert(0, HERE)
import chart_calc as c  # noqa: E402
import scan_fx as sf  # noqa: E402
import tps  # noqa: E402

VERSION = "1.15.1"

STAGE_ORDER = {"READY": 0, "NEAR": 1, "WATCH": 2, "BLOCKED": 3, "PASSED": 4, "OUT": 5, "ERROR": 6}
STAGE_VI = {"READY": "CÓ TPS · CÓ KẾ HOẠCH", "NEAR": "TPS SẮP KÍCH HOẠT", "WATCH": "THEO DÕI",
            "BLOCKED": "KÍCH HOẠT NHƯNG KHÔNG VÀO ĐƯỢC", "PASSED": "ĐÃ QUA (không đuổi)", "OUT": "KHÔNG CÓ TPS", "ERROR": "LỖI DỮ LIỆU"}
PASSED_SHOW_BARS = 16                         # TPS kích hoạt cách nến cuối quá chừng này nến (4 giờ) thì không nêu nữa
BAR_MIN = 15                                  # độ dài nến vào lệnh (phút)
MIN_STOP_ATR = 1.0                            # dừng lỗ từ 1 ATR khung chính (1h), như scan_fx.py và chart-playbook


# ---------------------------------------------------------------- tiện ích

def ago_text(minutes: float) -> str:
    return f"cách đây {minutes:.0f} phút" if minutes < 90 else f"cách đây {minutes / 60.0:.1f} giờ"


def close_local(iso_open: str, tz: float) -> str:
    """Giờ ĐÓNG CỬA (địa phương) của nến 15m có giờ mở UTC `iso_open`, dạng 'dd/mm hh:mm'."""
    d = datetime.strptime(iso_open, "%Y-%m-%d %H:%M") + timedelta(minutes=BAR_MIN, hours=tz)
    return d.strftime("%d/%m %H:%M")


def minutes_since_close(iso_open: str, now):
    if now is None:
        return None
    t = datetime.strptime(iso_open, "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc) + timedelta(minutes=BAR_MIN)
    return max(0.0, (now - t).total_seconds() / 60.0)


def cost_of(res: dict, pair: str, entry: float) -> float:
    """Phí khứ hồi (đơn vị giá) đúng như analyze đã dùng; thiếu thì giả định spread 2 pip của hồ sơ FX."""
    cs = (res or {}).get("costs") or {}
    return c.trade_cost(entry, float(cs.get("fee_pct_side") or 0.0), float(cs.get("spread_pips", 2.0) or 0.0), float(cs.get("pip") or c.pip_size(pair)))


# ---------------------------------------------------------------- điều kiện "không vào" và kế hoạch

def tps_blockers(res: dict, d: int):
    """Điều kiện 'không vào' của playbook áp dụng cho mọi hướng: giá quá xa EMA ở phía thuận (không đuổi) ở khung chính và khung vào, và phân kỳ
    ngược hướng còn hiệu lực ở khung chính. Cố ý KHÔNG dùng điều kiện 'C2 hồi quá 76.4%' của scan_fx.blockers_of: nó tính theo C1 cùng hướng BIAS
    của bộ skill, mà TPS chỉ lọc theo 4h nên hướng có thể khác BIAS."""
    out = []
    for name in ("primary", "entry"):
        fr = (res.get("frames") or {}).get(name) or {}
        dist = fr.get("distance") or {}
        if dist.get("extended") and dist.get("side") == ("ABOVE" if d > 0 else "BELOW"):
            out.append(f"giá quá xa EMA ở khung {sf.TF_VI.get(fr.get('label'), fr.get('label'))} (EMA34 {dist['d34_atr']:+.1f} ATR, "
                       f"EMA89 {dist['d89_atr']:+.1f} ATR): không đuổi, chờ hồi về vùng giá trị")
    against = "bearish_divergence" if d > 0 else "bullish_convergence"
    for dv in ((res.get("frames") or {}).get("primary") or {}).get("divergences") or []:
        if dv.get("type") == against and dv.get("status") == "STANDING":
            out.append("phân kỳ ngược hướng còn hiệu lực ở khung chính" + (" (phân kỳ giảm, không mua mới)" if d > 0 else " (hội tụ tăng, không bán mới)"))
            break
    state_1h = ((res.get("bias") or {}).get("trend_frames") or {}).get("primary_state")
    if state_1h and state_1h != ("UP" if d > 0 else "DOWN"):
        out.append("khung 1h chưa cùng chiều với 4h: vào lệnh trên 15m cần cả 4h, 1h, 15m đồng thuận")
    return out


def plan_options(t: dict, entry_px: float, atr_p: float, cost: float, min_stop_atr: float):
    """Các phương án dừng lỗ của một TPS tại điểm vào `entry_px`: sát (sau cực trị lần test) và rộng (sau cực trị nhịp hồi), mục tiêu đầu là đỉnh neo
    (điểm cuối C1 của nhịp 15m); vượt đỉnh neo mới kéo Fibo extension (chart-fib-extension), nên chưa có mục tiêu xa hơn. Trả về (danh sách, mục tiêu, còn phía
    trước điểm vào). Mỗi phương án: name, stop, atr (khoảng cách tới điểm vào theo ATR 1h), rr (sau phí; None nếu mục tiêu không còn phía trước), ok_atr."""
    d = 1 if t["side"] == "LONG" else -1
    target = t["line"]["anchor"]["price"]
    ahead = (target - entry_px) * d > 0
    opts = []
    for name, key in (("sát", "stop_tight"), ("rộng", "stop_wide")):
        sp = (t.get("levels") or {}).get(key)
        if sp is None or (entry_px - sp) * d <= 0:
            continue
        risk = abs(entry_px - sp)
        rr = c.risk_reward(entry_px, sp, target, cost) if ahead else None
        opts.append({"name": name, "stop": sp, "atr": round(risk / atr_p, 2), "rr": None if rr is None else round(rr, 2),
                     "ok_atr": risk >= min_stop_atr * atr_p})
    if len(opts) == 2 and abs(opts[0]["stop"] - opts[1]["stop"]) < 1e-9:      # hai dừng lỗ trùng giá: gộp một
        opts = [dict(opts[0], name="sát và rộng")]
    return opts, target, ahead


def tps_overlay(t: dict) -> dict:
    """Lớp phủ để vẽ (render_chart.draw_plan, khóa tps): chỉ chép các điểm đã tính, không tính thêm."""
    ov = {"side": t["side"], "state": t["state"], "now_t": t["t_now"],
          "line": {"anchor": t["line"]["anchor"], "touches": t["line"]["touches"], "slope_per_bar": t["line"]["slope_per_bar"]}}
    for k in ("break", "test", "trigger"):
        if t.get(k):
            ov[k] = {"t": t[k]["t"], "ago": t[k]["ago"], "price": t[k]["price"]}
    if t.get("box"):
        ov["box"] = dict(t["box"])
    if t.get("dow_level") is not None:
        ov["dow_level"] = t["dow_level"]
    return ov


def build_spec(pair: str, t: dict, stage: str, entry_px: float, kind: str, opts, target: float, ahead: bool, tz: float, extra, cancel):
    """Kế hoạch để vẽ (render_chart.py plan): chỉ các dừng lỗ cho RR ≥ 1 tới đỉnh neo. Không có phương án nào: cặp THEO DÕI vẫn vẽ dừng lỗ và hướng đi
    (không mục tiêu, không RR); các nhóm khác không vẽ (None, lý do). Trả về (spec, lý do không vẽ)."""
    long_ = t["side"] == "LONG"
    word, side_w = ("vượt", "trên") if long_ else ("thủng", "dưới")
    usable = [o for o in opts if o["rr"] is not None and o["rr"] >= 1.0]
    dow = t.get("dow_level")
    if kind == "close":
        trigger = None
    elif t["state"] == "LINE":
        trigger = f"nến 15m đóng cửa {side_w} cả đường xu hướng lẫn EMA34 (khoảng {sf.fp(pair, entry_px)}), rồi giá quay lại test và hình thành Dow"
    elif t["state"] == "BROKEN":
        trigger = f"giá quay lại hộp test rồi nến 15m đóng cửa {word} mức Dow {sf.fp(pair, dow)}"
    else:
        trigger = f"nến 15m đóng cửa {word} mức Dow {sf.fp(pair, dow)}"
    entry = {"price": entry_px, "kind": kind}
    if trigger:
        entry["trigger"] = trigger
    spec = {"schema": 1, "setup": "TPS", "frame": "entry", "pair": pair, "name": sf.display(pair) + ("" if pair in sf.CALIBRATED else "*"),
            "side": t["side"], "stage": stage, "state": t["state"], "entry": entry, "cancel": cancel, "p1": None, "zone": None,
            "tps": tps_overlay(t), "card_extra": extra}
    if usable and ahead:
        spec["stops"] = [{"name": o["name"], "price": o["stop"], "atr": o["atr"]} for o in usable]
        spec["targets"] = [{"price": target, "basis": "đỉnh neo" if long_ else "đáy neo", "rr": {o["name"]: o["rr"] for o in usable}}]
        spec["main"] = {o["name"]: 0 for o in usable}
        return spec, None
    if stage == "WATCH" and opts:
        spec["stops"] = [{"name": o["name"], "price": o["stop"], "atr": o["atr"]} for o in opts]
        spec["targets"], spec["main"] = [], {}
        spec["no_target"] = ("đỉnh neo " + sf.fp(pair, target) + (" là mục tiêu đầu nhưng RR tới đó chưa đạt 1 sau phí với dừng lỗ nào" if ahead else
                                                                   " đã nằm sau mốc vào") + "; vượt đỉnh neo mới kéo Fibo extension")
        return spec, None
    return None, ("không dừng lỗ nào nằm đúng phía điểm vào" if not opts else
                  "đỉnh neo (mục tiêu đầu) đã nằm sau điểm vào" if not ahead else "RR tới đỉnh neo chưa đạt 1 sau phí với mọi dừng lỗ")


# ---------------------------------------------------------------- xếp loại một cặp (hàm thuần, kiểm bằng selftest)

def classify_tps(pair: str, t: dict, res, now=None, min_stop_atr: float = MIN_STOP_ATR, tz: float = 7.0) -> dict:
    """Xếp loại một cặp từ kết quả tps.detect_pair (t) và analyze (res; None nếu cặp không cần phân tích). Không đặt lệnh."""
    name = sf.display(pair) + ("" if pair in sf.CALIBRATED else "*")
    h4 = t.get("h4") or {}
    trend4 = ("4h: giá trên EMA34 và EMA89" if h4.get("side") == "LONG" else "4h: giá dưới EMA34 và EMA89" if h4.get("side") == "SHORT"
              else "4h: giá giữa hai EMA")
    row = {"pair": pair, "name": name, "stage": "OUT", "side": t.get("side"), "state": t.get("state"), "trend": trend4, "waiting": "", "reason": "",
           "blockers": [], "warnings": [], "info": [], "plan": None, "chart_plan": None, "chart_skip": "", "price": None, "last_time": None,
           "age_hours": None, "headline": "", "pack": None, "tps": None}
    fin = ((res or {}).get("frames") or {}).get("entry") or {}
    row["price"], row["last_time"] = fin.get("last_close"), fin.get("last_close_time")
    st = t.get("state")
    if st in (None, "NONE"):
        row["reason"] = t.get("why") or "không có đường xu hướng nào đủ điều kiện"
        row["headline"] = "KẾT LUẬN: KHÔNG CÓ TPS"
        return row
    if st == "PASSED" and (t.get("trigger") or {}).get("age_bars", 0) > PASSED_SHOW_BARS:
        row["reason"] = "TPS gần nhất kích hoạt cách đây hơn 4 giờ: đã qua, không đuổi"
        row["headline"] = "KẾT LUẬN: KHÔNG CÓ TPS"
        return row
    side = t["side"]
    d = 1 if side == "LONG" else -1
    act = "MUA" if side == "LONG" else "BÁN"
    long_ = side == "LONG"
    word, side_w, inv_w = ("vượt", "trên", "dưới") if long_ else ("thủng", "dưới", "trên")
    row["tps"] = t
    if now is not None and fin.get("last_close_time"):
        off = float(str(res.get("tz", "UTC+0")).replace("UTC", "") or 0)
        t_last = datetime.strptime(fin["last_close_time"], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc) - timedelta(hours=off)
        row["age_hours"] = round((now - t_last).total_seconds() / 3600.0, 2)
    atr_p = ((res or {}).get("frames") or {}).get("primary", {}).get("atr14")
    pack = (res or {}).get("bias") or {}
    if pack:
        row["pack"] = {"bias": pack.get("bias"), "side": pack.get("side"), "reason": sf.reason_out(res) if pack.get("bias") not in ("LONG_ONLY", "SHORT_ONLY") else ""}
        if pack.get("side") != side:
            row["warnings"].append("bộ skill chart-* (4h + 1h) " + (f"nghiêng về phía {'MUA' if pack.get('side') == 'LONG' else 'BÁN'}, ngược với TPS này" if pack.get("side")
                                   else "đang ĐỨNG NGOÀI cặp này (" + row["pack"]["reason"] + ")") + ": TPS chỉ đòi 4h cùng chiều, nên đây là tín hiệu có một khung 4h xác nhận, rủi ro cao hơn")
    bl = tps_blockers(res, d) if res else []
    row["blockers"] = bl
    br, tst, trg = t.get("break") or {}, t.get("test") or {}, t.get("trigger") or {}
    cor = t.get("correction") or {}
    if br.get("spike"):
        row["warnings"].append(f"nến phá dài {br.get('range_atr'):.1f} ATR (thường là tin tức hoặc cú giật): đường bị phá bởi một cú giật chứ không phải lực mua bán đều")
    if cor.get("deep"):
        row["warnings"].append(f"nhịp hồi trước TPS sâu {cor.get('retr', 0) * 100:.0f}% đợt đi trước (trên 76.4%): xu hướng cũ yếu")
    if res is None or not atr_p:
        row["stage"], row["reason"] = "ERROR", "thiếu kết quả phân tích khung 1h để tính kế hoạch"
        return row
    ln = t["line"]
    n_touch = len(ln["touches"])
    box = t.get("box") or {}
    if st in ("TRIGGER", "PASSED"):
        entry_px = fin.get("last_close") if st == "TRIGGER" else None
        if st == "PASSED":
            mins = minutes_since_close(trg["t"], now)
            row["stage"] = "PASSED"
            row["waiting"] = (f"TPS đã kích hoạt lúc {close_local(trg['t'], tz)}" + (f" ({ago_text(mins)})" if mins is not None else "")
                              + f": không đuổi theo; chờ nhịp hồi và TPS kế tiếp (nến kích hoạt đóng cửa {word} mức Dow {sf.fp(pair, t.get('dow_level'))})")
            row["headline"] = f"KẾT LUẬN: TPS {act} · ĐÃ QUA · KHÔNG ĐUỔI"
            return row
        opts, target, ahead = plan_options(t, entry_px, atr_p, cost_of(res, pair, entry_px), min_stop_atr)
        usable = [o for o in opts if o["rr"] is not None and o["rr"] >= 1.0]
        ok = [o for o in usable if o["ok_atr"]]
        mins = minutes_since_close(trg["t"], now)
        ago = f" ({ago_text(mins)})" if mins is not None else ""
        t_first = tst.get("first_t") or tst["t"]
        base = (f"nến 15m đóng cửa lúc {close_local(trg['t'], tz)}{ago} {word} mức Dow {sf.fp(pair, t.get('dow_level'))} sau lần test lại (nến đầu chạm hộp đóng cửa lúc "
                f"{close_local(t_first, tz)}); đã phá đường ({n_touch} điểm chạm) và EMA34 lúc {close_local(br['t'], tz)}")
        extra = [f"TPS: đường {'giảm' if long_ else 'tăng'} {n_touch} điểm chạm → phá đường và vượt EMA34 lúc {close_local(br['t'], tz)} → test lại hộp lúc "
                 f"{close_local(t_first, tz)} → Dow hình thành lúc {close_local(trg['t'], tz)}.",
                 f"Mục tiêu 1 là {'đỉnh' if long_ else 'đáy'} neo {sf.fp(pair, target)}; vượt nó mới kéo Fibo extension từ đầu chu kỳ (chart-fib-extension).",
                 "Dừng lỗ sát (sau cực trị lần test) ngắn hơn 1 ATR 1h: kiểu TPS, nhưng bộ skill coi là dễ bị quét." if any(not o["ok_atr"] for o in opts) else
                 "Cả hai dừng lỗ cách điểm vào từ 1 ATR 1h (đúng quy tắc của bộ skill)."]
        extra += [f"Lưu ý: {w}." for w in row["warnings"]]
        cancel = {"price": box.get("bottom") if long_ else box.get("top"), "text": f"đóng cửa {inv_w} {sf.fp(pair, box.get('bottom') if long_ else box.get('top'))} (thủng hộp test lại)"} \
            if box else None
        if bl:
            row["stage"] = "BLOCKED"
            row["reason"] = row["waiting"] = f"TPS: {base}, nhưng không vào được: " + "; ".join(bl)
        elif not ahead:
            row["stage"] = "BLOCKED"
            row["reason"] = row["waiting"] = (f"TPS: {base}, nhưng giá đã {word} đỉnh neo {sf.fp(pair, target)}: không còn cản phía trước theo cấu trúc 15m; "
                                              f"mục tiêu theo extension của chu kỳ cần dựng riêng (chart-fib-extension)")
        elif not usable:
            row["stage"] = "BLOCKED"
            row["reason"] = row["waiting"] = f"TPS: {base}, nhưng RR tới đỉnh neo chưa đạt 1 sau phí với mọi dừng lỗ: bỏ qua, chờ nhịp hồi kế tiếp"
        elif not ok:
            row["stage"] = "BLOCKED"
            row["reason"] = row["waiting"] = (f"TPS: {base}, nhưng mọi dừng lỗ cho RR ≥ 1 đều cách điểm vào dưới {min_stop_atr:g} ATR khung 1h (dễ bị quét theo quy tắc của "
                                              f"bộ skill); đặt --min-stop-atr 0 nếu bạn chủ ý dùng dừng lỗ ngắn kiểu TPS")
            row["info"] = [f"dừng lỗ {o['name']} {sf.fp(pair, o['stop'])} ({o['atr']} ATR 1h) → đỉnh neo {sf.fp(pair, target)}, RR ≈ {o['rr']}" for o in usable]
        else:
            row["stage"] = "READY"
            row["waiting"] = f"TPS: {base}; RR đạt chuẩn"
            row["plan"] = {"entry": entry_px, "options": [{"name": o["name"], "stop": o["stop"], "atr": o["atr"], "target": target, "rr": o["rr"],
                                                         "basis": "đỉnh neo (điểm cuối C1 của nhịp 15m)", "ok_atr": o["ok_atr"]} for o in usable]}
        if row["stage"] == "READY":
            spec, why = build_spec(pair, t, "READY", entry_px, "close", opts, target, ahead, tz, extra, cancel)
            spec["banner"] = f"KHUNG 15m: CÓ TPS {act} · nến kích hoạt đã đóng cửa · RR đạt chuẩn sau phí · hiếm, chưa có thống kê"
            row["chart_plan"] = spec
        row["headline"] = f"KẾT LUẬN: TPS {act} · " + {"READY": "CÓ KẾ HOẠCH", "BLOCKED": "KHÔNG VÀO ĐƯỢC"}[row["stage"]]
        return row
    # TESTING, BROKEN, LINE: chưa kích hoạt, điểm vào tham khảo là mốc kích hoạt (điểm vào tốt nhất có thể; nến kích hoạt đóng cửa càng xa mốc thì RR càng kém)
    ref = (t.get("levels") or {}).get("entry_ref")
    stage = "NEAR" if st == "TESTING" else "WATCH"
    zone_s = f"{sf.fp(pair, box.get('bottom'))}–{sf.fp(pair, box.get('top'))}" if box else "?"
    dow_s = sf.fp(pair, t.get("dow_level"))
    if st == "TESTING":
        row["waiting"] = (f"TPS: đã phá đường ({n_touch} điểm chạm) và EMA34 lúc {close_local(br['t'], tz)}, đang test lại hộp {zone_s}; chờ một nến 15m đóng cửa "
                          f"{word} mức Dow {dow_s}; hủy nếu đóng cửa {inv_w} {sf.fp(pair, box.get('bottom') if long_ else box.get('top'))} (thủng hộp)")
    elif st == "BROKEN":
        row["waiting"] = (f"TPS: đã phá đường ({n_touch} điểm chạm) và EMA34 lúc {close_local(br['t'], tz)}; chờ giá quay lại hộp {zone_s} và giữ được, "
                          f"rồi một nến 15m đóng cửa {word} mức Dow {dow_s}")
    else:
        row["waiting"] = (f"TPS: đường xu hướng {'giảm' if long_ else 'tăng'} có {n_touch} điểm chạm, giá đã về vùng giá trị (EMA34) và hội tụ với đường; chờ một nến 15m "
                          f"đóng cửa {side_w} cả đường lẫn EMA34 (khoảng {sf.fp(pair, ref)}), rồi test lại và hình thành Dow")
    row["stage"] = stage
    if res and ref is not None:
        opts, target, ahead = plan_options(t, ref, atr_p, cost_of(res, pair, ref), min_stop_atr)
        if bl:
            row["chart_skip"] = "hiện đang bị chặn bởi: " + "; ".join(bl)
            row["waiting"] += " · hiện đang bị chặn bởi: " + "; ".join(bl)
        else:
            usable = [o for o in opts if o["rr"] is not None and o["rr"] >= 1.0]
            extra = [f"Mục tiêu 1 là {'đỉnh' if long_ else 'đáy'} neo {sf.fp(pair, target)}; vượt nó mới kéo Fibo extension (chart-fib-extension). "
                     f"RR trên hình là RR tối đa (nến kích hoạt đóng cửa càng xa mốc vào thì RR càng kém)."]
            if usable and not any(o["ok_atr"] for o in usable):
                extra.append(f"Chưa dừng lỗ nào từ {min_stop_atr:g} ATR 1h cho RR ≥ 1: nếu kích hoạt đúng mốc này thì bị chặn theo quy tắc của bộ skill.")
            extra += [f"Lưu ý: {w}." for w in row["warnings"]]
            cancel = ({"price": box.get("bottom") if long_ else box.get("top"), "text": f"đóng cửa {inv_w} {sf.fp(pair, box.get('bottom') if long_ else box.get('top'))} (thủng hộp test lại)"}
                      if box else {"price": cor.get("extreme"), "text": f"đóng cửa {inv_w} {sf.fp(pair, cor.get('extreme'))} (cực trị nhịp hồi: đường mất ý nghĩa)"})
            spec, why = build_spec(pair, t, stage, ref, "ref", opts, target, ahead, tz, extra, cancel)
            if spec:
                row["chart_plan"] = spec
            else:
                row["chart_skip"] = "dù nến kích hoạt đóng cửa đúng mốc (điểm vào tốt nhất có thể) cũng không có kế hoạch vẽ được: " + why
    row["headline"] = f"KẾT LUẬN: TPS {act} · " + {"NEAR": "SẮP KÍCH HOẠT", "WATCH": "THEO DÕI"}[stage] + " · CHỜ"
    return row


# ---------------------------------------------------------------- báo cáo

def _plan_lines(pair: str, plan: dict):
    out = [f"giá hiện tại (đóng cửa nến 15m cuối) ≈ {sf.fp(pair, plan['entry'])}; vào ở giá đóng cửa của nến kích hoạt hoặc giá mở cửa nến kế"]
    for o in plan["options"]:
        out.append(f"dừng lỗ {o['name']} {sf.fp(pair, o['stop'])} ({o['atr']} ATR 1h" + ("" if o["ok_atr"] else ", dưới 1 ATR: kiểu TPS ngắn, dễ bị quét")
                   + f") → mục tiêu 1 {sf.fp(pair, o['target'])} ({o['basis']}), RR ≈ {o['rr']} sau phí giả định")
    return out


def _ref_lines(pair: str, cp: dict):
    e = cp["entry"]
    out = ["mốc vào ≈ " + sf.fp(pair, e["price"]) + " (mốc kích hoạt, chưa phải điểm vào)"]
    for o in cp["stops"]:
        if cp["targets"]:
            t0 = cp["targets"][0]
            out.append(f"dừng lỗ {o['name']} {sf.fp(pair, o['price'])} ({o['atr']} ATR 1h) → mục tiêu 1 {sf.fp(pair, t0['price'])}, RR tối đa ≈ {t0['rr'].get(o['name'])}")
        else:
            out.append(f"dừng lỗ {o['name']} {sf.fp(pair, o['price'])} ({o['atr']} ATR 1h)")
    if not cp["targets"]:
        out.append(f"chưa có mục tiêu hợp lệ ({cp.get('no_target')}) nên không có RR")
    return out


def build_report(rows, meta) -> str:
    L = []
    n = len(rows)
    L.append(f"# Rà soát TPS (Thùng Phá Sảnh) · {n} cặp · nến đã đóng đến {meta['data_until']} ({meta['tz']}) · 4h lọc xu hướng, 15m dò mẫu")
    L.append(f"Nguồn: Yahoo Finance (nến dựng lại, không có khối lượng, có thể lệch vài pip so với sàn của bạn). Spread giả định: {meta['spread_text']}. "
             f"Thời điểm quét: {meta['generated']}. Dừng lỗ từ {meta['min_stop_atr']:g} ATR khung 1h.")
    cnt = {k: sum(1 for r in rows if r["stage"] == k) for k in STAGE_ORDER}
    L.append("")
    L.append("**Tóm tắt:** " + " · ".join(f"{STAGE_VI[k]} {cnt[k]}" for k in STAGE_ORDER if cnt[k] or k not in ("ERROR",)))
    if meta.get("history"):
        h = meta["history"]
        L.append("")
        L.append(f"**Mức hiếm của TPS (cùng bộ dò, chỉ dùng dữ liệu tới từng nến):** {h['events']} lần kích hoạt trong {h['days']} ngày dữ liệu 15m của {h['pairs']} cặp "
                 f"(khoảng {h['per_pair_month']:.1f} lần mỗi cặp mỗi tháng). Vì vậy \"không cặp nào có TPS\" là kết quả bình thường, và ca nào có cũng chưa có thống kê "
                 f"cho thấy nó thắng nhiều hơn vào ngẫu nhiên.")
    if meta.get("stale"):
        L.append("")
        L.append(f"> **DỮ LIỆU CŨ:** nến 15m cuối của {meta['stale']} cặp đóng cửa cách đây hơn {sf.STALE_HOURS:g} giờ (thường là thị trường đóng cửa cuối tuần, hoặc nguồn "
                 f"dữ liệu chậm). Kết quả chỉ phản ánh lần đóng cửa gần nhất: quét lại khi thị trường mở và trước khi quyết định.")
    if sf.lag_line(rows):
        L += ["", sf.lag_line(rows)]
    by = {k: [r for r in rows if r["stage"] == k] for k in STAGE_ORDER}

    def head(r):
        return f"- **{r['name']} · {'MUA' if r['side'] == 'LONG' else 'BÁN'}** · {r['trend']}"
    if by["READY"]:
        L.append("")
        L.append(f"## {STAGE_VI['READY']} ({len(by['READY'])})")
        for r in by["READY"]:
            L.append(head(r))
            L.append(f"  - {r['waiting']}")
            for ln in _plan_lines(r["pair"], r["plan"]):
                L.append(f"  - {ln}")
            if r.get("plan_image"):
                L.append(f"  - hình kế hoạch (đường xu hướng, hộp test lại, mức Dow, điểm vào, dừng lỗ, mục tiêu): {r['plan_image']}")
            if r.get("overview_image"):
                L.append(f"  - hình đủ yếu tố (thêm Down, Fibo hồi, Fibo mở rộng; chỉ để xem, không lọc thêm): {r['overview_image']}")
            for w in r["warnings"]:
                L.append(f"  - lưu ý: {w}")
            if r.get("age_hours") is not None and r["age_hours"] > sf.STALE_HOURS:
                L.append(f"  - lưu ý: nến cuối đóng cửa cách đây {r['age_hours']:.1f} giờ (dữ liệu cũ)")
    for key, intro in (("NEAR", "**Kế hoạch tham khảo** (mốc kích hoạt là điểm vào tốt nhất có thể: nến kích hoạt đóng cửa càng xa mốc thì RR càng kém; chưa phải điểm vào, "
                                "chỉ vào khi nến đã đóng cửa kích hoạt):"),
                       ("WATCH", "**Kế hoạch tham khảo của nhóm THEO DÕI** (còn nhiều bước chờ nên mốc vào và dừng lỗ dịch theo giá và EMA; không phải điểm vào):")):
        if not by[key]:
            continue
        L.append("")
        L.append(f"## {STAGE_VI[key]} ({len(by[key])})")
        L.append("| Cặp | Hướng | Xu hướng 4h | Đang chờ |")
        L.append("|---|---|---|---|")
        for r in by[key]:
            L.append(f"| {r['name']} | {'MUA' if r['side'] == 'LONG' else 'BÁN'} | {r['trend']} | {r['waiting']} |")
        L.append("")
        L.append(intro)
        for r in by[key]:
            h = f"- {r['name']} · {'MUA' if r['side'] == 'LONG' else 'BÁN'}: "
            if r.get("chart_plan"):
                L.append(h + "; ".join(_ref_lines(r["pair"], r["chart_plan"])) + (f" · hình: {r['plan_image']}" if r.get("plan_image") else "")
                         + (f" · đủ yếu tố: {r['overview_image']}" if r.get("overview_image") else ""))
            else:
                L.append(h + "không vẽ kế hoạch vì " + (r.get("chart_skip") or "không dựng được kế hoạch")
                         + (f" · hình đủ yếu tố (chỉ để xem): {r['overview_image']}" if r.get("overview_image") else ""))
            for w in r["warnings"]:
                L.append(f"  - lưu ý: {w}")
    if by["BLOCKED"]:
        L.append("")
        L.append(f"## {STAGE_VI['BLOCKED']} ({len(by['BLOCKED'])})")
        for r in by["BLOCKED"]:
            L.append(head(r))
            L.append(f"  - {r['reason'] or r['waiting']}")
            if r.get("overview_image"):
                L.append(f"  - hình đủ yếu tố (chỉ để xem): {r['overview_image']}")
            for ln in r.get("info") or []:
                L.append(f"  - tham khảo: {ln}")
            for w in r["warnings"]:
                L.append(f"  - lưu ý: {w}")
    if by["PASSED"]:
        L.append("")
        L.append(f"## {STAGE_VI['PASSED']} ({len(by['PASSED'])})")
        for r in by["PASSED"]:
            L.append(head(r) + f": {r['waiting']}")
    h1_rows = [r for r in rows if r.get("h1_tps")]
    if h1_rows:
        L.append("")
        L.append(f"## TPS trên khung 1h ({len(h1_rows)}): chỉ nêu trạng thái, chưa dựng kế hoạch (hình đủ yếu tố chỉ để xem)")
        L.extend(f"- {r['h1_tps']}" + (f" · hình: {r['h1_overview_image']}" if r.get("h1_overview_image") else "") for r in h1_rows)
    if by["ERROR"]:
        L.append("")
        L.append(f"## {STAGE_VI['ERROR']} ({len(by['ERROR'])})")
        for r in by["ERROR"]:
            L.append(f"- {r['name']}: {r['reason']}")
        L.append("Cặp lỗi chưa được đọc: tải lại, hoặc nhờ người dùng xuất CSV nến 15m, 1h, 4h của cặp đó từ nền tảng của họ.")
    if by["OUT"]:
        L.append("")
        L.append(f"## {STAGE_VI['OUT']} ({len(by['OUT'])})")
        groups = {}
        for r in by["OUT"]:
            key = "4h giữa hai EMA (không xét)" if (r.get("tps") is None and "giữa hai EMA" in r["trend"]) else (r["reason"] or "không có đường nào đủ điều kiện")
            groups.setdefault(key, []).append(r["name"])
        for key, names in sorted(groups.items(), key=lambda kv: -len(kv[1])):
            L.append(f"- {key}: {', '.join(names)}")
    ex = sf.exposure_lines([dict(r, stage=r["stage"]) for r in rows if r["stage"] in ("READY", "NEAR")])
    if ex:
        L.append("")
        L.append("## Trùng đồng tiền (CÓ TPS và TPS SẮP KÍCH HOẠT)")
        for e in ex:
            L.append(f"- {e}")
        L.append("Các cặp chung một đồng tiền cùng hướng là gần như một ý tưởng: đừng cộng rủi ro từng lệnh vượt hạn mức ngày/tháng (`chart-risk-plan`).")
    L.append("")
    L.append("## Lưu ý")
    L.append("- Mỗi nhóm là KỊCH BẢN có điều kiện, không phải lời khuyên đầu tư và không phải lệnh. Định nghĩa TPS và mọi ngưỡng là [ADD], suy từ mô tả bằng lời và tám ảnh ví "
             "dụ của người dùng (chưa có tài liệu viết, chưa hiệu chỉnh, chưa backtest); xem `chart-setup-tps`. Muốn biết vì sao một cặp không có TPS: `python tps.py explain --dir THƯ_MỤC_CẶP`.")
    L.append("- Quét nhiều cặp cùng lúc càng dễ gặp tín hiệu do ngẫu nhiên. Backtest cơ học của bộ quy tắc chính chưa thấy lợi thế (`chart-playbook/references/backtest-summary.md`).")
    if any(r["pair"] not in sf.CALIBRATED for r in rows):
        L.append("- Dấu * = cặp chéo ngoài mẫu hiệu chỉnh của hồ sơ FX (9 cặp: EUR/USD, GBP/USD, USD/JPY, AUD/USD, USD/CAD, USD/CHF, NZD/USD, EUR/JPY, GBP/JPY).")
    L.append("- RR đã trừ spread giả định; cặp chéo thường có spread rộng hơn, hãy đặt spread thật của sàn (`--spread-pips`, `--spread-map`) rồi quét lại trước khi tin RR. "
             "Mục tiêu 1 là đỉnh neo; chưa có mục tiêu xa hơn vì Fibo extension chỉ kéo sau khi giá phá đỉnh neo.")
    L.append("- Chưa xét: lịch tin tức và quyết định lãi suất, swap, trượt giá, ký quỹ. Nếu một cặp vừa dính 3 lệnh dừng lỗ liên tiếp thì bỏ qua cặp đó (nghỉ) dù bảng ghi gì (`chart-risk-plan`).")
    return "\n".join(L)


# ---------------------------------------------------------------- chạy cả lượt quét

def history_stats(frames_by_pair, P):
    """Số lần TPS kích hoạt (nến kích hoạt đầu tiên, chỉ dùng dữ liệu tới nến đó) trong toàn bộ nến 15m đã tải của các cặp."""
    events, first, last = 0, None, None
    pairs = 0
    for pair, (m15, h4) in frames_by_pair.items():
        ev, _seen = tps.history(m15, h4, P)
        events += len(ev)
        pairs += 1
        ts = tps.raw_times(m15)
        if ts:
            first = ts[0] if first is None or ts[0] < first else first
            last = ts[-1] if last is None or ts[-1] > last else last
    if not pairs or first is None:
        return None
    days = max(1, (last - first).days)
    return {"events": events, "days": days, "pairs": pairs, "per_pair_month": events / pairs / days * 30.0}


def run_scan(pairs, out_dir, fetch=True, market="margin", tz=7.0, spread=None, spread_map=None, workers=3, render=False, full=False, now=None, log=print,
             keep=None, params=None, min_stop_atr=MIN_STOP_ATR, history=True):
    os.makedirs(out_dir, exist_ok=True)
    spread_map = spread_map or {}
    now = now or datetime.now(timezone.utc)
    P = tps.merged_params(params)
    fetch_msgs = {}
    if fetch:
        log(f"Tải nến {len(pairs)} cặp từ Yahoo Finance (GET công khai, {workers} luồng)...")
        with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
            for pair, (ok, msg) in zip(pairs, pool.map(lambda p: sf.fetch_pair(p, out_dir), pairs)):
                fetch_msgs[pair] = (ok, msg)
                if not ok:
                    log(f"  {pair}: LỖI tải: {msg}")
    rows, frames_by_pair = [], {}
    for pair in pairs:
        pdir = os.path.join(out_dir, pair)
        err = {"pair": pair, "name": sf.display(pair), "stage": "ERROR", "side": None, "waiting": "", "trend": "", "blockers": [], "warnings": [], "plan": None}
        try:
            sf.drop_old_plan(pdir, "tps-ke-hoach.json")
            sf.drop_old_plan(pdir, "du-yeu-to.png")
            sf.drop_old_plan(pdir, "du-yeu-to-1h.png")
            if fetch and not fetch_msgs.get(pair, (False, ""))[0]:
                rows.append(dict(err, reason="không tải được nến: " + fetch_msgs[pair][1]))
                continue
            m15, h4 = tps.load_pair_frames(pdir)
            frames_by_pair[pair] = (m15, h4)
            t = tps.detect_pair(m15, h4, P)
            res = None
            ov = {}
            sp = spread_map.get(pair, spread)
            if sp is not None:
                ov["spread_pips"] = sp
            if t["state"] not in ("NONE",):
                res, note, _frames = sf.analyze_pair(pair, pdir, market, tz, ov)
                a_json = os.path.join(pdir, "a.json")
                with open(a_json, "w", encoding="utf-8") as fh:
                    json.dump(res, fh, ensure_ascii=False, indent=1, default=str)
                with open(os.path.join(pdir, "bao-cao.txt"), "w", encoding="utf-8") as fh:
                    fh.write(c.format_report(res) + "\n")
            row = classify_tps(pair, t, res, now, min_stop_atr, tz)
            if row["last_time"] is None:                      # cặp không cần phân tích (không có TPS): lấy giờ nến cuối từ chính dữ liệu 15m
                last = tps.raw_times(m15)[-1] + timedelta(minutes=BAR_MIN)
                row["last_time"] = (last + timedelta(hours=tz)).strftime("%Y-%m-%d %H:%M")
                row["age_hours"] = round((now - last).total_seconds() / 3600.0, 2)
            row["frame_lag"] = "; ".join(g["text"] for g in tps.pair_lags(m15, h4, tz))
            if os.path.isfile(os.path.join(pdir, "h1.csv")):        # TPS ngay trên 1h (vào ở 1h: không xét 15m)
                h1, _h4 = tps.load_pair_frames(pdir, "h1")
                t1 = tps.detect_pair(h1, h4, P)
                if t1["state"] in ("TRIGGER", "TESTING", "BROKEN", "LINE"):
                    row["h1_tps"] = tps.describe(t1, tz, row["name"])
                    row["h1_side"] = t1["side"]
            row["files"] = {"dir": pdir}
            if res is not None:
                row["files"].update(analysis=os.path.join(pdir, "a.json"), report=os.path.join(pdir, "bao-cao.txt"))
            if row.get("chart_plan"):
                row["files"]["plan"] = os.path.join(pdir, "tps-ke-hoach.json")
                with open(row["files"]["plan"], "w", encoding="utf-8") as fh:
                    json.dump(row["chart_plan"], fh, ensure_ascii=False, indent=1, default=str)
        except Exception as exc:                              # noqa: BLE001  - một cặp lỗi không được làm sập cả lượt quét
            row = dict(err, reason=f"không phân tích được: {type(exc).__name__}: {exc}")
        rows.append(row)
    ok_rows = [r for r in rows if r["stage"] != "ERROR"]
    times = sorted(r["last_time"] for r in ok_rows if r.get("last_time"))
    stale = sum(1 for r in ok_rows if r.get("age_hours") is not None and r["age_hours"] > sf.STALE_HOURS)
    sp_used = sorted({spread_map.get(p, spread) for p in pairs}, key=lambda x: (x is None, x))
    spread_text = ", ".join("2 pip mặc định" if s is None else f"{s:g} pip" for s in sp_used) + " khứ hồi"
    meta = {"data_until": times[-1] if times else "?", "tz": f"UTC{tz:+g}", "market": market, "stale": stale, "spread_text": spread_text,
            "generated": now.astimezone(timezone(timedelta(hours=tz))).strftime("%Y-%m-%d %H:%M"), "min_stop_atr": min_stop_atr,
            "downloaded": sorted(sf.downloaded_pairs(out_dir) | {p for p, (ok, _msg) in fetch_msgs.items() if ok}),
            "history": history_stats(frames_by_pair, P) if history else None}
    rows.sort(key=lambda r: (STAGE_ORDER[r["stage"]], pairs.index(r["pair"])))
    if render:
        render_rows(rows, out_dir, log, full, keep, tz)
    report = build_report(rows, meta)
    with open(os.path.join(out_dir, "tps.md"), "w", encoding="utf-8") as fh:
        fh.write(report + "\n")
    with open(os.path.join(out_dir, "tps.json"), "w", encoding="utf-8") as fh:
        json.dump({"version": VERSION, "meta": meta, "params": P, "rows": rows}, fh, ensure_ascii=False, indent=1, default=str)
    return rows, meta, report


def render_overview(r, frame, side, name, tz, log):
    """Hình đủ yếu tố (bộ đo chung, quet_ky_thuat.py tps-hinh): chỉ để xem, không lọc thêm và không có điểm vào. Trả về đường dẫn hoặc None."""
    out = os.path.join(r["files"]["dir"], name)
    cmd = [sys.executable, "-B", "-I", os.path.join(HERE, "quet_ky_thuat.py"), "tps-hinh", "--dir", r["files"]["dir"], "--pair", r["pair"],
           "--side", side, "--frame", frame, "--out", out, "--tz", str(tz)]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    ok = p.returncode == 0
    log(f"  {r['name']}: " + (f"hình đủ yếu tố {frame}" if ok else f"không vẽ được hình đủ yếu tố {frame}: {(p.stderr or '').strip()[-160:]}"))
    return os.path.abspath(out) if ok else None


def render_rows(rows, out_dir, log=print, full=False, keep=None, tz=7.0):
    """Vẽ bằng render_chart.py (cần matplotlib): hình kế hoạch TPS cho cặp CÓ TPS, SẮP KÍCH HOẠT và THEO DÕI có kế hoạch vẽ được; --full thêm ba hình khung
    của bộ skill cho cặp CÓ TPS."""
    for r in rows:                                           # hình đủ yếu tố cho mọi ca còn đáng xem, kể cả ca bị chặn và ca 1h
        if "files" not in r:
            continue
        if r["stage"] in ("READY", "NEAR", "WATCH", "BLOCKED") and r.get("side"):
            r["overview_image"] = render_overview(r, "15m", r["side"], "du-yeu-to.png", tz, log)
        if r.get("h1_side"):
            r["h1_overview_image"] = render_overview(r, "1h", r["h1_side"], "du-yeu-to-1h.png", tz, log)
    for r in rows:
        if r["stage"] not in ("READY", "NEAR", "WATCH") or "files" not in r or not r.get("chart_plan"):
            continue
        cmd = [sys.executable, "-B", "-I", os.path.join(HERE, "render_chart.py"), "plan", "--spec", r["files"]["plan"],
               "--analysis", r["files"]["analysis"], "--dir", r["files"]["dir"], *sf.keep_args(keep)]
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
        if p.returncode == 3:
            log("Không vẽ được hình: Python đang dùng không có matplotlib (python -m pip install matplotlib, nên dùng môi trường ảo).")
            return
        pngs = [ln.strip() for ln in (p.stdout or "").splitlines() if ln.strip().lower().endswith(".png")]
        r["plan_image"] = pngs[0] if (p.returncode == 0 and pngs) else None
        log(f"  {r['name']}: " + ("hình kế hoạch TPS" if r["plan_image"] else f"lỗi vẽ hình kế hoạch (mã {p.returncode}): {(p.stderr or '').strip()[-160:]}"))
        if full and r["stage"] == "READY":
            cmd = [sys.executable, "-B", "-I", os.path.join(HERE, "render_chart.py"), "auto", "--analysis", r["files"]["analysis"],
                   "--dir", r["files"]["dir"], "--headline", r["headline"], *sf.keep_args(keep)]
            p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
            r["images"] = [ln.strip() for ln in (p.stdout or "").splitlines() if ln.strip().lower().endswith(".png")]
            log(f"  {r['name']}: " + (f"{len(r['images'])} hình khung" if p.returncode == 0 else f"lỗi vẽ hình khung (mã {p.returncode})"))


# ---------------------------------------------------------------- tự kiểm tra (không cần mạng)

def _fake_res_for(t: dict, atr_1h: float = 0.20, **kw) -> dict:
    """Kết quả analyze tối thiểu cho classify_tps (dựa trên sf._fake_res): khung chính 1h có ATR atr_1h, khung vào 15m có giá đóng cửa cuối là giá nến kích hoạt."""
    res = sf._fake_res()
    res["frames"]["primary"].update(atr14=atr_1h)
    if t.get("side") == "SHORT":                              # 1h cùng chiều với TPS, như dữ liệu thật khi cả ba khung đồng thuận
        res["bias"]["trend_frames"].update(primary_state="DOWN")
    last = (t.get("levels") or {}).get("entry") or (t.get("levels") or {}).get("entry_ref") or 1.0
    res["frames"]["entry"].update(last_close=last, last_close_time="2026-11-03 15:00", atr14=0.07)
    res["costs"] = {"fee_pct_side": 0.0, "spread_pips": 2.0, "pip": 0.01}
    res["tz"] = "UTC+7"
    for k, v in kw.items():
        res[k] = v
    return res


def selftest() -> int:
    import shutil
    fails = 0

    def check(name, cond, extra=""):
        nonlocal fails
        print(("OK   " if cond else "FAIL ") + name + ("" if cond else f"  [{extra}]"))
        fails += 0 if cond else 1

    fx = os.path.normpath(tps.FIXTURE)
    if not os.path.isfile(os.path.join(fx, "m15.csv")):
        print("BỎ QUA: không thấy dữ liệu mẫu chart-setup-tps/evals/eurjpy-tps-from-real-candles/files, không chạy selftest của scan_tps.")
        return 0
    import render_chart as rc
    m15, h4 = tps.load_pair_frames(fx)
    P = tps.merged_params()
    i0 = tps.FIXTURE_TRIGGER
    now = datetime(2026, 11, 3, 8, 1, tzinfo=timezone.utc)                 # 15:01 UTC+7, một phút sau nến kích hoạt đóng cửa (15:00)
    at = lambda k: tps.detect_pair(m15, h4, P, i_now=i0 + k)              # noqa: E731
    t_trig, t_test, t_line = at(0), at(-1), at(-4)
    t_pass = dict(t_trig, state="PASSED", trigger=dict(t_trig["trigger"], age_bars=3))      # dữ liệu mẫu kết thúc ở nến kích hoạt: TPS "đã qua" dựng bằng cách đổi tuổi
    t_short = tps.detect_pair(tps.mirror_frame(m15), tps.mirror_frame(h4), P, i_now=i0)
    check("dữ liệu mẫu cho đủ các trạng thái", [t["state"] for t in (t_trig, t_test, t_line, t_short)] == ["TRIGGER", "TESTING", "LINE", "TRIGGER"],
          str([t["state"] for t in (t_trig, t_test, t_line, t_short)]))
    # --- CÓ TPS · CÓ KẾ HOẠCH
    r = classify_tps("EURJPY", t_trig, _fake_res_for(t_trig), now)
    pl = r["plan"] or {}
    names = [o["name"] for o in pl.get("options", [])]
    cost = 0.02
    entry = pl.get("entry")
    rr_w = c.risk_reward(entry, t_trig["levels"]["stop_wide"], t_trig["line"]["anchor"]["price"], cost)
    check("nến kích hoạt, dừng lỗ rộng từ 1 ATR 1h, RR tới đỉnh neo ≥ 1 sau spread -> CÓ TPS · CÓ KẾ HOẠCH",
          r["stage"] == "READY" and "rộng" in names and abs([o for o in pl["options"] if o["name"] == "rộng"][0]["rr"] - rr_w) < 0.006 and rr_w >= 1.0, f"{r['stage']} {names} {rr_w}")
    check("dừng lỗ sát dưới 1 ATR 1h vẫn nêu (kiểu TPS) nhưng đánh dấu không đạt chuẩn của bộ skill", any(o["name"] == "sát" and not o["ok_atr"] for o in pl["options"])
          and "dễ bị quét" in " ".join(_plan_lines("EURJPY", pl)), str(pl))
    cp = r["chart_plan"] or {}
    check("kế hoạch vẽ: setup TPS, khung 15m, lớp phủ tps, hợp lệ với render_chart.validate_plan",
          cp.get("setup") == "TPS" and cp.get("frame") == "entry" and cp.get("tps", {}).get("line") and rc.validate_plan(cp) == [], str(rc.validate_plan(cp)))
    check("hình TPS: mục tiêu 1 là đỉnh neo, mọi dừng lỗ nằm dưới điểm vào (MUA)", cp["targets"][0]["price"] == t_trig["line"]["anchor"]["price"]
          and all(s["price"] < cp["entry"]["price"] for s in cp["stops"]) and cp["entry"]["kind"] == "close")
    check("tuổi nến kích hoạt được nêu (1 phút)", "cách đây 1 phút" in r["waiting"], r["waiting"])
    check("bộ skill chính cùng hướng thì không có cảnh báo ngược hướng", not any("ĐỨNG NGOÀI" in w or "ngược với TPS" in w for w in r["warnings"]), str(r["warnings"]))
    rr_stand = _fake_res_for(t_trig)
    rr_stand["bias"].update(bias="STAND_ASIDE", side=None)
    rr_stand["bias"]["trend_frames"].update(agreement="CONFLICT", context_state="DOWN")
    r2 = classify_tps("EURJPY", t_trig, rr_stand, now)
    check("bộ skill chính đứng ngoài: vẫn CÓ TPS nhưng có cảnh báo 'ĐỨNG NGOÀI' (TPS chỉ đòi 4h)", r2["stage"] == "READY" and any("ĐỨNG NGOÀI" in w for w in r2["warnings"]), str(r2["warnings"]))
    # --- bị chặn
    gx = _fake_res_for(t_trig)
    gx["frames"]["entry"]["distance"] = {"d34_atr": 4.5, "d89_atr": 6.5, "extended": True, "side": "ABOVE"}
    rb = classify_tps("EURJPY", t_trig, gx, now)
    check("quá xa EMA cùng phía lệnh MUA -> KHÔNG VÀO ĐƯỢC, không vẽ kế hoạch", rb["stage"] == "BLOCKED" and "quá xa EMA" in rb["reason"] and rb["chart_plan"] is None, rb["reason"])
    gx["frames"]["entry"]["distance"] = {"d34_atr": -4.5, "d89_atr": -6.5, "extended": True, "side": "BELOW"}
    check("quá xa EMA ở phía ngược lệnh thì không chặn", classify_tps("EURJPY", t_trig, gx, now)["stage"] == "READY")
    gd = _fake_res_for(t_trig)
    gd["frames"]["primary"]["divergences"] = [{"type": "bearish_divergence", "status": "STANDING"}]
    stage_standing = classify_tps("EURJPY", t_trig, gd, now)["stage"]
    gd["frames"]["primary"]["divergences"] = [{"type": "bearish_divergence", "status": "FAILED"}]
    check("phân kỳ giảm còn hiệu lực chặn lệnh MUA; đã thất bại thì không chặn", stage_standing == "BLOCKED" and classify_tps("EURJPY", t_trig, gd, now)["stage"] == "READY",
          stage_standing)
    gc = _fake_res_for(t_trig)
    gc["frames"]["primary"]["depth_robustness"] = {"class_used": "REVERSAL_RISK"}
    check("điều kiện C2 hồi quá 76.4% của scan_fx KHÔNG áp cho TPS (hướng TPS chỉ lấy từ 4h)", classify_tps("EURJPY", t_trig, gc, now)["stage"] == "READY")
    rt = classify_tps("EURJPY", t_trig, _fake_res_for(t_trig, atr_1h=1.0), now)
    check("mọi dừng lỗ dưới 1 ATR 1h -> KHÔNG VÀO ĐƯỢC, vẫn nêu RR của dừng lỗ ngắn để tham khảo", rt["stage"] == "BLOCKED" and "dưới 1 ATR" in rt["reason"] and len(rt["info"]) >= 1, rt["reason"])
    check("--min-stop-atr 0 chấp nhận dừng lỗ ngắn kiểu TPS", classify_tps("EURJPY", t_trig, _fake_res_for(t_trig, atr_1h=1.0), now, min_stop_atr=0.0)["stage"] == "READY")
    far = dict(t_trig, levels=dict(t_trig["levels"], stop_tight=t_trig["levels"]["entry"] - 0.5, stop_wide=t_trig["levels"]["entry"] - 0.5))
    check("RR tới đỉnh neo < 1 sau phí với mọi dừng lỗ -> KHÔNG VÀO ĐƯỢC", classify_tps("EURJPY", far, _fake_res_for(far), now)["stage"] == "BLOCKED"
          and "RR" in classify_tps("EURJPY", far, _fake_res_for(far), now)["reason"])
    over = dict(t_trig, line=dict(t_trig["line"], anchor=dict(t_trig["line"]["anchor"], price=t_trig["levels"]["entry"] - 0.05)))
    check("giá đã vượt đỉnh neo -> KHÔNG VÀO ĐƯỢC (chưa dựng extension cho tới khi có kế hoạch riêng)", classify_tps("EURJPY", over, _fake_res_for(over), now)["stage"] == "BLOCKED"
          and "đỉnh neo" in classify_tps("EURJPY", over, _fake_res_for(over), now)["reason"])
    # --- SHORT (gương)
    rsx = classify_tps("EURJPY", t_short, _fake_res_for(t_short), now)
    cps = rsx["chart_plan"] or {}
    check("lật gương: CÓ TPS phía BÁN, dừng lỗ nằm trên điểm vào, mục tiêu là đáy neo phía dưới, kế hoạch vẽ hợp lệ",
          rsx["stage"] == "READY" and cps and all(s["price"] > cps["entry"]["price"] for s in cps["stops"]) and cps["targets"][0]["price"] < cps["entry"]["price"]
          and rc.validate_plan(cps) == [] and cps["side"] == "SHORT", str(rsx["stage"]) + str(rc.validate_plan(cps) if cps else ""))
    # --- chưa kích hoạt
    rn = classify_tps("EURJPY", t_test, _fake_res_for(t_test), now)
    cpn = rn["chart_plan"] or {}
    check("đang test lại hộp -> TPS SẮP KÍCH HOẠT, kế hoạch tham khảo tại mức Dow (kind ref), mốc hủy là đáy hộp",
          rn["stage"] == "NEAR" and cpn.get("entry", {}).get("kind") == "ref" and cpn["entry"]["price"] == t_test["dow_level"] and rc.validate_plan(cpn) == []
          and cpn["cancel"]["price"] == t_test["box"]["bottom"] and "mức Dow" in rn["waiting"], rn["waiting"])
    gt = _fake_res_for(t_test)
    gt["frames"]["entry"]["distance"] = {"d34_atr": 4.5, "d89_atr": 6.5, "extended": True, "side": "ABOVE"}
    check("SẮP KÍCH HOẠT nhưng lúc này kích hoạt cũng bị chặn -> không vẽ, nêu lý do", classify_tps("EURJPY", t_test, gt, now)["chart_skip"].startswith("hiện đang bị chặn"))
    rw = classify_tps("EURJPY", t_line, _fake_res_for(t_line), now)
    cpw = rw["chart_plan"] or {}
    check("đường đủ điểm chạm, giá đã về VGT, chưa phá -> THEO DÕI, có kế hoạch vẽ hợp lệ, chờ nến đóng cửa trên cả đường lẫn EMA34",
          rw["stage"] == "WATCH" and cpw and rc.validate_plan(cpw) == [] and "EMA34" in rw["waiting"], str(rw["stage"]) + str(rc.validate_plan(cpw) if cpw else ""))
    wk = classify_tps("EURJPY", t_line, _fake_res_for(t_line, atr_1h=0.2), now, min_stop_atr=1.0)
    spec_nt, why_nt = build_spec("EURJPY", t_line, "WATCH", t_line["levels"]["entry_ref"], "ref", [{"name": "rộng", "stop": t_line["levels"]["stop_wide"], "atr": 1.2, "rr": 0.4, "ok_atr": True}],
                                 t_line["line"]["anchor"]["price"], True, 7.0, [], None)
    check("THEO DÕI mà RR chưa tới 1: vẫn vẽ dừng lỗ và hướng đi, KHÔNG mục tiêu, nêu lý do (đúng quy tắc extension)",
          spec_nt and spec_nt["targets"] == [] and "no_target" in spec_nt and rc.validate_plan(spec_nt) == [])
    spec_n2, why_n2 = build_spec("EURJPY", t_test, "NEAR", t_test["dow_level"], "ref", [{"name": "rộng", "stop": t_test["levels"]["stop_wide"], "atr": 1.2, "rr": 0.4, "ok_atr": True}],
                                 t_test["line"]["anchor"]["price"], True, 7.0, [], None)
    check("SẮP KÍCH HOẠT mà không dừng lỗ nào cho RR ≥ 1: không vẽ, nêu lý do", spec_n2 is None and "RR" in why_n2, str(why_n2))
    rp = classify_tps("EURJPY", t_pass, _fake_res_for(t_pass), now + timedelta(minutes=30))
    check("TPS đã kích hoạt cách đây 3 nến -> ĐÃ QUA (không đuổi), không kế hoạch vẽ", rp["stage"] == "PASSED" and rp["chart_plan"] is None and "không đuổi" in rp["waiting"], rp["waiting"])
    old = dict(t_pass, trigger=dict(t_pass["trigger"], age_bars=PASSED_SHOW_BARS + 1))
    check("TPS đã qua hơn 4 giờ thì không nêu nữa (KHÔNG CÓ TPS)", classify_tps("EURJPY", old, None, now)["stage"] == "OUT")
    t_none = tps.detect_pair(m15, h4, P, i_now=120)
    rnone = classify_tps("EURJPY", dict(t_none, state="NONE", why="4h giữa hai EMA"), None, now)
    check("không có TPS -> KHÔNG CÓ TPS kèm lý do", rnone["stage"] == "OUT" and "giữa hai EMA" in rnone["reason"])
    check("cặp chéo ngoài mẫu hiệu chỉnh có dấu *", classify_tps("GBPNZD", dict(t_none, state="NONE", why="x"), None)["name"] == "GBP/NZD*")
    # --- báo cáo
    rows = [r, rb, rn, rw, rp, rnone]
    for x in rows:
        x["files"] = {}
    meta = {"data_until": "2026-11-03 15:00", "tz": "UTC+7", "market": "margin", "stale": 0, "spread_text": "2 pip mặc định khứ hồi", "generated": "2026-11-03 15:01",
            "min_stop_atr": 1.0, "history": {"events": 6, "days": 60, "pairs": 24, "per_pair_month": 0.1}}
    rep = build_report(sorted(rows, key=lambda x: STAGE_ORDER[x["stage"]]), meta)
    check("báo cáo có đủ các mục theo nhóm và nêu mức hiếm của TPS",
          all(h in rep for h in ("## CÓ TPS · CÓ KẾ HOẠCH (1)", "## TPS SẮP KÍCH HOẠT (1)", "## THEO DÕI (1)", "## KÍCH HOẠT NHƯNG KHÔNG VÀO ĐƯỢC (1)", "## ĐÃ QUA (không đuổi) (1)", "## KHÔNG CÓ TPS (1)",
                                                                            "Mức hiếm của TPS", "chart-setup-tps")), rep[:300])
    # --- đầu cuối: cắt dữ liệu mẫu ở nến kích hoạt, chạy run_scan như thật (không tải), vẽ hình nếu có matplotlib
    tmp = tempfile.mkdtemp(prefix="scan_tps_")
    cwd = os.getcwd()
    try:
        pdir = os.path.join(tmp, "scan", "EURJPY")
        os.makedirs(pdir)
        until_ms = int((m15["time"][i0] + timedelta(minutes=BAR_MIN)).timestamp() * 1000)
        for name, step in (("m15", 900), ("h1", 3600), ("h4", 14400)):
            sf.cut_csv(os.path.join(fx, name + ".csv"), os.path.join(pdir, name + ".csv"), until_ms, step)
        os.chdir(tmp)                                                       # hình vẽ vào nhận định/ trong thư mục tạm, không đụng thư mục làm việc
        rows_e, meta_e, rep_e = run_scan(["EURJPY"], os.path.join(tmp, "scan"), fetch=False, now=now, render=rc.HAVE_MPL, log=lambda *a: None)
        re_ = rows_e[0]
        check("đầu cuối trên nến thật cắt ở nến kích hoạt: EUR/JPY CÓ TPS · CÓ KẾ HOẠCH, ghi tps.md, tps.json, tps-ke-hoach.json",
              re_["stage"] == "READY" and all(os.path.isfile(os.path.join(tmp, "scan", x)) for x in ("tps.md", "tps.json")) and os.path.isfile(re_["files"]["plan"]), re_.get("reason") or re_["stage"])
        check("đầu cuối: mức hiếm tính từ chính dữ liệu đã tải (có ít nhất 1 lần)", (meta_e["history"] or {}).get("events", 0) >= 1, str(meta_e["history"]))
        if rc.HAVE_MPL:
            check("hình đủ yếu tố đi kèm ca TPS", bool(rows_e[0].get("overview_image")) and os.path.isfile(rows_e[0]["overview_image"]))
            img = re_.get("plan_image")
            check("đầu cuối: hình kế hoạch TPS _tps.png nằm trong nhận định/EURJPY và có nội dung", bool(img) and img.endswith("_15m_tps.png") and os.path.getsize(os.path.join(tmp, img)) > 50_000, str(img))
        else:
            print("BỎ QUA: không có matplotlib nên không kiểm phần vẽ hình.")
        with open(os.path.join(tmp, "scan", "tps.json"), encoding="utf-8") as fh:
            check("tps.json đọc lại được và ghi tham số đã dùng", json.load(fh)["params"]["min_touches"] == 2)
        # chạy main() thật hai lượt liên tiếp, chỉ thay hàm tải bằng nến mẫu: lượt cũ rút về tóm tắt (v1.12.3)
        def fake_fetch(pair, out_dir, timeout=300):
            shutil.copytree(pdir, os.path.join(out_dir, pair), dirs_exist_ok=True, ignore=shutil.ignore_patterns("*.json", "*.txt"))
            return True, ""
        real_fetch, sf.fetch_pair = sf.fetch_pair, fake_fetch
        try:
            for name in ("20261103-1500", "20261103-1515"):
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    main(["--pairs", "EURJPY", "--no-history", "--out-dir", os.path.join(tmp, "luot", name)])
        finally:
            sf.fetch_pair = real_fetch
        old_, new_ = (sorted(os.listdir(os.path.join(tmp, "luot", n, "EURJPY"))) if os.path.isdir(os.path.join(tmp, "luot", n, "EURJPY")) else []
                      for n in ("20261103-1500", "20261103-1515"))
        check("hai lượt quét TPS liên tiếp: lượt mới đủ nến và kết quả, lượt trước không còn nến hay kết quả chi tiết, vẫn còn tps.md và tps.json",
              {"m15.csv", "h1.csv", "h4.csv", "a.json", "bao-cao.txt"} <= set(new_) and not set(old_) - {"tps-ke-hoach.json"}
              and all(os.path.isfile(os.path.join(tmp, "luot", "20261103-1500", x)) for x in ("tps.md", "tps.json")), f"{old_} {new_}")
        for name in ("loi", "lech"):                                       # quét lại vào thư mục đã có kế hoạch cũ; khung 4h cũ (v1.12.2)
            shutil.copytree(pdir, os.path.join(tmp, name, "EURJPY"))
        os.remove(os.path.join(tmp, "loi", "EURJPY", "m15.csv"))
        with open(os.path.join(pdir, "h4.csv"), encoding="utf-8") as fh:
            lines = fh.read().splitlines()
        with open(os.path.join(tmp, "lech", "EURJPY", "h4.csv"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines[:-12]) + "\n")
        rows_x = run_scan(["EURJPY"], os.path.join(tmp, "loi"), fetch=False, now=now, log=lambda *a: None, history=False)[0]
        check("quét lại mà cặp lỗi dữ liệu: tps-ke-hoach.json của lượt trước bị xóa",
              rows_x[0]["stage"] == "ERROR" and os.path.isfile(re_["files"]["plan"]) and not os.path.isfile(os.path.join(tmp, "loi", "EURJPY", "tps-ke-hoach.json")))
        rep_l = run_scan(["EURJPY"], os.path.join(tmp, "lech"), fetch=False, now=now, log=lambda *a: None, history=False)[2]
        check("khung 4h cũ hơn 12 nến: báo cáo TPS nói rõ dữ liệu lệch thời điểm; lượt quét bình thường thì không",
              "DỮ LIỆU LỆCH THỜI ĐIỂM" in rep_l and "khung bối cảnh H4 dừng ở" in rep_l and "LỆCH THỜI ĐIỂM" not in rep_e)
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
    ap = argparse.ArgumentParser(description="Rà soát danh sách cặp FOREX để tìm mẫu TPS (Thùng Phá Sảnh) theo bộ skill chart-*.")
    ap.add_argument("--pairs", help="danh sách cặp, cách nhau bởi dấu phẩy hoặc khoảng trắng (mặc định: 24 cặp của người dùng)")
    ap.add_argument("--out-dir", required=True, help="thư mục cho lượt quét này (CSV, a.json, bao-cao.txt từng cặp, tps.md, tps.json)")
    ap.add_argument("--no-fetch", action="store_true", help="không tải; dùng nến đã có trong --out-dir/<CẶP>/ (m15.csv, h1.csv, h4.csv)")
    ap.add_argument("--market", choices=("margin", "spot"), default="margin", help="margin: bán khống được (mặc định, đúng với FX)")
    ap.add_argument("--tz", type=float, default=7.0, help="múi giờ hiển thị so với UTC (mặc định 7)")
    ap.add_argument("--spread-pips", type=float, help="spread khứ hồi (pip) cho mọi cặp; mặc định của bộ skill là 2")
    ap.add_argument("--spread-map", default="", help="spread riêng từng cặp, ví dụ GBPNZD=4,EURNZD=3.5 (thắng --spread-pips)")
    ap.add_argument("--workers", type=int, default=3, help="số luồng tải song song (mặc định 3)")
    ap.add_argument("--params", default="", help="ghi đè ngưỡng dò TPS, ví dụ min_touches=2,leave_atr=0.3 (xem PARAMS trong tps.py)")
    ap.add_argument("--min-stop-atr", type=float, default=MIN_STOP_ATR, help="dừng lỗ tối thiểu theo ATR khung 1h để tính là đạt chuẩn (mặc định 1, quy tắc "
                                                                           "của bộ skill; 0 chấp nhận cả dừng lỗ ngắn kiểu TPS)")
    ap.add_argument("--render", action="store_true", help="vẽ hình kế hoạch TPS cho cặp CÓ TPS, SẮP KÍCH HOẠT và THEO DÕI có kế hoạch (cần matplotlib), lưu vào nhận định/<MÃ>/")
    ap.add_argument("--full", action="store_true", help="với --render: cặp CÓ TPS vẽ thêm ba hình khung của bộ skill (1h, 15m, 4h)")
    ap.add_argument("--keep", type=int, default=None, help="số bộ hình mới nhất giữ lại cho mỗi cặp ở nhận định/<MÃ>/ (mặc định 1; 0 là không dọn)")
    ap.add_argument("--keep-scans", type=int, default=sf.KEEP_SCANS, help="số lượt quét mới nhất còn giữ nến và kết quả chi tiết của mỗi cặp (mặc định 1: các lượt "
                                                                          "cũ hơn cạnh --out-dir chỉ còn tóm tắt và kế hoạch; 0 là không dọn)")
    ap.add_argument("--no-history", action="store_true", help="bỏ phần đếm số lần TPS trong dữ liệu đã tải (mặc định có, vài giây)")
    ap.add_argument("--json", action="store_true", help="in kết quả JSON thay vì báo cáo văn bản")
    a = ap.parse_args(argv)
    try:
        pairs = sf.parse_pairs(a.pairs) if a.pairs else list(sf.FX_PAIRS)      # TPS chỉ quét cặp tiền, không quét vàng
        spread_map = sf.parse_spread_map(a.spread_map)
        params = tps.parse_params(a.params)
        tps.merged_params(params)
        if (a.spread_pips is not None and a.spread_pips < 0) or (a.keep is not None and a.keep < 0) or a.min_stop_atr < 0 or a.keep_scans < 0:
            raise ValueError("--spread-pips, --keep, --keep-scans và --min-stop-atr không được âm")
    except ValueError as exc:
        print("Lỗi:", exc)
        return 2
    rows, meta, report = run_scan(pairs, a.out_dir, fetch=not a.no_fetch, market=a.market, tz=a.tz, spread=a.spread_pips, spread_map=spread_map,
                                  workers=a.workers, render=a.render, full=a.full, keep=a.keep, params=params, min_stop_atr=a.min_stop_atr,
                                  history=not a.no_history, log=lambda *x: print(*x, file=sys.stderr))
    print(json.dumps({"version": VERSION, "meta": meta, "rows": rows}, ensure_ascii=False, indent=1, default=str) if a.json else report)
    print(f"\nĐã ghi vào {os.path.abspath(a.out_dir)}: tps.md, tps.json và thư mục từng cặp (a.json, bao-cao.txt, CSV).", file=sys.stderr)
    sf.tidy_old_scans(a.out_dir, [r["pair"] for r in rows if r["stage"] != "ERROR"], a.keep_scans, log=lambda *x: print(*x, file=sys.stderr))
    return 0 if any(r["stage"] != "ERROR" for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
