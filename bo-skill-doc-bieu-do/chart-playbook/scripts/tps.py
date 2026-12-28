#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tps.py - dò mẫu TPS (Thùng Phá Sảnh) trên nến đã đóng (bộ skill chart-*, từ v1.10).

TPS là tên người dùng đặt cho ca hội tụ hiếm của ba cách vào lệnh mà tài liệu gốc nêu riêng lẻ (phá cản Dow, phá trendline, vùng giá trị EMA;
[DOC tr.25, 37, 40]). Định nghĩa dưới đây suy ra từ mô tả bằng lời của người dùng và tám ảnh ví dụ của họ (không có tài liệu viết), nên mọi ngưỡng
là [ADD]: "H4: giá trên EMA 34 và 89. M15: giá vượt EMA34 rồi quay lại test, xong thì hình thành Dow; đồng thời giá vừa phá trend, quay lại
test, hình thành Dow. Khi trùng nhau thì thành TPS, mà hiếm lắm".

Chuỗi (mua; bán là gương) trên khung 15m, sau khi H4 lọc xong:
  1. Đường xu hướng giảm nối các đỉnh thấp dần của nhịp hồi (từ đỉnh neo, từ 2 điểm chạm), còn nguyên tới lúc phá.
  2. VGT: nhịp hồi đã về vùng EMA34, rồi một nến đóng cửa phá đường và đóng cửa trên EMA34 (phá trend và vượt EMA34 cùng lúc).
  3. Quay lại test: giá rời hộp (vùng quanh mức đường tại nến phá và EMA34, xuống tới EMA89) rồi quay lại chạm hộp và giữ được (không đóng cửa
     thủng đáy hộp).
  4. Hình thành Dow: đáy test cao hơn đáy nhịp hồi, rồi một nến đóng cửa vượt đỉnh vừa lập sau cú phá. Đó là nến kích hoạt.
Trạng thái: TRIGGER (đủ cả bốn bước, nến kích hoạt cách nến cuối không quá ready_age nến) · PASSED (đã kích hoạt, đã qua) · TESTING (đang test,
chờ nến đóng cửa vượt đỉnh) · BROKEN (đã phá, chờ quay lại test) · LINE (đường đủ điểm chạm và giá đã về VGT, chờ nến phá) · FAILED (đóng cửa
thủng đáy hộp: phá hụt) · STALE (quá hạn chờ test hoặc chờ Dow) · NONE. Bán là ảnh gương: bộ dò viết một lần cho phía mua trên dữ liệu đã lật dấu.

    python tps.py detect --dir THU_MUC_CAP [--symbol EURUSD] [--json] [--params min_touches=2]   # một cặp: m15.csv, h4.csv trong thư mục (như fetch_fx.py ghi)
    python tps.py explain --dir THU_MUC_CAP [--at "2026-11-03 14:30"]    # vì sao có hoặc không có TPS tại một nến, lý do loại từng đường
    python tps.py history --dir THU_MUC_CAP [--start 2026-11-01]         # đếm các lần TRIGGER trong lịch sử đã lưu (không nhìn trước)
    python tps.py selftest

Không đặt lệnh, không bảo đảm lợi nhuận. Mẫu này chưa có thống kê: ví dụ của người dùng đều chọn sau khi biết kết quả.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:                      # chạy bằng python -I thì thư mục của script không tự vào sys.path
    sys.path.insert(0, HERE)
import chart_calc as c  # noqa: E402

VERSION = "1.15.1"

# Mọi ngưỡng là [ADD]: suy từ ảnh ví dụ, CHƯA hiệu chỉnh trên dữ liệu; sửa bằng --params hoặc đối số params.
PARAMS = {
    "lookback": 160,          # số nến 15m nhìn lại để tìm đỉnh neo và đường (khoảng 40 giờ)
    "pivot_atr": 1.5,         # điểm xoay của khung 15m: đảo chiều từ 1.5 ATR(14)
    "anchors_top": 4,         # chỉ thử các đỉnh neo là 4 đỉnh cao nhất trong cửa sổ
    "min_touches": 2,         # số điểm chạm tối thiểu của đường, kể cả đỉnh neo (người dùng 26/12/2026: TPS không bắt buộc 3 điểm)
    "touch_tol_atr": 0.35,    # một đỉnh xoay chạm đường nếu cách đường không quá chừng này ATR
    "close_tol_atr": 0.10,    # trước khi phá, mọi nến không được đóng cửa trên đường quá chừng này ATR
    "break_buf_atr": 0.05,    # nến phá: đóng cửa trên đường ít nhất chừng này ATR
    "higher_high_atr": 0.25,  # trước khi phá, không có đỉnh nào cao hơn đỉnh neo quá chừng này ATR
    "min_span_bars": 4,       # hai điểm đầu của đường cách nhau ít nhất chừng này nến
    "max_gap_bars": 24,       # từ điểm chạm cuối tới nến phá (hoặc tới hiện tại nếu chưa phá) không quá chừng này nến
    "vgt_tol_atr": 0.30,      # nhịp hồi "về VGT" nếu đáy nến chạm EMA34 cộng chừng này ATR
    "min_drop_atr": 2.0,      # đường phải thật sự dốc xuống: từ đỉnh neo tới điểm chạm cuối giảm ít nhất chừng này ATR (loại cản ngang)
    "conf_hard_atr": 0.8,     # "đồng thời khớp": lúc phá, đường và EMA34 cách nhau không quá chừng này ATR (không thì không phải TPS)
    "cross_window": 8,        # "vượt EMA34": trong chừng này nến trước nến phá phải có ít nhất một nến đóng cửa dưới hoặc bằng EMA34
    "line_ema_atr": 1.5,      # LINE: đường đang hội tụ về EMA34, cách nhau không quá chừng này ATR tại nến cuối
    "require_ema_order": 1,   # 1: "xu hướng mạnh" cả ở khung 15m: lúc phá EMA34 không thấp hơn EMA89 quá dung sai bên dưới (mua; bán là gương); 0: bỏ qua
    "ema_order_tol_atr": 0.3, # dung sai của điều kiện trên, tính theo ATR 15m
    "wick_cap_atr": 1.0,      # râu nến dài hơn chừng này ATR quá thân nến bị cắt khi dựng đường và đo Dow (râu bất thường; 0: không cắt)
    "test_tol_atr": 0.30,     # vùng test: đỉnh = max(đường, EMA34) + chừng này ATR
    "hold_atr": 0.25,         # vùng test: đáy = min(đường, EMA34, EMA89) - chừng này ATR (VGT là vùng giữa hai EMA); đóng cửa dưới đáy là phá hụt
    "leave_atr": 0.5,         # "quay lại test": trước khi về hộp, giá phải đã rời đỉnh hộp chừng này ATR (không thì chỉ là bám đường, chưa có cú quay lại)
    "dow_after_test_bars": 1, # nến hình thành Dow đến sau nến test ít nhất chừng này nến (0: cho phép cùng một nến)
    "max_wait_test": 16,      # đã phá mà quá chừng này nến (4 giờ) chưa quay lại test thì bỏ (không đuổi)
    "runaway_atr": 3.0,       # đã phá mà giá chạy xa hơn chừng này ATR trên hộp mà chưa test thì bỏ
    "max_test_bars": 12,      # đã test mà quá chừng này nến (3 giờ) chưa hình thành Dow thì bỏ
    "spike_atr": 3.0,         # cờ cảnh báo: nến phá dài hơn chừng này ATR (thường là tin tức, đường bị phá bởi một cú giật)
    "ready_age": 2,           # TRIGGER còn được coi là vừa kích hoạt nếu nến kích hoạt cách nến cuối không quá chừng này nến (RR tính lại ở giá hiện tại)
    "stop_buf_atr": 0.25,     # đệm dưới đáy test (dừng lỗ sát) và dưới đáy nhịp hồi (dừng lỗ rộng)
    "deep_retr": 0.764,       # nhịp hồi sâu hơn mức này (so với đợt đi lên trước đó) thì ghi cờ
    "watch_near_atr": 3.0,    # LINE: giá cách đường không quá chừng này ATR
    "max_leg_retr": 1.0,      # nhịp hồi quá chừng này đợt đi trước thì không còn là đường của nhịp hồi (0: tắt, trendline.py dùng)
    # hình của nhịp hồi (người dùng đồng ý 27/12/2026: hồi quá sâu, hồi quá lâu, khung vào lệnh mất xu hướng thì không phải TPS); 0 là tắt
    "leg_atr": 4.0,           # đợt đẩy bắt đầu ở đáy (bán: đỉnh) LỚN gần nhất trước đỉnh neo: ZigZag đảo chiều từ chừng này ATR
    "leg_lookback": 300,      # tìm đầu đợt đẩy trong chừng này nến trước đỉnh neo
    "max_retr": 0.618,        # nhịp hồi lấy lại quá chừng này đợt đẩy thì loại
    "max_time": 3.0,          # số nến của nhịp hồi quá chừng này lần số nến của đợt đẩy thì loại
    "max_wrong_ema": 0.5,     # quá tỷ lệ này số nến của nhịp hồi đóng cửa ngược phía cả EMA34 lẫn EMA89 thì loại
}

