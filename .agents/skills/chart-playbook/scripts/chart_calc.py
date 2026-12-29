#!/usr/bin/env python3
"""chart_calc.py v1.16.0 - công cụ tính toán thuần Python (không cần thư viện ngoài) cho bộ skill chart-*.

Mục đích: cho agent chạy được mã một cách nhất quán các phần có công thức rõ ràng (EMA, MACD, ATR, điểm xoay
ZigZag hai thang, C1/C2 theo hướng xu thế, độ hồi, Fibo extension, lọc mục tiêu theo RR, khối lượng, kỳ vọng) và
chạy trọn quy trình đọc biểu đồ bằng một lệnh `analyze`. Phần cần phán đoán (chọn setup, viết kịch bản) vẫn nằm ở
các SKILL.md.

Dùng:
    python chart_calc.py selftest                          # kiểm tra bằng số liệu của tài liệu gốc và dữ liệu thật
    python chart_calc.py analyze --dir DU_LIEU --symbol EURUSD --market margin   # tự chọn tệp khung theo loại tài sản (h4/h1/d1 hoặc h1/m15/h4)
    python chart_calc.py analyze --primary H4.csv [--entry-frame H1.csv] [--context D1.csv]     # bộ khung crypto: 1d + 4h, vào ở 1h (hoặc 4h)
    python chart_calc.py analyze --primary H1.csv [--entry-frame M15.csv] [--context H4.csv]   # bộ khung FX: 4h + 1h, vào ở 15m (hoặc 1h)
                                 [--symbol BTCUSDT] [--market spot|margin] [--tz 7] [--drop-last] [--json]
                                 [--entry GIA --stop GIA [--equity VON --risk MUC_LO]]
                                 [--asset-class auto|crypto|fx|gold] [--flat-atr K | --flat-pct X] [--cap-pct X]
                                 [--context-warn-only] [--entry-on-primary (cùng --dir)]
                                 [--fee PCT_MOI_CHIEU] [--spread-pips PIP]   # RR và khối lượng tính sau phí; mặc định: crypto
                                                                             # 0.1%/chiều, cặp tiền 2 pip, XAUUSD 0.005%/chiều,
                                                                             # mã khác 0
    python chart_calc.py analyze --dir DU_LIEU --symbol XAUUSD --market margin [--equity VON --risk MUC_LO]   # vàng: 1d + 4h, vào ở 1h;
                                 # có lot (1 lot = 100 oz, tối thiểu 0.01) khi có --risk. Tải và phân tích một lệnh: analyze_gold.py
    python chart_calc.py depth START END EXTREME           # độ hồi của C2 so với C1
    python chart_calc.py ext P0 P1 P2                      # mức Fibo extension
    python chart_calc.py size EQUITY RISK ENTRY STOP [CAP_PCT]   # khối lượng theo mức lỗ cố định; CAP_PCT mặc định 10, 0 = không trần
    python chart_calc.py trend CSV_FILE                    # CSV có cột close (EMA 34/89)

CSV: cột bắt buộc open, high, low, close; nên có time (mili giây, giây hoặc ISO) và closed (1 nếu nến đã đóng).
Không có cột closed thì mặc định coi mọi nến là đã đóng (thêm --drop-last nếu nến cuối đang chạy).
Chỉ dùng nến ĐÃ ĐÓNG: nến đang chạy có thể đổi chiều trước khi đóng, và mọi quy tắc "đóng cửa vượt" trở nên vô nghĩa.

Bộ khung theo loại tài sản (FRAME_SETS): xu hướng chính đọc từ HAI khung (bối cảnh + chính), vào lệnh ở khung nhỏ hơn hoặc ngay
trên khung chính. crypto: 1d + 4h, vào ở 1h hoặc 4h. FX: 4h + 1h, vào ở 15m hoặc 1h. Vàng XAUUSD (gold): 1d + 4h, vào ở 1h hoặc
4h. Truyền đúng tệp của từng vai trò; khung
không khớp bộ khung của hồ sơ vẫn chạy được nhưng có cờ cảnh báo. Vào lệnh ngay trên khung chính: truyền cùng tệp cho
--primary và --entry-frame. Khung bối cảnh ngược hướng khung chính thì BIAS = STAND_ASIDE (--context-warn-only: chỉ cảnh báo).

Nhãn nguồn: hằng số mặc định nằm trong PARAMS, mỗi giá trị có nguồn ở references/rules-spec.yaml.
"""
from __future__ import annotations

import argparse
import bisect
import csv
import json
import math
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Sequence, Tuple

VERSION = "1.16.0"
Pivot = Tuple[int, float, str]  # (chỉ số nến, giá, 'H' hoặc 'L')

# Tham số. "DOC" = tài liệu gốc; "ADD" = bổ sung của người soạn (phải hiệu chỉnh), xem rules-spec.yaml.
PARAMS: Dict[str, object] = {
    "atr_length": 14,                  # ADD
    "swing_detail_mult": 3.0,          # ADD: thang chi tiết, lấy neo cho setup (mục tiêu 4-8 điểm xoay / 100 nến)
    "swing_primary_mult": 5.0,         # ADD: thang chính, xác định C1 và bối cảnh (mục tiêu 1.5-3.5 / 100 nến)
    "flat_lookback": 20,               # ADD
    "flat_pct": 1.0,                   # ADD: cách đo "EMA 89 phẳng" của hồ sơ crypto (phần trăm giá trong flat_lookback nến)
    "flat_atr": None,                  # ADD: cách đo của hồ sơ FX (bội số ATR); None = dùng flat_pct. Xem PROFILES
    "extended_ema89_atr": 6.0,         # ADD, hiệu chỉnh 2026-12-15: BTC/ETH H1+H4+D1 vượt ngưỡng ở ~2-9% số nến
    "extended_ema34_atr": 4.0,         # ADD, hiệu chỉnh 2026-12-15: BTC/ETH H1+H4+D1 vượt ngưỡng ở ~3-5% số nến
    "retest_tol_atr": 0.5,             # ADD
    "stop_buffer_atr": 0.25,           # ADD
    "min_rr": 1.0,                     # DOC tr.36
    "ext_levels": (0.618, 1.0, 1.618, 2.618),  # DOC tr.10, 16
    "tp_levels": (1.0, 1.618, 2.618),  # DOC tr.16
    "max_pct_equity": 0.10,            # ADD
    "fee_pct_side": 0.0,               # ADD: phí sàn mỗi chiều, % giá trị lệnh. Mặc định theo loại tài sản ở COST_DEFAULTS
    "spread_pips": 0.0,                # ADD: spread và hoa hồng quy ra pip, khứ hồi, cho cặp tiền. Mặc định ở COST_DEFAULTS
    "detail_swings_per_100": (4.0, 8.0),    # ADD
    "primary_swings_per_100": (1.5, 3.5),   # ADD
    "min_bars_primary": 200,           # ADD
    "confluence_fib_min": 0.382,            # ADD: điểm hội tụ setup A (chỉ ghi chú), C2 hồi 38.2-50% C1
    "confluence_fib_max": 0.50,
    "confluence_level_atr": 0.5,            # ADD: cản cũ đã phá nằm cách điểm hồi xa nhất không quá 0.5 ATR khung chính
    "tentative_end_min_bounce_atr": 2.0,    # ADD: đáy/đỉnh tạm thời chỉ làm điểm cuối C1 khi giá đã bật ra >= 2 ATR
    "dow_max_retrace": 0.80,                # người dùng (28/12/2026): C2 hồi từ mức này trở lên thì Down đó không có giá trị
    "recent_pivots_for_divergence": 4,      # ADD: chỉ báo phân kỳ nếu điểm xoay sau nằm trong 4 điểm xoay gần nhất
    "context_gate": True,                   # ADD: khung bối cảnh ngược hướng khung chính thì BIAS = STAND_ASIDE (False: chỉ cảnh báo như v1.3)
    "cycle_min_run_bars": 10,               # ADD: đợt UP/DOWN ngắn hơn số nến này coi là nhiễu khi tìm đầu chu kỳ
    "cycle_swing_mult": 3.0,                # ADD: ngưỡng xoay (× ATR) của khung chu kỳ để tìm điểm cuối C1 đầu chu kỳ
}

# Hồ sơ tham số theo loại tài sản. Hồ sơ crypto chính là PARAMS mặc định ở trên (không đổi so với các bản trước), nên kết quả
# trên crypto không đổi. Hồ sơ FX chỉ khác hai tham số, đều [ADD] (số đo và cách chọn: references/rules-spec.yaml, scripts/calibrate_flat.py),
# và có bộ khung nến riêng (FRAME_SETS bên dưới):
# - flat_atr: EMA 89 "phẳng" khi đổi dưới K lần ATR trong 20 nến. Cách đo theo phần trăm (1%) làm 97-100% nến H4 của 9 cặp tiền
#   chính thành "phẳng", tức bộ lọc xu hướng luôn bảo đứng ngoài, dù xu hướng nhìn rất rõ;
# - max_pct_equity: bỏ trần 10% vốn mỗi lệnh. Trần đó là quy tắc của giao dịch spot; với FX ký quỹ, cùng một mức lỗ cố định
#   thường cần giá trị danh nghĩa lớn hơn vốn (dừng lỗ 0.9% cho mức lỗ 0.5% vốn cần giá trị danh nghĩa gần 60% vốn).
# K = 0.65 ATR/20 nến là mốc làm bộ lọc H4 của 9 cặp tiền chính (Yahoo, 2025-01 đến 2026-12, 26.752 nến) bảo "đứng ngoài" ở 52% số nến,
# gần bằng 51% của 6 mã crypto (Binance, cùng giai đoạn, 24.588 nến) với mốc 1% hiện tại. Chọn theo nguyên tắc đó, không theo
# kết luận của cặp nào. Chạy lại bằng scripts/calibrate_flat.py khi đổi dữ liệu.
# Kiểm lại ngày 2026-12-18 trên đúng ba khung của bộ khung FX (M15: 59 ngày gần nhất, 35.588 nến; H1: 2025-01 đến 2026-12, 105.709 nến;
# H4: 26.752 nến; 9 cặp gộp): cùng mốc 0.65 ATR cho UNCLEAR 51% ở M15, 51% ở H1, 52% ở H4, nên không cần mốc riêng cho từng khung.
FX_FLAT_ATR = 0.65
# Hồ sơ gold (vàng XAUUSD, từ 1.11) [ADD]: tham số như FX (EMA 89 phẳng theo ATR, không trần vốn) nhưng bộ khung 1d + 4h, vào ở 1h
# (FRAME_SETS). Số đo trên giá chỉ số XAUUSDT 12/2025 - 12/2026 ở references/fx-profile.md mục 10; chưa kiểm ngoài mẫu, chưa backtest.
GOLD_FLAT_ATR = 0.65
PROFILES: Dict[str, Dict[str, object]] = {
    "crypto": {},
    "fx": {"flat_atr": FX_FLAT_ATR, "max_pct_equity": None},
    "gold": {"flat_atr": GOLD_FLAT_ATR, "max_pct_equity": None},
}

# Phí giao dịch mặc định theo LOẠI TÀI SẢN đoán từ tên mã (asset_kind), không theo hồ sơ tham số [ADD]. RR, bộ lọc RR >= 1 và khối
# lượng đều tính SAU phí. Đây là giả định, không phải phí của sàn người dùng: đổi bằng --fee và --spread-pips. Swap, phí funding
# và trượt giá không tính. Tài liệu gốc không nói tới phí.
COST_DEFAULTS: Dict[str, Dict[str, float]] = {
    "crypto": {"fee_pct_side": 0.1, "spread_pips": 0.0},    # 0.1% mỗi chiều: mức spot cơ bản phổ biến
    "fx": {"fee_pct_side": 0.0, "spread_pips": 2.0},        # 2 pip khứ hồi: thận trọng cho tiền chính, cặp chéo có thể cao hơn
    "gold": {"fee_pct_side": 0.005, "spread_pips": 0.0},    # XAUUSD: 0.005%/chiều ≈ 0.36 USD/oz khứ hồi ở giá 3600 (spread + hoa hồng)
    "other": {"fee_pct_side": 0.0, "spread_pips": 0.0},     # chỉ số, cổ phiếu, mã lạ: không đoán phí
}

# Bộ khung nến theo loại tài sản [ADD, theo cách đọc biểu đồ của người dùng bộ skill]. Xu hướng chính đọc từ HAI khung: bối cảnh + chính
# (cùng hướng thì xu hướng chính rõ; ngược hướng thì đứng ngoài). Vào lệnh ở khung vào lệnh mặc định, hoặc ngay trên khung chính.
#   crypto: 1d (bối cảnh) + 4h (chính) · vào lệnh ở 1h, hoặc 4h        FX: 4h (bối cảnh) + 1h (chính) · vào lệnh ở 15m, hoặc 1h
#   gold (XAUUSD): 1d (bối cảnh) + 4h (chính) · vào lệnh ở 1h, hoặc 4h (theo yêu cầu vàng của người dùng 23/12/2026; muốn bộ khung
#   FX thì chạy với --asset-class fx)
# Mỗi khung dịch xuống một bậc so với crypto; tham số theo ATR (EMA phẳng, quá xa EMA, hai thang ZigZag) dùng chung cho mọi khung
# (đo trên 9 cặp tiền: xem references/fx-profile.md). Khung truyền vào không khớp thì vẫn chạy nhưng có cờ cảnh báo.
FRAME_SETS: Dict[str, Dict[str, str]] = {
    "crypto": {"context": "D1", "primary": "H4", "entry": "H1"},
    "fx": {"context": "H4", "primary": "H1", "entry": "M15"},
    "gold": {"context": "D1", "primary": "H4", "entry": "H1"},
}
_FX_MAJOR = ("USD", "EUR", "GBP", "JPY", "AUD", "NZD", "CAD", "CHF")   # 8 tiền chính: nhóm đã hiệu chỉnh
_FX_OTHER = ("SEK", "NOK", "DKK", "PLN", "CZK", "HUF", "TRY", "ZAR", "MXN", "SGD", "HKD", "CNH", "CNY", "KRW", "INR",
             "BRL", "ILS", "THB")                                       # nhận ra là FX nhưng chưa hiệu chỉnh

# Vàng giao ngay XAUUSD (từ 1.11). Lot theo quy ước phổ biến của sàn: 1 lot = 100 oz, tối thiểu và bước 0.01 lot; 1 pip = 0.10 USD/oz
# (1 "giá" = 1 USD = 10 pip). Sàn khác quy ước thì đổi số cho đúng sàn [ADD].
GOLD_OZ_PER_LOT = 100.0
GOLD_LOT_STEP = 0.01
GOLD_PIP = 0.1
DATA_SOURCES = {"binance-index-XAUUSDT": "chỉ số Binance XAUUSDT (không phải giá sàn)"}   # cột source của CSV -> nhãn


def is_gold(symbol: str) -> bool:
    """Chỉ đúng vàng giao ngay XAUUSD, kể cả tiền tố sàn và đuôi broker (OANDA:XAUUSD, XAU/USD, XAUUSDm, XAUUSD.r). XAUUSDT và
    PAXGUSDT là hợp đồng crypto, không tính."""
    s = symbol.split(":")[-1].upper().replace("/", "").strip()
    return re.split(r"[.#_\-\s]", s)[0] in ("XAUUSD", "XAUUSDM")


def gold_lot_size(risk_amount: float, entry: float, stop: float, cost: float = 0.0, notional: Optional[float] = None) -> Dict:
    """Lot XAUUSD theo mức lỗ (USD): số oz = mức lỗ / (khoảng cách dừng lỗ + phí khứ hồi, USD/oz), 1 lot = 100 oz, làm tròn XUỐNG bước
    0.01. notional (nếu có) là giá trị lệnh đã tính (có thể bị chặn trần % vốn): khi đó số oz = notional / entry.

    fits = False khi ngay lot tối thiểu (0.01 = 1 oz) đã mất nhiều hơn mức lỗ (hoặc trần vốn không đủ); max_stop = khoảng cách dừng lỗ
    xa nhất mà lot tối thiểu vẫn nằm trong mức lỗ."""
    per_oz = abs(entry - stop) + cost
    if per_oz <= 0 or risk_amount <= 0:
        raise ValueError("mức lỗ phải dương và dừng lỗ phải khác giá vào")
    oz_exact = risk_amount / per_oz if notional is None else notional / entry
    lots = round(math.floor(oz_exact / GOLD_OZ_PER_LOT / GOLD_LOT_STEP + 1e-9) * GOLD_LOT_STEP, 2)
    min_oz = GOLD_LOT_STEP * GOLD_OZ_PER_LOT
    return {"risk": risk_amount, "stop_dist": abs(entry - stop), "cost": cost, "oz_exact": oz_exact, "lots": lots, "oz": lots * GOLD_OZ_PER_LOT,
            "loss_if_stopped": lots * GOLD_OZ_PER_LOT * per_oz, "min_lot": GOLD_LOT_STEP, "min_lot_loss": min_oz * per_oz,
            "max_stop": risk_amount / min_oz - cost, "fits": lots >= GOLD_LOT_STEP - 1e-12}


def fx_pair(symbol: str) -> Optional[str]:
    """Mã chuẩn 6 chữ cái của một cặp tiền (EURUSD), kể cả khi tên có tiền tố sàn, dấu ngăn hoặc đuôi của broker: OANDA:EUR_USD, EUR/USD,
    EURUSDm, EURUSD.r, EURUSD-ECN, USDJPY=X. None nếu không phải cặp tiền.

    EURUSDT và EURUSDC là cặp crypto (USDT, USDC) nên không tính; chỉ EURUSDc với chữ c viết thường mới là đuôi tài khoản cent của sàn."""
    known = _FX_MAJOR + _FX_OTHER

    def pair_of(s: str) -> Optional[str]:
        return s if len(s) == 6 and s[:3] != s[3:] and s[:3] in known and s[3:] in known else None

    name = symbol.split(":")[-1].strip()
    plain = pair_of("".join(ch for ch in name if ch.isalpha()).upper())
    if plain:
        return plain
    # đuôi là tối đa 5 chữ cái dính liền (m, pro, micro), hoặc một dấu (không phải / hay khoảng trắng) rồi tối đa 5 chữ, số (.r, _i, -ECN, =X)
    m = re.fullmatch(r"([A-Za-z]{3})[/_\-\s]*([A-Za-z]{3})(?:([A-Za-z]{1,5})|[^A-Za-z0-9/\s]([A-Za-z0-9]{1,5}))", name)
    if not m:
        return None
    code, word = m.group(1) + m.group(2), m.group(3) or ""
    if (word or m.group(4)).upper() in known:                       # hai mã gõ liền (EURUSDGBP): không đoán, để báo lỗi
        return None
    if word[:1] in tuple("tTcC") and not (word in ("c", "cent") and code.isupper()):
        return None
    return pair_of(code.upper())


def detect_asset_class(symbol: str) -> Tuple[str, str]:
    """Đoán loại tài sản từ tên mã: XAUUSD là gold; cặp tiền (USDJPY, EUR/USD, OANDA:GBPUSD, và tên có đuôi sàn như EURUSDm: xem fx_pair) thì
    FX, còn lại crypto.

    Mã crypto như BTCUSDT, ETHBTC hay EURUSDT không bị nhận nhầm. Muốn khác thì truyền asset_class rõ ràng."""
    if is_gold(symbol):
        return "gold", f"mã {symbol} là vàng giao ngay"
    s = fx_pair(symbol)
    if s:
        major = s[:3] in _FX_MAJOR and s[3:] in _FX_MAJOR
        return "fx", (f"mã {symbol} là cặp tiền {s[:3]}/{s[3:]}"
                      + ("" if major else " (ngoài nhóm 8 tiền chính đã hiệu chỉnh: ngưỡng chưa được kiểm trên cặp này)"))
    return "crypto", "mặc định, mã không phải cặp tiền"


def resolve_profile(asset_class: Optional[str], symbol: str) -> Tuple[str, str]:
    """('crypto' | 'fx' | 'gold', lý do). asset_class: auto/None (đoán theo tên mã), crypto, fx, gold."""
    if asset_class in (None, "", "auto"):
        return detect_asset_class(symbol)
    if asset_class not in PROFILES:
        raise ValueError("asset_class phải là auto, " + ", ".join(PROFILES))
    return asset_class, "chọn thủ công"


# Loại tài sản theo tên mã, dùng cho phí mặc định và cảnh báo "chưa hiệu chỉnh" (hồ sơ tham số có crypto, fx và gold).
_METALS_OIL = ("XAU", "XAG", "XPT", "XPD", "PAXG", "GOLD", "SILVER", "USOIL", "UKOIL", "WTI", "BRENT", "NATGAS", "NGAS")
_INDICES = ("US30", "US500", "US100", "SPX", "SPX500", "NAS100", "NDX", "DJI", "DXY", "VNINDEX", "VN30", "HNXINDEX",
            "JP225", "NIKKEI", "DE40", "GER40", "UK100", "HK50")
_CRYPTO_QUOTES = ("USDT", "USDC", "FDUSD", "BUSD", "TUSD", "DAI", "BTC", "ETH", "BNB")
_CRYPTO_BASES = ("BTC", "ETH", "BNB", "SOL", "XRP", "ADA", "DOGE", "DOT", "LTC", "LINK", "AVAX", "TRX", "BCH", "XLM", "ATOM",
                 "NEAR", "UNI", "AAVE", "ETC", "FIL", "APT", "ARB", "OP", "SUI", "TON", "SHIB", "PEPE", "MATIC", "POL",
                 "EOS", "FET", "XMR", "ICP", "HBAR", "INJ", "RENDER", "WLD", "SEI", "TIA")


def asset_kind(symbol: str) -> str:
    """'fx' | 'gold' (XAUUSD) | 'crypto' | 'other'. other = bạc, dầu, chỉ số, cổ phiếu, hợp đồng vàng kiểu XAUUSDT hoặc mã không nhận ra
    (kể cả khi không có tên mã)."""
    detected = detect_asset_class(symbol)[0]
    if detected in ("fx", "gold"):
        return detected
    s = symbol.split(":")[-1].upper().strip()
    for suffix in (".P", ".PERP"):                                  # hợp đồng vĩnh viễn ghi kiểu TradingView
        if s.endswith(suffix):
            s = s[:-len(suffix)]
    s = "".join(ch for ch in s if ch.isalnum())
    if s.endswith("PERP") and len(s) > 4:
        s = s[:-4]
    if s.startswith(_METALS_OIL) or s in _INDICES or (s.endswith("USD") and s[:-3] in _INDICES):
        return "other"
    if any(s.endswith(q) and len(s) > len(q) for q in _CRYPTO_QUOTES):
        return "crypto"
    fiat = _FX_MAJOR + _FX_OTHER
    if any(s == b or (s.startswith(b) and s[len(b):] in fiat) for b in _CRYPTO_BASES):
        return "crypto"
    return "other"


def pip_size(symbol: str) -> float:
    """1 pip của cặp tiền: 0.01 khi tiền định giá là JPY hoặc HUF, còn lại 0.0001. Vàng XAUUSD: 0.10 USD/oz."""
    if is_gold(symbol):
        return GOLD_PIP
    s = "".join(ch for ch in symbol.split(":")[-1] if ch.isalpha()).upper()
    return 0.01 if s[3:6] in ("JPY", "HUF") else 0.0001


def trade_cost(entry: float, fee_pct_side: float, spread_pips: float = 0.0, pip: float = 0.0001) -> float:
    """Phí khứ hồi của một lệnh tính bằng đơn vị giá: phí hai chiều theo % giá trị, cộng spread theo pip."""
    return entry * 2.0 * fee_pct_side / 100.0 + spread_pips * pip


def cost_text(costs: Dict) -> str:
    """Một câu nói RR và khối lượng đã trừ phí gì; dùng chung cho báo cáo và hình."""
    fee, pips = float(costs.get("fee_pct_side") or 0.0), float(costs.get("spread_pips") or 0.0)
    parts = ([f"phí {fee:g}%/chiều"] if fee else []) + ([f"spread {pips:g} pip"] if pips else [])
    if not parts:
        return "CHƯA trừ phí/spread"
    usd = costs.get("usd_per_oz")                  # vàng: nói thêm quy ra USD/oz cho dễ đối chiếu với spread của sàn
    tail = f" (≈{usd:.2f} USD/oz khứ hồi)" if costs.get("kind") == "gold" and usd is not None else ""
    return "đã trừ " + " và ".join(parts) + tail + (" (giả định)" if costs.get("assumed") else " (bạn đặt)")


class _ParamScope:
    """Đặt tạm một số tham số trong PARAMS và khôi phục khi ra khỏi khối with (không rò rỉ sang lần phân tích khác)."""

    def __init__(self, changes: Dict[str, object]):
        self.changes: Dict[str, object] = changes
        self.saved: Dict[str, object] = {}

    def __enter__(self) -> "_ParamScope":
        for k, v in self.changes.items():
            if k not in PARAMS:
                raise KeyError(f"tham số không có trong PARAMS: {k}")
            self.saved[k] = PARAMS[k]
            PARAMS[k] = v
        return self

    def __exit__(self, *exc) -> bool:
        PARAMS.update(self.saved)
        return False


_SEVERITY = {"SHALLOW": 0, "DEEP": 1, "REVERSAL_RISK": 2}


# ---------------------------------------------------------------- chỉ báo

def ema(values: Sequence[float], length: int) -> List[Optional[float]]:
    """EMA, khởi tạo bằng SMA của `length` giá trị đầu. Các giá trị đầu là None.

    Lưu ý: giá trị của vài trăm nến đầu có thể lệch nhẹ so với nền tảng khác tùy cách khởi tạo."""
    if length < 1:
        raise ValueError("length phải >= 1")
    out: List[Optional[float]] = [None] * len(values)
    if len(values) < length:
        return out
    k = 2.0 / (length + 1)
    prev = sum(values[:length]) / length
    out[length - 1] = prev
    for i in range(length, len(values)):
        prev = values[i] * k + prev * (1 - k)
        out[i] = prev
    return out


def macd(values: Sequence[float], fast: int = 12, slow: int = 26, signal: int = 9):
    """Trả về (đường MACD, đường tín hiệu, histogram); phần chưa đủ dữ liệu là None."""
    ef, es = ema(values, fast), ema(values, slow)
    line: List[Optional[float]] = [None if a is None or b is None else a - b for a, b in zip(ef, es)]
    sig: List[Optional[float]] = [None] * len(values)
    hist: List[Optional[float]] = [None] * len(values)
    idx = [i for i, v in enumerate(line) if v is not None]
    if len(idx) >= signal:
        sub = [line[i] for i in idx]
        s = ema(sub, signal)
        for j, i in enumerate(idx):
            sig[i] = s[j]
            if s[j] is not None:
                hist[i] = line[i] - s[j]
    return line, sig, hist


def atr(high: Sequence[float], low: Sequence[float], close: Sequence[float], length: int = 14):
    """ATR kiểu Wilder."""
    n = len(close)
    tr: List[float] = []
    for i in range(n):
        if i == 0:
            tr.append(high[i] - low[i])
        else:
            tr.append(max(high[i] - low[i], abs(high[i] - close[i - 1]), abs(low[i] - close[i - 1])))
    out: List[Optional[float]] = [None] * n
    if n < length:
        return out
    prev = sum(tr[:length]) / length
    out[length - 1] = prev
    for i in range(length, n):
        prev = (prev * (length - 1) + tr[i]) / length
        out[i] = prev
    return out


# ---------------------------------------------------------------- cấu trúc

def zigzag(high: Sequence[float], low: Sequence[float], threshold) -> Tuple[List[Pivot], Optional[Pivot]]:
    """Điểm xoay theo ngưỡng đảo chiều.

    threshold: số (giá tuyệt đối) hoặc dãy theo từng nến (ví dụ 3 * ATR). Giá trị None thì bỏ qua nến đó.
    Trả về (các điểm xoay ĐÃ xác nhận, điểm cực trị tạm thời chưa xác nhận hoặc None)."""
    n = len(high)

    def thr(i: int):
        return threshold[i] if isinstance(threshold, (list, tuple)) else threshold

    confirmed: List[Pivot] = []
    direction = 0  # 0 chưa rõ, +1 đang đi lên (theo dõi đỉnh), -1 đang đi xuống (theo dõi đáy)
    hi = (0, high[0]) if n else (0, 0.0)
    lo = (0, low[0]) if n else (0, 0.0)
    for i in range(1, n):
        t = thr(i)
        if t is None:
            continue
        if direction == 0:
            if high[i] > hi[1]:
                hi = (i, high[i])
            if low[i] < lo[1]:
                lo = (i, low[i])
            if hi[1] - low[i] >= t and hi[0] <= i and hi[0] != i:
                confirmed.append((hi[0], hi[1], "H"))
                direction, lo = -1, (i, low[i])
            elif high[i] - lo[1] >= t and lo[0] != i:
                confirmed.append((lo[0], lo[1], "L"))
                direction, hi = 1, (i, high[i])
        elif direction == 1:
            if high[i] > hi[1]:
                hi = (i, high[i])
            elif hi[1] - low[i] >= t:
                confirmed.append((hi[0], hi[1], "H"))
                direction, lo = -1, (i, low[i])
        else:
            if low[i] < lo[1]:
                lo = (i, low[i])
            elif high[i] - lo[1] >= t:
                confirmed.append((lo[0], lo[1], "L"))
                direction, hi = 1, (i, high[i])
    tentative: Optional[Pivot] = None
    if direction == 1:
        tentative = (hi[0], hi[1], "H")
    elif direction == -1:
        tentative = (lo[0], lo[1], "L")
    return confirmed, tentative


def find_divergences(pivots: Sequence[Pivot], series: Sequence[Optional[float]], window: int = 2) -> List[Dict]:
    """Phân kỳ/hội tụ giữa các cặp điểm xoay liên tiếp CÙNG LOẠI.

    series: đường MACD hoặc histogram. Giá trị tại điểm xoay lấy cực trị trong ±window nến.
    Phân kỳ giảm: giá đỉnh sau cao hơn, MACD thấp hơn, cả hai trên 0. Hội tụ tăng: giá đáy sau thấp hơn,
    MACD cao hơn, cả hai dưới 0. Chỉ là cảnh báo, không phải tín hiệu vào lệnh."""

    def val(i: int, kind: str) -> Optional[float]:
        lo_i, hi_i = max(0, i - window), min(len(series), i + window + 1)
        xs = [x for x in series[lo_i:hi_i] if x is not None]
        if not xs:
            return None
        return max(xs) if kind == "H" else min(xs)

    out: List[Dict] = []
    last: Dict[str, Optional[Tuple[int, float, float]]] = {"H": None, "L": None}
    for idx, price, kind in pivots:
        v = val(idx, kind)
        if v is None:
            continue
        prev = last[kind]
        if prev is not None:
            p_idx, p_price, p_v = prev
            if kind == "H" and price > p_price and v < p_v and v > 0 and p_v > 0:
                out.append({"type": "bearish_divergence", "from": p_idx, "to": idx,
                            "price_from": p_price, "price_to": price})
            if kind == "L" and price < p_price and v > p_v and v < 0 and p_v < 0:
                out.append({"type": "bullish_convergence", "from": p_idx, "to": idx,
                            "price_from": p_price, "price_to": price})
        last[kind] = (idx, price, v)
    return out


def divergence_status(div: Dict, highs: Sequence[float], lows: Sequence[float]) -> str:
    """FAILED nếu sau cặp điểm xoay đó giá đã lập đỉnh cao hơn (phân kỳ giảm) hoặc đáy thấp hơn (hội tụ tăng).

    Đây là điều tài liệu cảnh báo: phân kỳ/hội tụ chỉ là đèn báo, giá vẫn có thể đi tiếp [DOC tr.36, 48]."""
    i = div["to"]
    if div["type"] == "bearish_divergence":
        return "FAILED" if max(highs[i + 1:] or [float("-inf")]) > div["price_to"] else "STANDING"
    return "FAILED" if min(lows[i + 1:] or [float("inf")]) < div["price_to"] else "STANDING"


