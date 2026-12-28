#!/usr/bin/env python3
"""scan_fx.py - rà soát danh sách cặp FOREX và vàng XAUUSD để tìm cơ hội vào lệnh theo bộ skill chart-* (từ v1.8; vàng từ v1.11.1).

Script làm bốn việc, KHÔNG thêm quy tắc vào lệnh nào:
  1. tải nến công khai của từng cặp bằng fetch_fx.py (Yahoo Finance, chỉ đọc), vàng XAUUSD bằng fetch_gold.py (giá chỉ số Binance);
  2. chạy chart_calc.analyze với bộ khung FX (4h bối cảnh, 1h chính, 15m vào lệnh; chỉ nến đã đóng); XAUUSD theo hồ sơ gold (1d, 4h, 1h);
  3. xếp loại từng cặp theo ĐÚNG trạng thái bộ skill đã tính (setup A và B) và đúng các điều kiện "không vào" của playbook
     (quá xa EMA, phân kỳ ngược hướng còn hiệu lực, C2 hồi quá 76.4%, setup B cần khung vào cùng phía hai EMA, RR sau phí và dừng lỗ từ 1 ATR);
  4. ghi báo cáo từng cặp (a.json, bao-cao.txt) và bảng tổng hợp (quet.md, quet.json); tùy chọn vẽ hình cho các cặp đáng chú ý.

Từ 1.9, mỗi cặp CÓ KẾ HOẠCH hoặc SẮP KÍCH HOẠT (từ 1.9.1 cả THEO DÕI), mà lúc này không bị điều kiện nào chặn, có thêm kế hoạch để vẽ: điểm vào (hoặc
mốc kích hoạt tham khảo), các dừng lỗ, các mục tiêu kèm RR sau phí (THEO DÕI chưa phá P1 thì chưa có mục tiêu, chỉ vẽ hướng đi), mốc hủy; ghi vào
ke-hoach.json trong thư mục cặp, và --render vẽ hình kế hoạch bằng đường thẳng có mũi tên (render_chart.py plan). Kế hoạch dùng ĐÚNG các hàm đã tính RR cho bảng quét nên số trên hình và số trong bảng không thể khác nhau; nó không đổi
nhóm của cặp nào và không thêm quy tắc vào lệnh nào.

    python scan_fx.py --out-dir quet-forex/20261221-1400                      # quét 24 cặp và XAUUSD mặc định, múi giờ UTC+7
    python scan_fx.py --out-dir quet-forex/x --risk 50                          # mức lỗ (USD) để kiểm lot tối thiểu của XAUUSD
    python scan_fx.py --pairs EUR/USD,GBP/JPY --out-dir quet-nho                # chỉ vài cặp
    python scan_fx.py --out-dir quet-forex/x --no-fetch                         # dùng lại nến đã tải trong thư mục đó
    python scan_fx.py --out-dir quet-forex/x --render                           # vẽ hình kế hoạch và ba hình khung (cần matplotlib)
    python scan_fx.py --out-dir quet-forex/x --plan-only                        # chỉ vẽ hình kế hoạch (điểm vào, dừng lỗ, mục tiêu, mũi tên)
    python scan_fx.py --out-dir quet-forex/x --render --keep 3                  # giữ 3 bộ hình mới nhất mỗi cặp ở nhận định/<MÃ>/ (mặc định 1, 0 là không dọn)
    python scan_fx.py --out-dir quet-forex/20261221-1400 --keep-scans 0         # không dọn lượt quét cũ (mặc định: lượt cũ chỉ còn tóm tắt và kế hoạch)
    python scan_fx.py --out-dir quet-forex/x --spread-pips 1.5 --spread-map GBPNZD=4,EURNZD=4,XAUUSD=3   # XAUUSD: pip vàng = 0.10 USD/oz
    python scan_fx.py list                                                      # in danh sách cặp mặc định
    python scan_fx.py selftest                                                  # kiểm tra, không cần mạng

Năm nhóm kết quả (từ gần điểm vào nhất tới xa nhất):
  CÓ KẾ HOẠCH     nến kích hoạt (setup A hoặc B) vừa đóng cửa, RR sau phí đạt chuẩn, không bị điều kiện nào chặn.
  SẮP KÍCH HOẠT   A: giá đang hồi về vùng hai EMA · B: giá đang ở vùng test lại; chờ một nến đóng cửa kích hoạt.
  THEO DÕI        có hướng nhưng chưa tới lúc: A chờ nhịp hồi · B chờ nến phá hoặc chờ giá quay lại test.
  KÍCH HOẠT NHƯNG KHÔNG VÀO ĐƯỢC   đã có nến kích hoạt nhưng RR chưa đạt chuẩn hoặc bị chặn (quá xa EMA, phân kỳ, hồi quá sâu...).
  ĐỨNG NGOÀI      BIAS không có hướng (hai khung ngược nhau, EMA phẳng, giá giữa hai EMA...).
Kết quả là kịch bản có điều kiện, không phải lời khuyên đầu tư; script không đặt lệnh. Backtest cơ học của bộ quy tắc chưa thấy lợi thế
(chart-playbook/references/backtest-summary.md).

Mã thoát: 0 xong · 1 selftest lỗi hoặc không phân tích được cặp nào · 2 đối số sai.
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:                      # chạy bằng python -I thì thư mục của script không tự vào sys.path
    sys.path.insert(0, HERE)
import chart_calc as c  # noqa: E402

VERSION = "1.15.0"

# Danh sách cặp tiền của người dùng (24 cặp), đúng thứ tự họ đưa; chart-tps-scan dùng đúng danh sách này. Sửa danh sách thì sửa cả
# chart-fx-scan/SKILL.md (selftest kiểm hai nơi khớp nhau).
FX_PAIRS = (
    "EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDCHF", "NZDUSD",
    "EURGBP", "EURJPY", "EURAUD", "EURCAD", "EURCHF", "EURNZD",
    "GBPJPY", "GBPAUD", "GBPCAD", "GBPCHF", "GBPNZD",
    "AUDJPY", "AUDCAD", "AUDCHF", "AUDNZD",
    "NZDJPY", "NZDCAD",
)
# Vàng giao ngay: người dùng yêu cầu thêm vào lượt quét ngày 23/12/2026. Dữ liệu, bộ khung, phí và lot khác cặp tiền (fx-profile.md mục 10).
GOLD = "XAUUSD"
WATCHLIST = FX_PAIRS + (GOLD,)                 # danh sách mặc định của lượt quét (quét TPS chỉ dùng FX_PAIRS)
# 9 cặp trong mẫu hiệu chỉnh của hồ sơ fx (fx-profile.md). 15 cặp còn lại là cặp chéo ngoài mẫu: tham số theo ATR nên không phụ thuộc
# đơn vị giá, nhưng chưa được kiểm; báo cáo đánh dấu bằng dấu * để người đọc nhớ.
CALIBRATED = frozenset({"AUDUSD", "EURJPY", "EURUSD", "GBPJPY", "GBPUSD", "NZDUSD", "USDCAD", "USDCHF", "USDJPY"})

STAGE_ORDER = {"READY": 0, "NEAR": 1, "WATCH": 2, "BLOCKED": 3, "OUT": 4, "ERROR": 5}
STAGE_VI = {"READY": "CÓ KẾ HOẠCH", "NEAR": "SẮP KÍCH HOẠT", "WATCH": "THEO DÕI",
            "BLOCKED": "KÍCH HOẠT NHƯNG KHÔNG VÀO ĐƯỢC", "OUT": "ĐỨNG NGOÀI", "ERROR": "LỖI DỮ LIỆU"}
TF_VI = {"M15": "15m", "H1": "1h", "H4": "4h", "D1": "1d"}
STATE_VI = {"UP": "tăng", "DOWN": "giảm", "UNCLEAR": "chưa rõ", None: "?"}
AGREE_VI = {"AGREE": "đồng thuận", "CONFLICT": "NGƯỢC HƯỚNG", "UNCLEAR": "bối cảnh chưa rõ (mới một khung xác nhận)",
            "NO_CONTEXT": "thiếu khung bối cảnh", "PRIMARY_UNCLEAR": "khung chính chưa rõ", None: "?"}
STALE_HOURS = 3.0                              # nến vào lệnh đóng cửa cách đây quá chừng này giờ: coi dữ liệu cũ (thường là cuối tuần)


# ---------------------------------------------------------------- danh sách cặp

def display(pair: str) -> str:
    return f"{pair[:3]}/{pair[3:]}"


def parse_pairs(text: str, gold: bool = False):
    """'EUR/USD, gbpusd; USD-JPY' -> ['EURUSD', 'GBPUSD', 'USDJPY'] (bỏ trùng, giữ thứ tự; đuôi của sàn như EURUSDm, EURUSD.r được bỏ đi).
    Không phải cặp tiền thì ValueError.
    gold=True (lượt quét forex): nhận thêm vàng XAUUSD (XAU/USD, XAUUSDm...); quét TPS không nhận."""
    out = []
    for tok in re.split(r"[\s,;]+", text.strip()):
        if not tok:
            continue
        letters = re.sub(r"[^A-Za-z]", "", tok).upper()
        p = GOLD if gold and (c.is_gold(tok) or letters == GOLD) else c.fx_pair(tok)
        if not p:
            raise ValueError(f"'{tok}' không phải cặp tiền hợp lệ (ví dụ EUR/USD hoặc EURUSD{'; vàng: XAUUSD' if gold else ''})")
        if p not in out:
            out.append(p)
    if not out:
        raise ValueError("danh sách cặp trống")
    return out


def parse_spread_map(text: str, gold: bool = False):
    """'GBPNZD=4,EURNZD=3.5' -> {'GBPNZD': 4.0, 'EURNZD': 3.5}. gold=True nhận thêm XAUUSD=N (pip vàng 0.10 USD/oz)."""
    out = {}
    for tok in re.split(r"[\s,;]+", (text or "").strip()):
        if not tok:
            continue
        if "=" not in tok:
            raise ValueError(f"--spread-map cần dạng CẶP=PIP, ví dụ GBPNZD=4 (gặp '{tok}')")
        k, v = tok.split("=", 1)
        pair = parse_pairs(k, gold)[0]
        val = float(v)
        if val < 0:
            raise ValueError("spread không được âm")
        out[pair] = val
    return out


def cost_overrides(pair: str, spread, spread_map: dict) -> dict:
    """Phí ghi đè cho một mã. Cặp tiền: spread riêng thắng --spread-pips. Vàng không nhận --spread-pips (đó là pip của cặp tiền): giữ
    phí giả định 0.005%/chiều; --spread-map XAUUSD=N đặt spread thật N pip vàng (0.10 USD/oz) THAY cho phí giả định."""
    if pair == GOLD:
        return {"spread_pips": spread_map[pair], "fee_pct_side": 0.0} if pair in spread_map else {}
    sp = spread_map.get(pair, spread)
    return {"spread_pips": sp} if sp is not None else {}


def fp(pair: str, x) -> str:
    """Giá theo số lẻ của mã: XAUUSD 2 chữ số, JPY 3, còn lại 5."""
    dec = 2 if c.is_gold(pair) else 3 if pair.endswith("JPY") else 5
    return "?" if x is None else f"{x:.{dec}f}"


# ---------------------------------------------------------------- tải và phân tích

def fetch_pair(pair: str, out_dir: str, timeout: int = 300):
    """Tải nến một cặp bằng fetch_fx.py (tiến trình riêng, GET công khai chỉ đọc). Trả về (thành công, câu cuối của script)."""
    d = os.path.join(out_dir, pair)
    os.makedirs(d, exist_ok=True)
    if pair == GOLD:                                          # giá chỉ số của Binance, ghi h1.csv, h4.csv, d1.csv (bộ khung gold)
        cmd = [sys.executable, "-B", "-I", os.path.join(HERE, "fetch_gold.py"), "--out-dir", d]
    else:
        cmd = [sys.executable, "-B", "-I", os.path.join(HERE, "fetch_fx.py"), pair, "--out-dir", d]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, "quá thời gian chờ khi tải"
    lines = [ln for ln in (r.stdout or "").strip().splitlines() if ln.strip()]
    return r.returncode == 0, (lines[-1] if lines else (r.stderr or "").strip()[-200:])


def analyze_pair(pair: str, pair_dir: str, market: str, tz: float, overrides: dict):
    """Đọc ba khung trong pair_dir (FX: m15.csv, h1.csv, h4.csv; XAUUSD: h1.csv, h4.csv, d1.csv) và chạy analyze như `chart_calc.py
    analyze --dir`. Trả về (res, ghi chú)."""
    paths = c.resolve_frame_files(pair_dir, pair, "auto", {}, False)
    note = None
    if not paths["entry"]:                                    # thiếu nến khung vào lệnh: đọc điểm vào ngay trên khung chính
        paths = c.resolve_frame_files(pair_dir, pair, "auto", {}, True)
        fs = c.FRAME_SETS[c.resolve_profile("auto", pair)[0]]
        note = f"không có nến {TF_VI[fs['entry']]}: điểm vào đọc ngay trên khung {TF_VI[fs['primary']]}"

    def load(p):
        return c.closed_only(c.load_ohlcv(p)) if p else None

    frames = (load(paths["primary"]), load(paths["entry"]), load(paths["context"]))
    res = c.analyze(*frames, pair, market, tz, {"entry": None, "stop": None, "equity": None, "risk": None}, asset_class="auto",
                    overrides=overrides)
    return res, note, frames


def make_plan_fn(pair: str, frames, market: str, tz: float, overrides: dict):
    """plan_fn(entry, stop) -> plan_check của analyze (RR sau phí, mục tiêu, cảnh báo) cho đúng điểm vào và dừng lỗ đó."""
    def plan_fn(entry: float, stop: float):
        r = c.analyze(*frames, pair, market, tz, {"entry": entry, "stop": stop, "equity": None, "risk": None}, asset_class="auto",
                      overrides=overrides)
        return r.get("plan_check")
    return plan_fn


def _a_ctx(pair_dir: str, a_json: str):
    """(module render_chart, ngữ cảnh vẽ) của một cặp: nến trong pair_dir và kết quả analyze a_json. render_chart nạp được cả khi không có
    matplotlib (chỉ vẽ mới cần)."""
    import render_chart as rc
    args = types.SimpleNamespace(analysis=a_json, exchange=None, headline=None, dir=pair_dir, primary=None,
                                 entry_frame=None, context=None)
    return rc, rc.build_ctx(args)


def a_trigger_check(pair_dir: str, a_json: str):
    """RR của setup A khi nến kích hoạt vừa đóng cửa, bằng ĐÚNG hàm mà hình khung vào lệnh dùng (render_chart.entry_rr), để bảng quét
    và hình không bao giờ nói khác nhau."""
    try:
        rc, ctx = _a_ctx(pair_dir, a_json)
        r = rc.entry_rr(ctx)
        return r if r is not None else {"ok": None, "error": "thiếu dữ liệu nhịp hồi hoặc kế hoạch để tính RR"}
    except Exception as exc:                                   # noqa: BLE001  - một cặp lỗi không được làm sập cả lượt quét
        return {"ok": None, "error": f"không tính được RR của setup A ({type(exc).__name__}: {exc})"}


def a_ref_check(pair_dir: str, a_json: str, hypo: bool = False):
    """RR của setup A (đang hồi, chưa kích hoạt) NẾU nến kích hoạt đóng cửa ngay tại mốc EMA: mốc là EMA xa giá hơn trong hai EMA của khung vào
    (bán: EMA thấp hơn, mua: EMA cao hơn), vì nến kích hoạt phải đóng cửa vượt cả hai. Đó là điểm vào TỐT NHẤT có thể: đóng cửa càng xa mốc
    thì RR càng kém. Dùng cùng hàm entry_rr với bảng quét. hypo=True: cặp THEO DÕI chưa có nhịp hồi, chỉ tính dừng lỗ rộng theo cấu trúc."""
    try:
        rc, ctx = _a_ctx(pair_dir, a_json)
        ent = ctx.fr["entry"]
        level = min(ent["ema34"], ent["ema89"]) if ctx.lean < 0 else max(ent["ema34"], ent["ema89"])
        r = rc.entry_rr(ctx, level, hypo)
        if r is None:
            return {"ok": None, "error": "thiếu dữ liệu nhịp hồi hoặc kế hoạch để tính RR"}
        return dict(r, level=level, invalid_level=ctx.setupA.get("invalid_level"))
    except Exception as exc:                                   # noqa: BLE001
        return {"ok": None, "error": f"không dựng được kế hoạch của setup A ({type(exc).__name__}: {exc})"}


# ---------------------------------------------------------------- xếp loại (hàm thuần, kiểm bằng selftest)

def blockers_of(res: dict, d: int, frames=("primary", "entry")):
    """Các điều kiện 'không vào' của playbook, đúng như backtest/mo_phong.py áp dụng: giá quá xa EMA ở phía thuận xu thế (không đuổi),
    phân kỳ ngược hướng còn hiệu lực (STANDING), C2 hồi quá 76.4% (REVERSAL_RISK: không ra quyết định)."""
    out = []
    for name in frames:
        fr = res["frames"].get(name) or {}
        dist = fr.get("distance") or {}
        if dist.get("extended") and dist.get("side") == ("ABOVE" if d > 0 else "BELOW"):
            out.append(f"giá quá xa EMA ở khung {TF_VI.get(fr.get('label'), fr.get('label'))} (EMA34 {dist['d34_atr']:+.1f} ATR, "
                       f"EMA89 {dist['d89_atr']:+.1f} ATR): không đuổi, chờ hồi về vùng giá trị")
    against = "bearish_divergence" if d > 0 else "bullish_convergence"
    prim = res["frames"]["primary"]
    for dv in prim.get("divergences") or []:
        if dv.get("type") == against and dv.get("status") == "STANDING":
            out.append("phân kỳ ngược hướng còn hiệu lực ở khung chính" + (" (phân kỳ giảm, không mua mới)" if d > 0
                                                                           else " (hội tụ tăng, không bán mới)"))
            break
    if (prim.get("depth_robustness") or {}).get("class_used") == "REVERSAL_RISK":
        out.append("C2 hồi quá 76.4% quãng C1 (rủi ro đảo chiều): chưa ra quyết định, chờ cấu trúc Dow mới")
    return out


def warnings_of(res: dict, d: int):
    """Cảnh báo chỉ để biết (không đổi nhóm): C2 hồi sâu, phân kỳ ngược hướng ở khung bối cảnh 4h của cặp tiền, đi ngang quanh EMA, xu hướng
    chính mới một khung xác nhận, chuỗi đỉnh-đáy chưa đồng nhất.

    Hai điều đầu là dòng 'C2 hồi 50–76.4%' [DOC tr.6] và 'phân kỳ MACD (FX: cả khung bối cảnh H4)' [DOC tr.32–33, 55] trong bảng quyết định của
    chart-playbook. Để là cảnh báo chứ không chặn: chặn sẽ đổi quy tắc vào lệnh, mà backtest chưa đủ chắc để làm vậy."""
    out = []
    prim = res["frames"]["primary"]
    if (prim.get("depth_robustness") or {}).get("class_used") == "DEEP":
        legs = [(s.get("legs") or {}) for s in (prim.get("scales") or {}).values()]
        depth = max((x["depth_max"] for x in legs if x.get("class") == "DEEP" and x.get("depth_max") is not None), default=None)
        out.append("C2 hồi sâu" + (f" {depth:.0%}" if depth is not None else "") + " quãng C1 (mức 50–76.4%): xu thế cũ yếu, giảm khối lượng hoặc "
                   "đứng ngoài")
    if (res.get("asset_class") or {}).get("profile") == "fx":
        ctx = res["frames"].get("context") or {}
        against = "bearish_divergence" if d > 0 else "bullish_convergence"
        if any(v.get("type") == against and v.get("status") == "STANDING" for v in ctx.get("divergences") or []):
            tf_ctx = TF_VI.get(ctx.get("label"), ctx.get("label"))
            out.append(f"phân kỳ giảm còn hiệu lực ở khung bối cảnh {tf_ctx}: có thể đảo chiều giảm, tài liệu dặn không mua mới" if d > 0 else
                       f"hội tụ tăng còn hiệu lực ở khung bối cảnh {tf_ctx}: có thể đảo chiều tăng, cân nhắc trước khi bán mới")
    for name in ("primary", "entry"):
        fr = res["frames"].get(name) or {}
        sf = fr.get("side_flips") or {}
        if sf.get("whipsaw"):
            out.append(f"giá đổi phía so với hai EMA {sf.get('count')} lần trong {sf.get('window')} nến ở khung "
                       f"{TF_VI.get(fr.get('label'), fr.get('label'))}: dấu hiệu đi ngang quanh EMA, cân nhắc đứng ngoài")
    tf = res["bias"].get("trend_frames") or {}
    if tf.get("agreement") == "UNCLEAR":
        out.append(f"khung bối cảnh {TF_VI.get(tf.get('context'), tf.get('context'))} chưa rõ hướng: xu hướng chính mới một khung xác nhận")
    if res["bias"].get("alignment") == "PARTIAL":
        out.append("EMA có hướng nhưng chuỗi đỉnh-đáy ở thang chính chưa đồng nhất (PARTIAL): thận trọng")
    return out


def reason_out(res: dict) -> str:
    """Vì sao BIAS không có hướng, bằng lời ngắn."""
    b = res["bias"]
    tf = b.get("trend_frames") or {}
    parts = []
    if tf.get("agreement") == "CONFLICT":
        parts.append(f"hai khung ngược hướng ({TF_VI.get(tf.get('context'), '?')} {STATE_VI.get(tf.get('context_state'))} "
                     f"và {TF_VI.get(tf.get('primary'), '?')} {STATE_VI.get(tf.get('primary_state'))})")
    if tf.get("primary_state") == "UNCLEAR":
        parts.append(f"khung {TF_VI.get(tf.get('primary'), '?')} chưa rõ hướng (giá giữa hai EMA hoặc EMA 89 đi ngang)")
    if b.get("alignment") == "CONFLICT":
        parts.append("EMA và chuỗi đỉnh-đáy ngược nhau")
    if not parts and b.get("notes"):
        parts.append(b["notes"][0].rstrip("."))
    return "; ".join(parts) or "BIAS không có hướng"


def age_text(res: dict, frame, now) -> str:
    """' (cách đây 15 phút)' cho nến đóng cửa cuối của một khung, hoặc '' khi không biết thời điểm hiện tại."""
    if now is None or not frame.get("last_close_time"):
        return ""
    off = float(str(res.get("tz", "UTC+0")).replace("UTC", "") or 0)
    t = datetime.strptime(frame["last_close_time"], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc) - timedelta(hours=off)
    mins = max(0.0, (now - t).total_seconds() / 60.0)
    return f" (cách đây {mins:.0f} phút)" if mins < 90 else f" (cách đây {mins / 60.0:.1f} giờ)"


def targets_of(pc):
    """Các mục tiêu đạt chuẩn của một plan_check, gần trước xa sau, theo đúng thứ tự backtest/mo_phong.py dùng: extension của chu kỳ (TP1 và TP2),
    không có thì cản gần nhất, rồi điểm cuối C1 (mỗi loại một mục tiêu). Rỗng nếu không mục tiêu nào cho RR >= 1 sau phí."""
    if not pc:
        return []
    tg = pc.get("targets")
    if tg and tg.get("tp1"):
        return [{"price": tg[k]["price"], "rr": tg[k]["rr"], "basis": "extension của chu kỳ"} for k in ("tp1", "tp2") if tg.get(k)]
    for key, basis in (("obstacle_target", "đỉnh/đáy cũ gần nhất"), ("c1_end_target", "điểm cuối C1")):
        t = pc.get(key)
        if t and t.get("usable"):
            return [{"price": t["price"], "rr": t["rr"], "basis": basis}]
    return []


def best_target(pc):
    """Mục tiêu đầu đạt chuẩn của một plan_check (đầu danh sách targets_of). None nếu không mục tiêu nào cho RR >= 1 sau phí."""
    tl = targets_of(pc)
    return tl[0] if tl else None


def _merge_same_stops(ch):
    """Hai phương án dừng lỗ trùng giá (sát = rộng, gặp khi cực trị nhịp hồi cũng là mốc cấu trúc) gộp thành một tên 'sát và rộng', để hình
    không vẽ hai đường chồng nhau. Trả về chính ch (hoặc None nếu ch là None)."""
    if not ch or len(ch["stops"]) != 2 or abs(ch["stops"][0]["price"] - ch["stops"][1]["price"]) > 1e-9:
        return ch
    a, b = ch["stops"][0]["name"], ch["stops"][1]["name"]
    name = f"{a} và {b}"
    ch["stops"] = [dict(ch["stops"][0], name=name)]
    ch["main"] = {name: ch["main"][a]} if a in ch["main"] else {}
    for t in ch["targets"]:
        v = t["rr"].get(a, t["rr"].get(b))
        t["rr"] = {name: v} if v is not None else {}
    return ch


def a_chart(pair: str, r: dict, atr_p: float, tf_e: str, long_: bool, kind: str, level=None, cancel_price=None, wait_pullback=False):
    """Kế hoạch để VẼ của setup A, từ kết quả render_chart.trigger_rr (cùng con số với bảng quét): chỉ giữ phương án dừng lỗ từ 1 ATR khung chính
    có mục tiêu cho RR >= 1 sau phí (đúng như a_plan_hint), kèm mọi mục tiêu phía trước để vẽ cả cản gần. kind 'close' = nến kích hoạt đã đóng
    cửa; 'ref' = mốc tham khảo (chưa kích hoạt); wait_pullback = còn chờ cả nhịp hồi (THEO DÕI). Dừng lỗ nằm sai phía so với điểm vào (mốc EMA
    nằm ngoài mốc cấu trúc) không dùng được. None nếu không phương án nào đạt."""
    if not r:
        return None
    c1 = r["basis"] == "c1_end"
    n_t = len(r["targets"])
    lean = r.get("lean")
    stops, main, rr_by = [], {}, {}
    for name, stop, risk, rrs in (("sát", r["stop_t"], r["risk_t"], r["rr_t"]), ("rộng", r["stop_w"], r["risk_w"], r["rr_w"])):
        if risk < atr_p or not rrs:
            continue
        if lean and (r["entry"] - stop) * (1 if lean > 0 else -1) <= 0:
            continue
        idx = (n_t - 1 if rrs[-1] >= 1.0 else None) if c1 else next((i for i, x in enumerate(rrs) if x >= 1.0), None)
        if idx is None:
            continue
        stops.append({"name": name, "price": stop, "atr": round(risk / atr_p, 2)})
        main[name], rr_by[name] = idx, rrs
    if not stops:
        return None
    targets = [{"price": t, "basis": ("điểm cuối C1" if i == n_t - 1 else "cản gần") if c1 else "extension của chu kỳ",
                "rr": {nm: round(rr_by[nm][i], 2) for nm in rr_by}} for i, t in enumerate(r["targets"])]
    side_w = "trên" if long_ else "dưới"
    entry = {"price": r["entry"], "kind": kind}
    if kind == "ref":
        entry["trigger"] = ("giá hồi về vùng hai EMA, rồi " if wait_pullback else "") + f"nến {tf_e} đóng cửa {side_w} cả hai EMA ({side_w} {fp(pair, level)})"
    cancel = ({"price": cancel_price, "text": f"đóng cửa {'dưới' if long_ else 'trên'} {fp(pair, cancel_price)} (swing trước nhịp hồi)"}
              if kind == "ref" and cancel_price is not None else None)
    return _merge_same_stops({"setup": "A", "frame": "entry", "entry": entry, "stops": stops, "targets": targets, "main": main, "cancel": cancel,
                              "p1": None, "zone": None})


def b_chart(pair: str, plan: dict, st: dict, entry_px, d: int, atr_p: float, tf_p: str, plan_fn, kind: str, state=None, allow_no_target=False,
            frame="primary"):
    """Kế hoạch để VẼ của setup B: với mỗi dừng lỗ của kế hoạch (sát, rộng) cách điểm vào từ 1 ATR khung chính, lấy các mục tiêu đạt chuẩn của
    `analyze --entry --stop` tại đúng điểm vào đó (plan_fn), gộp theo giá mục tiêu. kind 'close': nến kích hoạt đã đóng cửa, điểm vào là giá hiện
    tại; 'ref': mốc tham khảo là P1 (chưa kích hoạt). state: trạng thái setup B (WAIT_BREAK, BROKEN, RETEST_IN_ZONE) để viết điều kiện chờ.
    allow_no_target (chỉ cho THEO DÕI): chưa có mục tiêu nào hợp lệ vì extension chưa được kéo (chưa phá P1, hoặc chu kỳ lớn chưa phá C1) thì vẫn trả
    kế hoạch với dừng lỗ nhưng KHÔNG mục tiêu và không RR (khóa no_target nêu lý do), đúng quy tắc extension chỉ vẽ sau khi phá. None nếu không phương án
    nào đạt (không dừng lỗ nào đúng phía và từ 1 ATR khung chính, hoặc extension đã sẵn mà mục tiêu nào cũng RR < 1)."""
    if plan_fn is None or entry_px is None:
        return None
    ok_stops, per = [], {}
    for name, key in (("sát", "tight"), ("rộng", "wide")):
        stop = (plan.get("stops") or {}).get(key)
        if stop is None or (entry_px - stop) * d <= 0 or abs(entry_px - stop) < atr_p:
            continue
        ok_stops.append({"name": name, "price": stop, "atr": round(abs(entry_px - stop) / atr_p, 2)})
        tl = targets_of(plan_fn(entry_px, stop))
        if tl:
            per[name] = tl
    zone = st.get("zone")
    p1 = (plan.get("anchors") or {}).get("P1")
    long_ = d > 0
    no_target = None
    if per:
        stops = [s_ for s_ in ok_stops if s_["name"] in per]
        merged = {}
        for name, tl in per.items():
            for t in tl:
                e = merged.setdefault(round(t["price"], 8), {"price": t["price"], "basis": t["basis"], "rr": {}})
                e["rr"][name] = round(t["rr"], 2)
        targets = sorted(merged.values(), key=lambda t: abs(t["price"] - entry_px))
        main = {name: next(i for i, t in enumerate(targets) if abs(t["price"] - tl[0]["price"]) < 1e-9) for name, tl in per.items()}
    elif allow_no_target and ok_stops and not plan.get("extension_ready"):
        stops, targets, main = ok_stops, [], {}
        no_target = (f"chưa có nến {tf_p} đóng cửa {'trên' if long_ else 'dưới'} {fp(pair, p1)}, nên chưa kéo Fibo extension" if state == "WAIT_BREAK" else
                     "chu kỳ lớn chưa xác nhận nên chưa kéo Fibo extension, và cản gần nhất chưa cho RR ≥ 1")
    else:
        return None
    entry = {"price": entry_px, "kind": kind}
    cancel = None
    if kind == "ref":
        zs = f"{fp(pair, zone[0])}–{fp(pair, zone[1])}" if zone else None
        hold = f"nến {tf_p} đóng cửa giữ {'trên' if long_ else 'dưới'} {fp(pair, p1)}"
        if state == "WAIT_BREAK":
            entry["trigger"] = (f"nến {tf_p} đóng cửa {'trên' if long_ else 'dưới'} {fp(pair, p1)} (phá C1), rồi giá quay lại vùng test lại"
                                + (f" {zs}" if zs else "") + f" và {hold}")
        elif state == "BROKEN":
            entry["trigger"] = f"giá quay lại vùng test lại {zs or '?'}, rồi {hold}"
        else:
            entry["trigger"] = f"nến {tf_p} chạm vùng test lại {zs or '?'} rồi đóng cửa giữ {'trên' if long_ else 'dưới'} {fp(pair, p1)}"
        p2 = plan.get("invalid_if_close_beyond")
        if zone and state != "WAIT_BREAK":
            cp_ = zone[0] if long_ else zone[1]
            cancel = {"price": cp_, "text": f"đóng cửa {'dưới' if long_ else 'trên'} {fp(pair, cp_)} (phá hụt vùng test lại)"}
        elif p2 is not None:
            cancel = {"price": p2, "text": f"đóng cửa {'dưới' if long_ else 'trên'} {fp(pair, p2)} ({'đáy' if long_ else 'đỉnh'} C2: kịch bản B vô hiệu)"}
    ch = {"setup": "B", "frame": frame, "entry": entry, "stops": stops, "targets": targets, "main": main, "cancel": cancel,
          "p1": p1, "zone": list(zone) if zone else None}
    if no_target:
        ch["no_target"] = no_target
    return _merge_same_stops(ch)


def _a_ref_chart(pair: str, res: dict, a_ref_fn, long_: bool, tf: str, hypo: bool):
    """(kế hoạch vẽ, lý do không vẽ) của setup A chưa kích hoạt: RR nếu nến kích hoạt đóng cửa ngay tại mốc EMA (điểm vào tốt nhất có thể).
    hypo = chưa có nhịp hồi (THEO DÕI): cực trị nhịp hồi chưa biết nên chỉ còn dừng lỗ rộng theo cấu trúc."""
    ref = (a_ref_fn(True) if hypo else a_ref_fn()) if a_ref_fn else None
    if ref is None:
        return None, "chưa dựng được kế hoạch tham khảo"
    if ref.get("error"):
        return None, ref["error"]
    ch = a_chart(pair, ref, res["frames"]["primary"]["atr14"], tf, long_, "ref", ref.get("level"), ref.get("invalid_level"), hypo)
    if ch:
        return ch, None
    return None, ("dù " + ("giá hồi về EMA rồi " if hypo else "") + "nến kích hoạt đóng cửa ngay tại mốc EMA (điểm vào tốt nhất có thể) cũng không có "
                  "phương án dừng lỗ nào nằm đúng phía, từ 1 ATR khung chính và cho RR ≥ 1 sau phí"
                  + (" (dừng lỗ sát chưa biết vì chưa có nhịp hồi)" if hypo else "") + ", hoặc điểm cuối C1 đã bị vượt mà chưa có mức extension")


def _b_ref_chart(pair: str, plan: dict, st: dict, d: int, atr_p: float, tf: str, plan_fn, state: str, frame="primary"):
    """(kế hoạch vẽ, lý do không vẽ) của setup B chưa kích hoạt, tại P1 làm mốc tham khảo. THEO DÕI (chưa test lại) được phép chưa có mục tiêu."""
    if plan_fn is None:
        return None, "chưa dựng được kế hoạch tham khảo"
    ch = b_chart(pair, plan, st, plan.get("entry_ref"), d, atr_p, tf, plan_fn, "ref", state, state != "RETEST_IN_ZONE")
    if ch:
        return ch, None
    return None, ("dù nến kích hoạt giữ ngay tại P1 (điểm vào tốt nhất có thể) cũng không có dừng lỗ nào nằm đúng phía và từ 1 ATR khung chính, "
                  "hoặc không mục tiêu nào cho RR ≥ 1 sau phí")


def _a_setup(pair: str, res: dict, d: int, blockers, a_check_fn, now=None, a_ref_fn=None):
    sa = (res.get("setups") or {}).get("A")
    if not sa:
        return None
    ent = res["frames"].get("entry") or res["frames"]["primary"]
    tf = TF_VI.get(ent["label"], ent["label"])
    long_ = d > 0
    state = sa.get("state")
    ago = age_text(res, ent, now)
    out = {"setup": "A", "state": state, "stage": None, "text": "", "plan": None}
    if state == "WAIT_PULLBACK":
        out["stage"] = "WATCH"
        out["text"] = (f"A: giá đã ở cùng phía xu thế {sa.get('bars_on_trend_side')} nến liên tiếp, chưa hồi về EMA; chờ giá hồi về vùng hai EMA "
                       f"(EMA34 {fp(pair, ent['ema34'])}, EMA89 {fp(pair, ent['ema89'])}) rồi một nến {tf} đóng cửa lại phía xu thế")
        out["chart"], out["chart_why"] = _a_ref_chart(pair, res, a_ref_fn, long_, tf, True)       # chưa có nhịp hồi: chỉ dừng lỗ rộng
    elif state == "PULLED_BACK":
        out["stage"] = "NEAR"
        cut = (f"; hủy nếu đóng cửa {'dưới đáy' if long_ else 'trên đỉnh'} swing {fp(pair, sa.get('invalid_level'))}"
               if sa.get("invalid_level") is not None else "")
        out["text"] = (f"A: đang hồi {sa.get('pullback_bars')} nến (cực trị {fp(pair, sa.get('pullback_extreme'))}); chờ một nến {tf} "
                       f"đóng cửa {'trên' if long_ else 'dưới'} cả hai EMA (EMA34 {fp(pair, ent['ema34'])}, EMA89 {fp(pair, ent['ema89'])}){cut}")
        out["chart"], out["chart_why"] = _a_ref_chart(pair, res, a_ref_fn, long_, tf, False)    # kế hoạch tham khảo nếu nến kích hoạt đóng cửa tại mốc EMA
    elif state == "TRIGGER":
        r = a_check_fn() if a_check_fn else {"ok": None, "error": "chưa kiểm RR"}
        ok = r.get("ok")
        out["plan"] = a_plan_hint(pair, r, res["frames"]["primary"]["atr14"]) if ok else None
        out["chart"] = (a_chart(pair, r, res["frames"]["primary"]["atr14"], tf, long_, "close") if ok else None)
        if blockers:
            out["stage"] = "BLOCKED"
            out["text"] = f"A: nến {tf} vừa đóng cửa kích hoạt{ago} nhưng không vào được: " + "; ".join(blockers)
        elif ok:
            out["stage"] = "READY"
            out["text"] = f"A: nến {tf} đóng cửa lúc {ent['last_close_time']}{ago} đã kích hoạt; RR đạt chuẩn"
        elif ok is False:
            out["stage"] = "BLOCKED"
            out["text"] = (f"A: nến {tf} vừa đóng cửa kích hoạt{ago} nhưng RR chưa đạt chuẩn (không phương án dừng lỗ từ 1 ATR khung chính nào "
                           f"cho RR ≥ 1 sau phí): bỏ qua, chờ nhịp hồi kế tiếp")
        else:
            out["stage"] = "BLOCKED"
            out["text"] = (f"A: nến {tf} vừa đóng cửa kích hoạt{ago} nhưng chưa đánh giá được RR "
                           f"({r.get('error') or 'điểm cuối C1 đã bị vượt và chưa có mức extension'}): "
                           f"chưa coi là kế hoạch; kiểm bằng analyze --entry --stop")
    elif state == "INVALID":
        out["text"] = f"A đã hủy: {sa.get('reason') or 'cấu trúc khung vào đã gãy'}; chờ cấu trúc mới"
    else:
        return None
    cf = sa.get("confluence")
    if cf and out["stage"]:                          # điểm cộng: chỉ ghi chú, không đổi nhóm hay kế hoạch
        out["text"] += f" · {cf['text']}"
        if out.get("chart"):
            out["chart"]["card_extra"] = [cf["text"] + " (điểm cộng, không phải điều kiện vào lệnh)."]
    return out


def a_plan_hint(pair: str, r: dict, atr_p: float):
    """Phương án dừng lỗ đạt chuẩn của setup A (từ entry_rr): dừng lỗ từ 1 ATR khung chính, mục tiêu đầu cho RR >= 1 sau phí."""
    opts = []
    lean = r.get("lean")
    for name, stop, risk, rr_list in (("sát", r["stop_t"], r["risk_t"], r["rr_t"]), ("rộng", r["stop_w"], r["risk_w"], r["rr_w"])):
        if risk < atr_p or (lean and (r["entry"] - stop) * (1 if lean > 0 else -1) <= 0):
            continue
        idx = (len(rr_list) - 1 if rr_list and rr_list[-1] >= 1.0 else None) if r["basis"] == "c1_end" \
            else next((i for i, x in enumerate(rr_list) if x >= 1.0), None)
        if idx is None:
            continue
        opts.append({"name": name, "stop": stop, "atr": round(risk / atr_p, 2), "target": r["targets"][idx], "rr": round(rr_list[idx], 2),
                     "basis": "điểm cuối C1" if r["basis"] == "c1_end" else "extension của chu kỳ"})
    return {"entry": r["entry"], "options": opts}


def _b_setup(pair: str, res: dict, d: int, blockers, plan_fn=None, now=None, which="detail"):
    """Setup B trên khung chính (which="detail", vào ở khung chính, KHÔNG xét khung nhỏ hơn) hoặc trên khung vào lệnh (which="entry",
    cần cả khung đó đóng cửa cùng phía hai EMA)."""
    on_entry = which == "entry"
    det = (res.get("setups") or {}).get("B", {}).get(which) or {}
    st = det.get("status")
    if not st:
        return None
    legs_dir = det.get("direction") if on_entry else ((res["frames"]["primary"].get("scales") or {}).get("detail") or {}).get("legs", {}).get("direction")
    if legs_dir != ("UP" if d > 0 else "DOWN"):
        return None                                           # C1 của thang chi tiết ngược BIAS: không phải setup B theo hướng này
    plan = det.get("plan") or {}
    anc = plan.get("anchors") or {}
    prim = res["frames"]["primary"]
    fr_b = res["frames"]["entry"] if on_entry else prim
    frame = "entry" if on_entry else "primary"
    tf = TF_VI.get(fr_b["label"], fr_b["label"])
    long_ = d > 0
    p1 = anc.get("P1")
    if on_entry and st.get("state") not in ("BROKEN", "RETEST_IN_ZONE", "TRIGGER"):
        return None                                           # khung vào lệnh chỉ nêu khi Dow đã phá; chờ phá thì theo khung chính
    zone = st.get("zone")
    state = st.get("state")
    zone_s = f"{fp(pair, zone[0])}–{fp(pair, zone[1])}" if zone else "?"
    out = {"setup": "B", "state": state, "stage": None, "text": "", "plan": None}
    if state == "WAIT_BREAK":
        out["stage"] = "WATCH"
        out["text"] = f"B: chờ một nến {tf} đóng cửa vượt {'đỉnh' if long_ else 'đáy'} C1 {fp(pair, p1)}, rồi chờ giá quay lại test"
        out["chart"], out["chart_why"] = _b_ref_chart(pair, plan, st, d, prim["atr14"], tf, plan_fn, state, frame)
    elif state == "BROKEN":
        out["stage"] = "WATCH"
        out["text"] = (f"B: đã phá {fp(pair, p1)} ({st.get('bars_since_break')} nến trước); chờ giá quay lại vùng test {zone_s} rồi một nến "
                       f"{tf} đóng cửa giữ {'trên' if long_ else 'dưới'} {fp(pair, p1)}")
        out["chart"], out["chart_why"] = _b_ref_chart(pair, plan, st, d, prim["atr14"], tf, plan_fn, state, frame)
    elif state == "RETEST_IN_ZONE":
        out["stage"] = "NEAR"
        out["text"] = (f"B: giá đang ở vùng test {zone_s}; chờ một nến {tf} đóng cửa giữ {'trên' if long_ else 'dưới'} {fp(pair, p1)}; "
                       f"hủy nếu đóng cửa {'dưới' if long_ else 'trên'} {fp(pair, zone[0] if long_ else zone[1]) if zone else '?'} (phá hụt)")
        out["chart"], out["chart_why"] = _b_ref_chart(pair, plan, st, d, prim["atr14"], tf, plan_fn, state, frame)    # kế hoạch tham khảo để vẽ hình
    elif state == "TRIGGER":
        ago = age_text(res, fr_b, now)
        bl = list(blockers) if on_entry else blockers_of(res, d, ("primary",))
        if on_entry and res["bias"].get("entry_agreement") != "AGREE":
            bl.append("khung vào lệnh chưa đóng cửa cùng phía hai EMA (setup B cần khung vào cùng phía)")
        # RR tính tại GIÁ HIỆN TẠI (đóng cửa cuối của khung nhỏ nhất) bằng đúng `analyze --entry --stop`, như backtest/mo_phong.py: dừng lỗ
        # sát và rộng của kế hoạch, bỏ phương án cách giá vào dưới 1 ATR khung chính, lấy mục tiêu đầu cho RR >= 1 sau phí.
        entry_px = fr_b["last_close"]
        atr_p = prim["atr14"]
        ch = b_chart(pair, plan, st, entry_px, d, atr_p, tf, plan_fn, "close", frame=frame)
        opts = []
        for o in (ch or {}).get("stops", []):
            t = ch["targets"][ch["main"][o["name"]]]
            opts.append({"name": o["name"], "stop": o["price"], "atr": o["atr"], "target": t["price"], "rr": t["rr"][o["name"]], "basis": t["basis"]})
        note_ext = "" if plan.get("extension_ready") else " (chu kỳ lớn chưa xác nhận nên chỉ xét mục tiêu theo cản)"
        if bl:
            out["stage"], out["text"] = "BLOCKED", f"B: nến {tf} vừa đóng cửa kích hoạt{ago} nhưng không vào được: " + "; ".join(bl)
        elif opts:
            out["stage"] = "READY"
            out["text"] = (f"B: nến {tf} đóng cửa lúc {fr_b['last_close_time']}{ago} đã chạm vùng test {zone_s} và giữ phía xu thế của P1; "
                           f"RR đạt chuẩn{note_ext}")
            out["plan"] = {"entry": entry_px, "options": opts, "entry_ref": plan.get("entry_ref")}
            out["chart"] = ch
        else:
            out["stage"] = "BLOCKED"
            out["text"] = (f"B: nến {tf} vừa đóng cửa kích hoạt{ago} nhưng RR chưa đạt chuẩn (mọi dừng lỗ cách giá vào dưới 1 ATR khung chính, "
                           f"hoặc không mục tiêu nào cho RR ≥ 1 sau phí){note_ext}: bỏ qua, chờ nhịp hồi kế tiếp")
    elif state == "INVALID":
        out["text"] = f"B đã hủy: {st.get('reason') or 'vô hiệu'}; chờ cấu trúc mới"
    else:
        return None
    return out


def classify(pair: str, res: dict, a_check_fn=None, now=None, plan_fn=None, a_ref_fn=None) -> dict:
    """Xếp loại một cặp từ kết quả analyze. a_check_fn() trả về kết quả RR của setup A (a_trigger_check), chỉ gọi khi A ở TRIGGER;
    plan_fn(entry, stop) trả về plan_check của analyze (make_plan_fn), gọi khi B ở TRIGGER hoặc đang test lại; a_ref_fn() trả về RR của setup A
    nếu nến kích hoạt đóng cửa ngay tại mốc EMA (a_ref_check), gọi khi A đang hồi; now = giờ hiện tại (UTC, có múi giờ).
    Hàng trả về có thêm chart_plan (kế hoạch để vẽ hình, cho CÓ KẾ HOẠCH, SẮP KÍCH HOẠT và THEO DÕI mà lúc này không bị chặn) hoặc chart_skip (vì sao không vẽ).
    a_ref_fn(hypo=False): với A đang chờ nhịp hồi (THEO DÕI) được gọi là a_ref_fn(True).
    Phần này KHÔNG đổi nhóm của cặp nào: kế hoạch chỉ là cách trình bày."""
    b = res["bias"]
    tf = b.get("trend_frames") or {}
    fin = res["frames"].get("entry") or res["frames"]["primary"]
    row = {"pair": pair, "name": display(pair) + ("" if pair in CALIBRATED or pair == GOLD else "*"), "stage": "OUT", "bias": b["bias"], "side": b.get("side"),
           "trend": (f"{TF_VI.get(tf.get('context'), '?')} {STATE_VI.get(tf.get('context_state'))} · "
                     f"{TF_VI.get(tf.get('primary'), '?')} {STATE_VI.get(tf.get('primary_state'))} → {AGREE_VI.get(tf.get('agreement'))}"),
           "setups": [], "blockers": [], "warnings": [], "reason": "", "waiting": "", "plan": None, "chart_plan": None, "chart_skip": "",
           "price": fin.get("last_close"), "last_time": fin.get("last_close_time"), "age_hours": None, "headline": ""}
    if now is not None and fin.get("last_close_time"):
        off = float(str(res.get("tz", "UTC+0")).replace("UTC", "") or 0)
        t = datetime.strptime(fin["last_close_time"], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc) - timedelta(hours=off)
        row["age_hours"] = round((now - t).total_seconds() / 3600.0, 2)
    if b["bias"] not in ("LONG_ONLY", "SHORT_ONLY"):
        row["reason"] = reason_out(res)
        row["waiting"] = row["reason"]
        row["headline"] = f"KẾT LUẬN: STAND_ASIDE · KHÔNG CÓ SETUP · ĐỨNG NGOÀI"
        return row
    d = 1 if b["bias"] == "LONG_ONLY" else -1
    bl = blockers_of(res, d)
    row["blockers"], row["warnings"] = bl, warnings_of(res, d)
    found = [s for s in (_a_setup(pair, res, d, bl, a_check_fn, now, a_ref_fn), _b_setup(pair, res, d, bl, plan_fn, now),
                         _b_setup(pair, res, d, bl, plan_fn, now, "entry")) if s]
    row["setups"] = found
    live = [s for s in found if s["stage"]]
    if not live:
        row["stage"] = "WATCH"
        row["waiting"] = "có hướng nhưng chưa có setup: " + (" · ".join(s["text"] for s in found) or "chờ cấu trúc mới (nhịp hồi, nến phá)")
        row["chart_skip"] = "chưa có setup nào đang chờ (cần có nhịp hồi, nến phá hoặc vùng test lại trước)"
    else:
        best = min(live, key=lambda s: STAGE_ORDER[s["stage"]])
        row["stage"] = best["stage"]
        row["waiting"] = best["text"] + ("" if len(live) == 1 else " · " + " · ".join(s["text"] for s in live if s is not best))
        row["plan"] = best.get("plan") if best["stage"] == "READY" else None
        if row["stage"] == "BLOCKED":
            row["reason"] = best["text"]
        if row["stage"] in ("READY", "NEAR", "WATCH"):
            same = [s for s in live if s["stage"] == row["stage"]]          # các setup cùng nhóm: lấy setup đầu tiên có kế hoạch vẽ được
            src = next((s for s in same if s.get("chart")), None)
            if row["stage"] in ("NEAR", "WATCH") and bl:        # chưa kích hoạt mà lúc này có kích hoạt cũng không vào được: không vẽ kế hoạch
                row["chart_skip"] = "hiện đang bị chặn bởi: " + "; ".join(bl)
            elif src:
                row["chart_plan"] = dict(src["chart"], schema=1, pair=pair, name=row["name"], side="LONG" if d > 0 else "SHORT",
                                         stage=row["stage"], state=src["state"])
            else:
                whys = [(f"{s['setup']}: " if len(same) > 1 else "") + s["chart_why"] for s in same if s.get("chart_why")]
                row["chart_skip"] = "; ".join(whys) or "không dựng được kế hoạch"
    for s in found:                                             # kế hoạch vẽ đã nằm ở row["chart_plan"]; không nhân đôi trong từng setup
        s.pop("chart", None)
        s.pop("chart_why", None)
    if bl and row["stage"] in ("NEAR", "WATCH"):                # chưa kích hoạt, nhưng lúc này có kích hoạt cũng không vào được
        row["waiting"] += " · hiện đang bị chặn bởi: " + "; ".join(bl)
    setup_s = "+".join(dict.fromkeys(s["setup"] for s in live)) or "KHÔNG CÓ SETUP"
    action = {"READY": "CÓ KẾ HOẠCH", "OUT": "ĐỨNG NGOÀI"}.get(row["stage"], "CHỜ")
    row["headline"] = f"KẾT LUẬN: {b['bias']} · {setup_s} · {action}"
    return row


# ---------------------------------------------------------------- lot XAUUSD (lượt quét và analyze_gold.py dùng chung)

def lots_for_plan(plan: dict, risk: float, costs: dict) -> list:
    """[(tên dừng lỗ, giá, kết quả gold_lot_size)] cho mọi dừng lỗ của kế hoạch, tại giá vào của kế hoạch, phí theo res["costs"]."""
    entry = float(plan["entry"]["price"])
    cost = c.trade_cost(entry, float(costs["fee_pct_side"]), float(costs["spread_pips"]), float(costs["pip"]))
    return [(o["name"], float(o["price"]), c.gold_lot_size(risk, entry, float(o["price"]), cost)) for o in plan["stops"]]


def keep_stops(plan: dict, names: list) -> dict:
    """Bản kế hoạch chỉ giữ các dừng lỗ trong names và các mục tiêu còn RR cho chúng, để hình vẽ đúng phương án vào được với mức lỗ đã
    định (phương án dừng lỗ xa hơn không đủ lot tối thiểu chỉ còn trong thẻ chữ)."""
    old = plan.get("targets") or []
    targets = [dict(t, rr=rr) for t in old for rr in [{k: v for k, v in (t.get("rr") or {}).items() if k in names}] if rr]
    main = {n: next(i for i, t in enumerate(targets) if t["price"] == old[j]["price"])
            for n, j in (plan.get("main") or {}).items() if n in names and old}
    return dict(plan, stops=[o for o in plan["stops"] if o["name"] in names], targets=targets, main=main)


def lot_line(name: str, lot: dict) -> str:
    """Một dòng ngắn cho hình và bảng."""
    if lot["fits"]:
        return f"{name}: {lot['lots']:.2f} lot (mất ≈ {lot['loss_if_stopped']:.2f} USD)"
    return f"{name}: KHÔNG đủ cho 0.01 lot (mất ≈ {lot['min_lot_loss']:.2f} > {lot['risk']:g} USD)"


def apply_gold_lots(row: dict, res: dict, risk=None, example: bool = False) -> list:
    """Lot XAUUSD cho kế hoạch vẽ của hàng vàng. Không đổi nhóm của hàng và không thêm quy tắc vào lệnh: thẻ trên hình nêu lot của
    từng dừng lỗ; dừng lỗ xa hơn mức lot tối thiểu chịu được thì không vẽ; nếu không dừng lỗ nào đủ thì tiêu đề, banner và cảnh báo
    nói thẳng. risk None (chưa biết mức lỗ): chỉ nêu số USD mất của 0.01 lot ở từng dừng lỗ. Trả về [(tên, giá dừng lỗ, kết quả
    gold_lot_size)] (rỗng khi risk None hoặc không có kế hoạch); ghi row["lot_note"] và có thể thay row["chart_plan"]."""
    plan = row.get("chart_plan")
    if not plan:
        return []
    if risk is None:
        losses = " · ".join(f"{n} ≈ {lt['min_lot_loss']:.2f} USD" for n, _p, lt in lots_for_plan(plan, 1.0, res["costs"]))
        row["lot_note"] = f"lot XAUUSD (1 lot = 100 oz): 0.01 lot dính dừng lỗ mất {losses}; chưa biết mức lỗ của bạn nên chưa biết dừng lỗ nào vào được"
        plan["card_extra"] = list(plan.get("card_extra") or []) + ["L" + row["lot_note"][1:] + "."]
        return []
    lots = lots_for_plan(plan, risk, res["costs"])
    head = f"Lot (mức lỗ {risk:g} USD{' = ví dụ 0.5% vốn' if example else ''}; 1 lot = 100 oz): "
    body = " · ".join(lot_line(n, lt) for n, _p, lt in lots)
    plan["card_extra"] = list(plan.get("card_extra") or []) + [head + body + "."]
    row["lot_note"] = head + body
    fit = [n for n, _p, lt in lots if lt["fits"]]
    if not fit:
        role = plan.get("frame") if res["frames"].get(plan.get("frame")) else "primary"
        tf = TF_VI.get(res["frames"][role]["label"], res["frames"][role]["label"])
        plan["banner"] = (f"KHUNG {tf}: {STAGE_VI[row['stage']]} {'MUA' if plan['side'] == 'LONG' else 'BÁN'} theo quy tắc, nhưng mức lỗ "
                          f"{risk:g} USD KHÔNG đủ cho lot tối thiểu 0.01 (1 oz)")
        row["headline"] += f" · mức lỗ {risk:g} USD KHÔNG đủ lot tối thiểu"
        row.setdefault("warnings", []).append(f"mức lỗ {risk:g} USD không đủ cho 0.01 lot ở mọi dừng lỗ: không vào được với mức lỗ này")
    elif len(fit) < len(lots):
        row["chart_plan"] = keep_stops(plan, fit)
        row["chart_plan"]["card_extra"] = plan["card_extra"][:-1] + [head + body + ". Hình chỉ vẽ phương án vào được."]
        row["headline"] += f" · mức lỗ {risk:g} USD: chỉ dừng lỗ {', '.join(fit)} đủ lot 0.01"
    return lots


def exposure_lines(rows):
    """Đồng tiền xuất hiện cùng hướng ở từ hai cặp trở lên trong nhóm CÓ KẾ HOẠCH và SẮP KÍCH HOẠT: coi như một ý tưởng, không cộng dồn rủi ro."""
    by = {}
    for r in rows:
        if r["stage"] not in ("READY", "NEAR") or not r.get("side"):
            continue
        sg = 1 if r["side"] == "LONG" else -1
        by.setdefault(r["pair"][:3], []).append((r["pair"], sg))
        by.setdefault(r["pair"][3:], []).append((r["pair"], -sg))
    out = []
    for ccy in sorted(by):
        for label, want in (("mạnh lên", 1), ("yếu đi", -1)):
            ps = [display(p) + (" mua" if (p[:3] == ccy) == (want > 0) else " bán") for p, sg in by[ccy] if sg == want]
            if len(ps) >= 2:
                out.append(f"{ccy} {label} ở {len(ps)} cặp: {', '.join(ps)}")
    return out


# ---------------------------------------------------------------- báo cáo

def _plan_lines(pair: str, plan: dict):
    if not plan:
        return []
    out = [f"giá hiện tại (đóng cửa nến vào lệnh cuối) ≈ {fp(pair, plan['entry'])}; vào ở giá đóng cửa của nến kích hoạt hoặc giá mở cửa nến kế"]
    for o in plan["options"]:
        out.append(f"dừng lỗ {o['name']} {fp(pair, o['stop'])} ({o['atr']} ATR khung chính) → mục tiêu đầu {fp(pair, o['target'])} "
                   f"({o['basis']}), RR ≈ {o['rr']} sau phí giả định")
    return out


def _chart_lines(pair: str, cp: dict):
    """Kế hoạch để vẽ thành các đoạn ngắn cho báo cáo (cùng con số với hình): điểm vào, rồi dừng lỗ và mục tiêu đầu của từng phương án."""
    e = cp["entry"]
    out = ["vào ≈ " + fp(pair, e["price"]) + (" (mốc kích hoạt, chưa phải điểm vào)" if e.get("kind") == "ref" else " (giá đóng cửa hiện tại)")]
    for o in cp["stops"]:
        if cp["targets"]:
            t = cp["targets"][cp["main"][o["name"]]]
            out.append(f"dừng lỗ {o['name']} {fp(pair, o['price'])} ({o['atr']} ATR khung chính) → mục tiêu {fp(pair, t['price'])} "
                       f"({t['basis']}), RR ≈ {t['rr'].get(o['name'])}")
        else:
            out.append(f"dừng lỗ {o['name']} {fp(pair, o['price'])} ({o['atr']} ATR khung chính)")
    if not cp["targets"]:
        out.append(f"chưa có mục tiêu ({cp.get('no_target') or 'chưa kéo Fibo extension'}) nên không có RR")
    return out


def _ref_block(L, rows, intro):
    """Mục 'Kế hoạch tham khảo' cho nhóm SẮP KÍCH HOẠT và THEO DÕI: mỗi cặp một dòng kế hoạch (và hình), hoặc vì sao không vẽ."""
    L.append("")
    L.append(intro)
    for r in rows:
        head = f"- {r['name']} · {'MUA' if r['side'] == 'LONG' else 'BÁN'}: "
        if r.get("chart_plan"):
            L.append(head + "; ".join(_chart_lines(r["pair"], r["chart_plan"])) + (f" · {r['lot_note']}" if r.get("lot_note") else "")
                     + (f" · hình: {r['plan_image']}" if r.get("plan_image") else ""))
        else:
            L.append(head + "không vẽ kế hoạch vì " + (r.get("chart_skip") or "không dựng được kế hoạch"))
        for w in r["warnings"]:
            L.append(f"  - lưu ý: {w}")


def lag_line(rows):
    """Dòng cảnh báo khi các khung của một cặp dừng ở thời điểm khác nhau (CSV cũ mới lẫn lộn khi quét bằng --no-fetch); None nếu không có."""
    bad = [r for r in rows if r.get("frame_lag")]
    if not bad:
        return None
    return ("> **DỮ LIỆU LỆCH THỜI ĐIỂM:** " + "; ".join(f"{r['name']}: {r['frame_lag']}" for r in bad)
            + ". Kết quả của các cặp này có thể sai: tải lại rồi quét lại.")


def build_report(rows, meta) -> str:
    L = []
    n = len(rows)
    gold = any(r["pair"] == GOLD for r in rows)
    fx_n = sum(1 for r in rows if r["pair"] != GOLD)
    upto = f"nến đã đóng đến {meta['data_until']} ({meta['tz']})"
    if not gold:
        L.append(f"# Quét FOREX · {n} cặp · {upto} · bộ khung 4h + 1h, vào lệnh 15m")
    elif fx_n:
        L.append(f"# Quét FOREX · {fx_n} cặp tiền và XAUUSD · {upto} · bộ khung 4h + 1h, vào lệnh 15m (XAUUSD: 1d + 4h, vào lệnh 1h)")
    else:
        L.append(f"# Quét vàng XAUUSD · {upto} · bộ khung 1d + 4h, vào lệnh 1h")
    srcs = ["Yahoo Finance (nến dựng lại, không có khối lượng, có thể lệch vài pip so với sàn của bạn)."] if fx_n else []
    gold_row = next((r for r in rows if r["pair"] == GOLD), None)
    binance = (gold_row or {}).get("price_source") == "binance-index-XAUUSDT"      # --no-fetch có thể đọc CSV của sàn
    if gold:
        srcs.append("XAUUSD: " + ("không tải hoặc không phân tích được." if gold_row["stage"] == "ERROR" else
                                  "giá CHỈ SỐ XAUUSDT của Binance, không phải giá sàn (lệch vài USD)." if binance else
                                  "CSV nguồn khác hoặc không ghi nguồn: đối chiếu với sàn của bạn."))
    L.append(f"Nguồn: {' '.join(srcs)} Thị trường: {meta['market']} (bán khống được). Spread giả định: {meta['spread_text']}. "
             f"Thời điểm quét: {meta['generated']}.")
    trend_head = "Xu hướng chính (bối cảnh · chính)" if gold else "Xu hướng chính (4h · 1h)"
    cnt = {k: sum(1 for r in rows if r["stage"] == k) for k in STAGE_ORDER}
    L.append("")
    L.append("**Tóm tắt:** " + " · ".join(f"{STAGE_VI[k]} {cnt[k]}" for k in STAGE_ORDER if cnt[k] or k != "ERROR"))
    if meta.get("stale"):
        L.append("")
        L.append(f"> **DỮ LIỆU CŨ:** nến vào lệnh cuối của {meta['stale']} cặp đóng cửa cách đây hơn {STALE_HOURS:g} giờ (thường là thị trường đóng "
                 f"cửa cuối tuần, hoặc nguồn dữ liệu chậm). Kết quả chỉ phản ánh lần đóng cửa gần nhất: quét lại khi thị trường mở và trước "
                 f"khi quyết định.")
    if lag_line(rows):
        L += ["", lag_line(rows)]
    by = {k: [r for r in rows if r["stage"] == k] for k in STAGE_ORDER}
    if by["READY"]:
        L.append("")
        L.append(f"## {STAGE_VI['READY']} ({len(by['READY'])})")
        for r in by["READY"]:
            L.append(f"- **{r['name']} · {'MUA' if r['side'] == 'LONG' else 'BÁN'}** · xu hướng chính: {r['trend']}")
            L.append(f"  - {r['waiting']}")
            for ln in _plan_lines(r["pair"], r["plan"]):
                L.append(f"  - {ln}")
            if r.get("lot_note"):
                L.append(f"  - {r['lot_note']}")
            if r.get("plan_image"):
                L.append(f"  - hình kế hoạch (điểm vào, dừng lỗ, mục tiêu): {r['plan_image']}")
            for w in r["warnings"]:
                L.append(f"  - lưu ý: {w}")
            if r.get("age_hours") is not None and r["age_hours"] > STALE_HOURS:
                L.append(f"  - lưu ý: nến cuối đóng cửa cách đây {r['age_hours']:.1f} giờ (dữ liệu cũ)")
    if by["NEAR"]:
        L.append("")
        L.append(f"## {STAGE_VI['NEAR']} ({len(by['NEAR'])})")
        L.append(f"| Cặp | Hướng | {trend_head} | Đang chờ |")
        L.append("|---|---|---|---|")
        for r in by["NEAR"]:
            L.append(f"| {r['name']} | {'MUA' if r['side'] == 'LONG' else 'BÁN'} | {r['trend']} | {r['waiting']} |")
        _ref_block(L, by["NEAR"], "**Kế hoạch tham khảo** (mốc kích hoạt là điểm vào tốt nhất có thể: nến kích hoạt đóng cửa càng xa mốc thì RR càng kém; "
                                  "chưa phải điểm vào, chỉ vào khi nến đã đóng cửa kích hoạt):")
    if by["WATCH"]:
        L.append("")
        L.append(f"## {STAGE_VI['WATCH']} ({len(by['WATCH'])})")
        L.append(f"| Cặp | Hướng | {trend_head} | Đang chờ |")
        L.append("|---|---|---|---|")
        for r in by["WATCH"]:
            L.append(f"| {r['name']} | {'MUA' if r['side'] == 'LONG' else 'BÁN'} | {r['trend']} | {r['waiting']} |")
        _ref_block(L, by["WATCH"], "**Kế hoạch tham khảo của nhóm THEO DÕI** (còn nhiều bước chờ nên mốc vào và dừng lỗ dịch theo giá và EMA; chưa có mục tiêu "
                                   "extension khi chưa phá P1; không phải điểm vào):")
    if by["BLOCKED"]:
        L.append("")
        L.append(f"## {STAGE_VI['BLOCKED']} ({len(by['BLOCKED'])})")
        L.append("| Cặp | Hướng | Lý do |")
        L.append("|---|---|---|")
        for r in by["BLOCKED"]:
            L.append(f"| {r['name']} | {'MUA' if r['side'] == 'LONG' else 'BÁN'} | {r['reason'] or r['waiting']} |")
    if by["OUT"]:
        L.append("")
        L.append(f"## {STAGE_VI['OUT']} ({len(by['OUT'])})")
        L.append(f"| Cặp | {trend_head} | Vì sao |")
        L.append("|---|---|---|")
        for r in by["OUT"]:
            L.append(f"| {r['name']} | {r['trend']} | {r['reason']} |")
    if by["ERROR"]:
        L.append("")
        L.append(f"## {STAGE_VI['ERROR']} ({len(by['ERROR'])})")
        for r in by["ERROR"]:
            L.append(f"- {r['name']}: {r['reason']}")
        L.append("Cặp lỗi chưa được đọc: tải lại, hoặc nhờ người dùng xuất CSV nến 15m, 1h, 4h của cặp đó từ nền tảng của họ."
                 + (" XAUUSD cần CSV 1h, 4h, 1d." if any(r["pair"] == GOLD for r in by["ERROR"]) else ""))
    ex = exposure_lines(rows)
    if ex:
        L.append("")
        L.append("## Trùng đồng tiền (CÓ KẾ HOẠCH và SẮP KÍCH HOẠT)")
        for e in ex:
            L.append(f"- {e}")
        L.append("Các cặp chung một đồng tiền cùng hướng là gần như một ý tưởng: đừng cộng rủi ro từng lệnh vượt hạn mức ngày/tháng "
                 "(`chart-risk-plan`)." + (" XAU/USD được tính vào phía USD (vàng chỉ tương quan một phần với USD)."
                                          if any("XAU/USD" in e for e in ex) else ""))
    L.append("")
    L.append("## Lưu ý")
    L.append("- Mỗi nhóm là KỊCH BẢN có điều kiện theo đúng trạng thái bộ skill tính trên nến đã đóng, không phải lời khuyên đầu tư và không phải "
             "lệnh. Backtest cơ học của bộ quy tắc chưa thấy lợi thế (`chart-playbook/references/backtest-summary.md`); quét nhiều cặp cùng "
             "lúc càng dễ gặp tín hiệu do ngẫu nhiên.")
    if any(r["pair"] not in CALIBRATED and r["pair"] != GOLD for r in rows):
        L.append("- Dấu * = cặp chéo ngoài mẫu hiệu chỉnh của hồ sơ FX (9 cặp: EUR/USD, GBP/USD, USD/JPY, AUD/USD, USD/CAD, USD/CHF, "
                 "NZD/USD, EUR/JPY, GBP/JPY). Tham số theo ATR nên không phụ thuộc đơn vị giá, nhưng chưa được kiểm trên các cặp này.")
    if gold:
        on = "giá chỉ số Binance, không phải giá sàn" if binance else "dữ liệu CSV của lượt quét"
        L.append(f"- XAU/USD: hồ sơ gold (1d + 4h, vào 1h) trên {on}; 1 lot = 100 oz, tối thiểu 0.01; hồ "
                 "sơ [ADD] mới đo trên khoảng một năm, chưa backtest. Spread thật của sàn đặt bằng `--spread-map XAUUSD=N` (1 pip vàng = "
                 "0.10 USD/oz).")
    if fx_n:
        L.append("- RR đã trừ spread giả định; cặp chéo như GBP/NZD, EUR/NZD thường có spread rộng hơn cặp chính, hãy đặt spread thật của sàn "
                 "(`--spread-pips`, `--spread-map`) rồi quét lại trước khi tin RR.")
    L.append("- Chưa xét: lịch tin tức và quyết định lãi suất, swap, trượt giá, ký quỹ. Nếu một cặp vừa dính 3 lệnh dừng lỗ liên tiếp thì bỏ qua "
             "cặp đó (nghỉ) dù bảng ghi gì (`chart-risk-plan`).")
    return "\n".join(L)


# ---------------------------------------------------------------- chạy cả lượt quét

def drop_old_plan(pair_dir: str, name: str = "ke-hoach.json") -> None:
    """Xóa tệp kế hoạch mà lượt quét trước đã ghi vào cùng thư mục, chỉ đúng tệp đó: cặp nay đứng ngoài, bị chặn hoặc lỗi dữ liệu thì không
    được còn kế hoạch cũ để vẽ hay đọc nhầm."""
    path = os.path.join(pair_dir, name)
    if os.path.isfile(path):
        os.remove(path)


# ---------------------------------------------------------------- dọn lượt quét cũ (v1.12.3; quét forex và quét TPS dùng chung)

SCAN_NAME = re.compile(r"\d{8}-\d{4}(?:\d{2})?")               # thư mục lượt quét đặt tên theo ngày giờ: 20261221-1400
SUMMARY_FILES = ("quet.json", "tps.json")                       # ghi sau cùng: có tệp này thì lượt quét đã xong
RESULT_FILES = ("a.json", "bao-cao.txt")
IMAGE_FILES = ("du-yeu-to.png", "du-yeu-to-1h.png")                                # hình đủ yếu tố của quét TPS: cũng là kết quả chi tiết
CANDLE_FILES = ("m15.csv", "h1.csv", "h4.csv", "d1.csv")
KEEP_SCANS = 1                                                  # [ADD] người dùng chốt ngày 24/12/2026: lượt cũ chỉ giữ tóm tắt


def downloaded_pairs(scan_dir: str) -> set:
    """Các cặp mà nến trong thư mục lượt quét là do script tải về (ghi ở quet.json, tps.json). Nến người dùng tự xuất rồi chép vào không có tên ở đây."""
    out = set()
    for name in SUMMARY_FILES:
        try:
            with open(os.path.join(scan_dir, name), encoding="utf-8") as fh:
                out.update(json.load(fh)["meta"].get("downloaded") or [])
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass
    return out


def tidy_old_scans(out_dir: str, pairs, keep: int = KEEP_SCANS, log=print) -> int:
    """Rút các lượt quét cũ hơn nằm cạnh out_dir về phần tóm tắt (quet.*, tps.*, ke-hoach.json, tps-ke-hoach.json) để thư mục kết quả không tăng
    mãi. Trả về số tệp đã xóa.

    Mỗi cặp trong pairs (vừa quét được) chỉ còn nến và kết quả chi tiết ở `keep` lượt mới nhất; keep = 0 là không dọn. Cặp lỗi hoặc không có trong lượt
    này thì giữ dữ liệu cũ. Chỉ xét thư mục tên ngày giờ, đã quét xong và cũ hơn lượt này, nên đổi tên thư mục là giữ được cả lượt. Chỉ xóa tệp do
    script ghi: nến người dùng tự chép vào và mọi tệp khác được giữ nguyên."""
    root, name = os.path.split(os.path.abspath(out_dir))
    if keep < 1 or not SCAN_NAME.fullmatch(name):
        return 0
    older = sorted((n for n in os.listdir(root) if SCAN_NAME.fullmatch(n) and n < name
                    and any(os.path.isfile(os.path.join(root, n, s)) for s in SUMMARY_FILES)), reverse=True)
    own = {n: downloaded_pairs(os.path.join(root, n)) for n in older}
    removed = size = failed = 0
    for pair in pairs:
        full = [n for n in older if any(os.path.isfile(os.path.join(root, n, pair, x)) for x in RESULT_FILES + IMAGE_FILES + CANDLE_FILES)]
        for n in full[keep - 1:]:
            pdir = os.path.join(root, n, pair)
            for x in RESULT_FILES + IMAGE_FILES + (CANDLE_FILES if pair in own[n] else ()):
                path = os.path.join(pdir, x)
                if not os.path.isfile(path):
                    continue
                try:
                    n_bytes = os.path.getsize(path)
                    os.remove(path)
                except OSError:                                 # đang mở trong chương trình khác: để lượt sau dọn
                    failed += 1
                else:
                    removed, size = removed + 1, size + n_bytes
            with contextlib.suppress(OSError):                  # chỉ xóa được khi thư mục cặp đã rỗng
                os.rmdir(pdir)
    if removed:
        log(f"Dọn lượt quét cũ trong {root}: xóa {removed} tệp nến và kết quả chi tiết ({size / 1048576:.1f} MB), giữ bảng tóm tắt và kế hoạch "
            "(muốn giữ đủ thì --keep-scans 0).")
    if failed:
        log(f"{failed} tệp của lượt quét cũ chưa xóa được (có thể đang mở); lượt quét sau sẽ thử lại.")
    return removed


def run_scan(pairs, out_dir, fetch=True, market="margin", tz=7.0, spread=None, spread_map=None, workers=3, render=False, now=None, log=print,
             plan_only=False, keep=None, risk=None):
    os.makedirs(out_dir, exist_ok=True)
    spread_map = spread_map or {}
    now = now or datetime.now(timezone.utc)
    fetch_msgs = {}
    if fetch:
        n_fx = sum(1 for p in pairs if p != GOLD)
        what = " và ".join(x for x in (f"{n_fx} cặp từ Yahoo Finance" if n_fx else "", "XAUUSD từ giá chỉ số Binance" if GOLD in pairs else "") if x)
        log(f"Tải nến {what} (GET công khai, {workers} luồng)...")
        with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
            for pair, (ok, msg) in zip(pairs, pool.map(lambda p: fetch_pair(p, out_dir), pairs)):
                fetch_msgs[pair] = (ok, msg)
                if not ok:
                    log(f"  {pair}: LỖI tải: {msg}")
    rows, results = [], {}
    for pair in pairs:
        pdir = os.path.join(out_dir, pair)
        try:
            drop_old_plan(pdir)
            if fetch and not fetch_msgs.get(pair, (False, ""))[0]:
                rows.append({"pair": pair, "name": display(pair), "stage": "ERROR", "reason": "không tải được nến: " + fetch_msgs[pair][1],
                             "side": None, "waiting": "", "trend": "", "setups": [], "blockers": [], "warnings": [], "plan": None})
                continue
            ov = cost_overrides(pair, spread, spread_map)
            res, note, frames = analyze_pair(pair, pdir, market, tz, ov)
            a_json = os.path.join(pdir, "a.json")
            with open(a_json, "w", encoding="utf-8") as fh:
                json.dump(res, fh, ensure_ascii=False, indent=1, default=str)
            with open(os.path.join(pdir, "bao-cao.txt"), "w", encoding="utf-8") as fh:
                fh.write(c.format_report(res) + "\n")
            row = classify(pair, res, lambda p=pdir, j=a_json: a_trigger_check(p, j), now, make_plan_fn(pair, frames, market, tz, ov),
                           lambda hypo=False, p=pdir, j=a_json: a_ref_check(p, j, hypo))
            if note:
                row["warnings"].append(note)
            row["frame_lag"] = "; ".join(g["text"] for g in res.get("frame_lags") or [])
            if pair == GOLD:                                    # lot tối thiểu 0.01: ghi vào thẻ, bảng; dừng lỗ không vào được thì không vẽ
                row["price_source"] = (res.get("data_source") or {}).get("id")
                apply_gold_lots(row, res, risk)
            row["files"] = {"analysis": a_json, "report": os.path.join(pdir, "bao-cao.txt"), "dir": pdir}
            if row.get("chart_plan"):                           # kế hoạch để vẽ: điểm vào, dừng lỗ, mục tiêu (render_chart.py plan đọc tệp này)
                row["files"]["plan"] = os.path.join(pdir, "ke-hoach.json")
                with open(row["files"]["plan"], "w", encoding="utf-8") as fh:
                    json.dump(row["chart_plan"], fh, ensure_ascii=False, indent=1, default=str)
            results[pair] = res
        except Exception as exc:                               # noqa: BLE001  - một cặp lỗi không được làm sập cả lượt quét
            row = {"pair": pair, "name": display(pair), "stage": "ERROR", "reason": f"không phân tích được: {type(exc).__name__}: {exc}",
                   "side": None, "waiting": "", "trend": "", "setups": [], "blockers": [], "warnings": [], "plan": None}
        rows.append(row)
    ok_rows = [r for r in rows if r["stage"] != "ERROR"]
    times = sorted(r["last_time"] for r in ok_rows if r.get("last_time"))
    stale = sum(1 for r in ok_rows if r.get("age_hours") is not None and r["age_hours"] > STALE_HOURS)
    parts = []
    fx_pairs = [p for p in pairs if p != GOLD]
    if fx_pairs:
        sp_used = sorted({spread_map.get(p, spread) for p in fx_pairs}, key=lambda x: (x is None, x))
        parts.append(", ".join("2 pip mặc định" if s is None else f"{s:g} pip" for s in sp_used) + " khứ hồi")
    if GOLD in pairs:
        parts.append(f"XAUUSD {spread_map[GOLD]:g} pip vàng (0.10 USD/oz)" if GOLD in spread_map else "XAUUSD phí 0.005%/chiều")
    spread_text = " · ".join(parts)
    meta = {"data_until": times[-1] if times else "?", "tz": f"UTC{tz:+g}", "market": market, "stale": stale, "spread_text": spread_text,
            "generated": now.astimezone(timezone(timedelta(hours=tz))).strftime("%Y-%m-%d %H:%M"),
            "downloaded": sorted(downloaded_pairs(out_dir) | {p for p, (ok, _msg) in fetch_msgs.items() if ok})}
    rows.sort(key=lambda r: (STAGE_ORDER[r["stage"]], pairs.index(r["pair"])))
    if render:
        render_candidates(rows, out_dir, log, plan_only, keep)
    report = build_report(rows, meta)
    with open(os.path.join(out_dir, "quet.md"), "w", encoding="utf-8") as fh:
        fh.write(report + "\n")
    with open(os.path.join(out_dir, "quet.json"), "w", encoding="utf-8") as fh:
        json.dump({"version": VERSION, "meta": meta, "rows": rows}, fh, ensure_ascii=False, indent=1, default=str)
    return rows, meta, report


def keep_args(keep):
    """Đối số --keep chuyển cho render_chart.py (None: để render_chart.py dùng mặc định, giữ 1 bộ hình mới nhất của mỗi cặp)."""
    return [] if keep is None else ["--keep", str(int(keep))]


def render_candidates(rows, out_dir, log=print, plan_only=False, keep=None):
    """Vẽ bằng render_chart.py (cần matplotlib): hình kế hoạch (điểm vào, dừng lỗ, mục tiêu, mũi tên) cho cặp CÓ KẾ HOẠCH, SẮP KÍCH HOẠT và THEO DÕI có kế
    hoạch để vẽ; rồi ba hình khung chính, vào lệnh và bối cảnh cho cặp CÓ KẾ HOẠCH và SẮP KÍCH HOẠT (bỏ qua khi plan_only)."""
    for r in rows:
        if r["stage"] not in ("READY", "NEAR", "WATCH") or "files" not in r:
            continue
        if r.get("chart_plan") and r["files"].get("plan"):
            cmd = [sys.executable, "-B", "-I", os.path.join(HERE, "render_chart.py"), "plan", "--spec", r["files"]["plan"],
                   "--analysis", r["files"]["analysis"], "--dir", r["files"]["dir"], *keep_args(keep)]
            p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
            if p.returncode == 3:
                log("Không vẽ được hình: Python đang dùng không có matplotlib (python -m pip install matplotlib, nên dùng môi trường ảo).")
                return
            pngs = [ln.strip() for ln in (p.stdout or "").splitlines() if ln.strip().lower().endswith(".png")]
            r["plan_image"] = pngs[0] if (p.returncode == 0 and pngs) else None
            log(f"  {r['name']}: " + ("hình kế hoạch" if r["plan_image"] else f"lỗi vẽ hình kế hoạch (mã {p.returncode}): {(p.stderr or '').strip()[-160:]}"))
        if plan_only or r["stage"] == "WATCH":
            continue
        cmd = [sys.executable, "-B", "-I", os.path.join(HERE, "render_chart.py"), "auto", "--analysis", r["files"]["analysis"],
               "--dir", r["files"]["dir"], "--headline", r["headline"], *keep_args(keep)]
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
        if p.returncode == 3:
            log("Không vẽ được hình: Python đang dùng không có matplotlib (python -m pip install matplotlib, nên dùng môi trường ảo).")
            return
        r["images"] = [ln.strip() for ln in (p.stdout or "").splitlines() if ln.strip().lower().endswith(".png")]
        log(f"  {r['name']}: " + (f"{len(r['images'])} hình" if p.returncode == 0 else f"lỗi vẽ (mã {p.returncode})"))


# ---------------------------------------------------------------- tự kiểm tra (không cần mạng)

def _fake_res(**kw):
    """Kết quả analyze tối thiểu cho classify: BIAS mua, hai khung đồng thuận, không cờ nào."""
    def frame(label, **x):
        d = {"label": label, "last_close": 1.1, "last_close_time": "2026-12-17 10:00", "ema34": 1.0995, "ema89": 1.095, "atr14": 0.002,
             "distance": {"d34_atr": 0.5, "d89_atr": 2.0, "extended": False, "side": "ABOVE"}, "side_flips": {"count": 0, "window": 13, "whipsaw": False},
             "divergences": [], "depth_robustness": {"class_used": "SHALLOW"}, "scales": {"detail": {"legs": {"direction": "UP"}}}}
        d.update(x)
        return d
    res = {"tz": "UTC+7", "bias": {"bias": "LONG_ONLY", "side": "LONG", "primary_trend": "UP", "alignment": "AGREE", "entry_agreement": "AGREE",
                                   "context_agreement": "AGREE", "notes": [],
                                   "trend_frames": {"context": "H4", "primary": "H1", "context_state": "UP", "primary_state": "UP", "agreement": "AGREE"}},
           "frames": {"primary": frame("H1"), "entry": frame("M15"), "context": frame("H4")}, "setups": {"A": {"state": "WAIT_PULLBACK", "side": "LONG",
                      "bars_on_trend_side": 5}, "B": {"detail": {"state": "NO_C1"}, "primary": {"state": "NO_C1"}}}}
    for k, v in kw.items():
        res[k] = v
    return res


def _fake_b(state, **plan_kw):
    plan = {"anchors": {"P0": 1.08, "P1": 1.10, "P2": 1.09}, "extension_ready": True, "entry_ref": 1.10,
            "stops": {"wide": 1.0885, "tight": 1.0990}, "stops_atr": {"wide": 5.5, "tight": 0.5}}
    plan.update(plan_kw)
    return {"detail": {"status": {"state": state, "zone": [1.099, 1.101], "bars_since_break": 4}, "plan": plan}, "primary": {"state": "NO_C1"}}


def _fake_pc(rr=2.4, price=1.13):
    """plan_check giả của analyze: TP1 theo extension của chu kỳ."""
    return {"targets": {"tp1": {"level": 1.618, "price": price, "rr": rr}}}



def _rejects(tok: str) -> bool:
    try:
        parse_pairs(tok, gold=True)
    except ValueError:
        return True
    return False


def selftest() -> int:
    fails = 0

    def check(name, cond, extra=""):
        nonlocal fails
        print(("OK   " if cond else "FAIL ") + name + ("" if cond else f"  [{extra}]"))
        fails += 0 if cond else 1

    # danh sách cặp
    check("danh sách mặc định: 24 cặp tiền không trùng rồi đến XAUUSD (25 mã)",
          len(FX_PAIRS) == 24 and len(set(FX_PAIRS)) == 24 and WATCHLIST == FX_PAIRS + ("XAUUSD",))
    check("mọi cặp tiền là FX của bộ skill (asset_kind) và gồm 8 tiền chính; XAUUSD là vàng (hồ sơ gold)",
          all(c.asset_kind(p) == "fx" and p[:3] in c._FX_MAJOR and p[3:] in c._FX_MAJOR for p in FX_PAIRS) and c.asset_kind(GOLD) == "gold")
    check("thứ tự cặp tiền đúng như người dùng đưa (EUR/USD đầu, NZD/CAD cuối)", FX_PAIRS[0] == "EURUSD" and FX_PAIRS[-1] == "NZDCAD" and FX_PAIRS[7] == "EURGBP")
    check("9 cặp hiệu chỉnh đều nằm trong danh sách", CALIBRATED <= set(FX_PAIRS))
    bad = 0
    for tok in ("XAUUSD", "XAU/USD"):
        try:
            parse_pairs(tok)
        except ValueError:
            bad += 1
    check("parse_pairs: lượt quét forex nhận vàng (XAU/USD, XAUUSDm), quét TPS thì không; BTCUSDT và XAGUSD vẫn bị từ chối",
          bad == 2 and parse_pairs("XAU/USD, xauusdm; eurusd", gold=True) == ["XAUUSD", "EURUSD"]
          and all(_rejects(t) for t in ("BTCUSDT", "XAGUSD", "XAUUSDT", "PAXGUSDT")), str(bad))
    check("parse_spread_map nhận XAUUSD khi quét forex", parse_spread_map("XAUUSD=3, GBPNZD=4", gold=True) == {"XAUUSD": 3.0, "GBPNZD": 4.0})
    check("phí: --spread-pips không áp cho vàng (giữ 0.005%/chiều); --spread-map XAUUSD=3 thay phí giả định; cặp tiền như cũ",
          cost_overrides("XAUUSD", 1.5, {}) == {} and cost_overrides("XAUUSD", 1.5, {"XAUUSD": 3.0}) == {"spread_pips": 3.0, "fee_pct_side": 0.0}
          and cost_overrides("EURUSD", 1.5, {}) == {"spread_pips": 1.5} and cost_overrides("EURUSD", None, {}) == {}
          and cost_overrides("GBPNZD", 1.5, {"GBPNZD": 4.0}) == {"spread_pips": 4.0})
    check("parse_pairs hiểu EUR/USD, gbpusd, USD-JPY và bỏ trùng", parse_pairs("EUR/USD, gbpusd; USD-JPY eurusd") == ["EURUSD", "GBPUSD", "USDJPY"])
    bad = False
    try:
        parse_pairs("BTCUSDT")
    except ValueError:
        bad = True
    check("parse_pairs từ chối mã không phải cặp tiền", bad)
    check("parse_spread_map", parse_spread_map("GBPNZD=4, EUR/NZD=3.5") == {"GBPNZD": 4.0, "EURNZD": 3.5})
    check("fp: JPY 3 số lẻ, XAUUSD 2 (analyze_gold.py dùng chung), còn lại 5",
          fp("USDJPY", 161.4) == "161.400" and fp("EURUSD", 1.1) == "1.10000" and fp("XAUUSD", 3603.1449) == "3603.14")
    sk = os.path.join(HERE, "..", "..", "chart-fx-scan", "SKILL.md")
    if os.path.isfile(sk):
        txt = open(sk, encoding="utf-8").read()
        miss = [display(p) for p in WATCHLIST if display(p) not in txt]
        check("SKILL.md của chart-fx-scan nêu đủ 24 cặp và XAU/USD như WATCHLIST", not miss, str(miss))

    # xếp loại bằng kết quả giả
    now = datetime(2026, 12, 17, 4, 0, tzinfo=timezone.utc)                 # 11:00 UTC+7, một giờ sau nến cuối (10:00)
    r = classify("EURUSD", _fake_res(), None, now)
    check("A WAIT_PULLBACK -> THEO DÕI", r["stage"] == "WATCH" and "chờ giá hồi về vùng hai EMA" in r["waiting"], str(r["stage"]))
    check("tuổi dữ liệu tính đúng (1 giờ)", r["age_hours"] == 1.0, str(r["age_hours"]))
    r = classify("EURUSD", _fake_res(setups={"A": {"state": "PULLED_BACK", "side": "LONG", "pullback_bars": 3, "pullback_extreme": 1.092,
                                                  "invalid_level": 1.088}, "B": {"detail": {"state": "NO_C1"}}}))
    check("A PULLED_BACK -> SẮP KÍCH HOẠT, nêu hủy và cực trị", r["stage"] == "NEAR" and "1.08800" in r["waiting"] and "1.09200" in r["waiting"], r["waiting"])
    r = classify("EURUSD", _fake_res(setups={"A": {"state": "INVALID", "side": "LONG", "reason": "x"}, "B": {"detail": {"state": "NO_C1"}}}))
    check("A INVALID và không có B -> THEO DÕI (có hướng, chưa có setup)", r["stage"] == "WATCH" and "chưa có setup" in r["waiting"])
    fr = _fake_res()
    fr["bias"].update(bias="STAND_ASIDE", side=None)
    fr["bias"]["trend_frames"].update(agreement="CONFLICT", context_state="DOWN")
    r = classify("EURUSD", fr)
    check("hai khung ngược hướng -> ĐỨNG NGOÀI với lý do", r["stage"] == "OUT" and "ngược hướng" in r["reason"] and "4h giảm" in r["reason"], r["reason"])
    fr = _fake_res()
    fr["bias"].update(bias="STAND_ASIDE", side=None)
    fr["bias"]["trend_frames"].update(primary_state="UNCLEAR", agreement="PRIMARY_UNCLEAR")
    r = classify("EURUSD", fr)
    check("khung chính chưa rõ -> ĐỨNG NGOÀI", r["stage"] == "OUT" and "chưa rõ hướng" in r["reason"], r["reason"])
    check("cặp chéo ngoài mẫu hiệu chỉnh có dấu *", classify("GBPNZD", _fake_res())["name"] == "GBP/NZD*" and classify("EURUSD", _fake_res())["name"] == "EUR/USD")
    # setup B
    r = classify("EURUSD", _fake_res(setups={"A": {"state": "NO_DATA"}, "B": _fake_b("WAIT_BREAK")}))
    check("B WAIT_BREAK -> THEO DÕI, nêu P1", r["stage"] == "WATCH" and "1.10000" in r["waiting"], r["waiting"])
    r = classify("EURUSD", _fake_res(setups={"A": {"state": "NO_DATA"}, "B": _fake_b("BROKEN")}))
    check("B BROKEN -> THEO DÕI, nêu vùng test", r["stage"] == "WATCH" and "1.09900–1.10100" in r["waiting"], r["waiting"])
    r = classify("EURUSD", _fake_res(setups={"A": {"state": "NO_DATA"}, "B": _fake_b("RETEST_IN_ZONE")}))
    check("B RETEST_IN_ZONE -> SẮP KÍCH HOẠT, nêu mốc phá hụt", r["stage"] == "NEAR" and "phá hụt" in r["waiting"] and "1.09900" in r["waiting"], r["waiting"])
    PF = lambda e, s: _fake_pc()                                            # noqa: E731  plan_fn giả: mọi dừng lỗ đều có TP1 với RR 2.4
    bt = lambda **kw: _fake_res(setups={"A": {"state": "NO_DATA"}, "B": _fake_b("TRIGGER", **kw)})   # noqa: E731
    r = classify("EURUSD", bt(), None, now, PF)
    p = r["plan"] or {}
    check("B TRIGGER: chỉ dừng lỗ rộng (5.75 ATR) cách giá vào từ 1 ATR, RR lấy từ plan_check -> CÓ KẾ HOẠCH",
          r["stage"] == "READY" and [o["name"] for o in p.get("options", [])] == ["rộng"] and p["options"][0]["rr"] == 2.4
          and p["options"][0]["atr"] == 5.75 and p["entry"] == 1.1, str(r["plan"]))
    check("B TRIGGER: ghi tuổi nến kích hoạt (nến 1h cuối đóng lúc 10:00, quét lúc 11:00)", "cách đây 60 phút" in r["waiting"], r["waiting"])
    r = classify("EURUSD", bt(), None, None, lambda e, s: None)
    check("B TRIGGER nhưng không mục tiêu nào cho RR >= 1 -> KHÔNG VÀO ĐƯỢC", r["stage"] == "BLOCKED" and "RR chưa đạt chuẩn" in r["waiting"], r["waiting"])
    r = classify("EURUSD", bt(stops={"wide": 1.0995, "tight": 1.0999}), None, None, PF)
    check("B TRIGGER nhưng mọi dừng lỗ cách giá vào dưới 1 ATR khung chính -> KHÔNG VÀO ĐƯỢC", r["stage"] == "BLOCKED", r["waiting"])
    check("B TRIGGER mà không có plan_fn thì không coi là kế hoạch", classify("EURUSD", bt(), None, None, None)["stage"] == "BLOCKED")
    r = classify("EURUSD", bt(extension_ready=False), None, None,
                 lambda e, s: {"targets": None, "obstacle_target": {"price": 1.12, "rr": 1.7, "usable": True}})
    check("B TRIGGER khi chu kỳ chưa xác nhận: mục tiêu theo cản vẫn dùng được, có ghi chú",
          r["stage"] == "READY" and r["plan"]["options"][0]["basis"] == "đỉnh/đáy cũ gần nhất" and "chưa xác nhận" in r["waiting"], r["waiting"])
    r = classify("EURUSD", bt(), None, None, lambda e, s: {"targets": None, "c1_end_target": {"price": 1.1, "rr": 0.0, "usable": False}})
    check("mục tiêu điểm cuối C1 không dùng được (RR < 1) thì không tính", r["stage"] == "BLOCKED")
    check("best_target: TP1 extension trước, không có gì thì None",
          best_target(_fake_pc())["basis"] == "extension của chu kỳ" and best_target({"targets": None}) is None and best_target(None) is None)
    ge = bt()
    ge["bias"]["entry_agreement"] = "COUNTER"
    r = classify("EURUSD", ge, None, None, PF)
    check("B TRIGGER trên khung chính mà khung vào ngược phía -> vẫn vào (người dùng 26/12: kích hoạt 1h thì không xét 15m)", r["stage"] == "READY", r["waiting"])
    gb = bt()
    gb["frames"]["primary"]["distance"] = {"d34_atr": 4.5, "d89_atr": 6.5, "extended": True, "side": "ABOVE"}
    r = classify("EURUSD", gb, None, None, PF)
    check("quá xa EMA cùng phía xu thế -> bị chặn, không đuổi", r["stage"] == "BLOCKED" and "quá xa EMA" in r["waiting"], r["waiting"])
    gb["frames"]["primary"]["distance"] = {"d34_atr": -4.5, "d89_atr": -6.5, "extended": True, "side": "BELOW"}
    check("quá xa EMA ở phía ngược xu thế thì không chặn", classify("EURUSD", gb, None, None, PF)["stage"] == "READY")
    gd = bt()
    gd["frames"]["primary"]["divergences"] = [{"type": "bearish_divergence", "status": "STANDING"}]
    check("phân kỳ giảm còn hiệu lực chặn lệnh mua", classify("EURUSD", gd, None, None, PF)["stage"] == "BLOCKED")
    gd["frames"]["primary"]["divergences"] = [{"type": "bearish_divergence", "status": "FAILED"}]
    check("phân kỳ đã thất bại thì không chặn", classify("EURUSD", gd, None, None, PF)["stage"] == "READY")
    gs = bt()
    gs["frames"]["primary"]["depth_robustness"] = {"class_used": "REVERSAL_RISK"}
    rs = classify("EURUSD", gs, None, None, PF)
    check("C2 hồi quá 76.4% chặn lệnh", "76.4%" in " ".join(rs["blockers"]) and rs["stage"] == "BLOCKED")
    gsel = _fake_res(bias={"bias": "SHORT_ONLY", "side": "SHORT", "primary_trend": "DOWN", "alignment": "AGREE", "entry_agreement": "AGREE", "notes": [],
                           "trend_frames": {"context": "H4", "primary": "H1", "context_state": "DOWN", "primary_state": "DOWN", "agreement": "AGREE"}},
                     setups={"A": {"state": "NO_DATA"}, "B": _fake_b("TRIGGER", stops={"wide": 1.1115, "tight": 1.1010})})
    gsel["frames"]["primary"]["scales"] = {"detail": {"legs": {"direction": "DOWN"}}}
    check("lệnh bán: B TRIGGER với dừng lỗ phía trên giá vào -> CÓ KẾ HOẠCH", classify("EURUSD", gsel, None, None, PF)["stage"] == "READY")
    gsel["frames"]["primary"]["divergences"] = [{"type": "bullish_convergence", "status": "STANDING"}]
    check("hội tụ tăng còn hiệu lực chặn lệnh bán", classify("EURUSD", gsel, None, None, PF)["stage"] == "BLOCKED")
    gx = bt()
    gx["frames"]["primary"]["scales"] = {"detail": {"legs": {"direction": "DOWN"}}}
    check("B có C1 ngược hướng BIAS thì bỏ qua B", classify("EURUSD", gx, None, None, PF)["setups"] == [] and classify("EURUSD", gx, None, None, PF)["stage"] == "WATCH")
    gw = _fake_res()
    gw["frames"]["entry"]["side_flips"] = {"count": 5, "window": 13, "whipsaw": True}
    check("giá đổi phía nhiều lần chỉ cảnh báo, không đổi nhóm", classify("EURUSD", gw)["stage"] == "WATCH" and "đi ngang quanh EMA" in " ".join(classify("EURUSD", gw)["warnings"]))
    gn = _fake_res(setups={"A": {"state": "PULLED_BACK", "side": "LONG", "pullback_bars": 1, "pullback_extreme": 1.09, "invalid_level": 1.08},
                           "B": {"detail": {"state": "NO_C1"}}})
    gn["frames"]["primary"]["distance"] = {"d34_atr": 4.5, "d89_atr": 6.5, "extended": True, "side": "ABOVE"}
    rn = classify("EURUSD", gn)
    check("đang SẮP KÍCH HOẠT nhưng quá xa EMA: nêu đang bị chặn", rn["stage"] == "NEAR" and "hiện đang bị chặn" in rn["waiting"], rn["waiting"])
    check("age_text: dưới 90 phút nêu phút, hơn thì nêu giờ",
          age_text({"tz": "UTC+7"}, {"last_close_time": "2026-12-17 10:00"}, datetime(2026, 12, 17, 3, 15, tzinfo=timezone.utc)) == " (cách đây 15 phút)"
          and age_text({"tz": "UTC+7"}, {"last_close_time": "2026-12-17 10:00"}, datetime(2026, 12, 17, 6, 0, tzinfo=timezone.utc)) == " (cách đây 3.0 giờ)"
          and age_text({"tz": "UTC+7"}, {"last_close_time": "2026-12-17 10:00"}, None) == "")
    # setup A TRIGGER dùng kết quả RR do render_chart.entry_rr trả về
    a_ok = {"ok": True, "entry": 1.1, "basis": "c1_end", "stop_t": 1.0965, "stop_w": 1.0885, "risk_t": 0.0035, "risk_w": 0.0115,
            "targets": [1.104, 1.12], "rr_t": [0.8, 4.0], "rr_w": [0.3, 1.5]}
    ga = _fake_res(setups={"A": {"state": "TRIGGER", "side": "LONG", "invalid_level": 1.09}, "B": {"detail": {"state": "NO_C1"}}})
    r = classify("EURUSD", ga, lambda: a_ok)
    pa = r["plan"] or {}
    check("A TRIGGER với RR đạt chuẩn -> CÓ KẾ HOẠCH, phương án dừng lỗ sát (1.75 ATR) và rộng (5.75 ATR) tới P1",
          r["stage"] == "READY" and [o["name"] for o in pa.get("options", [])] == ["sát", "rộng"] and pa["options"][0]["rr"] == 4.0
          and pa["options"][1]["rr"] == 1.5 and pa["options"][0]["target"] == 1.12, str(r["plan"]))
    r = classify("EURUSD", ga, lambda: dict(a_ok, ok=False))
    check("A TRIGGER nhưng RR không đạt -> KHÔNG VÀO ĐƯỢC", r["stage"] == "BLOCKED" and "RR chưa đạt chuẩn" in r["waiting"] and r["plan"] is None)
    r = classify("EURUSD", ga, lambda: {"ok": None, "error": "thiếu dữ liệu"})
    check("A TRIGGER chưa đánh giá được RR -> không coi là kế hoạch", r["stage"] == "BLOCKED" and "chưa đánh giá được RR" in r["waiting"])
    a_ext = dict(a_ok, basis="extension", targets=[1.105, 1.13], rr_t=[0.4, 3.0], rr_w=[0.5, 2.0])
    r = classify("EURUSD", ga, lambda: a_ext)
    check("A TRIGGER theo extension lấy mức đầu cho RR >= 1", r["stage"] == "READY" and r["plan"]["options"][0]["target"] == 1.13
          and r["plan"]["options"][0]["basis"] == "extension của chu kỳ", str(r["plan"]))
    gboth = _fake_res(setups={"A": {"state": "PULLED_BACK", "side": "LONG", "pullback_bars": 2, "pullback_extreme": 1.09, "invalid_level": None},
                              "B": _fake_b("TRIGGER")})
    r = classify("EURUSD", gboth, None, None, lambda e, s: _fake_pc())
    check("A và B cùng còn hiệu lực: lấy nhóm gần điểm vào nhất (B TRIGGER) và ghi cả hai", r["stage"] == "READY" and "A:" in r["waiting"] and "B:" in r["waiting"])
    # kế hoạch để vẽ hình (v1.9): cùng con số với bảng, đúng phía, không đổi nhóm của cặp nào
    import render_chart as rc

    def same_numbers(plan, cp):
        """Mỗi phương án của dòng chữ trong bảng có đúng dừng lỗ, mục tiêu đầu và RR trong kế hoạch vẽ."""
        for o in plan["options"]:
            st_ = next((x for x in cp["stops"] if abs(x["price"] - o["stop"]) < 1e-9), None)
            if st_ is None:
                return False
            t_ = cp["targets"][cp["main"][st_["name"]]]
            if abs(t_["price"] - o["target"]) > 1e-9 or abs(t_["rr"][st_["name"]] - o["rr"]) > 1e-9:
                return False
        return True
    s_ahead = rc.trigger_rr(100.0, 102.0, -1, 90.0, 103.0, 1.0, 2.0, [95.0, 92.0, 120.0, 85.0], [], 0.0, 4)
    ch = a_chart("EURUSD", s_ahead, 2.0, "15m", False, "close")
    check("a_chart bán, P1 còn phía trước: hai dừng lỗ, mục tiêu cản 95, 92 rồi điểm cuối C1 90 (mục tiêu chính của cả hai), RR như trigger_rr",
          [o["name"] for o in ch["stops"]] == ["sát", "rộng"] and [t["price"] for t in ch["targets"]] == [95.0, 92.0, 90.0]
          and ch["main"] == {"sát": 2, "rộng": 2} and [t["basis"] for t in ch["targets"]] == ["cản gần", "cản gần", "điểm cuối C1"]
          and ch["targets"][2]["rr"] == {"sát": 4.35, "rộng": 3.33} and ch["entry"] == {"price": 100.0, "kind": "close"}, str(ch))
    check("a_chart: kế hoạch qua kiểm tra phía của render_chart.validate_plan", rc.validate_plan(dict(ch, side="SHORT", stage="READY")) == [])
    che = a_chart("EURUSD", rc.trigger_rr(100.0, 98.0, +1, 95.0, 96.0, 1.0, 2.0, [], [99.0, 130.0, 104.0, 112.0], 0.0, 4), 2.0, "15m", True, "ref", 100.0, 97.0)
    check("a_chart mua theo extension, chưa kích hoạt: mức 99 đã qua bị loại, mục tiêu 104, 112, 130; điểm vào là mốc tham khảo kèm điều kiện và mốc hủy",
          [t["price"] for t in che["targets"]] == [104.0, 112.0, 130.0] and che["main"] == {"sát": 0, "rộng": 0}
          and che["entry"]["kind"] == "ref" and "trên cả hai EMA" in che["entry"]["trigger"] and che["cancel"]["price"] == 97.0
          and all(t["basis"] == "extension của chu kỳ" for t in che["targets"]), str(che))
    check("a_chart: điểm cuối C1 đã bị vượt và chưa có mức extension -> không có kế hoạch (BNBUSDT 18/01/2026)",
          a_chart("BNBUSDT", rc.trigger_rr(946.79, 940.0, +1, 923.93, 930.0, 4.0, 12.0, [900.0, 920.0], [], 1.0, 2), 12.0, "1h", True, "close") is None)
    check("a_chart: mọi mục tiêu RR < 1 -> không có kế hoạch",
          a_chart("EURUSD", rc.trigger_rr(100.0, 98.0, +1, 95.0, 96.0, 1.0, 2.0, [], [100.5], 0.0, 4), 2.0, "15m", True, "close") is None)
    chx = a_chart("EURUSD", rc.trigger_rr(100.0, 99.5, +1, 95.0, 90.0, 0.5, 3.0, [], [101.0, 150.0, 120.0], 0.0, 4), 3.0, "15m", True, "close")
    check("a_chart: dừng lỗ sát dưới 1 ATR khung chính bị loại; dừng lỗ rộng lấy mức thứ hai (120) làm mục tiêu chính",
          [o["name"] for o in chx["stops"]] == ["rộng"] and chx["main"] == {"rộng": 1} and chx["targets"][1]["price"] == 120.0, str(chx))
    chm = a_chart("EURUSD", rc.trigger_rr(100.0, 102.0, -1, 90.0, 102.3, 1.0, 2.0, [95.0, 92.0], [], 0.0, 4), 2.0, "15m", False, "close")
    check("a_chart: dừng lỗ sát và rộng trùng giá thì gộp một đường 'sát và rộng'",
          len(chm["stops"]) == 1 and chm["stops"][0]["name"] == "sát và rộng" and chm["main"] == {"sát và rộng": 2}
          and chm["targets"][2]["rr"] == {"sát và rộng": 4.35}, str(chm))
    plan_b = {"anchors": {"P0": 1.08, "P1": 1.10, "P2": 1.09}, "stops": {"wide": 1.09, "tight": 1.096}, "entry_ref": 1.10}
    st_b = {"state": "TRIGGER", "zone": [1.099, 1.101]}
    pf2 = lambda e, s_: {"targets": {"tp1": {"price": 1.12, "rr": round(0.02 / abs(e - s_), 2)}, "tp2": {"price": 1.14, "rr": round(0.04 / abs(e - s_), 2)}}}  # noqa: E731
    chb = b_chart("EURUSD", plan_b, st_b, 1.1, 1, 0.002, "1h", pf2, "close")
    check("b_chart: hai dừng lỗ, mục tiêu TP1 1.12 và TP2 1.14 của extension, RR theo từng dừng lỗ, khung chính, có P1 và vùng test",
          [o["name"] for o in chb["stops"]] == ["sát", "rộng"] and [t["price"] for t in chb["targets"]] == [1.12, 1.14]
          and chb["targets"][0]["rr"] == {"sát": 5.0, "rộng": 2.0} and chb["main"] == {"sát": 0, "rộng": 0} and chb["frame"] == "primary"
          and chb["p1"] == 1.10 and chb["zone"] == [1.099, 1.101] and rc.validate_plan(dict(chb, side="LONG", stage="READY")) == [], str(chb))
    chr_ = b_chart("EURUSD", plan_b, st_b, 1.1, 1, 0.002, "1h", pf2, "ref")
    check("b_chart chưa kích hoạt: điểm vào là mốc tham khảo, kèm điều kiện test lại và mốc hủy (phá hụt) dưới vùng test",
          chr_["entry"]["kind"] == "ref" and "vùng test lại" in chr_["entry"]["trigger"] and chr_["cancel"]["price"] == 1.099, str(chr_["entry"]))
    check("b_chart: không có plan_fn hoặc không mục tiêu đạt chuẩn thì không có kế hoạch",
          b_chart("EURUSD", plan_b, st_b, 1.1, 1, 0.002, "1h", None, "close") is None
          and b_chart("EURUSD", plan_b, st_b, 1.1, 1, 0.002, "1h", lambda e, s_: None, "close") is None)
    a_near_r = rc.trigger_rr(1.0995, 1.092, +1, 1.12, 1.0885, 0.0005, 0.002, [1.105], [], 0.0, 5)
    ref_ok = dict(a_near_r, level=1.0995, invalid_level=1.088)
    gnear = _fake_res(setups={"A": {"state": "PULLED_BACK", "side": "LONG", "pullback_bars": 3, "pullback_extreme": 1.092, "invalid_level": 1.088},
                              "B": {"detail": {"state": "NO_C1"}}})
    rn = classify("EURUSD", gnear, None, None, None, lambda: ref_ok)
    cpn = rn["chart_plan"] or {}
    check("A PULLED_BACK có RR đạt chuẩn tại mốc EMA: vẫn SẮP KÍCH HOẠT, có kế hoạch vẽ (mốc tham khảo, mốc hủy, phía MUA), hợp lệ",
          rn["stage"] == "NEAR" and cpn.get("side") == "LONG" and cpn.get("stage") == "NEAR" and cpn["entry"]["kind"] == "ref"
          and cpn["entry"]["price"] == 1.0995 and cpn["cancel"]["price"] == 1.088 and rn["chart_skip"] == ""
          and rc.validate_plan(cpn) == [] and rn["plan"] is None, str(rn["chart_skip"]))
    check("nhóm SẮP KÍCH HOẠT không đổi dù có hay không có kế hoạch vẽ",
          classify("EURUSD", gnear)["stage"] == "NEAR" and classify("EURUSD", gnear, None, None, None, lambda: {"ok": None, "error": "x"})["stage"] == "NEAR")
    r0 = classify("EURUSD", gnear)
    check("không có hàm tính thì không vẽ, nêu lý do", r0["chart_plan"] is None and "chưa dựng được" in r0["chart_skip"], r0["chart_skip"])
    r1 = classify("EURUSD", gnear, None, None, None, lambda: {"ok": None, "error": "thiếu dữ liệu X"})
    check("hàm tính báo lỗi thì không vẽ, nêu đúng lỗi", r1["chart_plan"] is None and r1["chart_skip"] == "thiếu dữ liệu X", r1["chart_skip"])
    low_ref = dict(rc.trigger_rr(1.0995, 1.0985, +1, 1.1005, 1.098, 0.0005, 0.002, [], [], 0.0, 5), level=1.0995, invalid_level=1.088)
    r2 = classify("EURUSD", gnear, None, None, None, lambda: low_ref)
    check("tại mốc EMA vẫn không phương án nào đạt RR >= 1 và 1 ATR khung chính -> không vẽ, nêu lý do",
          r2["chart_plan"] is None and "cũng không có phương án" in r2["chart_skip"], r2["chart_skip"])
    gnx = _fake_res(setups=gnear["setups"])
    gnx["frames"]["primary"]["distance"] = {"d34_atr": 4.5, "d89_atr": 6.5, "extended": True, "side": "ABOVE"}
    r3 = classify("EURUSD", gnx, None, None, None, lambda: ref_ok)
    check("SẮP KÍCH HOẠT nhưng lúc này đang bị chặn (quá xa EMA): không vẽ kế hoạch, nêu bị chặn bởi gì",
          r3["stage"] == "NEAR" and r3["chart_plan"] is None and r3["chart_skip"].startswith("hiện đang bị chặn bởi") and "quá xa EMA" in r3["chart_skip"], r3["chart_skip"])
    rr_ = classify("EURUSD", ga, lambda: a_ok)
    check("A TRIGGER đạt chuẩn: kế hoạch vẽ (điểm vào là giá đóng cửa) cùng con số với dòng chữ của bảng, hợp lệ",
          rr_["stage"] == "READY" and rr_["chart_plan"]["entry"]["kind"] == "close" and same_numbers(rr_["plan"], rr_["chart_plan"])
          and rc.validate_plan(rr_["chart_plan"]) == [] and rr_["chart_plan"]["cancel"] is None, str(rr_["chart_plan"]))
    rbr = classify("EURUSD", bt(), None, now, PF)
    check("B TRIGGER đạt chuẩn: kế hoạch vẽ trên khung chính, cùng con số với dòng chữ của bảng, có P1 và vùng test",
          rbr["stage"] == "READY" and rbr["chart_plan"]["frame"] == "primary" and same_numbers(rbr["plan"], rbr["chart_plan"])
          and rbr["chart_plan"]["p1"] == 1.10 and rbr["chart_plan"]["zone"] == [1.099, 1.101] and rc.validate_plan(rbr["chart_plan"]) == [],
          str(rbr["chart_plan"]))
    rbn = classify("EURUSD", _fake_res(setups={"A": {"state": "NO_DATA"}, "B": _fake_b("RETEST_IN_ZONE")}), None, None, PF)
    check("B RETEST_IN_ZONE: kế hoạch vẽ tại P1 làm mốc tham khảo, mốc hủy dưới vùng test, nhóm vẫn SẮP KÍCH HOẠT",
          rbn["stage"] == "NEAR" and rbn["chart_plan"]["entry"] == {"price": 1.10, "kind": "ref", "trigger": rbn["chart_plan"]["entry"]["trigger"]}
          and rbn["chart_plan"]["cancel"]["price"] == 1.099 and rbn["chart_plan"]["setup"] == "B", str(rbn["chart_skip"]))
    gab = _fake_res(setups={"A": gnear["setups"]["A"], "B": _fake_b("RETEST_IN_ZONE")})
    rab = classify("EURUSD", gab, None, None, PF, lambda: {"ok": None, "error": "x"})
    check("A và B cùng SẮP KÍCH HOẠT, A không vẽ được: lấy kế hoạch của B", rab["stage"] == "NEAR" and (rab["chart_plan"] or {}).get("setup") == "B")
    rab2 = classify("EURUSD", gab, None, None, lambda e, s_: None, lambda: {"ok": None, "error": "lỗi A"})
    check("A và B cùng SẮP KÍCH HOẠT, cả hai không vẽ được: nêu lý do của cả hai",
          rab2["chart_plan"] is None and "A: lỗi A" in rab2["chart_skip"] and "B:" in rab2["chart_skip"], rab2["chart_skip"])
    fro = _fake_res()
    fro["bias"].update(bias="STAND_ASIDE", side=None)
    r_out = classify("EURUSD", fro)
    check("cặp ĐỨNG NGOÀI không có kế hoạch vẽ và không cần lý do", r_out["stage"] == "OUT" and r_out["chart_plan"] is None and r_out["chart_skip"] == "")
    r_w0 = classify("EURUSD", _fake_res())
    check("THEO DÕI (A chờ nhịp hồi) chưa có hàm tính: không vẽ, nêu lý do",
          r_w0["stage"] == "WATCH" and r_w0["chart_plan"] is None and "chưa dựng được" in r_w0["chart_skip"], r_w0["chart_skip"])
    r_none = classify("EURUSD", _fake_res(setups={"A": {"state": "INVALID", "side": "LONG", "reason": "x"}, "B": {"detail": {"state": "NO_C1"}}}))
    check("THEO DÕI mà không có setup nào đang chờ: không vẽ, nêu lý do",
          r_none["stage"] == "WATCH" and r_none["chart_plan"] is None and "chưa có setup" in r_none["chart_skip"], r_none["chart_skip"])
    # THEO DÕI (1.9.1): A chờ nhịp hồi (chỉ dừng lỗ rộng, cực trị nhịp hồi chưa biết), B chờ phá hoặc đã phá chờ test lại
    hypo_r = rc.trigger_rr(1.0995, 1.0995, +1, 1.12, 1.0885, 0.0005, 0.002, [1.105], [], 0.0, 5)
    ref_w = dict(hypo_r, level=1.0995, invalid_level=None)
    calls_w = []

    def ref_fn_w(hypo=False):
        calls_w.append(hypo)
        return ref_w
    rw_a = classify("EURUSD", _fake_res(), None, None, None, ref_fn_w)
    cpw = rw_a["chart_plan"] or {}
    check("THEO DÕI A chờ nhịp hồi: hàm tính được gọi với hypo=True, vẫn THEO DÕI, kế hoạch chỉ có dừng lỗ rộng, mục tiêu cản rồi điểm cuối C1, điều kiện nêu cả nhịp hồi, hợp lệ",
          calls_w == [True] and rw_a["stage"] == "WATCH" and cpw.get("stage") == "WATCH" and cpw.get("setup") == "A"
          and [o["name"] for o in cpw["stops"]] == ["rộng"] and cpw["main"] == {"rộng": 1} and cpw["cancel"] is None
          and cpw["entry"]["trigger"].startswith("giá hồi về vùng hai EMA, rồi nến 15m đóng cửa trên cả hai EMA")
          and rc.validate_plan(cpw) == [] and rw_a["chart_skip"] == "", str(rw_a["chart_skip"]))
    gwx = _fake_res()
    gwx["frames"]["primary"]["distance"] = {"d34_atr": 4.5, "d89_atr": 6.5, "extended": True, "side": "ABOVE"}
    rw_b = classify("EURUSD", gwx, None, None, None, ref_fn_w)
    check("THEO DÕI nhưng lúc này đang bị chặn (quá xa EMA): không vẽ, nêu bị chặn bởi gì",
          rw_b["stage"] == "WATCH" and rw_b["chart_plan"] is None and rw_b["chart_skip"].startswith("hiện đang bị chặn bởi"), rw_b["chart_skip"])
    wrong_r = dict(rc.trigger_rr(1.0870, 1.0870, +1, 1.12, 1.0885, 0.0005, 0.002, [1.105], [], 0.0, 5), level=1.0870, invalid_level=None)
    rw_c = classify("EURUSD", _fake_res(), None, None, None, lambda hypo=False: wrong_r)
    check("THEO DÕI: mốc EMA nằm dưới dừng lỗ cấu trúc của lệnh mua (dừng lỗ sai phía) thì không vẽ, không lấy RR theo khoảng cách tuyệt đối",
          rw_c["chart_plan"] is None and "cũng không có phương án" in rw_c["chart_skip"], rw_c["chart_skip"])
    a_wrong = dict(a_ok, lean=1, stop_t=1.1030, risk_t=0.0030)                 # dừng lỗ sát nằm TRÊN điểm vào của lệnh mua
    check("dừng lỗ sai phía bị loại ở cả dòng chữ của bảng (a_plan_hint) lẫn kế hoạch vẽ (a_chart)",
          [o["name"] for o in a_plan_hint("EURUSD", a_wrong, 0.002)["options"]] == ["rộng"]
          and [o["name"] for o in a_chart("EURUSD", a_wrong, 0.002, "15m", True, "close")["stops"]] == ["rộng"])
    nt_fn = lambda e, s_: None                                                  # noqa: E731  chưa có mục tiêu nào (chưa kéo extension)
    rw_d = classify("EURUSD", _fake_res(setups={"A": {"state": "NO_DATA"}, "B": _fake_b("WAIT_BREAK", extension_ready=False, invalid_if_close_beyond=1.09)}),
                    None, None, nt_fn)
    cpd = rw_d["chart_plan"] or {}
    check("THEO DÕI B chờ nến phá P1: kế hoạch có dừng lỗ nhưng KHÔNG mục tiêu, không RR, ghi lý do chưa kéo extension, mốc hủy là đáy C2, khung chính, hợp lệ",
          rw_d["stage"] == "WATCH" and cpd.get("setup") == "B" and cpd["targets"] == [] and cpd["main"] == {} and "chưa kéo Fibo extension" in cpd["no_target"]
          and [o["name"] for o in cpd["stops"]] == ["rộng"] and cpd["cancel"]["price"] == 1.09 and cpd["frame"] == "primary"
          and cpd["entry"]["trigger"].startswith("nến 1h đóng cửa trên 1.10000 (phá C1)") and rc.validate_plan(cpd) == [], str(rw_d["chart_skip"]))
    rw_e = classify("EURUSD", _fake_res(setups={"A": {"state": "NO_DATA"}, "B": _fake_b("WAIT_BREAK", extension_ready=True)}), None, None, nt_fn)
    check("THEO DÕI B mà extension đã sẵn sàng nhưng không mục tiêu nào đạt RR >= 1: không vẽ (không ép kèo)",
          rw_e["chart_plan"] is None and "cũng không có dừng lỗ" in rw_e["chart_skip"], rw_e["chart_skip"])
    rw_f = classify("EURUSD", _fake_res(setups={"A": {"state": "NO_DATA"}, "B": _fake_b("BROKEN")}), None, None, lambda e, s_: _fake_pc())
    cpf_ = rw_f["chart_plan"] or {}
    check("THEO DÕI B đã phá chờ test lại, extension sẵn sàng: kế hoạch có mục tiêu theo extension, điều kiện nêu vùng test lại, hợp lệ",
          rw_f["stage"] == "WATCH" and [t["price"] for t in cpf_["targets"]] == [1.13] and "giá quay lại vùng test lại 1.09900–1.10100" in cpf_["entry"]["trigger"]
          and cpf_["cancel"]["price"] == 1.099 and "no_target" not in cpf_ and rc.validate_plan(cpf_) == [], str(rw_f["chart_skip"]))
    check("kế hoạch THEO DÕI không có mục tiêu: validate_plan chỉ nhận cho THEO DÕI",
          rc.validate_plan(dict(cpd, stage="NEAR")) != [] and rc.validate_plan(dict(cpd, no_target=None)) != [])
    meta_w = {"data_until": "2026-12-17 10:00", "tz": "UTC+7", "market": "margin", "stale": 0, "spread_text": "2 pip mặc định khứ hồi", "generated": "2026-12-17 10:10"}
    rep_w = build_report([dict(rw_d, plan_image="nhận định/EURUSD/EURUSD_20261217-1000_1h_ke-hoach.png"), dict(rw_b, pair="GBPUSD", name="GBP/USD"),
                          dict(rw_a, pair="AUDUSD", name="AUD/USD")], meta_w)
    check("báo cáo: THEO DÕI có mục 'Kế hoạch tham khảo của nhóm THEO DÕI': kế hoạch chưa có mục tiêu nêu rõ không có RR, cặp bị chặn nêu vì sao không vẽ",
          "**Kế hoạch tham khảo của nhóm THEO DÕI**" in rep_w and "chưa có mục tiêu (chưa có nến 1h đóng cửa trên 1.10000" in rep_w and "nên không có RR" in rep_w
          and "không vẽ kế hoạch vì hiện đang bị chặn bởi" in rep_w and "mục tiêu 1.12000 (điểm cuối C1)" in rep_w, rep_w[-1100:])
    meta_t = {"data_until": "2026-12-17 10:00", "tz": "UTC+7", "market": "margin", "stale": 0, "spread_text": "2 pip mặc định khứ hồi", "generated": "2026-12-17 10:10"}
    near_img = dict(rn, plan_image="nhận định/EURUSD/EURUSD_20261217-1000_15m_ke-hoach.png")
    rep_t = build_report([near_img, dict(r3, pair="GBPUSD", name="GBP/USD")], meta_t)
    check("báo cáo: SẮP KÍCH HOẠT có mục 'Kế hoạch tham khảo' nêu mốc, dừng lỗ, mục tiêu, đường dẫn hình; cặp bị chặn nêu vì sao không vẽ",
          "**Kế hoạch tham khảo**" in rep_t and "vào ≈ 1.09950 (mốc kích hoạt, chưa phải điểm vào)" in rep_t and "ke-hoach.png" in rep_t
          and "không vẽ kế hoạch vì hiện đang bị chặn bởi" in rep_t and "dừng lỗ sát" in rep_t, rep_t[-900:])
    # trùng đồng tiền và sắp xếp
    rows = [{"pair": "EURUSD", "stage": "READY", "side": "LONG"}, {"pair": "GBPUSD", "stage": "NEAR", "side": "LONG"},
            {"pair": "USDJPY", "stage": "NEAR", "side": "SHORT"}, {"pair": "AUDNZD", "stage": "WATCH", "side": "LONG"}]
    ex = exposure_lines(rows)
    check("trùng đồng tiền: USD yếu đi ở 3 cặp, EUR chỉ một cặp nên không nêu", len(ex) == 1 and ex[0].startswith("USD yếu đi ở 3 cặp") and "USD/JPY bán" in ex[0], str(ex))
    check("cặp WATCH không tính vào trùng đồng tiền", not any("AUD" in e or "NZD" in e for e in ex))
    check("thứ tự nhóm: CÓ KẾ HOẠCH trước, ĐỨNG NGOÀI sau", STAGE_ORDER["READY"] < STAGE_ORDER["NEAR"] < STAGE_ORDER["WATCH"] < STAGE_ORDER["BLOCKED"] < STAGE_ORDER["OUT"])

    # đầu-cuối ngoại tuyến trên nến USDJPY thật đã lưu (chart-playbook/evals/usdjpy-fx-profile-real-data/files)
    # hai lưu ý của playbook (v1.12.2): C2 hồi sâu, phân kỳ ngược hướng ở khung bối cảnh 4h của cặp tiền; chỉ nhắc, không đổi nhóm
    gd = bt()
    gd["frames"]["primary"]["depth_robustness"] = {"robust": False, "class_used": "DEEP"}
    gd["frames"]["primary"]["scales"] = {"primary": {"legs": {"direction": "UP", "class": "SHALLOW", "depth_max": 0.44}},
                                         "detail": {"legs": {"direction": "UP", "class": "DEEP", "depth_max": 0.63}}}
    rdeep, rflat = classify("EURUSD", gd, None, now, PF), classify("EURUSD", bt(), None, now, PF)
    check("C2 hồi sâu 63%: vẫn CÓ KẾ HOẠCH như cũ nhưng có lưu ý giảm khối lượng hoặc đứng ngoài; hồi nông thì không",
          rdeep["stage"] == rflat["stage"] == "READY" and rdeep["blockers"] == [] and any("C2 hồi sâu 63%" in w and "giảm khối lượng" in w for w in rdeep["warnings"])
          and not any("C2 hồi" in w for w in rflat["warnings"]), str(rdeep["warnings"]))

    def with_div(kind, status="STANDING", profile="fx", side=1):
        g = bt() if side > 0 else copy.deepcopy(gsel)
        g["asset_class"] = {"profile": profile}
        g["frames"]["primary"]["divergences"] = []
        g["frames"]["context"]["divergences"] = [{"type": kind, "status": status}]
        return classify("EURUSD", g, None, now, PF)
    dv_l, dv_s = with_div("bearish_divergence"), with_div("bullish_convergence", side=-1)
    quiet = [with_div("bearish_divergence", "FAILED"), with_div("bullish_convergence"), with_div("bearish_divergence", side=-1),
             with_div("bearish_divergence", profile="gold")]
    check("phân kỳ ngược hướng còn hiệu lực ở khung 4h của cặp tiền: có lưu ý ở cả lệnh mua và bán, không đổi nhóm; đã hỏng, cùng hướng, hồ sơ vàng thì không nhắc",
          dv_l["stage"] == dv_s["stage"] == "READY" and any("phân kỳ giảm còn hiệu lực ở khung bối cảnh 4h" in w for w in dv_l["warnings"])
          and any("hội tụ tăng còn hiệu lực ở khung bối cảnh 4h" in w for w in dv_s["warnings"])
          and not any("khung bối cảnh 4h" in w for x in quiet for w in x["warnings"]), str([dv_l["warnings"], dv_s["warnings"]]))
    rep_n = build_report([dict(near_img, warnings=["lưu ý thử"], frame_lag="khung bối cảnh H4 dừng ở 2026-11-17 09:00, thiếu ít nhất 120 nến")], meta_t)
    check("bảng quét in lưu ý ngay dưới cặp SẮP KÍCH HOẠT (trước đây chỉ in cho CÓ KẾ HOẠCH) và một dòng cảnh báo khi các khung lệch thời điểm",
          "  - lưu ý: lưu ý thử" in rep_n and "DỮ LIỆU LỆCH THỜI ĐIỂM:** EUR/USD: khung bối cảnh H4" in rep_n and "LỆCH THỜI ĐIỂM" not in rep_t)
    check("parse_pairs bỏ đuôi của sàn (EURUSDm, GBPJPY.r, USDJPY-ECN); hai cặp dính nhau thì báo lỗi chứ không âm thầm bỏ một cặp",
          parse_pairs("EURUSDm, GBPJPY.r; USDJPY-ECN", gold=True) == ["EURUSD", "GBPJPY", "USDJPY"]
          and all(_rejects(t) for t in ("EURUSD/GBPUSD", "EURUSD-GBPUSD", "EURUSDGBPUSD", "EURUSDT")))

    # dọn lượt quét cũ (v1.12.3)
    with tempfile.TemporaryDirectory() as tmp:
        def scan_dir(name, pairs=("EURUSD", "GBPUSD"), own=("EURUSD", "GBPUSD"), done=True, extra=()):
            for p in pairs:
                os.makedirs(os.path.join(tmp, name, p))
                for x in RESULT_FILES + CANDLE_FILES[:3] + ("ke-hoach.json",) + tuple(extra):
                    with open(os.path.join(tmp, name, p, x), "w", encoding="utf-8") as fh:
                        fh.write("x")
            if done:
                with open(os.path.join(tmp, name, "quet.json"), "w", encoding="utf-8") as fh:
                    json.dump({"meta": {"downloaded": list(own)}, "rows": []}, fh)

        def left(name, pair="EURUSD"):
            d = os.path.join(tmp, name, pair)
            return sorted(os.listdir(d)) if os.path.isdir(d) else None
        scan_dir("20261219-0800", extra=("ghi-chu.txt",))                 # có tệp riêng của người dùng
        scan_dir("20261220-0800", own=("GBPUSD",))                        # nến EURUSD do người dùng tự chép vào
        scan_dir("20261221-0800", done=False)                             # chưa có quet.json: đang quét dở
        scan_dir("20261222-0800")
        scan_dir("lượt muốn giữ")                                         # đã đổi tên
        scan_dir("20261223-0800")                                         # lượt vừa quét
        scan_dir("20261224-0800")                                         # mới hơn lượt vừa quét
        now_dir, full, said = os.path.join(tmp, "20261223-0800"), left("20261223-0800"), []
        off = [tidy_old_scans(now_dir, ["EURUSD"], 0, said.append), tidy_old_scans(os.path.join(tmp, "lượt muốn giữ"), ["EURUSD"], 1, said.append)]
        two = tidy_old_scans(now_dir, ["EURUSD"], 2, said.append)
        kept_two = left("20261222-0800")
        one = tidy_old_scans(now_dir, ["EURUSD"], 1, said.append)
        check("dọn lượt cũ: --keep-scans 0 hoặc thư mục không đặt tên theo ngày giờ thì không dọn; --keep-scans 2 giữ thêm một lượt",
              off == [0, 0] and two == 7 and kept_two == full and one == 5 and len(said) == 2 and "--keep-scans 0" in said[0], f"{off} {two} {one} {said}")
        check("dọn lượt cũ: chỉ xóa nến và kết quả chi tiết; giữ quet.json, ke-hoach.json, tệp riêng và nến do người dùng tự chép vào",
              left("20261222-0800") == ["ke-hoach.json"] and left("20261219-0800") == ["ghi-chu.txt", "ke-hoach.json"]
              and left("20261220-0800") == ["h1.csv", "h4.csv", "ke-hoach.json", "m15.csv"] and os.path.isfile(os.path.join(tmp, "20261222-0800", "quet.json")),
              str([left(n) for n in ("20261222-0800", "20261219-0800", "20261220-0800")]))
        check("dọn lượt cũ: lượt vừa quét, lượt mới hơn, lượt quét dở, lượt đã đổi tên và cặp không có trong lượt này còn đủ tệp",
              all(left(n) == full for n in ("20261223-0800", "20261224-0800", "20261221-0800", "lượt muốn giữ")) and left("20261222-0800", "GBPUSD") == full)
        real_remove, said = os.remove, []

        def locked(path):
            raise PermissionError("tệp đang mở")
        os.remove = locked
        try:
            stuck = tidy_old_scans(now_dir, ["GBPUSD"], 1, said.append)
        finally:
            os.remove = real_remove
        check("dọn lượt cũ: tệp đang bị chương trình khác mở thì báo và để lượt sau, không làm sập lượt quét",
              stuck == 0 and left("20261222-0800", "GBPUSD") == full and len(said) == 1 and "chưa xóa được" in said[0], str(said))
        os.remove(os.path.join(tmp, "20261222-0800", "GBPUSD", "ke-hoach.json"))
        tidy_old_scans(now_dir, ["GBPUSD"], 1, lambda *_: None)
        check("dọn lượt cũ: thư mục cặp không còn tệp nào thì xóa luôn", left("20261222-0800", "GBPUSD") is None and left("20261219-0800", "GBPUSD") is not None)

    fx_dir = os.path.join(HERE, "..", "evals", "usdjpy-fx-profile-real-data", "files")
    if os.path.isdir(fx_dir):
        with tempfile.TemporaryDirectory() as tmp:
            pdir = os.path.join(tmp, "USDJPY")
            os.makedirs(pdir)
            for frame in ("m15", "h1", "h4"):
                shutil.copy(os.path.join(fx_dir, f"usdjpy_{frame}_2026-12-17.csv"), os.path.join(pdir, f"{frame}.csv"))
            now_fx = datetime(2026, 12, 17, 3, 30, tzinfo=timezone.utc)    # 10:30 UTC+7: nến 15m cuối đóng lúc 10:00
            rows_fx, meta_fx, rep = run_scan(["USDJPY"], tmp, fetch=False, market="margin", tz=7.0, now=now_fx, log=lambda *_: None)
            r = rows_fx[0]
            check("USDJPY 17/12/2026 10:00: LONG_ONLY, setup A PULLED_BACK và B RETEST_IN_ZONE -> SẮP KÍCH HOẠT",
                  r["stage"] == "NEAR" and r["side"] == "LONG" and {s["setup"]: s["state"] for s in r["setups"]} == {"A": "PULLED_BACK", "B": "RETEST_IN_ZONE"},
                  str([(s["setup"], s["state"]) for s in r["setups"]]))
            check("USDJPY: bảng nêu mốc hủy A 161.818, cực trị nhịp hồi 162.086 và vùng test 162.073–162.207",
                  "161.818" in r["waiting"] and "162.086" in r["waiting"] and "162.073–162.207" in r["waiting"], r["waiting"])
            check("USDJPY: xu hướng chính 4h tăng · 1h tăng, đồng thuận", r["trend"] == "4h tăng · 1h tăng → đồng thuận", r["trend"])
            check("USDJPY: tuổi dữ liệu 0.5 giờ, không cũ", r["age_hours"] == 0.5 and meta_fx["stale"] == 0, str(r["age_hours"]))
            check("USDJPY: ghi a.json, bao-cao.txt, quet.md, quet.json",
                  all(os.path.isfile(os.path.join(tmp, f)) for f in ("quet.md", "quet.json", os.path.join("USDJPY", "a.json"), os.path.join("USDJPY", "bao-cao.txt"))))
            check("báo cáo quet.md có tiêu đề, nhóm SẮP KÍCH HOẠT và lưu ý không phải lời khuyên",
                  "# Quét FOREX · 1 cặp" in rep and "## SẮP KÍCH HOẠT (1)" in rep and "không phải lời khuyên đầu tư" in rep)
            check("USDJPY nằm trong mẫu hiệu chỉnh nên không có dấu *", "USD/JPY*" not in rep)
            cpf = r.get("chart_plan") or {}
            check("USDJPY 10:00: A không vẽ được nên lấy kế hoạch của B (MUA, khung 1h): vào mốc P1 162.140, dừng lỗ rộng 161.628 (3.83 ATR), "
                  "TP1 166.031 và TP2 172.186 theo extension của chu kỳ, RR 7.27 và 18.83, hợp lệ",
                  cpf.get("setup") == "B" and cpf.get("side") == "LONG" and cpf.get("frame") == "primary" and cpf["entry"]["price"] == 162.14
                  and cpf["entry"]["kind"] == "ref" and [(o["name"], round(o["price"], 3), o["atr"]) for o in cpf["stops"]] == [("rộng", 161.628, 3.83)]
                  and [(round(t["price"], 3), t["rr"]["rộng"]) for t in cpf["targets"]] == [(166.031, 7.27), (172.186, 18.83)]
                  and rc.validate_plan(cpf) == [], str(cpf)[:300])
            kh = os.path.join(tmp, "USDJPY", "ke-hoach.json")
            check("USDJPY: ghi ke-hoach.json đúng bằng kế hoạch trong kết quả, báo cáo có mục Kế hoạch tham khảo",
                  os.path.isfile(kh) and json.load(open(kh, encoding="utf-8")) == json.loads(json.dumps(cpf, default=str))
                  and "**Kế hoạch tham khảo**" in rep and "vào ≈ 162.140" in rep)
            for name, spoil in (("lech", "h4.csv"), ("loi", "h1.csv")):           # quét lại vào thư mục đã có kế hoạch cũ (v1.12.2)
                again = os.path.join(tmp, name, "USDJPY")
                shutil.copytree(os.path.join(tmp, "USDJPY"), again)
                with open(os.path.join(again, "ghi-chu.txt"), "w", encoding="utf-8") as fh:
                    fh.write("của người dùng")
                with open(os.path.join(again, spoil), encoding="utf-8") as fh:
                    lines = fh.read().splitlines()
                with open(os.path.join(again, spoil), "w", encoding="utf-8") as fh:
                    fh.write("\n".join(lines[:-60] if name == "lech" else ["hỏng"]) + "\n")
            _rl, _ml, rep_lag = run_scan(["USDJPY"], os.path.join(tmp, "lech"), fetch=False, tz=7.0, now=now_fx, log=lambda *_: None)
            check("USDJPY với khung 4h cũ hơn 60 nến: bảng nói rõ dữ liệu lệch thời điểm; lượt quét bình thường thì không",
                  "DỮ LIỆU LỆCH THỜI ĐIỂM" in rep_lag and "khung bối cảnh H4 dừng ở" in rep_lag and "LỆCH THỜI ĐIỂM" not in rep and r["frame_lag"] == "")
            re_, _me, _re = run_scan(["USDJPY"], os.path.join(tmp, "loi"), fetch=False, tz=7.0, now=now_fx, log=lambda *_: None)
            check("quét lại mà cặp lỗi dữ liệu: ke-hoach.json của lượt trước bị xóa, tệp khác trong thư mục giữ nguyên",
                  re_[0]["stage"] == "ERROR" and not os.path.isfile(os.path.join(tmp, "loi", "USDJPY", "ke-hoach.json"))
                  and os.path.isfile(os.path.join(tmp, "loi", "USDJPY", "ghi-chu.txt")) and os.path.isfile(kh), re_[0]["reason"])
            # chạy main() thật ba lượt liên tiếp, chỉ thay hàm tải bằng nến đã lưu (v1.12.3)
            net = {"ok": True}

            def fake_fetch(pair, out_dir, timeout=300):
                if net["ok"]:
                    os.makedirs(os.path.join(out_dir, pair), exist_ok=True)
                    for frame in ("m15", "h1", "h4"):
                        shutil.copy(os.path.join(fx_dir, f"usdjpy_{frame}_2026-12-17.csv"), os.path.join(out_dir, pair, f"{frame}.csv"))
                return net["ok"], "" if net["ok"] else "mất mạng"
            real_fetch, globals()["fetch_pair"] = fetch_pair, fake_fetch

            def turn(name, *extra):
                err = io.StringIO()
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                    rc_ = main(["--pairs", "USDJPY", "--out-dir", os.path.join(tmp, "luot", name), *extra])
                return rc_, err.getvalue()

            def has(name):
                return sorted(os.listdir(os.path.join(tmp, "luot", name, "USDJPY")))
            try:
                turn("20261217-1000")
                turn("20261217-1000", "--no-fetch", "--spread-pips", "1.5")       # quét lại cùng thư mục bằng spread thật: vẫn nhớ nến do script tải
                before = has("20261217-1000")
                _rc, told = turn("20261217-1100")
                after, newest = has("20261217-1000"), has("20261217-1100")
                net["ok"] = False
                rc_off, _t = turn("20261217-1200")
            finally:
                globals()["fetch_pair"] = real_fetch
            check("hai lượt quét liên tiếp: lượt mới đủ tệp, lượt trước chỉ còn kế hoạch và bảng tóm tắt, và có một câu báo đã dọn",
                  before == newest == ["a.json", "bao-cao.txt", "h1.csv", "h4.csv", "ke-hoach.json", "m15.csv"] and after == ["ke-hoach.json"]
                  and all(os.path.isfile(os.path.join(tmp, "luot", "20261217-1000", x)) for x in ("quet.md", "quet.json")) and "Dọn lượt quét cũ" in told,
                  f"{before} {after} {newest} {told[-200:]}")
            check("lượt quét hỏng vì mất mạng: không dọn gì, dữ liệu lượt trước còn nguyên", rc_off == 1 and has("20261217-1100") == newest)
            if importlib.util.find_spec("matplotlib"):
                cwd0 = os.getcwd()
                os.chdir(tmp)                                   # hình vào nhận định/<MÃ>/ của thư mục làm việc: không để bẩn thư mục đang đứng
                try:
                    rows_img, _m_, rep_img = run_scan(["USDJPY"], tmp, fetch=False, tz=7.0, now=now_fx, render=True, plan_only=True, log=lambda *_: None)
                finally:
                    os.chdir(cwd0)
                img = rows_img[0].get("plan_image")
                p_img = os.path.join(tmp, img) if img else ""
                png_ok = bool(img) and os.path.isfile(p_img) and open(p_img, "rb").read(8) == b"\x89PNG\r\n\x1a\n" and os.path.getsize(p_img) > 30000
                check("USDJPY 10:00: --render --plan-only vẽ đúng một hình kế hoạch (khung 1h, đuôi _ke-hoach) và báo cáo nêu đường dẫn",
                      png_ok and img.endswith("_1h_ke-hoach.png") and "_ke-hoach.png" in rep_img
                      and len(os.listdir(os.path.join(tmp, "nhận định", "USDJPY"))) == 1, str(img))
            else:
                print("BỎ QUA: không có matplotlib, chưa kiểm việc vẽ hình kế hoạch từ scan_fx.")
            # --keep chuyển nguyên cho render_chart.py (1.9.2): thay subprocess.run bằng bản giả để xem lệnh được dựng, không vẽ gì
            sent = []

            class _Done:
                returncode, stdout, stderr = 0, "nhận định/X/X_20261217-1000_1h_ke-hoach.png\n", ""
            real_run = subprocess.run
            subprocess.run = lambda cmd_, **kw_: (sent.append(list(cmd_)), _Done())[1]
            try:
                fake_row = {"stage": "NEAR", "name": "USD/JPY", "headline": "KẾT LUẬN: x", "chart_plan": {"side": "SHORT"},
                            "files": {"plan": "ke-hoach.json", "analysis": "a.json", "dir": "d"}}
                render_candidates([dict(fake_row)], tmp, log=lambda *_: None, keep=3)
                render_candidates([dict(fake_row)], tmp, log=lambda *_: None)
            finally:
                subprocess.run = real_run
            with_keep = [x_ for x_ in sent if "--keep" in x_]
            check("--keep N được chuyển cho cả hình kế hoạch lẫn ba hình khung; không truyền thì render_chart.py tự dùng mặc định (giữ 1 bộ)",
                  len(sent) == 4 and len(with_keep) == 2 and all(x_[x_.index("--keep") + 1] == "3" for x_ in with_keep)
                  and keep_args(None) == [] and keep_args(0) == ["--keep", "0"], str(sent))
            rows_old, meta_old, _ = run_scan(["USDJPY"], tmp, fetch=False, market="margin", tz=7.0, now=datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc),
                                             log=lambda *_: None)
            check("dữ liệu cách 50 giờ (cuối tuần) bị gắn cờ cũ", rows_old[0]["age_hours"] > STALE_HOURS and meta_old["stale"] == 1, str(rows_old[0]["age_hours"]))
            check("cặp thiếu dữ liệu trả về nhóm LỖI DỮ LIỆU chứ không làm sập lượt quét",
                  run_scan(["EURUSD"], tmp, fetch=False, log=lambda *_: None)[0][0]["stage"] == "ERROR")
            # cùng nến đó nhưng cắt tới các mốc đã có nến kích hoạt (TRIGGER_CASES): không dùng hậu kiến
            for k, (label, cut_ms, want) in enumerate(TRIGGER_CASES):
                tdir = os.path.join(tmp, f"cut_{k}", "USDJPY")
                os.makedirs(tdir)
                for frame, step in (("m15", 900), ("h1", 3600), ("h4", 14400)):
                    cut_csv(os.path.join(fx_dir, f"usdjpy_{frame}_2026-12-17.csv"), os.path.join(tdir, f"{frame}.csv"), cut_ms, step)
                rr_, _m, _r = run_scan(["USDJPY"], os.path.join(tmp, f"cut_{k}"), fetch=False, tz=7.0, log=lambda *_: None,
                                       now=datetime.fromtimestamp(cut_ms / 1000 + 600, timezone.utc))      # 10 phút sau nến cuối
                row_ = rr_[0]
                sts = {s["setup"]: s["state"] for s in row_.get("setups", [])}
                opts_ = [o["rr"] for o in (row_.get("plan") or {}).get("options", [])]
                ok_ = sts.get(want["setup"]) == "TRIGGER" and row_["stage"] == want["stage"]
                ok_ = ok_ and (opts_ == want["rr"] if "rr" in want else True) and (want["text"] in row_["waiting"] if "text" in want else True)
                cp_ = row_.get("chart_plan")
                ok_ = ok_ and ((bool(cp_) and same_numbers(row_["plan"], cp_) and rc.validate_plan(cp_) == []) if want["stage"] == "READY" else cp_ is None)
                check(f"USDJPY {label}", ok_, f"{sts} {row_['stage']} rr={opts_} {row_.get('waiting')}")
            # nhóm THEO DÕI (1.9.1): kế hoạch vẽ trên các mốc đã lưu; số lấy từ chính lần chạy này, đã xem hình và đối chiếu với `analyze`
            for k, (label, cut_ms, want) in enumerate(WATCH_CASES):
                tdir = os.path.join(tmp, f"watch_{k}", "USDJPY")
                os.makedirs(tdir)
                for frame, step in (("m15", 900), ("h1", 3600), ("h4", 14400)):
                    cut_csv(os.path.join(fx_dir, f"usdjpy_{frame}_2026-12-17.csv"), os.path.join(tdir, f"{frame}.csv"), cut_ms, step)
                rw_, _m, _r = run_scan(["USDJPY"], os.path.join(tmp, f"watch_{k}"), fetch=False, tz=7.0, log=lambda *_: None,
                                       now=datetime.fromtimestamp(cut_ms / 1000 + 600, timezone.utc))
                rowx, cpx = rw_[0], rw_[0].get("chart_plan")
                if "skip" in want:
                    ok_ = rowx["stage"] == "WATCH" and cpx is None and rowx["chart_skip"].startswith(want["skip"])
                else:
                    ok_ = rowx["stage"] == "WATCH" and bool(cpx) and cpx["stage"] == "WATCH" and cpx["setup"] == want["setup"] and rc.validate_plan(cpx) == []
                    ok_ = ok_ and round(cpx["entry"]["price"], 3) == want["entry"] and cpx["entry"]["kind"] == "ref" and rowx["chart_skip"] == ""
                    ok_ = ok_ and [(o["name"], round(o["price"], 3), o["atr"]) for o in cpx["stops"]] == want["stops"]
                    ok_ = ok_ and [(round(t["price"], 3), t["rr"]) for t in cpx["targets"]] == want["targets"]
                    ok_ = ok_ and (want["no_target"] in cpx.get("no_target", "")) if want.get("no_target") else ok_ and "no_target" not in cpx
                check(f"USDJPY THEO DÕI {label}", ok_, f"{rowx['stage']} {str(cpx)[:260]} | {rowx['chart_skip'][:80]}")
            if importlib.util.find_spec("matplotlib"):
                k = 0                                           # mốc A chờ nhịp hồi: THEO DÕI chỉ có hình kế hoạch, không có ba hình khung
                cwd0 = os.getcwd()
                os.chdir(os.path.join(tmp, f"watch_{k}"))
                try:
                    rows_w, _m_, _r_ = run_scan(["USDJPY"], os.path.join(tmp, f"watch_{k}"), fetch=False, tz=7.0, render=True, log=lambda *_: None,
                                                now=datetime.fromtimestamp(WATCH_CASES[k][1] / 1000 + 600, timezone.utc))
                finally:
                    os.chdir(cwd0)
                imgs = os.listdir(os.path.join(tmp, f"watch_{k}", "nhận định", "USDJPY"))
                check("USDJPY THEO DÕI: --render chỉ vẽ hình kế hoạch (khung 15m của setup A), không vẽ ba hình khung",
                      len(imgs) == 1 and imgs[0].endswith("_15m_ke-hoach.png") and rows_w[0].get("plan_image", "").endswith("_15m_ke-hoach.png"), str(imgs))
    else:
        print("BỎ QUA: không thấy dữ liệu USDJPY của evals, không chạy phần đầu-cuối.")

    # đầu-cuối ngoại tuyến cho vàng, trên nến XAUUSD thật đã lưu (chart-playbook/evals/xauusd-gold-profile-real-data/files)
    gold_dir = os.path.join(HERE, "..", "evals", "xauusd-gold-profile-real-data", "files")
    if os.path.isdir(gold_dir):
        with tempfile.TemporaryDirectory() as tmp:
            pdir = os.path.join(tmp, "XAUUSD")
            os.makedirs(pdir)
            for frame in ("h1", "h4", "d1"):
                shutil.copy(os.path.join(gold_dir, f"xauusd_{frame}_2026-12-23.csv"), os.path.join(pdir, f"{frame}.csv"))
            now_g = datetime(2026, 12, 23, 2, 30, tzinfo=timezone.utc)      # 09:30 UTC+7: nến 1h cuối đóng lúc 09:00

            def scan(risk, **kw):
                rows_g, meta_g, rep_g = run_scan(["XAUUSD"], tmp, fetch=False, now=now_g, risk=risk, log=lambda *_: None, **kw)
                return rows_g[0], meta_g, rep_g

            r, meta_g, rep = scan(50.0)
            cp = r.get("chart_plan") or {}
            check("XAUUSD 23/12 09:00: CÓ KẾ HOẠCH bán (setup B kích hoạt), xu hướng 1d giảm · 4h giảm, tên XAU/USD không có dấu *",
                  r["stage"] == "READY" and r["side"] == "SHORT" and r["name"] == "XAU/USD" and r["trend"] == "1d giảm · 4h giảm → đồng thuận",
                  f"{r['stage']} {r['name']} {r['trend']}")
            check("XAUUSD mức lỗ 50: hình chỉ vẽ dừng lỗ sát 3638.45; dòng lot nêu cả hai; kết luận nói chỉ sát đủ lot",
                  [(o["name"], round(o["price"], 2)) for o in cp.get("stops", [])] == [("sát", 3638.45)] and rc.validate_plan(cp) == []
                  and "rộng: KHÔNG đủ cho 0.01 lot" in r["lot_note"] and "chỉ dừng lỗ sát đủ lot 0.01" in r["headline"],
                  f"{cp.get('stops')} | {r.get('lot_note')}")
            check("XAUUSD: báo cáo chỉ có vàng ghi nguồn giá chỉ số, bộ khung 1d + 4h vào 1h, dòng lot; không nhắc spread cặp chéo",
                  "# Quét vàng XAUUSD" in rep and "không phải giá sàn" in rep and "vào lệnh 1h" in rep and "- Lot (mức lỗ 50 USD" in rep
                  and "Yahoo" not in rep and "GBP/NZD" not in rep and "XAUUSD phí 0.005%/chiều" in rep and meta_g["stale"] == 0, rep[:400])
            check("XAUUSD: ghi a.json, bao-cao.txt, ke-hoach.json; nến 1h là khung vào lệnh",
                  all(os.path.isfile(os.path.join(pdir, f)) for f in ("a.json", "bao-cao.txt", "ke-hoach.json"))
                  and json.load(open(os.path.join(pdir, "a.json"), encoding="utf-8"))["frames"]["entry"]["label"] == "H1")
            r20, _m, rep20 = scan(20.0)
            check("XAUUSD mức lỗ 20: không dừng lỗ nào đủ lot -> banner, kết luận, cảnh báo đều nói rõ",
                  "KHÔNG đủ cho lot tối thiểu" in r20["chart_plan"]["banner"] and "KHÔNG đủ lot tối thiểu" in r20["headline"]
                  and any("không đủ cho 0.01 lot" in w for w in r20["warnings"]) and "lưu ý: mức lỗ 20 USD không đủ" in rep20, r20["headline"])
            r0, _m, _rep0 = scan(None)
            check("XAUUSD chưa biết mức lỗ: giữ đủ hai dừng lỗ, nêu số USD mất của 0.01 lot",
                  [o["name"] for o in r0["chart_plan"]["stops"]] == ["sát", "rộng"] and "chưa biết mức lỗ" in r0["lot_note"]
                  and "35.67 USD" in r0["lot_note"] and "banner" not in r0["chart_plan"], r0["lot_note"])
            rsp, meta_sp, _rp = scan(50.0, spread_map={"XAUUSD": 3.0}, spread=1.5)
            costs = json.load(open(os.path.join(pdir, "a.json"), encoding="utf-8"))["costs"]
            check("XAUUSD --spread-map XAUUSD=3: phí là 3 pip vàng thay cho 0.005%/chiều (--spread-pips của cặp tiền không áp)",
                  costs["spread_pips"] == 3.0 and costs["fee_pct_side"] == 0.0 and costs["pip"] == 0.1
                  and meta_sp["spread_text"] == "XAUUSD 3 pip vàng (0.10 USD/oz)", str(costs))
            own = os.path.join(tmp, "own", "XAUUSD")               # cùng nến nhưng CSV không ghi nguồn (như xuất từ sàn)
            os.makedirs(own)
            for frame in ("h1", "h4", "d1"):
                with open(os.path.join(pdir, f"{frame}.csv"), encoding="utf-8") as fh:
                    lines = fh.read().strip().split("\n")
                si = lines[0].split(",").index("source")
                with open(os.path.join(own, f"{frame}.csv"), "w", encoding="utf-8") as fh:
                    fh.write("".join(",".join(x for i, x in enumerate(ln.split(",")) if i != si) + "\n" for ln in lines))
            _ro, _mo, rep_o = run_scan(["XAUUSD"], os.path.join(tmp, "own"), fetch=False, now=now_g, log=lambda *_: None)
            check("XAUUSD đọc từ CSV không ghi nguồn: báo cáo không nhận đó là chỉ số Binance",
                  "Binance" not in rep_o and "đối chiếu với sàn của bạn" in rep_o and "dữ liệu CSV của lượt quét" in rep_o, rep_o[:400])
            rows_m, _mm, rep_m = run_scan(["XAUUSD", "USDJPY"], tmp, fetch=False, now=now_g, log=lambda *_: None)   # USDJPY chưa có nến: lỗi riêng cặp đó
            check("quét trộn: cặp tiền thiếu nến nằm ở LỖI DỮ LIỆU, vàng vẫn chạy; tiêu đề nêu cả hai bộ khung",
                  [x["stage"] for x in sorted(rows_m, key=lambda x: x["pair"])] == ["ERROR", "READY"]
                  and "1 cặp tiền và XAUUSD" in rep_m and "(XAUUSD: 1d + 4h, vào lệnh 1h)" in rep_m, rep_m[:300])
            had = os.path.isfile(os.path.join(pdir, "ke-hoach.json"))
            r_out, _m, _r = scan(50.0, market="spot")                       # spot không bán khống: cùng nến nhưng thành ĐỨNG NGOÀI
            check("quét lại vào cùng thư mục mà mã chuyển sang ĐỨNG NGOÀI: ke-hoach.json cũ không còn sót lại",
                  had and r_out["stage"] == "OUT" and not os.path.isfile(os.path.join(pdir, "ke-hoach.json")), r_out["stage"])
    else:
        print("BỎ QUA: không thấy dữ liệu vàng của evals, không chạy phần đầu-cuối của XAUUSD.")
    ov = exposure_lines([{"pair": "XAUUSD", "stage": "READY", "side": "LONG"}, {"pair": "EURUSD", "stage": "NEAR", "side": "LONG"}])
    check("trùng đồng tiền: XAU/USD mua và EUR/USD mua cùng là USD yếu đi", ov == ["USD yếu đi ở 2 cặp: XAU/USD mua, EUR/USD mua"], str(ov))
    print()
    print("Result: " + ("ALL PASSED" if not fails else f"{fails} FAILED"))
    return 1 if fails else 0


def cut_csv(src: str, dst: str, until_ms: int, step_s: int) -> None:
    """Chép CSV nến nhưng chỉ giữ các nến đã đóng cửa tới until_ms (dùng cho selftest: tái tạo thời điểm cũ, không dùng hậu kiến)."""
    with open(src, encoding="utf-8", newline="") as fh, open(dst, "w", encoding="utf-8", newline="") as out:
        rd = iter(fh)
        out.write(next(rd))
        for line in rd:
            t = int(line.split(",", 1)[0])
            if t + step_s * 1000 <= until_ms:
                out.write(line)


# (nhãn, mốc cắt tính bằng mili giây UTC, kết quả mong đợi): các thời điểm trong dữ liệu USDJPY đã lưu mà một setup ở TRIGGER. Điền sau khi tìm
# bằng chạy thử; selftest sẽ báo FAIL nếu dữ liệu hay quy tắc đổi làm các mốc này không còn đúng.
TRIGGER_CASES = [
    # (nhãn, mốc cắt: mili giây UTC, mong đợi). Giờ trong nhãn là UTC+7. rr = RR của từng phương án dừng lỗ nêu trong kế hoạch, đã đối chiếu
    # với `chart_calc.py analyze --entry --stop` ở đúng điểm vào đó (khớp tới số lẻ thứ hai).
    ("17:15 10/12: A kích hoạt, RR tới điểm cuối C1 đạt chuẩn", 1796897700000, {"setup": "A", "stage": "READY", "rr": [1.46]}),
    ("05:30 11/12: A kích hoạt nhưng RR chưa đạt chuẩn", 1796941800000, {"setup": "A", "stage": "BLOCKED", "text": "RR chưa đạt chuẩn"}),
    ("22:15 14/12: A và B kích hoạt nhưng C2 hồi quá 76.4%", 1797261300000, {"setup": "A", "stage": "BLOCKED", "text": "76.4%"}),
    ("01:00 17/12: B kích hoạt, RR theo extension đạt chuẩn", 1797444000000, {"setup": "B", "stage": "READY", "rr": [15.8, 5.89]}),
    ("06:00 17/12: A và B cùng kích hoạt", 1797462000000, {"setup": "A", "stage": "READY", "rr": [23.82, 6.44]}),
]


# (nhãn, mốc cắt: mili giây UTC, mong đợi): các mốc THEO DÕI trong dữ liệu USDJPY đã lưu. Giờ trong nhãn là UTC+7. Số lấy từ lần chạy đã xem hình (A chờ nhịp
# hồi: chỉ dừng lỗ rộng, mục tiêu là cản rồi điểm cuối C1; B chờ phá: không mục tiêu; B đã phá chờ test lại: mục tiêu theo extension của chu kỳ).
WATCH_CASES = [
    ("16:00 10/12: A chờ nhịp hồi, mốc vào 161.046, chỉ dừng lỗ rộng (cực trị nhịp hồi sắp tới chưa biết), mục tiêu cản 161.166 rồi điểm cuối C1 161.682",
     1796893200000, {"setup": "A", "entry": 161.046, "stops": [("rộng", 160.684, 1.99)], "targets": [(161.166, {"rộng": 0.26}), (161.682, {"rộng": 1.61})]}),
    ("05:00 10/12: B chờ nến phá P1 161.682: có dừng lỗ nhưng KHÔNG mục tiêu và không RR",
     1796853600000, {"setup": "B", "entry": 161.682, "stops": [("rộng", 160.893, 4.28)], "targets": [], "no_target": "chưa có nến 1h đóng cửa trên 161.682"}),
    ("04:00 11/12: B đã phá chờ test lại, mục tiêu extension 166.031 và 172.186",
     1796936400000, {"setup": "B", "entry": 161.682, "stops": [("rộng", 160.68, 4.99)], "targets": [(166.031, {"rộng": 4.23}), (172.186, {"rộng": 10.26})]}),
    ("02:00 10/12: THEO DÕI nhưng C2 hồi quá 76.4% nên không vẽ", 1796842800000, {"skip": "hiện đang bị chặn bởi: C2 hồi quá 76.4%"}),
    ("14:00 09/12: B trên 15m đã phá Dow nhưng C2 hồi quá 76.4% nên không vẽ", 1796799600000, {"skip": "hiện đang bị chặn bởi"}),
]


# ---------------------------------------------------------------- dòng lệnh

def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["selftest"]:
        return selftest()
    if argv[:1] == ["list"]:
        for i, p in enumerate(WATCHLIST, 1):
            note = "  (vàng: hồ sơ gold, giá chỉ số Binance)" if p == GOLD else "" if p in CALIBRATED else "  (ngoài mẫu hiệu chỉnh)"
            print(f"{i:>2}. {display(p)}{note}")
        return 0
    ap = argparse.ArgumentParser(description="Rà soát danh sách cặp FOREX và vàng XAUUSD để tìm cơ hội vào lệnh theo bộ skill chart-*.")
    ap.add_argument("--pairs", help="danh sách cặp, cách nhau bởi dấu phẩy hoặc khoảng trắng, ví dụ EUR/USD,GBPJPY,XAUUSD (mặc định: 24 cặp "
                                    "của người dùng và XAUUSD)")
    ap.add_argument("--risk", type=float, help="mức lỗ chấp nhận mỗi lệnh (USD), để kiểm lot tối thiểu 0.01 của XAUUSD (lot cặp tiền tính "
                                              "bằng chart_calc.py)")
    ap.add_argument("--out-dir", required=True, help="thư mục mới cho lượt quét này (CSV, a.json, bao-cao.txt từng cặp, quet.md, quet.json)")
    ap.add_argument("--no-fetch", action="store_true", help="không tải; dùng nến đã có trong --out-dir/<CẶP>/ (m15.csv, h1.csv, h4.csv)")
    ap.add_argument("--market", choices=("margin", "spot"), default="margin", help="margin: bán khống được (mặc định, đúng với FX)")
    ap.add_argument("--tz", type=float, default=7.0, help="múi giờ hiển thị so với UTC (mặc định 7)")
    ap.add_argument("--spread-pips", type=float, help="spread khứ hồi (pip) cho mọi cặp tiền; mặc định của bộ skill là 2 (không áp cho XAUUSD)")
    ap.add_argument("--spread-map", default="", help="spread riêng từng cặp, ví dụ GBPNZD=4,EURNZD=3.5 (thắng --spread-pips); XAUUSD=3 là 3 "
                                                     "pip vàng (0.30 USD/oz) thay cho phí giả định")
    ap.add_argument("--workers", type=int, default=3, help="số luồng tải song song (mặc định 3; Yahoo có thể giới hạn tần suất)")
    ap.add_argument("--render", action="store_true", help="vẽ hình kế hoạch (điểm vào, dừng lỗ, mục tiêu, mũi tên) và ba hình khung chính, vào lệnh, "
                                                          "bối cảnh cho cặp CÓ KẾ HOẠCH và SẮP KÍCH HOẠT (cần matplotlib), lưu vào nhận định/<MÃ>/")
    ap.add_argument("--plan-only", action="store_true", help="chỉ vẽ hình kế hoạch, bỏ ba hình còn lại (tự bật --render)")
    ap.add_argument("--keep", type=int, default=None, help="số bộ hình mới nhất giữ lại cho mỗi cặp ở nhận định/<MÃ>/ khi vẽ (mặc định 1: hình lần "
                                                           "quét trước của cặp được thay; 0 là không dọn)")
    ap.add_argument("--keep-scans", type=int, default=KEEP_SCANS, help="số lượt quét mới nhất còn giữ nến và kết quả chi tiết của mỗi cặp (mặc định 1: "
                                                                       "các lượt cũ hơn cạnh --out-dir chỉ còn tóm tắt và kế hoạch; 0 là không dọn)")
    ap.add_argument("--json", action="store_true", help="in kết quả JSON thay vì báo cáo văn bản")
    a = ap.parse_args(argv)
    try:
        pairs = parse_pairs(a.pairs, gold=True) if a.pairs else list(WATCHLIST)
        spread_map = parse_spread_map(a.spread_map, gold=True)
        if a.risk is not None and a.risk <= 0:
            raise ValueError("--risk phải dương")
        if a.spread_pips is not None and a.spread_pips < 0:
            raise ValueError("--spread-pips không được âm")
        if (a.keep is not None and a.keep < 0) or a.keep_scans < 0:
            raise ValueError("--keep và --keep-scans không được âm")
    except ValueError as exc:
        print("Lỗi:", exc)
        return 2
    rows, meta, report = run_scan(pairs, a.out_dir, fetch=not a.no_fetch, market=a.market, tz=a.tz, spread=a.spread_pips,
                                  spread_map=spread_map, workers=a.workers, render=a.render or a.plan_only, plan_only=a.plan_only, keep=a.keep,
                                  log=lambda *x: print(*x, file=sys.stderr), risk=a.risk)
    print(json.dumps({"version": VERSION, "meta": meta, "rows": rows}, ensure_ascii=False, indent=1, default=str) if a.json else report)
    print(f"\nĐã ghi vào {os.path.abspath(a.out_dir)}: quet.md, quet.json và thư mục từng cặp (a.json, bao-cao.txt, CSV).", file=sys.stderr)
    tidy_old_scans(a.out_dir, [r["pair"] for r in rows if r["stage"] != "ERROR"], a.keep_scans, log=lambda *x: print(*x, file=sys.stderr))
    return 0 if any(r["stage"] != "ERROR" for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