STATE_RANK = {"TRIGGER": 5, "TESTING": 4, "BROKEN": 3, "LINE": 2, "PASSED": 1}


def merged_params(extra=None):
    p = dict(PARAMS)
    for k, v in (extra or {}).items():
        if k not in p:
            raise ValueError(f"tham số lạ: {k} (có: {', '.join(sorted(p))})")
        p[k] = type(p[k])(v)
    return p


def parse_params(text):
    """'min_touches=2,pivot_atr=1.2' -> dict."""
    out = {}
    for part in (text or "").replace(" ", "").split(","):
        if not part:
            continue
        if "=" not in part:
            raise ValueError(f"sai định dạng tham số: {part!r} (cần tên=giá trị)")
        k, v = part.split("=", 1)
        out[k] = float(v) if "." in v else int(v)
    return out


# ---------------------------------------------------------------- dữ liệu

def drop_flat(bars):
    """Bỏ nến đứng im (cao = thấp): ngày lễ, cuối tuần nguồn giá vẫn ghi vài nến như vậy, có khi lệch giá và thành điểm chạm hay cú phá giả.
    "flat_after": giờ mở của các nến đã bỏ nằm ngay sau mỗi nến giữ lại, để tuổi kèo và giờ dữ liệu vẫn tính như trên dữ liệu gốc."""
    prior = bars.get("flat_after") or [[] for _ in bars["high"]]
    keep, after = [], []
    for i, (h, l) in enumerate(zip(bars["high"], bars["low"])):
        if h > l:
            keep.append(i)
            after.append(list(prior[i]))
        elif after:
            after[-1] += [bars["time"][i], *prior[i]]
    out = dict(bars)
    for key in ("time", "open", "high", "low", "close", "volume", "closed"):
        if key in bars:
            out[key] = [bars[key][i] for i in keep]
    out["flat_after"] = after
    return out


def raw_times(bars):
    """Giờ mở của các nến, riêng nến cuối lấy theo dữ liệu gốc (giờ nến đứng im cuối cùng đã bỏ sau nó): để biết dữ liệu tới lúc nào."""
    times, after = bars["time"], bars.get("flat_after")
    return times[:-1] + [after[-1][-1]] if times and after and after[-1] else times


def real_age(S, d, i_now):
    """Số nến từ nến d tới "bây giờ" (nến i_now), tính cả nến đứng im đã bỏ: kèo cũ qua ngày lễ không thành kèo mới."""
    after = S.get("flat_after")
    if not after:
        return i_now - d
    end = i_now + 1 if i_now == len(S["c"]) - 1 else i_now
    return i_now - d + sum(len(x) for x in after[d:end])


def load_pair_frames(pair_dir, entry="m15"):
    """(nến khung vào, h4) đã đóng trong thư mục cặp (m15.csv hoặc h1.csv theo entry, và h4.csv như fetch_fx.py ghi), đã bỏ nến đứng im."""
    out = []
    for name in (f"{entry}.csv", "h4.csv"):
        p = os.path.join(pair_dir, name)
        if not os.path.isfile(p):
            raise ValueError(f"thiếu {name} trong {pair_dir}")
        out.append(drop_flat(c.closed_only(c.load_ohlcv(p))))
    return out[0], out[1]


def pair_lags(m15, h4, tz=0.0):
    """Khung vào hoặc 4h dừng sớm hơn khung kia (chart_calc.frame_lags); rỗng khi hai khung khớp thời điểm."""
    sec = c.bar_seconds(m15) or 900
    a, b = dict(m15, time=raw_times(m15)), dict(h4, time=raw_times(h4))      # nến đứng im đã bỏ không phải là dữ liệu thiếu
    return c.frame_lags([("entry", c.frame_label(sec), a, sec), ("context", "H4", b, c.bar_seconds(h4) or 14400)], tz)


def prepare(m15, P=None):
    """Mảng đã tính sẵn của khung 15m cho cả hai phía. Phía bán là phía mua của dữ liệu đã lật dấu: logic chỉ viết một lần.
    hc, lc: đỉnh và đáy đã cắt râu bất thường (râu dài hơn wick_cap_atr ATR quá thân nến), dùng để dựng đường và đo Dow; tài liệu gốc cũng dặn bỏ qua
    râu bất thường khi kéo Fibo [DOC tr.21, 31]. Dừng lỗ vẫn tính trên đỉnh và đáy thật."""
    P = P or PARAMS
    h, l, cl, o = m15["high"], m15["low"], m15["close"], m15["open"]
    e34, e89, atr = c.ema(cl, 34), c.ema(cl, 89), c.atr(h, l, cl, 14)
    cap = P["wick_cap_atr"]

    def clip(hh, ll, oo, cc):
        hc = [x if (a is None or cap <= 0) else min(x, max(o_, c_) + cap * a) for x, o_, c_, a in zip(hh, oo, cc, atr)]
        lc = [x if (a is None or cap <= 0) else max(x, min(o_, c_) - cap * a) for x, o_, c_, a in zip(ll, oo, cc, atr)]
        return hc, lc

    def neg(xs):
        return [None if x is None else -x for x in xs]
    o_n, h_n, l_n, c_n = neg(o), neg(l), neg(h), neg(cl)
    hc_l, lc_l = clip(h, l, o, cl)
    hc_s, lc_s = clip(h_n, l_n, o_n, c_n)
    after = m15.get("flat_after")
    return {"LONG": {"t": m15["time"], "o": o, "h": h, "l": l, "hc": hc_l, "lc": lc_l, "c": cl, "e34": e34, "e89": e89, "atr": atr,
                     "flat_after": after},
            "SHORT": {"t": m15["time"], "o": o_n, "h": h_n, "l": l_n, "hc": hc_s, "lc": lc_s, "c": c_n, "e34": neg(e34), "e89": neg(e89),
                      "atr": atr, "flat_after": after}}


def h4_prepare(h4):
    cl = h4["close"]
    return {"t": h4["time"], "c": cl, "h": h4["high"], "l": h4["low"], "e34": c.ema(cl, 34), "e89": c.ema(cl, 89),
            "atr": c.atr(h4["high"], h4["low"], cl, 14), "sec": c.bar_seconds(h4) or 14400}


def h4_gate(H, t_close):
    """Phía được phép theo H4 tại thời điểm t_close (UTC): nến H4 đã đóng gần nhất có giá đóng cửa trên cả EMA34 và EMA89 (mua) hoặc dưới cả hai
    (bán); giữa hai EMA thì None. Chỉ dùng nến H4 đã đóng cửa trước t_close (không nhìn trước)."""
    j = None
    lo, hi = 0, len(H["t"]) - 1
    while lo <= hi:                                           # nến H4 cuối có giờ mở + độ dài <= t_close
        mid = (lo + hi) // 2
        if H["t"][mid] + timedelta(seconds=H["sec"]) <= t_close:
            j, lo = mid, mid + 1
        else:
            hi = mid - 1
    if j is None or H["e89"][j] is None:
        return {"side": None, "why": "chưa đủ nến H4"}
    cl, e34, e89, a = H["c"][j], H["e34"][j], H["e89"][j], H["atr"][j]
    side = "LONG" if (cl > e34 and cl > e89) else ("SHORT" if (cl < e34 and cl < e89) else None)
    return {"side": side, "close": cl, "ema34": e34, "ema89": e89, "atr": a, "index": j,
            "d34_atr": (cl - e34) / a if a else None, "d89_atr": (cl - e89) / a if a else None,
            "time": H["t"][j], "why": None if side else "giá H4 nằm giữa hai EMA 34 và 89"}