def classify_trend(close: float, ef: float, es: float, es_prev: float, atr_value: Optional[float],
                   flat_pct: float = 1.0, flat_atr: Optional[float] = None) -> Dict:
    """Quy tắc của bộ lọc xu hướng tại MỘT nến: UP khi giá nằm trên cả hai EMA và EMA 89 dốc lên đủ rõ, DOWN đối xứng,
    còn lại UNCLEAR (đứng ngoài). `es_prev` là EMA 89 cách đây flat_lookback nến.

    "Dốc đủ rõ" có hai cách đo, đều là [ADD] (tài liệu chỉ nói "EMA đi ngang thì sideway" [DOC tr.23], không có con số):
    - theo phần trăm giá (mặc định, hồ sơ crypto): EMA 89 đổi hơn flat_pct % trong flat_lookback nến;
    - theo ATR (hồ sơ FX, khi flat_atr khác None): EMA 89 đổi hơn flat_atr lần ATR(14) của chính khung đó. Cách này không
      phụ thuộc mức biến động của tài sản; cặp tiền chỉ di chuyển vài chục pip mỗi ngày nên theo phần trăm gần như luôn là "phẳng"."""
    change_abs = es - es_prev
    change_pct = change_abs / es * 100.0
    change_atr = change_abs / atr_value if atr_value else None
    above = close > ef and close > es
    below = close < ef and close < es
    if flat_atr is not None:
        if change_atr is None:
            return {"state": "UNCLEAR", "change_pct": change_pct, "change_atr": None, "rule": "atr", "reason": "thiếu ATR"}
        up_ok, down_ok, rule = change_atr > flat_atr, change_atr < -flat_atr, "atr"
    else:
        up_ok, down_ok, rule = change_pct > flat_pct, change_pct < -flat_pct, "pct"
    state = "UP" if (above and up_ok) else "DOWN" if (below and down_ok) else "UNCLEAR"
    return {"state": state, "change_pct": change_pct, "change_atr": change_atr, "rule": rule}


def trend_state(closes: Sequence[float], fast: int = 34, slow: int = 89, flat_lookback: int = 20,
                flat_pct: float = 1.0, atr_value: Optional[float] = None, flat_atr: Optional[float] = None) -> Dict:
    """Trạng thái UP / DOWN / UNCLEAR ở nến cuối theo skill chart-trend-filter (tham số phẳng: ADD).

    flat_atr khác None (hồ sơ FX) thì cần atr_value, là ATR(14) tại nến cuối; xem classify_trend."""
    ef, es = ema(closes, fast), ema(closes, slow)
    i = len(closes) - 1
    if i < flat_lookback or es[i] is None or es[i - flat_lookback] is None or ef[i] is None:
        return {"state": "UNCLEAR", "reason": "không đủ dữ liệu cho EMA 89"}
    r = classify_trend(closes[i], ef[i], es[i], es[i - flat_lookback], atr_value, flat_pct, flat_atr)
    out = {"state": r["state"], "close": closes[i], "ema_fast": ef[i], "ema_slow": es[i],
           "ema_slow_change_pct": round(r["change_pct"], 3),
           "ema_slow_change_atr": None if r["change_atr"] is None else round(r["change_atr"], 3),
           "flat_pct": flat_pct, "flat_atr": flat_atr, "flat_rule": r["rule"]}
    if r.get("reason"):
        out["reason"] = r["reason"]
    return out


def relation(close: float, e34: Optional[float], e89: Optional[float]) -> str:
    """Vị trí của giá so với hai EMA: ABOVE_BOTH, BELOW_BOTH, BETWEEN, NO_DATA."""
    if e34 is None or e89 is None:
        return "NO_DATA"
    if close > e34 and close > e89:
        return "ABOVE_BOTH"
    if close < e34 and close < e89:
        return "BELOW_BOTH"
    return "BETWEEN"


def side_flips(closes: Sequence[float], e34: Sequence[Optional[float]], e89: Sequence[Optional[float]], window: int = 13) -> Dict:
    """Số lần giá đổi phía so với hai EMA (trên cả hai, dưới cả hai, hoặc giữa hai đường) trong `window` nến đóng cửa cuối.

    Đây là dấu hiệu "giá cắt qua lại EMA liên tục" mà tài liệu gọi là đi ngang, nơi cách vào lệnh theo EMA 'chết sặc tiết'
    [DOC tr.23, 25]. Chỉ là thông tin: từ 3 lần trở lên thì `whipsaw` = True và báo cáo ghi một dòng cảnh báo; KHÔNG đổi BIAS hay
    trạng thái nào (BIAS vẫn chỉ dựa vào độ dốc EMA 89, xem classify_trend). Cùng cách đếm và cùng ngưỡng 3 với hình khung vào
    lệnh của render_chart.py [ADD, v1.7]."""
    sides: List[Optional[str]] = []
    for c, a, b in zip(closes, e34, e89):
        sides.append(None if a is None or b is None else ("A" if c > a and c > b else "B" if c < a and c < b else "M"))
    n = len(sides)
    cnt = sum(1 for i in range(max(1, n - window), n) if sides[i] is not None and sides[i - 1] is not None and sides[i] != sides[i - 1])
    return {"window": window, "count": cnt, "whipsaw": cnt >= 3}


def distance_to_emas(close: float, e34: Optional[float], e89: Optional[float], atr_v: Optional[float],
                     th89: Optional[float] = None, th34: Optional[float] = None) -> Optional[Dict]:
    """Khoảng cách từ giá tới EMA tính bằng ATR, và cờ 'quá xa EMA' (giá căng, dễ quay về EMA).

    Ngưỡng mặc định 6 ATR (EMA 89) hoặc 4 ATR (EMA 34), hiệu chỉnh ngày 2026-12-15 trên BTC/ETH H1, H4, D1:
    vượt ngưỡng ở khoảng 2-9% (EMA 89) và 3-5% (EMA 34) số nến. Tài liệu chỉ nói "giá xa MA sẽ quay lại" [DOC tr.23];
    con số là [ADD]. Quy tắc dùng: không đuổi theo chiều xu thế khi cờ bật, chờ hồi về vùng giá trị hoặc test lại."""
    if e34 is None or e89 is None or not atr_v:
        return None
    th89 = PARAMS["extended_ema89_atr"] if th89 is None else th89
    th34 = PARAMS["extended_ema34_atr"] if th34 is None else th34
    d34, d89 = (close - e34) / atr_v, (close - e89) / atr_v
    x89, x34 = abs(d89) > th89, abs(d34) > th34
    ref = d89 if x89 else d34
    return {"d34_atr": d34, "d89_atr": d89, "extended": bool(x89 or x34), "ema89": bool(x89), "ema34": bool(x34),
            "side": ("ABOVE" if ref > 0 else "BELOW") if (x89 or x34) else None,
            "thresholds_atr": {"ema89": th89, "ema34": th34}}


def dow_sequence(pivots: Sequence[Pivot], tentative: Optional[Pivot]) -> Dict:
    """Chuỗi đỉnh-đáy theo Dow. label_confirmed chỉ tính điểm đã xác nhận.

    label tính thêm điểm cực trị tạm thời, nhưng CHỈ khi điểm đó đã vượt điểm xoay cùng loại trước nó (đáy tạm thấp hơn
    đáy trước, hoặc đỉnh tạm cao hơn đỉnh trước): đó là sự thật đã xảy ra. Đáy tạm cao hơn đáy trước thì chưa phải
    "đáy cao dần", vì nhịp đi xuống còn đang chạy và có thể đi tiếp. provisional=True nghĩa là hai nhãn khác nhau."""

    def label_of(pts):
        highs = [p for p in pts if p[2] == "H"]
        lows = [p for p in pts if p[2] == "L"]
        if len(highs) < 2 or len(lows) < 2:
            return "INSUFFICIENT", highs, lows
        hh, hl = highs[-1][1] > highs[-2][1], lows[-1][1] > lows[-2][1]
        if hh and hl:
            return "UPTREND", highs, lows
        if (not hh) and (not hl):
            return "DOWNTREND", highs, lows
        return "RANGE", highs, lows

    full = list(pivots)
    if tentative is not None:
        same = [p for p in pivots if p[2] == tentative[2]]
        if same and ((tentative[2] == "L" and tentative[1] < same[-1][1])
                     or (tentative[2] == "H" and tentative[1] > same[-1][1])):
            full.append(tentative)
    label, highs, lows = label_of(full)
    label_c, _, _ = label_of(list(pivots))
    return {"label": label, "label_confirmed": label_c, "provisional": label != label_c,
            "highs": highs[-3:], "lows": lows[-3:]}


def leg_structure(pivots: Sequence[Pivot], tentative: Optional[Pivot], highs: Sequence[float],
                  lows: Sequence[float], closes: Sequence[float], direction: Optional[str],
                  atr_v: Optional[float] = None, min_bounce_atr: Optional[float] = None) -> Dict:
    """C1 và C2 THEO HƯỚNG XU THẾ (direction = "UP" hoặc "DOWN", lấy từ bộ lọc EMA hoặc chuỗi Dow).

    C1 = nhịp gần nhất đã hoàn tất cùng hướng xu thế (xu thế giảm: từ đỉnh xuống đáy; tăng: từ đáy lên đỉnh).
    C2 = nhịp ngược chiều sau điểm cuối C1, kết thúc khi có nến đóng cửa vượt điểm cuối C1 (phá cấu trúc).
    Điểm khác với cách lấy hai điểm xoay gần nhất: nếu nhịp gần nhất là nhịp hồi ngược xu thế thì nó là C2,
    không phải C1 (lỗi đã gặp trên BTCUSDT H4 ngày 2026-12-15).

    Sau một cú sập/bứt phá, ATR phình ra nên ngưỡng ZigZag cũng phình theo và đáy/đỉnh mới chưa được xác nhận dù giá
    đã bật ra rõ. Nếu truyền atr_v và min_bounce_atr, điểm cực trị tạm thời (cùng loại với điểm cuối C1) được dùng làm
    điểm cuối C1 khi giá đã bật ngược ít nhất min_bounce_atr × ATR kể từ đó; kết quả gắn c1_end_provisional=True."""
    if direction not in ("UP", "DOWN"):
        return {"state": "NO_DIRECTION"}
    down = direction == "DOWN"
    end_kind, start_kind = ("L", "H") if down else ("H", "L")
    pairs = []
    for j in range(1, len(pivots)):
        if pivots[j][2] == end_kind and pivots[j - 1][2] == start_kind:
            pairs.append((pivots[j - 1], pivots[j], False))
    if (tentative is not None and tentative[2] == end_kind and atr_v and min_bounce_atr
            and pivots and pivots[-1][2] == start_kind):
        after = (highs if down else lows)[tentative[0] + 1:]
        if after:
            bounce = (max(after) - tentative[1]) if down else (tentative[1] - min(after))
            if bounce >= min_bounce_atr * atr_v:
                pairs.append((pivots[-1], tentative, True))
    if not pairs:
        return {"state": "NO_C1"}
    (s_i, s_p, _), (e_i, e_p, _), e_provisional = pairs[-1]
    n = len(closes)
    break_i = None
    for i in range(e_i + 1, n):
        if (down and closes[i] < e_p) or ((not down) and closes[i] > e_p):
            break_i = i
            break
    win_end = n if break_i is None else break_i
    if e_i + 1 < win_end:
        seg = (highs if down else lows)[e_i + 1:win_end]
        c2_p = max(seg) if down else min(seg)
        c2_i = e_i + 1 + seg.index(c2_p)
    else:
        c2_p, c2_i = e_p, e_i  # C2 chưa bắt đầu
    depth_max = retracement_depth(s_p, e_p, c2_p)
    depth_now = retracement_depth(s_p, e_p, closes[-1])
    exceeds = (c2_p >= s_p) if down else (c2_p <= s_p)
    peak_confirmed = any(p[2] == start_kind and p[0] > e_i for p in pivots)
    return {
        "state": "OK", "direction": direction,
        "c1": {"start": (s_i, s_p), "end": (e_i, e_p)},
        "c2": {"extreme": (c2_i, c2_p), "peak_confirmed": peak_confirmed},
        "depth_max": depth_max, "class": classify_depth(depth_max), "depth_now": depth_now,
        "beyond_c1_end_now": (closes[-1] < e_p) if down else (closes[-1] > e_p),
        "broken_by_close": break_i is not None, "break_index": break_i,
        "c2_exceeds_c1": bool(exceeds), "c1_end_provisional": bool(e_provisional),
    }


def scale_robustness(classes: Dict[str, str]) -> Dict:
    """So nhãn độ hồi giữa hai thang. Khác nhau thì dùng nhãn thận trọng hơn (độ hồi sâu hơn = xu thế yếu hơn)."""
    vals = [v for v in classes.values() if v]
    if not vals:
        return {"robust": None, "class_used": None}
    return {"robust": len(set(vals)) == 1, "class_used": max(vals, key=lambda v: _SEVERITY[v])}


# ---------------------------------------------------------------- Fibonacci

def retracement_depth(c1_start: float, c1_end: float, c2_extreme: float) -> float:
    """Phần của C1 đã bị C2 lấy lại (0..1+)."""
    leg = abs(c1_start - c1_end)
    if leg == 0:
        raise ValueError("C1 có độ dài bằng 0")
    return (c2_extreme - c1_end) / leg if c1_end < c1_start else (c1_end - c2_extreme) / leg


def classify_depth(depth: float, shallow: float = 0.5, deep: float = 0.764) -> str:
    """SHALLOW (<= 50%), DEEP (50-76.4%), REVERSAL_RISK (> 76.4%)."""
    if depth <= shallow:
        return "SHALLOW"
    if depth <= deep:
        return "DEEP"
    return "REVERSAL_RISK"


def down_too_deep(depth: Optional[float]) -> bool:
    """Người dùng (28/12/2026): C2 hồi từ 80% quãng C1 trở lên thì Down đó không có giá trị (PARAMS dow_max_retrace)."""
    return depth is not None and depth >= float(PARAMS["dow_max_retrace"]) - 1e-9


def deep_reason(depth: float) -> str:
    return (f"C2 hồi {int(depth * 100 + 1e-6)}% quãng C1 (từ {float(PARAMS['dow_max_retrace']) * 100:.0f}% trở lên): "
            "Down này không còn giá trị")


def fib_retracement_price(start: float, end: float, label: float) -> float:
    """Giá tại nhãn `label` khi kéo từ `start` (nhãn 0) tới `end` (nhãn 1) - kiểu vẽ xuôi chiều xu thế."""
    return start + label * (end - start)


def label_to_depth(label: float, drawn_with_trend: bool = True) -> float:
    """Đổi nhãn Fibo sang độ hồi. Kéo xuôi chiều xu thế (nhãn 0 ở đầu C1): depth = 1 - nhãn."""
    return 1.0 - label if drawn_with_trend else label


def fib_extension(p0: float, p1: float, p2: float, levels: Sequence[float] = (0.618, 1.0, 1.618, 2.618)) -> Dict[float, float]:
    """Giá các mức extension kiểu trend-based: giá(L) = P2 + L * (P1 - P0)."""
    ab = p1 - p0
    return {L: p2 + L * ab for L in levels}


def extension_ready(p0: float, p1: float, p2: float, last_close: float) -> bool:
    """Chỉ vẽ extension khi C2 đã kết thúc trong C1 và giá đã đóng cửa vượt P1."""
    if p1 > p0:
        return p0 <= p2 < p1 and last_close > p1
    return p0 >= p2 > p1 and last_close < p1


# Fibo extension vẽ MỘT LẦN cho cả chu kỳ, từ đầu chu kỳ, tại điểm xoay của sóng lớn: xu hướng giảm từ đỉnh cao nhất, tăng từ đáy thấp nhất,
# rồi C1, C2 đầu tiên; phá rồi mới vẽ [DOC tr.16, 21, 22]. Cách tìm đầu chu kỳ bằng đợt EMA là [ADD] (khung lớn: crypto D1, FX H4).
def cycle_anchors(bars: Dict, raw: Dict, direction: str) -> Dict:
    """Điểm neo extension của chu kỳ theo hướng direction ("UP" hoặc "DOWN"), trên khung chu kỳ.

    Chu kỳ bắt đầu sau đợt cùng hướng trước đó (đợt = đoạn bộ lọc EMA của khung này báo UP hoặc DOWN dài từ cycle_min_run_bars nến).
    P0 = đáy thấp nhất (tăng) hoặc đỉnh cao nhất (giảm) kể từ đó; P1 = điểm xoay đã xác nhận đầu tiên sau P0 (cycle_swing_mult × ATR);
    P2 = cực trị của nhịp hồi trước nến đóng cửa đầu tiên vượt P1; có nến đó thì state = CONFIRMED và mới có levels.
    raw: e34, e89, atr của khung (frame_report). Trạng thái: NO_C1, WAIT_BREAK, CONFIRMED, DEEP_C2 (C2 hồi từ 80% C1: không có mức).
    Chỉ số là chỉ số nến trong bars."""
    H, L, C = bars["high"], bars["low"], bars["close"]
    e34, e89, a = raw["e34"], raw["e89"], raw["atr"]
    lb, fa = int(PARAMS["flat_lookback"]), PARAMS["flat_atr"]
    runs: List[List] = []                                   # [hướng, nến đầu, nến cuối]
    for i in range(lb, len(C)):
        if a[i] is None or e34[i] is None or e89[i] is None or e89[i - lb] is None:
            continue
        s = classify_trend(C[i], e34[i], e89[i], e89[i - lb], a[i], float(PARAMS["flat_pct"]), None if fa is None else float(fa))["state"]
        if s not in ("UP", "DOWN"):
            continue
        if runs and runs[-1][0] == s:
            runs[-1][2] = i
            runs[-1][3] += 1
        else:
            runs.append([s, i, i, 1])
    merged: List[List] = []                                 # bỏ đợt nhiễu, gộp đợt cùng hướng liền kề
    for s, i0, i1, cnt in runs:
        if cnt < int(PARAMS["cycle_min_run_bars"]):
            continue
        if merged and merged[-1][0] == s:
            merged[-1][2] = i1
        else:
            merged.append([s, i0, i1])
    other = "DOWN" if direction == "UP" else "UP"
    k = len(merged) - 1
    while k >= 0 and merged[k][0] == direction:             # chu kỳ hiện tại
        k -= 1
    while k >= 0 and merged[k][0] == other:                 # đợt ngược hướng trước nó, nơi đầu chu kỳ nằm
        k -= 1
    start = merged[k][2] + 1 if k >= 0 else 0
    up = direction == "UP"
    seg = range(start, len(C))
    i0 = min(seg, key=lambda i: (L[i], -i)) if up else max(seg, key=lambda i: (H[i], i))
    p0 = L[i0] if up else H[i0]
    out: Dict = {"state": "NO_C1", "direction": direction, "p0": (i0, p0), "p1": None, "p2": None, "break_index": None,
                 "levels": {}, "reached": [], "truncated": start == 0}    # chưa thấy đợt cùng hướng trước đó: mốc đầu chu kỳ chưa chắc
    mult = float(PARAMS["cycle_swing_mult"])
    pivots, _tentative = zigzag(H, L, [None if x is None else mult * x for x in a])
    p1 = next(((i, p) for i, p, kind in pivots if kind == ("H" if up else "L") and i > i0), None)
    if p1 is None:
        return out
    i1, v1 = p1
    brk = next((i for i in range(i1 + 1, len(C)) if (C[i] > v1 if up else C[i] < v1)), None)
    end = brk if brk is not None else len(C)
    out.update(p1=p1, state="WAIT_BREAK")
    if end <= i1 + 1:
        return out
    seg2 = range(i1 + 1, end)
    i2 = min(seg2, key=lambda i: L[i]) if up else max(seg2, key=lambda i: H[i])
    v2 = L[i2] if up else H[i2]
    out.update(p2=(i2, v2), break_index=brk)
    depth = retracement_depth(p0, v1, v2)
    if down_too_deep(depth):                  # Down đầu chu kỳ hỏng (người dùng, 28/12/2026): không kéo extension từ nó
        out.update(state="DEEP_C2", depth=depth)
        return out
    if brk is not None:
        levels = {lv: pr for lv, pr in fib_extension(p0, v1, v2, PARAMS["ext_levels"]).items() if pr > 0}
        far = max(H[brk:]) if up else min(L[brk:])
        out.update(state="CONFIRMED", levels=levels, reached=[lv for lv, pr in levels.items() if (far >= pr if up else far <= pr)])
    return out


# ---------------------------------------------------------------- vốn và kỷ luật

def risk_reward(entry: float, stop: float, target: float, cost: float = 0.0) -> float:
    """RR = (quãng lãi - phí) / (quãng lỗ + phí). cost = phí khứ hồi tính bằng đơn vị giá; 0 = RR thô."""
    risk = abs(entry - stop)
    if risk == 0:
        raise ValueError("dừng lỗ trùng điểm vào")
    return (abs(target - entry) - cost) / (risk + cost)


def pick_targets(levels: Dict[float, float], entry: float, stop: float, min_rr: float = 1.0, cost: float = 0.0) -> Dict:
    """Lọc mục tiêu extension theo RR SAU PHÍ (cost, đơn vị giá): mức nào RR < min_rr (hoặc đã nằm sau điểm vào) thì BỎ, không dùng làm
    TP. Mỗi dòng có rr (sau phí) và rr_gross (trước phí).

    TP1 = mức gần nhất còn phía trước điểm vào và đạt RR trong {100, 161.8, 261.8}; TP2 = 261.8 nếu đạt RR và khác TP1
    [ADD, theo skill chart-fib-extension]. all_passed: mọi mức đã nằm sau điểm vào (giá đã đi hết các mức của chu kỳ).
    Không có TP1 thì verdict = KE_CHUA_DAT_CHUAN: đổi điểm vào, dừng lỗ chặt hơn, hoặc bỏ kèo [DOC tr.36]."""
    long_side = entry > stop
    rows = []
    for lv in sorted(levels):
        price = levels[lv]
        beyond = price > entry if long_side else price < entry
        rr = risk_reward(entry, stop, price, cost) if beyond else None
        rows.append({"level": lv, "price": price, "beyond_entry": bool(beyond), "rr": rr,
                     "rr_gross": risk_reward(entry, stop, price) if beyond else None, "usable": bool(beyond and rr >= min_rr)})
    by = {r["level"]: r for r in rows}
    tp1 = next((by[lv] for lv in (1.0, 1.618, 2.618) if lv in by and by[lv]["usable"]), None)
    tp2 = by[2.618] if 2.618 in by and by[2.618]["usable"] and tp1 is not by[2.618] else None
    best = max((r["rr"] for r in rows if r["rr"] is not None), default=None)
    return {"rows": rows, "tp1": tp1, "tp2": tp2, "best_rr": best, "min_rr": min_rr,
            "verdict": "OK" if tp1 else "KE_CHUA_DAT_CHUAN", "all_passed": bool(rows) and not any(r["beyond_entry"] for r in rows)}


RISK_WARN_PCT = 0.02      # ADD: mức lỗ một lệnh vượt chừng này vốn thì nhắc (không chặn). Ví dụ của tài liệu là 0.5% [DOC tr.57-59]


def check_money(equity: Optional[float], risk: Optional[float]) -> Optional[str]:
    """Kiểm vốn và mức lỗ người dùng đưa. Số không dương, hoặc mức lỗ không nhỏ hơn vốn, là nhập sai: ValueError. Mức lỗ lớn bất thường so với
    vốn thì trả một câu nhắc (không chặn, người dùng quyết). None nếu không có gì phải nói."""
    for name, v in (("vốn", equity), ("mức lỗ", risk)):
        if v is not None and not float(v) > 0:
            raise ValueError(f"{name} phải là số dương (đang là {float(v):g})")
    if equity is None or risk is None:
        return None
    if float(risk) >= float(equity):
        raise ValueError(f"mức lỗ {float(risk):g} không nhỏ hơn vốn {float(equity):g}: kiểm tra lại, có thể hai số bị nhập ngược")
    share = float(risk) / float(equity)
    if share > RISK_WARN_PCT:
        return (f"Mức lỗ {float(risk):g} là {share:.1%} vốn cho một lệnh, cao so với ví dụ 0.5% của tài liệu [DOC tr.57-59]: thua 3 lệnh liên tiếp "
                f"là mất khoảng {min(1.0, 3 * share):.0%} vốn.")
    return None


def position_size(equity: float, risk_amount: float, entry: float, stop: float,
                  max_pct_equity: Optional[float] = 0.10, cost: float = 0.0) -> Dict:
    """Khối lượng (giá trị lệnh) = mức lỗ / (khoảng cách dừng lỗ % + phí khứ hồi %), có trần % vốn (mặc định 10%).

    cost = phí khứ hồi tính bằng đơn vị giá; nhờ vậy mức mất khi dính dừng lỗ, gồm cả phí, đúng bằng mức lỗ đã định."""
    stop_pct = abs(entry - stop) / entry
    if stop_pct == 0:
        raise ValueError("dừng lỗ trùng điểm vào")
    cost_pct = cost / entry
    uncapped = risk_amount / (stop_pct + cost_pct)
    notional = min(uncapped, equity * max_pct_equity) if max_pct_equity else uncapped
    return {"stop_pct": stop_pct, "cost_pct": cost_pct, "notional_uncapped": uncapped, "notional": notional,
            "capped": notional < uncapped, "loss_if_stopped": notional * (stop_pct + cost_pct)}


def expectancy(p_win: float, rr: float) -> float:
    """Kỳ vọng mỗi lệnh theo đơn vị R (R = mức lỗ của một lệnh)."""
    return p_win * rr - (1.0 - p_win)


def breakeven_winrate(rr: float) -> float:
    return 1.0 / (1.0 + rr)


def ten_trade_table(win: float = 100.0, loss: float = 50.0, n: int = 10) -> List[Tuple[int, int, float]]:
    """Bảng kết quả theo số lệnh thắng (tài liệu tr.58): [(thắng, thua, lãi ròng)]."""
    return [(w, n - w, w * win - (n - w) * loss) for w in range(n, -1, -1)]


# ---------------------------------------------------------------- setup

def setup_a_state(highs: Sequence[float], lows: Sequence[float], closes: Sequence[float],
                  e34: Sequence[Optional[float]], e89: Sequence[Optional[float]], side: str,
                  pivots: Optional[Sequence[Pivot]] = None) -> Dict:
    """Máy trạng thái setup A (vùng giá trị EMA) trên khung vào lệnh. side = "LONG" hoặc "SHORT".

    "Cùng phía xu thế" = đóng cửa trên cả hai EMA (mua) hoặc dưới cả hai (bán).
    TRIGGER: nến cuối vừa đóng cùng phía xu thế sau khi nến liền trước chưa ở phía đó.
    PULLED_BACK: nến cuối đang ở sai phía (đang hồi). WAIT_PULLBACK: đã ở cùng phía một thời gian, chưa có hồi.
    INVALID [ADD]: từ khi nhịp hồi bắt đầu đã có nến đóng cửa vượt đáy swing (mua) hoặc đỉnh swing (bán) gần nhất TRƯỚC nhịp hồi,
    tức cấu trúc Dow của khung vào đã gãy. pivots = điểm xoay đã xác nhận của khung vào; None thì không xét điều kiện này."""
    n = len(closes)

    def on_side(i: int) -> Optional[bool]:
        if e34[i] is None or e89[i] is None:
            return None
        if side == "LONG":
            return closes[i] > e34[i] and closes[i] > e89[i]
        return closes[i] < e34[i] and closes[i] < e89[i]

    def off_start(end: int) -> int:
        """Chỉ số nến đầu của đợt đóng cửa sai phía kết thúc ở nến end."""
        s = end
        while s - 1 >= 0 and on_side(s - 1) is False:
            s -= 1
        return s

    def pullback(start: int) -> Tuple[Optional[float], bool]:
        """(mốc hủy = đáy hoặc đỉnh swing gần nhất trước nhịp hồi, đã đóng cửa vượt mốc đó chưa)."""
        kind = "L" if side == "LONG" else "H"
        prior = [p for i, p, k in (pivots or []) if k == kind and i < start]
        if not prior:
            return None, False
        level = prior[-1]
        return level, any((c < level) if side == "LONG" else (c > level) for c in closes[start:])

    def invalid(level: float, start: int) -> Dict:
        what = "dưới đáy swing" if side == "LONG" else "trên đỉnh swing"
        return {"state": "INVALID", "side": side, "invalid_level": level, "pullback_bars": n - start,
                "reason": f"đóng cửa {what} gần nhất trước nhịp hồi: cấu trúc của khung vào đã gãy"}

    last = on_side(n - 1)
    if last is None:
        return {"state": "NO_DATA"}
    if last:
        run = 0
        for i in range(n - 1, -1, -1):
            if on_side(i):
                run += 1
            else:
                break
        if run == 1 and n >= 2 and on_side(n - 2) is False:
            start = off_start(n - 2)
            level, gone = pullback(start)
            if gone:
                return invalid(level, start)
            return {"state": "TRIGGER", "side": side, "bars_on_trend_side": run, "invalid_level": level}
        return {"state": "WAIT_PULLBACK", "side": side, "bars_on_trend_side": run}
    start = off_start(n - 1)
    level, gone = pullback(start)
    if gone:
        return invalid(level, start)
    seg = slice(start, n)
    extreme = min(lows[seg]) if side == "LONG" else max(highs[seg])
    return {"state": "PULLED_BACK", "side": side, "pullback_bars": n - start,
            "pullback_extreme": extreme, "invalid_level": level}


def setup_b_state(legs: Dict, highs: Sequence[float], lows: Sequence[float], closes: Sequence[float],
                  atr_v: float) -> Dict:
    """Máy trạng thái setup B (phá cản rồi test lại) từ kết quả leg_structure."""
    if legs.get("state") != "OK":
        return {"state": legs.get("state", "NO_C1")}
    depth = legs.get("depth_max")
    if legs["c2_exceeds_c1"] or down_too_deep(depth):          # Down hỏng, kể cả khi sau đó giá phá qua điểm cuối C1
        return {"state": "INVALID", "reason": deep_reason(depth), "deep": depth}
    if not legs["broken_by_close"]:
        return {"state": "WAIT_BREAK"}
    down = legs["direction"] == "DOWN"
    p1, p2 = legs["c1"]["end"][1], legs["c2"]["extreme"][1]
    b, n = legs["break_index"], len(closes)
    tol = PARAMS["retest_tol_atr"] * atr_v
    zone_lo, zone_hi = p1 - tol, p1 + tol
    # Phá hụt [ADD]: sau khi phá, một nến đóng cửa lùi QUÁ vùng test lại (mua: dưới P1 - dung sai; bán: trên P1 + dung sai)
    # thì kèo hủy. Đóng cửa còn trong vùng vẫn là test lại bình thường. Đóng cửa vượt P1 lần nữa là một lần phá mới.
    broke_at, failed = b, False
    for i in range(b + 1, n):
        c = closes[i]
        if (down and c > p2) or ((not down) and c < p2):
            return {"bars_since_break": n - 1 - broke_at, "zone": (zone_lo, zone_hi),
                    "state": "INVALID", "reason": "đóng cửa vượt P2 ngược xu thế"}
        if not failed:
            failed = c > zone_hi if down else c < zone_lo
        elif (c < p1) if down else (c > p1):
            broke_at, failed = i, False
    base = {"bars_since_break": n - 1 - broke_at, "zone": (zone_lo, zone_hi)}
    if failed:
        return dict(base, state="INVALID", reason="phá hụt: đóng cửa lùi quá vùng test lại")
    touched = any(lows[i] <= zone_hi and highs[i] >= zone_lo for i in range(broke_at + 1, n))
    i = n - 1
    overlaps = i > broke_at and lows[i] <= zone_hi and highs[i] >= zone_lo
    holds = (closes[i] < p1) if down else (closes[i] > p1)
    if overlaps and holds:
        return dict(base, state="TRIGGER", touched_zone=True)
    if overlaps:
        return dict(base, state="RETEST_IN_ZONE", touched_zone=True)
    return dict(base, state="BROKEN", touched_zone=touched)


# Fibo extension CHỈ dùng khi giá đã phá Dow theo hướng C1 (C1 tái diễn): một nến đã đóng vượt P1 và chưa bị vô hiệu
# [DOC tr.10, 15; "phá rồi mới vẽ" tr.21]. Chưa phá thì không tính, không in, không vẽ mức hay RR nào từ extension.
EXT_STATES = ("BROKEN", "RETEST_IN_ZONE", "TRIGGER")