# ---------------------------------------------------------------- lõi dò (logic phía mua trên dữ liệu đã lật dấu)

def _no(trace, a, j, why):
    """Ghi lý do loại một đường (nếu đang theo dõi vết) rồi trả None."""
    if trace is not None:
        trace.append((a, j, why))
    return None


def _leg_start(S, a, P):
    """(chỉ số, giá) đầu đợt đẩy đi tới đỉnh neo a: đáy lớn gần nhất trước nó, không có thì đáy thấp nhất cả đoạn. Chỉ dùng nến tới a."""
    memo = S.setdefault("_leg", {})
    key = (a, P["leg_atr"], P["leg_lookback"])
    if key not in memo:
        lo = max(0, a - P["leg_lookback"])
        h, l, atr = S["h"], S["l"], S["atr"]
        thr = [None if atr[k] is None else P["leg_atr"] * atr[k] for k in range(lo, a + 1)]
        piv, _tent = c.zigzag(h[lo:a + 1], l[lo:a + 1], thr)
        lows = [(lo + i, p) for i, p, kd in piv if kd == "L" and lo + i < a]
        if lows:
            memo[key] = lows[-1]
        else:
            k = min(range(lo, a + 1), key=lambda x: l[x])
            memo[key] = (k, l[k])
    return memo[key]


def pullback_shape(S, a, pa, stop_at, corr_low_raw, P):
    """Hình của nhịp hồi từ đỉnh neo a tới nến stop_at (nến phá, hoặc nến đang xét nếu chưa phá): độ hồi và độ dài so với đợt đẩy, tỷ lệ nến
    đóng cửa ngược phía cả hai EMA. why: danh sách lý do loại, rỗng là đạt."""
    j, start = _leg_start(S, a, P)
    top = max(pa, S["h"][a])
    retr = (top - corr_low_raw) / (top - start) if top > start else None
    push, pull = max(a - j, 1), stop_at - a
    cl, e34, e89 = S["c"], S["e34"], S["e89"]
    seg = [k for k in range(a + 1, stop_at + 1) if e34[k] is not None and e89[k] is not None]
    wrong = sum(cl[k] < e34[k] and cl[k] < e89[k] for k in seg) / len(seg) if seg else 0.0
    why = []
    if P["max_retr"] and retr is not None and retr > P["max_retr"]:
        why.append(f"nhịp hồi quá sâu: {retr * 100:.0f}% đợt đẩy (tối đa {P['max_retr'] * 100:.1f}%)")
    if P["max_time"] and pull > P["max_time"] * push:
        why.append(f"nhịp hồi quá lâu: {pull} nến, gấp {pull / push:.1f} lần đợt đẩy {push} nến (tối đa {P['max_time']:g} lần)")
    if P["max_wrong_ema"] and wrong > P["max_wrong_ema"]:
        why.append(f"khung vào lệnh mất xu hướng: {wrong * 100:.0f}% nến của nhịp hồi đóng cửa ngược phía cả hai EMA")
    return {"leg_i": j, "retr": retr, "push_bars": push, "pull_bars": pull, "wrong_ema": wrong, "why": why}


def _eval_line(S, i_now, a, pa, j, pj, SH, SL, P, trace=None):
    """Đánh giá một đường nối đỉnh neo (a, pa) với đỉnh thấp hơn (j, pj). Trả về dict (state, các mốc) hoặc None nếu đường không hợp lệ
    (trace: danh sách để ghi (a, j, lý do loại), dùng cho lệnh explain)."""
    h, l, c_, e34, atr = S["hc"], S["lc"], S["c"], S["e34"], S["atr"]   # h, l: đã cắt râu bất thường (cấu trúc); đỉnh đáy thật ở S["h"], S["l"] (dừng lỗ)
    if j - a < P["min_span_bars"]:
        return None
    slope = (pj - pa) / (j - a)

    def line(x):
        return pa + slope * (x - a)

    b = None                                                  # nến phá: đóng cửa trên đường (cộng đệm) lần đầu sau đỉnh j
    for k in range(j + 1, i_now + 1):
        ak = atr[k]
        if ak is not None and c_[k] > line(k) + P["break_buf_atr"] * ak:
            b = k
            break
    end = b if b is not None else i_now + 1
    for k in range(a + 1, end):                               # đường còn nguyên: không đóng cửa vượt đường, không đỉnh nào vượt đỉnh neo
        ak = atr[k]
        if ak is None:
            continue
        if c_[k] > line(k) + P["close_tol_atr"] * ak:
            return _no(trace, a, j, "có nến đóng cửa vượt đường trước khi phá (đường không còn nguyên)")
        if h[k] > pa + P["higher_high_atr"] * ak:
            return _no(trace, a, j, "có đỉnh cao hơn đỉnh neo (đỉnh neo không còn là đỉnh của nhịp hồi)")
    touches = [(k, pk) for (k, pk) in SH
               if a <= k < end and atr[k] is not None and abs(pk - line(k)) <= P["touch_tol_atr"] * atr[k]]
    if len(touches) < P["min_touches"] or touches[0][0] != a or j not in [t[0] for t in touches]:
        return _no(trace, a, j, f"chỉ có {len(touches)} điểm chạm (cần {P['min_touches']})")
    last_touch = touches[-1][0]
    if (b if b is not None else i_now) - last_touch > P["max_gap_bars"]:
        return _no(trace, a, j, f"điểm chạm cuối cách {(b if b is not None else i_now) - last_touch} nến (tối đa {P['max_gap_bars']})")
    drop_atr = (pa - touches[-1][1]) / atr[last_touch] if atr[last_touch] else 0.0
    if drop_atr < P["min_drop_atr"]:                          # cản gần như nằm ngang không phải đường xu hướng giảm của nhịp hồi
        return _no(trace, a, j, f"đường quá thoải (hạ {drop_atr:.1f} ATR, cần từ {P['min_drop_atr']:g})")
    res = {"a": a, "pa": pa, "j": j, "pj": pj, "slope": slope, "touches": touches, "last_touch": last_touch, "line": line, "b": b,
           "drop_atr": drop_atr}
    # nhịp hồi: đáy thấp nhất từ đỉnh neo; nhịp đi lên trước đó (để đo độ hồi)
    stop_at = b if b is not None else i_now
    corr = min(range(a + 1, stop_at + 1), key=lambda k: l[k])
    res["corr_idx"], res["corr_low"], res["corr_low_raw"] = corr, l[corr], S["l"][corr]
    prev_lows = [p for (k, p) in SL if k < a]
    leg_start = prev_lows[-1] if prev_lows else min(l[max(0, a - P["lookback"]):a + 1])
    res["leg_start"] = leg_start
    res["retr"] = (pa - res["corr_low"]) / (pa - leg_start) if pa > leg_start else None
    if P["max_leg_retr"] and res["retr"] is not None and res["retr"] > P["max_leg_retr"]:   # không còn là nhịp hồi trong xu hướng tăng
        return _no(trace, a, j, f"nhịp hồi {res['retr'] * 100:.0f}% đợt đi trước: không còn là nhịp hồi")
    # VGT: nhịp hồi đã về EMA34 (đáy nến chạm EMA34 cộng dung sai) trong đoạn từ đỉnh neo tới nến phá (hoặc tới hiện tại)
    res["vgt_pull"] = any(e34[k] is not None and atr[k] is not None and l[k] <= e34[k] + P["vgt_tol_atr"] * atr[k]
                          for k in range(a + 1, stop_at + 1))
    res["shape"] = pullback_shape(S, a, pa, stop_at, res["corr_low_raw"], P)
    if res["shape"]["why"]:                                   # không hiện thành TPS và cũng không theo dõi
        res.update(state="OFF", why="; ".join(res["shape"]["why"]))
        return res
    if b is None:
        res["line_ema_gap_atr"] = abs(line(i_now) - e34[i_now]) / atr[i_now] if e34[i_now] is not None and atr[i_now] else None
        res.update(state="LINE")
        return res
    res["vgt_cross"] = e34[b] is not None and c_[b] > e34[b]
    res["gap_atr"] = abs(line(b) - e34[b]) / atr[b] if e34[b] is not None and atr[b] else None
    res["cross_recent"] = any(e34[k] is not None and c_[k] <= e34[k] for k in range(max(a + 1, b - P["cross_window"]), b))
    res["vgt_ok"] = bool(res["vgt_pull"] and res["vgt_cross"] and res["cross_recent"])
    if not res["vgt_ok"]:
        why = ("nhịp hồi chưa về EMA34" if not res["vgt_pull"] else
               "nến phá chưa đóng cửa trên EMA34" if not res["vgt_cross"] else "giá đã ở trên EMA34 từ trước, không có cú vượt EMA34")
        res.update(state="OFF", why=f"phá đường nhưng không đúng VGT: {why}")
        return res
    if res["gap_atr"] is None or res["gap_atr"] > P["conf_hard_atr"]:
        res.update(state="OFF", why=f"phá đường nhưng đường và EMA34 không trùng nhau (cách {res['gap_atr']:.1f} ATR)"
                   if res["gap_atr"] is not None else "thiếu EMA34")
        return res
    res["ema_order_ok"] = S["e89"][b] is not None and e34[b] >= S["e89"][b] - P["ema_order_tol_atr"] * atr[b]
    if P["require_ema_order"] and not res["ema_order_ok"]:
        res.update(state="OFF", why="lúc phá EMA34 nằm dưới EMA89 ở khung 15m (mua; bán là gương): xu hướng 15m không cùng chiều")
        return res
    # từ nến phá: tìm lần test đầu tiên, đỉnh sau phá, đáy test, nến hình thành Dow; mọi nến đóng cửa dưới đáy hộp là phá hụt
    k_test = d = None
    lb = line(b)                                              # mức đường tại nến phá, giữ nguyên làm mốc của hộp (đường kéo dài có thể trôi xa giá)
    res["line_at_break"] = lb
    h_b = max(h[b], touches[-1][1])                           # hình thành Dow: phải đóng cửa vượt cả đỉnh thấp cuối của nhịp hồi lẫn đỉnh sau phá
    run_hi = h[b]                                             # đỉnh cao nhất kể từ nến phá: để biết giá đã rời hộp chưa
    for k in range(b + 1, i_now + 1):
        ak = atr[k]
        if ak is None or e34[k] is None:
            continue
        if k_test is None and k - b > P["max_wait_test"]:      # hạn chờ tính từ nến phá, và từ nến test: quá hạn thì bỏ, kể cả khi sau đó mới có nến vượt
            res.update(state="STALE", why="quá hạn chờ quay lại test", post_break_high=h_b)
            return res
        if k_test is not None and k - k_test > P["max_test_bars"]:
            res.update(state="STALE", why="đã test nhưng quá hạn chờ nến hình thành Dow", post_break_high=h_b)
            return res
        top = max(lb, e34[k]) + P["test_tol_atr"] * ak
        bot = min(lb, e34[k], S["e89"][k] if S["e89"][k] is not None else e34[k]) - P["hold_atr"] * ak   # VGT: còn giữ khi chưa đóng cửa thủng EMA89 và đường
        if c_[k] < bot:
            res.update(state="FAILED", fail_idx=k)
            return res
        if k_test is None:
            if l[k] <= top and run_hi >= top + P["leave_atr"] * ak:  # đã rời hộp rồi mới quay lại chạm hộp: đó là cú test lại
                k_test = k
                res["zone_top"], res["zone_bot"] = top, bot
            else:
                run_hi = max(run_hi, h[k])
                h_b = max(h_b, h[k])
        if k_test is not None and k >= k_test + P["dow_after_test_bars"] and c_[k] > h_b:
            d = k
            break
    res["post_break_high"] = h_b
    if k_test is None:
        top_now = max(lb, e34[i_now]) + P["test_tol_atr"] * atr[i_now] if e34[i_now] is not None else None
        res["zone_top"] = top_now
        res["zone_bot"] = (min(lb, e34[i_now], S["e89"][i_now] if S["e89"][i_now] is not None else e34[i_now])
                           - P["hold_atr"] * atr[i_now]) if e34[i_now] is not None else None
        if (i_now - b) > P["max_wait_test"] or (top_now is not None and c_[i_now] - top_now > P["runaway_atr"] * atr[i_now]):
            res.update(state="STALE", why="quá hạn chờ quay lại test hoặc giá đã chạy quá xa hộp")
        else:
            res.update(state="BROKEN")
        return res
    res["test_idx"] = k_test
    end_t = d if d is not None else i_now
    t_low_i = min(range(k_test, end_t + 1), key=lambda k: l[k])
    res["test_low"], res["test_low_raw"], res["test_low_idx"] = l[t_low_i], S["l"][t_low_i], t_low_i
    res["higher_low"] = res["test_low"] > res["corr_low"]
    if d is None:
        if (i_now - k_test) > P["max_test_bars"]:
            res.update(state="STALE", why="đã test nhưng quá hạn chờ nến hình thành Dow")
        else:
            res.update(state="TESTING")
        return res
    if not res["higher_low"]:
        res.update(state="FAILED", fail_idx=d, why="đáy test không cao hơn đáy nhịp hồi: Dow không hình thành")
        return res
    res.update(state="TRIGGER", trigger_idx=d, age=real_age(S, d, i_now))
    return res


def detect_at(S, i_now, P, trace=None):
    """Dò TPS (logic phía mua trên mảng S đã lật dấu nếu là phía bán) tại nến i_now, chỉ dùng nến tới i_now. Trả về dict kết quả tốt nhất
    hoặc {'state': 'NONE'}. trace: danh sách để ghi lý do từng đường bị loại hoặc trạng thái của nó (cho lệnh explain)."""
    atr_now = S["atr"][i_now] if i_now < len(S["atr"]) else None
    if atr_now is None or S["e34"][i_now] is None:
        return {"state": "NONE", "why": "chưa đủ nến"}
    lo = max(0, i_now - P["lookback"] + 1)
    h, l, atr = S["hc"], S["lc"], S["atr"]
    thr = [None if atr[k] is None else P["pivot_atr"] * atr[k] for k in range(lo, i_now + 1)]
    piv, _tent = c.zigzag(h[lo:i_now + 1], l[lo:i_now + 1], thr)
    SH = [(lo + i, p) for i, p, kd in piv if kd == "H"]
    SL = [(lo + i, p) for i, p, kd in piv if kd == "L"]
    if len(SH) < P["min_touches"]:
        return {"state": "NONE", "why": "chưa đủ đỉnh xoay để dựng đường"}
    anchors = sorted(SH, key=lambda x: -x[1])[:P["anchors_top"]]
    best, best_key, miss = None, None, None
    for (a, pa) in sorted(anchors):
        for (j, pj) in SH:
            if j <= a or pj >= pa:
                continue
            r = _eval_line(S, i_now, a, pa, j, pj, SH, SL, P, trace)
            if r is None:
                continue
            st = r["state"]
            if trace is not None:
                trace.append((a, j, f"đường hợp lệ: {st}" + (f" ({r['why']})" if r.get("why") else "")))
            if st == "TRIGGER" and r["age"] > P["ready_age"]:
                st = r["state"] = "PASSED"
            if st == "LINE":
                gap = r["line"](i_now) - S["c"][i_now]
                order_ok = S["e89"][i_now] is not None and S["e34"][i_now] >= S["e89"][i_now] - P["ema_order_tol_atr"] * atr_now
                if not r["vgt_pull"] or gap > P["watch_near_atr"] * atr_now or gap < 0 \
                        or (r.get("line_ema_gap_atr") or 0) > P["line_ema_atr"] or (P["require_ema_order"] and not order_ok):
                    continue                                   # chưa về VGT, giá còn xa đường, đường chưa hội tụ về EMA34, hoặc 15m chưa cùng chiều
            if st not in STATE_RANK:
                if r.get("why") and (miss is None or (r.get("b") or 0) >= miss[0]):
                    miss = (r.get("b") or 0, r["why"])           # ghi lại lý do gần nhất của một đường bị loại (để báo "đã có đường nhưng...")
                continue
            ev = next(x for x in (r.get("trigger_idx"), r.get("test_idx"), r.get("b"), r["last_touch"]) if x is not None)   # nến gần nhất của chuỗi sự kiện
            key = (STATE_RANK[st], ev, len(r["touches"]))
            if best_key is None or key > best_key:
                best, best_key = r, key
    if best is None:
        return {"state": "NONE", "why": (miss[1] if miss else "không có đường xu hướng giảm nào đủ điểm chạm, đủ dốc và đúng VGT")}
    return best