def setup_b_plan(legs: Dict, atr_v: float, major_levels: Sequence[Tuple[int, float, str]],
                 ext_levels: Optional[Dict[float, float]] = None, wait: Optional[str] = None, cost: float = 0.0) -> Dict:
    """Neo gần (điểm vào, dừng lỗ), vùng test lại, hai phương án dừng lỗ, mục tiêu extension của chu kỳ và bảng RR tham chiếu cho setup B.

    ext_levels: mức extension của chu kỳ (cycle_anchors), chỉ truyền khi setup đã phá P1 gần VÀ chu kỳ đã tái diễn C1. None thì levels,
    plans, levels_in_path để rỗng và wait nói đang chờ gì: LOCAL (chưa phá P1 gần), CYCLE (chu kỳ chưa phá C1 đầu chu kỳ), INVALID.
    Điểm vào tham chiếu = P1 (mức vừa phá, vào khi test lại). Dừng lỗ rộng = vượt P2 một đệm; chặt = vượt mép ngoài
    vùng test lại một đệm. major_levels = điểm xoay thang chính, dùng để chỉ ra cản nằm giữa điểm vào và mục tiêu."""
    if legs.get("state") != "OK" or legs["c2_exceeds_c1"]:
        return {}
    down = legs["direction"] == "DOWN"
    sign = -1.0 if down else 1.0
    p0, p1, p2 = legs["c1"]["start"][1], legs["c1"]["end"][1], legs["c2"]["extreme"][1]
    tol, buf = PARAMS["retest_tol_atr"] * atr_v, PARAMS["stop_buffer_atr"] * atr_v
    # bỏ mức có giá <= 0: C1 rất lớn so với giá thì extension rơi xuống vùng giá âm, vô nghĩa
    levels = dict(ext_levels or {})
    stops = {"wide": p2 - sign * buf, "tight": p1 - sign * (tol + buf)}
    stops_atr = {name: abs(st - p1) / atr_v for name, st in stops.items()}
    tp_levels = {lv: levels[lv] for lv in PARAMS["tp_levels"] if lv in levels}
    plans = {name: pick_targets(tp_levels, p1, st, PARAMS["min_rr"], cost) for name, st in stops.items()} if levels else {}
    kind = "L" if down else "H"
    in_path = {}
    for lv, price in tp_levels.items():
        lo_, hi_ = sorted((price, p1))
        obs = [(i, pr) for i, pr, k in major_levels if k == kind and lo_ < pr < hi_]
        obs.sort(key=lambda t: abs(t[1] - p1))
        in_path[lv] = obs[:2]
    # cản gần nhất phía trước điểm vào (điểm xoay thang chính), dùng khi chưa kéo extension
    obstacles = sorted((pr for _i, pr, k in major_levels if k == kind and ((pr < p1) if down else (pr > p1))), key=lambda pr: abs(pr - p1))[:2]
    return {"extension_ready": bool(levels), "extension_basis": "cycle" if levels else None, "wait": None if levels else wait,
            "obstacles": obstacles, "anchors": {"P0": p0, "P1": p1, "P2": p2}, "levels": levels, "retest_zone": (p1 - tol, p1 + tol),
            "invalid_if_close_beyond": p2, "entry_ref": p1, "stops": stops, "stops_atr": stops_atr,
            "plans": plans, "levels_in_path": in_path, "atr": atr_v, "cost": cost}


# ---------------------------------------------------------------- nạp dữ liệu

_TIME_KEYS = ("time", "timestamp", "open_time", "opentime", "date", "datetime")
_TRUE = {"1", "true", "t", "yes", "y"}