# ---------------------------------------------------------------- đóng gói kết quả (giá thật, giờ UTC)

def _iso(t):
    return t.strftime("%Y-%m-%d %H:%M") if t else None


def finalize(r, S, A, side, i_now, gate, P):
    """Đổi kết quả lõi (có thể ở không gian đã lật dấu) về giá thật và thêm các mức vào lệnh, dừng lỗ, hộp."""
    if r.get("state") in (None, "NONE"):
        return {"state": "NONE", "side": side, "why": r.get("why"), "h4": gate, "i_now": i_now, "t_now": _iso(A["t"][i_now])}
    sg = 1 if side == "LONG" else -1

    def px(v):
        return None if v is None else v * sg

    def pt(k, price):                                          # điểm trên biểu đồ: chỉ số, giờ mở nến (UTC), số nến trước nến dò cuối, giá thật
        return {"i": k, "t": _iso(A["t"][k]), "ago": i_now - k, "price": px(price)}

    # Tên khóa theo phía: "cực trị" = đáy khi MUA, đỉnh khi BÁN (phía bán là gương). Giá trả về luôn là giá thật.
    a, atr_now = r["a"], S["atr"][i_now]
    line = r["line"]
    out = {"state": r["state"], "side": side, "h4": gate, "atr15": atr_now, "i_now": i_now, "t_now": _iso(A["t"][i_now]),
           "line": {"anchor": pt(a, r["pa"]),
                    "touches": [pt(k, p) for k, p in r["touches"]],
                    "slope_per_bar": px(r["slope"]), "value_now": px(line(i_now)),
                    "end_i": (r["b"] if r["b"] is not None else i_now)},
           "correction": {"extreme": px(r["corr_low_raw"]), "extreme_i": r["corr_idx"], "retr": r["retr"],
                          "deep": bool(r["retr"] and r["retr"] > P["deep_retr"]), "vgt_pull": r["vgt_pull"]},
           "ema34_now": px(S["e34"][i_now])}
    if r.get("note") or r.get("why"):
        out["why"] = r.get("why") or r.get("note")
    if r["b"] is not None:
        b = r["b"]
        rng = (S["h"][b] - S["l"][b]) / S["atr"][b] if S["atr"][b] else None
        out["break"] = dict(pt(b, S["c"][b]), line=px(r.get("line_at_break", line(b))), ema34=px(S["e34"][b]), ema89=px(S["e89"][b]),
                            gap_atr=r.get("gap_atr"), cross_ema34=r.get("vgt_cross"), ema_order_ok=r.get("ema_order_ok"), range_atr=rng,
                            spike=bool(rng is not None and rng > P["spike_atr"]))        # price = giá đóng cửa của nến phá
        out["dow_level"] = px(r.get("post_break_high"))           # mức đóng cửa vượt qua thì Dow hình thành: đỉnh sau phá (MUA) hoặc đáy sau phá (BÁN)
        if r.get("zone_top") is not None and r.get("zone_bot") is not None:
            zs = sorted((px(r["zone_top"]), px(r["zone_bot"])))
            out["box"] = {"top": zs[-1], "bottom": zs[0]}
    if r.get("test_idx") is not None:
        out["test"] = dict(pt(r["test_low_idx"], r["test_low_raw"]), first_i=r["test_idx"], first_t=_iso(A["t"][r["test_idx"]]),
                           higher_low=r["higher_low"])                                    # price = cực trị của lần test; first_t = nến đầu tiên chạm hộp
    if r["state"] in ("TRIGGER", "PASSED"):
        d = r["trigger_idx"]
        out["trigger"] = dict(pt(d, S["c"][d]), age_bars=r["age"])                       # price = giá đóng cửa của nến kích hoạt
    # mức để lập kế hoạch: điểm vào, dừng lỗ sát (sau cực trị của lần test) và rộng (sau cực trị của nhịp hồi), cả hai tính trên đỉnh đáy thật
    # cộng đệm; mốc kích hoạt tham khảo (đóng cửa vượt mức Dow) khi chưa kích hoạt
    buf = P["stop_buf_atr"] * atr_now
    lv = {}
    if r["state"] in ("TRIGGER", "PASSED"):
        lv["entry"] = px(S["c"][r["trigger_idx"]])
    elif r.get("post_break_high") is not None:
        lv["entry_ref"] = px(r["post_break_high"])
    elif r["state"] == "LINE":                                  # chưa phá: nến phá phải đóng cửa vượt cả đường lẫn EMA34
        lv["entry_ref"] = px(max(line(i_now), S["e34"][i_now]))
    if r.get("test_low_raw") is not None:
        lv["stop_tight"] = px(r["test_low_raw"] - buf)
    lv["stop_wide"] = px(r["corr_low_raw"] - buf)
    out["levels"] = lv
    out["params"] = {k: P[k] for k in ("pivot_atr", "min_touches", "touch_tol_atr", "lookback")}
    return out


def detect_pair(m15, h4, P=None, i_now=None, A=None, H=None):
    """Dò TPS tại nến 15m cuối (hoặc i_now) của một cặp. Trả về dict: state, side, h4 (kết quả lọc), line, break, test, trigger, levels..."""
    P = P or PARAMS
    A = A or prepare(m15, P)
    H = H or h4_prepare(h4)
    i_now = len(m15["close"]) - 1 if i_now is None else i_now
    t_close = m15["time"][i_now] + timedelta(seconds=c.bar_seconds(m15) or 900)
    gate = h4_gate(H, t_close)
    base = {"h4": gate, "t_now": _iso(m15["time"][i_now]), "i_now": i_now}
    if gate["side"] is None:
        return dict(base, state="NONE", side=None, why=gate.get("why"))
    side = gate["side"]
    S = A[side]
    r = detect_at(S, i_now, P)
    return finalize(r, S, A["LONG"], side, i_now, gate, P)


def history(m15, h4, P=None, start=None):
    """Mọi lần TPS vừa kích hoạt (TRIGGER ở đúng nến cuối) trong lịch sử, đi từng nến, chỉ dùng dữ liệu tới nến đó. Trả về (sự kiện, số nến đã xét)."""
    P = P or PARAMS
    A, H = prepare(dict(m15, flat_after=None), P), h4_prepare(h4)          # mỗi bước lịch sử là "bây giờ" nên không cộng nến đứng im
    n = len(m15["close"])
    secs = c.bar_seconds(m15) or 900
    events, seen = [], 0
    first = 0
    if start is not None:
        first = next((i for i, t in enumerate(m15["time"]) if t >= start), n)
    for i in range(max(first, 100), n):
        gate = h4_gate(H, m15["time"][i] + timedelta(seconds=secs))
        if gate["side"] is None:
            continue
        seen += 1
        S = A[gate["side"]]
        r = detect_at(S, i, P)
        if r.get("state") == "TRIGGER" and r["age"] == 0:
            events.append(finalize(r, S, A["LONG"], gate["side"], i, gate, P))
    return events, seen


# ---------------------------------------------------------------- dòng lệnh

def _fmt_local(s, tz):
    if not s:
        return "?"
    d = datetime.strptime(s, "%Y-%m-%d %H:%M") + timedelta(hours=tz)
    return d.strftime("%d/%m %H:%M")


def describe(res, tz=7.0, pair=""):
    """Báo cáo ngắn (tiếng Việt) của một kết quả detect_pair."""
    if res["state"] == "NONE":
        return f"{pair}: không có TPS ({res.get('why') or 'không đủ điều kiện'})".strip()
    side = "MUA" if res["side"] == "LONG" else "BÁN"
    st = {"TRIGGER": "ĐÃ KÍCH HOẠT", "TESTING": "đang test, chờ nến đóng cửa hình thành Dow", "BROKEN": "đã phá đường, chờ quay lại test",
          "LINE": "đã có đường, giá đã về VGT, chờ nến phá", "PASSED": "đã kích hoạt nhưng đã qua"}.get(res["state"], res["state"])
    L = [f"{pair} · {side} · {st}".strip(" ·")]
    ln = res["line"]
    L.append("đường nối " + " → ".join(f"{_fmt_local(t['t'], tz)} ({t['price']:.5g})" for t in ln["touches"]))
    if res.get("break"):
        bk = res["break"]
        L.append(f"phá đường lúc {_fmt_local(bk['t'], tz)} (đóng cửa {bk['price']:.5g}, đường {bk['line']:.5g}, EMA34 {bk['ema34']:.5g})")
    long_ = res["side"] == "LONG"
    if res.get("test"):
        L.append(f"test lại lúc {_fmt_local(res['test']['t'], tz)}, {'đáy' if long_ else 'đỉnh'} test {res['test']['price']:.5g}")
    if res.get("trigger"):
        tg = res["trigger"]
        L.append(f"hình thành Dow lúc {_fmt_local(tg['t'], tz)}: đóng cửa {tg['price']:.5g} "
                 f"{'vượt đỉnh' if long_ else 'thủng đáy'} {res['dow_level']:.5g}")
    elif res.get("dow_level") is not None:
        L.append(f"chờ nến đóng cửa {'vượt đỉnh' if long_ else 'thủng đáy'} {res['dow_level']:.5g}")
    return " · ".join(L)


def _tf(bars):
    sec = c.bar_seconds(bars) or 900
    return {900: "15m", 3600: "1h"}.get(sec, c.frame_label(sec))


def explain(m15, h4, P=None, i_now=None, tz=7.0, limit=40):
    """Các dòng giải thích vì sao một cặp có hoặc không có TPS tại nến i_now: bộ lọc H4, số đỉnh xoay, từng đường được thử và lý do bị loại."""
    P = P or PARAMS
    A, H = prepare(m15, P), h4_prepare(h4)
    i_now = len(m15["close"]) - 1 if i_now is None else i_now
    t_open = m15["time"][i_now]
    gate = h4_gate(H, t_open + timedelta(seconds=c.bar_seconds(m15) or 900))
    out = [f"nến {_tf(m15)} xét: mở lúc {_fmt_local(_iso(t_open), tz)} (UTC{tz:+g})"]
    if gate["side"] is None:
        out.append(f"H4: {gate.get('why')}: không xét TPS (cần giá H4 trên cả EMA34 và EMA89, hoặc dưới cả hai)")
        return out
    side = gate["side"]
    out.append(f"H4: giá đóng cửa {gate['close']:.5g}, EMA34 {gate['ema34']:.5g}, EMA89 {gate['ema89']:.5g} → chỉ xét phía {'MUA' if side == 'LONG' else 'BÁN'}")
    S = A[side]
    trace = []
    r = detect_at(S, i_now, P, trace)
    res = finalize(r, S, A["LONG"], side, i_now, gate, P)
    out.append("kết quả: " + (describe(res, tz) if res["state"] != "NONE" else f"không có TPS ({res.get('why')})"))
    if not trace:
        out.append("không có cặp (đỉnh neo, đỉnh thấp hơn) nào được thử: ít đỉnh xoay hoặc chưa có nhịp hồi")
        return out
    out.append(f"{len(trace)} lần thử đường (mới nhất trước):")
    for a, j, why in sorted(trace, key=lambda t: (-t[1], -t[0]))[:limit]:
        out.append(f"  đỉnh neo {_fmt_local(_iso(A['LONG']['t'][a]), tz)} → {_fmt_local(_iso(A['LONG']['t'][j]), tz)}: {why}")
    return out


def _when(text, fmt, flag, shape):
    """Giờ người dùng gõ ở dòng lệnh; sai dạng thì ValueError nói rõ dạng cần."""
    try:
        return datetime.strptime(text.strip(), fmt).replace(tzinfo=timezone.utc)
    except ValueError:
        raise ValueError(f"{flag} cần dạng {shape} (đang là '{text}')") from None


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="Dò mẫu TPS (Thùng Phá Sảnh) trên nến đã đóng của một cặp.")
    sub = ap.add_subparsers(dest="cmd")
    d = sub.add_parser("detect", help="dò TPS tại nến cuối của khung vào (m15 hoặc h1)")
    d.add_argument("--dir", required=True, help="thư mục có m15.csv (hoặc h1.csv) và h4.csv")
    d.add_argument("--entry", choices=("m15", "h1"), default="m15", help="khung vào lệnh: vẽ đường và đo Dow trên khung này")
    d.add_argument("--symbol", default="")
    d.add_argument("--tz", type=float, default=7.0)
    d.add_argument("--params", default="", help="ghi đè ngưỡng, ví dụ min_touches=2,pivot_atr=1.2")
    d.add_argument("--json", action="store_true")
    hs = sub.add_parser("history", help="đếm các lần TPS kích hoạt trong lịch sử đã lưu")
    hs.add_argument("--dir", required=True)
    hs.add_argument("--entry", choices=("m15", "h1"), default="m15")
    hs.add_argument("--symbol", default="")
    hs.add_argument("--tz", type=float, default=7.0)
    hs.add_argument("--start", help="chỉ xét từ ngày này (UTC), ví dụ 2026-11-01")
    hs.add_argument("--params", default="")
    hs.add_argument("--json", action="store_true")
    ex = sub.add_parser("explain", help="giải thích vì sao một cặp có hoặc không có TPS tại một nến (kèm lý do loại từng đường)")
    ex.add_argument("--dir", required=True)
    ex.add_argument("--entry", choices=("m15", "h1"), default="m15")
    ex.add_argument("--tz", type=float, default=7.0)
    ex.add_argument("--at", help="giờ MỞ của nến 15m cần xét theo múi giờ --tz, dạng 'YYYY-MM-DD HH:MM'; bỏ trống = nến cuối")
    ex.add_argument("--params", default="")
    sub.add_parser("selftest", help="kiểm tra bằng dữ liệu tổng hợp, không cần mạng")
    a = ap.parse_args(argv)
    if a.cmd == "selftest":
        return selftest()
    if a.cmd not in ("detect", "history", "explain"):
        ap.print_help()
        return 2
    try:
        P = merged_params(parse_params(a.params))
        at = _when(a.at, "%Y-%m-%d %H:%M", "--at", "'YYYY-MM-DD HH:MM'") if a.cmd == "explain" and a.at else None
        start = _when(a.start, "%Y-%m-%d", "--start", "YYYY-MM-DD") if a.cmd == "history" and a.start else None
        m15, h4 = load_pair_frames(a.dir, a.entry)
    except (ValueError, OSError) as exc:
        print("Lỗi:", exc)
        return 2
    for g in pair_lags(m15, h4, a.tz):
        print(f"CẢNH BÁO: dữ liệu lệch thời điểm, {g['text']}: tải lại hai khung cùng lúc", file=sys.stderr)
    if a.cmd == "explain":
        idx = None
        if at:
            want = at - timedelta(hours=a.tz)
            idx = next((i for i, t in enumerate(m15["time"]) if t == want), None)
            if idx is None:
                print(f"Lỗi: không có nến {a.entry} mở lúc {a.at} (UTC{a.tz:+g}) trong dữ liệu")
                return 2
        print("\n".join(explain(m15, h4, P, idx, a.tz)))
        return 0
    if a.cmd == "detect":
        res = detect_pair(m15, h4, P)
        print(json.dumps(res, ensure_ascii=False, indent=1, default=str) if a.json else describe(res, a.tz, a.symbol))
        return 0
    ev, seen = history(m15, h4, P, start)
    if a.json:
        print(json.dumps({"events": ev, "bars_checked": seen}, ensure_ascii=False, indent=1, default=str))
    else:
        print(f"{a.symbol or a.dir}: {len(ev)} lần TPS kích hoạt trong {seen} nến {a.entry} có H4 cho phép")
        for e in ev:
            print("  " + describe(e, a.tz))
    return 0