def _parse_time(value) -> Optional[datetime]:
    s = str(value).strip()
    if not s:
        return None
    try:
        x: Optional[float] = float(s)
    except ValueError:
        x = None
    if x is not None:
        if x > 1e14:
            x /= 1e6
        elif x > 1e11:
            x /= 1e3
        try:
            return datetime.fromtimestamp(x, timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00").replace(" UTC", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def decimals_of(text) -> int:
    """Số chữ số thập phân có nghĩa của một giá ghi trong CSV, để hình ghi giá đúng số lẻ của nguồn."""
    s = str(text).strip().lower()
    if "e" in s:
        return 8
    return len(s.split(".")[1].rstrip("0")) if "." in s else 0


def _is_true(value) -> bool:
    """Ô cột closed: 1, true, yes...; bảng tính hay ghi 1.0 thay cho 1 nên cũng nhận."""
    s = str(value).strip().lower()
    if s in _TRUE:
        return True
    try:
        return float(s) == 1.0
    except ValueError:
        return False


def load_ohlcv(path: str, drop_last: bool = False) -> Dict:
    """Đọc CSV nến. Trả về dict các danh sách song song; cột closed (nếu có) cho biết nến đã đóng chưa.

    Dòng thiếu giá hoặc giá là nan/inf bị bỏ (skipped_rows). Nhiều dòng cùng giờ mở (hai lần xuất dữ liệu ghép lại) thì giữ một dòng: ưu tiên
    dòng đã đóng, rồi tới dòng ghi sau (duplicate_rows). render_chart.py dùng lại hàm này nên chỉ số nến trên hình khớp kết quả analyze."""
    with open(path, newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        raise ValueError(f"{path}: tệp rỗng")
    keymap = {(k or "").strip().lower(): k for k in rows[0].keys()}
    for need in ("open", "high", "low", "close"):
        if need not in keymap:
            raise ValueError(f"{path}: thiếu cột {need} (có: {', '.join(k for k in keymap if k)})")
    tkey = next((keymap[k] for k in _TIME_KEYS if k in keymap), None)
    ckey, vkey = keymap.get("closed"), keymap.get("volume")
    skey = keymap.get("source")                                  # nguồn giá (fetch_gold.py ghi), tùy chọn
    source = next((str(r[skey]).strip() for r in rows if skey and str(r.get(skey) or "").strip()), None)
    recs, skipped, decimals = [], 0, 0
    for r in rows:
        try:
            o, h, l, c = (float(r[keymap[k]]) for k in ("open", "high", "low", "close"))
            v = float(r[vkey]) if vkey and r.get(vkey) not in (None, "") else 0.0
        except (TypeError, ValueError):
            skipped += 1
            continue
        if not all(math.isfinite(x) for x in (o, h, l, c)):      # một ô nan sẽ lan ra EMA của mọi nến phía sau
            skipped += 1
            continue
        t = _parse_time(r[tkey]) if tkey else None
        recs.append((t, o, h, l, c, v if math.isfinite(v) else 0.0, _is_true(r[ckey]) if ckey else True))
        decimals = max(decimals, decimals_of(r[keymap["close"]]))
    if not recs:
        raise ValueError(f"{path}: không có dòng hợp lệ")
    time_ok = bool(tkey) and all(r[0] is not None for r in recs)
    duplicates = 0
    if time_ok:
        recs.sort(key=lambda r: r[0])                            # sắp xếp ổn định: cùng giờ thì giữ thứ tự trong tệp
        kept: List[Tuple] = []
        for rec in recs:
            if kept and kept[-1][0] == rec[0]:
                duplicates += 1
                if rec[6] or not kept[-1][6]:
                    kept[-1] = rec
            else:
                kept.append(rec)
        recs = kept
    bad = sum(1 for _t, o, h, l, c, _v, _c in recs if h < max(o, c) - 1e-12 or l > min(o, c) + 1e-12 or h < l)
    out = {"time": [r[0] for r in recs], "open": [r[1] for r in recs], "high": [r[2] for r in recs],
           "low": [r[3] for r in recs], "close": [r[4] for r in recs], "volume": [r[5] for r in recs],
           "closed": [r[6] for r in recs], "has_time": bool(tkey and recs[0][0] is not None),
           "has_closed_col": ckey is not None, "path": path, "skipped_rows": skipped, "bad_ohlc_rows": bad, "source": source,
           "time_ok": time_ok, "duplicate_rows": duplicates, "decimals": decimals}
    if drop_last:
        out["closed"][-1] = False
    return out


def closed_only(bars: Dict) -> Dict:
    """Bỏ mọi nến chưa đóng. Mọi phép đọc cấu trúc phải chạy trên kết quả này."""
    keep = [i for i, c in enumerate(bars["closed"]) if c]
    out = dict(bars)
    for k in ("time", "open", "high", "low", "close", "volume", "closed"):
        out[k] = [bars[k][i] for i in keep]
    out["dropped_open_bars"] = len(bars["close"]) - len(keep)
    return out


def bar_seconds(bars: Dict) -> Optional[int]:
    t = [x for x in bars["time"] if x is not None]
    diffs = sorted((t[i + 1] - t[i]).total_seconds() for i in range(len(t) - 1) if t[i + 1] > t[i])
    return int(diffs[len(diffs) // 2]) if diffs else None


_FRAME_NAMES = {60: "M1", 300: "M5", 900: "M15", 1800: "M30", 3600: "H1", 7200: "H2", 14400: "H4", 21600: "H6",
                43200: "H12", 86400: "D1", 604800: "W1"}


def frame_label(sec: Optional[int]) -> str:
    return _FRAME_NAMES.get(sec or 0, f"{sec}s" if sec else "?")


def same_frame(a: Dict, b: Dict) -> bool:
    """Hai khung nến có cùng dữ liệu (cùng tệp, hoặc hai lần nạp một tệp): dùng để nhận ra vào lệnh ngay trên khung chính."""
    if a is b:
        return True
    ca, cb = a["close"], b["close"]
    return bool(ca) and len(ca) == len(cb) and ca[0] == cb[0] and ca[-1] == cb[-1] and a["time"][-1] == b["time"][-1]


def frame_lags(frames: Sequence[Tuple[str, str, Optional[Dict], Optional[int]]], tz_hours: float = 0.0) -> List[Dict]:
    """Khung nào dừng sớm hơn các khung khác từ một nến đã đóng trở lên (tải khác lúc, hoặc CSV xuất khác ngày).

    frames: [(vai trò, nhãn khung, bars, độ dài nến tính bằng giây)]. missing đếm theo THỜI GIAN CÓ NẾN của khung khác sau lúc khung này dừng, nên
    cuối tuần và giờ nghỉ không bị tính là thiếu; dữ liệu tải cùng lúc luôn cho 0 vì nến kế tiếp của khung lớn chưa đóng. text là một câu để ghi
    vào cờ hay bảng quét."""
    have = [(role, label, b["time"], sec, b["time"][-1] + timedelta(seconds=sec)) for role, label, b, sec in frames
            if b is not None and sec and b.get("time_ok", b.get("has_time"))]
    if len(have) < 2:
        return []
    top = max(have, key=lambda f: f[4])
    out = []
    for role, label, _times, sec, end in have:
        missing = max((len(ts) - bisect.bisect_left(ts, end)) * s for _r, _l, ts, s, _e in have) // sec
        if missing >= 1:
            until, newest = _fmt_time(end, tz_hours), _fmt_time(top[4], tz_hours)
            out.append({"role": role, "label": label, "until": until, "missing": missing, "newest_label": top[1], "newest_until": newest,
                        "text": f"khung {_ROLE_VI[role]} {label} dừng ở {until}, thiếu ít nhất {missing} nến so với khung {top[1]} (đến {newest})"})
    return out


def _frame_set_flags(profile: str, prep: Dict, erep: Optional[Dict], crep: Optional[Dict], entry_on_primary: bool) -> List[str]:
    """Cờ khi các khung truyền vào không khớp bộ khung của hồ sơ (FRAME_SETS), hoặc thiếu khung bối cảnh. Kết quả vẫn tính được:
    các tham số theo ATR dùng chung cho mọi khung, nhưng mức tin cậy chỉ được kiểm trên bộ khung của hồ sơ."""
    fs = FRAME_SETS[profile]
    known = set(_FRAME_NAMES.values())
    desc = (f"bộ khung của hồ sơ {profile}: bối cảnh {fs['context']} · chính {fs['primary']} · "
            f"vào lệnh {fs['entry']} (hoặc ngay trên {fs['primary']})")
    out: List[str] = []
    if prep["label"] in known and prep["label"] != fs["primary"]:
        out.append(f"Khung chính là {prep['label']}, khác {desc}. Mọi ngưỡng [ADD] chỉ được kiểm trên bộ khung đó: đọc kết quả thận trọng hơn.")
    if crep is None:
        out.append(f"Thiếu khung bối cảnh ({fs['context']}): xu hướng chính mới chỉ được xác nhận bằng một khung ({prep['label']}). "
                   f"Hồ sơ {profile} đọc xu hướng chính từ hai khung: {fs['context']} và {fs['primary']}.")
    else:
        if crep["label"] in known and crep["label"] != fs["context"]:
            out.append(f"Khung bối cảnh là {crep['label']}, khác {desc}.")
        if prep.get("bar_seconds") and crep.get("bar_seconds") and crep["bar_seconds"] <= prep["bar_seconds"]:
            out.append(f"Khung bối cảnh {crep['label']} không lớn hơn khung chính {prep['label']}: hai khung phải khác nhau và bối cảnh lớn hơn.")
    if erep is not None and not entry_on_primary:
        if erep["label"] in known and erep["label"] != fs["entry"]:
            out.append(f"Khung vào lệnh là {erep['label']}, khác {desc}.")
        if prep.get("bar_seconds") and erep.get("bar_seconds") and erep["bar_seconds"] > prep["bar_seconds"]:
            out.append(f"Khung vào lệnh {erep['label']} lớn hơn khung chính {prep['label']}: khung vào lệnh phải nhỏ hơn hoặc trùng khung chính.")
    if entry_on_primary:
        out.append(f"Vào lệnh ngay trên khung chính {prep['label']}: setup A đọc trên khung này, dừng lỗ xa hơn và khối lượng nhỏ hơn so với "
                   f"vào ở {fs['entry']}. BIAS chỉ có hướng khi một nến {prep['label']} đã đóng lại phía thuận xu thế; trong lúc giá còn hồi giữa "
                   f"hai EMA, kết luận là đứng ngoài.")
    return out


_STATE_VI = {"UP": "tăng", "DOWN": "giảm", "UNCLEAR": "chưa rõ"}
_SCALE_VI = {"primary": "chính", "detail": "chi tiết"}
_ROLE_VI = {"primary": "chính", "entry": "vào lệnh", "context": "bối cảnh"}


def _trend_frames_text(t: Dict) -> str:
    """Một dòng nói xu hướng chính từ hai khung đồng thuận, ngược nhau hay mới có một khung xác nhận (từ bias.trend_frames)."""
    c, p, cs, ps, ag = t.get("context"), t["primary"], t.get("context_state"), t["primary_state"], t["agreement"]
    two = f"{c} {cs} + {p} {ps}" if c else f"{p} {ps}"
    return {"AGREE": f"ĐỒNG THUẬN ({two}): hai khung cùng hướng",
            "CONFLICT": f"NGƯỢC NHAU ({two})" + (": đứng ngoài" if t.get("gate") else ": chỉ cảnh báo (--context-warn-only)"),
            "UNCLEAR": f"MỚI MỘT KHUNG XÁC NHẬN ({two}): khung bối cảnh chưa rõ hướng",
            "NO_CONTEXT": f"THIẾU KHUNG BỐI CẢNH ({two}): chỉ một khung",
            "PRIMARY_UNCLEAR": f"CHƯA RÕ ({two})"}.get(ag, str(ag))


def _fmt_time(dt: Optional[datetime], tz_hours: float) -> Optional[str]:
    if dt is None:
        return None
    return (dt + timedelta(hours=tz_hours)).strftime("%Y-%m-%d %H:%M")


# ---------------------------------------------------------------- phân tích trọn quy trình

def _pt(bars: Dict, tz: float, i: int, price: Optional[float] = None, kind: Optional[str] = None) -> Dict:
    d = {"i": i, "t": _fmt_time(bars["time"][i], tz) if bars["has_time"] else None,
         "price": bars["close"][i] if price is None else price}
    if kind:
        d["kind"] = kind
    return d


def _legs_json(legs: Dict, bars: Dict, tz: float) -> Dict:
    if legs.get("state") != "OK":
        return {"state": legs.get("state")}
    (si, sp), (ei, ep), (xi, xp) = legs["c1"]["start"], legs["c1"]["end"], legs["c2"]["extreme"]
    bi = legs["break_index"]
    return {"state": "OK", "direction": legs["direction"],
            "c1": {"start": _pt(bars, tz, si, sp), "end": _pt(bars, tz, ei, ep), "move_pct": (ep - sp) / sp},
            "c2": {"extreme": _pt(bars, tz, xi, xp), "peak_confirmed": legs["c2"]["peak_confirmed"]},
            "depth_max": legs["depth_max"], "class": legs["class"], "depth_now": legs["depth_now"],
            "beyond_c1_end_now": legs["beyond_c1_end_now"], "broken_by_close": legs["broken_by_close"],
            "break": _pt(bars, tz, bi) if bi is not None else None, "c2_exceeds_c1": legs["c2_exceeds_c1"],
            "c1_end_provisional": legs["c1_end_provisional"]}


def _scale_report(bars: Dict, a: List[Optional[float]], mult: float, ema_dir: Optional[str], tz: float,
                  target: Tuple[float, float]) -> Tuple[Dict, Dict]:
    H, L, C = bars["high"], bars["low"], bars["close"]
    thr = [None if x is None else mult * x for x in a]
    piv, tent = zigzag(H, L, thr)
    seq = dow_sequence(piv, tent)
    seq_dir = {"UPTREND": "UP", "DOWNTREND": "DOWN"}.get(seq["label"])
    direction = ema_dir or seq_dir
    legs = leg_structure(piv, tent, H, L, C, direction, a[-1], float(PARAMS["tentative_end_min_bounce_atr"]))
    per100 = len(piv) / max(1, len(C) - 14) * 100.0
    rep = {"mult": mult, "pivots": len(piv), "swings_per_100": per100,
           "swings_in_target": target[0] <= per100 <= target[1],
           "sequence": {"label": seq["label"], "label_confirmed": seq["label_confirmed"],
                        "provisional": seq["provisional"],
                        "highs": [_pt(bars, tz, i, p, "H") for i, p, _ in seq["highs"]],
                        "lows": [_pt(bars, tz, i, p, "L") for i, p, _ in seq["lows"]]},
           "direction": direction, "direction_source": "EMA" if ema_dir else ("DOW" if seq_dir else None),
           "legs": _legs_json(legs, bars, tz),
           "pivots_tail": [_pt(bars, tz, i, p, k) for i, p, k in piv[-6:]],
           "tentative": _pt(bars, tz, tent[0], tent[1], tent[2]) if tent else None}
    raw = {"pivots": piv, "tentative": tent, "legs": legs}
    return rep, raw


def frame_report(bars: Dict, tz: float, with_scales: bool = True) -> Tuple[Dict, Dict]:
    """Phân tích một khung: EMA, ATR, trạng thái, khoảng cách tới EMA, MACD, hai thang cấu trúc."""
    H, L, C = bars["high"], bars["low"], bars["close"]
    n = len(C)
    sec = bar_seconds(bars)
    e34, e89, a = ema(C, 34), ema(C, 89), atr(H, L, C, int(PARAMS["atr_length"]))
    line, sig, hist = macd(C)
    fa = PARAMS["flat_atr"]
    ts = trend_state(C, flat_lookback=int(PARAMS["flat_lookback"]), flat_pct=float(PARAMS["flat_pct"]),
                     atr_value=a[-1], flat_atr=None if fa is None else float(fa))
    last_close_t = None
    if bars["has_time"] and sec:
        last_close_t = _fmt_time(bars["time"][-1] + timedelta(seconds=sec), tz)
    rep = {"label": frame_label(sec), "bar_seconds": sec, "bars": n, "last_close_time": last_close_t, "last_close": C[-1],
           "ema34": e34[-1], "ema89": e89[-1], "atr14": a[-1],
           "atr_pct": (a[-1] / C[-1] * 100.0) if a[-1] else None, "trend": ts,
           "relation": relation(C[-1], e34[-1], e89[-1]),
           "distance": distance_to_emas(C[-1], e34[-1], e89[-1], a[-1]),
           "macd": {"line": line[-1], "signal": sig[-1], "hist": hist[-1]},
           "dropped_open_bars": bars.get("dropped_open_bars", 0)}
    rep["side_flips"] = side_flips(C, e34, e89)
    raw = {"e34": e34, "e89": e89, "atr": a, "hist": hist, "line": line, "scales": {}}
    if with_scales and a[-1] is not None:
        ema_dir = ts["state"] if ts["state"] in ("UP", "DOWN") else None
        rep["scales"] = {}
        for name, key, tgt in (("primary", "swing_primary_mult", PARAMS["primary_swings_per_100"]),
                               ("detail", "swing_detail_mult", PARAMS["detail_swings_per_100"])):
            r, rw = _scale_report(bars, a, float(PARAMS[key]), ema_dir, tz, tgt)
            rep["scales"][name] = r
            raw["scales"][name] = rw
        classes = {k: v["legs"].get("class") for k, v in rep["scales"].items() if v["legs"].get("state") == "OK"}
        rep["depth_robustness"] = scale_robustness(classes)
        rep["depth_classes"] = classes
        rep["alignment"] = _alignment(ts["state"], rep["scales"]["primary"]["sequence"]["label"])
        # phân kỳ trên thang chi tiết, đo bằng histogram [rules-spec: divergence.measure]
        det = raw["scales"]["detail"]
        recent = {p[0] for p in det["pivots"][-int(PARAMS["recent_pivots_for_divergence"]):]}
        divs = [d for d in find_divergences(det["pivots"], hist, 2) if d["to"] in recent]
        rep["divergences"] = [{"type": d["type"], "from": _pt(bars, tz, d["from"], d["price_from"]),
                               "to": _pt(bars, tz, d["to"], d["price_to"]),
                               "status": divergence_status(d, H, L)} for d in divs]
    return rep, raw


def _alignment(ema_state: str, dow_label: str) -> str:
    if (ema_state, dow_label) in (("UP", "UPTREND"), ("DOWN", "DOWNTREND")):
        return "AGREE"
    if (ema_state, dow_label) in (("UP", "DOWNTREND"), ("DOWN", "UPTREND")):
        return "CONFLICT"
    return "PARTIAL"


def analyze(primary: Dict, entry_frame: Optional[Dict] = None, context: Optional[Dict] = None,
            symbol: str = "?", market: str = "spot", tz_hours: float = 0.0,
            plan: Optional[Dict] = None, asset_class: Optional[str] = "auto",
            overrides: Optional[Dict[str, object]] = None) -> Dict:
    """Chạy trọn quy trình trên các khung đã nạp (mọi tham số bars phải là kết quả của closed_only).

    asset_class: "auto" (đoán theo tên mã, xem detect_asset_class), "crypto", "fx" hoặc "gold"; chọn hồ sơ tham số trong PROFILES.
    overrides: ghi đè tham số trong PARAMS chỉ cho lần phân tích này (ví dụ {"flat_atr": 1.2}); được ghi lại trong kết quả.
    plan: {"entry", "stop", "equity", "risk"}; XAUUSD có "risk" thì kết quả có thêm lot (gold_min_lot, plan_check.lots). Vốn, mức lỗ vô lý thì
    ValueError (check_money)."""
    money_note = check_money(plan.get("equity"), plan.get("risk")) if plan else None
    profile, why = resolve_profile(asset_class, symbol)
    kind = asset_kind(symbol)
    if kind == "other" and asset_class in PROFILES:       # người dùng nói rõ loại tài sản thì tin, không cảnh báo
        kind = asset_class
    changes = dict(PROFILES[profile])
    changes.update(COST_DEFAULTS[kind])                   # phí theo loại tài sản (XAUUSD giữ phí vàng dù ép hồ sơ khác)
    changes.update(overrides or {})
    with _ParamScope(changes):
        res = _analyze_core(primary, entry_frame, context, symbol, market, tz_hours, plan, profile, kind == "gold")
        res["costs"] = {"fee_pct_side": PARAMS["fee_pct_side"], "spread_pips": PARAMS["spread_pips"], "pip": pip_size(symbol),
                        "kind": kind, "assumed": not any(k in (overrides or {}) for k in ("fee_pct_side", "spread_pips"))}
        if kind == "gold":
            res["costs"]["usd_per_oz"] = trade_cost(primary["close"][-1], float(PARAMS["fee_pct_side"]), float(PARAMS["spread_pips"]),
                                                    pip_size(symbol))
        res["costs"]["text"] = cost_text(res["costs"])              # câu dùng chung cho báo cáo và hình
    if money_note:
        (res["plan_check"]["warnings"] if res.get("plan_check") else res["flags"]).insert(0, money_note)
    res["asset_class"] = {"profile": profile, "reason": why, "overrides": dict(overrides or {})}
    source = primary.get("source")
    if source:
        res["data_source"] = {"id": source, "label": DATA_SOURCES.get(source, source)}
    if kind == "gold":
        res["flags"].insert(0, _gold_source_flag(source))
        if plan and plan.get("risk") is not None:
            res["gold_min_lot"] = _gold_min_lot(float(plan["risk"]), res["costs"]["usd_per_oz"], res["frames"]["primary"]["atr14"])
    if kind == "other":
        who = "Chưa truyền tên mã (--symbol) nên" if symbol in ("", "?") else f"Mã {symbol}"
        res["flags"].insert(0, f"{who} không nhận ra là crypto, cặp tiền hay vàng XAUUSD. Bạc, dầu, chỉ số, cổ phiếu và hợp đồng vàng "
                               f"kiểu XAUUSDT CHƯA được hiệu chỉnh: đang đọc bằng ngưỡng của crypto, kết quả chỉ để tham khảo, và không tự "
                               f"đoán phí (truyền --fee). Nếu đây thật ra là crypto hoặc cặp tiền, chạy lại với --asset-class crypto hoặc fx.")
    return res


def _gold_source_flag(source: Optional[str]) -> str:
    if source == "binance-index-XAUUSDT":
        return ("Giá XAUUSD ở đây là GIÁ CHỈ SỐ XAUUSDT của Binance (bỏ giờ vàng giao ngay nghỉ), KHÔNG phải giá của sàn/broker bạn và "
                "không giao dịch được: có thể lệch vài USD. Đối chiếu giá cuối với biểu đồ của bạn rồi dịch các mức theo phần lệch.")
    if source:
        return f"Giá XAUUSD lấy từ nguồn '{source}': giá vàng giữa các sàn lệch nhau vài USD, đối chiếu với biểu đồ của bạn."
    return ("CSV XAUUSD không ghi nguồn (cột source): nói rõ nguồn giá. Giá vàng giữa các sàn lệch nhau vài USD, đối chiếu với biểu đồ "
            "của bạn trước khi đặt mức.")


def _gold_min_lot(risk: float, cost: float, atr_primary: Optional[float]) -> Dict:
    """Dừng lỗ xa nhất (USD) để lot tối thiểu 0.01 (1 oz) vẫn nằm trong mức lỗ, kèm quy ra ATR khung chính."""
    max_stop = risk / (GOLD_LOT_STEP * GOLD_OZ_PER_LOT) - cost
    return {"risk": risk, "max_stop": max_stop, "max_stop_atr": max_stop / atr_primary if atr_primary else None}


def _analyze_core(primary: Dict, entry_frame: Optional[Dict], context: Optional[Dict], symbol: str, market: str,
                  tz_hours: float, plan: Optional[Dict], profile: str, gold: bool = False) -> Dict:
    flags: List[str] = []
    for name, bars in (("chính", primary), ("vào lệnh", entry_frame), ("bối cảnh", context)):
        if bars is not None and not bars["close"]:
            raise ValueError(f"khung {name} không có nến đã đóng nào"
                             + (" (cột closed phải ghi 1 hoặc true ở nến đã đóng)" if bars.get("has_closed_col") else ""))
    if len(primary["close"]) < 30:
        raise ValueError(f"khung chính chỉ có {len(primary['close'])} nến đã đóng; cần ít nhất 30 "
                         f"(nên từ {PARAMS['min_bars_primary']} để EMA 89 ổn định)")
    prep, praw = frame_report(primary, tz_hours, True)
    erep = eraw = crep = craw = None
    if entry_frame is not None:
        erep, eraw = frame_report(entry_frame, tz_hours, False)
    if context is not None:
        crep, craw = frame_report(context, tz_hours, True)
    if prep["bars"] < int(PARAMS["min_bars_primary"]):
        flags.append(f"Khung chính chỉ có {prep['bars']} nến (< {PARAMS['min_bars_primary']}): EMA 89 chưa ổn định.")
    for name, bars in (("chính", primary), ("vào lệnh", entry_frame), ("bối cảnh", context)):
        if bars is None:
            continue
        if bars.get("dropped_open_bars"):
            flags.append(f"Khung {name}: đã bỏ {bars['dropped_open_bars']} nến chưa đóng.")
        if not bars["has_closed_col"]:
            flags.append(f"Khung {name}: CSV không có cột closed; mặc định coi mọi nến là đã đóng "
                         f"(nếu nến cuối đang chạy, chạy lại với --drop-last).")
        if bars.get("skipped_rows"):
            flags.append(f"Khung {name}: bỏ {bars['skipped_rows']} dòng hỏng (thiếu giá, hoặc giá không phải số).")
        if bars.get("duplicate_rows"):
            flags.append(f"Khung {name}: {bars['duplicate_rows']} dòng trùng giờ mở nến, mỗi giờ chỉ giữ một dòng (ưu tiên nến đã đóng, rồi dòng ghi sau).")
        if bars.get("bad_ohlc_rows"):
            flags.append(f"Khung {name}: {bars['bad_ohlc_rows']} dòng có high/low không khớp open/close.")

    lags = frame_lags([(role, rep["label"], bars, rep["bar_seconds"]) for role, rep, bars in
                       (("primary", prep, primary), ("entry", erep, entry_frame), ("context", crep, context)) if rep is not None], tz_hours)
    for lg in lags:
        flags.insert(0, f"DỮ LIỆU LỆCH THỜI ĐIỂM: {lg['text']}. Tải lại mọi khung cùng lúc rồi chạy lại trước khi tin kết luận.")

    novol = [n for n, b in (("chính", primary), ("vào lệnh", entry_frame), ("bối cảnh", context))
             if b is not None and not any(v > 0 for v in b["volume"])]
    if novol:
        flags.append("Khung " + ", ".join(novol) + ": dữ liệu không có khối lượng (volume = 0). Bộ skill không dùng khối lượng "
                     "nên kết luận không đổi; hình sẽ ghi chú ở ô khối lượng.")
        if profile == "crypto":
            flags.append("Dữ liệu không có khối lượng thường là FX (không có sổ lệnh tập trung). Đang dùng hồ sơ crypto, trong đó "
                         "EMA 89 'phẳng' tính theo phần trăm giá: với tài sản biến động nhỏ cách đo này hay bảo đứng ngoài. "
                         "Nếu đây là cặp tiền, chạy lại với --asset-class fx.")
    if profile == "fx":
        lb_ = int(PARAMS["flat_lookback"])
        flat_desc = (f"EMA 89 phẳng khi đổi dưới {float(PARAMS['flat_atr']):g} ATR/{lb_} nến" if PARAMS["flat_atr"] is not None
                     else f"EMA 89 phẳng khi đổi dưới {float(PARAMS['flat_pct']):g}%/{lb_} nến (cách đo phần trăm do bạn ghi đè)")
        cap_desc = (f"trần {float(PARAMS['max_pct_equity']):.0%} vốn/lệnh (do bạn ghi đè)" if PARAMS["max_pct_equity"]
                    else "không đặt trần % vốn")
        flags.append(f"Hồ sơ FX: {flat_desc}, {cap_desc}; mặc định của hồ sơ là [ADD], hiệu chỉnh trên 9 cặp tiền chính giai đoạn "
                     "2025-01 đến 2026-12, chưa kiểm ngoài mẫu. Giá FX lệch vài pip giữa các nguồn; chính sách ngân hàng trung "
                     "ương, can thiệp tỷ giá, swap và trượt giá nằm ngoài bộ skill.")
    elif profile == "gold":
        flags.append(f"Hồ sơ vàng XAUUSD: EMA 89 phẳng khi đổi dưới {float(PARAMS['flat_atr']):g} ATR/{int(PARAMS['flat_lookback'])} nến, "
                     f"không đặt trần % vốn, bộ khung {FRAME_SETS['gold']['context']} + {FRAME_SETS['gold']['primary']} (vào "
                     f"{FRAME_SETS['gold']['entry']}); mọi tham số là [ADD], mới đo trên khoảng một năm dữ liệu (12/2025-12/2026), chưa "
                     "kiểm ngoài mẫu, chưa backtest. Tin tức, lãi suất, swap và trượt giá nằm ngoài bộ skill.")
    entry_on_primary = entry_frame is not None and same_frame(primary, entry_frame)
    flags.extend(_frame_set_flags(profile, prep, erep, crep, entry_on_primary))

    state = prep["trend"]["state"]
    notes: List[str] = []
    pl_ = prep["label"]
    if state == "UP":
        bias, side = "LONG_ONLY", "LONG"
    elif state == "DOWN":
        side = "SHORT"
        if market == "margin":
            bias = "SHORT_ONLY"
        else:
            bias = "STAND_ASIDE"
            notes.append(f"{pl_} DOWN nhưng thị trường spot (không bán khống): đứng ngoài, theo dõi dấu hiệu gom.")
    else:
        bias, side = "STAND_ASIDE", None
        tr_ = prep["trend"]
        why_flat = ""
        if tr_.get("ema_slow_change_pct") is not None and prep["relation"] in ("ABOVE_BOTH", "BELOW_BOTH"):
            use_atr = PARAMS["flat_atr"] is not None and tr_.get("ema_slow_change_atr") is not None
            val = tr_["ema_slow_change_atr"] if use_atr else tr_["ema_slow_change_pct"]
            thr_v = float(PARAMS["flat_atr"]) if use_atr else float(PARAMS["flat_pct"])
            chg = (f"{tr_['ema_slow_change_pct']:+.2f}%"
                   + (f" ({tr_['ema_slow_change_atr']:+.2f} ATR)" if tr_.get("ema_slow_change_atr") is not None else "")
                   + f" trong {int(PARAMS['flat_lookback'])} nến")
            if abs(val) < thr_v:
                why_flat = (f" Giá nằm cùng phía cả hai EMA nhưng EMA 89 chỉ đổi {chg}, "
                            f"dưới ngưỡng phẳng {thr_v:g}{' ATR' if use_atr else '%'}.")
            else:
                why_flat = f" Giá nằm cùng phía cả hai EMA nhưng EMA 89 đang dốc ngược chiều ({chg})."
        notes.append("Khung chính UNCLEAR (giá giữa hai EMA hoặc EMA 89 đi ngang): đứng ngoài." + why_flat)
    if prep.get("alignment") == "CONFLICT":
        notes.append("EMA và chuỗi đỉnh-đáy (thang chính) ngược nhau: xung đột tầng 1, đứng ngoài.")
        bias = "STAND_ASIDE"
    elif prep.get("alignment") == "PARTIAL" and state in ("UP", "DOWN"):
        notes.append("EMA có hướng nhưng chuỗi đỉnh-đáy ở thang chính chưa đồng nhất (PARTIAL): thận trọng, "
                     "đọc kỹ thang chi tiết trước khi tin hướng này.")
    entry_agreement = "NO_DATA"
    if erep is not None and side:
        want = "ABOVE_BOTH" if side == "LONG" else "BELOW_BOTH"
        rel = erep["relation"]
        entry_agreement = "AGREE" if rel == want else ("BETWEEN" if rel == "BETWEEN" else "COUNTER")
    # Xu hướng chính đọc từ HAI khung (bối cảnh + chính), theo cách đọc biểu đồ của người dùng bộ skill [ADD]: tài liệu gốc chỉ có H4
    # làm khung lọc và không có quy tắc cho khung lớn hơn. Hai khung cùng hướng thì xu hướng chính rõ; ngược hướng thì đứng ngoài
    # (xung đột tầng 1); khung bối cảnh chưa rõ hướng cũng đứng ngoài (người dùng, 26/12/2026: không đồng thuận thì bỏ qua).
    ctx_note = None
    ctx_state = crep["trend"]["state"] if crep is not None else None
    if crep is None:
        tf_agree = "NO_CONTEXT"
    elif state not in ("UP", "DOWN"):
        tf_agree = "PRIMARY_UNCLEAR"
    else:
        ctx_note = "AGREE" if ctx_state == state else ("CONFLICT" if ctx_state in ("UP", "DOWN") else "UNCLEAR")
        tf_agree = ctx_note
        if ctx_note == "CONFLICT":
            if PARAMS["context_gate"]:
                notes.append(f"Xu hướng chính ngược nhau giữa hai khung (bối cảnh {crep['label']} {_STATE_VI[ctx_state]}, chính {pl_} "
                             f"{_STATE_VI[state]}): xung đột tầng 1, đứng ngoài.")
                bias = "STAND_ASIDE"
            else:
                flags.append(f"Khung bối cảnh {crep['label']} ({_STATE_VI[ctx_state]}) ngược khung chính {pl_} ({_STATE_VI[state]}); "
                             f"đang ở chế độ chỉ cảnh báo (--context-warn-only), kết luận không bị chặn.")
        elif ctx_note == "UNCLEAR":
            notes.append(f"Khung bối cảnh {crep['label']} chưa rõ hướng (giá giữa hai EMA hoặc EMA 89 đi ngang): xu hướng chính mới được "
                         f"một khung ({pl_}) xác nhận" + (", hai khung chưa đồng thuận: đứng ngoài." if PARAMS["context_gate"] else ", thận trọng hơn."))
            if PARAMS["context_gate"]:
                bias = "STAND_ASIDE"
    trend_frames = {"context": crep["label"] if crep is not None else None, "primary": pl_, "context_state": ctx_state,
                    "primary_state": state, "agreement": tf_agree, "gate": bool(PARAMS["context_gate"])}

    # cờ quá xa EMA ở từng khung
    for name, rep in (("chính", prep), ("vào lệnh", erep), ("bối cảnh", crep)):
        if rep and rep.get("distance") and rep["distance"]["extended"]:
            d = rep["distance"]
            flags.append(f"Khung {name} {rep['label']}: giá quá xa EMA (EMA34 {d['d34_atr']:+.1f} ATR, "
                         f"EMA89 {d['d89_atr']:+.1f} ATR) → không đuổi theo, chờ hồi về vùng giá trị hoặc test lại.")
    for tname, sc in prep["scales"].items():
        lo, hi = PARAMS["primary_swings_per_100" if tname == "primary" else "detail_swings_per_100"]
        if not sc["swings_in_target"]:
            flags.append(f"Thang {_SCALE_VI[tname]} (khung {pl_}): {sc['swings_per_100']:.1f} điểm xoay/100 nến, ngoài khoảng {lo}-{hi}; "
                         f"cân nhắc chỉnh hệ số ATR.")
    for tname, sc in prep["scales"].items():
        d_ = (sc.get("legs") or {}).get("depth_max")
        if down_too_deep(d_):
            flags.append(f"Thang {_SCALE_VI[tname]} (khung {pl_}): {deep_reason(d_)}.")
    rob = prep.get("depth_robustness", {})
    if rob.get("robust") is False:
        flags.append("Độ hồi hai thang cho nhãn khác nhau: " + ", ".join(f"{_SCALE_VI[k]}={v}" for k, v in prep["depth_classes"].items())
                     + f" → dùng nhãn thận trọng {rob['class_used']}.")

    # setup
    setups: Dict[str, Dict] = {}
    if side and erep is not None:
        k_ = float(PARAMS["swing_detail_mult"])                      # điểm xoay của khung vào, để biết cấu trúc đã gãy chưa
        piv_e, _t = zigzag(entry_frame["high"], entry_frame["low"], [None if x is None else k_ * x for x in eraw["atr"]])
        setups["A"] = setup_a_state(entry_frame["high"], entry_frame["low"], entry_frame["close"],
                                    eraw["e34"], eraw["e89"], side, piv_e)
        setups["A"]["confluence"] = confluence(side, praw["scales"], primary, praw["scales"]["detail"]["pivots"], prep["atr14"])
    # chu kỳ (sóng lớn) chỉ xác định trên khung bối cảnh; hướng theo xu hướng khung chính, không có thì theo khung bối cảnh
    cyc = None
    cyc_dir = {"LONG": "UP", "SHORT": "DOWN"}.get(side) or (ctx_state if ctx_state in ("UP", "DOWN") else None)
    if crep is None:
        flags.append("Không có khung bối cảnh nên chưa xác định được đầu chu kỳ: không kéo Fibo extension (thêm --context, ví dụ 1d cho crypto, 4h cho FX).")
    elif cyc_dir:
        cyc = cycle_anchors(context, craw, cyc_dir)
        cyc["frame"], cyc["role"] = crep["label"], "context"
    major = [(i, p, k) for i, p, k in praw["scales"]["primary"]["pivots"]]
    atr_p = prep["atr14"]
    fee_, pips_, pip_ = float(PARAMS["fee_pct_side"]), float(PARAMS["spread_pips"]), pip_size(symbol)

    def cost_of(price: float) -> float:
        return trade_cost(price, fee_, pips_, pip_)
    b_out: Dict[str, Dict] = {}
    for tname in ("detail", "primary"):
        legs = praw["scales"][tname]["legs"]
        if legs.get("state") != "OK" or atr_p is None:
            b_out[tname] = {"state": legs.get("state", "NO_C1")}
            continue
        st = setup_b_state(legs, primary["high"], primary["low"], primary["close"], atr_p)
        local_ok = st.get("state") in EXT_STATES
        cyc_ok = bool(cyc and cyc["state"] == "CONFIRMED" and cyc["direction"] == legs["direction"])
        wait = "INVALID" if st.get("state") == "INVALID" else ("LOCAL" if not local_ok else (None if cyc_ok else "CYCLE"))
        pl = setup_b_plan(legs, atr_p, major, cyc["levels"] if (local_ok and cyc_ok) else None, wait,
                          cost_of(legs["c1"]["end"][1]))
        b_out[tname] = {"status": st, "plan": _plan_json(pl, primary, tz_hours)}
    # Người dùng (26/12/2026): vào lệnh ở khung nào thì phá Dow xét ngay trên khung đó, nên đọc thêm C1/C2 của khung vào lệnh.
    if side and erep is not None and not entry_on_primary and erep.get("atr14"):
        atr_e = erep["atr14"]
        piv_b, tent_b = zigzag(entry_frame["high"], entry_frame["low"],
                               [None if x is None else float(PARAMS["swing_detail_mult"]) * x for x in eraw["atr"]])
        legs_e = leg_structure(piv_b, tent_b, entry_frame["high"], entry_frame["low"], entry_frame["close"],
                               "UP" if side == "LONG" else "DOWN", atr_e, float(PARAMS["tentative_end_min_bounce_atr"]))
        if legs_e.get("state") == "OK":
            st = setup_b_state(legs_e, entry_frame["high"], entry_frame["low"], entry_frame["close"], atr_e)
            local_ok = st.get("state") in EXT_STATES
            cyc_ok = bool(cyc and cyc["state"] == "CONFIRMED" and cyc["direction"] == legs_e["direction"])
            wait = "INVALID" if st.get("state") == "INVALID" else ("LOCAL" if not local_ok else (None if cyc_ok else "CYCLE"))
            pl = setup_b_plan(legs_e, atr_e, major, cyc["levels"] if (local_ok and cyc_ok) else None, wait,
                              cost_of(legs_e["c1"]["end"][1]))
            b_out["entry"] = {"status": st, "plan": _plan_json(pl, primary, tz_hours), "direction": legs_e["direction"]}   # cản lấy từ thang chính
    setups["B"] = b_out

    plan_out = None
    if plan and plan.get("entry") is not None and plan.get("stop") is not None:
        plan_out = _check_plan(plan, b_out["detail"], praw["scales"]["detail"]["legs"], cyc, cost_of, gold)

    fs = FRAME_SETS[profile]
    given = {"context": crep["label"] if crep is not None else None, "primary": prep["label"],
             "entry": erep["label"] if erep is not None else None}
    frame_set = {"profile": profile, "expected": {"context": fs["context"], "primary": fs["primary"], "entry": fs["entry"],
                                                  "entry_alt": fs["primary"]},
                 "given": given, "entry_on_primary": bool(entry_on_primary),
                 "matches": (given["primary"] == fs["primary"] and given["context"] == fs["context"]
                             and (given["entry"] is None or given["entry"] == fs["entry"] or bool(entry_on_primary)))}
    res = {"version": VERSION, "asset": symbol, "market": market,
           "tz": f"UTC{tz_hours:+g}", "data_until": prep["last_close_time"],
           "params": {k: (list(v) if isinstance(v, tuple) else v) for k, v in PARAMS.items()},
           "bias": {"bias": bias, "side": side, "primary_trend": state, "alignment": prep.get("alignment"),
                    "entry_agreement": entry_agreement, "context_agreement": ctx_note, "trend_frames": trend_frames,
                    "notes": notes},
           "frame_set": frame_set,
           "frames": {"primary": prep, "entry": erep, "context": crep},
           "cycle": _cycle_json(cyc, context, tz_hours),
           "setups": setups, "plan_check": plan_out, "frame_lags": lags, "flags": flags}
    return res


def _plan_json(pl: Dict, bars: Dict, tz: float) -> Dict:
    if not pl:
        return {}
    out = dict(pl)
    out["levels"] = {str(k): v for k, v in pl["levels"].items()}
    out["levels_in_path"] = {str(k): [{"t": _fmt_time(bars["time"][i], tz) if bars["has_time"] else None, "price": p}
                                      for i, p in v] for k, v in pl["levels_in_path"].items()}
    out["plans"] = {name: {"verdict": pp["verdict"], "best_rr": pp["best_rr"], "tp1": pp["tp1"], "tp2": pp["tp2"],
                           "rows": pp["rows"], "all_passed": pp["all_passed"]} for name, pp in pl["plans"].items()}
    return out


def _cycle_json(cyc: Optional[Dict], bars: Dict, tz: float) -> Optional[Dict]:
    if not cyc:
        return None
    out = {k: cyc[k] for k in ("state", "direction", "frame", "role", "truncated")}
    if cyc.get("depth") is not None:
        out["depth"] = cyc["depth"]
    for k in ("p0", "p1", "p2"):
        out[k] = _pt(bars, tz, *cyc[k]) if cyc[k] else None
    b = cyc["break_index"]
    out["break"] = _pt(bars, tz, b) if b is not None else None
    out["levels"] = {str(k): v for k, v in cyc["levels"].items()}
    out["reached"] = [str(k) for k in cyc["reached"]]
    return out


def _rr_target(price: float, entry: float, stop: float, cost: float) -> Dict:
    rr = risk_reward(entry, stop, price, cost)
    return {"price": price, "rr": rr, "rr_gross": risk_reward(entry, stop, price), "usable": rr >= float(PARAMS["min_rr"])}


def _obstacle_target(out: Dict, pl: Dict, entry: float, stop: float, long_side: bool, cost: float = 0.0) -> None:
    """Mục tiêu tạm theo cản: đỉnh hoặc đáy cũ gần nhất phía trước điểm vào."""
    ahead = [pr for pr in pl.get("obstacles") or [] if (pr > entry if long_side else pr < entry)]
    if ahead and entry != stop:
        out["obstacle_target"] = _rr_target(ahead[0], entry, stop, cost)


def _check_plan(plan: Dict, b_detail: Dict, legs: Dict, cycle: Optional[Dict] = None, cost_of=None, gold: bool = False) -> Dict:
    entry, stop = float(plan["entry"]), float(plan["stop"])
    if not (entry > 0 and stop > 0):
        raise ValueError(f"giá vào và dừng lỗ phải dương (đang là {entry:g} và {stop:g})")
    cost = cost_of(entry) if cost_of else 0.0
    out: Dict = {"entry": entry, "stop": stop, "stop_pct": abs(entry - stop) / entry, "cost": cost, "warnings": []}
    long_side = entry > stop
    if legs.get("state") == "OK":
        want_long = legs["direction"] == "UP"
        if long_side != want_long:
            out["warnings"].append("Dừng lỗ nằm sai phía so với hướng xu thế đang phân tích.")
        pl = b_detail.get("plan") or {}
        if pl.get("extension_ready") and pl.get("levels"):
            tp = {float(k): v for k, v in pl["levels"].items() if float(k) in PARAMS["tp_levels"]}
            out["targets"] = pick_targets(tp, entry, stop, float(PARAMS["min_rr"]), cost)
            out["reached"] = [float(k) for k in (cycle or {}).get("reached") or []]
            if out["targets"]["all_passed"]:
                out["extension_note"] = ("Giá đã đi qua hết các mức 100/161.8/261.8 của chu kỳ: không còn mức extension phía trước "
                                         "điểm vào; mục tiêu tạm theo cản gần nhất.")
                _obstacle_target(out, pl, entry, stop, long_side, cost)
        elif pl and not pl.get("extension_ready") and pl.get("wait") == "CYCLE":
            # đã phá P1 gần nhưng chu kỳ chưa tái diễn C1: chưa kéo extension; mục tiêu tạm là cản gần nhất phía trước điểm vào
            out["extension_note"] = (f"Đã phá P1 gần nhưng chu kỳ khung {cycle['frame']} chưa phá C1 đầu chu kỳ: chưa kéo Fibo extension."
                                     if cycle else "Đã phá P1 gần nhưng thiếu khung bối cảnh để xác định chu kỳ: chưa kéo Fibo extension.")
            _obstacle_target(out, pl, entry, stop, long_side, cost)
        elif pl and not pl.get("extension_ready"):
            # chưa phá P1 (hoặc setup đã vô hiệu): không dùng extension; mục tiêu tạm là cản gần nhất, tức điểm cuối C1
            p1 = pl["anchors"]["P1"]
            state = (b_detail.get("status") or {}).get("state")
            out["extension_note"] = ("Setup B đã vô hiệu: không dùng Fibo extension." if state == "INVALID" else
                                     f"Chưa có nến đóng cửa vượt P1 {_p(p1)} (C1 chưa tái diễn): chưa dùng Fibo extension để đặt mục tiêu.")
            if long_side == want_long and entry != stop:
                if (p1 > entry) if long_side else (p1 < entry):
                    out["c1_end_target"] = _rr_target(p1, entry, stop, cost)
                else:
                    out["extension_note"] += " Điểm vào đã nằm ngoài P1: đây là kế hoạch vào sau khi phá; kéo extension khi nến đóng cửa vượt P1."
    if plan.get("equity") is not None and plan.get("risk") is not None:
        cap = PARAMS["max_pct_equity"]
        out["size"] = position_size(float(plan["equity"]), float(plan["risk"]), entry, stop,
                                    float(cap) if cap else None, cost)   # None hoặc 0: không đặt trần (hồ sơ FX, gold)
    if gold and plan.get("risk") is not None:
        out["lots"] = gold_lot_size(float(plan["risk"]), entry, stop, cost, out["size"]["notional"] if "size" in out else None)
    return out


# ---------------------------------------------------------------- định dạng báo cáo văn bản

def lot_text(lt: Dict) -> str:
    """Một câu về lot XAUUSD của một điểm vào và dừng lỗ (kết quả gold_lot_size), dùng chung cho báo cáo, hình và analyze_gold.py."""
    if lt["fits"]:
        return (f"lot XAUUSD: {lt['lots']:.2f} lot = {lt['oz']:g} oz (làm tròn xuống bước 0.01), mất nếu dính dừng lỗ "
                f"≈ {lt['loss_if_stopped']:.2f} USD trên mức lỗ {lt['risk']:g}")
    if lt["min_lot_loss"] > lt["risk"] + 1e-9:
        return (f"KHÔNG ĐỦ cho lot tối thiểu: 0.01 lot (1 oz) dính dừng lỗ mất ≈ {lt['min_lot_loss']:.2f} USD > mức lỗ {lt['risk']:g} "
                f"(dừng lỗ cách {lt['stop_dist']:.2f}, tối đa {lt['max_stop']:.2f} USD)")
    return "KHÔNG ĐỦ cho lot tối thiểu 0.01: giá trị lệnh bị chặn bởi trần % vốn"


def confluence(side: str, scales: Dict, bars: Dict, pivots: Sequence[Pivot], atr_v: Optional[float]) -> Dict:
    """Điểm hội tụ của setup A (người dùng, 27/12/2026; [ADD]): +1 khi C2 của khung chính hồi 38.2-50% C1; +1 khi có đỉnh/đáy cũ ĐÃ BỊ PHÁ
    (bằng nến đóng cửa) nằm cách điểm hồi xa nhất không quá 0.5 ATR khung chính. Chỉ là ghi chú: không đổi điều kiện vào lệnh, dừng lỗ,
    mục tiêu, khối lượng hay nhóm của cặp. scales = praw["scales"]; pivots = điểm xoay thang chi tiết; hai thang lệch nhau thì lấy mức hồi sâu hơn."""
    want = "UP" if side == "LONG" else "DOWN"
    found = [sc["legs"] for sc in scales.values() if sc["legs"].get("state") == "OK" and sc["legs"].get("direction") == want]
    if not found or not atr_v:
        return {"score": 0, "max": 2, "depth": None, "fib_ok": False, "level": None,
                "text": "Hội tụ: chưa chấm được (khung chính chưa có C1/C2 cùng hướng)"}
    legs = max(found, key=lambda x: x["depth_max"])
    depth = legs["depth_max"]
    fib_ok = float(PARAMS["confluence_fib_min"]) - 1e-9 <= depth <= float(PARAMS["confluence_fib_max"]) + 1e-9
    x_i, x_p = legs["c2"]["extreme"]
    C = bars["close"]
    near = float(PARAMS["confluence_level_atr"]) * atr_v
    best = None
    for i, p, k in pivots:
        if i >= x_i or k != ("H" if side == "LONG" else "L") or abs(p - x_p) > near + 1e-12:
            continue                       # mua: đỉnh cũ đã bị phá lên, nay đỡ giá; bán: đáy cũ đã bị thủng, nay cản giá
        if not any((C[j] > p) if side == "LONG" else (C[j] < p) for j in range(i + 1, x_i)):
            continue
        if best is None or abs(p - x_p) < abs(best - x_p):
            best = p
    score = int(fib_ok) + int(best is not None)
    fib_s = f"Fibo {depth:.0%} {'✓' if fib_ok else '✗'}"
    lvl_s = f"cản cũ {_p(best)} ✓" if best is not None else f"không có cản cũ trong {float(PARAMS['confluence_level_atr']):g} ATR ✗"
    return {"score": score, "max": 2, "depth": depth, "fib_ok": fib_ok, "level": best, "text": f"Hội tụ {score}/2: {fib_s} · {lvl_s}"}


def _p(x: Optional[float]) -> str:
    if x is None:
        return "n/a"
    ax = abs(x)
    if ax >= 100:
        return f"{x:,.2f}"
    if ax >= 1:
        return f"{x:,.4f}"
    return f"{x:.8g}"


def _rr_s(d: Dict) -> str:
    """'RR x' sau phí, kèm RR trước phí khi hai số khác nhau."""
    g = d.get("rr_gross")
    return f"RR {d['rr']:.2f}" + (f" (trước phí {g:.2f})" if g is not None and abs(g - d["rr"]) >= 0.005 else "")


def _pt_s(d: Optional[Dict]) -> str:
    if not d:
        return "n/a"
    return f"{d.get('t') or '#' + str(d['i'])} {d.get('kind', '')} {_p(d['price'])}".replace("  ", " ")


def _legs_lines(legs: Dict, ind: str) -> List[str]:
    if legs.get("state") != "OK":
        return [f"{ind}C1/C2: {legs.get('state')} (không xác định được)"]
    c1, c2 = legs["c1"], legs["c2"]
    word = "giảm" if legs["direction"] == "DOWN" else "tăng"
    out = [f"{ind}C1 ({word} {abs(c1['move_pct']):.1%}): {_pt_s(c1['start'])} → {_pt_s(c1['end'])}"
           + (" [điểm cuối tạm thời: giá đã bật ≥ 2 ATR nhưng chưa đủ ngưỡng xác nhận của thang này]"
              if legs.get("c1_end_provisional") else ""),
           f"{ind}C2: cực trị {_pt_s(c2['extreme'])} ({'đỉnh C2 đã xác nhận' if c2['peak_confirmed'] else 'C2 còn đang chạy'}); "
           f"độ hồi tối đa {legs['depth_max']:.1%} → {legs['class']}; hiện tại {legs['depth_now']:.1%}"
           + (" (giá đã vượt điểm cuối C1)" if legs["beyond_c1_end_now"] else "")]
    if legs["c2_exceeds_c1"]:
        out.append(f"{ind}C2 vượt cả điểm đầu C1: C2 có thể đã thành C1 mới, không dùng setup B.")
    elif down_too_deep(legs["depth_max"]):
        out.append(f"{ind}{deep_reason(legs['depth_max'])}, không dùng setup B.")
    if legs["broken_by_close"]:
        out.append(f"{ind}đã phá điểm cuối C1 bằng nến đóng cửa: {_pt_s(legs['break'])}")
    else:
        need = "dưới" if legs["direction"] == "DOWN" else "trên"
        out.append(f"{ind}chưa phá điểm cuối C1 bằng nến đóng cửa (cần đóng cửa {need} {_p(c1['end']['price'])})")
    return out


def _cycle_lines(cyc: Optional[Dict]) -> List[str]:
    """Mục chu kỳ: điểm neo Fibo extension (vẽ một lần từ đầu chu kỳ) và các mức, khi chu kỳ đã tái diễn C1."""
    if not cyc:
        return []
    up = cyc["direction"] == "UP"
    L = ["", f"== Chu kỳ {'tăng' if up else 'giảm'} trên khung {cyc['frame']}: neo Fibo extension (vẽ một lần từ đầu chu kỳ) =="]
    pts = [(f"P0 {'đáy' if up else 'đỉnh'} chu kỳ", cyc.get("p0")), ("P1 cuối C1", cyc.get("p1")), ("P2 cuối C2", cyc.get("p2"))]
    L.append("  " + " · ".join(f"{name} {_p(d['price'])} ({d.get('t') or '#' + str(d['i'])})" for name, d in pts if d))
    if cyc["truncated"]:
        L.append(f"  Dữ liệu chưa chứa đợt {'tăng' if up else 'giảm'} trước đó nên đầu chu kỳ có thể còn sớm hơn: tải thêm nến để chắc.")
    if cyc["state"] == "NO_C1":
        L.append("  C1 đầu chu kỳ chưa hoàn tất (giá chưa hồi ngược đủ 3 ATR): chưa kéo extension.")
    elif cyc["state"] == "WAIT_BREAK":
        L.append(f"  Chưa có nến đóng cửa vượt P1 {_p(cyc['p1']['price'])}: chu kỳ chưa tái diễn C1, chưa kéo extension.")
    elif cyc["state"] == "DEEP_C2":
        L.append(f"  Đầu chu kỳ: {deep_reason(cyc['depth'])}. Không kéo extension; chốt theo cản.")
    else:
        got = set(cyc.get("reached") or [])
        L.append(f"  đã phá P1 (nến đóng cửa {cyc['break'].get('t') or '#' + str(cyc['break']['i'])}) → extension: "
                 + " · ".join(f"{float(k) * 100:g}%: {_p(v)}" + (" (đã đạt)" if k in got else "") for k, v in cyc["levels"].items()))
    return L


def format_report(res: Dict) -> str:
    L: List[str] = []
    b, fr = res["bias"], res["frames"]
    prim = fr["primary"]
    fset = res.get("frame_set") or {}
    on_prim = bool(fset.get("entry_on_primary"))
    roles = ([f"{fr['context']['label']} bối cảnh"] if fr["context"] else []) + [f"{prim['label']} chính"] \
        + ([f"{fr['entry']['label']} vào lệnh (ngay trên khung chính)" if on_prim else f"{fr['entry']['label']} vào lệnh"]
           if fr["entry"] else [])
    L.append(f"# {res['asset']} · nến ĐÃ ĐÓNG đến {res['data_until'] or 'không rõ (CSV không có cột time)'} ({res['tz']}) · "
             + " · ".join(roles) + f" · thị trường: {res['market']}")
    if res.get("frame_lags"):
        L.append("CẢNH BÁO: dữ liệu các khung LỆCH THỜI ĐIỂM (" + ", ".join(f"{g['label']} thiếu ít nhất {g['missing']} nến" for g in res["frame_lags"])
                 + "): kết luận dưới đây có thể sai, tải lại mọi khung cùng lúc rồi chạy lại")
    ac, p_ = res.get("asset_class") or {}, res.get("params") or {}
    if ac:
        flat_txt = (f"EMA 89 phẳng khi đổi dưới {float(p_['flat_atr']):g} ATR/{p_.get('flat_lookback', 20)} nến"
                    if p_.get("flat_atr") is not None
                    else f"EMA 89 phẳng khi đổi dưới {float(p_.get('flat_pct', 1.0)):g}%/{p_.get('flat_lookback', 20)} nến")
        cap_txt = (f"trần {float(p_['max_pct_equity']):.0%} vốn/lệnh" if p_.get("max_pct_equity")
                   else "không đặt trần % vốn/lệnh")
        L.append(f"hồ sơ tham số: {ac['profile']} ({ac['reason']}) · {flat_txt} · {cap_txt}"
                 + (f" · ghi đè: {', '.join(f'{k}={v}' for k, v in ac['overrides'].items())}" if ac.get("overrides") else ""))
    if res.get("costs"):
        L.append(f"phí: RR và khối lượng {cost_text(res['costs'])} (đổi bằng --fee, --spread-pips; không gồm swap, funding, trượt giá)")
    if res.get("data_source"):
        L.append(f"nguồn giá: {res['data_source']['label']}")
    gm = res.get("gold_min_lot")
    if gm:
        atr_txt = f" (≈ {gm['max_stop_atr']:.2f} ATR khung chính)" if gm.get("max_stop_atr") is not None else ""
        L.append(f"lot XAUUSD: 1 lot = 100 oz, tối thiểu 0.01 (1 oz). Với mức lỗ {gm['risk']:g} USD, chỉ vào được khi dừng lỗ cách giá vào "
                 f"tối đa ≈ {gm['max_stop']:.2f} USD{atr_txt}; dừng lỗ xa hơn thì ngay lot tối thiểu đã vượt mức lỗ")
    ctx_txt = b["context_agreement"] or ("chưa xét vì khung chính chưa rõ hướng"
                                         if (b.get("trend_frames") or {}).get("agreement") == "PRIMARY_UNCLEAR" else "không có")
    L.append(f"BIAS = {b['bias']}  (EMA khung chính: {b['primary_trend']}; EMA so với chuỗi đỉnh-đáy: {b['alignment']}; "
             f"khung vào: {b['entry_agreement']}; bối cảnh: {ctx_txt})")
    if b.get("trend_frames"):
        L.append("xu hướng chính (bối cảnh + chính): " + _trend_frames_text(b["trend_frames"]))
    for n_ in b["notes"]:
        L.append(f"  - {n_}")
    for name in ("primary", "entry", "context"):
        rep = fr[name]
        if not rep:
            continue
        if name == "entry" and on_prim:                        # cùng dữ liệu với khung chính: không in lại cả khối
            L.append("")
            L.append(f"== {rep['label']} (khung vào lệnh): chính là khung chính ở trên ==")
            continue
        title = {"primary": "khung chính", "entry": "khung vào lệnh", "context": "bối cảnh, cùng khung chính đọc xu hướng chính"}[name]
        d = rep["distance"] or {}
        L.append("")
        L.append(f"== {rep['label']} ({title}) · {rep['bars']} nến · nến cuối đóng {rep['last_close_time'] or 'không rõ'} ==")
        tr_ = rep["trend"]
        slope_txt = (f"{tr_.get('ema_slow_change_pct', 'n/a')}%/20 nến"
                     + (f" = {tr_['ema_slow_change_atr']:+.2f} ATR" if tr_.get("ema_slow_change_atr") is not None else ""))
        L.append(f"giá {_p(rep['last_close'])} · EMA34 {_p(rep['ema34'])} · EMA89 {_p(rep['ema89'])} "
                 f"({slope_txt}) · ATR14 {_p(rep['atr14'])} "
                 f"({(rep['atr_pct'] or 0):.2f}%) · vị trí: {rep['relation']} · EMA: {rep['trend']['state']}")
        if d:
            L.append(f"khoảng cách: EMA34 {d['d34_atr']:+.1f} ATR · EMA89 {d['d89_atr']:+.1f} ATR → "
                     + (f"QUÁ XA EMA (ngưỡng {d['thresholds_atr']['ema34']:g}/{d['thresholds_atr']['ema89']:g} ATR): "
                        f"không đuổi, chờ hồi về vùng giá trị hoặc test lại"
                        if d["extended"] else
                        f"chưa quá xa (ngưỡng {d['thresholds_atr']['ema34']:g}/{d['thresholds_atr']['ema89']:g} ATR)"))
        sf = rep.get("side_flips")
        if sf and sf["whipsaw"] and name in ("primary", "entry"):
            L.append(f"giá đổi phía so với hai EMA {sf['count']} lần trong {sf['window']} nến đóng cửa cuối → dấu hiệu đi ngang quanh EMA "
                     f"[DOC tr.23, 25]: chưa phải lúc vào lệnh theo EMA, cân nhắc đứng ngoài (cờ này chỉ để biết, không đổi BIAS)")
        m = rep["macd"]
        L.append(f"MACD hist {_p(m['hist'])} · line {_p(m['line'])} · signal {_p(m['signal'])}")
        for tname in ("primary", "detail"):
            sc = rep.get("scales", {}).get(tname)
            if not sc:
                continue
            seq = sc["sequence"]
            L.append(f"-- thang {'chính' if tname == 'primary' else 'chi tiết'} ({sc['mult']:g}×ATR · "
                     f"{sc['pivots']} điểm xoay, {sc['swings_per_100']:.1f}/100 nến) --")
            L.append(f"  cấu trúc Dow: {seq['label']}" + (f" (tạm thời; chỉ tính điểm đã xác nhận là {seq['label_confirmed']})"
                                                           if seq["provisional"] else "")
                     + f" · hướng dùng: {sc['direction']} (nguồn {sc['direction_source']})")
            L.append("  đỉnh: " + " → ".join(_p(x["price"]) for x in seq["highs"])
                     + " · đáy: " + " → ".join(_p(x["price"]) for x in seq["lows"])
                     + (f" · đang chạy: {'đỉnh' if sc['tentative']['kind'] == 'H' else 'đáy'} tạm {_p(sc['tentative']['price'])}"
                        if sc.get("tentative") else ""))
            L.extend(_legs_lines(sc["legs"], "  "))
        if rep.get("depth_robustness") and rep["depth_robustness"]["class_used"]:
            rb = rep["depth_robustness"]
            names = {"primary": "chính", "detail": "chi tiết"}
            L.append("độ hồi hai thang: " + ", ".join(f"{names[k]} {v}" for k, v in rep["depth_classes"].items()) + " → "
                     + ("đồng nhất" if rb["robust"] else f"KHÁC NHAU, dùng nhãn thận trọng {rb['class_used']}"))
        if "divergences" in rep:
            if not rep["divergences"]:
                L.append(f"phân kỳ/hội tụ MACD (thang chi tiết, {PARAMS['recent_pivots_for_divergence']} điểm xoay gần nhất): không có")
            for dv in rep["divergences"]:
                L.append(f"phân kỳ/hội tụ MACD (thang chi tiết): {dv['type']} {_pt_s(dv['from'])} → {_pt_s(dv['to'])} "
                         f"[{dv['status']}" + (": giá đã đi tiếp, tín hiệu không giữ được" if dv["status"] == "FAILED" else "") + "]")
    L.extend(_cycle_lines(res.get("cycle")))
    L.append("")
    L.append("== Setup ==" + (" (BIAS = STAND_ASIDE: chỉ để theo dõi, không phải kế hoạch vào lệnh)"
                              if b["bias"] == "STAND_ASIDE" else ""))
    sa = res["setups"].get("A")
    if sa:
        extra = ""
        lvl_ = sa.get("invalid_level")
        cut = ""
        if lvl_ is not None:
            cut = f"hủy nếu đóng cửa {'dưới đáy' if sa.get('side') == 'LONG' else 'trên đỉnh'} swing {_p(lvl_)}"
        if sa["state"] == "WAIT_PULLBACK":
            extra = f" (đã ở cùng phía xu thế {sa['bars_on_trend_side']} nến liên tiếp, chưa có nhịp hồi về EMA)"
        elif sa["state"] == "PULLED_BACK":
            extra = (f" ({sa['pullback_bars']} nến sai phía; cực trị nhịp hồi {_p(sa['pullback_extreme'])}"
                     + (f"; {cut}" if cut else "") + ")")
        elif sa["state"] == "TRIGGER" and cut:
            extra = f" ({cut} trước khi vào)"
        elif sa["state"] == "INVALID":
            extra = f" · {sa.get('reason')} (mốc {_p(lvl_)}): bỏ, chờ cấu trúc mới"
        L.append(f"A (vùng giá trị EMA, khung vào, hướng {sa.get('side')}): {sa['state']}{extra}")
        cf_ = sa.get("confluence")
        if cf_ and sa["state"] != "INVALID":
            L.append(f"  {cf_['text']} (điểm cộng, không phải điều kiện vào lệnh)")
        deep_ = ((res["setups"]["B"].get("detail") or {}).get("status") or {}).get("deep")
        if deep_ is not None:
            L.append(f"  lưu ý: {deep_reason(deep_)} (thang chi tiết khung chính): không lấy đỉnh, đáy của Down này làm kế hoạch cho A")
        if sa["state"] == "TRIGGER":
            ent_ = fr.get("entry") or prim
            L.append(f"  thời điểm vào: nến {ent_['label']} đóng cửa lúc {ent_['last_close_time'] or 'không rõ'} là nến kích hoạt (đã đóng); "
                     f"vào ở giá đóng cửa của nó hoặc giá mở cửa nến kế, SAU khi kiểm RR sau phí và dừng lỗ từ 1 ATR khung chính "
                     f"(hình khung vào lệnh làm đúng phép kiểm này); không vào bằng nến đang chạy")
    else:
        L.append("A: không đánh giá (thiếu khung vào hoặc BIAS không có hướng)")
    b_entry = res["setups"]["B"].get("entry")
    if b_entry:
        anc_e = (b_entry.get("plan") or {}).get("anchors") or {}
        why_e = b_entry["status"].get("reason")
        L.append(f"B (khung vào lệnh {res['frames']['entry']['label']}): {b_entry['status'].get('state')} · P1 {_p(anc_e.get('P1'))} · "
                 f"P2 {_p(anc_e.get('P2'))} · "
                 + (why_e if why_e else "chỉ vào khi nến đóng cửa cùng phía hai EMA của khung này"))
    for tname in ("detail", "primary"):
        bo = res["setups"]["B"].get(tname, {})
        head = f"B thang {'chi tiết' if tname == 'detail' else 'chính'}"
        if "status" not in bo:
            L.append(f"{head}: {bo.get('state')}")
            continue
        st, pl = bo["status"], bo["plan"]
        since = st.get("bars_since_break")
        L.append(f"{head}: {st['state']}"
                 + (" (nến đóng cửa cuối chính là nến phá)" if since == 0 else f" (đã phá {since} nến trước)" if since else "")
                 + (f" · {st.get('reason')}" if st.get("reason") else ""))
        if st["state"] == "TRIGGER":
            L.append(f"  thời điểm vào: nến {prim['label']} đóng cửa lúc {prim['last_close_time'] or 'không rõ'} chạm vùng test lại và đóng cửa "
                     f"giữ phía thuận xu thế của P1: đó là nến kích hoạt; vào ở giá đóng cửa của nó hoặc giá mở cửa nến kế, sau khi kiểm "
                     f"RR và dừng lỗ (dưới đây). Chưa có nến như vậy thì chưa vào; giá chạy luôn không test lại thì không đuổi")
        if not pl:
            continue
        a, z = pl["anchors"], pl["retest_zone"]
        fail_ = ""
        if st["state"] in EXT_STATES:                       # đã phá: đóng cửa lùi quá vùng test lại cũng hủy (phá hụt)
            up_ = a["P1"] > a["P0"]
            fail_ = f"{'dưới' if up_ else 'trên'} {_p(z[0] if up_ else z[1])} (phá hụt) hoặc "
        L.append(f"  neo P0 {_p(a['P0'])} · P1 {_p(a['P1'])} · P2 {_p(a['P2'])} · vô hiệu nếu đóng cửa {fail_}vượt "
                 f"{_p(pl['invalid_if_close_beyond'])}")
        if not pl.get("extension_ready"):
            obs = ", ".join(_p(x) for x in pl.get("obstacles") or []) or "không có"
            L.append({"INVALID": "  extension không còn áp dụng (setup đã vô hiệu)",
                      "CYCLE": f"  đã phá P1 gần nhưng chưa kéo extension: chu kỳ lớn chưa xác nhận (xem mục Chu kỳ, hoặc thiếu khung bối cảnh); cản gần phía trước: {obs}"}.get(pl.get("wait")) or
                     f"  chưa vẽ extension: chờ nến đóng cửa vượt P1 {_p(a['P1'])} ('phá rồi mới vẽ'); C1 chưa tái diễn nên chưa có mức mục tiêu hay RR nào từ extension")
            continue
        L.append(f"  vùng test lại {_p(z[0])} – {_p(z[1])} (P1 ± 0.5 ATR) · extension của chu kỳ: "
                 + " · ".join(f"{float(k) * 100:g}%: {_p(v)}" for k, v in pl["levels"].items()))
        if tname == "primary":
            continue
        for sname, label in (("wide", "dừng lỗ rộng"), ("tight", "dừng lỗ chặt")):
            pp = pl["plans"][sname]
            cells = []
            for r in pp["rows"]:
                if not r["beyond_entry"]:
                    cells.append(f"{r['level'] * 100:g}%: đã qua")
                else:
                    cells.append(f"{r['level'] * 100:g}%: RR {r['rr']:.2f}" + ("" if r["usable"] else " (BỎ, < 1)"))
            tp1 = pp["tp1"]["level"] if pp["tp1"] else None
            tp2 = pp["tp2"]["level"] if pp["tp2"] else None
            atrs = pl["stops_atr"][sname]
            L.append(f"  {label} {_p(pl['stops'][sname])} (cách điểm vào tham chiếu {_p(pl['entry_ref'])}: "
                     f"{abs(pl['stops'][sname] - pl['entry_ref']) / pl['entry_ref']:.2%} = {atrs:.2f} ATR"
                     + ("; NHỎ HƠN 1 ATR, dễ bị quét bởi nhiễu" if atrs < 1.0 else "") + "): " + " · ".join(cells)
                     + (f" → TP1 {tp1 * 100:g}%" + (f", TP2 {tp2 * 100:g}%" if tp2 else "") if tp1
                        else " → giá đã qua hết mức của chu kỳ: chốt theo cản" if pp.get("all_passed")
                        else " → KÈO CHƯA ĐẠT CHUẨN (không mục tiêu nào đạt RR ≥ 1)"))
        path = {k: v for k, v in pl["levels_in_path"].items() if v}
        if path:
            L.append("  cản (điểm xoay thang chính) nằm giữa điểm vào và mục tiêu, cân nhắc chốt một phần trước cản: "
                     + " · ".join(f"tới {float(k) * 100:g}%: " + ", ".join(_p(o['price']) for o in v) for k, v in path.items()))
    pc = res.get("plan_check")
    if pc:
        L.append("")
        L.append(f"== Kiểm tra kế hoạch: vào {_p(pc['entry'])} · dừng lỗ {_p(pc['stop'])} (cách {pc['stop_pct']:.2%}) ==")
        for w in pc["warnings"]:
            L.append(f"  CẢNH BÁO: {w}")
        tg = pc.get("targets")
        if pc.get("extension_note"):
            L.append(f"  {pc['extension_note']}")
            for key, label in (("c1_end_target", "điểm cuối C1"), ("obstacle_target", "đỉnh/đáy cũ gần nhất")):
                t_ = pc.get(key)
                if t_:
                    L.append(f"  mục tiêu tạm theo cản: {label} = {_p(t_['price'])} · {_rr_s(t_)}" + ("" if t_["usable"] else " (< 1: kèo chưa đạt chuẩn)"))
        if tg:
            for r in tg["rows"]:
                L.append(f"  mục tiêu {r['level'] * 100:g}% = {_p(r['price'])}{' (đã đạt trước đó)' if r['level'] in (pc.get('reached') or []) else ''}: "
                         + ("đã qua điểm vào" if not r["beyond_entry"] else _rr_s(r) + ("" if r["usable"] else " → BỎ (RR < 1)")))
            L.append("  kết luận mục tiêu: " + (f"TP1 {tg['tp1']['level'] * 100:g}%" + (f", TP2 {tg['tp2']['level'] * 100:g}%" if tg["tp2"] else "")
                                                if tg["tp1"] else "không còn mức extension phía trước, chốt theo cản" if tg.get("all_passed") else "KÈO CHƯA ĐẠT CHUẨN (RR tối đa " + (f"{tg['best_rr']:.2f}" if tg["best_rr"] else "n/a") + ")"))
        if pc.get("size"):
            s = pc["size"]
            L.append(f"  khối lượng (giá trị danh nghĩa): {s['notional']:,.2f}"
                     + (" (đã chặn trần % vốn)" if s["capped"] else "" if p_.get("max_pct_equity") else " (không đặt trần % vốn)")
                     + f" · mất nếu dính dừng lỗ: {s['loss_if_stopped']:,.2f}" + (" (đã gồm phí)" if s.get("cost_pct") else "")
                     + (" · FX: đổi ra lot theo sàn và kiểm tra ký quỹ, xem chart-risk-plan"
                        if ac.get("profile") == "fx" and (res.get("costs") or {}).get("kind") != "gold" else ""))
        lt = pc.get("lots")
        if lt:
            L.append("  " + lot_text(lt))
    if res["flags"]:
        L.append("")
        L.append("== Cờ và giả định ==")
        for f in res["flags"]:
            L.append(f"- {f}")
    L.append("")
    L.append(f"Tham số [ADD] đã dùng (hồ sơ {ac.get('profile', 'crypto')}): thang chi tiết {float(p_.get('swing_detail_mult', 3)):g}×ATR, "
             f"thang chính {float(p_.get('swing_primary_mult', 5)):g}×ATR, "
             + (f"EMA phẳng <{float(p_['flat_atr']):g} ATR/{p_.get('flat_lookback', 20)} nến" if p_.get("flat_atr") is not None
                else f"EMA phẳng <{float(p_.get('flat_pct', 1.0)):g}%/{p_.get('flat_lookback', 20)} nến")
             + f", quá xa EMA > {float(p_.get('extended_ema89_atr', 6)):g} ATR (EMA89) hoặc > {float(p_.get('extended_ema34_atr', 4)):g} ATR (EMA34), "
             f"dung sai test lại {float(p_.get('retest_tol_atr', 0.5)):g} ATR, đệm dừng lỗ {float(p_.get('stop_buffer_atr', 0.25)):g} ATR, "
             + (f"trần {float(p_['max_pct_equity']):.0%} vốn/lệnh" if p_.get("max_pct_equity") else "không đặt trần % vốn/lệnh")
             + (f", RR {cost_text(res['costs'])}" if res.get("costs") else "")
             + ". Kế hoạch minh họa, không phải lời khuyên đầu tư.")
    return "\n".join(L)


# ---------------------------------------------------------------- tự kiểm tra

def _close(a: float, b: float, tol: float) -> bool:
    return abs(a - b) <= tol


def _path(points: Sequence[Tuple[int, float]]) -> List[float]:
    """Dựng chuỗi giá nội suy tuyến tính qua các điểm (chỉ số, giá); dùng cho test cấu trúc."""
    out: List[float] = []
    for (i0, p0), (i1, p1) in zip(points, points[1:]):
        for k in range(i0, i1):
            out.append(p0 + (p1 - p0) * (k - i0) / (i1 - i0))
    out.append(points[-1][1])
    return out


def _fixture(name: str, case: str = "btc-two-scale-structure-real-data") -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(here, "..", "evals", case, "files", name)


def selftest() -> int:
    fails = 0

    def check(name: str, ok: bool, detail: str = "") -> None:
        nonlocal fails
        print(("OK   " if ok else "FAIL ") + name + (" | " + detail if detail else ""))
        if not ok:
            fails += 1

    # 1. Độ hồi: BTCUSDT H1 (tài liệu tr.4-5): C1 10012.28 -> 8965.60, C2 hồi 9365.43 => 38.2%
    d = retracement_depth(10012.28, 8965.60, 9365.43)
    check("depth BTC H1 = 38.2%", _close(d, 0.382, 0.001), f"{d:.4f}")
    check("class BTC H1 = SHALLOW", classify_depth(d) == "SHALLOW")
    # 2. ETHUSDT D1 (tr.6): C1 tăng 595.18 -> 843.10, C2 giảm về 719.14 => 50%
    d2 = retracement_depth(595.18, 843.10, 719.14)
    check("depth ETH D1 = 50%", _close(d2, 0.5, 0.001), f"{d2:.4f}")
    # 3. ADAUSDT (tr.7): nhãn 0.786 kéo từ 0.37407672 tới 0.28850815 => 0.30682
    pr = fib_retracement_price(0.37407672, 0.28850815, 0.786)
    check("ADA label 0.786 = 0.30682", _close(pr, 0.30681982, 0.00001), f"{pr:.8f}")
    check("label 0.618 drawn with trend => depth 38.2%", _close(label_to_depth(0.618), 0.382, 1e-9))
    # 4. Extension NULSBTC (tr.67): P2 = 0.0002933, AB = 0.0000729
    e = fib_extension(0.00029, 0.0003629, 0.0002933, (0.618, 1.0, 1.618, 2.618))
    check("NULS 1.0 = 0.0003662", _close(e[1.0], 0.0003662, 1e-7), f"{e[1.0]:.7f}")
    check("NULS 1.618 = 0.00041125", _close(e[1.618], 0.00041125, 1e-7), f"{e[1.618]:.8f}")
    check("NULS 2.618 = 0.00048414", _close(e[2.618], 0.00048414, 2e-7), f"{e[2.618]:.8f}")
    # 5. Extension ONTBTC (tr.31): P2 = 0.0008156, AB = 0.0001811
    o = fib_extension(0.0007000, 0.0008811, 0.0008156, (0.618, 1.0, 1.618, 2.618))
    check("ONT 0.618 = 0.0009275", _close(o[0.618], 0.0009275, 2e-7), f"{o[0.618]:.7f}")
    check("ONT 1.618 = 0.0011086", _close(o[1.618], 0.0011086, 2e-7), f"{o[1.618]:.7f}")
    check("ONT 2.618 = 0.0012897", _close(o[2.618], 0.0012897, 2e-7), f"{o[2.618]:.7f}")
    # 6. Ví dụ tổng hợp trong skill chart-fib-extension
    s = fib_extension(100, 140, 120, (0.618, 1.0, 1.618, 2.618))
    check("synthetic 1.618 = 184.72", _close(s[1.618], 184.72, 0.001), f"{s[1.618]:.3f}")
    check("synthetic 2.618 = 224.72", _close(s[2.618], 224.72, 0.001), f"{s[2.618]:.3f}")
    check("extension_ready after close 143 > 140", extension_ready(100, 140, 120, 143))
    check("extension not ready while close 138 < 140", not extension_ready(100, 140, 120, 138))
    rr1 = risk_reward(138, 118, s[1.0])
    rr2 = risk_reward(138, 118, s[1.618])
    check("RR to 160 = 1.10", _close(rr1, 1.1, 0.001), f"{rr1:.3f}")
    check("RR to 184.72 = 2.34", _close(rr2, 2.336, 0.001), f"{rr2:.3f}")
    # 7. Khối lượng (tr.59): dừng lỗ cách 10% thì vào 500$ thay vì 1000$
    p = position_size(10000, 50, 100, 90)
    check("size stop 10% = 500", _close(p["notional"], 500, 0.01) and not p["capped"], str(round(p["notional"], 2)))
    p = position_size(10000, 50, 100, 95)
    check("size stop 5% = 1000", _close(p["notional"], 1000, 0.01), str(round(p["notional"], 2)))
    p = position_size(10000, 50, 100, 99)
    check("size stop 1% capped at 1000", p["capped"] and _close(p["notional"], 1000, 0.01))
    p = position_size(10000, 50, 100, 88)
    check("size stop 12% ~ 416.67", _close(p["notional"], 416.67, 0.01), str(round(p["notional"], 2)))
    # 8. Bảng 10 lệnh (tr.58) và kỳ vọng
    table = {w: net for w, _l, net in ten_trade_table()}
    check("table 6 wins 4 losses = +400", table[6] == 400)
    check("table 9 wins 1 loss = +850", table[9] == 850)
    check("table 3 wins 7 losses = -50", table[3] == -50)
    check("table 0 wins = -500", table[0] == -500)
    check("expectancy p=0.6 RR=2 is +0.8R", _close(expectancy(0.6, 2.0), 0.8, 1e-9))
    check("breakeven RR=2 is 33.3%", _close(breakeven_winrate(2.0), 1 / 3, 1e-9))
    # 9. EMA, MACD, ATR cơ bản
    seq = [float(x) for x in range(1, 101)]
    e10 = ema(seq, 10)
    check("EMA has a final value in range", e10[-1] is not None and 90 < e10[-1] < 100, f"{e10[-1]:.3f}")
    ln, sg, hs = macd(seq)
    check("MACD of a steady uptrend is positive", ln[-1] is not None and ln[-1] > 0)
    hi = [x + 1 for x in seq]
    lo = [x - 1 for x in seq]
    a = atr(hi, lo, seq, 14)
    # moi nen co true range = 2 (high - low = 2; |high - close truoc| = 2) nen ATR = 2
    check("ATR of a steady series equals 2", a[-1] is not None and _close(a[-1], 2.0, 0.01), f"{a[-1]:.3f}")
    # 10. ZigZag trên chuỗi răng cưa; phân kỳ trên dữ liệu dựng tay
    saw_h, saw_l = [], []
    price = 100.0
    for leg in range(4):
        direction = 1 if leg % 2 == 0 else -1
        for _ in range(10):
            price += direction * 2.0
            saw_h.append(price + 0.5)
            saw_l.append(price - 0.5)
    piv, tent = zigzag(saw_h, saw_l, 10.0)
    kinds = [k for _, _, k in piv]
    alt = all(kinds[i] != kinds[i + 1] for i in range(len(kinds) - 1))
    check("zigzag pivots alternate H/L", len(piv) >= 2 and alt, str(kinds))
    ser = [0.0] * 30
    ser[5], ser[15] = 2.0, 1.0
    dv = find_divergences([(5, 100.0, "H"), (15, 110.0, "H")], ser)
    check("bearish divergence detected", len(dv) == 1 and dv[0]["type"] == "bearish_divergence")
    ser2 = [0.0] * 30
    ser2[5], ser2[15] = -3.0, -1.0
    dv2 = find_divergences([(5, 100.0, "L"), (15, 90.0, "L")], ser2)
    check("bullish convergence detected", len(dv2) == 1 and dv2[0]["type"] == "bullish_convergence")
    # 11. trend_state trên chuỗi tăng bền vững
    up = [100.0 * (1.003 ** i) for i in range(300)]
    check("trend_state rising series = UP", trend_state(up)["state"] == "UP")
    dn = [100.0 * (0.997 ** i) for i in range(300)]
    check("trend_state falling series = DOWN", trend_state(dn)["state"] == "DOWN")
    flat = [100.0 + (0.5 if i % 2 else -0.5) for i in range(300)]
    check("trend_state flat series = UNCLEAR", trend_state(flat)["state"] == "UNCLEAR")

    # --- v1.1 ---
    # 12. Khoảng cách tới EMA và cờ "quá xa" (ngưỡng 4 ATR cho EMA34, 6 ATR cho EMA89)
    dd = distance_to_emas(100.0, 96.0, 94.01, 1.0)
    check("distance 4.0 / 5.99 ATR is not extended", dd is not None and not dd["extended"])
    dd = distance_to_emas(100.0, 95.9, 100.0, 1.0)
    check("distance EMA34 4.1 ATR is extended ABOVE", dd["extended"] and dd["ema34"] and dd["side"] == "ABOVE")
    dd = distance_to_emas(100.0, 100.0, 106.5, 1.0)
    check("distance EMA89 -6.5 ATR is extended BELOW", dd["extended"] and dd["ema89"] and dd["side"] == "BELOW")
    check("distance without ATR returns None", distance_to_emas(100.0, 99.0, 98.0, None) is None)
    check("relation below both", relation(90, 95, 100) == "BELOW_BOTH" and relation(97, 95, 100) == "BETWEEN")

    # 13. Chuỗi Dow: tăng, giảm, và điểm tạm thời làm đổi nhãn (đúng trường hợp BTCUSDT H4)
    up_p = [(0, 10.0, "L"), (5, 20.0, "H"), (10, 14.0, "L"), (15, 26.0, "H"), (20, 18.0, "L")]
    check("dow_sequence rising = UPTREND", dow_sequence(up_p, None)["label"] == "UPTREND")
    dn_p = [(0, 30.0, "H"), (5, 20.0, "L"), (10, 26.0, "H"), (15, 14.0, "L"), (20, 22.0, "H")]
    check("dow_sequence falling = DOWNTREND", dow_sequence(dn_p, None)["label"] == "DOWNTREND")
    mix = [(0, 60.0, "H"), (5, 40.0, "L"), (10, 51.0, "H"), (15, 45.0, "L"), (20, 48.0, "H")]
    sq = dow_sequence(mix, (25, 44.0, "L"))
    check("dow_sequence tentative lower low flips RANGE to DOWNTREND (provisional)",
          sq["label"] == "DOWNTREND" and sq["label_confirmed"] == "RANGE" and sq["provisional"])
    sq2 = dow_sequence(mix, (25, 47.0, "L"))
    check("dow_sequence ignores a tentative low that is still above the previous low (the leg may go on)",
          sq2["label"] == "RANGE" and not sq2["provisional"])
    downs = [(0, 100.0, "H"), (10, 60.0, "L"), (20, 80.0, "H"), (30, 40.0, "L"), (40, 70.0, "H")]
    check("dow_sequence confirmed LH+LL stays DOWNTREND with a higher tentative low",
          dow_sequence(downs, (50, 45.0, "L"))["label"] == "DOWNTREND")

    # 14. C1/C2 theo hướng xu thế
    pts = [(0, 100.0), (10, 60.0), (20, 80.0), (30, 70.0)]
    path = _path(pts)
    ls = leg_structure([(0, 100.0, "H"), (10, 60.0, "L"), (20, 80.0, "H")], (30, 70.0, "L"), path, path, path, "DOWN")
    check("legs DOWN: C1 100->60, C2 high 80, depth 50% SHALLOW",
          ls["state"] == "OK" and ls["c1"]["start"][1] == 100.0 and ls["c1"]["end"][1] == 60.0
          and _close(ls["depth_max"], 0.5, 1e-9) and ls["class"] == "SHALLOW" and not ls["broken_by_close"])
    check("legs DOWN: depth_now 25% and C2 peak confirmed", _close(ls["depth_now"], 0.25, 1e-9) and ls["c2"]["peak_confirmed"])
    path2 = _path(pts + [(40, 55.0)])
    ls2 = leg_structure([(0, 100.0, "H"), (10, 60.0, "L"), (20, 80.0, "H")], (40, 55.0, "L"), path2, path2, path2, "DOWN")
    bi = ls2["break_index"]
    check("legs DOWN: break by close found at first close below 60",
          ls2["broken_by_close"] and bi is not None and path2[bi] < 60.0 and path2[bi - 1] >= 60.0, f"bar {bi}")
    check("legs DOWN: C2 window ends at the break (depth stays 50%)", _close(ls2["depth_max"], 0.5, 1e-9))
    # lỗi cũ: nhịp gần nhất là nhịp hồi ngược xu thế phải là C2, không phải C1
    pts3 = [(0, 100.0), (10, 60.0), (20, 80.0), (30, 40.0), (40, 70.0), (50, 55.0)]
    p3 = _path(pts3)
    piv3 = [(0, 100.0, "H"), (10, 60.0, "L"), (20, 80.0, "H"), (30, 40.0, "L"), (40, 70.0, "H")]
    ls3 = leg_structure(piv3, (50, 55.0, "L"), p3, p3, p3, "DOWN")
    check("legs DOWN: last up-swing is C2, C1 is the prior down-leg 80->40",
          ls3["c1"]["start"][1] == 80.0 and ls3["c1"]["end"][1] == 40.0 and _close(ls3["depth_max"], 0.75, 1e-9)
          and ls3["class"] == "DEEP")
    pu = _path([(0, 50.0), (10, 90.0), (20, 70.0), (30, 85.0)])
    lu = leg_structure([(0, 50.0, "L"), (10, 90.0, "H"), (20, 70.0, "L")], (30, 85.0, "H"), pu, pu, pu, "UP")
    check("legs UP: C1 50->90, C2 low 70, depth 50%", lu["c1"]["end"][1] == 90.0 and _close(lu["depth_max"], 0.5, 1e-9)
          and _close(lu["depth_now"], 0.125, 1e-9))
    check("legs without direction", leg_structure(piv3, None, p3, p3, p3, None)["state"] == "NO_DIRECTION")
    # điểm hội tụ setup A: C1 90 -> 50 (bán), C2 lên 70 (50%), đáy cũ 70 đã bị thủng trước đó
    px = _path([(0, 80.0), (5, 70.0), (15, 90.0), (25, 50.0), (35, 70.0), (40, 65.0)])
    pv = [(5, 70.0, "L"), (15, 90.0, "H"), (25, 50.0, "L")]
    lg = {"detail": {"legs": leg_structure(pv, (35, 70.0, "H"), px, px, px, "DOWN")}}
    cf = confluence("SHORT", lg, {"close": px}, pv, 2.0)
    check("confluence SHORT: Fib 50% and broken old low -> 2/2", cf["score"] == 2 and cf["fib_ok"] and cf["level"] == 70.0, cf["text"])
    cf0 = confluence("SHORT", lg, {"close": px}, pv[1:], 2.0)
    check("confluence: no old level -> 1/2", cf0["score"] == 1 and cf0["level"] is None, cf0["text"])
    check("confluence: opposite side has no legs -> 0", confluence("LONG", lg, {"close": px}, pv, 2.0)["score"] == 0)
    # điểm cực trị tạm thời làm điểm cuối C1 khi giá đã bật >= 2 ATR (ATR phình sau cú sập, ngưỡng ZigZag chưa xác nhận đáy)
    p4 = _path([(0, 100.0), (30, 40.0), (40, 52.0), (50, 46.0)])
    piv4 = [(0, 100.0, "H")]
    lt = leg_structure(piv4, (30, 40.0, "L"), p4, p4, p4, "DOWN", 5.0, 2.0)
    check("legs DOWN: tentative low becomes the C1 end once price bounced >= 2 ATR (provisional)",
          lt["state"] == "OK" and lt["c1_end_provisional"] and lt["c1"]["end"][1] == 40.0
          and _close(lt["depth_max"], 0.2, 1e-9) and not lt["c2"]["peak_confirmed"])
    lt2 = leg_structure(piv4, (30, 40.0, "L"), p4, p4, p4, "DOWN", 7.0, 2.0)
    check("legs DOWN: a bounce smaller than 2 ATR leaves the leg in progress (no C1 yet)", lt2["state"] == "NO_C1")
    check("legs: tentative end is not used when no ATR is given", leg_structure(piv4, (30, 40.0, "L"), p4, p4, p4, "DOWN")["state"] == "NO_C1")
    check("scale_robustness picks the more cautious class",
          scale_robustness({"primary": "SHALLOW", "detail": "DEEP"}) == {"robust": False, "class_used": "DEEP"})

    # 15. Lọc mục tiêu theo RR: mức 100% có RR < 1 thì bị bỏ (BTCUSDT 2026-12-15, bán)
    lv = fib_extension(51100.24, 45649.23, 48745.12, (1.0, 1.618, 2.618))
    pt = pick_targets(lv, 45649.23, 48970.12, 1.0)
    rows = {r["level"]: r for r in pt["rows"]}
    check("pick_targets drops 100% level with RR 0.71", not rows[1.0]["usable"] and _close(rows[1.0]["rr"], 0.709, 0.005),
          f"{rows[1.0]['rr']:.3f}")
    check("pick_targets: TP1 = 161.8%, TP2 = 261.8%", pt["tp1"]["level"] == 1.618 and pt["tp2"]["level"] == 2.618
          and pt["verdict"] == "OK")
    pt2 = pick_targets({1.0: 101.0, 1.618: 100.8, 2.618: 100.5}, 100.0, 90.0, 1.0)
    check("pick_targets: no level reaches RR 1 -> KE_CHUA_DAT_CHUAN", pt2["verdict"] == "KE_CHUA_DAT_CHUAN" and pt2["tp1"] is None)
    pt3 = pick_targets({1.0: 99.0, 1.618: 120.0}, 100.0, 90.0, 1.0)
    check("pick_targets: level behind the entry is not usable", not pt3["rows"][0]["beyond_entry"] and pt3["tp1"]["level"] == 1.618)
    lc = {1.0: 90.0, 1.618: 80.0, 2.618: 70.0}                      # mức của chu kỳ giảm
    pt4 = pick_targets(lc, 75.0, 78.0, 1.0)
    check("pick_targets: 100% và 161.8% đã qua, 261.8% còn phía trước và đạt RR -> TP1 = 261.8% (không lặp ở TP2)",
          pt4["tp1"]["level"] == 2.618 and pt4["tp2"] is None and pt4["verdict"] == "OK" and not pt4["all_passed"])
    pt5 = pick_targets(lc, 65.0, 68.0, 1.0)
    check("pick_targets: cả ba mức đã qua -> all_passed, không có TP", pt5["all_passed"] and pt5["tp1"] is None)
    out_x = _check_plan({"entry": 65.0, "stop": 68.0},
                        {"plan": {"extension_ready": True, "levels": lc, "obstacles": [60.0], "anchors": {"P1": 66.0}},
                         "status": {"state": "BROKEN"}},
                        {"state": "OK", "direction": "DOWN"}, {"reached": [1.0, 1.618, 2.618], "frame": "H4"})
    check("kiểm tra kế hoạch khi đã qua hết mức chu kỳ: nói rõ và lấy cản gần nhất phía trước (60, RR 1.67)",
          "đi qua hết" in out_x["extension_note"] and out_x["obstacle_target"]["price"] == 60.0
          and _close(out_x["obstacle_target"]["rr"], 5.0 / 3.0, 0.001) and out_x["obstacle_target"]["usable"])

    # 16. Setup A (vùng giá trị EMA): TRIGGER, WAIT_PULLBACK, PULLED_BACK
    flat_e = [100.0] * 6
    c_trig = [101.0, 102.0, 99.0, 101.0]
    sa = setup_a_state([x + 0.5 for x in c_trig], [x - 0.5 for x in c_trig], c_trig, flat_e[:4], flat_e[:4], "LONG")
    check("setup A LONG TRIGGER after a close below then back above", sa["state"] == "TRIGGER")
    c_wait = [101.0, 102.0, 101.0, 101.5]
    sa = setup_a_state([x + 0.5 for x in c_wait], [x - 0.5 for x in c_wait], c_wait, flat_e[:4], flat_e[:4], "LONG")
    check("setup A LONG WAIT_PULLBACK when staying above", sa["state"] == "WAIT_PULLBACK" and sa["bars_on_trend_side"] == 4)
    c_pb = [101.0, 99.0, 98.0]
    sa = setup_a_state([x + 0.5 for x in c_pb], [x - 0.5 for x in c_pb], c_pb, flat_e[:3], flat_e[:3], "LONG")
    check("setup A LONG PULLED_BACK keeps the pullback low", sa["state"] == "PULLED_BACK" and _close(sa["pullback_extreme"], 97.5, 1e-9))
    c_sh = [99.0, 99.5, 98.0]
    sa = setup_a_state([x + 0.5 for x in c_sh], [x - 0.5 for x in c_sh], c_sh, flat_e[:3], flat_e[:3], "SHORT")
    check("setup A SHORT WAIT_PULLBACK when below both EMAs", sa["state"] == "WAIT_PULLBACK")

    # 16b. Setup A vô hiệu khi nhịp hồi đóng cửa vượt swing gần nhất trước nó (v1.6.2)
    def _a(closes, side, pivots):
        return setup_a_state([x + 0.5 for x in closes], [x - 0.5 for x in closes], closes, flat_e[:len(closes)], flat_e[:len(closes)],
                             side, pivots)
    low97 = [(0, 97.0, "L")]
    sa = _a([101.0, 102.0, 99.0, 98.0, 96.5], "LONG", low97)
    check("setup A LONG: nhịp hồi đóng cửa 96.5 dưới đáy swing 97 trước nó => INVALID kèm mốc",
          sa["state"] == "INVALID" and sa["invalid_level"] == 97.0 and "cấu trúc" in sa["reason"])
    sa = _a([101.0, 102.0, 99.0, 98.0, 97.5], "LONG", low97)
    check("setup A LONG: còn trên đáy swing thì PULLED_BACK và nêu mốc hủy", sa["state"] == "PULLED_BACK" and sa["invalid_level"] == 97.0)
    check("setup A LONG: đã đóng cửa dưới đáy swing trong nhịp hồi thì nến bật lên không còn là TRIGGER",
          _a([101.0, 102.0, 99.0, 96.5, 101.0], "LONG", low97)["state"] == "INVALID"
          and _a([101.0, 102.0, 99.0, 98.0, 101.0], "LONG", low97)["state"] == "TRIGGER")
    sa = _a([101.0, 102.0, 99.0, 99.2, 98.2], "LONG", low97 + [(3, 98.7, "L")])
    check("setup A: đáy hình thành bên trong nhịp hồi không làm mốc (mốc vẫn là 97)",
          sa["state"] == "PULLED_BACK" and sa["invalid_level"] == 97.0)
    check("setup A SHORT (gương): đóng cửa trên đỉnh swing 103 => INVALID; không truyền điểm xoay thì không xét",
          _a([99.0, 98.0, 101.0, 103.5], "SHORT", [(0, 103.0, "H")])["state"] == "INVALID"
          and _a([99.0, 98.0, 101.0, 103.5], "SHORT", None)["state"] == "PULLED_BACK")

    # 16c. Phá hụt (v1.6.2): đóng cửa lùi quá vùng test lại thì hủy; còn trong vùng là test lại; phá lại là lần phá mới
    def _b(closes, down=False):
        p1, p2 = 100.0, (110.0 if down else 90.0)
        legs = {"state": "OK", "direction": "DOWN" if down else "UP", "c1": {"start": (0, 0.0), "end": (0, p1)},
                "c2": {"extreme": (0, p2)}, "broken_by_close": True, "break_index": 1, "c2_exceeds_c1": False}
        return setup_b_state(legs, [x + 0.5 for x in closes], [x - 0.5 for x in closes], closes, 2.0)   # vùng 99 - 101
    check("phá hụt: đã phá 101.5 rồi đóng cửa 98.5 dưới vùng => INVALID, kể cả khi sau đó giá về lại trong vùng",
          _b([95.0, 101.5, 98.5, 99.8])["state"] == "INVALID" and _b([95.0, 101.5, 98.5, 99.8])["reason"].startswith("phá hụt"))
    check("đóng cửa dưới P1 nhưng còn trong vùng test lại thì chưa hủy (RETEST_IN_ZONE), đóng lại trên P1 là TRIGGER",
          _b([95.0, 101.5, 99.2, 99.3])["state"] == "RETEST_IN_ZONE" and _b([95.0, 101.5, 99.2, 100.5])["state"] == "TRIGGER")
    rb = _b([95.0, 101.5, 98.5, 99.5, 102.5])
    check("phá lại sau khi hụt tính là lần phá mới: BROKEN, 0 nến từ lần phá", rb["state"] == "BROKEN" and rb["bars_since_break"] == 0)
    check("đóng cửa vượt P2 vẫn là INVALID như trước; chiều bán đối xứng",
          "P2" in _b([95.0, 101.5, 89.0])["reason"] and _b([105.0, 98.5, 101.5, 100.5], down=True)["state"] == "INVALID"
          and _b([105.0, 98.5, 100.8, 99.0], down=True)["state"] == "TRIGGER")

    # 16c2. Người dùng (28/12/2026): C2 hồi từ 80% quãng C1 thì Down đó không có giá trị
    def _deep(depth, broken=True):
        legs = {"state": "OK", "direction": "UP", "c1": {"start": (0, 0.0), "end": (0, 100.0)}, "c2": {"extreme": (0, 100.0 - 100.0 * depth)},
                "broken_by_close": broken, "break_index": 1, "c2_exceeds_c1": depth >= 1.0, "depth_max": depth}
        return setup_b_state(legs, [101.5, 102.5], [100.5, 101.5], [101.0, 102.0], 2.0)
    check("C2 hồi 79.9% chưa hỏng; từ 80% thì Down INVALID kèm độ hồi, kể cả khi đã phá lại điểm cuối C1",
          _deep(0.799)["state"] != "INVALID" and _deep(0.80)["state"] == "INVALID" and _deep(0.80)["deep"] == 0.80
          and "80%" in _deep(0.80)["reason"] and "Down này không còn giá trị" in _deep(1.05)["reason"])
    check("C2 hồi 85% chưa phá điểm cuối C1 cũng INVALID, không chờ phá", _deep(0.85, broken=False)["state"] == "INVALID")

    # 16d. Phí và spread (v1.6.2): RR và khối lượng tính sau phí
    check("RR sau phí: vào 100, dừng 99, đích 101, phí 0.2 => 0.67 thay vì 1.00", _close(risk_reward(100, 99, 101, 0.2), 0.8 / 1.2, 1e-9))
    pc_ = pick_targets({1.0: 101.0, 1.618: 103.0}, 100.0, 99.0, 1.0, 0.2)
    check("pick_targets lọc theo RR sau phí: mức 100% rớt, TP1 = 161.8% RR 2.33 (trước phí 3.00)",
          pc_["tp1"]["level"] == 1.618 and not pc_["rows"][0]["usable"] and _close(pc_["tp1"]["rr"], 2.8 / 1.2, 1e-9)
          and _close(pc_["tp1"]["rr_gross"], 3.0, 1e-9))
    ps_ = position_size(10000, 50, 100.0, 99.0, None, 0.2)
    check("khối lượng gồm phí: 50 / (1% + 0.2%) = 4,167, mất đúng 50 khi dính dừng lỗ",
          _close(ps_["notional"], 4166.67, 0.01) and _close(ps_["loss_if_stopped"], 50.0, 1e-9))
    check("phí quy ra giá: 0.1%/chiều tại 100 = 0.2; 2 pip cặp JPY = 0.02; pip của EUR/USD = 0.0001",
          _close(trade_cost(100.0, 0.1), 0.2, 1e-9) and _close(trade_cost(162.0, 0.0, 2.0, pip_size("USDJPY")), 0.02, 1e-9)
          and pip_size("EUR/USD") == 0.0001)

    # 16e. Loại tài sản và cảnh báo mã chưa hiệu chỉnh (v1.6.2)
    check("asset_kind: mã crypto, kể cả dạng BINANCE:BTCUSDT.P, BTC, SOLUSD, SPXUSDT",
          all(asset_kind(s) == "crypto" for s in ("BTCUSDT", "ETHBTC", "EURUSDT", "LINKUSDT", "BINANCE:BTCUSDT.P", "BTC", "SOLUSD",
                                                  "SPXUSDT", "1000PEPEUSDT")))
    check("asset_kind: hợp đồng vàng (XAUUSDT, PAXGUSDT), bạc, chỉ số, cổ phiếu, mã trống là 'other'; cặp tiền là fx",
          all(asset_kind(s) == "other" for s in ("XAUUSDT", "PAXGUSDT", "XAGUSD", "US30", "SPX", "VNINDEX", "FPT", "AAPL", "?", ""))
          and asset_kind("USDJPY") == asset_kind("EUR/USD") == "fx")
    check("XAUUSD và các cách ghi của sàn là vàng (gold); XAUUSDT, PAXGUSDT, XAGUSD, XAUEUR, GOLD không phải",
          all(is_gold(s) and asset_kind(s) == "gold" and detect_asset_class(s)[0] == "gold"
              for s in ("XAUUSD", "xauusd", "OANDA:XAUUSD", "XAU/USD", "XAUUSDm", "XAUUSD.r", "XAUUSD#"))
          and not any(is_gold(s) for s in ("XAUUSDT", "BINANCE:XAUUSDT.P", "PAXGUSDT", "XAGUSD", "XAUEUR", "GOLD", "EURUSD")))

    # 17. Nạp CSV: nến chưa đóng bị bỏ; --drop-last
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        fp = os.path.join(td, "x.csv")
        with open(fp, "w", encoding="utf-8", newline="") as fh:
            fh.write("time,open,high,low,close,volume,closed\n"
                     "1788667200000,1,2,0.5,1.5,10,1\n1788681600000,1.5,2.5,1,2,10,1\n1788696000000,2,3,1.5,2.5,10,0\n")
        b = closed_only(load_ohlcv(fp))
        check("load_ohlcv drops the open candle via closed column", len(b["close"]) == 2 and b["dropped_open_bars"] == 1)
        check("bar_seconds from timestamps = 4h (frame H4)", frame_label(bar_seconds(b)) == "H4")
        fp2 = os.path.join(td, "y.csv")
        with open(fp2, "w", encoding="utf-8", newline="") as fh:
            fh.write("Time,Open,High,Low,Close\n2026-12-15T00:00:00Z,1,2,0.5,1.5\n2026-12-15T04:00:00Z,1.5,2.5,1,2\n")
        b2 = load_ohlcv(fp2, drop_last=True)
        check("load_ohlcv --drop-last without a closed column", closed_only(b2)["dropped_open_bars"] == 1 and not b2["has_closed_col"])

    # 17b. Chiều tăng (đối xứng với bản bán), quá ít nến, CSV không có cột time
    def _synth(points):
        c = _path(points)
        return {"time": [None] * len(c), "open": c[:], "high": [x + 1.0 for x in c], "low": [x - 1.0 for x in c],
                "close": c, "volume": [1.0] * len(c), "closed": [True] * len(c), "has_time": False,
                "has_closed_col": False, "path": "synthetic", "skipped_rows": 0, "bad_ohlc_rows": 0,
                "dropped_open_bars": 0}

    up_bars = _synth([(0, 100), (40, 160), (60, 130), (100, 200), (120, 170), (160, 260), (175, 235), (185, 262), (190, 270)])
    ru = analyze(up_bars, None, None, "SYNTH-UP", "margin", 0.0)
    lu_ = ru["frames"]["primary"]["scales"]["detail"]["legs"]
    bu = ru["setups"]["B"]["detail"]
    check("synthetic uptrend: EMA UP, bias LONG_ONLY, EMA and Dow agree",
          ru["bias"]["bias"] == "LONG_ONLY" and ru["frames"]["primary"]["alignment"] == "AGREE")
    check("synthetic uptrend: C1 is an UP leg, depth SHALLOW, broken above P1 by a close",
          lu_["direction"] == "UP" and lu_["class"] == "SHALLOW" and lu_["broken_by_close"] and bu["status"]["state"] == "BROKEN")
    pl_ = bu["plan"]
    check("long setup B: stops sit below the entry reference, wide below P2 (mirror of the short case)",
          pl_["stops"]["wide"] < pl_["anchors"]["P2"] < pl_["stops"]["tight"] < pl_["entry_ref"])
    rg = analyze(up_bars, None, None, "US30", "margin", 0.0)
    check("mã chưa nhận ra (US30): có cờ chưa hiệu chỉnh đứng đầu, không đoán phí, báo cáo nói chưa trừ phí",
          "CHƯA được hiệu chỉnh" in rg["flags"][0] and rg["costs"]["fee_pct_side"] == 0.0 and rg["costs"]["kind"] == "other"
          and "CHƯA trừ phí/spread" in format_report(rg))
    rgc = analyze(up_bars, None, None, "US30", "margin", 0.0, asset_class="crypto")
    check("người dùng nói rõ asset_class thì không cảnh báo, phí theo loại đã chọn; phí crypto mặc định 0.1%/chiều",
          rgc["costs"]["fee_pct_side"] == 0.1 and not any("CHƯA được hiệu chỉnh" in f for f in rgc["flags"])
          and analyze(up_bars, None, None, "BTCUSDT", "margin", 0.0)["costs"]["fee_pct_side"] == 0.1
          and "đã trừ phí 0.1%/chiều (giả định)" in format_report(rgc) and PARAMS["fee_pct_side"] == 0.0)

    # 16f. Vàng XAUUSD (v1.11): hồ sơ gold, phí, nguồn giá, lot
    check("pip vàng = 0.10 USD/oz nên spread 3 pip = 0.30 USD", pip_size("XAUUSD") == 0.1
          and _close(trade_cost(3600.0, 0.0, 3.0, pip_size("XAUUSD")), 0.3, 1e-9))
    lt1 = gold_lot_size(50, 3600.0, 3565.0, 0.36)
    lt2 = gold_lot_size(50, 3600.0, 3474.0, 0.36)
    lt3 = gold_lot_size(500, 3600.0, 3590.0, 0.36)
    check("lot: mức lỗ 50, dừng lỗ 35 USD -> 0.01 lot (1 oz), mất 35.36; dừng lỗ xa tối đa cho lot tối thiểu 49.64 USD",
          lt1["fits"] and lt1["lots"] == 0.01 and _close(lt1["loss_if_stopped"], 35.36, 1e-9) and _close(lt1["max_stop"], 49.64, 1e-9)
          and "0.01 lot = 1 oz" in lot_text(lt1))
    check("lot: dừng lỗ 126 USD -> lot tối thiểu mất 126.36 > 50, báo không đủ",
          not lt2["fits"] and lt2["lots"] == 0.0 and _close(lt2["min_lot_loss"], 126.36, 1e-9) and "KHÔNG ĐỦ cho lot tối thiểu" in lot_text(lt2))
    check("lot: làm tròn xuống bước 0.01 (mức lỗ 500, dừng lỗ 10 USD -> 0.48 lot, mất 497.28)",
          lt3["lots"] == 0.48 and _close(lt3["loss_if_stopped"], 497.28, 1e-9))
    check("lot: đúng 1 oz không bị sai số làm tròn xuống 0; trần vốn chặn thì nói là do trần",
          gold_lot_size(35.36, 3600.0, 3565.0, 0.36)["lots"] == 0.01
          and "trần % vốn" in lot_text(gold_lot_size(50, 3600.0, 3565.0, 0.36, notional=1800.0)))
    try:
        gold_lot_size(50, 3600.0, 3600.0, 0.0)
        check("lot: dừng lỗ trùng giá vào thì báo lỗi", False)
    except ValueError:
        check("lot: dừng lỗ trùng giá vào thì báo lỗi", True)
    gp = {"entry": 270.0, "stop": 260.0, "equity": 10000.0, "risk": 50.0}
    rx = analyze(up_bars, None, None, "XAUUSD", "margin", 0.0, gp)
    tx = format_report(rx)
    check("XAUUSD: hồ sơ gold, phí 0.005%/chiều, không cờ 'chưa hiệu chỉnh', không trần vốn, cờ đầu nói CSV không ghi nguồn",
          rx["asset_class"]["profile"] == "gold" and rx["costs"]["kind"] == "gold" and rx["costs"]["fee_pct_side"] == 0.005
          and rx["params"]["flat_atr"] == GOLD_FLAT_ATR and rx["params"]["max_pct_equity"] is None
          and not any("CHƯA được hiệu chỉnh" in f for f in rx["flags"]) and "không ghi nguồn" in rx["flags"][0]
          and "USD/oz" in rx["costs"]["text"] and any(f.startswith("Hồ sơ vàng") for f in rx["flags"])
          and PARAMS["max_pct_equity"] == 0.10 and PARAMS["flat_atr"] is None)
    check("XAUUSD có mức lỗ: kiểm tra kế hoạch có lot (0.04 lot, mất 40.11) và báo cáo nêu trần dừng lỗ của lot tối thiểu",
          rx["plan_check"]["lots"]["lots"] == 0.04 and _close(rx["plan_check"]["lots"]["loss_if_stopped"], 40.108, 0.001)
          and _close(rx["gold_min_lot"]["max_stop"], 50.0 - rx["costs"]["usd_per_oz"], 1e-9)
          and "lot XAUUSD: 0.04 lot = 4 oz" in tx and "lot XAUUSD: 1 lot = 100 oz" in tx and "đổi ra lot theo sàn" not in tx)
    rx_n = analyze(up_bars, None, None, "XAUUSD", "margin", 0.0, {"entry": 270.0, "stop": 260.0, "equity": None, "risk": None})
    check("không truyền mức lỗ thì không có lot", "lots" not in rx_n["plan_check"] and "gold_min_lot" not in rx_n)
    src_bars = dict(up_bars, source="binance-index-XAUUSDT")
    ry = analyze(src_bars, None, None, "XAUUSD", "margin", 0.0)
    check("CSV có nguồn chỉ số: ghi data_source, cờ đầu nói đây là giá chỉ số không phải giá sàn, báo cáo có dòng nguồn giá",
          ry["data_source"]["id"] == "binance-index-XAUUSDT" and "GIÁ CHỈ SỐ" in ry["flags"][0]
          and "nguồn giá: chỉ số Binance XAUUSDT (không phải giá sàn)" in format_report(ry) and "data_source" not in rx)
    check("ép hồ sơ khác cho XAUUSD: tham số theo hồ sơ nhưng phí vẫn là phí vàng; mã lạ chọn gold thì dùng phí và lot vàng",
          all(analyze(up_bars, None, None, "XAUUSD", "margin", 0.0, asset_class=a_)["costs"]["fee_pct_side"] == 0.005 for a_ in ("fx", "crypto"))
          and analyze(up_bars, None, None, "GOLD", "margin", 0.0, asset_class="gold")["costs"]["kind"] == "gold")
    wg = analyze(up_bars, None, None, "XAUUSD", "margin", 0.0, overrides={"spread_pips": 3.0, "fee_pct_side": 0.0})
    check("XAUUSD đặt spread thật 3 pip: phí 0.30 USD/oz và ghi là do bạn đặt",
          _close(wg["costs"]["usd_per_oz"], 0.3, 1e-9) and "spread 3 pip" in wg["costs"]["text"] and "bạn đặt" in wg["costs"]["text"])
    try:
        analyze(_synth([(0, 100), (10, 110)]), None, None, "S", "spot", 0.0)
        check("analyze rejects fewer than 30 closed bars", False)
    except ValueError:
        check("analyze rejects fewer than 30 closed bars", True)
    with tempfile.TemporaryDirectory() as td:
        fp3 = os.path.join(td, "n.csv")
        with open(fp3, "w", newline="", encoding="utf-8") as fh:
            fh.write("open,high,low,close\n")
            for o_, h_, l_, c_ in zip(up_bars["open"], up_bars["high"], up_bars["low"], up_bars["close"]):
                fh.write(f"{o_},{h_},{l_},{c_}\n")
        rn = analyze(closed_only(load_ohlcv(fp3)), None, None, "NOTIME", "spot", 0.0)
        check("CSV without a time column still analyses and says the end time is unknown",
              rn["data_until"] is None and "không rõ" in format_report(rn) and rn["bias"]["bias"] == "LONG_ONLY")

    # 18. Hồi quy trên dữ liệu thật: BTCUSDT H4 và H1, nến đã đóng đến 2026-12-15 (Binance, đã lưu sẵn)
    f4, f1, fd = (_fixture("btcusdt_h4_2026-12-15.csv"), _fixture("btcusdt_h1_2026-12-15.csv"),
                  _fixture("btcusdt_d1_2026-12-15.csv"))
    if os.path.isfile(f4) and os.path.isfile(f1):
        ctx_bars = closed_only(load_ohlcv(fd)) if os.path.isfile(fd) else None
        res = analyze(closed_only(load_ohlcv(f4)), closed_only(load_ohlcv(f1)), ctx_bars, "BTCUSDT", "margin", 7.0)
        pr_, en_ = res["frames"]["primary"], res["frames"]["entry"]
        if ctx_bars is not None:
            cd = res["frames"]["context"]
            lc = cd["scales"]["primary"]["legs"]
            check("BTC D1 context: C1 = 87395.67 -> 40832.87 (-53%), provisional end after the crash inflated ATR",
                  lc["state"] == "OK" and _close(lc["c1"]["start"]["price"], 87395.67, 0.01)
                  and _close(lc["c1"]["end"]["price"], 40832.87, 0.01) and lc["c1_end_provisional"]
                  and _close(lc["c1"]["move_pct"], -0.533, 0.001), f"{lc['c1']['move_pct']:.3f}")
            check("BTC D1 context: C2 high 51100.24, depth 22.1% SHALLOW (weak buyers)",
                  _close(lc["c2"]["extreme"]["price"], 51100.24, 0.01) and _close(lc["depth_max"], 0.221, 0.002)
                  and lc["class"] == "SHALLOW", f"{lc['depth_max']:.3f}")
            check("BTC D1 context: price 6.2 ATR below EMA89 is flagged extended", cd["distance"]["extended"] and cd["distance"]["ema89"])
            check("BTC D1 agrees with H4 (both DOWN)", res["bias"]["context_agreement"] == "AGREE")
        check("BTC H4: EMA state DOWN and bias SHORT_ONLY (margin)", pr_["trend"]["state"] == "DOWN" and res["bias"]["bias"] == "SHORT_ONLY")
        check("BTC H4: Dow sequence at the primary scale is DOWNTREND, agreeing with EMA",
              pr_["scales"]["primary"]["sequence"]["label"] == "DOWNTREND" and pr_["alignment"] == "AGREE")
        lp = pr_["scales"]["primary"]["legs"]
        check("BTC H4 primary scale: C1 is a DOWN leg ending at the 40832.87 low, not the later bounce",
              lp["state"] == "OK" and lp["direction"] == "DOWN" and _close(lp["c1"]["end"]["price"], 40832.87, 0.01)
              and _close(lp["c2"]["extreme"]["price"], 51100.24, 0.01), str(lp["c1"]["end"]["price"]))
        check("BTC H4 primary scale: depth is SHALLOW and the C1 end is not yet broken by a close",
              lp["class"] == "SHALLOW" and not lp["broken_by_close"], f"{lp['depth_max']:.3f}")
        ld = pr_["scales"]["detail"]["legs"]
        check("BTC H4 detail scale: C1 51100.24->45649.23, C2 high 48745.12, DEEP, broken by close",
              ld["state"] == "OK" and _close(ld["c1"]["start"]["price"], 51100.24, 0.01)
              and _close(ld["c1"]["end"]["price"], 45649.23, 0.01) and _close(ld["c2"]["extreme"]["price"], 48745.12, 0.01)
              and ld["class"] == "DEEP" and ld["broken_by_close"], f"{ld['depth_max']:.3f}")
        check("BTC H4: the two scales disagree on the class; the cautious one (DEEP) is used",
              pr_["depth_robustness"]["robust"] is False and pr_["depth_robustness"]["class_used"] == "DEEP")
        check("BTC H4: no recent MACD divergence (old September/October ones are not reported)", pr_["divergences"] == [])
        bp = res["setups"]["B"]["primary"]
        check("BTC H4 primary scale setup B: WAIT_BREAK with no extension drawn yet",
              bp["status"]["state"] == "WAIT_BREAK" and "2.618" not in bp["plan"]["levels"])
        bd = res["setups"]["B"]["detail"]
        lvl = bd["plan"]["levels"]
        cy = res["cycle"]
        check("BTC 15/12: chu kỳ giảm trên D1 neo từ đỉnh 87,396 (21/9), P1 55,130, P2 64,603, đã phá ngày 3/12",
              cy["state"] == "CONFIRMED" and cy["frame"] == "D1" and cy["direction"] == "DOWN" and _close(cy["p0"]["price"], 87395.67, 0.01)
              and _close(cy["p1"]["price"], 55130.0, 0.01) and _close(cy["p2"]["price"], 64603.12, 0.01) and cy["break"]["t"].startswith("2026-12-03"))
        check("JSON của kế hoạch giữ cờ all_passed (hình và báo cáo đọc cờ này)",
              all("all_passed" in pp_ for pp_ in bd["plan"]["plans"].values()) and bd["plan"]["plans"]["wide"]["all_passed"] is False)
        check("BTC setup B: mục tiêu là extension của chu kỳ 100% 32337 / 161.8% 12397 (261.8% ra giá âm nên bỏ)",
              _close(lvl["1.0"], 32337.45, 0.5) and _close(lvl["1.618"], 12397.27, 0.5) and "2.618" not in lvl
              and bd["plan"]["extension_basis"] == "cycle" and bd["plan"]["plans"]["wide"]["tp1"]["level"] == 1.0)
        check("BTC H1: price 4.1 ATR below EMA34 is flagged as extended", en_["distance"]["extended"] and en_["distance"]["side"] == "BELOW")
        check("BTC setup A (SHORT) at H1: WAIT_PULLBACK, since price has stayed below both EMAs",
              res["setups"]["A"]["state"] == "WAIT_PULLBACK" and res["bias"]["entry_agreement"] == "AGREE")
        txt = format_report(res)
        check("format_report renders the key lines", "BIAS = SHORT_ONLY" in txt and "QUÁ XA EMA" in txt and "KHÁC NHAU" in txt)
        resp = analyze(closed_only(load_ohlcv(f4)), closed_only(load_ohlcv(f1)), ctx_bars, "BTCUSDT", "spot", 7.0,
                       {"entry": 45649.23, "stop": 48970.12, "equity": 10000.0, "risk": 50.0})
        check("BTC spot market gives STAND_ASIDE", resp["bias"]["bias"] == "STAND_ASIDE")
        pc = resp["plan_check"]
        check("plan_check: stop 7.27%, phí 0.1%/chiều nên size 669 (không trần), mất đúng 50 gồm phí, TP1 = 100% của chu kỳ",
              _close(pc["stop_pct"], 0.0727, 0.0005) and _close(pc["size"]["notional"], 668.9, 1.0)
              and _close(pc["size"]["loss_if_stopped"], 50.0, 0.01) and resp["costs"]["fee_pct_side"] == 0.1
              and not pc["size"]["capped"] and pc["targets"]["tp1"]["level"] == 1.0)
        r0 = analyze(closed_only(load_ohlcv(f4)), closed_only(load_ohlcv(f1)), ctx_bars, "BTCUSDT", "spot", 7.0,
                     {"entry": 45649.23, "stop": 48970.12, "equity": 10000.0, "risk": 50.0}, overrides={"fee_pct_side": 0.0})
        check("--fee 0: khối lượng về đúng công thức thô 687; hồ sơ ghi phí do người dùng đặt",
              _close(r0["plan_check"]["size"]["notional"], 687.3, 1.0) and not r0["costs"]["assumed"]
              and "CHƯA trừ phí/spread" in format_report(r0))
        check("analyze result is JSON serialisable", bool(json.dumps(res, default=str)))
        # v1.7: số lần đổi phía quanh EMA (chỉ thông tin, không đổi BIAS) và dòng "thời điểm vào" khi setup kích hoạt
        import copy as _copy
        e_c = [100.0] * 30
        check("side_flips: đan xen hai phía EMA thì đếm đủ 13 lần và bật cờ; một phía thì 0; đổi phía ngoài 13 nến cuối thì 0; thiếu EMA thì 0",
              side_flips([101.0, 99.0] * 15, e_c, e_c) == {"window": 13, "count": 13, "whipsaw": True}
              and side_flips([101.0] * 30, e_c, e_c) == {"window": 13, "count": 0, "whipsaw": False}
              and side_flips([101.0, 99.0, 101.0] + [101.0] * 20, e_c[:23], e_c[:23])["count"] == 0
              and side_flips([101.0, 99.0], [None, None], [None, None])["count"] == 0
              and side_flips([101.0, 100.0, 101.0, 100.0], [100.0] * 4, [100.0] * 4, window=3)["count"] == 3)   # 'giữa hai đường' cũng là một phía
        sfk, sfp = en_["side_flips"], pr_["side_flips"]
        check("BTC 15/12: H1 (31 nến liên tiếp dưới hai EMA) không có cờ đổi phía; H4 đổi phía 4 lần trong 13 nến nên có cờ, và báo cáo "
              "ghi đúng một dòng cảnh báo (ở khung H4); không setup nào kích hoạt nên không có dòng thời điểm vào",
              set(sfk) == {"window", "count", "whipsaw"} and sfk == {"window": 13, "count": 0, "whipsaw": False}
              and sfp == {"window": 13, "count": 4, "whipsaw": True}
              and txt.count("giá đổi phía so với hai EMA") == 1 and "giá đổi phía so với hai EMA 4 lần" in txt
              and "thời điểm vào" not in txt)
        res_t = _copy.deepcopy(res)
        res_t["frames"]["entry"]["side_flips"] = {"window": 13, "count": 5, "whipsaw": True}
        res_t["setups"]["A"] = {"state": "TRIGGER", "side": "SHORT", "invalid_level": 46000.0}
        res_t["setups"]["B"]["detail"]["status"] = dict(res_t["setups"]["B"]["detail"]["status"], state="TRIGGER")
        txt_t = format_report(res_t)
        check("format_report v1.7: cờ đổi phía quanh EMA; dòng thời điểm vào khi setup A và B kích hoạt (nến đã đóng, không vào nến đang chạy)",
              "giá đổi phía so với hai EMA 5 lần trong 13 nến đóng cửa cuối" in txt_t and "không đổi BIAS" in txt_t
              and f"thời điểm vào: nến {en_['label']} đóng cửa lúc" in txt_t and "không vào bằng nến đang chạy" in txt_t
              and f"thời điểm vào: nến {pr_['label']} đóng cửa lúc" in txt_t and "giá chạy luôn không test lại thì không đuổi" in txt_t)
        check("Báo cáo v1.7 không đổi BIAS khi có cờ đổi phía: BIAS vẫn lấy từ độ dốc EMA 89 như trước",
              res_t["bias"]["bias"] == res["bias"]["bias"] == "SHORT_ONLY")
    else:
        print("SKIP regression on real BTCUSDT data (fixture files not found)")

    # 19. Hồ sơ tham số theo loại tài sản (v1.3): cách đo "EMA 89 phẳng" theo ATR, tự nhận cặp tiền, trần khối lượng
    r = classify_trend(100.0, 99.0, 98.0, 96.0, 1.0, 1.0, 1.0)      # EMA 89 đổi 2.0 = 2.04% = 2 ATR, giá trên cả hai EMA
    check("classify_trend theo ATR: EMA 89 đổi 2 ATR > 1 ATR => UP", r["state"] == "UP" and r["rule"] == "atr"
          and _close(r["change_atr"], 2.0, 1e-9) and _close(r["change_pct"], 2.0 / 98.0 * 100.0, 1e-9))
    r = classify_trend(100.0, 99.0, 98.0, 96.0, 3.0, 1.0, 1.0)      # cùng mức đổi 2.04%, nhưng ATR lớn: chỉ 0.67 ATR
    check("classify_trend theo ATR: cùng 2.04% giá nhưng chỉ 0.67 ATR => UNCLEAR (cách đo ATR thay cách đo phần trăm)",
          r["state"] == "UNCLEAR" and _close(r["change_atr"], 2.0 / 3.0, 1e-9))
    check("classify_trend theo phần trăm: 2.04% > 1% => UP, 0.51% => UNCLEAR",
          classify_trend(100.0, 99.0, 98.0, 96.0, 3.0, 1.0, None)["state"] == "UP"
          and classify_trend(100.0, 99.0, 98.0, 98.5, None, 1.0, None)["state"] == "UNCLEAR")
    check("classify_trend: giá dưới cả hai EMA và EMA 89 giảm 2 ATR => DOWN",
          classify_trend(95.0, 99.0, 98.0, 100.0, 1.0, 1.0, 0.65)["state"] == "DOWN")
    r = classify_trend(100.0, 99.0, 98.0, 96.0, None, 1.0, 0.65)
    check("classify_trend: đặt flat_atr mà thiếu ATR thì UNCLEAR kèm lý do", r["state"] == "UNCLEAR" and r["reason"] == "thiếu ATR")
    check("detect_asset_class: cặp tiền (USDJPY, EUR/USD, OANDA:GBPUSD) là fx",
          all(detect_asset_class(s)[0] == "fx" for s in ("USDJPY", "EUR/USD", "OANDA:GBPUSD", "audusd")))
    check("detect_asset_class: mã crypto (BTCUSDT, ETHBTC, EURUSDT, ?) vẫn là crypto",
          all(detect_asset_class(s)[0] == "crypto" for s in ("BTCUSDT", "ETHBTC", "EURUSDT", "LINKUSDT", "?", "SYNTH-UP")))
    check("detect_asset_class: cặp ngoài 8 tiền chính vẫn là fx nhưng kèm cảnh báo chưa hiệu chỉnh",
          detect_asset_class("USDSEK")[0] == "fx" and "chưa được kiểm" in detect_asset_class("USDSEK")[1])
    check("resolve_profile: chọn thủ công thắng tự nhận; giá trị lạ bị từ chối",
          resolve_profile("crypto", "USDJPY")[0] == "crypto" and resolve_profile("auto", "USDJPY")[0] == "fx")
    try:
        resolve_profile("stock", "AAPL")
        check("resolve_profile từ chối asset_class lạ", False)
    except ValueError:
        check("resolve_profile từ chối asset_class lạ", True)
    saved = dict(PARAMS)
    with _ParamScope({"flat_atr": 0.9}):
        inside = PARAMS["flat_atr"]
    check("_ParamScope: đặt tạm rồi khôi phục đúng như cũ", inside == 0.9 and PARAMS == saved)
    try:
        with _ParamScope({"khong_co_tham_so_nay": 1}):
            pass
        check("_ParamScope từ chối tham số không có trong PARAMS", False)
    except KeyError:
        check("_ParamScope từ chối tham số không có trong PARAMS", PARAMS == saved)
    p = position_size(10000.0, 50.0, 161.478, 160.072, None)
    pc_ = position_size(10000.0, 50.0, 161.478, 160.072)
    check("position_size không trần: giá trị danh nghĩa 5,742 (FX ký quỹ); có trần 10% thì chặn ở 1,000",
          _close(p["notional"], 5742.46, 0.01) and not p["capped"] and pc_["capped"] and _close(pc_["notional"], 1000.0, 0.01),
          f"{p['notional']:.2f} / {pc_['notional']:.2f}")

    def _synth_fx(points, spread):                       # tài sản biến động nhỏ (≈0.1%/nến), không có khối lượng
        c = _path(points)
        return {"time": [None] * len(c), "open": c[:], "high": [x + spread for x in c], "low": [x - spread for x in c],
                "close": c, "volume": [0.0] * len(c), "closed": [True] * len(c), "has_time": False,
                "has_closed_col": False, "path": "synthetic-fx", "skipped_rows": 0, "bad_ohlc_rows": 0, "dropped_open_bars": 0}

    fxb = _synth_fx([(0, 100.0), (40, 100.6), (60, 100.3), (100, 101.2), (120, 100.9), (160, 101.9), (175, 101.65),
                     (185, 101.95), (190, 102.0)], 0.04)
    r_c = analyze(fxb, None, None, "SYNTHFX", "margin", 0.0, asset_class="crypto")
    r_f = analyze(fxb, None, None, "SYNTHFX", "margin", 0.0, asset_class="fx")
    r_a = analyze(fxb, None, None, "EURUSD", "margin", 0.0)
    ts_c, ts_f = r_c["frames"]["primary"]["trend"], r_f["frames"]["primary"]["trend"]
    check("chuỗi FX biến động nhỏ: hồ sơ crypto (EMA phẳng 1%) ra UNCLEAR và STAND_ASIDE dù EMA 89 đổi nhiều ATR",
          ts_c["state"] == "UNCLEAR" and r_c["bias"]["bias"] == "STAND_ASIDE" and ts_c["ema_slow_change_atr"] > 2.0,
          f"{ts_c['ema_slow_change_pct']}% = {ts_c['ema_slow_change_atr']} ATR")
    check("chuỗi FX biến động nhỏ: hồ sơ FX ra UP và LONG_ONLY; mã EURUSD tự nhận là fx cho cùng kết quả",
          ts_f["state"] == "UP" and r_f["bias"]["bias"] == "LONG_ONLY" and r_a["asset_class"]["profile"] == "fx"
          and r_a["bias"]["bias"] == "LONG_ONLY")
    check("chuỗi FX không khối lượng: có cờ nêu rõ; hồ sơ crypto còn gợi ý chạy lại với --asset-class fx",
          any("không có khối lượng" in f for f in r_f["flags"]) and any("--asset-class fx" in f for f in r_c["flags"])
          and not any("--asset-class fx" in f for f in r_f["flags"]))
    r_l = analyze(fxb, None, None, "LINKUSDT", "margin", 0.0)
    check("mã crypto tự nhận: hồ sơ crypto, nhãn lý do không có ngoặc lồng nhau, báo cáo nêu mốc 1% và trần 10%",
          r_l["asset_class"]["profile"] == "crypto" and "crypto (mặc định, mã không phải cặp tiền)" in format_report(r_l)
          and "EMA 89 phẳng khi đổi dưới 1%/20 nến · trần 10% vốn/lệnh" in format_report(r_l))
    check("sau các lần phân tích, PARAMS không bị rò rỉ giá trị của hồ sơ", PARAMS == saved)

    fh4, fh1, fd1 = (_fixture(f"usdjpy_{x}_2026-12-17.csv", "usdjpy-fx-profile-real-data") for x in ("h4", "h1", "d1"))
    if os.path.isfile(fh4) and os.path.isfile(fh1) and os.path.isfile(fd1):
        lo = lambda p_: closed_only(load_ohlcv(p_))  # noqa: E731
        pl_in = {"entry": 161.478, "stop": 160.072, "equity": 10000.0, "risk": 50.0}
        rx = analyze(lo(fh4), lo(fh1), lo(fd1), "USDJPY", "margin", 7.0, pl_in)
        px = rx["frames"]["primary"]
        check("USDJPY thật (nến đóng đến 2026-12-17 09:00 UTC+7): tự nhận fx, H4 UP, bias LONG_ONLY, ba khung đồng thuận",
              rx["asset_class"]["profile"] == "fx" and rx["bias"]["bias"] == "LONG_ONLY" and px["trend"]["state"] == "UP"
              and rx["bias"]["alignment"] == "AGREE" and rx["bias"]["entry_agreement"] == "AGREE"
              and rx["bias"]["context_agreement"] == "AGREE" and rx["data_until"] == "2026-12-17 09:00")
        check("USDJPY H4: EMA 89 đổi +0.336% (= 1.94 ATR) trong 20 nến, trên ngưỡng 0.65 ATR nhưng dưới mốc 1% của hồ sơ crypto",
              _close(px["trend"]["ema_slow_change_pct"], 0.336, 0.002) and _close(px["trend"]["ema_slow_change_atr"], 1.935, 0.01),
              str(px["trend"]["ema_slow_change_atr"]))
        ld_ = px["scales"]["detail"]["legs"]
        check("USDJPY thang chi tiết: C1 158.408 -> 161.478, C2 đáy 160.142, độ hồi 43.5% nông, đã phá bằng nến đóng cửa",
              ld_["state"] == "OK" and _close(ld_["c1"]["start"]["price"], 158.408, 0.001)
              and _close(ld_["c1"]["end"]["price"], 161.478, 0.001) and _close(ld_["c2"]["extreme"]["price"], 160.142, 0.001)
              and _close(ld_["depth_max"], 0.435, 0.002) and ld_["class"] == "SHALLOW" and ld_["broken_by_close"])
        check("USDJPY setup A: WAIT_PULLBACK, 12 nến H1 liên tiếp ở phía thuận xu thế chưa hồi về EMA",
              rx["setups"]["A"]["state"] == "WAIT_PULLBACK" and rx["setups"]["A"]["bars_on_trend_side"] == 12)
        bdx = rx["setups"]["B"]["detail"]
        zone = bdx["status"]["zone"]
        lv = bdx["plan"]["levels"]
        cyx = rx["cycle"]
        check("USDJPY chu kỳ tăng D1: đáy 152.881, C1 159.036, C2 156.072, đã phá; 100% 162.227 đã đạt",
              cyx["state"] == "CONFIRMED" and cyx["frame"] == "D1" and _close(cyx["p0"]["price"], 152.881, 0.001)
              and _close(cyx["p1"]["price"], 159.036, 0.001) and _close(cyx["p2"]["price"], 156.072, 0.001) and "1.0" in cyx["reached"])
        check("USDJPY setup B: phá lại 17 nến trước (lần phá đầu 26 nến trước đã hụt: đóng cửa 161.202 dưới vùng), vùng test lại "
              "161.338-161.618, mục tiêu là extension chu kỳ 162.227 / 166.031 / 172.186",
              bdx["status"]["state"] == "BROKEN" and bdx["status"]["bars_since_break"] == 17
              and _close(zone[0], 161.338, 0.001) and _close(zone[1], 161.618, 0.001)
              and _close(lv["1.0"], 162.227, 0.001) and _close(lv["1.618"], 166.031, 0.001) and _close(lv["2.618"], 172.186, 0.001))
        tg = rx["plan_check"]["targets"]
        check("USDJPY kế hoạch (vào 161.478, dừng lỗ 160.072, spread 2 pip): bỏ 100% (RR 0.51, trước phí 0.53), TP1 = 161.8% RR 3.18 "
              "(trước phí 3.24), TP2 = 261.8% RR 7.49 (trước phí 7.62)",
              tg["tp1"]["level"] == 1.618 and _close(tg["tp1"]["rr"], 3.179, 0.005) and _close(tg["tp1"]["rr_gross"], 3.238, 0.005)
              and tg["tp2"]["level"] == 2.618 and _close(tg["tp2"]["rr"], 7.495, 0.005) and _close(tg["tp2"]["rr_gross"], 7.616, 0.005))
        sz = rx["plan_check"]["size"]
        check("USDJPY khối lượng FX: giá trị danh nghĩa 5,662 cho mức lỗ 50 gồm spread, không bị trần 10% vốn chặn",
              _close(sz["notional"], 5661.9, 1.0) and not sz["capped"] and _close(sz["loss_if_stopped"], 50.0, 0.01)
              and rx["costs"]["spread_pips"] == 2.0 and rx["costs"]["pip"] == 0.01)
        ry = analyze(lo(fh4), lo(fh1), lo(fd1), "USDJPY", "margin", 7.0, pl_in, asset_class="crypto")
        check("USDJPY với hồ sơ crypto ép buộc: STAND_ASIDE (mốc 1%), khối lượng bị trần chặn còn 1,000; ghi chú nêu rõ lý do",
              ry["bias"]["bias"] == "STAND_ASIDE" and ry["plan_check"]["size"]["capped"]
              and _close(ry["plan_check"]["size"]["notional"], 1000.0, 0.01)
              and "dưới ngưỡng phẳng 1%" in " ".join(ry["bias"]["notes"]))
        rz = analyze(lo(fh4), lo(fh1), lo(fd1), "USDJPY", "margin", 7.0, None, overrides={"flat_atr": 3.0})
        check("ghi đè flat_atr = 3 ATR (EMA 89 chỉ đổi 1.94 ATR) => STAND_ASIDE, và ghi đè được lưu trong kết quả",
              rz["bias"]["bias"] == "STAND_ASIDE" and rz["asset_class"]["overrides"] == {"flat_atr": 3.0}
              and rz["params"]["flat_atr"] == 3.0)
        txt = format_report(rx)
        check("format_report hồ sơ FX: nêu hồ sơ, bỏ trần, độ dốc theo ATR, cờ không khối lượng",
              "hồ sơ tham số: fx" in txt and "không đặt trần % vốn" in txt and "= +1.94 ATR" in txt
              and "không có khối lượng" in txt and "EMA phẳng <0.65 ATR/20 nến" in txt)
        check("kết quả hồ sơ FX serialisable JSON và PARAMS không bị rò rỉ", bool(json.dumps(rx, default=str)) and PARAMS == saved)
        # ghi đè trên hồ sơ FX: cách đo phần trăm (flat_atr = None) và đặt lại trần, không được làm analyze sập và cờ phải nói đúng
        rp = analyze(lo(fh4), lo(fh1), lo(fd1), "USDJPY", "margin", 7.0, pl_in,
                     overrides={"flat_pct": 0.16, "flat_atr": None, "max_pct_equity": 0.10})
        txt_p = format_report(rp)
        flag_fx = " ".join(f for f in rp["flags"] if f.startswith("Hồ sơ FX"))
        check("ghi đè flat_pct = 0.16% (bỏ cách đo ATR) và trần 10% trên hồ sơ FX: vẫn chạy, UP, khối lượng bị chặn, cờ nêu đúng cả hai ghi đè",
              rp["bias"]["bias"] == "LONG_ONLY" and rp["plan_check"]["size"]["capped"]
              and "0.16%/20 nến" in flag_fx and "trần 10% vốn/lệnh (do bạn ghi đè)" in flag_fx and "không đặt trần" not in flag_fx
              and "ghi đè: flat_pct=0.16, flat_atr=None, max_pct_equity=0.1" in txt_p and PARAMS == saved)
    else:
        print("SKIP regression on real USDJPY data (fixture files not found)")

    # 20. Bộ khung theo loại tài sản và xu hướng chính đọc từ hai khung (v1.4)
    check("FRAME_SETS: crypto = D1 bối cảnh + H4 chính + H1 vào lệnh; FX = H4 bối cảnh + H1 chính + M15 vào lệnh; khớp danh sách hồ sơ",
          FRAME_SETS["crypto"] == {"context": "D1", "primary": "H4", "entry": "H1"}
          and FRAME_SETS["fx"] == {"context": "H4", "primary": "H1", "entry": "M15"} and set(FRAME_SETS) == set(PROFILES))

    def _synth_tf(points, step_sec, spread=1.0):                 # chuỗi tổng hợp CÓ dấu thời gian, nên nhận ra được khung (H1, H4, D1...)
        c = _path(points)
        t0 = datetime(2026, 1, 1, tzinfo=timezone.utc)
        return {"time": [t0 + timedelta(seconds=step_sec * i) for i in range(len(c))], "open": c[:],
                "high": [x + spread for x in c], "low": [x - spread for x in c], "close": c, "volume": [1.0] * len(c),
                "closed": [True] * len(c), "has_time": True, "has_closed_col": True, "path": "synthetic", "skipped_rows": 0,
                "bad_ohlc_rows": 0, "dropped_open_bars": 0}

    UPP = [(0, 100), (40, 160), (60, 130), (100, 200), (120, 170), (160, 260), (175, 235), (185, 262), (190, 270)]
    DNP = [(i, 370 - p) for i, p in UPP]                          # gương của UPP: giảm
    FLP = [(0, 100), (30, 112), (60, 94), (90, 110), (120, 95), (150, 108), (190, 100)]   # đi ngang
    sH4, sH1, sD1 = _synth_tf(UPP, 14400), _synth_tf(UPP, 3600), _synth_tf(UPP, 86400)
    r_ok = analyze(sH4, sH1, sD1, "BTCUSDT", "margin", 0.0)
    tfm = r_ok["bias"]["trend_frames"]
    check("bộ khung crypto đủ (D1 + H4 + H1), cùng hướng lên: LONG_ONLY, xu hướng chính ĐỒNG THUẬN, khớp bộ khung, không cờ khung lạ",
          r_ok["bias"]["bias"] == "LONG_ONLY" and tfm["agreement"] == "AGREE" and tfm["context"] == "D1" and tfm["primary"] == "H4"
          and r_ok["bias"]["context_agreement"] == "AGREE" and r_ok["frame_set"]["matches"]
          and not any("khác bộ khung" in f or "Thiếu khung bối cảnh" in f for f in r_ok["flags"]), str(tfm))
    r_cf = analyze(sH4, sH1, _synth_tf(DNP, 86400), "BTCUSDT", "margin", 0.0)
    txt_cf = format_report(r_cf)
    check("D1 giảm còn H4 tăng: xung đột tầng 1 => STAND_ASIDE, có ghi chú, dòng xu hướng chính và agreement = CONFLICT",
          r_cf["bias"]["bias"] == "STAND_ASIDE" and r_cf["bias"]["context_agreement"] == "CONFLICT"
          and r_cf["bias"]["trend_frames"]["agreement"] == "CONFLICT" and r_cf["bias"]["trend_frames"]["gate"] is True
          and any("ngược nhau giữa hai khung" in n_ for n_ in r_cf["bias"]["notes"])
          and "NGƯỢC NHAU (D1 DOWN + H4 UP): đứng ngoài" in txt_cf, str(r_cf["bias"]["notes"]))
    r_wo = analyze(sH4, sH1, _synth_tf(DNP, 86400), "BTCUSDT", "margin", 0.0, overrides={"context_gate": False})
    check("context_gate = False (--context-warn-only): vẫn LONG_ONLY, có cờ cảnh báo, dòng xu hướng chính nói 'chỉ cảnh báo', PARAMS không rò rỉ",
          r_wo["bias"]["bias"] == "LONG_ONLY" and r_wo["bias"]["trend_frames"]["gate"] is False and r_wo["bias"]["context_agreement"] == "CONFLICT"
          and any("--context-warn-only" in f for f in r_wo["flags"]) and "chỉ cảnh báo" in format_report(r_wo) and PARAMS == saved)
    r_fl = analyze(sH4, sH1, _synth_tf(FLP, 86400), "BTCUSDT", "margin", 0.0)
    check("D1 đi ngang (UNCLEAR) còn H4 tăng: không chặn, nhưng ghi 'mới được một khung xác nhận'",
          r_fl["bias"]["bias"] == "STAND_ASIDE" and r_fl["bias"]["context_agreement"] == "UNCLEAR"
          and r_fl["bias"]["trend_frames"]["agreement"] == "UNCLEAR"
          and any("mới được một khung" in n_ for n_ in r_fl["bias"]["notes"]) and "MỚI MỘT KHUNG XÁC NHẬN" in format_report(r_fl),
          str(r_fl["bias"]["trend_frames"]))
    r_nc = analyze(sH4, sH1, None, "BTCUSDT", "margin", 0.0)
    check("thiếu khung bối cảnh: vẫn chạy, agreement = NO_CONTEXT, có cờ 'Thiếu khung bối cảnh (D1)'",
          r_nc["bias"]["trend_frames"]["agreement"] == "NO_CONTEXT" and r_nc["bias"]["bias"] == "LONG_ONLY"
          and any("Thiếu khung bối cảnh (D1)" in f for f in r_nc["flags"]) and "THIẾU KHUNG BỐI CẢNH" in format_report(r_nc))
    r_pu = analyze(_synth_tf(FLP, 14400), _synth_tf(FLP, 3600), _synth_tf(DNP, 86400), "BTCUSDT", "margin", 0.0)
    check("H4 chưa rõ hướng thì chưa xét bối cảnh: agreement = PRIMARY_UNCLEAR, context_agreement = None, không có ghi chú xung đột "
          "(D1 giảm cũng vậy), BIAS đứng ngoài vì H4",
          r_pu["bias"]["trend_frames"]["agreement"] == "PRIMARY_UNCLEAR" and r_pu["bias"]["context_agreement"] is None
          and r_pu["bias"]["bias"] == "STAND_ASIDE" and not any("ngược nhau giữa hai khung" in n_ for n_ in r_pu["bias"]["notes"])
          and "chưa xét vì khung chính chưa rõ hướng" in format_report(r_pu), str(r_pu["bias"]["trend_frames"]))
    r_sp = analyze(sH4, sH1, _synth_tf(DNP, 86400), "BTCUSDT", "spot", 0.0)
    check("thị trường spot: H4 tăng, D1 giảm vẫn là xung đột (agreement = CONFLICT, STAND_ASIDE)",
          r_sp["bias"]["trend_frames"]["agreement"] == "CONFLICT" and r_sp["bias"]["bias"] == "STAND_ASIDE")
    r_fx = analyze(_synth_tf(UPP, 3600), _synth_tf(UPP, 900), _synth_tf(UPP, 14400), "EURUSD", "margin", 0.0)
    check("bộ khung FX đúng (H4 bối cảnh, H1 chính, M15 vào lệnh) trên mã EURUSD: hồ sơ fx, khớp bộ khung, ĐỒNG THUẬN, không cờ khung lạ",
          r_fx["asset_class"]["profile"] == "fx" and r_fx["frame_set"]["matches"] and r_fx["bias"]["trend_frames"]["agreement"] == "AGREE"
          and r_fx["bias"]["trend_frames"]["context"] == "H4" and r_fx["bias"]["trend_frames"]["primary"] == "H1"
          and not any("khác bộ khung" in f for f in r_fx["flags"]), str(r_fx["frame_set"]))
    r_fx2 = analyze(sH4, sH1, sD1, "EURUSD", "margin", 0.0)
    fl2 = " ".join(r_fx2["flags"])
    check("cặp tiền mà truyền bộ khung crypto (D1 + H4 + H1): vẫn chạy, ba cờ nêu bộ khung của hồ sơ fx, matches = False",
          not r_fx2["frame_set"]["matches"] and "Khung chính là H4, khác bộ khung của hồ sơ fx" in fl2
          and "Khung bối cảnh là D1, khác bộ khung của hồ sơ fx" in fl2 and "Khung vào lệnh là H1, khác bộ khung của hồ sơ fx" in fl2)
    r_op = analyze(sH4, _synth_tf(UPP, 14400), sD1, "BTCUSDT", "margin", 0.0)
    check("vào lệnh ngay trên khung chính (cùng dữ liệu H4 cho --entry-frame): entry_on_primary, vẫn khớp bộ khung, setup A đọc trên H4, báo cáo nói rõ",
          r_op["frame_set"]["entry_on_primary"] and r_op["frame_set"]["matches"] and not r_ok["frame_set"]["entry_on_primary"]
          and r_op["setups"]["A"]["state"] in ("TRIGGER", "WAIT_PULLBACK")
          and any("Vào lệnh ngay trên khung chính H4" in f for f in r_op["flags"])
          and "H4 vào lệnh (ngay trên khung chính)" in format_report(r_op))
    r_bad = analyze(_synth_tf(UPP, 3600), _synth_tf(UPP, 86400), _synth_tf(UPP, 3600), "BTCUSDT", "margin", 0.0)
    fb = " ".join(r_bad["flags"])
    check("khung vào lệnh lớn hơn khung chính, khung bối cảnh không lớn hơn khung chính: đều bị cờ",
          "Khung vào lệnh D1 lớn hơn khung chính H1" in fb and "Khung bối cảnh H1 không lớn hơn khung chính H1" in fb)
    check("same_frame: cùng nội dung thì đúng; khác khung hoặc khác chuỗi giá thì sai",
          same_frame(sH4, _synth_tf(UPP, 14400)) and not same_frame(sH4, sD1) and not same_frame(sH4, _synth_tf(DNP, 14400)))
    check("kết quả có bộ khung và xu hướng chính vẫn serialisable JSON; sau mọi lần phân tích PARAMS không bị rò rỉ",
          bool(json.dumps(r_cf, default=str)) and bool(json.dumps(r_op, default=str)) and PARAMS == saved)

    fm15 = _fixture("usdjpy_m15_2026-12-17.csv", "usdjpy-fx-profile-real-data")
    if all(os.path.isfile(p_) for p_ in (fh4, fh1, fm15)):
        lo2 = lambda p_: closed_only(load_ohlcv(p_))  # noqa: E731
        pl_fx = {"entry": 162.0, "stop": 161.60, "equity": 10000.0, "risk": 50.0}
        rf = analyze(lo2(fh1), lo2(fm15), lo2(fh4), "USDJPY", "margin", 7.0, pl_fx)
        pf, ef, cf = rf["frames"]["primary"], rf["frames"]["entry"], rf["frames"]["context"]
        check("USDJPY thật, bộ khung FX (H4 bối cảnh, H1 chính, M15 vào lệnh, nến đóng đến 2026-12-17 10:00 UTC+7): hồ sơ fx, khớp bộ khung, "
              "LONG_ONLY, H4 UP + H1 UP đồng thuận",
              rf["asset_class"]["profile"] == "fx" and rf["frame_set"]["matches"] and not any("khác bộ khung" in f for f in rf["flags"])
              and (cf["label"], pf["label"], ef["label"]) == ("H4", "H1", "M15") and rf["data_until"] == "2026-12-17 10:00"
              and rf["bias"]["bias"] == "LONG_ONLY" and rf["bias"]["trend_frames"]["agreement"] == "AGREE"
              and rf["bias"]["alignment"] == "AGREE" and rf["bias"]["context_agreement"] == "AGREE")
        check("USDJPY H1: EMA 89 đổi +0.109% (= 1.32 ATR) trong 20 nến, trên ngưỡng 0.65 ATR nhưng chỉ bằng 1/9 mốc 1% của hồ sơ crypto; H4 +1.94 ATR",
              _close(pf["trend"]["ema_slow_change_pct"], 0.109, 0.002) and _close(pf["trend"]["ema_slow_change_atr"], 1.324, 0.01)
              and _close(cf["trend"]["ema_slow_change_atr"], 1.935, 0.01) and _close(pf["atr14"], 0.1338, 0.0005),
              f"{pf['trend']['ema_slow_change_pct']} / {pf['trend']['ema_slow_change_atr']}")
        sa_ = rf["setups"]["A"]
        check("USDJPY setup A ở M15: PULLED_BACK, 1 nến đóng sai phía (giữa hai EMA), cực trị nhịp hồi 162.086",
              sa_["state"] == "PULLED_BACK" and sa_["pullback_bars"] == 1 and _close(sa_["pullback_extreme"], 162.086, 0.001)
              and rf["bias"]["entry_agreement"] == "BETWEEN")
        bdf = rf["setups"]["B"]["detail"]
        zf, lvf, anf = bdf["status"]["zone"], bdf["plan"]["levels"], bdf["plan"]["anchors"]
        check("USDJPY setup B thang chi tiết (H1): RETEST_IN_ZONE, đã phá 10 nến trước, neo gần 160.956 / 162.140 / 161.661, vùng 162.073-162.207; "
              "mục tiêu từ chu kỳ H4 (100% 162.227)",
              bdf["status"]["state"] == "RETEST_IN_ZONE" and bdf["status"]["bars_since_break"] == 10
              and _close(anf["P0"], 160.956, 0.001) and _close(anf["P1"], 162.14, 0.001) and _close(anf["P2"], 161.661, 0.001)
              and _close(zf[0], 162.073, 0.001) and _close(zf[1], 162.207, 0.001) and rf["cycle"]["frame"] == "H4"
              and _close(lvf["1.0"], 162.227, 0.001) and _close(lvf["2.618"], 172.186, 0.001))
        tgf, szf = rf["plan_check"]["targets"], rf["plan_check"]["size"]
        check("USDJPY kế hoạch (vào 162.00, dừng lỗ 161.60, spread 2 pip): bỏ 100% (RR 0.49, đã đạt), TP1 = 161.8% RR 9.55 (trước phí "
              "10.08), TP2 = 261.8% RR 24.21; khối lượng 19,286 cho mức lỗ 50, không bị trần",
              tgf["tp1"]["level"] == 1.618 and _close(tgf["tp1"]["rr"], 9.55, 0.01) and _close(tgf["tp1"]["rr_gross"], 10.08, 0.01)
              and tgf["tp2"]["level"] == 2.618 and _close(tgf["tp2"]["rr"], 24.21, 0.02) and 1.0 in rf["plan_check"]["reached"]
              and _close(szf["notional"], 19285.7, 0.5) and not szf["capped"])
        txt_f = format_report(rf)
        check("báo cáo bộ khung FX: nêu vai trò từng khung và dòng xu hướng chính hai khung",
              "H4 bối cảnh · H1 chính · M15 vào lệnh" in txt_f and "xu hướng chính (bối cảnh + chính): ĐỒNG THUẬN (H4 UP + H1 UP)" in txt_f)
        rfc = analyze(lo2(fh1), lo2(fm15), lo2(fh4), "USDJPY", "margin", 7.0, pl_fx, asset_class="crypto")
        check("cùng dữ liệu nhưng ép hồ sơ crypto: H1 chỉ đổi 0.109% < 1% => UNCLEAR, STAND_ASIDE, khối lượng bị trần chặn còn 1,000; có cờ khung lạ",
              rfc["bias"]["bias"] == "STAND_ASIDE" and rfc["frames"]["primary"]["trend"]["state"] == "UNCLEAR"
              and rfc["plan_check"]["size"]["capped"] and any("khác bộ khung của hồ sơ crypto" in f for f in rfc["flags"]))
        rop = analyze(lo2(fh1), lo2(fh1), lo2(fh4), "USDJPY", "margin", 7.0)
        check("USDJPY vào lệnh ngay trên H1: entry_on_primary, khớp bộ khung FX, setup A đọc trên H1 (TRIGGER hoặc WAIT_PULLBACK vì H1 đang UP)",
              rop["frame_set"]["entry_on_primary"] and rop["frame_set"]["matches"]
              and rop["setups"]["A"]["state"] in ("TRIGGER", "WAIT_PULLBACK") and rop["bias"]["bias"] == "LONG_ONLY")
        check("kết quả USDJPY bộ khung FX serialisable JSON và PARAMS không bị rò rỉ", bool(json.dumps(rf, default=str)) and PARAMS == saved)
        # analyze --dir: tự chọn tệp theo bộ khung của hồ sơ; --entry-on-primary; lỗi khi dùng sai
        import contextlib
        import io
        import shutil
        with tempfile.TemporaryDirectory() as dd:
            for src_, nm_ in ((fh1, "h1.csv"), (fm15, "m15.csv"), (fh4, "h4.csv")):
                shutil.copy(src_, os.path.join(dd, nm_))
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc_ = _cmd_analyze(["--dir", dd, "--symbol", "USDJPY", "--market", "margin", "--tz", "7", "--json"])
            jd = json.loads(buf.getvalue())
            check("analyze --dir với USDJPY: tự chọn H1 chính, M15 vào lệnh, H4 bối cảnh; kết quả y hệt truyền từng tệp",
                  rc_ == 0 and jd["frame_set"]["matches"] and jd["bias"]["bias"] == rf["bias"]["bias"]
                  and jd["setups"]["A"]["state"] == rf["setups"]["A"]["state"] and jd["data_until"] == rf["data_until"]
                  and (jd["frames"]["context"]["label"], jd["frames"]["primary"]["label"], jd["frames"]["entry"]["label"]) == ("H4", "H1", "M15"))
            buf2 = io.StringIO()
            with contextlib.redirect_stdout(buf2):
                rc2_ = _cmd_analyze(["--dir", dd, "--symbol", "USDJPY", "--market", "margin", "--tz", "7", "--json", "--entry-on-primary"])
            j2 = json.loads(buf2.getvalue())
            check("analyze --dir --entry-on-primary: vào lệnh ngay trên H1 (entry_on_primary, khớp bộ khung)",
                  rc2_ == 0 and j2["frame_set"]["entry_on_primary"] and j2["frame_set"]["matches"]
                  and j2["frames"]["entry"]["label"] == "H1")
            buf3 = io.StringIO()
            with contextlib.redirect_stdout(buf3), contextlib.redirect_stderr(io.StringIO()):
                _cmd_analyze(["--dir", dd, "--symbol", "USDJPY", "--asset-class", "crypto", "--market", "margin", "--json"])
            jx = json.loads(buf3.getvalue())
            check("analyze --dir với --asset-class crypto chọn bộ khung crypto: h4 chính, h1 vào lệnh; thiếu d1 nên bỏ khung bối cảnh (có cờ nhắc)",
                  jx["frames"]["primary"]["label"] == "H4" and jx["frames"]["entry"]["label"] == "H1" and jx["frames"]["context"] is None
                  and any("Thiếu khung bối cảnh (D1)" in f for f in jx["flags"]))
    else:
        print("SKIP regression on USDJPY with the FX frame set (fixture files not found)")

    with tempfile.TemporaryDirectory() as dd:
        for nm_ in ("h4.csv", "h1.csv", "d1.csv", "m15.csv"):
            open(os.path.join(dd, nm_), "w").close()
        none3 = {"primary": None, "entry": None, "context": None}
        bn = lambda d_: [os.path.basename(d_[k]) if d_[k] else None for k in ("primary", "entry", "context")]  # noqa: E731
        check("resolve_frame_files: crypto lấy h4 (chính), h1 (vào lệnh), d1 (bối cảnh); FX lấy h1, m15, h4",
              bn(resolve_frame_files(dd, "BTCUSDT", "auto", dict(none3))) == ["h4.csv", "h1.csv", "d1.csv"]
              and bn(resolve_frame_files(dd, "EURUSD", "auto", dict(none3))) == ["h1.csv", "m15.csv", "h4.csv"]
              and bn(resolve_frame_files(dd, "EURUSD", "crypto", dict(none3))) == ["h4.csv", "h1.csv", "d1.csv"])
        check("resolve_frame_files: XAUUSD lấy h4, h1, d1 (hồ sơ gold); ép fx thì h1, m15, h4",
              bn(resolve_frame_files(dd, "XAUUSD", "auto", dict(none3))) == ["h4.csv", "h1.csv", "d1.csv"]
              and bn(resolve_frame_files(dd, "XAUUSD", "fx", dict(none3))) == ["h1.csv", "m15.csv", "h4.csv"])
        r_op2 = resolve_frame_files(dd, "EURUSD", "auto", dict(none3), True)
        check("resolve_frame_files: --entry-on-primary thì tệp vào lệnh là tệp khung chính; tệp truyền riêng thắng",
              r_op2["entry"] == r_op2["primary"] and os.path.basename(r_op2["primary"]) == "h1.csv"
              and resolve_frame_files(dd, "EURUSD", "auto", dict(none3, primary="x.csv"))["primary"] == "x.csv")
    with tempfile.TemporaryDirectory() as dd:
        try:
            resolve_frame_files(dd, "EURUSD", "auto", {"primary": None, "entry": None, "context": None})
            check("resolve_frame_files: thiếu tệp khung chính thì báo lỗi nêu tên tệp cần", False)
        except ValueError as exc_:
            check("resolve_frame_files: thiếu tệp khung chính thì báo lỗi nêu tên tệp cần", "h1.csv" in str(exc_))
    try:
        _cmd_analyze(["--primary", "x.csv", "--entry-on-primary"])
        check("--entry-on-primary không có --dir thì báo lỗi", False)
    except ValueError:
        check("--entry-on-primary không có --dir thì báo lỗi", True)
    try:
        _cmd_analyze(["--symbol", "X"])
        check("thiếu cả --primary lẫn --dir thì báo lỗi", False)
    except ValueError:
        check("thiếu cả --primary lẫn --dir thì báo lỗi", True)

    # 23. Fibo extension CHỈ dùng khi đã phá Dow theo hướng C1 [DOC tr.10, 15, 21]; số liệu người dùng đưa ngày 18/12/2026 (BTCUSDT 4h)
    ub_legs = {"state": "OK", "direction": "DOWN", "c2_exceeds_c1": False,
               "c1": {"start": (0, 48745.12), "end": (1, 42507.0)}, "c2": {"extreme": (2, 46493.32)}}
    off = setup_b_plan(ub_legs, 1138.0, [], None, "LOCAL")
    cyc_lv = {1.0: 32337.45, 1.618: 12397.27}
    on = setup_b_plan(ub_legs, 1138.0, [(9, 40832.87, "L")], cyc_lv)
    check("chưa phá P1: không có mức extension hay bảng RR nào; vẫn có neo, vùng test lại, dừng lỗ",
          off["extension_ready"] is False and off["levels"] == {} and off["plans"] == {} and off["levels_in_path"] == {}
          and off["wait"] == "LOCAL" and off["anchors"]["P1"] == 42507.0 and off["retest_zone"][0] < 42507.0 < off["retest_zone"][1]
          and off["stops"]["wide"] > 46493.32)
    check("đã phá P1 gần và chu kỳ đã xác nhận: mục tiêu là mức của chu kỳ (không phải extension của nhịp gần), cản nằm trước mục tiêu",
          on["extension_ready"] is True and on["extension_basis"] == "cycle" and on["levels"] == cyc_lv
          and [p_ for p_ in on["levels_in_path"][1.0]] != [] and on["obstacles"] == [40832.87])
    check("chỉ các trạng thái đã phá mới được dùng extension (không có WAIT_BREAK, INVALID)",
          set(EXT_STATES) == {"BROKEN", "RETEST_IN_ZONE", "TRIGGER"})
    pj = _plan_json(off, {"has_time": False, "time": []}, 7.0)
    wb = {"status": {"state": "WAIT_BREAK"}, "plan": pj}
    pc_w = _check_plan({"entry": 45116.33, "stop": 46777.82}, wb, ub_legs)
    check("kiểm tra kế hoạch khi chưa phá: không có mục tiêu extension; mục tiêu tạm là điểm cuối C1 (RR 1.57)",
          pc_w.get("targets") is None and "C1 chưa tái diễn" in pc_w["extension_note"]
          and _close(pc_w["c1_end_target"]["price"], 42507.0, 0.01) and _close(pc_w["c1_end_target"]["rr"], 1.5705, 0.005))
    pc_b = _check_plan({"entry": 42507.0, "stop": 46777.82}, wb, ub_legs)
    check("kế hoạch vào ngay tại mức phá khi chưa phá: không có mục tiêu, ghi là kế hoạch vào sau khi phá",
          pc_b.get("targets") is None and "c1_end_target" not in pc_b and "vào sau khi phá" in pc_b["extension_note"])
    pc_x = _check_plan({"entry": 45116.33, "stop": 46777.82}, {"status": {"state": "INVALID"}, "plan": pj}, ub_legs)
    check("kế hoạch khi setup đã vô hiệu: ghi chú vô hiệu, không dùng extension",
          pc_x.get("targets") is None and "vô hiệu" in pc_x["extension_note"])
    fx_ = [_fixture(f"btcusdt_{k}_2026-03-06.csv", "crypto-context-conflict-stand-aside") for k in ("h4", "h1", "d1")]
    if all(os.path.isfile(p) for p in fx_):
        rw = analyze(*[closed_only(load_ohlcv(p)) for p in fx_], "BTCUSDT", "margin", 7.0,
                     {"entry": 71000.0, "stop": 69000.0, "equity": None, "risk": None})
        tw = format_report(rw)
        check("dữ liệu thật chưa phá đỉnh C1 gần (BTC 06/03): kế hoạch không có mức hay RR extension, nói rõ C1 chưa tái diễn (mức chỉ ở mục Chu kỳ)",
              all(rw["setups"]["B"][s_]["status"]["state"] == "WAIT_BREAK" and rw["setups"]["B"][s_]["plan"]["levels"] == {}
                  for s_ in ("detail", "primary"))
              and "extension: 100%" not in tw and "kết luận mục tiêu" not in tw and "C1 chưa tái diễn" in tw
              and rw["plan_check"].get("targets") is None)

    # 24. Điểm neo extension theo chu kỳ [DOC tr.16, 21, 22]: chính chu kỳ người dùng vẽ trên BTC 1d năm 2026
    fc = [_fixture(f"btcusdt_{k}_2026-09-15.csv", "fib-extension-cycle-start") for k in ("d1", "h4", "h1")]
    if all(os.path.isfile(p) for p in fc):
        d1_c, h4_c, h1_c = [closed_only(load_ohlcv(p)) for p in fc]
        cy_ = cycle_anchors(d1_c, frame_report(d1_c, 7.0, False)[1], "UP")
        check("chu kỳ tăng BTC 1d: đáy 57,800 (1/7), C1 66,956, C2 62,275, phá ngày 19/8; 100 / 161.8 / 261.8 = 71431 / 77089 / 86245",
              cy_["state"] == "CONFIRMED" and _close(cy_["p0"][1], 57800.19, 0.01) and _close(cy_["p1"][1], 66956.15, 0.01)
              and _close(cy_["p2"][1], 62275.0, 0.01) and d1_c["time"][cy_["break_index"]].strftime("%Y-%m-%d") == "2026-08-19"
              and _close(cy_["levels"][1.0], 71430.96, 0.5) and _close(cy_["levels"][1.618], 77089.34, 0.5)
              and _close(cy_["levels"][2.618], 86245.3, 0.5) and 2.618 not in cy_["reached"] and 1.618 in cy_["reached"])
        k_ = next(i for i, t in enumerate(d1_c["time"]) if t.strftime("%Y-%m-%d") >= "2026-08-17")
        cut_ = {key: (v[:k_] if isinstance(v, list) else v) for key, v in d1_c.items()}
        cw_ = cycle_anchors(cut_, frame_report(cut_, 7.0, False)[1], "UP")
        check("cùng chu kỳ trước ngày phá (đến 16/8): cùng P0 và P1 nhưng WAIT_BREAK, chưa có mức nào",
              cw_["state"] == "WAIT_BREAK" and _close(cw_["p0"][1], 57800.19, 0.01) and _close(cw_["p1"][1], 66956.15, 0.01) and cw_["levels"] == {})
        rf_ = analyze(h4_c, h1_c, d1_c, "BTCUSDT", "margin", 7.0)
        tf_ = format_report(rf_)
        check("báo cáo nêu mục chu kỳ D1 với điểm neo và mức; H4 chưa rõ hướng nên chu kỳ theo hướng khung D1",
              rf_["cycle"]["frame"] == "D1" and rf_["cycle"]["direction"] == "UP" and rf_["bias"]["bias"] == "STAND_ASIDE"
              and "== Chu kỳ tăng trên khung D1" in tf_ and "71,430.96" in tf_ and "57,800.19" in tf_)
        k0_ = next(i for i, t in enumerate(d1_c["time"]) if t.strftime("%Y-%m-%d") >= "2026-03-01")     # sau đợt tăng trước
        late_ = {key: (v[k0_:] if isinstance(v, list) else v) for key, v in d1_c.items()}
        cl_ = cycle_anchors(late_, frame_report(late_, 7.0, False)[1], "UP")
        check("cờ đầu chu kỳ: đủ dữ liệu (có đợt tăng trước) thì không gắn; dữ liệu bắt đầu muộn thì gắn",
              cy_["truncated"] is False and cl_["truncated"] is True)
        rn_ = analyze(h4_c, h1_c, None, "BTCUSDT", "margin", 7.0)
        check("không có khung bối cảnh: không xác định chu kỳ, không kéo extension, có cờ",
              rn_["cycle"] is None and any("chưa xác định được đầu chu kỳ" in f for f in rn_["flags"])
              and all((rn_["setups"]["B"][s_].get("plan") or {}).get("levels", {}) == {} for s_ in ("detail", "primary")))

    # Các lỗi sửa ở v1.12.2: mỗi phép tái hiện đúng tình huống từng cho kết quả sai hoặc không được báo
    import contextlib
    import io
    yes = {"EURUSDm": "EURUSD", "EURUSD.r": "EURUSD", "EURUSD_i": "EURUSD", "EURUSD-ECN": "EURUSD", "GBPJPYpro": "GBPJPY", "EURUSDmicro": "EURUSD",
           "EURUSDc": "EURUSD", "EURUSD.P": "EURUSD", "USDJPY=X": "USDJPY", "OANDA:EUR_USD": "EURUSD", "eurusdm": "EURUSD", "EUR/USD.raw": "EURUSD",
           "USDSEK.a": "USDSEK", "USDJPY": "USDJPY", "EUR/USD": "EURUSD"}
    no = ("EURUSDT", "EURUSDC", "eurusdt", "eurusdc", "EURUSDT.P", "EURUSDTPERP", "GBPUSDT", "USDCUSDT", "BTCUSDT", "ETHBTC", "SOLUSDm", "XAGUSDm",
          "EURUSD/GBPUSD", "EURUSD-GBPUSD", "EURUSDGBPUSD", "EURUSDGBP", "EURUSD-JPY", "US30", "AAPL", "?", "")
    wrong = [k for k, v in yes.items() if fx_pair(k) != v] + [k for k in no if fx_pair(k) is not None]
    check("fx_pair: bỏ được đuôi của sàn (EURUSDm, EURUSD.r, -ECN, =X); EURUSDT, EURUSDC là crypto; hai cặp gõ liền không bị đoán bừa", not wrong, str(wrong))
    check("mã có đuôi sàn dùng hồ sơ, phí và pip của cặp tiền; vàng và crypto không đổi",
          detect_asset_class("EURUSDm")[0] == "fx" and asset_kind("GBPJPY.r") == "fx" and pip_size("USDJPYm") == 0.01 and pip_size("EURUSD.r") == 0.0001
          and detect_asset_class("XAUUSDm")[0] == "gold" and detect_asset_class("EURUSDT")[0] == "crypto" and asset_kind("EURUSDC") == "crypto")

    def refuses(fn, *a_):
        try:
            fn(*a_)
        except ValueError as exc_:
            return str(exc_)
        return ""
    check("vốn, mức lỗ vô lý bị từ chối: số không dương, nan, mức lỗ bằng hoặc lớn hơn vốn",
          all(refuses(check_money, *m_) for m_ in ((0, 50), (-1, 50), (10000, 0), (10000, -50), (None, -5), (float("nan"), 50), (1000, 1000)))
          and "nhập ngược" in refuses(check_money, 1000, 5000))
    check("mức lỗ trên 2% vốn thì nhắc; 0.5%, đúng 2% hoặc thiếu một trong hai số thì không",
          "3.0% vốn" in (check_money(10000, 300) or "") and [check_money(*m_) for m_ in ((10000, 50), (10000, 200), (None, 50), (10000, None))] == [None] * 4)
    out_ = io.StringIO()
    with contextlib.redirect_stdout(out_):
        codes = [main(["chart_calc.py", "size", *m_, "100", "95"]) for m_ in (("1000", "5000"), ("10000", "500"), ("10000", "50"))]
    check("lệnh size: mức lỗ lớn hơn vốn thì báo lỗi (mã 1), 5% vốn thì vẫn tính kèm một cảnh báo, 0.5% thì không cảnh báo",
          codes == [1, 0, 0] and out_.getvalue().count("Lỗi: mức lỗ") == 1 and out_.getvalue().count("CẢNH BÁO:") == 1, out_.getvalue())

    def spans(start, sec, n_):
        return {"time": [start + timedelta(seconds=sec * k_) for k_ in range(n_)], "time_ok": True}
    mon, fri, sun = (datetime(2026, 12, *x_, tzinfo=timezone.utc) for x_ in ((14, 0), (18, 18), (20, 22)))
    h1s, m15s, h4s = spans(mon, 3600, 47), spans(mon, 900, 191), spans(mon, 14400, 11)     # tải cùng lúc 47 giờ 50 phút sau nến đầu
    late = frame_lags([("primary", "H1", h1s, 3600), ("entry", "M15", m15s, 900), ("context", "H4", spans(mon, 14400, 10), 14400)])
    wk15 = {"time": spans(fri, 900, 16)["time"] + spans(sun, 900, 8)["time"], "time_ok": True}
    wk = frame_lags([("primary", "H1", spans(fri, 3600, 4), 3600), ("entry", "M15", wk15, 900)])
    check("lệch khung: tải cùng lúc thì không báo dù nến 1h, 4h đang chạy chưa đóng; thiếu một nến 4h thì báo; cuối tuần không tính là thiếu",
          frame_lags([("primary", "H1", h1s, 3600), ("entry", "M15", m15s, 900), ("context", "H4", h4s, 14400)]) == []
          and [(g_["role"], g_["missing"]) for g_ in late] == [("context", 1)] and [(g_["role"], g_["missing"]) for g_ in wk] == [("primary", 2)],
          f"{late} {wk}")

    with tempfile.TemporaryDirectory() as td_:
        p_ = os.path.join(td_, "x.csv")
        head_ = "time,open,high,low,close,volume,closed\n"
        with open(p_, "w", encoding="utf-8") as fh:
            fh.write(head_ + "1000,1,2,0.5,1.5,1,1.0\n2000,1,2,0.5,1.25,1,1\n2000,1,2,0.5,1.9,1,0\n3000,1,2,0.5,1.1,1,0\n3000,1,2,0.5,1.2,1,1\n"
                     "4000,1,2,0.5,1.3,1,1\n4000,1,2,0.5,1.4,1,1\n5000,1,2,0.5,nan,1,1\n6000,1,inf,0.5,1.2,1,1\n7000,1,2,0.5,,1,1\n")
        b_ = load_ohlcv(p_)
        check("CSV: trùng giờ thì giữ nến đã đóng, cùng đã đóng thì giữ dòng ghi sau; ô nan, inf, trống bị bỏ và được đếm; closed ghi 1.0 là đã đóng",
              b_["close"] == [1.5, 1.25, 1.2, 1.4] and b_["duplicate_rows"] == 3 and b_["skipped_rows"] == 3 and all(b_["closed"]) and b_["decimals"] == 2,
              str({k_: b_[k_] for k_ in ("close", "duplicate_rows", "skipped_rows", "closed", "decimals")}))
        with open(p_, "w", encoding="utf-8") as fh:
            fh.write(head_ + "".join(f"{3600 * k_},1,2,0.5,1.5,1,x\n" for k_ in range(40)))
        check("cột closed không có dòng nào là đã đóng: lỗi nói đúng nguyên nhân",
              "cột closed" in refuses(lambda: analyze(closed_only(load_ohlcv(p_)), None, None, "EURUSD")))
        fx3 = [_fixture(f"usdjpy_{k_}_2026-12-17.csv", "usdjpy-fx-profile-real-data") for k_ in ("h1", "m15", "h4")]
        if all(os.path.isfile(x_) for x_ in fx3):
            clean = [closed_only(load_ohlcv(x_)) for x_ in fx3]

            def plain(r_):
                return json.dumps({k_: v_ for k_, v_ in r_.items() if k_ not in ("asset", "asset_class", "flags")}, default=str)
            ra, rb = analyze(*clean, "USDJPY", "margin", 7.0), analyze(*clean, "USDJPYm", "margin", 7.0)
            check("nến USDJPY thật: mã USDJPYm cho kết quả y hệt USDJPY (trước đây bị đọc bằng ngưỡng crypto); ba khung tải cùng lúc không bị báo lệch",
                  plain(ra) == plain(rb) and rb["asset_class"]["profile"] == "fx" and ra["bias"]["bias"] == "LONG_ONLY" and ra["frame_lags"] == [])
            with open(fx3[0], encoding="utf-8") as fh:
                ls_ = fh.read().splitlines()
            broken = ",".join("nan" if i_ in (1, 2, 3, 4) else x_ for i_, x_ in enumerate(ls_[300].split(",")))
            with open(p_, "w", encoding="utf-8") as fh:
                fh.write("\n".join(ls_[:400] + ls_[350:400] + [broken] + ls_[400:]) + "\n")
            rm_ = analyze(closed_only(load_ohlcv(p_)), clean[1], clean[2], "USDJPY", "margin", 7.0)
            check("nến USDJPY thật bị lặp 50 dòng và có một dòng nan: kết quả y hệt tệp sạch, và hai cờ nói đã bỏ gì",
                  plain(rm_) == plain(ra) and any("50 dòng trùng giờ" in x_ for x_ in rm_["flags"]) and any("bỏ 1 dòng hỏng" in x_ for x_ in rm_["flags"]),
                  str(rm_["flags"][:3]))
            old4 = dict(clean[2], **{k_: clean[2][k_][:-30] for k_ in ("time", "open", "high", "low", "close", "volume", "closed")})
            rl = analyze(clean[0], clean[1], old4, "USDJPY", "margin", 7.0)
            check("nến USDJPY thật mà khung 4h thiếu 30 nến cuối: báo lệch thời điểm ở cờ đầu tiên và ngay đầu báo cáo",
                  [g_["role"] for g_ in rl["frame_lags"]] == ["context"] and 28 <= rl["frame_lags"][0]["missing"] <= 30
                  and rl["flags"][0].startswith("DỮ LIỆU LỆCH THỜI ĐIỂM: khung bối cảnh H4") and "LỆCH THỜI ĐIỂM" in format_report(rl).split("KHUNG")[0],
                  str(rl["frame_lags"]))
            px_ = clean[0]["close"][-1]
            pl_ = {"entry": px_, "stop": px_ - 1.0, "equity": 1000.0, "risk": 50.0}
            check("analyze: mức lỗ 5% vốn được nhắc đầu tiên trong phần kiểm tra kế hoạch; mức lỗ lớn hơn vốn, giá âm thì từ chối",
                  "5.0% vốn" in analyze(*clean, "USDJPY", "margin", 7.0, pl_)["plan_check"]["warnings"][0]
                  and bool(refuses(analyze, *clean, "USDJPY", "margin", 7.0, dict(pl_, risk=5000.0)))
                  and bool(refuses(analyze, *clean, "USDJPY", "margin", 7.0, dict(pl_, stop=-1.0))))
        else:
            print("SKIP các phép v1.12.2 trên nến USDJPY thật (fixture files not found)")

    print("\nResult:", "ALL PASSED" if fails == 0 else f"{fails} FAILED")
    return 0 if fails == 0 else 1


# ---------------------------------------------------------------- dòng lệnh

def resolve_frame_files(directory: str, symbol: str, asset_class: Optional[str], given: Dict[str, Optional[str]],
                        entry_on_primary: bool = False) -> Dict[str, Optional[str]]:
    """Chọn tệp CSV cho từng vai trò theo bộ khung của hồ sơ (FRAME_SETS), từ thư mục có tệp đặt tên theo khung (h4.csv, h1.csv, d1.csv,
    m15.csv). Tệp truyền riêng (given) thắng. Khung chính phải có; khung bối cảnh và khung vào lệnh thiếu thì để None (analyze có cờ nhắc)."""
    profile, _why = resolve_profile(asset_class, symbol)
    fs = FRAME_SETS[profile]
    pick = {role: os.path.join(directory, fs[role].lower() + ".csv") for role in ("primary", "entry", "context")}
    out: Dict[str, Optional[str]] = {}
    for role in ("primary", "entry", "context"):
        out[role] = given.get(role) or (pick[role] if os.path.isfile(pick[role]) else None)
    if entry_on_primary:
        out["entry"] = out["primary"]
    if not out["primary"]:
        raise ValueError(f"không thấy {pick['primary']} (khung chính của hồ sơ {profile} là {fs['primary']}); tải đủ khung hoặc truyền --primary")
    for role, vi in (("context", "bối cảnh"), ("entry", "vào lệnh")):
        if not out[role] and not (role == "entry" and entry_on_primary):
            sys.stderr.write(f"Lưu ý: không thấy {pick[role]} nên bỏ khung {vi} {fs[role]} (hồ sơ {profile}).\n")
    return out


def _usage() -> int:
    print(__doc__)
    return 2


def _force_utf8() -> None:
    """Buộc đầu ra UTF-8 để không sập khi chạy qua đường ống trên Windows (bảng mã mặc định cp1252)."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def _cmd_analyze(argv: List[str]) -> int:
    ap = argparse.ArgumentParser(prog="chart_calc.py analyze", add_help=True,
                                 description="Chạy trọn quy trình đọc biểu đồ trên các tệp CSV nến (chỉ dùng nến đã đóng).")
    ap.add_argument("--dir", help="thư mục chứa CSV đặt tên theo khung (h4.csv, h1.csv, d1.csv, m15.csv): tự chọn đúng khung chính, khung vào "
                                  "lệnh, khung bối cảnh theo bộ khung của hồ sơ (crypto: h4, h1, d1 · FX: h1, m15, h4); tệp truyền riêng thắng")
    ap.add_argument("--entry-on-primary", action="store_true",
                    help="vào lệnh ngay trên khung chính (dùng với --dir; không có --dir thì truyền cùng tệp cho --primary và --entry-frame)")
    ap.add_argument("--primary", help="CSV khung chính (crypto: H4 · FX: H1); bắt buộc nếu không có --dir")
    ap.add_argument("--entry-frame", help="CSV khung vào lệnh (crypto: H1 · FX: M15); vào lệnh ngay trên khung chính thì truyền cùng tệp với --primary")
    ap.add_argument("--context", help="CSV khung bối cảnh, cùng khung chính đọc xu hướng chính (crypto: D1 · FX: H4); nên có")
    ap.add_argument("--context-warn-only", action="store_true",
                    help="khung bối cảnh ngược khung chính thì chỉ cảnh báo, không ép đứng ngoài (hành vi của v1.3)")
    ap.add_argument("--symbol", default="?", help="tên mã, chỉ để hiển thị")
    ap.add_argument("--market", choices=("spot", "margin"), default="spot", help="spot: không bán khống (mặc định)")
    ap.add_argument("--tz", type=float, default=0.0, help="múi giờ hiển thị so với UTC, ví dụ 7")
    ap.add_argument("--drop-last", action="store_true", help="bỏ nến cuối (dùng khi CSV không có cột closed)")
    ap.add_argument("--json", action="store_true", help="in kết quả JSON đầy đủ thay vì văn bản")
    ap.add_argument("--entry", type=float, help="giá vào lệnh dự kiến, để kiểm tra RR và khối lượng")
    ap.add_argument("--stop", type=float, help="giá dừng lỗ dự kiến")
    ap.add_argument("--equity", type=float, help="vốn, để tính khối lượng")
    ap.add_argument("--risk", type=float, help="mức lỗ chấp nhận mỗi lệnh, cùng đơn vị với vốn")
    ap.add_argument("--asset-class", choices=("auto", "crypto", "fx", "gold"), default="auto",
                    help="hồ sơ tham số: auto (mặc định, đoán theo tên mã: XAUUSD là gold, cặp tiền như USDJPY, EUR/USD là fx, còn lại "
                         "crypto), crypto, fx hoặc gold")
    ap.add_argument("--flat-pct", type=float, help="ghi đè: EMA 89 phẳng khi đổi dưới X%% trong 20 nến (dùng cách đo phần trăm)")
    ap.add_argument("--flat-atr", type=float, help="ghi đè: EMA 89 phẳng khi đổi dưới K lần ATR trong 20 nến (dùng cách đo ATR)")
    ap.add_argument("--cap-pct", type=float, help="ghi đè trần khối lượng, %% vốn mỗi lệnh (0 = không đặt trần)")
    ap.add_argument("--fee", type=float,
                    help="phí sàn mỗi chiều, %% giá trị lệnh (mặc định: crypto 0.1, XAUUSD 0.005, cặp tiền và mã khác 0); 0 = không tính")
    ap.add_argument("--spread-pips", type=float,
                    help="spread và hoa hồng quy ra pip, khứ hồi: cặp tiền mặc định 2; XAUUSD mặc định 0 (1 pip vàng = 0.10 USD/oz); 0 = không tính")
    a = ap.parse_args(argv)
    if (a.fee is not None and a.fee < 0) or (a.spread_pips is not None and a.spread_pips < 0):
        raise ValueError("--fee và --spread-pips không được âm")
    paths = {"primary": a.primary, "entry": a.entry_frame, "context": a.context}
    if a.dir:
        paths = resolve_frame_files(a.dir, a.symbol, a.asset_class, paths, a.entry_on_primary)
    elif a.entry_on_primary:
        raise ValueError("--entry-on-primary chỉ dùng cùng --dir; không có --dir thì truyền cùng tệp cho --primary và --entry-frame")
    if not paths["primary"]:
        raise ValueError("thiếu khung chính: truyền --primary TỆP.csv hoặc --dir THƯ_MỤC")
    a.primary, a.entry_frame, a.context = paths["primary"], paths["entry"], paths["context"]
    load = lambda p: closed_only(load_ohlcv(p, a.drop_last)) if p else None  # noqa: E731
    primary = load(a.primary)
    ov: Dict[str, object] = {}
    if a.flat_atr is not None:
        ov["flat_atr"] = a.flat_atr
    elif a.flat_pct is not None:
        ov.update({"flat_pct": a.flat_pct, "flat_atr": None})          # chọn cách đo phần trăm thì bỏ cách đo ATR của hồ sơ
    if a.cap_pct is not None:
        ov["max_pct_equity"] = a.cap_pct / 100.0 if a.cap_pct > 0 else None
    if a.context_warn_only:
        ov["context_gate"] = False
    if a.fee is not None:
        ov["fee_pct_side"] = a.fee
    if a.spread_pips is not None:
        ov["spread_pips"] = a.spread_pips
    res = analyze(primary, load(a.entry_frame), load(a.context), a.symbol, a.market, a.tz,
                  {"entry": a.entry, "stop": a.stop, "equity": a.equity, "risk": a.risk},
                  asset_class=a.asset_class, overrides=ov)
    print(json.dumps(res, ensure_ascii=False, indent=1, default=str) if a.json else format_report(res))
    return 0


def main(argv: List[str]) -> int:
    _force_utf8()
    if len(argv) < 2:
        return _usage()
    cmd = argv[1]
    if cmd in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    try:
        if cmd == "selftest":
            return selftest()
        if cmd == "analyze":
            return _cmd_analyze(argv[2:])
        if cmd == "depth" and len(argv) == 5:
            start, end, ext = map(float, argv[2:5])
            d = retracement_depth(start, end, ext)
            print(f"depth = {d:.2%} -> {classify_depth(d)}")
            return 0
        if cmd == "ext" and len(argv) == 5:
            p0, p1, p2 = map(float, argv[2:5])
            for L, v in fib_extension(p0, p1, p2, (0.618, 1.0, 1.618, 2.618, 3.618)).items():
                print(f"{L:>6}: {v:.8g}")
            return 0
        if cmd == "size" and len(argv) in (6, 7):
            eq, risk, entry, stop = map(float, argv[2:6])
            note = check_money(eq, risk)
            if note:
                print("CẢNH BÁO:", note)
            cap_pct = float(argv[6]) if len(argv) == 7 else 100.0 * float(PARAMS["max_pct_equity"])
            r = position_size(eq, risk, entry, stop, cap_pct / 100.0 if cap_pct > 0 else None)
            print(f"stop {r['stop_pct']:.2%} -> notional {r['notional']:.2f}"
                  f"{' (đã chặn trần)' if r['capped'] else ''}; mất nếu dính dừng lỗ: {r['loss_if_stopped']:.2f} "
                  f"(chưa gồm phí; analyze --entry --stop thì có)")
            return 0
        if cmd == "trend" and len(argv) == 3:
            with open(argv[2], newline="", encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            closes = [float(r["close"]) for r in rows]
            print(trend_state(closes))
            return 0
    except (ValueError, KeyError, OSError) as exc:
        print("Lỗi:", exc)
        return 1
    return _usage()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