# ---------------------------------------------------------------- tự kiểm tra (không cần mạng)

FIXTURE = os.path.join(HERE, "..", "..", "chart-setup-tps", "evals", "eurjpy-tps-from-real-candles", "files")
FIXTURE_TRIGGER = 698          # chỉ số nến kích hoạt của m15.csv mẫu sau khi bỏ 2 nến đứng im: nến mở 2026-11-03 07:45 UTC (14:45 UTC+7)


def mirror_frame(f, k=360.0):
    """Khung nến lật gương quanh k (giá' = k - giá): tăng thành giảm. Mọi quy tắc của bộ dò bất biến khi tịnh tiến giá, nên kết quả phía MUA của dữ liệu gốc
    phải trùng kết quả phía BÁN của dữ liệu lật gương."""
    g = dict(f)
    g["open"] = [k - x for x in f["open"]]
    g["high"] = [k - x for x in f["low"]]
    g["low"] = [k - x for x in f["high"]]
    g["close"] = [k - x for x in f["close"]]
    return g


def head_frame(f, n):
    """Chỉ n nến đầu của khung (dùng để chứng minh bộ dò không nhìn trước)."""
    out = {key: (val[:n] if isinstance(val, list) else val) for key, val in f.items()}
    if out.get("flat_after"):
        out["flat_after"] = out["flat_after"][:-1] + [[]]           # cắt ngay sau nến cuối: chưa có nến đứng im nào phía sau
    return out


def selftest():
    fails = 0

    def check(name, cond, extra=""):
        nonlocal fails
        print(("OK   " if cond else "FAIL ") + name + ("" if cond else f"  [{extra}]"))
        fails += 0 if cond else 1

    # hình của nhịp hồi (mua): đợt đẩy 20 nến từ 100 lên 120, đỉnh neo ở nến 20
    def shape(low, pull, above_ema=True):
        up = [100.0 + k for k in range(21)]
        px = up + [120.0 + (low - 120.0) * (k + 1) / pull for k in range(pull)]
        e = [0.0 if above_ema else 1000.0] * len(px)
        S = {"h": [x + 0.2 for x in px], "l": [x - 0.2 for x in px], "c": px, "atr": [1.0] * len(px), "e34": e, "e89": e}
        S["l"][0] = 100.0
        return pullback_shape(S, 20, 120.2, len(px) - 1, low, PARAMS)["why"]
    check("hình nhịp hồi: nông, ngắn, còn giữ EMA thì đạt", shape(112.0, 15) == [], str(shape(112.0, 15)))
    check("hình nhịp hồi: hồi quá 61.8% đợt đẩy thì loại", any("quá sâu" in w for w in shape(104.0, 15)), str(shape(104.0, 15)))
    check("hình nhịp hồi: dài quá 3 lần đợt đẩy thì loại", any("quá lâu" in w for w in shape(112.0, 70)), str(shape(112.0, 70)))
    check("hình nhịp hồi: giá nằm ngược phía cả hai EMA phần lớn nhịp thì loại", any("mất xu hướng" in w for w in shape(112.0, 15, False)))

    # tham số
    check("PARAMS: mọi giá trị là số, tên không trùng", all(isinstance(v, (int, float)) for v in PARAMS.values()) and len(PARAMS) == len(set(PARAMS)))
    check("parse_params đọc int và float", parse_params("min_touches=2, leave_atr=0.3") == {"min_touches": 2, "leave_atr": 0.3})
    check("merged_params ép đúng kiểu và không đổi PARAMS gốc", merged_params({"min_touches": 3.0})["min_touches"] == 3 and PARAMS["min_touches"] == 2)
    bad = []
    for fn, arg in ((merged_params, {"khong_co": 1}), (parse_params, "min_touches")):
        try:
            fn(arg)
            bad.append(False)
        except ValueError:
            bad.append(True)
    check("tham số lạ hoặc sai định dạng thì ValueError", all(bad))
    d = os.path.normpath(FIXTURE)
    if not os.path.isfile(os.path.join(d, "m15.csv")):
        print("BỎ QUA: không thấy dữ liệu mẫu chart-setup-tps/evals/eurjpy-tps-from-real-candles/files, không chạy phần dữ liệu thật.")
        print()
        print("Result: " + ("ALL PASSED" if not fails else f"{fails} FAILED"))
        return 1 if fails else 0
    m15, h4 = load_pair_frames(d)
    P = merged_params()
    i0 = FIXTURE_TRIGGER
    check("dữ liệu mẫu kết thúc đúng ở nến kích hoạt (mở lúc 2026-11-03 07:45 UTC), không có nến nào sau đó",
          _iso(m15["time"][i0]) == "2026-11-03 07:45" and len(m15["close"]) == i0 + 1, _iso(m15["time"][i0]))
    r = detect_pair(m15, h4, P, i_now=i0)
    check("EUR/JPY 03/11: nến 07:45 UTC là nến kích hoạt TPS phía MUA (4h trên cả hai EMA)",
          r["state"] == "TRIGGER" and r["side"] == "LONG" and r["h4"]["side"] == "LONG" and (r.get("trigger") or {}).get("i") == i0, str(r.get("state")))
    ln, br, ts, tg = r.get("line") or {}, r.get("break") or {}, r.get("test") or {}, r.get("trigger") or {}
    check("đường xu hướng giảm 3 điểm chạm, dốc xuống, đỉnh neo 177.26 lúc 2026-11-02 09:15 UTC",
          len(ln.get("touches", [])) == 3 and ln.get("slope_per_bar", 0) < 0 and abs(ln["anchor"]["price"] - 177.26) < 0.01
          and ln["anchor"]["t"] == "2026-11-02 09:15", str(ln.get("anchor")))
    check("nến phá lúc 07:15 UTC đóng cửa trên cả đường lẫn EMA34, đường và EMA34 trùng nhau (< 0.8 ATR), EMA34 không thấp hơn EMA89",
          br.get("t") == "2026-11-03 07:15" and br["price"] > br["line"] and br["price"] > br["ema34"] and br["gap_atr"] < 0.8 and br["ema_order_ok"] and not br["spike"], str(br))
    check("lần test đầu tiên là nến 07:30 UTC, đáy test cao hơn đáy nhịp hồi (đáy cao hơn)",
          ts.get("first_t") == "2026-11-03 07:30" and ts["higher_low"] and ts["price"] > r["correction"]["extreme"], str(ts))
    check("mức Dow = đỉnh sau phá; nến kích hoạt đóng cửa vượt mức đó", tg["price"] > r["dow_level"] > br["price"] - 0.2 and r["trigger"]["age_bars"] == 0,
          f"{tg.get('price')} {r.get('dow_level')}")
    lv = r["levels"]
    check("mức kế hoạch: dừng lỗ rộng < dừng lỗ sát < điểm vào < đỉnh neo (mục tiêu đầu)",
          lv["stop_wide"] < lv["stop_tight"] < lv["entry"] < ln["anchor"]["price"], str(lv))
    check("hộp test lại nằm quanh đường và EMA34 (đáy hộp dưới điểm phá, đỉnh hộp trên điểm phá)",
          r["box"]["bottom"] < br["line"] < r["box"]["top"] and r["box"]["top"] > br["ema34"], str(r.get("box")))
    # các trạng thái trước và sau nến kích hoạt (chỉ dùng nến tới đó)
    st = {k: detect_pair(m15, h4, P, i_now=i0 + k)["state"] for k in (-8, -4, -1, 0)}
    check("trước nến kích hoạt: THEO DÕI (LINE), rồi SẮP KÍCH HOẠT (TESTING), rồi TRIGGER", st[-4] == "LINE" and st[-1] == "TESTING" and st[0] == "TRIGGER", str(st))
    # không nhìn trước: kết quả tại nến i giống hệt khi cắt bỏ mọi nến sau i
    full = detect_pair(m15, h4, P, i_now=i0 - 1)
    cut = detect_pair(head_frame(m15, i0), h4, P)
    check("không nhìn trước: kết quả tại một nến không đổi khi cắt bỏ các nến sau nó",
          (full["state"], full.get("dow_level"), full["line"]["anchor"]["i"], full["levels"]) == (cut["state"], cut.get("dow_level"), cut["line"]["anchor"]["i"], cut["levels"]),
          f"{full['state']} {cut['state']}")
    # đối xứng gương: dữ liệu lật gương phải cho đúng kết quả phía BÁN
    rs = detect_pair(mirror_frame(m15), mirror_frame(h4), P, i_now=i0)
    kk = 360.0
    check("lật gương: ra TPS phía BÁN tại đúng nến đó, cùng điểm chạm và cùng giờ", rs["state"] == "TRIGGER" and rs["side"] == "SHORT" and rs["trigger"]["i"] == i0
          and [t["t"] for t in rs["line"]["touches"]] == [t["t"] for t in ln["touches"]] and rs["break"]["t"] == br["t"], str(rs.get("state")))
    check("lật gương: các mức giá là ảnh gương (dow, hai dừng lỗ, đỉnh neo thành đáy neo), dừng lỗ nằm trên điểm vào",
          abs(rs["dow_level"] - (kk - r["dow_level"])) < 1e-6 and abs(rs["levels"]["stop_tight"] - (kk - lv["stop_tight"])) < 1e-6
          and abs(rs["levels"]["stop_wide"] - (kk - lv["stop_wide"])) < 1e-6 and abs(rs["line"]["anchor"]["price"] - (kk - ln["anchor"]["price"])) < 1e-6
          and rs["levels"]["stop_tight"] > rs["levels"]["entry"] > rs["line"]["anchor"]["price"], str(rs.get("levels")))
    check("describe: MUA nói 'vượt đỉnh', BÁN nói 'thủng đáy'", "vượt đỉnh" in describe(r, 7.0, "EURJPY") and "thủng đáy" in describe(rs, 7.0, "EURJPY"))
    # bộ lọc 4h
    Hh = h4_prepare(h4)
    t_trig = m15["time"][i0] + timedelta(minutes=15)
    check("lọc 4h: tại nến kích hoạt giá 4h trên cả hai EMA (MUA); chỉ dùng nến 4h đã đóng cửa",
          h4_gate(Hh, t_trig)["side"] == "LONG" and h4_gate(Hh, t_trig)["time"] + timedelta(seconds=Hh["sec"]) <= t_trig)
    sides = {h4_gate(Hh, h4["time"][j] + timedelta(seconds=Hh["sec"]))["side"] for j in range(100, len(h4["close"]))}
    check("lọc 4h: trong dữ liệu mẫu có cả lúc cho phép MUA, BÁN và lúc giá giữa hai EMA", {"LONG", None} <= sides, str(sides))
    mid = h4_gate(Hh, h4["time"][3] + timedelta(seconds=Hh["sec"]))
    check("lọc 4h: chưa đủ nến thì không cho phép phía nào", mid["side"] is None)
    # râu bất thường bị cắt khi dựng đường (tài liệu gốc cũng dặn bỏ qua râu bất thường [DOC tr.21, 31])
    kspike = ln["touches"][1]["i"] + 3
    sp = dict(m15)
    sp["high"] = list(m15["high"])
    sp["high"][kspike] += 3.0                                                # một cú giật cao hơn đỉnh neo 3 yên, ngay giữa đường
    r_clip = detect_pair(sp, h4, P, i_now=i0)
    r_raw = detect_pair(sp, h4, merged_params({"wick_cap_atr": 0}), i_now=i0)
    check("râu bất thường giữa đường: bị cắt (wick_cap_atr=1) nên vẫn ra TPS; không cắt thì đỉnh neo bị phá vỡ và mất TPS",
          r_clip["state"] == "TRIGGER" and r_clip["line"]["anchor"]["i"] == ln["anchor"]["i"] and r_raw["state"] != "TRIGGER", f"{r_clip['state']} / {r_raw['state']}")
    # siết điều kiện thì mất TPS, giải thích được lý do
    r_tight = detect_pair(m15, h4, merged_params({"min_touches": 4}), i_now=i0)
    check("đòi 4 điểm chạm thì không còn TPS ở ca này", r_tight["state"] != "TRIGGER", r_tight["state"])
    lines = explain(m15, h4, P, i0)
    check("explain nêu kết quả và lý do loại từng đường", lines[0].startswith("nến 15m xét") and any(x.startswith("kết quả:") and "ĐÃ KÍCH HOẠT" in x for x in lines)
          and any("điểm chạm" in x or "đường quá thoải" in x or "đã vượt" in x or "không còn" in x for x in lines), "\n".join(lines[:6]))
    ev, seen = history(m15, h4, P)
    check("history: tìm thấy đúng nến kích hoạt này (mỗi sự kiện đếm một lần, ở nến kích hoạt đầu tiên)", any(e["trigger"]["i"] == i0 for e in ev) and seen > 100,
          str([e["trigger"]["i"] for e in ev]))
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        codes = [main(["explain", "--dir", d, "--at", "hôm qua"]), main(["history", "--dir", d, "--start", "2026-13-01"]), main(["explain", "--dir", d, "--at", "2026-11-03 14:45"])]
    check("--at, --start sai dạng: báo lỗi gọn nêu dạng cần (mã 2) thay vì sập; đúng dạng thì chạy như cũ",
          codes == [2, 2, 0] and "--at cần dạng" in said.getvalue() and "--start cần dạng" in said.getvalue(), said.getvalue()[:200])
    check("pair_lags: hai khung tải cùng lúc thì không báo; khung 4h thiếu 12 nến thì báo đúng khung đó",
          pair_lags(m15, h4) == [] and [g["label"] for g in pair_lags(m15, head_frame(h4, len(h4["close"]) - 12))] == ["H4"])
    # nến đứng im (ngày lễ): bỏ trước khi dò, nhưng tuổi kèo và giờ dữ liệu vẫn tính như trên dữ liệu gốc
    def flat(f, at, n, shift=0.0):
        """Khung gốc có thêm n nến đứng im ngay sau nến at (giá lệch shift so với giá đóng cửa của nến đó)."""
        g = {k: list(v) if isinstance(v, list) else v for k, v in f.items() if k != "flat_after"}
        price = f["close"][at] + shift
        for j in range(n, 0, -1):
            g["time"].insert(at + 1, f["time"][at] + timedelta(seconds=j))
            for key in ("open", "high", "low", "close"):
                g[key].insert(at + 1, price)
            for key in ("volume", "closed"):
                g[key].insert(at + 1, f[key][at])
        return g

    noisy = drop_flat(flat(flat(m15, br["i"], 3, 0.6), ln["touches"][1]["i"], 4, -0.6))
    rn = detect_pair(noisy, h4, P)
    check("nến đứng im lệch giá chen giữa mẫu: bị bỏ, TPS y hệt (đường, nến phá, mức Dow, các mức kế hoạch)",
          noisy["close"] == m15["close"] and rn["state"] == "TRIGGER" and rn["line"]["anchor"] == ln["anchor"] and rn["break"]["t"] == br["t"]
          and rn["dow_level"] == r["dow_level"] and rn["levels"] == lv, str(rn.get("state")))
    late = drop_flat(flat(m15, i0, 3))
    rl, seen_late = detect_pair(late, h4, P), history(late, h4, P)[0]
    check("sau nến kích hoạt có 3 nến đứng im: tuổi tính cả chúng nên ĐÃ QUA, không báo như kèo mới; history vẫn đếm lần kích hoạt này",
          rl["state"] == "PASSED" and rl["trigger"]["age_bars"] == 3 and rl["levels"] == lv and any(e["trigger"]["i"] == i0 for e in seen_late),
          f"{rl['state']} {rl.get('trigger')}")
    check("2 nến đứng im thì vẫn còn là kèo (ready_age_bars = 2)", detect_pair(drop_flat(flat(m15, i0, 2)), h4, P)["state"] == "TRIGGER")
    more_h4 = {k: list(v) + [v[-1]] if isinstance(v, list) else v for k, v in h4.items()}
    more_h4["time"][-1] = h4["time"][-1] + timedelta(hours=4)
    check("pair_lags không coi nến đứng im đã bỏ là dữ liệu thiếu", pair_lags(drop_flat(flat(m15, i0, 16)), more_h4) == []
          and drop_flat(noisy) == noisy)
    print()
    print("Result: " + ("ALL PASSED" if not fails else f"{fails} FAILED"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
