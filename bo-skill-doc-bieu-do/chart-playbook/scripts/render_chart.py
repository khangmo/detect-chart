#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""render_chart.py - vẽ hình minh họa cho nhận định (bộ skill chart-*).

Đọc kết quả `chart_calc.py analyze --json` cùng các tệp CSV nến, vẽ tối đa ba hình PNG:
  - khung chính (crypto: H4 · FX: H1): nến, EMA 34/89, cấu trúc C1/C2, mức giá, vùng, mũi tên kịch bản, MACD, khối lượng;
  - khung vào lệnh (crypto: H1 · FX: M15; hoặc ngay trên khung chính): trạng thái setup A, dừng lỗ, RR tới các cản gần;
  - khung bối cảnh (crypto: D1 · FX: H4): nhịp đi lớn, mức vừa thủng hoặc còn giữ, thẻ thống kê; cùng khung chính đọc xu hướng chính.
Tên tệp: SYMBOL_THOIDIEM_KHUNG.png (ví dụ USDJPY_20261217-1000_15m.png); hình vào lệnh ngay trên khung chính thêm đuôi _vao-lenh.
Hình lưu vào "nhận định/<MÃ>/" trong thư mục làm việc (một thư mục chung, mỗi mã một thư mục con), hoặc vào --out nếu truyền.
Mọi con số trên hình lấy từ kết quả phân tích và dữ liệu nến; không tự đặt số. Mũi tên là kịch bản có điều kiện,
không phải dự báo. Cần thư viện matplotlib (tùy chọn): thiếu thì thoát với mã 3 và agent trình bày bằng chữ.

Cách dùng:
  python render_chart.py auto --analysis a.json --primary h4.csv [--entry-frame h1.csv] [--context d1.csv]
                              [--out THU_MUC] [--exchange NGUỒN] [--headline "dòng KẾT LUẬN"] [--only primary,entry,context]
  python render_chart.py plan --spec ke-hoach.json --analysis a.json --dir THU_MUC_CSV [--out THU_MUC]     (hình kế hoạch, v1.9)
  (auto và plan nhận thêm --keep N: số bộ hình mới nhất giữ lại cho mỗi mã ở thư mục mặc định, mặc định 1, 0 là không dọn; v1.9.2)
  python render_chart.py prune [--root "nhận định"] [--symbol MÃ] [--keep N] [--apply]                     (dọn bộ hình cũ, v1.9.2)
  python render_chart.py selftest
Hình kế hoạch (plan): một hình cho một cặp CÓ KẾ HOẠCH hoặc SẮP KÍCH HOẠT, vẽ điểm vào, dừng lỗ, mục tiêu và đường đi bằng đường thẳng có
mũi tên; tên tệp có đuôi _ke-hoach. Chỉ vẽ kế hoạch đã tính sẵn (scan_fx.py ghi ke-hoach.json), không tự tính số.
Dọn hình cũ (v1.9.2, [ADD]): khi lưu vào thư mục mặc định (không truyền --out), auto và plan chỉ giữ --keep bộ hình mới nhất của mã (mặc định 1;
một bộ là mọi hình cùng mã và cùng mốc nến) và xóa các bộ cũ hơn, để thư mục không tăng mãi. Chỉ xóa tệp có đúng mẫu tên do chính script đặt:
tệp tự đặt tên, tệp của mã khác và thư mục --out không bị đụng; bộ vừa vẽ không bao giờ bị xóa. `prune` dọn các bộ cũ đã có (không có --apply
thì chỉ liệt kê). Mốc được so theo chuỗi nên giả định các lần chạy dùng cùng múi giờ.
Nguồn ghi trên hình (--exchange) mặc định là Binance với crypto và Yahoo Finance với FX (theo hồ sơ trong kết quả phân tích); XAUUSD
thì lấy nguồn trong kết quả (cột source của CSV, fetch_gold.py ghi "chỉ số Binance XAUUSDT"), không có thì ghi "CSV (nguồn không ghi)".
Dữ liệu lấy từ nơi khác (broker, TradingView) thì nêu rõ để hình không ghi sai nguồn. Dữ liệu không có khối lượng (FX, vàng) thì ô
khối lượng ghi chú thay vì vẽ cột; hồ sơ FX, hồ sơ vàng hoặc tham số bị ghi đè được nêu ở chân hình.
Python đang dùng thiếu matplotlib thì script tự chạy lại bằng Python khác có thư viện này (v1.12.4): biến CHART_PYTHON, đường dẫn ghi trong
chart-playbook/python-ve-hinh.txt, hoặc .venv ở thư mục gói hay kho gốc.
Mã thoát: 0 xong · 1 selftest lỗi (prune: có tệp không xóa được) · 2 lỗi dữ liệu hoặc đối số · 3 thiếu matplotlib (prune không cần matplotlib).
"""
from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import textwrap
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:                      # chạy bằng python -I thì thư mục của script không tự vào sys.path
    sys.path.insert(0, HERE)
import chart_calc as cc  # noqa: E402

def _add_user_site():
    """python -I bỏ qua thư mục cài bằng "pip install --user", nên matplotlib cài kiểu đó không thấy: thêm thư mục ấy vào CUỐI
    sys.path (thư viện chuẩn và thư viện hệ thống vẫn được ưu tiên). Không làm gì khi chạy với -S (tự kiểm giả lập máy thiếu thư viện)."""
    if sys.flags.no_user_site and not sys.flags.no_site and importlib.util.find_spec("matplotlib") is None:
        import site
        user = site.getusersitepackages()
        if os.path.isdir(user) and user not in sys.path:
            sys.path.append(user)


_add_user_site()
try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    from matplotlib.collections import PolyCollection
    from matplotlib.colors import to_rgba
    from matplotlib.gridspec import GridSpec
    from matplotlib.patches import Rectangle, FancyBboxPatch
    from matplotlib.ticker import FuncFormatter, MaxNLocator, MultipleLocator
    from matplotlib.transforms import IdentityTransform
    HAVE_MPL = True
except ImportError:
    HAVE_MPL = False

UP, DOWN = "#26a69a", "#ef5350"
C34, C89 = "#ff9800", "#2962ff"
INK, MUTED, GRID = "#131722", "#6b7280", "#e9ebf0"
PURPLE, NAVY, RED, BROWN = "#7b1fa2", "#1a237e", "#c62828", "#8d6e63"
TF_NAME = {"M1": "1m", "M5": "5m", "M15": "15m", "M30": "30m", "H1": "1h", "H2": "2h", "H4": "4h", "H6": "6h",
           "H12": "12h", "D1": "1d", "W1": "1w"}
WINDOW = {"M15": 120, "M30": 110, "H1": 100, "H2": 96, "H4": 84, "H6": 80, "H12": 90, "D1": 200, "W1": 100}
# khung bối cảnh cho nhìn xa hơn: ở bộ khung FX khung bối cảnh là H4 (84 nến chỉ được 14 ngày giao dịch), nên dài hơn
WINDOW_CTX = {"H1": 168, "H2": 130, "H4": 150, "H6": 120, "H12": 120}
SECS = {"M1": 60, "M5": 300, "M15": 900, "M30": 1800, "H1": 3600, "H2": 7200, "H4": 14400, "H6": 21600, "H12": 43200,
        "D1": 86400, "W1": 604800}
FOOT = ("Mũi tên là kịch bản có điều kiện, không phải dự báo · Không phải lời khuyên đầu tư · Dữ liệu nến đã đóng · "
        "Bộ skill chart-* v{v} (Dow + EMA 34/89 + Fibonacci)")
FIG_W, FIG_H = 14.0, 8.6
AX_LEFT, AX_RIGHT = 0.035, 0.925


# ---------------------------------------------------------------- tiện ích số và thời gian
def nice_step(span, target=9):
    raw = max(span, 1e-12) / target
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 2.5, 5, 10):
        if raw <= m * mag + 1e-15:
            return m * mag
    return 10 * mag


def step_decimals(step):
    for k in range(0, 9):
        if abs(step * 10 ** k - round(step * 10 ** k)) < 1e-7:
            return k
    return 8


def parse_tz(s):
    try:
        t = str(s).upper().replace("UTC", "").strip()
        return float(t) if t else 0.0
    except ValueError:
        return 0.0


def load_frame(path, dropped):
    """(nến, số lẻ của giá) của một khung, đọc bằng chính hàm của chart_calc: cùng cách bỏ dòng hỏng và dòng trùng giờ thì số thứ tự nến trên
    hình mới khớp kết quả analyze."""
    src = cc.load_ohlcv(path)
    keys = ("time", "open", "high", "low", "close", "volume", "closed")
    bars = [dict(zip(("t", "o", "h", "l", "c", "v", "closed"), row)) for row in zip(*(src[k] for k in keys))]
    extra = int(dropped or 0) - sum(1 for b in bars if not b["closed"])   # analyze đã bỏ thêm nến (vd. --drop-last)
    for b in reversed(bars):
        if extra <= 0:
            break
        if b["closed"]:
            b["closed"] = False
            extra -= 1
    return bars, src["decimals"]


def drop_flat_bars(ctx, role):
    """Bỏ nến đứng im đã đóng khỏi một khung của hình rồi tính lại EMA, MACD. Dùng cho hình kế hoạch TPS: tps.py dò trên nến đã bỏ nến đứng im,
    hình phải cùng bộ nến thì đường xu hướng (độ dốc tính theo số nến) mới đúng chỗ."""
    frame = ctx.frames.get(role)
    if frame:
        frame["bars"] = [b for b in frame["bars"] if not b["closed"] or b["h"] > b["l"]]
        frame["ind"] = indicators(frame["bars"])


def indicators(bars):
    """EMA 34/89 và MACD của các nến đã đóng, tính bằng chart_calc nên đường trên hình trùng số trong kết quả analyze; chỗ chưa đủ nến là nan
    (matplotlib bỏ trống)."""
    cl = [b["c"] for b in bars if b["closed"]]
    line, sig, hist = cc.macd(cl)
    rows = dict(e34=cc.ema(cl, 34), e89=cc.ema(cl, 89), macd=line, sig=sig, hist=hist)
    return dict({k: [math.nan if x is None else x for x in v] for k, v in rows.items()}, n_closed=len(cl))


def local(b, tz):
    return None if b is None or b["t"] is None else b["t"] + timedelta(hours=tz)


def dm(d):
    return f"{d.day}/{d.month}" if d else "?"


def dmt(d):
    """Ngày/tháng kèm giờ: dùng cho khung nhỏ hơn 1 ngày, nơi một ngày có nhiều nến nên chỉ ghi ngày thì chưa chỉ ra nến nào."""
    return f"{d.day}/{d.month} {d.hour:02d}:{d.minute:02d}" if d else "?"


def frame_secs(ctx, role):
    """Độ dài một nến (giây) của khung; kết quả analyze cũ (trước v1.4) chưa có bar_seconds thì suy ra từ nhãn khung."""
    s = ctx.fr[role].get("bar_seconds")
    return s if s else SECS.get(ctx.fr[role]["label"], 86400)


def date_fmt(ctx, role):
    return dm if frame_secs(ctx, role) >= 86400 else dmt


# ---------------------------------------------------------------- bối cảnh dùng chung
class Ctx:
    pass


def resolve_paths(args, a):
    """Tệp CSV cho từng vai trò. Tệp truyền riêng (--primary, --entry-frame, --context) thắng; không có thì với --dir lấy theo nhãn khung ghi
    trong kết quả phân tích (H1 -> h1.csv, M15 -> m15.csv...), nên không thể nhầm vai trò giữa crypto và FX. Vào lệnh ngay trên khung chính
    thì tệp vào lệnh chính là tệp khung chính."""
    paths = {"primary": args.primary, "entry": args.entry_frame, "context": args.context}
    d = getattr(args, "dir", None)
    if d:
        for role in paths:
            fr = (a.get("frames") or {}).get(role)
            if not paths[role] and fr:
                cand = os.path.join(d, fr["label"].lower() + ".csv")
                if os.path.isfile(cand):
                    paths[role] = cand
        if (a.get("frame_set") or {}).get("entry_on_primary") and paths["primary"]:
            paths["entry"] = paths["primary"]
    return paths


def default_exchange(a):
    """Nguồn ghi trên hình khi không truyền --exchange: nguồn ghi trong kết quả phân tích (cột source của CSV), rồi theo loại tài sản
    (crypto: Binance, FX: Yahoo Finance, đúng với fetch_klines.py và fetch_fx.py; vàng không rõ nguồn thì nói là không rõ, vì Yahoo và
    Binance spot đều không có XAUUSD). Dữ liệu từ nơi khác (broker, TradingView) thì truyền --exchange để hình không ghi sai nguồn."""
    label = (a.get("data_source") or {}).get("label")
    if label:
        return label
    if (a.get("costs") or {}).get("kind") == "gold":
        return "CSV (nguồn không ghi)"
    return "Yahoo Finance" if (a.get("asset_class") or {}).get("profile") == "fx" else "Binance"


def build_ctx(args):
    with open(args.analysis, encoding="utf-8-sig") as fh:
        a = json.load(fh)
    c = Ctx()
    c.a, c.fr = a, a["frames"]
    c.tz = parse_tz(a.get("tz", "UTC+0"))
    c.symbol = a.get("asset") or "?"
    c.gold = (a.get("costs") or {}).get("kind") == "gold"
    c.exchange = args.exchange or default_exchange(a)
    c.headline = args.headline
    # vào lệnh ngay trên khung chính (analyze nhận ra hai tệp cùng dữ liệu): hình vào lệnh cùng khung với hình khung chính nên phải
    # đặt tên khác để không đè lên nhau
    c.entry_on_primary = bool((a.get("frame_set") or {}).get("entry_on_primary"))
    c.frames = {}
    paths = resolve_paths(args, a)
    for role, path in (("primary", paths["primary"]), ("entry", paths["entry"]), ("context", paths["context"])):
        if path and role in c.fr:
            bars, dec = load_frame(path, c.fr[role].get("dropped_open_bars", 0))
            c.frames[role] = dict(bars=bars, dec=dec, ind=indicators(bars))
    if "primary" not in c.frames:
        raise ValueError("thiếu khung chính (--primary hoặc --dir có tệp khung chính) hoặc kết quả phân tích không có khung chính")
    c.dec = max(f["dec"] for f in c.frames.values())
    finest = c.frames.get("entry") or c.frames["primary"]
    c.cur = finest["bars"][-1]["c"]
    bias = (a.get("bias") or {}).get("bias", "STAND_ASIDE")
    c.bias = bias
    c.dirn = -1 if bias == "SHORT_ONLY" else (1 if bias == "LONG_ONLY" else 0)     # chiều có lợi: -1 bán, +1 mua
    pt = (a.get("bias") or {}).get("primary_trend")
    c.lean = c.dirn or (-1 if pt == "DOWN" else (1 if pt == "UP" else 0))
    setups = a.get("setups") or {}
    c.setupA = setups.get("A") or {}
    det = (setups.get("B") or {}).get("detail") or {}
    c.plan, c.stateB = det.get("plan"), (det.get("status") or {}).get("state")
    c.reasonB = (det.get("status") or {}).get("reason") or ""
    c.deep = (det.get("status") or {}).get("deep")                 # độ hồi C2 khi từ 80% trở lên: Down thang chi tiết không còn giá trị
    c.costs = a.get("costs")                                       # JSON của bản cũ không có: coi như không tính phí
    c.cycle = a.get("cycle")
    if c.lean <= 0:
        c.W = dict(p1="đáy C1", p2="đỉnh C2", act="bán", cond="dưới", inv="trên", pull="hồi lên", zone="Vùng hồi để bán lại")
    else:
        c.W = dict(p1="đỉnh C1", p2="đáy C2", act="mua", cond="trên", inv="dưới", pull="lùi xuống", zone="Vùng lùi để mua lại")
    return c


def tf(ctx, role):
    return TF_NAME.get(ctx.fr[role]["label"], ctx.fr[role]["label"])


def fmt(ctx, v):
    return f"{v:.{ctx.dec}f}"


def slope_word(tr):
    """Mô tả độ dốc EMA 89 theo ĐÚNG cách đo mà phân tích đã dùng (phần trăm giá hoặc ATR), kèm bội số ATR nếu có."""
    s, a = tr["ema_slow_change_pct"], tr.get("ema_slow_change_atr")
    if tr.get("flat_rule") == "atr" and a is not None and tr.get("flat_atr") is not None:
        w = "đi ngang" if abs(a) < tr["flat_atr"] else ("dốc xuống" if a < 0 else "dốc lên")
    else:
        w = "đi ngang" if abs(s) < tr["flat_pct"] else ("dốc xuống" if s < 0 else "dốc lên")
    return f"{w} {s:+.1f}%/20 nến" + (f" ({a:+.1f} ATR)" if a is not None else "")


def value_zone(ctx):
    """Vùng giá khung vào phải chạm tới để có nhịp hồi: từ EMA gần giá nhất tới đỉnh/đáy C2 (P2)."""
    ent = ctx.fr.get("entry")
    if not ent or ctx.dirn == 0:
        return None
    e_lo, e_hi = sorted((ent["ema34"], ent["ema89"]))
    atr_e = ent["atr14"]
    p2 = ctx.plan["anchors"]["P2"] if ctx.plan else None
    if ctx.dirn < 0:
        return e_lo, (p2 if p2 is not None and p2 > e_lo else e_lo + 3 * atr_e)
    return (p2 if p2 is not None and p2 < e_hi else e_hi - 3 * atr_e), e_hi


# ---------------------------------------------------------------- đặt nhãn không chồng nhau
class Placer:
    """Đặt nhãn chữ sao cho không chồng nhau: thử dịch theo chiều dọc, hết cách thì bỏ nhãn ưu tiên thấp."""

    def __init__(self, ax):
        self.ax = ax
        self.r = ax.figure.canvas.get_renderer()
        self.boxes = []
        self.tags = []

    def _px(self, x, y):
        return self.ax.transData.transform((x, y))

    def _data(self, X, Y):
        return self.ax.transData.inverted().transform((X, Y))

    def block_path(self, pts, pad=8):
        for (xa, ya), (xb, yb) in zip(pts[:-1], pts[1:]):
            (XA, YA), (XB, YB) = self._px(xa, ya), self._px(xb, yb)
            steps = max(2, int(max(abs(XB - XA), abs(YB - YA)) / 10))
            for s in range(steps + 1):
                X, Y = XA + (XB - XA) * s / steps, YA + (YB - YA) * s / steps
                self.boxes.append((X - pad, Y - pad, X + pad, Y + pad))

    def register(self, t, pad=2):
        bb = t.get_window_extent(self.r)
        self.boxes.append((bb.x0 - pad, bb.y0 - pad, bb.x1 + pad, bb.y1 + pad))

    def block_box(self, x0, y0, x1, y1, pad=3):
        (X0, Y0), (X1, Y1) = self._px(x0, y0), self._px(x1, y1)
        self.boxes.append((min(X0, X1) - pad, min(Y0, Y1) - pad, max(X0, X1) + pad, max(Y0, Y1) + pad))

    def _hit(self, bb):
        """Chồng lên nhãn đã đặt, hoặc nằm ngoài khung vẽ chính (nhãn không được tràn ra khu tiêu đề hay trục)."""
        ab = self.ax.get_window_extent()
        if bb.y1 > ab.y1 or bb.y0 < ab.y0 or bb.x0 < ab.x0 - 2 or bb.x1 > ab.x1 + 2:
            return True
        return any(not (bb.x1 < o[0] or bb.x0 > o[2] or bb.y1 < o[1] or bb.y0 > o[3]) for o in self.boxes)

    def _make(self, x, y, s, color, ha, va, size, bold, bg):
        return self.ax.text(x, y, s, ha=ha, va=va, fontsize=size, color=color, fontweight="bold" if bold else "normal",
                            linespacing=1.3, zorder=8,
                            bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="none", alpha=0.88) if bg else None)

    def text(self, x, y, s, color, ha="right", va="bottom", size=9, bold=False, prio=1, bg=True, alts=()):
        """Thử vị trí gốc rồi các vị trí thay thế (x, y, ha, va); mỗi vị trí chỉ dịch dọc tối đa hai nấc.
        Không có chỗ: nhãn ưu tiên thấp (prio <= 1) bị bỏ, nhãn ưu tiên cao vẫn đặt ở vị trí gốc."""
        for cx, cy, cha, cva in [(x, y, ha, va)] + list(alts):
            t = self._make(cx, cy, s, color, cha, cva, size, bold, bg)
            bb = t.get_window_extent(self.r)
            if not self._hit(bb):
                self.boxes.append((bb.x0 - 2, bb.y0 - 2, bb.x1 + 2, bb.y1 + 2))
                return t
            for k in range(1, 5):
                dy = (bb.height + 4) * ((k + 1) // 2) * (1 if k % 2 else -1)
                X, Y = self._px(cx, cy)
                t.set_position((cx, self._data(X, Y + dy)[1]))
                bb2 = t.get_window_extent(self.r)
                if not self._hit(bb2):
                    self.boxes.append((bb2.x0 - 2, bb2.y0 - 2, bb2.x1 + 2, bb2.y1 + 2))
                    return t
            t.remove()
        if prio <= 1:
            return None
        t = self._make(x, y, s, color, ha, va, size, bold, bg)
        bb = t.get_window_extent(self.r)
        self.boxes.append((bb.x0 - 2, bb.y0 - 2, bb.x1 + 2, bb.y1 + 2))
        return t

    def tag(self, y, text, color, prio=1):
        self.tags.append((prio, y, text, color))

    def flush_tags(self):
        placed = []
        for prio, y, text, color in sorted(self.tags, key=lambda t: -t[0]):
            Y = self._px(0, y)[1]
            if any(abs(Y - p) < 19 for p in placed):
                continue
            placed.append(Y)
            self.ax.annotate(text, xy=(1.0, y), xycoords=("axes fraction", "data"), xytext=(3, 0),
                             textcoords="offset points", ha="left", va="center", fontsize=9, color="white",
                             fontweight="bold", bbox=dict(boxstyle="square,pad=0.25", fc=color, ec="none"),
                             annotation_clip=False, zorder=12)
        # số trên trục nằm dưới một nhãn giá thì ẩn đi, tránh hai con số chồng nhau
        base = self.ax.yaxis.get_major_formatter()
        px = self._px
        self.ax.yaxis.set_major_formatter(FuncFormatter(
            lambda v, pos: "" if any(abs(px(0, v)[1] - p) < 18 for p in placed) else base(v, pos)))


# ---------------------------------------------------------------- khung nến
def style_axes(*axs):
    for a in axs:
        for s in ("top", "left"):
            a.spines[s].set_visible(False)
        for s in ("right", "bottom"):
            a.spines[s].set_color("#cfd3dc")
        a.tick_params(colors="#4b5563", labelsize=9, length=3)
        a.yaxis.tick_right()
        a.set_axisbelow(True)
        a.grid(True, color=GRID, lw=0.8)


def vol_fmt(v, p):
    return f"{v / 1e6:.1f}M" if v >= 1e6 else f"{v / 1e3:.0f}K"


CYCLE_WINDOW_MAX = 500     # khung chu kỳ: cửa sổ nới tối đa chừng này nến để thấy đầu chu kỳ
DENSE, MAX_BARS = 2, 300   # vẽ gấp DENSE lần số nến của bố cục (không quá MAX_BARS) để nến mảnh, nhìn được xa hơn
EMA_WARMUP = 89            # vẽ thêm nến cũng không lấn vào đoạn đầu dữ liệu, nơi EMA 89 chưa ổn định
BODY = 0.55                # bề ngang thân nến so với khoảng cách hai nến (đổi ra số px lẻ), phần còn lại là khe


def cycle_on(ctx, role):
    """Chu kỳ vẽ trên khung bối cảnh (khi analyze xác định chu kỳ ở đó và có điểm P0)."""
    cyc = getattr(ctx, "cycle", None)
    return cyc if (role == "context" and cyc and cyc.get("role") == "context" and cyc.get("p0")) else None


def layout_size(ctx, role):
    """Bề rộng bố cục tính bằng cột trên trục x: độ lệch của nhãn, mũi tên và vùng tô đều đo theo đơn vị này."""
    label = ctx.fr[role]["label"]
    base = WINDOW_CTX.get(label, WINDOW.get(label, 100)) if role == "context" else WINDOW.get(label, 100)
    cyc = cycle_on(ctx, role)
    if cyc:
        base = max(base, min(len(ctx.frames[role]["bars"]) - cyc["p0"]["i"] + 12, CYCLE_WINDOW_MAX))
    return min(base, len(ctx.frames[role]["bars"]) - 1)


def window_size(ctx, role):
    """Số nến được vẽ: nhiều hơn bề rộng bố cục để nến mảnh và nhìn được xa hơn."""
    base = layout_size(ctx, role)
    return max(base, min(base * DENSE, MAX_BARS, len(ctx.frames[role]["bars"]) - EMA_WARMUP))


def draw_candles(ax, xs, ohlc, colors, unit):
    """Nến đúng theo điểm ảnh: thân rộng số px lẻ, bấc 1 px nằm chính giữa. xs: cột của từng nến; ohlc: (mở, cao, thấp, đóng);
    unit: khoảng cách hai nến trên trục x. Chỉ gọi khi bố cục và giới hạn trục đã chốt. Không để matplotlib tự làm tròn: nó làm
    tròn nét và khối theo hai cách khác nhau nên bấc bị lệch sang mép thân."""
    px = ax.transData.transform
    slot = px((unit, 0))[0] - px((0, 0))[0]                             # khoảng cách hai nến, px
    half = max(1, int(slot * BODY / 2)) if slot >= 3 else 0             # thân rộng 2 * half + 1 px; dày quá mức thì chỉ còn vạch
    shapes, faces = [], []
    for x, (o, h, l, c), color in zip(xs, ohlc, colors):
        mid = math.floor(px((x, 0))[0])                                 # cột điểm ảnh ở giữa nến
        for low, high, side in ((l, h, 0), (min(o, c), max(o, c), half)):
            y0 = round(px((x, low))[1])
            y1 = max(y0 + 1, round(px((x, high))[1]))                   # ít nhất 1 px, để nến doji không biến mất
            shapes.append([(mid - side, y0), (mid + side + 1, y0), (mid + side + 1, y1), (mid - side, y1)])
            faces.append(color)
    ax.add_collection(PolyCollection(shapes, facecolors=faces, linewidths=0, transform=IdentityTransform(), snap=False, zorder=3),
                      autolim=False)


def make_base(ctx, role, n_future, ylim, panels=True):
    """Nền chung của các hình: nến, EMA 34/89 và (panels=True) ô khối lượng, ô MACD. panels=False (hình kế hoạch) chỉ có trục giá."""
    F = ctx.frames[role]
    bars, ind = F["bars"], F["ind"]
    n_show = window_size(ctx, role)
    n = layout_size(ctx, role)
    unit = n / n_show                                    # mỗi nến chiếm bấy nhiêu cột (bằng 1 khi dữ liệu quá ngắn để vẽ thêm)
    lo = len(bars) - n_show
    win = bars[lo:]

    def at(j):
        """Cột trên trục x của nến thứ j trong cửa sổ; nến cuối luôn ở cột n - 1."""
        return n - 1 - (n_show - 1 - j) * unit
    fig = plt.figure(figsize=(FIG_W, FIG_H), dpi=150, facecolor="white")
    if panels:
        gs = GridSpec(3, 1, figure=fig, height_ratios=[7, 1.1, 1.9], hspace=0.04, left=AX_LEFT, right=AX_RIGHT,
                      top=0.855, bottom=0.075)
        ax = fig.add_subplot(gs[0])
        axv = fig.add_subplot(gs[1], sharex=ax)
        axm = fig.add_subplot(gs[2], sharex=ax)
        style_axes(ax, axv, axm)
    else:
        gs = GridSpec(1, 1, figure=fig, left=AX_LEFT, right=AX_RIGHT, top=0.855, bottom=0.075)
        ax = fig.add_subplot(gs[0])
        axv = axm = None
        style_axes(ax)
    has_vol = any(b["v"] > 0 for b in win)          # FX và vài nguồn khác không có khối lượng: ghi chú thay vì vẽ cột 0
    ohlc, colors = [], []                            # nến vẽ sau cùng trong save(), theo điểm ảnh
    for j, b in enumerate(win):
        col = UP if b["c"] >= b["o"] else DOWN
        ohlc.append((b["o"], b["h"], b["l"], b["c"]))
        colors.append(to_rgba(col, 1.0 if b["closed"] else 0.5))
        if has_vol and axv is not None:
            axv.bar(at(j), b["v"], width=0.66 * unit, color=col, alpha=0.55 * (1.0 if b["closed"] else 0.55), linewidth=0)
    nc = ind["n_closed"]
    idx = list(range(max(lo, 0), nc))
    ex = [at(i - lo) for i in idx]
    ax.plot(ex, [ind["e34"][i] for i in idx], color=C34, lw=1.7, zorder=4)
    ax.plot(ex, [ind["e89"][i] for i in idx], color=C89, lw=2.1, zorder=4)
    if axm is not None:
        hs = [ind["hist"][i] for i in idx]
        axm.bar(ex, hs, width=0.66 * unit, color=[UP if v >= 0 else DOWN for v in hs], alpha=0.55, linewidth=0)
        axm.plot(ex, [ind["macd"][i] for i in idx], color=C89, lw=1.2, zorder=3)
        axm.plot(ex, [ind["sig"][i] for i in idx], color=C34, lw=1.2, zorder=3)
        axm.axhline(0, color=MUTED, lw=0.7)
    xr = n + n_future
    month_mode = ctx.fr[role]["label"] in ("D1", "W1")
    intraday = frame_secs(ctx, role) < 3600                    # M15, M30: cửa sổ chỉ dài 1-2 ngày nên đánh dấu theo giờ, không theo ngày
    ticks, prev = [], None
    if all(b["t"] is not None for b in win):
        if intraday:
            span_h = (win[-1]["t"] - win[0]["t"]).total_seconds() / 3600.0
            hstep = next((h for h in (1, 2, 3, 4, 6, 12) if span_h / h <= 8), 12)
            first_min = frame_secs(ctx, role) / 60.0
            for x, b in enumerate(win):
                d = local(b, ctx.tz)
                key = (d.year, d.month, d.day, d.hour)
                if d.hour % hstep == 0 and d.minute < first_min and key != prev:
                    ticks.append((at(x), d))
                    prev = key
        else:
            for x, b in enumerate(win):
                d = local(b, ctx.tz)
                key = (d.year, d.month) if month_mode else (d.year, d.month, d.day)
                if key != prev:
                    ticks.append((at(x), d.strftime("%m/%Y") if month_mode else d.strftime("%d/%m")))
                    prev = key
        cols_per_in = (xr + 1.5) / (FIG_W * (AX_RIGHT - AX_LEFT))
        min_gap = (0.78 if month_mode else (0.9 if intraday else 0.62)) * cols_per_in
        kept = []
        for t in reversed(ticks):
            if not kept or kept[-1][0] - t[0] >= min_gap:
                kept.append(t)
        ticks = list(reversed(kept))
        if intraday:                    # ghi ngày ở nhãn đầu và mỗi khi sang ngày khác, kể cả sau kỳ nghỉ không có nến 00:00
            ticks = [(x, d.strftime("%d/%m %H:%M" if i == 0 or d.date() != ticks[i - 1][1].date() else "%H:%M"))
                     for i, (x, d) in enumerate(ticks)]
    ax.set_xticks([t[0] for t in ticks])
    if axm is not None:
        axm.set_xticklabels([t[1] for t in ticks])
        ax.tick_params(labelbottom=False)
        axv.tick_params(labelbottom=False)
    else:
        ax.set_xticklabels([t[1] for t in ticks])
    ax.set_xlim(-1.5, xr)
    ax.set_ylim(*ylim)
    step = nice_step(ylim[1] - ylim[0])
    k = step_decimals(step)
    ax.yaxis.set_major_locator(MultipleLocator(step))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, p: f"{v:.{k}f}"))
    if axv is not None:
        if has_vol:
            axv.yaxis.set_major_locator(MaxNLocator(2, prune="upper"))
            axv.yaxis.set_major_formatter(FuncFormatter(vol_fmt))
        else:
            axv.set_yticks([])
            why = "giá chỉ số vàng, không có sổ lệnh tập trung" if ctx.gold else "thị trường FX phi tập trung"
            axv.text(0.5, 0.5, f"Không có dữ liệu khối lượng ({why})", transform=axv.transAxes,
                     ha="center", va="center", fontsize=9, color=MUTED)
    if axm is not None:
        axm.yaxis.set_major_locator(MaxNLocator(3))
        axm.yaxis.set_major_formatter(FuncFormatter(lambda v, p: f"{v:.{max(2, min(ctx.dec, 4))}f}"))
    return dict(fig=fig, ax=ax, axv=axv, axm=axm, win=win, lo=lo, n=n, nbar=n_show, at=at, unit=unit, xr=xr, ind=ind,
                bars=bars, role=role, dec=ctx.dec, pl=Placer(ax), has_vol=has_vol,
                candles=([at(j) for j in range(n_show)], ohlc, colors, unit))


def pick_ylim(ctx, role, prices, side, cap_atr=9.0, cap=True, ext=0.30):
    """Khoảng giá hiển thị: nến trong cửa sổ (cắt phần quá xa giá hiện tại), các mức cần vẽ, và chỗ cho thẻ chú thích.
    side > 0: thẻ đặt phía trên (chừa chỗ ở trên); side <= 0: thẻ đặt phía dưới."""
    n_show = window_size(ctx, role)
    win = ctx.frames[role]["bars"][-n_show:]
    atr = ctx.fr[role]["atr14"]
    hi, lo = max(b["h"] for b in win), min(b["l"] for b in win)
    if cap:
        cap_atr *= n_show / layout_size(ctx, role)          # vẽ thêm nến thì nới mức cắt theo, kẻo nến cũ bị xén
        hi, lo = min(hi, ctx.cur + cap_atr * atr), max(lo, ctx.cur - cap_atr * atr)
    for p in prices:
        hi, lo = max(hi, p), min(lo, p)
    span = hi - lo
    return lo - (ext if side <= 0 else 0.08) * span, hi + (ext if side > 0 else 0.08) * span


def card(B, x, y, color, head, lines, anchor="bl", size=9):
    """Khung chữ có viền, kích thước tự đo theo chữ. Trả về (x0, y0, x1, y1) theo tọa độ dữ liệu."""
    ax, r = B["ax"], B["pl"].r
    th = ax.text(x, y, head, fontsize=size + 0.5, fontweight="bold", color=color, ha="left", va="bottom", zorder=9)
    tb = ax.text(x, y, "\n".join(lines), fontsize=size, color=INK, ha="left", va="bottom", linespacing=1.45, zorder=9)
    bh, bb_ = th.get_window_extent(r), tb.get_window_extent(r)
    pad, gap = 14, 7
    w_px = max(bh.width, bb_.width) + 2 * pad
    h_px = bh.height + gap + bb_.height + 2 * pad
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    box = ax.get_window_extent()
    ux, uy = (x1 - x0) / box.width, (y1 - y0) / box.height
    w, h = w_px * ux, h_px * uy
    yb = y if anchor == "bl" else y - h
    ax.add_patch(FancyBboxPatch((x, yb), w, h, boxstyle=f"round,pad=0,rounding_size={9 * ux}", fc="white", ec=color,
                                lw=1.8, zorder=8, mutation_aspect=uy / ux))
    th.set_position((x + pad * ux, yb + h - pad * uy))
    th.set_va("top")
    tb.set_position((x + pad * ux, yb + pad * uy))
    tb.set_va("bottom")
    B["pl"].block_box(x, yb, x + w, yb + h, pad=3)
    return x, yb, x + w, yb + h


def free_corner(win, ylim, h_frac=0.30, avoid=()):
    """Chọn góc trái trên hoặc trái dưới ít bị nến che hơn để đặt thẻ (win: các nến trong cửa sổ hiển thị).
    avoid: các điểm (chỉ số nến, giá) không được để thẻ che, ví dụ hai đầu mũi tên nhịp đi lớn."""
    x_end = int(len(win) * 0.5)
    top_band = (ylim[1] - h_frac * (ylim[1] - ylim[0]), ylim[1])
    bot_band = (ylim[0], ylim[0] + h_frac * (ylim[1] - ylim[0]))

    def cnt(band):
        n_ = sum(1 for b in win[:x_end] if b["l"] < band[1] and b["h"] > band[0])
        return n_ + 40 * sum(1 for x, p in avoid if x < x_end and band[0] <= p <= band[1])
    return "top" if cnt(top_band) < cnt(bot_band) else "bottom"


def place_cards(B, ctx, cards, ylim, which, corner=None):
    if not cards:
        return
    if corner is None:
        corner = "top" if ctx.lean > 0 else "bottom"
    x = 1.5
    for color, head, lines in cards:
        y = ylim[1] - 0.03 * (ylim[1] - ylim[0]) if corner == "top" else ylim[0] + 0.03 * (ylim[1] - ylim[0])
        bx = card(B, x, y, color, head, lines, anchor="tl" if corner == "top" else "bl")
        x = bx[2] + 2.0


def hline(ax, y, x0, x1, color, ls="--", lw=1.3, z=2):
    ax.hlines(y, x0, x1, colors=color, linestyles=ls, linewidth=lw, alpha=0.95, zorder=z)


def path_arrow(B, pts, color, lw=2.8):
    ax = B["ax"]
    ax.plot([p[0] for p in pts[:-1]], [p[1] for p in pts[:-1]], color=color, lw=lw, solid_capstyle="round",
            solid_joinstyle="round", zorder=7)
    ax.annotate("", xy=pts[-1], xytext=pts[-2],
                arrowprops=dict(arrowstyle="-|>", color=color, lw=lw, shrinkA=0, shrinkB=0, mutation_scale=22), zorder=7)
    ax.plot(pts[0][0], pts[0][1], marker="o", ms=8.5, mfc="white", mec=color, mew=2.3, zorder=9, ls="none")
    B["pl"].block_path(pts)


def badge(B, x, y, text, color):
    t = B["ax"].text(x, y, text, ha="center", va="center", fontsize=10, fontweight="bold", color="white",
                     bbox=dict(boxstyle="circle,pad=0.28", fc=color, ec="white", lw=1.2), zorder=11)
    B["pl"].register(t, pad=3)


def seg_badge(B, p, q, text, color, dx):
    badge(B, (p[0] + q[0]) / 2 + dx, (p[1] + q[1]) / 2, text, color)


def legend_row(B, extra=""):
    ax, ind, d = B["ax"], B["ind"], B["dec"]
    pl = B["pl"]
    t89 = ax.text(0.995, 0.985, f"EMA 89  {ind['e89'][-1]:.{d}f}", transform=ax.transAxes, ha="right", fontsize=10,
                  fontweight="bold", color=C89, va="top")
    pl.register(t89)
    x0 = ax.transAxes.inverted().transform((t89.get_window_extent(pl.r).x0, 0))[0]
    pl.register(ax.text(x0 - 0.015, 0.985, f"EMA 34  {ind['e34'][-1]:.{d}f}", transform=ax.transAxes, ha="right",
                        fontsize=10, fontweight="bold", color=C34, va="top"))
    if extra:
        B["pl"].register(ax.text(0.995, 0.93, extra, transform=ax.transAxes, ha="right", fontsize=9, color=MUTED, va="top"))
    if B["axm"] is None:                                            # hình kế hoạch: không có ô MACD và khối lượng
        return
    m, s, h = ind["macd"][-1], ind["sig"][-1], ind["hist"][-1]
    dd = max(2, min(d + 1, 5))
    B["axm"].text(0.995, 0.93, f"MACD 12 26 9   {m:+.{dd}f}   {s:+.{dd}f}   {h:+.{dd}f}", transform=B["axm"].transAxes,
                  ha="right", fontsize=9, color=MUTED, va="top", zorder=8,
                  bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.85))
    if B["has_vol"]:
        B["axv"].text(0.995, 0.88, "Khối lượng", transform=B["axv"].transAxes, ha="right", fontsize=9, color=MUTED, va="top")


def header(B, ctx, role, title_tf, banner):
    fig = B["fig"]
    running = not B["bars"][-1]["closed"]
    cost_note = None if role == "context" else (getattr(ctx, "costs", None) or {}).get("text")    # hình bối cảnh không có RR
    sub = (f"Nến đã đóng đến {ctx.fr[role]['last_close_time']} (UTC{ctx.tz:+g})  ·  giá hiện tại {fmt(ctx, ctx.cur)}"
           + (f"  ·  RR {cost_note}" if cost_note else "")
           + ("  ·  nến cuối (mờ) đang chạy" if running else ""))
    fig.text(0.037, 0.985, f"{ctx.symbol} · {title_tf} · {ctx.exchange}", fontsize=18, fontweight="bold", color=INK, va="top")
    fig.text(0.037, 0.945, sub, fontsize=10.5, color=MUTED, va="top")
    fig.text(0.5, 0.902, banner, fontsize=11, fontweight="bold", color="#5d4037", ha="center", va="center",
             bbox=dict(boxstyle="round,pad=0.45", fc="#fff8e1", ec="#f9a825", lw=1.4))
    fig.text(0.5, 0.012, FOOT.format(v=ctx.a.get("version", "?")), fontsize=8.5, color=MUTED, ha="center", va="bottom")
    note = param_note(ctx.a)
    if note:                                                        # hồ sơ khác crypto hoặc tham số bị ghi đè: nói rõ ngay trên hình
        fig.text(0.5, 0.036, note[0], fontsize=8.5, color=note[1], ha="center", va="bottom", fontweight="bold")


def param_note(a):
    """(dòng chữ, màu) cho chân hình khi phân tích không dùng hồ sơ crypto mặc định, tham số bị ghi đè hoặc các khung không khớp
    bộ khung của hồ sơ; None nếu không cần ghi."""
    ac, prm = a.get("asset_class") or {}, a.get("params") or {}
    ov = ac.get("overrides") or {}
    fset = a.get("frame_set") or {}
    amber = "#b45309"
    tfn = lambda x: TF_NAME.get(x, x) if x else "–"  # noqa: E731  (H4 -> 4h, như trên các hình)
    parts = []
    if ov:                                                          # người chạy ghi đè tham số: màu cảnh báo
        txt = ", ".join(f"{k} = {v:g}" if isinstance(v, (int, float)) and not isinstance(v, bool) and v is not None else f"{k} = {v}"
                        for k, v in ov.items())
        parts.append((f"Tham số ghi đè so với hồ sơ {ac.get('profile', '?')}: {txt} [ADD], thử nghiệm", amber))
    elif ac.get("profile") == "fx" and prm.get("flat_atr") is not None:
        ex = fset.get("expected") or {}
        frames_txt = (f" · bộ khung {tfn(ex['context'])} + {tfn(ex['primary'])}, vào lệnh {tfn(ex['entry'])}"
                      if ex.get("context") else "")
        parts.append((f"Hồ sơ FX [ADD]: EMA 89 phẳng khi đổi dưới {float(prm['flat_atr']):g} ATR/20 nến (crypto: 1%){frames_txt}"
                      f" · hiệu chỉnh trên 9 cặp tiền chính, chưa kiểm ngoài mẫu", "#475569"))
    elif ac.get("profile") == "gold" and prm.get("flat_atr") is not None:
        ex = fset.get("expected") or {}
        frames_txt = (f" · bộ khung {tfn(ex['context'])} + {tfn(ex['primary'])}, vào lệnh {tfn(ex['entry'])}"
                      if ex.get("context") else "")
        parts.append((f"Hồ sơ vàng XAUUSD [ADD]: EMA 89 phẳng khi đổi dưới {float(prm['flat_atr']):g} ATR/20 nến{frames_txt}"
                      f" · mới đo trên khoảng một năm dữ liệu, chưa kiểm ngoài mẫu", "#475569"))
    else:
        fp = prm.get("flat_pct")
        if not ac and isinstance(fp, (int, float)) and abs(fp - 1.0) > 1e-9:   # kết quả của bản analyze cũ chưa có hồ sơ
            parts.append((f"Tham số khác mặc định: ngưỡng EMA phẳng {fp:g}%/20 nến (mặc định 1%), thử nghiệm [ADD]", amber))
    if fset and fset.get("matches") is False:                       # khung truyền vào khác bộ khung của hồ sơ (kết quả analyze từ v1.4)
        ex, gv = fset.get("expected") or {}, fset.get("given") or {}
        parts.append((f"Khung dùng ({tfn(gv.get('context'))} + {tfn(gv.get('primary'))}, vào lệnh {tfn(gv.get('entry'))}) khác bộ khung hồ sơ "
                      f"{fset.get('profile')} ({tfn(ex.get('context'))} + {tfn(ex.get('primary'))}, vào lệnh {tfn(ex.get('entry'))}): "
                      f"kém tin cậy hơn", amber))
    if not parts:
        return None
    return " | ".join(p[0] for p in parts), (amber if any(p[1] == amber for p in parts) else parts[0][1])


def save(B, path):
    B["pl"].flush_tags()
    draw_candles(B["ax"], *B["candles"])
    B["fig"].savefig(path, dpi=150, facecolor="white")
    plt.close(B["fig"])


def stamp(ctx):
    role = "entry" if "entry" in ctx.fr else "primary"
    return ctx.fr[role]["last_close_time"].replace("-", "").replace(" ", "-").replace(":", "")


OUTPUT_ROOT = "nhận định"   # thư mục chung cho mọi nhận định, mỗi mã một thư mục con
DEFAULT_KEEP = 1            # [ADD] v1.9.2: số bộ hình mới nhất giữ lại cho mỗi mã khi lưu vào thư mục mặc định; --keep 0 là không dọn
# Tên tệp do chính render_chart.py đặt: MÃ_YYYYMMDD-HHMM_KHUNG[_vao-lenh|_ke-hoach|_tps].png (_tps: hình kế hoạch của mẫu TPS, từ v1.10). Mẫu cố ý
# chặt: tệp tự đặt tên (ví dụ ..._4h_v1.5.png), tệp của mã khác và tệp không phải PNG không khớp nên không bao giờ bị dọn.
IMG_RE = re.compile(r"^(?P<sym>[A-Za-z0-9_-]+?)_(?P<stamp>\d{8}-\d{4})_(?P<tf>\d+[mhdw])(?:_vao-lenh|_ke-hoach|_tps)?\.png$")


def safe_symbol(symbol):
    """Tên mã dùng cho tên tệp và thư mục: chỉ giữ chữ, số, gạch dưới và gạch ngang (EUR/USD -> EURUSD)."""
    return re.sub(r"[^A-Za-z0-9_-]+", "", str(symbol)) or "MA"


def default_out_dir(symbol):
    """Nơi lưu hình khi không truyền --out: nhận định/<MÃ>/ trong thư mục làm việc."""
    return os.path.join(OUTPUT_ROOT, safe_symbol(symbol).upper())


def list_sets(folder, symbol):
    """{mốc: [đường dẫn]}: các hình do render_chart.py đặt tên trong `folder` cho đúng mã `symbol` (không phân biệt hoa thường). Một "bộ" là
    mọi hình cùng mã và cùng mốc (ba hình khung và hình kế hoạch của một lần nhận định). Bỏ qua tệp tự đặt tên, tệp của mã khác, không phải PNG, liên kết."""
    want = safe_symbol(symbol).upper()
    sets = {}
    try:
        names = os.listdir(folder)
    except OSError:
        return sets
    for name in names:
        m = IMG_RE.match(name)
        path = os.path.join(folder, name)
        if m and m.group("sym").upper() == want and os.path.isfile(path) and not os.path.islink(path):
            sets.setdefault(m.group("stamp"), []).append(path)
    return sets


def prune_old_sets(folder, symbol, keep, protect=None, dry_run=False):
    """Giữ `keep` bộ hình mới nhất của `symbol` trong `folder` (cộng bộ có mốc `protect`, thường là bộ vừa vẽ), xóa các bộ cũ hơn.
    Trả về (đã xóa, không xóa được); dry_run chỉ liệt kê tệp sẽ bị xóa. keep < 1 thì không làm gì. Mốc so theo chuỗi YYYYMMDD-HHMM."""
    if keep < 1:
        return [], []
    sets = list_sets(folder, symbol)
    keepers = set(sorted(sets, reverse=True)[:keep])
    if protect:
        keepers.add(protect)
    gone, failed = [], []
    for st in sorted(sets):
        if st in keepers:
            continue
        for p in sorted(sets[st]):
            if dry_run:
                gone.append(p)
                continue
            try:
                os.remove(p)
                gone.append(p)
            except OSError:
                failed.append(p)
    return gone, failed


def tidy_default_dir(args, ctx, outdir):
    """Sau khi vẽ: chỉ ở thư mục mặc định (không truyền --out) giữ --keep bộ hình mới nhất của mã và xóa bộ cũ hơn. Thông báo ra stderr
    (stdout chỉ in đường dẫn hình vì scan_fx.py đọc các dòng đó)."""
    keep = getattr(args, "keep", DEFAULT_KEEP)
    if getattr(args, "out", None) or keep < 1:
        return
    gone, failed = prune_old_sets(outdir, ctx.symbol, keep, protect=stamp(ctx))
    if gone:
        sys.stderr.write(f"Đã dọn {len(gone)} hình cũ của {safe_symbol(ctx.symbol).upper()} trong {outdir} "
                         f"(giữ {keep} bộ mới nhất; --keep 0 để không dọn).\n")
    if failed:
        sys.stderr.write(f"Không xóa được {len(failed)} hình cũ (có thể đang mở): " + ", ".join(os.path.basename(p) for p in failed) + "\n")


def out_path(ctx, outdir, role):
    suffix = "_vao-lenh" if (role == "entry" and getattr(ctx, "entry_on_primary", False)) else ""
    return os.path.join(outdir, f"{safe_symbol(ctx.symbol)}_{stamp(ctx)}_{tf(ctx, role)}{suffix}.png")


# ---------------------------------------------------------------- khung chính
# Fibo extension chỉ dùng sau khi giá đã phá Dow theo hướng C1 (C1 tái diễn) [DOC tr.10, 15; "phá rồi mới vẽ" tr.21]: chưa có nến đóng cửa
# vượt P1 thì hình không có mức mục tiêu, RR hay đường extension nào, kể cả khi JSON phân tích (bản cũ) có sẵn số.
EXT_STATES = ("BROKEN", "RETEST_IN_ZONE", "TRIGGER")
NO_TARGET_ATR = 1.8     # mũi tên 2 khi chưa phá đi quá P1 chừng này ATR khung chính, chỉ để chỉ hướng, không phải mục tiêu


def extension_ready(ctx):
    """Kế hoạch chỉ có mức extension khi đã phá P1 gần VÀ analyze lấy mức từ chu kỳ (khung lớn, đã tái diễn C1). JSON cũ neo theo
    nhịp gần thì không vẽ."""
    return ctx.stateB in EXT_STATES and (ctx.plan or {}).get("extension_basis") == "cycle"


def cycle_confirmed(ctx):
    cyc = getattr(ctx, "cycle", None) or {}
    return cyc.get("state") == "CONFIRMED" and cyc.get("direction") == ("UP" if ctx.dirn > 0 else "DOWN")


def cycle_deep(ctx):
    """Độ hồi C2 đầu chu kỳ khi từ 80% (Down đầu chu kỳ hỏng nên không có extension), không thì None."""
    cyc = getattr(ctx, "cycle", None) or {}
    return cyc.get("depth") if cyc.get("state") == "DEEP_C2" else None


def plan_rows(ctx, only_visible=True):
    """Các mức extension của kế hoạch (dừng lỗ rộng). Mức cách giá hiện tại quá 20 ATR khung chính bị bỏ khỏi hình
    vì làm nén nến; thông tin đầy đủ vẫn nằm ở kết quả phân tích và ở khung chú thích."""
    if not extension_ready(ctx):
        return [], None, None
    pw = ((ctx.plan or {}).get("plans") or {}).get("wide") or {}
    atr = ctx.fr["primary"]["atr14"]

    def vis(p):
        return (not only_visible) or abs(p - ctx.cur) <= 20 * atr
    rows = [r for r in (pw.get("rows") or []) if vis(r["price"])]
    t1, t2 = pw.get("tp1"), pw.get("tp2")
    return rows, (t1 if t1 and vis(t1["price"]) else None), (t2 if t2 and vis(t2["price"]) else None)


def cost_price(ctx, price):
    """Phí khứ hồi của một lệnh vào tại giá price, tính bằng đơn vị giá, theo kết quả analyze (cùng công thức với
    chart_calc.trade_cost). RR trên hình luôn là RR sau phí; JSON của bản cũ không có phí thì bằng 0."""
    k = getattr(ctx, "costs", None) or {}
    return price * 2.0 * float(k.get("fee_pct_side") or 0.0) / 100.0 + float(k.get("spread_pips") or 0.0) * float(k.get("pip") or 0.0001)


def example_plan(ctx, zone):
    entry = zone[0] if ctx.dirn < 0 else zone[1]
    stop = ctx.plan["stops"]["wide"]
    tgt = ctx.plan["anchors"]["P1"]
    risk, rwd = abs(stop - entry), (entry - tgt) * (-ctx.dirn)
    atr_p = ctx.fr["primary"]["atr14"]
    cost = cost_price(ctx, entry)
    rr = (rwd - cost) / (risk + cost) if risk > 0 else 0.0
    return dict(entry=entry, stop=stop, target=tgt, rr=rr, stop_atr=risk / atr_p, ok=(rr >= 1.0 and risk >= atr_p and rwd > 0))


def auto_banner(ctx, verdictA):
    if ctx.bias == "STAND_ASIDE":
        notes = (ctx.a.get("bias") or {}).get("notes") or []
        why = notes[0].split(":")[0] if notes else "chưa đủ điều kiện"
        return "NHẬN ĐỊNH: ĐỨNG NGOÀI · " + why
    parts = [f"BIAS {ctx.bias} (chỉ xét {ctx.W['act']})"]
    sa = ctx.setupA.get("state")
    if sa:
        parts.append("setup A: vô hiệu" if sa == "INVALID" else
                     f"setup A: {sa}" + (" nhưng RR không đạt chuẩn" if (sa == "TRIGGER" and verdictA is False) else ""))
    if ctx.plan:
        P1 = fmt(ctx, ctx.plan["anchors"]["P1"])
        sb = {"WAIT_BREAK": f"chờ nến {tf(ctx, 'primary')} đóng cửa {ctx.W['cond']} {P1}", "BROKEN": "đã phá, chờ test lại",
              "RETEST_IN_ZONE": "đang test lại", "TRIGGER": "đã kích hoạt", "INVALID": "vô hiệu"}.get(ctx.stateB)
        if sb:
            parts.append("setup B: " + sb)
    return "NHẬN ĐỊNH: " + " · ".join(parts)


def detail_legs(ctx):
    try:
        legs = ctx.fr["primary"]["scales"]["detail"]["legs"]
        if legs.get("state") == "OK":
            return dict(start=legs["c1"]["start"], end=legs["c1"]["end"], extreme=legs["c2"]["extreme"])
    except (KeyError, TypeError):
        pass
    return None


def scenario_paths(ctx, n, zone):
    """Hai mũi tên kịch bản của khung chính theo trạng thái setup B: 1 = hồi rồi vào lại, 2 = phá rồi test lại."""
    plan, f, cur = ctx.plan, ctx.dirn, ctx.cur
    atr = ctx.fr["primary"]["atr14"]
    P1 = plan["anchors"]["P1"]
    _rows, tp1, tp2 = plan_rows(ctx)
    pts1 = pts2 = None
    tps = [t for t in (tp1, tp2) if t]
    if zone and f * (cur - P1) < 0 and ctx.stateB in (None, "WAIT_BREAK"):
        if ctx.setupA.get("state") == "PULLED_BACK":
            pts1 = [(n, cur), (n + 8, P1)]
        else:
            peak = zone[0] + 0.55 * (zone[1] - zone[0]) if f < 0 else zone[1] - 0.55 * (zone[1] - zone[0])
            pts1 = [(n, cur), (n + 3, peak), (n + 8.5, P1)]
    hump = P1 - f * 0.25 * atr
    if ctx.stateB != "INVALID" and not tps:
        # không có mục tiêu nào trong khung hình (chưa được kéo extension, hoặc mức của chu kỳ ở quá xa): chỉ vẽ đường đi
        end = P1 + f * NO_TARGET_ATR * atr
        if ctx.stateB == "BROKEN":
            pts2 = [(n, cur), (n + 7, hump), (n + 14, end)]
        elif ctx.stateB in ("RETEST_IN_ZONE", "TRIGGER"):
            pts2 = [(n, cur), (n + 12, end)]
        else:
            pts2 = [(n, cur), (n + 4, P1 + f * 0.44 * atr), (n + 11, hump), (n + 18, end)]
    elif tps and ctx.stateB != "INVALID":
        tp_xy = [(n + 17 + 7 * i, t["price"]) for i, t in enumerate(tps)]
        if ctx.stateB == "BROKEN":
            pts2 = [(n, cur), (n + 7, hump)] + [(x - 3, y) for x, y in tp_xy]
        elif ctx.stateB in ("RETEST_IN_ZONE", "TRIGGER"):
            pts2 = [(n, cur)] + [(x - 7, y) for x, y in tp_xy]
        else:
            pts2 = [(n, cur), (n + 4, P1 + f * 0.44 * atr), (n + 11, hump)] + tp_xy
    return pts1, pts2, len(tps)


def cycle_passed(ctx):
    """Kế hoạch có mức của chu kỳ nhưng giá đã đi qua hết 100/161.8/261.8."""
    return extension_ready(ctx) and bool((((ctx.plan or {}).get("plans") or {}).get("wide") or {}).get("all_passed"))


def no_target_label(ctx, tfp, P1):
    """Nhãn dưới đầu mũi tên 2 khi hình không có mục tiêu extension."""
    tfc = TF_NAME.get((ctx.cycle or {}).get("frame"), "lớn")
    if cycle_deep(ctx) is not None:
        return f"chốt theo cản: C2 đầu chu kỳ {tfc}\nhồi từ 80%, không kéo extension"
    if cycle_passed(ctx):
        return f"giá đã qua hết mức chu kỳ {tfc}:\nchốt theo cản"
    if extension_ready(ctx):                       # có mức của chu kỳ nhưng đều nằm ngoài khung hình
        _r, a1, a2 = plan_rows(ctx, only_visible=False)
        first = a1 or a2
        return (f"mục tiêu chu kỳ {tfc} ở xa: {fmt(ctx, first['price'])} (RR {first['rr']:.1f})" if first
                else f"không mức chu kỳ {tfc} nào đạt RR ≥ 1")
    if ctx.stateB in EXT_STATES:                   # đã phá P1 gần nhưng chu kỳ chưa tái diễn C1
        return f"chưa kéo Fibo extension:\nchu kỳ {tfc} chưa phá C1 đầu chu kỳ"
    wait = f"chờ nến {tfp} đóng cửa {ctx.W['cond']} {fmt(ctx, P1)}"
    return (f"mục tiêu theo extension chu kỳ {tfc},\n{wait}" if cycle_confirmed(ctx) else f"chưa kéo Fibo extension:\n{wait}")


def draw_primary(ctx, outdir):
    fr = ctx.fr["primary"]
    atr, cur, f, W = fr["atr14"], ctx.cur, ctx.dirn, ctx.W
    plan = ctx.plan
    tfp = tf(ctx, "primary")
    rows, tp1, tp2 = plan_rows(ctx)
    deep = getattr(ctx, "deep", None)                # C2 hồi từ 80%: chỉ giữ đường nét đứt, không vẽ kế hoạch dựng trên Down này
    # setup A đã hủy (nhịp hồi phá cấu trúc khung vào) thì không vẽ vùng chờ, mũi tên 1 hay ví dụ vào cho nhịp hồi đó
    zone = value_zone(ctx) if (plan and deep is None and ctx.setupA and ctx.setupA.get("state") != "INVALID") else None
    prices = [fr["ema34"], fr["ema89"]]
    if plan and f and deep is None:
        prices += [plan["anchors"]["P1"], plan["anchors"]["P2"]] + [r["price"] for r in rows if r.get("usable")]
        if ctx.stateB != "INVALID" and not (tp1 or tp2):     # chừa chỗ cho đầu mũi tên 2 và nhãn của nó
            prices.append(plan["anchors"]["P1"] + f * (NO_TARGET_ATR + 1.2) * atr)
    ylim = pick_ylim(ctx, "primary", prices, f if f else ctx.lean)
    B = make_base(ctx, "primary", 36, ylim)
    ax, pl, n, xr, lo = B["ax"], B["pl"], B["n"], B["xr"], B["lo"]
    legend_row(B, f"nến đã đóng · EMA 89 {slope_word(fr['trend'])}")
    cards, verdictA = [], None
    legs = detail_legs(ctx)
    if legs:
        xs = [B["at"](legs[k]["i"] - lo) for k in ("start", "end", "extreme")]
        ys = [legs[k]["price"] for k in ("start", "end", "extreme")]
        ax.plot(xs, ys, color=MUTED, lw=1.3, ls=(0, (4, 3)), zorder=5, marker="o", ms=5, mfc="white", mec=MUTED)
    hline(ax, cur, n - 1, xr, INK, ":", 1.2)
    pl.tag(cur, fmt(ctx, cur), DOWN, 3)
    if plan and f and deep is None:
        P0, P1, P2 = (plan["anchors"][k] for k in ("P0", "P1", "P2"))
        z0, z1 = plan["retest_zone"]
        stop_w = plan["stops"]["wide"]
        if zone and f * (cur - P1) < 0:
            ax.add_patch(Rectangle((n - 6, zone[0]), 20, zone[1] - zone[0], fc=RED if f < 0 else UP, alpha=0.10, ec="none", zorder=1))
        ax.add_patch(Rectangle((n + 1, z0), 22, z1 - z0, fc=NAVY, alpha=0.10, ec="none", zorder=1))
        hline(ax, P2, -1.5, xr, RED, "--", 1.4)
        hline(ax, P1, -1.5, xr, NAVY, "--", 1.4)
        tp_prices = [t["price"] for t in (tp1, tp2) if t]

        def is_tp(r):
            return any(abs(r["price"] - p) < 1e-9 for p in tp_prices)
        for r in rows:
            if r.get("usable") and r.get("beyond_entry", True) and is_tp(r):
                hline(ax, r["price"], n + 8, xr, NAVY, ":", 1.5)
        pts1, pts2, n_tp = scenario_paths(ctx, n, zone)
        if pts1:
            path_arrow(B, pts1, PURPLE)
            seg_badge(B, pts1[-2], pts1[-1], "1", PURPLE, 2.2)
        if pts2:
            path_arrow(B, pts2, NAVY)
            if n_tp:
                seg_badge(B, pts2[-n_tp - 1], pts2[-n_tp], "2", NAVY, 2.6)
            else:
                seg_badge(B, pts2[-2], pts2[-1], "2", NAVY, 2.6)
            if ctx.stateB != "INVALID" and not n_tp:
                tx, ty = pts2[-1]
                pl.text(tx, ty + f * 0.25 * atr, no_target_label(ctx, tfp, P1), NAVY,
                        ha="center", va="top" if f < 0 else "bottom", size=8.5, prio=2,
                        alts=[(xr - 0.4, ty, "right", "top" if f < 0 else "bottom")])
        sgn = 1 if f < 0 else -1         # +1: nhãn phía trên đường (bán), -1: phía dưới (mua)
        va_up, va_dn = ("bottom", "top") if f < 0 else ("top", "bottom")
        pl.text(xr - 0.4, P2 + sgn * 0.12 * atr, f"P2 · {W['p2']} {fmt(ctx, P2)}  (dừng lỗ {fmt(ctx, stop_w)})\n"
                f"Đóng cửa {tfp} {W['inv']} đây = vô hiệu", RED, ha="right", va=va_up, prio=2)
        pl.text(0.5, P1 + sgn * 0.1 * atr, f"P1 · {W['p1']} {fmt(ctx, P1)} — nến {tfp} đóng cửa {W['cond']} đây = phá", NAVY,
                ha="left", va=va_up)
        pl.text(xr - 0.4, cur - sgn * 0.1 * atr, f"Giá hiện tại {fmt(ctx, cur)}", INK, ha="right", va=va_dn)
        if zone and f * (cur - P1) < 0:
            zmid, ztop = (zone[0] + zone[1]) / 2, max(zone)
            pl.text(n + 14.6, zmid, f"{W['zone']} {fmt(ctx, zone[0])}–{fmt(ctx, zone[1])}", RED if f < 0 else UP,
                    ha="left", va="center", size=8.5,
                    alts=[(n + 24, zmid, "left", "center"), (xr - 0.4, ztop + 0.15 * atr, "right", "bottom")])
        rmid, rtop = (z0 + z1) / 2, max(z0, z1)
        fail_line = f"Đóng cửa {W['inv']} {fmt(ctx, z1 if f < 0 else z0)} = phá hụt" if ctx.stateB in EXT_STATES else ""
        pl.text(n + 13.6, rmid, f"Vùng test lại {fmt(ctx, z0)}–{fmt(ctx, z1)}" + ("\n" + fail_line if fail_line else ""), NAVY,
                ha="left", va="center", size=8.5,
                alts=[(n + 24, rmid, "left", "center"), (xr - 0.4, rtop + 0.15 * atr, "right", "bottom")])
        for r in rows:
            if not r.get("usable") and r.get("beyond_entry", True):
                t_ = pl.text(xr - 0.4, r["price"] + sgn * 0.07 * atr, f"{r['level'] * 100:g}% {fmt(ctx, r['price'])} · loại (RR {r['rr']:.2f})",
                             MUTED, ha="right", va=va_up, size=8.5)
                if t_ is not None:          # chỉ vẽ đường của mức bị loại khi nhãn đặt được, tránh đường không nhãn
                    hline(ax, r["price"], n + 8, xr, MUTED, ":", 1.1)
        for name, t in (("TP1", tp1), ("TP2", tp2)):
            if t:
                pl.text(xr - 0.4, t["price"] - sgn * 0.07 * atr, f"{name} {fmt(ctx, t['price'])} · RR {t['rr']:.2f}", NAVY,
                        ha="right", va=va_dn, bold=True)
                pl.tag(t["price"], fmt(ctx, t["price"]), NAVY, 1)
        for r in rows:                  # mức extension đạt chuẩn RR nhưng không phải TP1/TP2: vẽ kèm nhãn, không để đường vô danh
            if r.get("usable") and r.get("beyond_entry", True) and not is_tp(r):
                t_ = pl.text(xr - 0.4, r["price"] - sgn * 0.07 * atr,
                             f"{r['level'] * 100:g}% {fmt(ctx, r['price'])} · RR {r['rr']:.2f} (mức trung gian)",
                             NAVY, ha="right", va=va_dn, size=8.5)
                if t_ is not None:
                    hline(ax, r["price"], n + 8, xr, NAVY, ":", 1.1)
        pl.tag(P1, fmt(ctx, P1), NAVY, 2)
        # thẻ giải thích
        ent_tf = tf(ctx, "entry") if "entry" in ctx.fr else "khung vào"
        if pts1 and zone:
            ex = example_plan(ctx, zone)
            verdict = "đạt tối thiểu, chưa tới 1:2" if (ex["ok"] and ex["rr"] < 2) else ("đạt" if ex["ok"] else "chưa đạt chuẩn")
            cards.append((PURPLE, f"1 · {W['pull'].split()[0].upper()} RỒI {W['act'].upper()} LẠI", [
                f"Chờ giá {W['pull']} vùng {fmt(ctx, zone[0])}–{fmt(ctx, zone[1])}, rồi nến {ent_tf}",
                f"đóng cửa lại {W['cond']} cả hai EMA {ent_tf} → {W['act']}.",
                f"Ví dụ: vào ≈{fmt(ctx, ex['entry'])} · dừng lỗ {fmt(ctx, ex['stop'])} ({ex['stop_atr']:.1f} ATR {tfp})",
                f"Mục tiêu {W['p1']} {fmt(ctx, ex['target'])} · RR ≈ {ex['rr']:.1f} ({verdict})"]))
        _r, a1, a2 = plan_rows(ctx, only_visible=False)
        named = [(nm, a, v is not None) for nm, a, v in (("TP1", a1, tp1), ("TP2", a2, tp2)) if a]
        if ctx.stateB == "INVALID":
            if getattr(ctx, "reasonB", "").startswith("phá hụt"):
                cards.append((RED, "SETUP B VÔ HIỆU: PHÁ HỤT", [f"Sau khi phá {fmt(ctx, P1)}, giá đóng cửa lùi quá vùng {fmt(ctx, z0)}–{fmt(ctx, z1)}.",
                                                               f"Bỏ kèo; chờ nến đóng cửa {W['cond']} {fmt(ctx, P1)} lần nữa hoặc cấu trúc mới."]))
            else:
                cards.append((RED, "SETUP B VÔ HIỆU", [f"Giá đã đóng cửa {W['inv']} {fmt(ctx, P2)}: cấu trúc gãy.",
                                                      "Không dùng kế hoạch phá rồi test lại; đọc lại cấu trúc."]))
        elif not extension_ready(ctx):
            tfc = TF_NAME.get((ctx.cycle or {}).get("frame"), "lớn")
            broke = ctx.stateB in EXT_STATES
            if cycle_deep(ctx) is not None:
                goal = f"Mục tiêu theo cản: C2 đầu chu kỳ {tfc} hồi từ 80%, không kéo extension."
            elif broke:
                goal = f"Mục tiêu theo cản: chu kỳ {tfc} chưa phá C1, chưa kéo extension."
            elif cycle_confirmed(ctx):
                goal = f"Mục tiêu: sau khi phá, theo extension chu kỳ {tfc}."
            else:
                goal = f"Mục tiêu: chưa kéo extension (chu kỳ {tfc} chưa phá C1)."
            cards.append((NAVY, f"2 · PHÁ {W['p1'].split()[0].upper()} RỒI TEST LẠI", [
                f"Đã phá {fmt(ctx, P1)}; giá quay lại" if broke else f"Nến {tfp} đóng cửa {W['cond']} {fmt(ctx, P1)} (C1 tái diễn), giá quay lại",
                f"{fmt(ctx, z0)}–{fmt(ctx, z1)} và giữ {W['cond']} {fmt(ctx, P1)} → {W['act']}.",
                f"Vào ≈{fmt(ctx, P1)} · dừng lỗ {fmt(ctx, stop_w)} ({abs(stop_w - P1) / P1 * 100:.1f}%)", goal]))
        elif named:
            cards.append((NAVY, f"2 · PHÁ {W['p1'].split()[0].upper()} RỒI TEST LẠI", [
                f"Nến {tfp} đóng cửa {W['cond']} {fmt(ctx, P1)}, rồi giá quay lại",
                f"{fmt(ctx, z0)}–{fmt(ctx, z1)} và giữ {W['cond']} {fmt(ctx, P1)} → {W['act']}.",
                f"Vào ≈{fmt(ctx, P1)} · dừng lỗ {fmt(ctx, stop_w)} ({abs(stop_w - P1) / P1 * 100:.1f}%)",
                " · ".join(f"{nm} {fmt(ctx, a['price'])} (RR {a['rr']:.2f}){'' if vis_ else ' [ngoài khung hình]'}"
                           for nm, a, vis_ in named),
                f"Mức theo extension của chu kỳ {TF_NAME.get((ctx.cycle or {}).get('frame'), 'lớn')}."]))
        else:
            cards.append((NAVY, "2 · PHÁ RỒI TEST LẠI", ["Giá đã đi qua hết các mức của chu kỳ:", "không còn mục tiêu extension, chốt theo cản."]
                          if cycle_passed(ctx) else ["Không còn mục tiêu extension nào đạt RR ≥ 1", "với dừng lỗ đã chọn → kèo chưa đủ chuẩn."]))
        verdictA = entry_verdict(ctx)
    elif not (plan and f):
        cards.append(stand_aside_card(ctx))
        conditional_arrows(ctx, B)
    if deep is not None:
        cards.append(invalid_down_card(ctx))
    place_cards(B, ctx, cards, ylim, "primary")
    header(B, ctx, "primary", tfp, ctx.headline or auto_banner(ctx, verdictA))
    path = out_path(ctx, outdir, "primary")
    save(B, path)
    return path


def invalid_down_card(ctx):
    """Người dùng (28/12/2026): C2 hồi từ 80% quãng C1 trở lên thì Down đó không có giá trị (chart_calc.down_too_deep)."""
    return (RED, "DOWN NÀY KHÔNG CÒN GIÁ TRỊ", [f"C2 (nét đứt) hồi {int(ctx.deep * 100 + 1e-6)}% quãng C1, từ 80% trở lên.",
                                           "Không vào theo đỉnh, đáy của Down này; chờ Down mới."])


def stand_aside_card(ctx):
    notes = (ctx.a.get("bias") or {}).get("notes") or []
    lines = []
    for s in notes[:3]:
        w = textwrap.wrap(s.strip(), 64)
        lines += [("· " if i == 0 else "  ") + t for i, t in enumerate(w)]
    if not lines:
        lines = ["Chưa đủ điều kiện theo bộ lọc EMA 34/89 và cấu trúc Dow."]
    return (NAVY, "ĐỨNG NGOÀI", lines)


def conditional_arrows(ctx, B):
    """Đứng ngoài vì giá nằm giữa hai EMA: hai mũi tên điều kiện tới ngưỡng EMA."""
    fr = ctx.fr["primary"]
    if fr.get("relation") != "BETWEEN":
        return
    n, cur, atr = B["n"], ctx.cur, fr["atr14"]
    hi, lo_ = max(fr["ema34"], fr["ema89"]), min(fr["ema34"], fr["ema89"])
    path_arrow(B, [(n, cur), (n + 9, hi + 0.5 * atr)], UP)
    path_arrow(B, [(n, cur), (n + 9, lo_ - 0.5 * atr)], DOWN)
    tfp = tf(ctx, "primary")
    B["pl"].text(n + 10, hi + 0.5 * atr, f"nến {tfp} đóng cửa trên {fmt(ctx, hi)} → xét mua", UP, ha="left", va="center", bold=True)
    B["pl"].text(n + 10, lo_ - 0.5 * atr, f"nến {tfp} đóng cửa dưới {fmt(ctx, lo_)}\n→ xét bán (nếu bán khống được)", DOWN,
                 ha="left", va="center", bold=True)


# ---------------------------------------------------------------- khung vào lệnh
def side_array(F):
    ind, bars = F["ind"], F["bars"]
    out = []
    for i in range(ind["n_closed"]):
        c, a, b = bars[i]["c"], ind["e34"][i], ind["e89"][i]
        out.append("B" if c < a and c < b else ("A" if c > a and c > b else "M"))
    return out


def pullback_info(ctx):
    """Nhịp hồi gần nhất của khung vào theo chiều bán/mua: (chỉ số các nến hồi, cực trị nhịp hồi, số lần đổi phía)."""
    F = ctx.frames["entry"]
    side = side_array(F)
    ts = "B" if ctx.lean <= 0 else "A"
    nc = len(side)
    if nc < 3:
        return [], None, 0
    end = nc - 1
    if side[end] == ts:
        while end >= 0 and side[end] == ts:
            end -= 1
    k = end
    while k >= 0 and side[k] != ts:
        k -= 1
    pull = list(range(k + 1, end + 1))
    bars = F["bars"]
    ext = None
    if pull:
        ext = max(bars[i]["h"] for i in pull) if ctx.lean <= 0 else min(bars[i]["l"] for i in pull)
    flips = sum(1 for i in range(max(1, nc - 13), nc) if side[i] != side[i - 1])
    return pull, ext, flips


TP_LEVELS = (1.0, 1.618, 2.618)      # mức extension dùng làm mục tiêu (cùng chart_calc.PARAMS["tp_levels"])
FAR_TARGET_ATR = 10.0                # mục tiêu extension cách giá vào hơn chừng này ATR khung chính chỉ ghi trong thẻ, không vẽ lên hình


def trigger_rr(entry, ext, lean, p1, stop_w, atr_e, atr_p, cans, levels, cost, dec):
    """RR của setup A khi vào ở giá đóng cửa nến kích hoạt, với dừng lỗ sát (cực trị nhịp hồi ± 0.3 ATR khung vào) và dừng lỗ
    rộng (stop_w = P2 ± 0.25 ATR khung chính). Hàm thuần, không đọc ctx, để kiểm bằng số.

    - P1 (điểm cuối C1 ở thang chi tiết) còn nằm PHÍA TRƯỚC giá vào: mục tiêu là các cản gần nằm giữa giá vào và P1 (cans), rồi chính P1;
      đạt chuẩn khi có phương án dừng lỗ từ 1 ATR khung chính trở lên mà RR tới P1 >= 1 [skill chart-setup-ema-value-zone].
    - P1 đã nằm SAU giá vào (nến đã đóng cửa vượt điểm cuối C1): P1 không còn là mục tiêu. Bản 1.6.2 trở về trước vẫn tính RR 'tới P1'
      bằng khoảng cách tuyệt đối, ra con số vô nghĩa và đôi khi ghi 'ĐẠT'. Từ 1.7 mục tiêu là các mức extension của chu kỳ còn phía
      trước điểm vào (levels; chỉ truyền khi chu kỳ đã tái diễn C1, đúng quy tắc 'phá rồi mới vẽ'); đạt chuẩn khi có mức nào cho
      RR >= 1. Không có mức nào thì ok = None (chưa đánh giá), không in con số RR nào."""
    d = -1 if lean < 0 else 1
    beyond = (p1 - entry) * d < 0              # P1 trùng đúng giá vào thì vẫn là mục tiêu (RR ≈ 0, không đạt), như bản cũ
    if not beyond:
        between = [x for x in cans if ((p1 < x < entry) if lean < 0 else (entry < x < p1))]
        targets = sorted(between, reverse=(lean < 0)) + [p1]
        basis = "c1_end"
    else:
        targets = sorted((x for x in levels if (x - entry) * d > 0), key=lambda x: abs(x - entry))
        basis = "extension" if targets else None
    stop_t = ext + 0.3 * atr_e if lean < 0 else ext - 0.3 * atr_e

    def rrs(stop):
        risk = abs(stop - entry)
        return [(abs(entry - t) - cost) / (risk + cost) if risk > 0 else 0.0 for t in targets], risk

    stop_t, stop_w = round(stop_t, dec), round(stop_w, dec)
    rt, risk_t = rrs(stop_t)
    rw, risk_w = rrs(stop_w)
    tp1 = None
    if basis == "c1_end":
        ok = (risk_t >= atr_p and rt[-1] >= 1.0) or (risk_w >= atr_p and rw[-1] >= 1.0)
    elif basis == "extension":
        # TP1 = mức gần nhất cho RR >= 1 với một phương án dừng lỗ từ 1 ATR khung chính trở lên (cùng cách chọn của chart_calc.pick_targets)
        for name, risk, rr_list in (("sát", risk_t, rt), ("rộng", risk_w, rw)):
            if risk >= atr_p:
                i = next((i for i, x in enumerate(rr_list) if x >= 1.0), None)
                if i is not None and (tp1 is None or i < tp1[0]):
                    tp1 = (i, name)
        ok = tp1 is not None
    else:
        ok = None
    return dict(entry=entry, ext=ext, p1=p1, beyond=beyond, basis=basis, stop_t=stop_t, stop_w=stop_w, targets=targets, rr_t=rt,
                rr_w=rw, risk_t=risk_t, risk_w=risk_w, ok=ok, tp1=tp1, lean=lean)


def entry_rr(ctx, entry_price=None, hypo=False):
    """RR của setup A khi vào ở giá đóng cửa nến kích hoạt (xem trigger_rr). None nếu thiếu khung vào, kế hoạch hoặc nhịp hồi.
    entry_price: giá vào giả định cho setup chưa kích hoạt (hình kế hoạch của cặp SẮP KÍCH HOẠT và THEO DÕI); bỏ trống thì lấy giá đóng cửa cuối.
    hypo: dùng cho cặp THEO DÕI đang chờ một nhịp hồi MỚI: cực trị của nhịp hồi sắp tới chưa biết (nhịp hồi cũ trước đó không phải dừng lỗ của lần vào
    sắp tới) nên dừng lỗ sát không dùng được (coi như cách điểm vào dưới 1 ATR khung chính, bị loại), chỉ còn dừng lỗ rộng theo cấu trúc."""
    if "entry" not in ctx.frames or not ctx.plan or ctx.lean == 0:
        return None
    ent = ctx.fr["entry"]
    pull, ext, flips = pullback_info(ctx)
    px = ent["last_close"] if entry_price is None else float(entry_price)
    if hypo:
        ext = px
    elif ext is None:
        return None
    piv = ctx.fr["primary"]["scales"]["detail"].get("pivots_tail") or []
    want = "L" if ctx.lean < 0 else "H"
    cans = [p["price"] for p in piv if p["kind"] == want]
    levels = []
    if extension_ready(ctx):                 # đã phá P1 gần và mức lấy từ chu kỳ đã tái diễn C1
        levels = [float(v) for k, v in ((ctx.plan or {}).get("levels") or {}).items() if float(k) in TP_LEVELS and float(v) > 0]
    r = trigger_rr(px, ext, ctx.lean, ctx.plan["anchors"]["P1"], ctx.plan["stops"]["wide"], ent["atr14"],
                   ctx.fr["primary"]["atr14"], cans, levels, cost_price(ctx, px), ctx.dec)
    r.update(flips=flips, pull=pull)
    return r


def rr_visible_targets(rr, atr_p):
    """Mục tiêu đưa lên hình. Mức extension quá xa (hơn FAR_TARGET_ATR ATR khung chính) chỉ ghi trong thẻ, kẻo làm nén nến."""
    return [t for t in rr["targets"] if rr["basis"] == "c1_end" or abs(t - rr["entry"]) <= FAR_TARGET_ATR * atr_p]


def entry_verdict(ctx):
    if ctx.setupA.get("state") != "TRIGGER":
        return None
    r = entry_rr(ctx)
    return None if r is None else r["ok"]


def draw_entry(ctx, outdir):
    ent = ctx.fr["entry"]
    atr_e, atr_p, cur, f, W = ent["atr14"], ctx.fr["primary"]["atr14"], ctx.cur, ctx.dirn, ctx.W
    state = ctx.setupA.get("state")
    deep = getattr(ctx, "deep", None)                        # Down khung chính không còn giá trị: không vẽ mức, mũi tên của nó
    zone = value_zone(ctx) if deep is None else None
    rr = entry_rr(ctx) if (state == "TRIGGER" and deep is None) else None
    pull, ext, flips = pullback_info(ctx) if (f != 0 and state) else ([], None, 0)
    P1 = ctx.plan["anchors"]["P1"] if (ctx.plan and deep is None) else None
    prices = [ent["ema34"], ent["ema89"]]
    if P1 is not None:
        prices += [P1, ctx.plan["stops"]["wide"]]
    if zone:
        prices += list(zone)
    if rr:
        prices += rr_visible_targets(rr, atr_p) + [rr["stop_t"], rr["stop_w"]]
    lvl = ctx.setupA.get("invalid_level")                  # swing trước nhịp hồi: đóng cửa qua đó thì setup A hủy
    if lvl is not None and state in ("PULLED_BACK", "INVALID") and atr_e and abs(lvl - cur) <= 12 * atr_e:
        prices.append(lvl)
    ylim = pick_ylim(ctx, "entry", prices, f if f else ctx.lean, ext=0.34)
    B = make_base(ctx, "entry", 28, ylim)
    ax, pl, n, xr, win, lo = B["ax"], B["pl"], B["n"], B["xr"], B["win"], B["lo"]
    tfe, tfp = tf(ctx, "entry"), tf(ctx, "primary")
    extra = f"EMA 89 {tfe} {slope_word(ent['trend'])}"
    if flips >= 3:
        extra += f" · giá đổi phía so với 2 EMA {flips} lần trong 13 nến"
    legend_row(B, extra)
    cards = []
    i_trig = ctx.frames["entry"]["ind"]["n_closed"] - 1 - lo          # chỉ số trong cửa sổ; x_trig là cột của nó
    x_trig = B["at"](i_trig)
    state_vi = {"WAIT_PULLBACK": "CHỜ NHỊP HỒI", "PULLED_BACK": "ĐANG HỒI — CHỜ NẾN ĐÓNG CỬA LẠI", "TRIGGER": "ĐÃ KÍCH HOẠT",
                "INVALID": "VÔ HIỆU"}.get(state, "KHÔNG ÁP DỤNG")
    side_w = W["act"].upper()
    banner = ""
    hline(ax, cur, n - 1, xr, INK, ":", 1.2)
    pl.tag(cur, fmt(ctx, cur), DOWN, 3)
    if f == 0 or not state:
        cards.append((NAVY, f"KHUNG VÀO LỆNH {tfe}", [f"Khung chính cho kết luận {ctx.bias.replace('_', ' ')}:",
                                                      "chưa tìm điểm vào ở khung nhỏ."]))
        banner = f"KHUNG VÀO LỆNH {tfe}: chưa áp dụng vì khung chính {ctx.bias.replace('_', ' ')}"
    elif deep is not None:
        cards.append(invalid_down_card(ctx))
        banner = f"KHUNG VÀO LỆNH {tfe}: Down khung chính không còn giá trị (C2 hồi từ 80%) → chờ cấu trúc mới"
    else:
        pre_break = (f * (cur - P1) < 0) if P1 is not None else True
        sgn = 1 if f < 0 else -1
        va_up, va_dn = ("bottom", "top") if f < 0 else ("top", "bottom")
        if zone and pre_break and state != "INVALID":          # setup đã hủy thì không tô vùng chờ vào
            ax.add_patch(Rectangle((n - 10, zone[0]), 22, zone[1] - zone[0], fc=RED if f < 0 else UP, alpha=0.10, ec="none", zorder=1))
        if P1 is not None:
            hline(ax, P1, max(0, x_trig - 40), xr, NAVY, "--", 1.4)
            pl.tag(P1, fmt(ctx, P1), NAVY, 2)
            if pre_break and state in ("WAIT_PULLBACK", "TRIGGER", "PULLED_BACK"):
                if state in ("WAIT_PULLBACK", "TRIGGER") and zone:
                    peak = zone[0] + 0.55 * (zone[1] - zone[0]) if f < 0 else zone[1] - 0.55 * (zone[1] - zone[0])
                    pts = [(n, cur), (n + 3.5, peak), (n + 8, P1)]
                else:
                    pts = [(n, cur), (n + 8, P1)]
                path_arrow(B, pts, PURPLE)
                seg_badge(B, pts[-2], pts[-1], "1", PURPLE, 2.0)
        if state == "TRIGGER" and rr:
            hline(ax, rr["stop_w"], x_trig, xr, RED, ":", 1.5)
            hline(ax, rr["stop_t"], x_trig, xr, RED, ":", 1.5)
            hline(ax, rr["entry"], x_trig, xr, INK, ":", 1.4)
            c1_basis = rr["basis"] == "c1_end"
            mids = rr["targets"][:-1] if c1_basis else rr_visible_targets(rr, atr_p)     # c1_end: mục tiêu cuối là chính P1, vẽ riêng
            for s in mids:
                hline(ax, s, x_trig, xr, MUTED, ":", 1.3)
            pl.text(xr - 0.4, rr["stop_w"] + sgn * 0.12 * atr_e, f"Dừng lỗ rộng {fmt(ctx, rr['stop_w'])} ({rr['risk_w'] / rr['entry'] * 100:.1f}% · {rr['risk_w'] / atr_p:.1f} ATR {tfp})",
                    RED, ha="right", va=va_up, bold=True, prio=2)
            pl.text(xr - 0.4, rr["stop_t"] - sgn * 0.12 * atr_e, f"Dừng lỗ sát {fmt(ctx, rr['stop_t'])} ({rr['risk_t'] / rr['entry'] * 100:.1f}% · {rr['risk_t'] / atr_p:.1f} ATR {tfp})",
                    RED, ha="right", va=va_dn, bold=True, prio=2)
            pl.text(xr - 0.4, rr["entry"] + sgn * 0.12 * atr_e, f"Vào ≈{fmt(ctx, rr['entry'])}", INK, ha="right", va=va_up, prio=2)
            for s, a_, b_ in zip(mids, rr["rr_t"], rr["rr_w"]):
                what = "cản gần" if c1_basis else "extension chu kỳ"
                pl.text(xr - 0.4, s + sgn * 0.12 * atr_e, f"{what} {fmt(ctx, s)} · RR {a_:.2f} / {b_:.2f}", MUTED, ha="right", va=va_up)
            if P1 is not None and c1_basis:         # P1 chỉ có RR khi còn nằm phía trước giá vào; đã vượt thì nó không phải mục tiêu
                pl.text(xr - 0.4, P1 + sgn * 0.12 * atr_e, f"{W['p1']} {fmt(ctx, P1)} · RR {rr['rr_t'][-1]:.2f} / {rr['rr_w'][-1]:.2f}",
                        NAVY, ha="right", va=va_up, prio=2)
            bar = win[i_trig]
            span = ylim[1] - ylim[0]
            seg = win[max(0, i_trig - round(26 / B["unit"])):i_trig + 1]     # các nến nằm dưới khung chữ (rộng 26 cột)
            by = (min(b["l"] for b in seg) - 0.07 * span) if f < 0 else (max(b["h"] for b in seg) + 0.07 * span)
            ax.annotate(f"Setup A kích hoạt: nến {tfe} đóng cửa {fmt(ctx, rr['entry'])}\n{W['cond']} cả hai EMA {tfe}",
                        xy=(x_trig, (bar["l"] - 0.004 * span) if f < 0 else (bar["h"] + 0.004 * span)), xytext=(x_trig - 2, by),
                        fontsize=9.5, fontweight="bold", color=PURPLE, ha="right", va="center",
                        arrowprops=dict(arrowstyle="-|>", color=PURPLE, lw=1.8, relpos=(0.97, 1.0 if f < 0 else 0.0)),
                        bbox=dict(boxstyle="round,pad=0.35", fc="white", ec=PURPLE, lw=1.4), zorder=11)
            if rr["ok"] is None:
                # giá đã đóng cửa vượt điểm cuối C1 mà chưa có mức extension nào phía trước: không có "RR tới điểm cuối C1" để tính
                cards.append((PURPLE, f"SETUP A ({side_w}) {state_vi} — CHƯA ĐÁNH GIÁ RR", [
                    f"Nhịp hồi {len(rr['pull'])} nến (cực trị {fmt(ctx, rr['ext'])}); vào {fmt(ctx, rr['entry'])}.",
                    f"Giá đã đóng cửa vượt điểm cuối C1 ({fmt(ctx, rr['p1'])}) nên không còn \"RR tới điểm cuối C1\";",
                    "chưa có mức extension của chu kỳ nằm phía trước: mục tiêu theo cản (xem báo cáo analyze).",
                    f"· dừng lỗ sát {fmt(ctx, rr['stop_t'])} ({rr['risk_t'] / atr_p:.1f} ATR {tfp}) · rộng {fmt(ctx, rr['stop_w'])} "
                    f"({rr['risk_w'] / atr_p:.1f} ATR {tfp})"]))
                banner = (f"KHUNG VÀO LỆNH {tfe}: setup A ({W['act']}) đã kích hoạt · giá đã vượt điểm cuối C1: "
                          f"RR chưa đánh giá, mục tiêu theo cản (xem báo cáo)")
            else:
                tg = " / ".join(fmt(ctx, t) for t in rr["targets"])
                if c1_basis:
                    head = [f"Nhịp hồi {len(rr['pull'])} nến (cực trị {fmt(ctx, rr['ext'])}); vào {fmt(ctx, rr['entry'])}. RR tới {tg}:"]
                    good = "→ Đạt chuẩn tối thiểu: vào theo kế hoạch, khối lượng theo mức lỗ cố định."
                    good_banner = f"· RR tới {fmt(ctx, rr['targets'][-1])} đạt chuẩn tối thiểu"
                else:                                   # giá đã vượt điểm cuối C1: mục tiêu là extension của chu kỳ
                    head = [f"Nhịp hồi {len(rr['pull'])} nến (cực trị {fmt(ctx, rr['ext'])}); vào {fmt(ctx, rr['entry'])}; giá đã vượt điểm cuối C1.",
                            f"Mục tiêu = extension chu kỳ {tg}; RR tới từng mức:"]
                    i1, name1 = rr["tp1"] if rr["tp1"] else (None, None)
                    good = (f"→ Đạt chuẩn tối thiểu: TP1 {fmt(ctx, rr['targets'][i1])} (RR ≥ 1 với dừng lỗ {name1}); khối lượng theo mức lỗ cố định."
                            if rr["ok"] else "")
                    good_banner = (f"· TP1 {fmt(ctx, rr['targets'][i1])} đạt RR ≥ 1 với dừng lỗ {name1}" if rr["ok"] else "")
                cards.append((PURPLE, f"SETUP A ({side_w}) {state_vi} — RR {'ĐẠT' if rr['ok'] else 'KHÔNG ĐẠT'}", head + [
                    f"· dừng lỗ sát {fmt(ctx, rr['stop_t'])}{(' (<1 ATR ' + tfp + ', dễ bị quét)') if rr['risk_t'] < atr_p else ''}: " + " / ".join(f"{x:.2f}" for x in rr["rr_t"]),
                    f"· dừng lỗ rộng {fmt(ctx, rr['stop_w'])}: " + " / ".join(f"{x:.2f}" for x in rr["rr_w"]),
                    ("→ Bỏ qua. Chờ giá " + W["pull"] + (f" vùng {fmt(ctx, zone[0])}–{fmt(ctx, zone[1])}" if zone else "") + f" rồi {W['act']} lại (mũi tên 1)."
                     if not rr["ok"] else good)]))
                banner = (f"KHUNG VÀO LỆNH {tfe}: setup A ({W['act']}) đã kích hoạt " +
                          (("nhưng RR không đạt chuẩn → bỏ qua" + (f" · chờ giá {W['pull']} vùng {fmt(ctx, zone[0])}–{fmt(ctx, zone[1])} rồi {W['act']} lại" if zone else ""))
                           if not rr["ok"] else good_banner))
        elif state == "PULLED_BACK" and ext is not None:
            hline(ax, ext, max(0, n - 12), xr, RED, ":", 1.5)
            pl.text(xr - 0.4, ext + sgn * 0.1 * atr_e, f"cực trị nhịp hồi {fmt(ctx, ext)}", RED, ha="right", va=va_up, bold=True)
            if lvl is not None and ylim[0] < lvl < ylim[1]:
                hline(ax, lvl, max(0, n - 30), xr, RED, "--", 1.4)
                pl.text(n - 30, lvl + sgn * 0.1 * atr_e, f"mốc hủy {fmt(ctx, lvl)} (swing trước nhịp hồi)", RED, ha="left", va=va_up)
            cards.append((PURPLE, f"SETUP A ({side_w}) {state_vi}", [
                f"Đã có {len(pull)} nến đóng cửa lệch khỏi phía thuận xu thế.",
                f"Chờ một nến {tfe} đóng cửa lại {W['cond']} cả hai EMA → kích hoạt.",
                (f"Vô hiệu nếu đóng cửa {W['inv']} {fmt(ctx, lvl)} (swing gần nhất trước nhịp hồi)." if lvl is not None
                 else "Chưa có điểm xoay trước nhịp hồi để làm mốc hủy.")]))
            banner = f"KHUNG VÀO LỆNH {tfe}: đang hồi · chờ nến {tfe} đóng cửa lại {W['cond']} hai EMA"
        elif state == "INVALID" and lvl is not None:
            if ylim[0] < lvl < ylim[1]:
                hline(ax, lvl, max(0, n - 40), xr, RED, "--", 1.6)
                pl.text(xr - 0.4, lvl + sgn * 0.1 * atr_e, f"swing trước nhịp hồi {fmt(ctx, lvl)}: đã bị đóng cửa vượt", RED,
                        ha="right", va=va_up, bold=True)
            cards.append((RED, f"SETUP A ({side_w}) {state_vi}", [
                f"Nhịp hồi đã đóng cửa {W['inv']} {fmt(ctx, lvl)}, swing gần nhất trước nó.",
                f"Cấu trúc khung {tfe} đã gãy → bỏ, chờ cấu trúc mới rồi mới tìm điểm vào."]))
            banner = f"KHUNG VÀO LỆNH {tfe}: setup A ({W['act']}) vô hiệu · nhịp hồi đã phá swing trước đó"
        elif state == "WAIT_PULLBACK":
            d = ent["distance"]
            lines = [f"Giá khung vào đang ở phía thuận xu thế ({ctx.setupA.get('bars_on_trend_side', '?')} nến).",
                     f"Cách EMA 34: {d['d34_atr']:+.1f} ATR · EMA 89: {d['d89_atr']:+.1f} ATR."]
            if d.get("extended"):
                lines.append("Đã cờ 'quá xa EMA' → không đuổi giá.")
            lines.append("Chờ giá " + W["pull"] + (f" vùng {fmt(ctx, zone[0])}–{fmt(ctx, zone[1])}" if zone else " về vùng EMA") + ", rồi nến đóng cửa lại phía thuận xu thế.")
            cards.append((PURPLE, f"SETUP A ({side_w}) {state_vi}", lines))
            banner = f"KHUNG VÀO LỆNH {tfe}: chưa có nhịp hồi · chờ giá {W['pull']} vùng EMA rồi mới tìm điểm vào"
        else:
            cards.append((NAVY, f"SETUP A ({side_w}) {state_vi}", ["Xem điều kiện vô hiệu trong báo cáo."]))
            banner = f"KHUNG VÀO LỆNH {tfe}: setup A {state}"
        cf = ctx.setupA.get("confluence")
        if cf and cards and state != "INVALID":
            cards[-1][2].append(cf["text"] + " (điểm cộng).")
    place_cards(B, ctx, cards, ylim, "entry")
    header(B, ctx, "entry", f"{tfe} (vào lệnh ngay trên khung chính)" if ctx.entry_on_primary else tfe, banner)
    path = out_path(ctx, outdir, "entry")
    save(B, path)
    return path


# ---------------------------------------------------------------- khung bối cảnh
def fractal_cluster(bars, side, atr=None):
    """Cụm đáy (hoặc đỉnh) quanh cực trị của toàn tệp: fractal 5 nến mỗi bên nằm trong 6.5% so với cực trị, hoặc trong
    3 ATR nếu nhỏ hơn [ADD]: với tài sản biến động nhỏ như FX, 6.5% rộng hơn cả biên độ nhiều tháng và gom mọi đỉnh vào một cụm."""
    cl = [b for b in bars if b["closed"]]
    n = len(cl)
    key = "l" if side < 0 else "h"
    vals = [b[key] for b in cl]
    ext = min(vals) if side < 0 else max(vals)
    tol = 0.065 * abs(ext)
    if atr:
        tol = min(tol, 3.0 * atr)
    pts = []
    for i in range(5, n - 5):
        v = vals[i]
        if (v == min(vals[i - 5:i + 6])) if side < 0 else (v == max(vals[i - 5:i + 6])):
            if (v <= ext + tol) if side < 0 else (v >= ext - tol):
                pts.append((v, i))
    i_ext = vals.index(ext)
    if all(abs(p[0] - ext) > 1e-12 for p in pts):
        pts.append((ext, i_ext))
    pts.sort(key=lambda p: p[1])
    return ext, pts, cl


def big_move(win, up_tr, min_pct=0.10):
    """Nhịp đi lớn nhất theo chiều xu thế trong cửa sổ: (chỉ số đầu, chỉ số cuối, giá đầu, giá cuối, phần trăm) hoặc None.
    Chỉ lấy khi đạt min_pct (10%, hoặc 6 ATR nếu nhỏ hơn: xem draw_context) và dài hơn 3 nến [ADD]."""
    if len(win) <= 10:
        return None
    if not up_tr:
        ip = max(range(len(win)), key=lambda i: win[i]["h"])
        il = min(range(ip, len(win)), key=lambda i: win[i]["l"])
        a_p, b_p = win[ip]["h"], win[il]["l"]
    else:
        ip = min(range(len(win)), key=lambda i: win[i]["l"])
        il = max(range(ip, len(win)), key=lambda i: win[i]["h"])
        a_p, b_p = win[ip]["l"], win[il]["h"]
    pct = (b_p - a_p) / a_p
    return (ip, il, a_p, b_p, pct) if (abs(pct) >= min_pct and il > ip + 3) else None


def draw_context(ctx, outdir):
    fr = ctx.fr["context"]
    F = ctx.frames["context"]
    bars = F["bars"]
    cur = ctx.cur
    tfc = tf(ctx, "context")
    dfun = date_fmt(ctx, "context")                              # khung ngày: chỉ ngày/tháng; khung nhỏ hơn: kèm giờ
    daily = frame_secs(ctx, "context") >= 86400
    unit = "phiên" if daily else "nến"
    st_c = fr["trend"]["state"]
    # hướng đọc nhịp đi lớn: theo bias nếu có, không thì theo xu thế của chính khung bối cảnh, cuối cùng theo vị trí so với EMA 89
    lean = ctx.lean or (1 if st_c == "UP" else (-1 if st_c == "DOWN" else (1 if fr["last_close"] >= fr["ema89"] else -1)))
    up_tr = lean > 0
    prices_c = [fr["ema34"], fr["ema89"]]
    n_show_c = window_size(ctx, "context")
    cyc = cycle_on(ctx, "context")                  # chu kỳ: vẽ neo P0-P1-P2 và Fibo extension của cả chu kỳ, như trên TradingView
    cyc_pts, cyc_levels = [], []
    if cyc:
        cyc_pts = [cyc[k] for k in ("p0", "p1", "p2") if cyc.get(k)]
        hi_w, lo_w = max(b["h"] for b in bars[-n_show_c:]), min(b["l"] for b in bars[-n_show_c:])
        reach = 0.35 * (hi_w - lo_w)                # mức quá xa cửa sổ thì chỉ nêu trong thẻ, kẻo nén nến
        cyc_levels = [(k, v) for k, v in cyc["levels"].items() if k != "0.618" and lo_w - reach <= v <= hi_w + reach]
        prices_c += [d["price"] for d in cyc_pts]
    ylim0 = pick_ylim(ctx, "context", prices_c, lean, cap=False, ext=0.0)
    atr_c = fr.get("atr14")
    atr_pct_c = fr.get("atr_pct")
    min_pct = min(0.10, 6.0 * atr_pct_c / 100.0) if atr_pct_c else 0.10      # 10% hoặc 6 ATR, lấy mức nhỏ hơn [ADD]
    n_old = layout_size(ctx, "context")             # nhịp đi lớn tính trên cửa sổ như trước, để con số không đổi theo cách vẽ
    bm = None if len(cyc_pts) >= 2 else big_move(bars[-n_old:], up_tr, min_pct)
    if bm:
        bm = (bm[0] + n_show_c - n_old, bm[1] + n_show_c - n_old) + bm[2:]
    corner = free_corner(bars[-n_show_c:], ylim0,                 # thẻ đặt ở góc ít nến che hơn, tránh hai đầu mũi tên lớn
                         avoid=[(d["i"] - len(bars) + n_show_c, d["price"]) for d in cyc_pts] or ([(bm[0], bm[2]), (bm[1], bm[3])] if bm else ()))
    ylim = pick_ylim(ctx, "context", prices_c, 1 if corner == "top" else -1, cap=False, ext=0.34)
    if cyc_levels:                                  # nới đủ cho các mức của chu kỳ (nhiều chỗ hơn phía trên, nơi có chú giải EMA)
        sp_ = ylim[1] - ylim[0]
        vals_ = [v for _k, v in cyc_levels]
        ylim = (min(ylim[0], min(vals_) - 0.06 * sp_), max(ylim[1], max(vals_) + 0.14 * sp_))
    if cyc_pts:                                     # chừa chỗ trên và dưới cho nhãn các điểm neo
        sp_ = ylim[1] - ylim[0]
        ys_ = [p_["price"] for p_ in cyc_pts]
        ylim = (min(ylim[0], min(ys_) - 0.08 * sp_), max(ylim[1], max(ys_) + 0.10 * sp_))
    ext0, touches0, _cl0 = fractal_cluster(bars, -1 if not up_tr else 1, atr_c)
    w_hi, w_lo = max(b["h"] for b in bars[-n_show_c:]), min(b["l"] for b in bars[-n_show_c:])
    cl_ok = False
    if len(touches0) >= 3:
        v0 = [p[0] for p in touches0]
        # chỉ vẽ cụm khi nó nằm trong khoảng giá đang hiển thị; cụm đỉnh/đáy cũ quá xa giá hiện tại thì bỏ, kẻo nén cả hình
        cl_ok = min(v0) >= w_lo * 0.97 and max(v0) <= w_hi * 1.03
    if cl_ok:                                                     # chừa chỗ cho nhãn "bị thử N lần" ngoài mép cụm
        sp0 = ylim[1] - ylim[0]
        ylim = ((min(ylim[0], min(v0) - 0.13 * sp0), ylim[1]) if not up_tr
                else (ylim[0], max(ylim[1], max(v0) + 0.13 * sp0)))
    B = make_base(ctx, "context", 36, ylim)
    ax, pl, n, xr, win, lo = B["ax"], B["pl"], B["n"], B["xr"], B["win"], B["lo"]
    at = B["at"]
    span = ylim[1] - ylim[0]
    d = fr["distance"]
    legend_row(B, f"nến đã đóng · EMA 89 {slope_word(fr['trend'])}")
    hline(ax, cur, n - 1, xr, INK, ":", 1.2)
    pl.tag(cur, fmt(ctx, cur), DOWN, 3)
    if cyc:
        up_c = cyc["direction"] == "UP"
        js = [p_["i"] - lo for p_ in cyc_pts]
        xs = [at(j_) for j_ in js]
        ys = [p_["price"] for p_ in cyc_pts]
        if len(cyc_pts) >= 2 or not bm:
            ax.plot(xs, ys, color=NAVY, lw=2.2, marker="o", ms=7.5, mfc="white", mec=NAVY, mew=2.0, zorder=8)
            pl.block_path(list(zip(xs, ys)), pad=6)
        for j, (y, x, i_) in enumerate(zip(ys, xs, js)):
            if not 0 <= i_ < len(win):
                continue
            low_pt = (j != 1) == up_c               # tăng: P0, P2 là đáy, P1 là đỉnh; giảm thì ngược lại
            name = ("P0 đầu chu kỳ", "P1 cuối C1", "P2 cuối C2")[j]
            sg, va0 = (-1, "top") if low_pt else (1, "bottom")
            # sóng nhỏ hoặc điểm sát mép trái thì ba nhãn dễ chồng nhau: thử lệch phải, rồi phía bên kia điểm neo
            pl.text(x, y + sg * 0.02 * span, f"{name} {fmt(ctx, y)} ({dfun(local(win[i_], ctx.tz))})", NAVY, ha="center", va=va0,
                    size=9, bold=True, prio=2,
                    alts=[(x, y + sg * 0.02 * span, "left", va0), (x + 0.012 * n, y, "left", "center"),
                          (x, y + sg * 0.07 * span, "left", "center"), (x + 0.012 * n, y - sg * 0.06 * span, "left", "center")])
        if cyc["state"] == "CONFIRMED":
            x_break = at(cyc["break"]["i"] - lo)
            for k, v in cyc_levels:
                done = k in cyc["reached"]
                col = MUTED if done else NAVY
                hline(ax, v, max(x_break, -1.5), xr, col, ":" if done else "--", 1.5)
                pl.text(xr - 0.4, v + 0.006 * span, f"{float(k) * 100:g}% {fmt(ctx, v)}" + (" (đã đạt)" if done else ""), col,
                        ha="right", va="bottom", size=9, bold=not done, prio=2)
                if not done:
                    pl.tag(v, fmt(ctx, v), NAVY, 1)
    rel = {"BELOW_BOTH": "dưới", "ABOVE_BOTH": "trên"}.get(fr.get("relation"))
    lines = [(f"· Giá {fmt(ctx, fr['last_close'])} {rel} EMA 34 ({fmt(ctx, fr['ema34'])}) và EMA 89 ({fmt(ctx, fr['ema89'])})") if rel else
             f"· Giá {fmt(ctx, fr['last_close'])} nằm giữa EMA 34 ({fmt(ctx, fr['ema34'])}) và EMA 89 ({fmt(ctx, fr['ema89'])})",
             f"· EMA 89 {slope_word(fr['trend'])}"]
    # nhịp đi lớn trong cửa sổ
    if bm:
        ip, il, a_p, b_p, pct = bm
        off = (0.012 if not up_tr else -0.012) * span
        path_arrow(B, [(at(ip), a_p + off), (at(il), b_p + off)], NAVY, lw=2.4)
        t0, t1 = win[ip]["t"], win[il]["t"]
        days = (t1 - t0).days if (t0 and t1) else None
        if days is not None and not daily and (t1 - t0).total_seconds() < 48 * 3600:
            dur = f"{(t1 - t0).total_seconds() / 3600:.0f} giờ"
        else:
            dur = (f"{days / 30.44:.1f} tháng" if days >= 45 else f"{days} ngày") if days is not None else f"{il - ip} nến"
        pct_txt = f"{pct * 100:+.0f}%" if abs(pct) >= 0.1 else f"{pct * 100:+.1f}%"      # biến động nhỏ (FX) thì ghi một số lẻ
        pl.text((at(ip) + at(il)) / 2 + 3, (a_p + b_p) / 2 + (0.06 if not up_tr else -0.06) * span,
                f"{pct_txt} trong {dur}:\n{fmt(ctx, a_p)} ({dfun(local(win[ip], ctx.tz))}) → {fmt(ctx, b_p)} ({dfun(local(win[il], ctx.tz))})",
                NAVY, ha="left", va="center", size=10, bold=True, prio=2)
    # mức vừa thủng hoặc còn giữ: điểm cuối C1 của thang chính
    key_level, brk, broken = None, None, False
    try:
        lg = fr["scales"]["primary"]["legs"] if not cyc else {}      # có chu kỳ thì không vẽ thêm mức C1 khác, tránh lẫn
        if lg.get("state") == "OK":
            key_level, brk, broken = lg["c1"]["end"]["price"], lg.get("break"), bool(lg.get("broken_by_close"))
    except (KeyError, TypeError):
        pass
    ext, touches, cl_all = fractal_cluster(bars, -1 if not up_tr else 1, atr_c)
    if cl_ok:
        vals = [p[0] for p in touches]
        b_lo, b_hi = min(vals), max(vals)
        ax.add_patch(Rectangle((-1.5, b_lo), xr + 1.5, b_hi - b_lo, fc=BROWN, alpha=0.14, ec="none", zorder=1))
        dates = " · ".join(dfun(local(cl_all[p[1]], ctx.tz)) for p in touches[-6:])
        yb = (b_lo - 0.02 * span) if not up_tr else (b_hi + 0.02 * span)
        # có nhãn mức chu kỳ ở mép phải ngay cạnh vùng này thì dời nhãn vùng vào giữa hình cho khỏi đè nhau
        crowded = any(abs(v - yb) < 0.08 * span for _k, v in cyc_levels)
        pl.text(0.62 * xr if crowded else xr - 0.4, yb,
                f"Vùng {'đáy' if not up_tr else 'đỉnh'} {tfc} {fmt(ctx, b_lo)}–{fmt(ctx, b_hi)} bị thử {len(touches)} lần:\n{dates}",
                BROWN, ha="center" if crowded else "right", va="top" if not up_tr else "bottom", bold=True, prio=2)
    word = "dưới" if not up_tr else "trên"
    if key_level is not None:
        hline(ax, key_level, -1.5, xr, BROWN, ":", 1.4)
        if broken and brk:
            bx = brk["i"] - lo
            when_s = dfun(local(win[bx], ctx.tz)) if 0 <= bx < len(win) else (brk.get("t") or "?")
            if 0 <= bx < len(win):
                t = ax.annotate(f"{when_s}: đóng cửa {fmt(ctx, brk['price'])},\n{word} điểm cuối C1 ({fmt(ctx, key_level)})",
                                xy=(at(bx), brk["price"]), xytext=(n + 1.5, ylim[0] + 0.55 * span), fontsize=9.5, fontweight="bold",
                                color=RED, ha="left", va="center", arrowprops=dict(arrowstyle="-|>", color=RED, lw=1.8),
                                bbox=dict(boxstyle="round,pad=0.35", fc="white", ec=RED, lw=1.4), zorder=11)
                pl.register(t, pad=3)
            lines.append(f"· Nến {when_s} đóng cửa {fmt(ctx, brk['price'])}, {word} điểm cuối C1 ({fmt(ctx, key_level)})")
        else:
            lines.append(f"· Điểm cuối C1 {fmt(ctx, key_level)} chưa bị phá bằng nến đóng cửa")
    first = local(cl_all[0], ctx.tz)
    cur_ext = (min(b["l"] for b in cl_all[-3:]) if not up_tr else max(b["h"] for b in cl_all[-3:]))
    if abs(cur_ext - ext) < 1e-12:
        lines.append(f"· {fmt(ctx, ext)} là mức {'thấp' if not up_tr else 'cao'} nhất trong {len(cl_all)} nến {tfc} (từ {first.strftime('%d/%m/%Y') if first else '?'})")
    if key_level is not None and broken:
        beyond = [b for b in cl_all if (b["c"] < key_level if not up_tr else b["c"] > key_level)]
        if 0 < len(beyond) <= 6:
            lines.append(f"· Chỉ có {len(beyond)} {unit} {tfc} đóng cửa {word} {fmt(ctx, key_level)} ({', '.join(dfun(local(b, ctx.tz)) for b in beyond)})")
    lines.append(f"· {'ĐÃ' if d.get('extended') else 'Chưa'} cờ \"quá xa EMA\": EMA 89 cách {d['d89_atr']:+.1f} ATR (ngưỡng {d['thresholds_atr']['ema89']:g})")
    if cyc:
        up_c = cyc["direction"] == "UP"
        lines.append(f"· Chu kỳ {'tăng' if up_c else 'giảm'}: " + " → ".join(f"{nm} {fmt(ctx, d_['price'])}" for nm, d_ in zip(("P0", "P1", "P2"), cyc_pts)))
        if cyc["state"] == "CONFIRMED":
            lines.append("· Extension của chu kỳ: " + " · ".join(f"{float(k) * 100:g}% {fmt(ctx, v)}" + (" (đã đạt)" if k in cyc["reached"] else "")
                                                             for k, v in cyc["levels"].items() if k != "0.618"))
        elif cyc["state"] == "WAIT_BREAK":
            lines.append(f"· Chưa kéo extension: chờ nến {tfc} đóng cửa {'trên' if up_c else 'dưới'} {fmt(ctx, cyc['p1']['price'])}")
        elif cyc["state"] == "DEEP_C2":
            lines.append(f"· C2 đầu chu kỳ hồi {int(cyc['depth'] * 100 + 1e-6)}% (từ 80%): Down này không còn giá trị, không kéo extension")
        else:
            lines.append("· C1 đầu chu kỳ chưa hoàn tất: chưa kéo extension")
        if cyc.get("truncated"):
            lines.append(f"· Dữ liệu chưa có đợt {'tăng' if up_c else 'giảm'} trước đó: đầu chu kỳ có thể còn sớm hơn")
    trend_vi = {"DOWN": "GIẢM", "UP": "TĂNG"}.get(fr["trend"]["state"], "CHƯA RÕ")
    place_cards(B, ctx, [(NAVY, f"BỐI CẢNH {tfc}: {trend_vi}", lines)], ylim, "context", corner)
    agree = {"AGREE": "cùng hướng với khung chính", "CONFLICT": "NGƯỢC hướng với khung chính"}.get(
        (ctx.a.get("bias") or {}).get("context_agreement"), "chưa rõ so với khung chính")
    key_txt = ""
    if key_level is not None and broken and brk and 0 <= brk["i"] - lo < len(win):
        key_txt = f" · nến {dfun(local(win[brk['i'] - lo], ctx.tz))} đóng cửa {word} {fmt(ctx, key_level)}"
    elif cyc:
        key_txt = {"CONFIRMED": " · Fibo extension theo chu kỳ", "WAIT_BREAK": " · chu kỳ chưa phá C1",
                   "DEEP_C2": " · không kéo extension (C2 quá sâu)"}.get(cyc["state"], "")
    header(B, ctx, "context", tfc, f"BỐI CẢNH {tfc}: {trend_vi}{key_txt} · {agree}")
    path = out_path(ctx, outdir, "context")
    save(B, path)
    return path


# ---------------------------------------------------------------- hình kế hoạch (v1.9)
# Một hình cho mỗi cặp CÓ KẾ HOẠCH hoặc SẮP KÍCH HOẠT: điểm vào, dừng lỗ, mục tiêu và đường đi vẽ bằng đường thẳng có mũi tên. Hình chỉ vẽ
# một kế hoạch đã được tính sẵn (scan_fx.py ghi ke-hoach.json từ đúng các hàm đã dùng cho bảng quét), không tự tính hay thêm số nào.
GREEN = "#2e7d32"
PLAN_FUTURE = 46        # số nến chừa bên phải nến cuối cho mũi tên và nhãn


def validate_plan(spec):
    """Danh sách lỗi của một kế hoạch (rỗng nếu vẽ được): đúng phía giữa điểm vào, dừng lỗ và mục tiêu, vì hình vẽ y như được đưa vào."""
    if not isinstance(spec, dict) or spec.get("side") not in ("SHORT", "LONG"):
        return ["thiếu hướng (side) SHORT hoặc LONG"]
    s = -1 if spec["side"] == "SHORT" else 1
    try:
        ep = float(spec["entry"]["price"])
        stops = [(str(o["name"]), float(o["price"])) for o in spec["stops"]]
        tgts = [float(t["price"]) for t in (spec.get("targets") or [])]
        main = {str(k): int(v) for k, v in (spec.get("main") or {}).items()}
    except (KeyError, TypeError, ValueError, AttributeError):
        return ["thiếu hoặc sai kiểu entry, stops, targets hoặc main"]
    errs = []
    if spec.get("stage") not in ("READY", "NEAR", "WATCH"):
        errs.append("stage phải là READY, NEAR hoặc WATCH")
    if not stops:
        errs.append("không có dừng lỗ nào")
    if not tgts and not (spec.get("stage") == "WATCH" and spec.get("no_target")):
        errs.append("không có mục tiêu nào (chỉ cặp THEO DÕI mới được vẽ khi chưa có mục tiêu, kèm lý do ở no_target)")
    for name, p in stops:
        if (ep - p) * s <= 0:
            errs.append(f"dừng lỗ {name} {p} nằm sai phía so với điểm vào {ep}")
        if tgts and (name not in main or not 0 <= main[name] < len(tgts)):
            errs.append(f"thiếu mục tiêu chính cho dừng lỗ {name}")
    for p in tgts:
        if (p - ep) * s <= 0:
            errs.append(f"mục tiêu {p} nằm sai phía so với điểm vào {ep}")
    tps = spec.get("tps")
    if tps is not None:                                       # lớp phủ của mẫu TPS (v1.10): đường xu hướng, hộp test lại, mức Dow
        if not isinstance(tps, dict) or tps.get("side") != spec["side"] or not (tps.get("line") or {}).get("anchor"):
            errs.append("tps phải là từ điển cùng hướng (side) với kế hoạch và có line.anchor")
        else:
            try:
                for pt in [tps["line"]["anchor"]] + list(tps["line"].get("touches") or []) + [tps[k] for k in ("break", "test", "trigger") if tps.get(k)]:
                    float(pt["price"])
                float(tps["line"]["slope_per_bar"])
                for k in ("dow_level",):
                    if tps.get(k) is not None:
                        float(tps[k])
                for k in ("top", "bottom"):
                    if tps.get("box"):
                        float(tps["box"][k])
            except (KeyError, TypeError, ValueError):
                errs.append("tps thiếu hoặc sai kiểu giá (anchor, touches, slope_per_bar, break, test, trigger, dow_level, box)")
    return errs


def rr_text(rr, full=False):
    """{'sát': 2.1, 'rộng': 1.4} -> 'RR 2.10 sát / 1.40 rộng'; full=True -> 'RR 2.10 với dừng lỗ sát, 1.40 với dừng lỗ rộng' (bỏ phương án không có RR)."""
    parts = [(f"{v:.2f} với dừng lỗ {k}" if full else f"{v:.2f} {k}") for k, v in (rr or {}).items() if v is not None]
    return "RR " + (", " if full else " / ").join(parts) if parts else "RR n/a"


def straight_arrow(B, p, q, color, lw=2.6, ls="-", shrink=(0.0, 0.0)):
    """Đường thẳng có mũi tên từ p tới q (tọa độ dữ liệu); nhãn chữ tránh đường này."""
    B["ax"].annotate("", xy=q, xytext=p, zorder=7,
                     arrowprops=dict(arrowstyle="-|>", color=color, lw=lw, linestyle=ls, shrinkA=shrink[0], shrinkB=shrink[1],
                                     mutation_scale=22))
    B["pl"].block_path([p, q])


def wrap_card(lines, width=76):
    out = []
    for ln in lines:
        out += textwrap.wrap(ln, width=width, subsequent_indent="    ") or [""]
    return out


# ---------------------------------------------------------------- lớp phủ TPS (v1.10)
# spec["tps"] (do scan_tps.py ghi từ kết quả tps.py, chỉ vẽ, không tính thêm): đường xu hướng và các điểm chạm, nến phá, hộp test lại, đáy (đỉnh) test,
# mức Dow và nến kích hoạt. Mỗi điểm là {t: giờ mở nến UTC 'YYYY-MM-DD HH:MM', ago: số nến trước nến dò cuối, price}; vẽ theo giờ nếu nến nằm trong
# cửa sổ hiển thị, không thì lùi `ago` nến từ nến dò cuối (now_t).
def tps_cols(ctx, role):
    """{giờ mở UTC 'YYYY-MM-DD HH:MM': cột trong cửa sổ hiển thị} của khung `role`."""
    bars = ctx.frames[role]["bars"]
    lo = len(bars) - window_size(ctx, role)
    return {b["t"].strftime("%Y-%m-%d %H:%M"): i - lo for i, b in enumerate(bars) if i >= lo and b["t"] is not None}


def tps_col(cols, now_col, pt):
    """Cột của một điểm TPS; có thể âm hoặc vượt trái cửa sổ (đường bắt đầu trước cửa sổ). None nếu không xác định được."""
    if not pt:
        return None
    x = cols.get(pt.get("t"))
    if x is None and pt.get("ago") is not None and now_col is not None:
        x = now_col - pt["ago"]
    return x


def tps_prices(ctx, role, tps):
    """Giá của lớp phủ TPS cần nằm trong khung hình (để pick_ylim chừa chỗ): hộp, mức Dow, các điểm chạm nằm trong cửa sổ, nến phá, test, kích hoạt."""
    cols = tps_cols(ctx, role)
    now = cols.get(tps.get("now_t"))
    out = []
    if tps.get("box"):
        out += [float(tps["box"]["top"]), float(tps["box"]["bottom"])]
    if tps.get("dow_level") is not None:
        out.append(float(tps["dow_level"]))
    for pt in (tps["line"].get("touches") or []):
        x = tps_col(cols, now, pt)
        if x is not None and x >= 0:
            out.append(float(pt["price"]))
    for k in ("break", "test", "trigger"):
        if tps.get(k):
            out.append(float(tps[k]["price"]))
    return out


def tps_shapes(B, ctx, role, tps):
    """Vẽ phần hình của lớp phủ TPS và trả về các nhãn chờ đặt (đặt sau nhãn của kế hoạch để nhãn kế hoạch được ưu tiên chỗ trống)."""
    ax, pl, n, xr = B["ax"], B["pl"], B["n"], B["xr"]
    win = B["win"]
    cols = tps_cols(ctx, role)
    now = cols.get(tps.get("now_t"), B["nbar"] - 1)       # xa, xb, ... là số thứ tự nến; at() đổi ra cột khi vẽ
    at = B["at"]
    long_ = tps["side"] == "LONG"
    off = 0.09 * ctx.fr[role]["atr14"]
    labels = []
    ln = tps["line"]
    xa, slope, anc = tps_col(cols, now, ln["anchor"]), float(ln["slope_per_bar"]), ln["anchor"]
    brk, tst, trg = tps.get("break"), tps.get("test"), tps.get("trigger")
    xb, xt, xg = tps_col(cols, now, brk), tps_col(cols, now, tst), tps_col(cols, now, trg)

    def bar_at(x):
        return win[int(round(x))] if x is not None and 0 <= int(round(x)) < len(win) else None
    if xa is not None:
        x_end = (xb if xb is not None else now) + 3
        x0 = max(xa, -1.0)

        def y_of(x):
            return float(anc["price"]) + slope * (x - xa)
        ax.plot([at(x0), at(x_end)], [y_of(x0), y_of(x_end)], color=RED, lw=1.9, zorder=5, solid_capstyle="round")
        pl.block_path([(at(x0), y_of(x0)), (at(x_end), y_of(x_end))], pad=5)
        pts = [(tps_col(cols, now, t), float(t["price"])) for t in (ln.get("touches") or [])]
        pts = [(x, p) for x, p in pts if x is not None and x >= -0.5]
        if pts:
            ax.scatter([at(x) for x, _ in pts], [p for _, p in pts], s=34, color=RED, zorder=6, edgecolors="white", linewidths=0.8)
        xm = (max(xa, 0.0) + (xb if xb is not None else now)) / 2
        word = "đường xu hướng giảm" if long_ else "đường xu hướng tăng"
        labels.append((at(xm), y_of(xm) + (off if long_ else -off), f"{word} ({len(ln.get('touches') or [])} điểm chạm)", RED,
                       "center", "bottom" if long_ else "top"))
    if brk and xb is not None:
        ax.scatter([at(xb)], [float(brk["price"])], marker="^" if long_ else "v", s=80, color=GREEN if long_ else RED, zorder=7,
                   edgecolors="white", linewidths=0.9)
        bb = bar_at(xb)
        if bb:
            labels.append((at(xb), (bb["l"] - 2.2 * off) if long_ else (bb["h"] + 2.2 * off), "phá đường + EMA34", INK, "center",
                           "top" if long_ else "bottom"))
    if tps.get("box") and xb is not None:
        x1 = (xg if xg is not None else now) + 0.5
        top, bot = float(tps["box"]["top"]), float(tps["box"]["bottom"])
        ax.add_patch(Rectangle((at(xb - 0.5), bot), max(at(x1) - at(xb - 0.5), B["unit"]), top - bot, fc="#607d8b", alpha=0.16,
                               ec="#607d8b", lw=0.8, zorder=1))
        labels.append((at(xb - 0.4), (top + off * 0.6) if long_ else (bot - off * 0.6), "hộp test lại (vùng giá trị)", MUTED, "left",
                       "bottom" if long_ else "top"))
    if tst and xt is not None:
        ax.scatter([at(xt)], [float(tst["price"])], marker="o", s=52, color=NAVY, zorder=7, edgecolors="white", linewidths=0.9)
        labels.append((at(xt), float(tst["price"]) + (-1.6 * off if long_ else 1.6 * off), "test lại", NAVY, "center", "top" if long_ else "bottom"))
    if tps.get("dow_level") is not None:
        lv = float(tps["dow_level"])
        hline(ax, lv, at(xb if xb is not None else max(now - 12, 0)), xr, PURPLE, "--", 1.2)
        word = "vượt" if long_ else "thủng"
        labels.append((xr - 0.4, lv + (off if long_ else -off),
                       (f"đã đóng cửa {word} mức Dow {fmt(ctx, lv)}" if trg else f"mức Dow {fmt(ctx, lv)}: nến đóng cửa {word} = hình thành Dow"),
                       PURPLE, "right", "bottom" if long_ else "top"))
    if trg and xg is not None:
        ax.scatter([at(xg)], [float(trg["price"])], marker="*", s=130, color=PURPLE, zorder=8, edgecolors="white", linewidths=0.6)
    return labels


def tps_labels(B, labels):
    for x, y, text, color, ha, va in labels:
        B["pl"].text(x, y, text, color, ha=ha, va=va, size=8.5, bold=False, prio=1)


def draw_plan(ctx, spec, outdir):
    short = spec["side"] == "SHORT"
    act = "bán" if short else "mua"
    sg = -1 if short else 1                                   # chiều có lợi: -1 bán, +1 mua
    stage = spec["stage"]                                     # READY: nến kích hoạt đã đóng cửa · NEAR: chờ một nến kích hoạt · WATCH: còn nhiều bước chờ
    wait = stage != "READY"
    role = spec.get("frame") if spec.get("frame") in ctx.frames else ("entry" if "entry" in ctx.frames else "primary")
    atr_f, atr_p = ctx.fr[role]["atr14"], ctx.fr["primary"]["atr14"]
    tff, tfp = tf(ctx, role), tf(ctx, "primary")
    ep = float(spec["entry"]["price"])
    kind = spec["entry"].get("kind", "close")
    stops = sorted(((str(o["name"]), float(o["price"]), o.get("atr")) for o in spec["stops"]), key=lambda s_: abs(s_[1] - ep))
    tg = [dict(t, price=float(t["price"])) for t in (spec.get("targets") or [])]
    main = {str(k): int(v) for k, v in (spec.get("main") or {}).items()}
    sname, sprice, _satr = stops[-1]                          # dừng lỗ xa nhất (theo cấu trúc) dẫn mũi tên dừng lỗ
    i1 = main[sname] if tg else None
    path = ([i1] + ([i1 + 1] if i1 + 1 < len(tg) and str(tg[i1].get("basis", "")).startswith("extension") else [])) if tg else []
    # chưa có mục tiêu hợp lệ (chưa phá P1 nên chưa kéo extension): chỉ vẽ hướng đi dự kiến, không có mức giá hay RR nào
    no_t = None if tg else (spec.get("no_target") or "chưa có mục tiêu")
    dir_end = ep + sg * NO_TARGET_ATR * atr_p if no_t else None
    t1p = tg[i1]["price"] if tg else None

    def far(p):                                               # mục tiêu quá xa làm nén nến: không vẽ mức, chỉ mũi tên chỉ hướng và ghi trong thẻ
        return abs(p - ep) > FAR_TARGET_ATR * atr_p
    cancel = spec.get("cancel") or None
    cprice = float(cancel["price"]) if cancel and cancel.get("price") is not None else None
    p1 = float(spec["p1"]) if spec.get("p1") is not None else None
    zone = sorted(float(z) for z in spec["zone"]) if spec.get("zone") else None
    prices = [ep, ctx.cur] + [s_[1] for s_ in stops] + [t["price"] for t in tg if not far(t["price"])]
    tps = spec.get("tps")                                     # lớp phủ của mẫu TPS (v1.10): đường xu hướng, hộp test lại, mức Dow
    if tps:
        prices += tps_prices(ctx, role, tps)
    if dir_end is not None:
        prices.append(dir_end)
    for extra in (cprice, p1):
        if extra is not None and abs(extra - ctx.cur) <= 12 * atr_f:
            prices.append(extra)
    if zone:
        prices += zone
    # thẻ chú thích nằm phía trên khi mua, phía dưới khi bán; riêng TPS đặt ngược lại để không che đường xu hướng (đường giảm bắt đầu ở góc trên trái
    # khi mua, đường tăng bắt đầu ở góc dưới trái khi bán)
    card_side = -sg if tps else sg
    ylim = pick_ylim(ctx, role, prices, card_side, ext=0.46)
    if tps:                                                   # phía không đặt thẻ cũng cần chỗ: mục tiêu và nhãn của nó không được đè hàng chú giải EMA
        pad = 0.07 * (ylim[1] - ylim[0])
        ylim = (ylim[0], ylim[1] + pad) if card_side < 0 else (ylim[0] - pad, ylim[1])
    B = make_base(ctx, role, PLAN_FUTURE, ylim, panels=False)
    ax, pl, n, xr = B["ax"], B["pl"], B["n"], B["xr"]
    legend_row(B)                                                         # chú giải EMA 34 và 89 (đặt trước để nhãn khác tránh nó)
    span = ylim[1] - ylim[0]
    off = 0.09 * atr_f
    # chỗ đặt điểm vào trên trục thời gian (chỉ để dễ nhìn): càng nhiều bước chờ càng xa nến cuối
    x_e = n if (not wait or abs(ep - ctx.cur) < 0.05 * atr_f) else n + (14 if stage == "WATCH" else 8)
    x0 = n - 8
    start = (x_e, ep)
    # vùng rủi ro (đỏ) và vùng lợi nhuận (xanh) giữa điểm vào với dừng lỗ xa nhất và mục tiêu đầu
    ax.add_patch(Rectangle((x_e, min(ep, sprice)), xr - x_e, abs(sprice - ep), fc=RED, alpha=0.07, ec="none", zorder=1))
    if tg and not far(t1p):
        ax.add_patch(Rectangle((x_e, min(ep, t1p)), xr - x_e, abs(t1p - ep), fc=GREEN, alpha=0.07, ec="none", zorder=1))
    i_trig = B["nbar"] - 1                                    # nến kích hoạt: nến cuối; TPS cho phép nó cách nến cuối vài nến
    tps_pending = []
    if tps:
        cols_ = tps_cols(ctx, role)
        tx = tps_col(cols_, cols_.get(tps.get("now_t"), B["nbar"] - 1), tps.get("trigger"))
        if tx is not None and 0 <= tx <= B["nbar"] - 1:
            i_trig = int(round(tx))
        tps_pending = tps_shapes(B, ctx, role, tps)
    trig_x = B["at"](i_trig)                                  # cột của nến kích hoạt trên trục x
    if not wait:                                              # nến kích hoạt là nến đã đóng cửa vừa kích hoạt (thường là nến cuối)
        ax.axvspan(trig_x - 0.5 * B["unit"], trig_x + 0.5 * B["unit"], color=PURPLE, alpha=0.10, zorder=0)
    if zone:
        ax.add_patch(Rectangle((n - 18, zone[0]), xr - (n - 18), zone[1] - zone[0], fc=NAVY, alpha=0.08, ec="none", zorder=1))
    hline(ax, ctx.cur, n - 1, xr, INK, ":", 1.1)
    pl.tag(ctx.cur, fmt(ctx, ctx.cur), INK, 3)
    hline(ax, ep, x0, xr, INK, "--", 1.6)
    pl.tag(ep, fmt(ctx, ep), PURPLE, 3)
    for name, sp, _a in stops:
        hline(ax, sp, x0, xr, RED, "-" if name == sname else "--", 1.9 if name == sname else 1.3)
        pl.tag(sp, fmt(ctx, sp), RED, 2)
    for i, t in enumerate(tg):
        if far(t["price"]):
            continue
        on = i in path
        hline(ax, t["price"], x0, xr, GREEN if on else MUTED, "--" if on else ":", 1.7 if on else 1.2)
        pl.tag(t["price"], fmt(ctx, t["price"]), GREEN if on else MUTED, 2)
    if p1 is not None and abs(p1 - ctx.cur) <= 12 * atr_f:
        hline(ax, p1, max(0, n - 40), xr, NAVY, "--", 1.3)
        pl.tag(p1, fmt(ctx, p1), NAVY, 2)
    if cprice is not None and abs(cprice - ctx.cur) <= 12 * atr_f:
        hline(ax, cprice, n - 26, xr, RED, "-.", 1.1)
    # mũi tên: chờ (nếu chưa kích hoạt) -> điểm vào -> mục tiêu; điểm vào -> dừng lỗ
    if x_e > n:
        straight_arrow(B, (n - 0.3, ctx.cur), start, PURPLE, 2.2, "--", shrink=(0, 11))
    pts = [start]
    if tg:
        for k, i in enumerate(path):
            t = tg[i]["price"]
            if far(t):
                edge = (ylim[0] + 0.05 * span) if short else (ylim[1] - 0.05 * span)
                pts.append((pts[-1][0] + 11, edge))
                break
            pts.append((x_e + 14 + 13 * k, t))
    else:
        pts.append((x_e + 15, dir_end))
    for k, (a_, b_) in enumerate(zip(pts[:-1], pts[1:])):
        straight_arrow(B, a_, b_, GREEN, 3.0 if tg else 2.4, "-" if tg else "--", shrink=(11 if k == 0 else 0, 0))
    p_stop = (x_e + 7, sprice)
    straight_arrow(B, start, p_stop, RED, 2.4, "--", shrink=(11, 0))
    badge(B, x_e, ep, "1", INK)
    seg_badge(B, pts[0], pts[1], "2", GREEN, 0.0)
    seg_badge(B, start, p_stop, "3", RED, 0.0)

    def lab(y, text, color, up, bold=True, prio=2):
        pl.text(xr - 0.4, y + (1 if up else -1) * off, text, color, ha="right", va="bottom" if up else "top", bold=bold, prio=prio)
    lab(ep, f"VÀO {act.upper()} ≈ {fmt(ctx, ep)}" + (" (mốc tham khảo)" if kind == "ref" else ""), PURPLE, not short, prio=3)
    for name, sp, atr_s in stops:
        lab(sp, f"DỪNG LỖ {name.upper()} {fmt(ctx, sp)}" + (f" · {atr_s:.1f} ATR {tfp}" if atr_s is not None else ""), RED, short)
    for i, t in enumerate(tg):
        if far(t["price"]):
            continue
        if i in path:
            lab(t["price"], f"MỤC TIÊU {path.index(i) + 1}: {fmt(ctx, t['price'])} · {rr_text(t.get('rr'))}", GREEN, not short)
        else:
            lab(t["price"], f"{t.get('basis', 'cản')} {fmt(ctx, t['price'])} · {rr_text(t.get('rr'))}", MUTED, not short, bold=False, prio=1)
    if tg and far(t1p):                                                    # mục tiêu ngoài khung hình: nhãn nhiều dòng ngắn cạnh đầu mũi tên, không tràn ra ngoài trục
        rr_l = [f"RR {v:.2f} {k}" for k, v in (tg[i1].get("rr") or {}).items() if v is not None] or ["RR n/a"]
        pl.text(min(pts[-1][0] + 0.6, xr - 17), pts[-1][1] + (off if short else -off),
                "\n".join([f"MỤC TIÊU 1: {fmt(ctx, t1p)}"] + rr_l + ["ngoài khung hình", f"({abs(t1p - ep) / atr_p:.0f} ATR {tfp})"]),
                GREEN, ha="left", va="bottom" if short else "top", bold=True, prio=3)
    if no_t:                                                               # chưa có mục tiêu: nói thẳng, không đưa mức giá hay RR nào
        pl.text(xr - 0.4, dir_end + (-off if short else off), "hướng đi dự kiến, CHƯA CÓ MỤC TIÊU:\n" + textwrap.fill(no_t, 46), GREEN,
                ha="right", va="top" if short else "bottom", bold=False, prio=3)
    if p1 is not None and abs(p1 - ctx.cur) <= 12 * atr_f:
        lab(p1, f"{'đáy' if short else 'đỉnh'} C1 {fmt(ctx, p1)} (mức phá)", NAVY, short, bold=False, prio=1)
    if zone:
        pl.text(n - 17.5, zone[1] + off, "vùng test lại", NAVY, ha="left", va="bottom", size=8.5, bold=False, prio=1)
    if cprice is not None and abs(cprice - ctx.cur) <= 12 * atr_f:
        pl.text(n - 25.5, cprice + (off if short else -off), f"mốc hủy {fmt(ctx, cprice)}", RED, ha="left", va="bottom" if short else "top",
                size=8.5, bold=False, prio=1)
    if x_e > n:                                               # nhãn mũi tên chờ: ở phía xa đường điểm vào (tránh nhãn điểm vào), thử vài chỗ, hết chỗ thì bỏ
        mx, my = (n + x_e) / 2, (ctx.cur + ep) / 2
        above = ep <= ctx.cur                                 # mũi tên chờ đi xuống thì nhãn nằm trên nó, đi lên thì nằm dưới
        s_wait = "chờ nến kích hoạt" if stage == "NEAR" else "chờ các điều kiện (xem thẻ)"
        pl.text(mx, my + (1 if above else -1) * off * 1.6, s_wait, PURPLE, ha="center", va="bottom" if above else "top", size=8.5, bold=False,
                prio=1, alts=[(n - 1, ctx.cur + (1 if above else -1) * off * 1.6, "right", "bottom" if above else "top"),
                              (mx, my + (-1 if above else 1) * off * 1.6, "center", "top" if above else "bottom")])
    if not wait:
        bar = B["win"][i_trig]
        pl.text(trig_x - 0.8, (bar["l"] - off) if short else (bar["h"] + off), "nến kích hoạt", PURPLE, ha="right",
                va="top" if short else "bottom", size=8.5, bold=False, prio=1)
    tps_labels(B, tps_pending)
    # thẻ chú thích: điều kiện chờ, điểm vào, mục tiêu, dừng lỗ, mốc hủy
    lines = []
    if wait:
        lines.append(f"Chờ: {spec['entry'].get('trigger') or 'một nến đóng cửa kích hoạt'}.")
    lines.append(f"1 · Vào ≈ {fmt(ctx, ep)}: giá đóng cửa của nến kích hoạt, hoặc giá mở cửa nến kế." if kind == "close" else
                 f"1 · Vào ≈ {fmt(ctx, ep)} là mốc tham khảo: giá thật là giá đóng cửa của nến kích hoạt, càng xa mốc thì RR càng kém.")
    for k, i in enumerate(path):
        t = tg[i]
        lines.append(f"{'2 · ' if k == 0 else '    '}Mục tiêu {k + 1}: {fmt(ctx, t['price'])} ({t.get('basis', '')}), {rr_text(t.get('rr'), True)} sau phí"
                     + (f"; ngoài khung hình ({abs(t['price'] - ep) / atr_p:.0f} ATR {tfp})" if far(t["price"]) else "") + ".")
    if no_t:
        lines.append(f"2 · Mục tiêu: chưa có ({no_t}). Mũi tên 2 chỉ hướng đi dự kiến, không phải mục tiêu, nên không có RR.")
    lines.append("3 · Dừng lỗ: " + " · ".join(f"{nm} {fmt(ctx, sp)}" + (f" ({a_:.1f} ATR {tfp})" if a_ is not None else "") for nm, sp, a_ in stops) + ".")
    lines += [str(x) for x in (spec.get("card_extra") or [])]   # dòng giải thích thêm do bên lập kế hoạch ghi (TPS: các bước đã đủ, cờ cảnh báo)
    if cancel and cancel.get("text"):
        lines.append(f"Hủy kế hoạch nếu {cancel['text']}.")
    if stage == "WATCH":
        lines.append("Còn nhiều bước chờ: mốc vào và dừng lỗ dịch theo giá và EMA, tính lại khi có nến kích hoạt.")
    head = (f"KẾ HOẠCH {act.upper()} · SETUP {spec.get('setup', '?')} · "
            + {"READY": "ĐÃ KÍCH HOẠT", "NEAR": "CHỜ NẾN KÍCH HOẠT", "WATCH": "THEO DÕI: CÒN NHIỀU BƯỚC CHỜ"}[stage])
    place_cards(B, ctx, [(PURPLE, head, wrap_card(lines))], ylim, role, corner="top" if card_side > 0 else "bottom")
    trig = spec["entry"].get("trigger")
    banner = spec.get("banner") or {"READY": f"KHUNG {tff}: CÓ KẾ HOẠCH {act.upper()} · nến kích hoạt đã đóng cửa · RR đạt chuẩn sau phí",
                                    "NEAR": f"KHUNG {tff}: SẮP KÍCH HOẠT {act.upper()}" + (f" · chờ {trig}" if trig else "") + " · chưa phải điểm vào",
                                    "WATCH": f"KHUNG {tff}: THEO DÕI {act.upper()} · còn nhiều bước chờ (xem thẻ) · chưa phải điểm vào"}[stage]
    header(B, ctx, role, f"{tff} · kế hoạch {act}", banner)
    path_png = os.path.join(outdir, f"{safe_symbol(ctx.symbol)}_{stamp(ctx)}_{tff}_{'tps' if spec.get('setup') == 'TPS' else 'ke-hoach'}.png")
    save(B, path_png)
    return path_png


def cmd_plan(args):
    if not HAVE_MPL:
        sys.stderr.write("Không có matplotlib nên không vẽ được hình. Cài bằng: python -m pip install matplotlib "
                         "(nên dùng môi trường ảo). Nếu không cài được: trình bày kế hoạch bằng chữ và nói rõ không vẽ được hình.\n")
        return 3
    setup_mpl()
    try:
        with open(args.spec, encoding="utf-8-sig") as fh:
            spec = json.load(fh)
        errs = validate_plan(spec)
        if errs:
            raise ValueError("kế hoạch không hợp lệ: " + "; ".join(errs))
        ctx = build_ctx(args)
        if spec.get("tps"):
            drop_flat_bars(ctx, spec.get("frame") or "entry")
    except (OSError, ValueError, KeyError) as exc:
        sys.stderr.write(f"Lỗi dữ liệu: {exc}\n")
        return 2
    outdir = args.out or default_out_dir(ctx.symbol)
    os.makedirs(outdir, exist_ok=True)
    print(draw_plan(ctx, spec, outdir))
    tidy_default_dir(args, ctx, outdir)
    return 0


# ---------------------------------------------------------------- lệnh
def setup_mpl():
    avail = {f.name for f in font_manager.fontManager.ttflist}
    fam = [n for n in ("Segoe UI", "Arial", "Tahoma", "Helvetica Neue", "Helvetica", "DejaVu Sans") if n in avail]
    plt.rcParams["font.family"] = (fam[:1] or ["DejaVu Sans"]) + ["DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False


PYTHON_NOTE = "python-ve-hinh.txt"


def drawing_python(scripts_dir=HERE):
    """Python khác trên máy có matplotlib, để vẫn có hình khi agent gọi script bằng Python thiếu thư viện này. Thử lần lượt: biến môi trường
    CHART_PYTHON; đường dẫn ghi ở dòng đầu của chart-playbook/python-ve-hinh.txt; .venv ở hai thư mục cha của chart-playbook (thư mục gói và kho gốc).
    None nếu không có. Không dò trong thư mục làm việc: đó có thể là thư mục của người khác, không nên chạy chương trình nằm sẵn ở đó."""
    book = os.path.dirname(os.path.abspath(scripts_dir))
    found = [os.environ.get("CHART_PYTHON")]
    with contextlib.suppress(OSError, UnicodeDecodeError):
        with open(os.path.join(book, PYTHON_NOTE), encoding="utf-8-sig") as fh:
            found.append(fh.readline().strip())
    exe = os.path.join("Scripts", "python.exe") if os.name == "nt" else os.path.join("bin", "python")
    found += [os.path.join(d, ".venv", exe) for d in (os.path.dirname(book), os.path.dirname(os.path.dirname(book)))]
    for p in found:
        if p and os.path.isfile(p):
            with contextlib.suppress(OSError, subprocess.SubprocessError):
                probe = "import site,sys; sys.path.append(site.getusersitepackages()); import matplotlib"  # như _add_user_site
                if subprocess.run([p, "-I", "-c", probe], capture_output=True, timeout=60).returncode == 0:
                    return p
    return None


def short_history(ctx, role):
    """True khi khung chưa đủ nến cho EMA 89 và độ dốc của nó (mã mới niêm yết): kết quả analyze không có số để vẽ hình của khung đó."""
    fr = ctx.fr[role]
    return fr.get("ema89") is None or (fr.get("trend") or {}).get("ema_slow_change_pct") is None


def cmd_auto(args):
    if not HAVE_MPL:
        sys.stderr.write("Không có matplotlib nên không vẽ được hình. Cài bằng: python -m pip install matplotlib "
                         f"(nên dùng môi trường ảo), hoặc ghi đường dẫn Python đã có matplotlib vào chart-playbook/{PYTHON_NOTE}. "
                         "Nếu không cài được: trình bày kịch bản bằng chữ và nói rõ không vẽ được hình.\n")
        return 3
    setup_mpl()
    try:
        ctx = build_ctx(args)
    except (OSError, ValueError, KeyError) as exc:
        sys.stderr.write(f"Lỗi dữ liệu: {exc}\n")
        return 2
    outdir = args.out or default_out_dir(ctx.symbol)
    os.makedirs(outdir, exist_ok=True)
    only = {s.strip() for s in args.only.split(",") if s.strip()}
    short = {r: ctx.frames[r]["ind"]["n_closed"] for r in ctx.frames if short_history(ctx, r)}
    for r in ("primary", "entry"):                       # hai khung này nuôi cả thẻ, mũi tên lẫn RR: thiếu số thì không vẽ hình nào
        if r in short:
            sys.stderr.write(f"Lỗi dữ liệu: khung {tf(ctx, r)} mới có {short[r]} nến đã đóng, chưa đủ cho EMA 89 và độ dốc của nó nên không vẽ "
                             "được hình; trình bày kịch bản bằng chữ.\n")
            return 2
    outs = []
    if "primary" in only:
        outs.append(draw_primary(ctx, outdir))
    if "entry" in only and "entry" in ctx.frames:
        outs.append(draw_entry(ctx, outdir))
    if "context" in only and "context" in ctx.frames:
        if "context" in short:
            sys.stderr.write(f"Bỏ qua hình khung bối cảnh {tf(ctx, 'context')}: mới có {short['context']} nến đã đóng, chưa đủ cho EMA 89.\n")
        else:
            outs.append(draw_context(ctx, outdir))
    for p in outs:
        print(p)
    tidy_default_dir(args, ctx, outdir)
    return 0


def cmd_prune(args):
    """Dọn các bộ hình cũ trong nhận định/: giữ --keep bộ mới nhất của mỗi mã (mỗi mã một thư mục con của --root). Không có --apply thì chỉ
    liệt kê. Không cần matplotlib."""
    root = args.root
    if not os.path.isdir(root):
        sys.stderr.write(f"Không thấy thư mục {root}.\n")
        return 2
    subs = sorted(d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d)))
    if args.symbol:
        want = safe_symbol(args.symbol).upper()
        subs = [d for d in subs if d.upper() == want]
    n_files = n_bytes = n_symbols = n_failed = 0
    for d in subs:
        folder = os.path.join(root, d)
        would, _ = prune_old_sets(folder, d, args.keep, dry_run=True)
        if not would:
            continue
        sizes = {p: os.path.getsize(p) for p in would}
        gone, failed = prune_old_sets(folder, d, args.keep) if args.apply else (would, [])
        for p in gone:
            print(f"  {'đã xóa' if args.apply else 'sẽ xóa'}: {p}")
        for p in failed:
            print(f"  KHÔNG xóa được: {p}")
        n_symbols += 1
        n_files += len(gone)
        n_bytes += sum(sizes[p] for p in gone)
        n_failed += len(failed)
    mb = n_bytes / 1048576
    if not n_files and not n_failed:
        print(f"Không có bộ hình cũ nào cần dọn (giữ {args.keep} bộ mới nhất mỗi mã).")
    elif args.apply:
        print(f"Đã xóa {n_files} hình cũ ({mb:.1f} MB) của {n_symbols} mã, giữ {args.keep} bộ mới nhất mỗi mã."
              + (f" Không xóa được {n_failed} hình (có thể đang mở)." if n_failed else ""))
    else:
        print(f"Sẽ xóa {n_files} hình cũ ({mb:.1f} MB) của {n_symbols} mã, giữ {args.keep} bộ mới nhất mỗi mã. Thêm --apply để xóa thật.")
    return 1 if n_failed else 0


def _selftest_prune(bad):
    """Kiểm tra dọn hình cũ (v1.9.2) trên tệp rỗng trong thư mục tạm: chỉ xóa đúng tệp có mẫu tên của script, đúng mã, thuộc bộ cũ hơn."""
    def touch(folder, *names):
        os.makedirs(folder, exist_ok=True)
        for n_ in names:
            open(os.path.join(folder, n_), "wb").close()

    def left(folder):
        return sorted(os.listdir(folder))

    with tempfile.TemporaryDirectory() as t:
        d = os.path.join(t, "TEST")
        old = ["TEST_20261201-1000_4h.png", "TEST_20261201-1000_1h.png", "TEST_20261201-1000_15m.png"]
        mid = ["TEST_20261202-1000_4h.png", "TEST_20261202-1000_1h_ke-hoach.png"]
        new = ["TEST_20261203-1000_4h_vao-lenh.png"]
        untouched = ["TEST_20261201-1000_4h_v1.5.png", "OTHER_20261201-1000_4h.png", "TEST_20261201-1000_4h.jpg", "ghi-chu.txt"]
        touch(d, *old, *mid, *new, *untouched)
        names = lambda paths: sorted(os.path.basename(p) for p in paths)          # noqa: E731
        checks = [("dọn hình: IMG_RE nhận ba đuôi (không đuôi, _vao-lenh, _ke-hoach) và từ chối tên tự đặt, đuôi lạ, tệp không phải PNG",
                   all(IMG_RE.match(n_) for n_ in old + mid + new) and not any(IMG_RE.match(n_) for n_ in
                                                                              ("TEST_20261201-1000_4h_v1.5.png", "TEST_20261201-1000_4h.jpg", "ghi-chu.txt"))),
                  ("dọn hình: list_sets ra ba mốc, không phân biệt hoa thường, bỏ tệp tự đặt tên và mã khác",
                   {k: len(v) for k, v in list_sets(d, "test").items()} == {"20261201-1000": 3, "20261202-1000": 2, "20261203-1000": 1})]
        gone, failed = prune_old_sets(d, "TEST", 1, dry_run=True)
        checks.append(("dọn hình: dry-run liệt kê 5 hình của hai bộ cũ và không xóa gì", len(gone) == 5 and not failed and len(left(d)) == 10))
        checks.append(("dọn hình: keep 0 là không dọn", prune_old_sets(d, "TEST", 0) == ([], []) and len(left(d)) == 10))
        gone, _ = prune_old_sets(d, "TEST", 2)
        checks.append(("dọn hình: keep 2 chỉ xóa bộ cũ nhất", names(gone) == sorted(old) and len(left(d)) == 7))
        gone, _ = prune_old_sets(d, "TEST", 1)
        checks.append(("dọn hình: keep 1 xóa tiếp bộ giữa, còn bộ mới nhất và bốn tệp không đụng tới",
                       names(gone) == sorted(mid) and left(d) == sorted(new + untouched)))
        touch(d, *old)
        gone, _ = prune_old_sets(d, "TEST", 1, protect="20261201-1000")
        checks.append(("dọn hình: bộ vừa vẽ (protect) không bao giờ bị xóa dù cũ hơn các bộ khác", gone == [] and all(os.path.isfile(os.path.join(d, n_)) for n_ in old)))
        checks.append(("dọn hình: thư mục không tồn tại thì không lỗi", prune_old_sets(os.path.join(t, "khong-co"), "TEST", 1) == ([], [])))
        root = os.path.join(t, OUTPUT_ROOT)
        touch(os.path.join(root, "AAA"), "AAA_20261201-1000_4h.png", "AAA_20261202-1000_4h.png")
        touch(os.path.join(root, "BBB"), "BBB_20261201-1000_1h.png")
        touch(root, "ghi-chu.txt")

        def run_prune(**kw):
            ns = dict(root=root, symbol=None, keep=1, apply=False)
            ns.update(kw)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
                code_ = cmd_prune(argparse.Namespace(**ns))
            return code_, buf.getvalue()

        code, out = run_prune()
        checks.append(("prune: không có --apply thì chỉ liệt kê", code == 0 and "sẽ xóa" in out and len(left(os.path.join(root, "AAA"))) == 2))
        code, out = run_prune(symbol="BBB", apply=True)
        checks.append(("prune --symbol chỉ đụng mã đó (BBB chỉ có một bộ nên không xóa gì, AAA còn nguyên)",
                       code == 0 and len(left(os.path.join(root, "AAA"))) == 2 and len(left(os.path.join(root, "BBB"))) == 1))
        code, out = run_prune(apply=True)
        checks.append(("prune --apply xóa bộ cũ của AAA, giữ BBB và tệp lạ ở gốc",
                       code == 0 and "Đã xóa 1 hình" in out and left(os.path.join(root, "AAA")) == ["AAA_20261202-1000_4h.png"]
                       and left(os.path.join(root, "BBB")) == ["BBB_20261201-1000_1h.png"] and os.path.isfile(os.path.join(root, "ghi-chu.txt"))))
        code, _ = run_prune(root=os.path.join(t, "khong-co"))
        checks.append(("prune: thư mục gốc không tồn tại thì mã 2", code == 2))
        with contextlib.redirect_stderr(io.StringIO()):
            try:
                main(["prune", "--root", root, "--keep", "0"])
                code = 0
            except SystemExit as exc:
                code = exc.code
        checks.append(("prune --keep 0 bị từ chối ở dòng lệnh (mã 2)", code == 2))
    for name, ok in checks:
        if not ok:
            bad.append(name)


def _selftest_other_python(bad):
    """Python thiếu matplotlib (giả lập bằng -S) vẫn vẽ được nhờ Python khác đã khai; không khai gì thì vẫn báo mã 3 như cũ (v1.12.4). Đưa tệp phân tích
    không tồn tại để đo nhanh: mã 2 nghĩa là đã qua bước tìm matplotlib và đọc tới dữ liệu."""
    with tempfile.TemporaryDirectory() as tmp:
        book = os.path.join(tmp, "kho", "goi", "chart-playbook")
        os.makedirs(os.path.join(book, "scripts"))
        for name in ("render_chart.py", "chart_calc.py"):
            with open(os.path.join(HERE, name), "rb") as src, open(os.path.join(book, "scripts", name), "wb") as dst:
                dst.write(src.read())

        def code(note=None, **extra):
            path = os.path.join(book, PYTHON_NOTE)
            if note is not None:
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(note + "\n")
            env = dict({k: v for k, v in os.environ.items() if k != "CHART_PYTHON"}, **extra)
            return subprocess.run([sys.executable, "-B", "-S", os.path.join(book, "scripts", "render_chart.py"), "auto", "--analysis", os.path.join(tmp, "khong-co.json")],
                                  capture_output=True, env=env).returncode
        got = [code(), code(CHART_PYTHON=sys.executable), code(note=os.path.join(tmp, "sai", "python.exe")), code(note=sys.executable)]
        if got != [3, 2, 3, 2]:
            bad.append(f"tự chuyển sang Python có matplotlib: cần mã [3, 2, 3, 2] cho (không khai, CHART_PYTHON, tệp ghi sai, tệp ghi đúng), thực tế {got}")


def _selftest_frames(btc, bad):
    """Nến và chỉ báo của hình là của chart_calc (v1.12.2): tệp có dòng trùng giờ và dòng hỏng vẫn khớp số thứ tự nến của kết quả analyze; khung chưa
    đủ nến cho EMA 89 thì báo gọn chứ không sập."""
    if not all(os.path.isfile(p) for p in btc.values()):
        return
    roles = ("primary", "entry", "context")
    with tempfile.TemporaryDirectory() as tmp:
        text = {}
        for r in roles:
            with open(btc[r], encoding="utf-8") as fh:
                text[r] = fh.read().splitlines()

        def write(name, lines):
            p = os.path.join(tmp, name)
            with open(p, "w", encoding="utf-8") as fh:
                fh.write("\n".join(lines) + "\n")
            return p

        h4 = text["primary"]
        broken = ",".join("nan" if i in (1, 2, 3, 4) else x for i, x in enumerate(h4[200].split(",")))
        messy = write("h4_lap.csv", h4[:300] + h4[280:300] + [broken] + h4[300:])
        good, messy_bars = load_frame(btc["primary"], 0), load_frame(messy, 0)
        res = cc.analyze(*(cc.closed_only(cc.load_ohlcv(btc[r])) for r in roles), "BTCUSDT", "margin", 7.0)
        ind, fr = indicators(good[0]), res["frames"]["primary"]
        if messy_bars != good:
            bad.append("load_frame: tệp H4 bị lặp 20 dòng và có một dòng nan phải cho đúng dãy nến của tệp sạch")
        if any(abs(a - b) > 1e-6 * abs(b) for a, b in ((ind["e34"][-1], fr["ema34"]), (ind["e89"][-1], fr["ema89"]))) or not math.isnan(ind["e89"][87]):
            bad.append("indicators: EMA trên hình phải trùng số của analyze, và để trống khi chưa đủ 89 nến")

        def draw(files, only):
            res_ = cc.analyze(*(cc.closed_only(cc.load_ohlcv(files[r])) for r in roles), "BTCUSDT", "margin", 7.0)
            ja, out = os.path.join(tmp, "a.json"), os.path.join(tmp, "hinh_" + only)
            with open(ja, "w", encoding="utf-8") as fh:
                json.dump(res_, fh, default=str)
            said = io.StringIO()
            with contextlib.redirect_stderr(said), contextlib.redirect_stdout(io.StringIO()):
                code = cmd_auto(argparse.Namespace(analysis=ja, primary=files["primary"], entry_frame=files["entry"], context=files["context"], out=out,
                                                   exchange=None, headline=None, only=only, dir=None))
            return code, said.getvalue(), os.listdir(out) if os.path.isdir(out) else []
        code, said, pngs = draw(dict(btc, context=write("d1_60.csv", text["context"][:1] + text["context"][-60:])), "context")
        if code != 0 or pngs or "Bỏ qua hình khung bối cảnh 1d" not in said:
            bad.append(f"khung bối cảnh chỉ có 60 nến (mã mới niêm yết): phải bỏ qua đúng hình đó kèm một câu, thực tế mã {code}: {said!r} {pngs}")
        code, said, pngs = draw(dict(btc, primary=write("h4_80.csv", h4[:1] + h4[-80:])), "primary")
        if code != 2 or pngs or "chưa đủ cho EMA 89" not in said:
            bad.append(f"khung chính chỉ có 80 nến: phải báo lỗi dữ liệu (mã 2), thực tế mã {code}: {said!r} {pngs}")


def cmd_selftest(_args):
    if not HAVE_MPL:
        sys.stderr.write("BỎ QUA: không có matplotlib (python -m pip install matplotlib).\n")
        return 3
    here = os.path.dirname(os.path.abspath(__file__))

    def sample(case, stem, date, kinds):
        """kinds = (khung chính, khung vào lệnh, khung bối cảnh): crypto (h4, h1, d1), FX (h1, m15, h4)."""
        base = os.path.join(here, "..", "evals", case, "files")
        return {r: os.path.join(base, f"{stem}_{k}_{date}.csv") for r, k in zip(("primary", "entry", "context"), kinds)}

    btc = sample("btc-two-scale-structure-real-data", "btcusdt", "2026-12-15", ("h4", "h1", "d1"))
    btc_on_primary = dict(btc, entry=btc["primary"])                      # vào lệnh ngay trên H4
    usdjpy = sample("usdjpy-fx-profile-real-data", "usdjpy", "2026-12-17", ("h1", "m15", "h4"))
    # (nhãn, tệp, mã, thị trường, nguồn ghi trên hình): crypto spot và margin, vào lệnh trên khung chính, rồi FX (hồ sơ fx tự nhận theo tên mã USDJPY)
    runs = [r for r in (("BTCUSDT margin", btc, "BTCUSDT", "margin", "Binance"), ("BTCUSDT spot", btc, "BTCUSDT", "spot", "Binance"),
                        ("BTCUSDT margin vào lệnh trên H4", btc_on_primary, "BTCUSDT", "margin", "Binance"),
                        ("USDJPY FX margin", usdjpy, "USDJPY", "margin", None))
            if all(os.path.isfile(p) for p in r[1].values())]
    if not runs:
        print("BỎ QUA: không thấy dữ liệu mẫu (BTCUSDT, USDJPY) trong evals/")
        return 0
    calc = os.path.join(here, "chart_calc.py")
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        for label, files, symbol, market, exch in runs:
            tag = label.replace(" ", "_")
            r = subprocess.run([sys.executable, "-B", "-I", calc, "analyze", "--primary", files["primary"], "--entry-frame", files["entry"],
                                "--context", files["context"], "--symbol", symbol, "--market", market, "--tz", "7", "--json"],
                               capture_output=True, text=True, encoding="utf-8")
            if r.returncode != 0:
                bad.append(f"analyze {label} lỗi: {r.stderr[-200:]}")
                continue
            ja = os.path.join(tmp, f"a_{tag}.json")
            with open(ja, "w", encoding="utf-8") as fh:
                fh.write(r.stdout)
            out = os.path.join(tmp, tag)
            ns = argparse.Namespace(analysis=ja, primary=files["primary"], entry_frame=files["entry"], context=files["context"], out=out,
                                    exchange=exch, headline=None, only="primary,entry,context", dir=None)
            code = cmd_auto(ns)
            pngs = sorted(os.listdir(out)) if os.path.isdir(out) else []
            if code != 0 or len(pngs) != 3:
                bad.append(f"{label}: mã thoát {code}, số hình {len(pngs)}")
                continue
            has_suffix = [n_ for n_ in pngs if n_.endswith("_vao-lenh.png")]
            if ("trên H4" in label) != (len(has_suffix) == 1) or len(has_suffix) > 1:
                bad.append(f"{label}: tên tệp hình vào lệnh sai (khi vào lệnh ngay trên khung chính phải có đúng một tệp đuôi _vao-lenh): {pngs}")
            if label.startswith("USDJPY") and sorted(n_.rsplit("_", 1)[-1] for n_ in pngs) != ["15m.png", "1h.png", "4h.png"]:
                bad.append(f"{label}: bộ khung FX phải cho ba hình 4h, 1h, 15m, thực tế {pngs}")
            for name in pngs:
                p = os.path.join(out, name)
                with open(p, "rb") as fh:
                    head = fh.read(8)
                if head != b"\x89PNG\r\n\x1a\n" or os.path.getsize(p) < 30000:
                    bad.append(f"{label}/{name}: không phải PNG hợp lệ hoặc quá nhỏ")
        # trạng thái vô hiệu và đang hồi (v1.6.2): sửa kết quả BTC rồi vẽ, hình không được sập
        ja = os.path.join(tmp, "a_BTCUSDT_margin.json")
        if os.path.isfile(ja):
            with open(ja, encoding="utf-8") as fh:
                base = json.load(fh)
            ef = base["frames"]["entry"]
            level = ef["last_close"] + 2.0 * ef["atr14"]
            for tag_, sa_, reason in (("invalid", {"state": "INVALID", "side": "SHORT", "invalid_level": level, "pullback_bars": 3}, "phá hụt: x"),
                                      ("hoi", {"state": "PULLED_BACK", "side": "SHORT", "invalid_level": level, "pullback_bars": 3,
                                               "pullback_extreme": level}, "đóng cửa vượt P2 ngược xu thế"),
                                      ("sau", {"state": "TRIGGER", "side": "SHORT", "invalid_level": level, "pullback_bars": 3},
                                       "C2 hồi 92% quãng C1 (từ 80% trở lên): Down này không còn giá trị")):
                data = json.loads(json.dumps(base))
                data["setups"]["A"] = sa_
                data["setups"]["B"]["detail"]["status"] = {"state": "INVALID", "reason": reason, "bars_since_break": 3}
                if tag_ == "sau":                                       # C2 từ 80%: hình không dựng kế hoạch trên Down này
                    data["setups"]["B"]["detail"]["status"] = {"state": "INVALID", "reason": reason, "deep": 0.92}
                data["setups"]["B"]["detail"]["plan"].update({"extension_ready": False, "extension_basis": None, "wait": "INVALID",
                                                             "levels": {}, "plans": {}})
                jm = os.path.join(tmp, f"a_{tag_}.json")
                with open(jm, "w", encoding="utf-8") as fh:
                    json.dump(data, fh, ensure_ascii=False)
                out = os.path.join(tmp, "out_" + tag_)
                code = cmd_auto(argparse.Namespace(analysis=jm, primary=btc["primary"], entry_frame=btc["entry"], context=btc["context"],
                                                   dir=None, out=out, exchange="Binance", headline=None, only="primary,entry"))
                got = sorted(os.listdir(out)) if os.path.isdir(out) else []
                if code != 0 or len(got) != 2:
                    bad.append(f"vẽ trạng thái {tag_}: mã thoát {code}, hình {got}")
        # --dir: analyze chọn tệp theo bộ khung của hồ sơ, render chọn lại theo nhãn khung trong kết quả (FX: h1 chính, m15 vào lệnh, h4 bối cảnh;
        # crypto vào lệnh ngay trên khung chính: tệp vào lệnh là tệp khung chính)
        import shutil
        for label, files, symbol, market, on_primary in (("USDJPY --dir", usdjpy, "USDJPY", "margin", False),
                                                          ("BTCUSDT --dir --entry-on-primary", btc, "BTCUSDT", "margin", True)):
            if not all(os.path.isfile(p) for p in files.values()):
                continue
            names = ({"primary": "h1.csv", "entry": "m15.csv", "context": "h4.csv"} if symbol == "USDJPY"
                     else {"primary": "h4.csv", "entry": "h1.csv", "context": "d1.csv"})
            dd = os.path.join(tmp, "dir_" + symbol)
            os.makedirs(dd, exist_ok=True)
            for role, nm in names.items():
                shutil.copy(files[role], os.path.join(dd, nm))
            cmd = [sys.executable, "-B", "-I", calc, "analyze", "--dir", dd, "--symbol", symbol, "--market", market, "--tz", "7", "--json"]
            if on_primary:
                cmd.append("--entry-on-primary")
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
            if r.returncode != 0:
                bad.append(f"{label}: analyze lỗi: {r.stderr[-200:]}")
                continue
            ja = os.path.join(tmp, f"a_dir_{symbol}.json")
            with open(ja, "w", encoding="utf-8") as fh:
                fh.write(r.stdout)
            out = os.path.join(tmp, "out_dir_" + symbol)
            code = cmd_auto(argparse.Namespace(analysis=ja, primary=None, entry_frame=None, context=None, dir=dd, out=out,
                                               exchange=None, headline=None, only="primary,entry,context"))
            got = sorted(os.listdir(out)) if os.path.isdir(out) else []
            want_tail = ["15m.png", "1h.png", "4h.png"] if symbol == "USDJPY" else ["1d.png", "4h.png", "4h_vao-lenh.png"]
            if code != 0 or sorted(n_.split("_", 2)[2] for n_ in got) != sorted(want_tail):
                bad.append(f"{label}: mã thoát {code}, hình {got}, cần đuôi {want_tail}")
        # hình kế hoạch (v1.9): vẽ từ kế hoạch giả quanh giá hiện tại của USDJPY (bán chờ kích hoạt, mua đã kích hoạt có hai mục tiêu extension, mua và
        # bán trên khung chính với mục tiêu rất xa); kế hoạch có dừng lỗ sai phía bị từ chối, không vẽ
        ja_fx, dd_fx = os.path.join(tmp, "a_dir_USDJPY.json"), os.path.join(tmp, "dir_USDJPY")
        if os.path.isfile(ja_fx) and os.path.isdir(dd_fx):
            cx = build_ctx(argparse.Namespace(analysis=ja_fx, exchange=None, headline=None, dir=dd_fx, primary=None, entry_frame=None, context=None))
            cur_, ap_ = cx.cur, cx.fr["primary"]["atr14"]

            def spec_(side, stage, setup, frame, far_t=False, ext=False, zone_=False, no_t=None):
                sg_ = -1 if side == "SHORT" else 1
                e_ = cur_ + sg_ * 0.6 * ap_ if stage == "NEAR" else (cur_ - sg_ * 0.8 * ap_ if stage == "WATCH" else cur_)
                k_ = 30.0 if far_t else 2.5
                if ext:
                    tg_ = [{"price": e_ + sg_ * k_ * ap_, "basis": "extension của chu kỳ", "rr": {"sát": 2.1, "rộng": 1.4}},
                           {"price": e_ + sg_ * (k_ + 2.0) * ap_, "basis": "extension của chu kỳ", "rr": {"sát": 3.5, "rộng": 2.4}}]
                    main_ = {"sát": 0, "rộng": 0}
                else:
                    tg_ = [{"price": e_ + sg_ * 1.0 * ap_, "basis": "cản gần", "rr": {"sát": 0.5, "rộng": 0.4}},
                           {"price": e_ + sg_ * k_ * ap_, "basis": "điểm cuối C1", "rr": {"sát": 2.1, "rộng": 1.4}}]
                    main_ = {"sát": 1, "rộng": 1}
                sp_ = {"schema": 1, "stage": stage, "setup": setup, "side": side, "frame": frame,
                       "entry": {"price": e_, "kind": "close" if stage == "READY" else "ref",
                                 "trigger": None if stage == "READY" else "giá hồi về vùng hai EMA, rồi nến đóng cửa kích hoạt"},
                       "stops": [{"name": "sát", "price": e_ - sg_ * 1.2 * ap_, "atr": 1.2}, {"name": "rộng", "price": e_ - sg_ * 2.0 * ap_, "atr": 2.0}],
                       "targets": tg_, "main": main_,
                       "cancel": {"price": e_ - sg_ * 1.5 * ap_, "text": "đóng cửa vượt mốc hủy"} if stage == "NEAR" else None,
                       "p1": e_ if zone_ else None, "zone": [e_ - 0.5 * ap_, e_ + 0.5 * ap_] if zone_ else None}
                if no_t:                                                     # THEO DÕI chưa phá P1: chưa có mục tiêu, chỉ vẽ hướng đi
                    sp_.update(targets=[], main={}, no_target=no_t)
                return sp_
            plan_cases = (("bán chờ kích hoạt setup A, 15m", spec_("SHORT", "NEAR", "A", "entry")),
                          ("mua đã kích hoạt, hai mục tiêu extension, 15m", spec_("LONG", "READY", "A", "entry", ext=True)),
                          ("mua chờ kích hoạt setup B trên 1h, mục tiêu rất xa, có vùng test", spec_("LONG", "NEAR", "B", "primary", far_t=True, zone_=True)),
                          ("bán đã kích hoạt setup B trên 1h, mục tiêu rất xa", spec_("SHORT", "READY", "B", "primary", far_t=True)),
                          ("mua THEO DÕI setup A chờ nhịp hồi, 15m, có mục tiêu", spec_("LONG", "WATCH", "A", "entry")),
                          ("bán THEO DÕI setup A chờ nhịp hồi, 15m, có mục tiêu theo extension", spec_("SHORT", "WATCH", "A", "entry", ext=True)),
                          ("mua THEO DÕI setup B chờ nến phá P1 trên 1h, chưa có mục tiêu",
                           spec_("LONG", "WATCH", "B", "primary", zone_=True, no_t="chưa có nến 1h đóng cửa trên đỉnh C1, nên chưa kéo Fibo extension")),
                          ("bán THEO DÕI setup B chờ nến phá P1 trên 1h, chưa có mục tiêu",
                           spec_("SHORT", "WATCH", "B", "primary", no_t="chưa có nến 1h đóng cửa dưới đáy C1, nên chưa kéo Fibo extension")))
            for k_i, (lab_, sp_) in enumerate(plan_cases):
                jf = os.path.join(tmp, f"spec_{k_i}.json")
                with open(jf, "w", encoding="utf-8") as fh:
                    json.dump(sp_, fh, ensure_ascii=False)
                out_ = os.path.join(tmp, f"plan_{k_i}")
                code = cmd_plan(argparse.Namespace(spec=jf, analysis=ja_fx, dir=dd_fx, primary=None, entry_frame=None, context=None, out=out_,
                                                   exchange=None, headline=None))
                got = sorted(os.listdir(out_)) if os.path.isdir(out_) else []
                head = b""
                if got:
                    with open(os.path.join(out_, got[0]), "rb") as fh:
                        head = fh.read(8)
                if code != 0 or len(got) != 1 or not got[0].endswith("_ke-hoach.png") or head != b"\x89PNG\r\n\x1a\n" \
                        or os.path.getsize(os.path.join(out_, got[0])) < 30000:
                    bad.append(f"hình kế hoạch ({lab_}): mã thoát {code}, tệp {got}")
            wrong = spec_("SHORT", "READY", "A", "entry")
            wrong["stops"][0]["price"] = cur_ - 1.0 * ap_                  # dừng lỗ của lệnh bán nằm dưới điểm vào
            jf = os.path.join(tmp, "spec_wrong.json")
            with open(jf, "w", encoding="utf-8") as fh:
                json.dump(wrong, fh, ensure_ascii=False)
            out_ = os.path.join(tmp, "plan_wrong")
            with contextlib.redirect_stderr(io.StringIO()):                # thông báo lỗi ra stderr là đúng ý: không in ra làm rối kết quả
                code = cmd_plan(argparse.Namespace(spec=jf, analysis=ja_fx, dir=dd_fx, primary=None, entry_frame=None, context=None, out=out_,
                                                   exchange=None, headline=None))
            if code != 2 or os.path.isdir(out_):
                bad.append(f"kế hoạch dừng lỗ sai phía phải bị từ chối (mã 2) và không ghi hình: mã {code}")
            # THEO DÕI mà không có mục tiêu thì phải nêu lý do (no_target); NEAR hoặc READY không được phép thiếu mục tiêu
            no_reason = spec_("LONG", "WATCH", "B", "primary", no_t="x")
            no_reason.pop("no_target")
            only_watch = spec_("LONG", "NEAR", "B", "primary", no_t="x")
            if not validate_plan(no_reason) or not validate_plan(only_watch) or validate_plan(spec_("LONG", "WATCH", "B", "primary", no_t="x")):
                bad.append("validate_plan: kế hoạch không mục tiêu chỉ hợp lệ với THEO DÕI có no_target")
        # không truyền --out: hình vào "nhận định/<MÃ>/" trong thư mục làm việc; các bộ hình cũ hơn của mã được dọn (--keep, mặc định 1)
        ja = os.path.join(tmp, "a_BTCUSDT_margin.json")
        if os.path.isfile(ja):
            dflt = os.path.join(tmp, OUTPUT_ROOT, "BTCUSDT")
            os.makedirs(dflt, exist_ok=True)

            def draw_default(**kw):
                cwd_ = os.getcwd()
                os.chdir(tmp)
                try:
                    return cmd_auto(argparse.Namespace(analysis=ja, primary=btc["primary"], entry_frame=btc["entry"], context=btc["context"],
                                                       dir=None, out=kw.pop("out", None), exchange=None, headline=None, only="primary", **kw))
                finally:
                    os.chdir(cwd_)

            for old_name in ("BTCUSDT_20200101-0000_4h.png", "BTCUSDT_20200101-0000_1h_ke-hoach.png",        # bộ cũ do script đặt tên: bị dọn
                             "BTCUSDT_20200101-0000_4h_v1.png", "ETHUSDT_20200101-0000_4h.png", "ghi-chu.txt"):   # tên tự đặt, mã khác, không phải hình: giữ
                open(os.path.join(dflt, old_name), "wb").close()
            code = draw_default()                                                     # không truyền keep: mặc định giữ 1 bộ
            got = sorted(os.listdir(dflt))
            fresh = [g for g in got if IMG_RE.match(g) and not g.startswith("BTCUSDT_20200101") and not g.startswith("ETHUSDT")]
            if code != 0 or len(fresh) != 1 or not fresh[0].endswith("_4h.png"):
                bad.append(f"thư mục mặc định: mã thoát {code}, hình mới trong nhận định/BTCUSDT: {fresh}")
            if sorted(set(got) - set(fresh)) != ["BTCUSDT_20200101-0000_4h_v1.png", "ETHUSDT_20200101-0000_4h.png", "ghi-chu.txt"]:
                bad.append(f"thư mục mặc định: bộ cũ phải bị dọn, còn tệp tự đặt tên, mã khác, không phải hình phải còn nguyên: {got}")
            # --keep 0 không dọn; --out không dọn dù --keep 1
            for label, kw in (("--keep 0", {"keep": 0}), ("--out", {"keep": 1, "out": os.path.join(tmp, "tuy-chon")})):
                folder = kw.get("out") or dflt
                os.makedirs(folder, exist_ok=True)
                open(os.path.join(folder, "BTCUSDT_20200101-0000_1h.png"), "wb").close()
                code = draw_default(**dict(kw))
                if code != 0 or not os.path.isfile(os.path.join(folder, "BTCUSDT_20200101-0000_1h.png")):
                    bad.append(f"{label}: không được dọn hình cũ (mã thoát {code})")
    note_fx = param_note({"asset_class": {"profile": "fx", "overrides": {}}, "params": {"flat_atr": 0.65}})
    note_au = param_note({"asset_class": {"profile": "gold", "overrides": {}}, "params": {"flat_atr": 0.65},
                          "frame_set": {"profile": "gold", "matches": True, "expected": {"context": "D1", "primary": "H4", "entry": "H1"}}})
    note_ov = param_note({"asset_class": {"profile": "fx", "overrides": {"flat_atr": 3.0}}, "params": {"flat_atr": 3.0}})
    for name, ok in (("param_note fx", bool(note_fx) and "0.65 ATR" in note_fx[0]),
                     ("param_note vàng nêu hồ sơ, bộ khung 1d + 4h, vào lệnh 1h",
                      bool(note_au) and "Hồ sơ vàng XAUUSD" in note_au[0] and "bộ khung 1d + 4h, vào lệnh 1h" in note_au[0]),
                     ("nguồn trên hình: cột source thắng; vàng không rõ nguồn thì nói thẳng; FX là Yahoo, còn lại Binance",
                      default_exchange({"data_source": {"label": "chỉ số X"}, "costs": {"kind": "gold"}}) == "chỉ số X"
                      and default_exchange({"costs": {"kind": "gold"}, "asset_class": {"profile": "fx"}}) == "CSV (nguồn không ghi)"
                      and default_exchange({"asset_class": {"profile": "fx"}}) == "Yahoo Finance"
                      and default_exchange({"asset_class": {"profile": "crypto"}}) == "Binance"),
                     ("param_note ghi đè", bool(note_ov) and "flat_atr = 3" in note_ov[0] and note_ov[1] == "#b45309"),
                     ("param_note crypto mặc định không ghi gì", param_note({"asset_class": {"profile": "crypto", "overrides": {}},
                                                                             "params": {"flat_pct": 1.0, "flat_atr": None}}) is None),
                     ("param_note bản analyze cũ", bool(param_note({"params": {"flat_pct": 0.16}}))),
                     ("param_note FX nêu bộ khung 4h + 1h, vào lệnh 15m",
                      "bộ khung 4h + 1h, vào lệnh 15m" in param_note({"asset_class": {"profile": "fx", "overrides": {}},
                                                                    "params": {"flat_atr": 0.65},
                                                                    "frame_set": {"profile": "fx", "matches": True,
                                                                                  "expected": {"context": "H4", "primary": "H1", "entry": "M15"}}})[0]),
                     ("param_note cảnh báo khung không khớp bộ khung của hồ sơ (màu cam)",
                      (lambda n_: bool(n_) and "khác bộ khung hồ sơ crypto" in n_[0] and "(1d + 4h, vào lệnh 1h)" in n_[0] and n_[1] == "#b45309")(
                          param_note({"asset_class": {"profile": "crypto", "overrides": {}}, "params": {"flat_pct": 1.0, "flat_atr": None},
                                      "frame_set": {"profile": "crypto", "matches": False,
                                                    "expected": {"context": "D1", "primary": "H4", "entry": "H1"},
                                                    "given": {"context": "D1", "primary": "H1", "entry": "M15"}}}))),
                     ("param_note không ghi gì khi khung khớp và hồ sơ crypto mặc định",
                      param_note({"asset_class": {"profile": "crypto", "overrides": {}}, "params": {"flat_pct": 1.0, "flat_atr": None},
                                  "frame_set": {"profile": "crypto", "matches": True}}) is None),
                     ("param_note ghi đè kiểu bool in đúng chữ", "context_gate = False" in param_note(
                         {"asset_class": {"profile": "crypto", "overrides": {"context_gate": False}}, "params": {}})[0]),
                     ("date_fmt: khung ngày chỉ ngày/tháng, khung nhỏ hơn kèm giờ",
                      (lambda c_: date_fmt(c_, "context")(datetime(2026, 12, 17, 5, 30)) == "17/12 05:30"
                       and date_fmt(c_, "primary")(datetime(2026, 12, 17, 5, 30)) == "17/12")(
                          type("C", (), {"fr": {"context": {"label": "H4", "bar_seconds": 14400},
                                                "primary": {"label": "D1"}}})())),
                     ("slope_word theo ATR", slope_word({"ema_slow_change_pct": 0.3, "ema_slow_change_atr": 1.9, "flat_pct": 1.0,
                                                          "flat_atr": 0.65, "flat_rule": "atr"}).startswith("dốc lên +0.3%/20 nến (+1.9 ATR)")),
                     ("slope_word theo phần trăm, bản analyze cũ", slope_word({"ema_slow_change_pct": 0.3, "flat_pct": 1.0})
                      == "đi ngang +0.3%/20 nến")):
        if not ok:
            bad.append(name)
    # Fibo extension chỉ vẽ sau khi đã phá P1: JSON có sẵn số (bản phân tích cũ) thì trạng thái chờ phá vẫn không vẽ
    def fake(state, basis="cycle"):
        c = type("C", (), {})()
        c.stateB, c.cur, c.dirn, c.setupA = state, 105.0, -1, {"state": "WAIT_PULLBACK"}
        c.fr = {"primary": {"atr14": 2.0}}
        c.plan = {"anchors": {"P1": 100.0}, "extension_basis": basis,
                  "plans": {"wide": {"rows": [{"price": 90.0, "level": 1.0, "usable": True, "rr": 1.5}],
                                     "tp1": {"price": 90.0, "level": 1.0, "rr": 1.5}, "tp2": None}}}
        return c
    wait_paths = scenario_paths(fake("WAIT_BREAK"), 100, (103.0, 110.0))
    done_paths = scenario_paths(fake("BROKEN"), 100, (103.0, 110.0))
    for name, ok in (("chưa phá: không có mức extension nào để vẽ", plan_rows(fake("WAIT_BREAK")) == ([], None, None)),
                     ("đã phá: mức extension được vẽ", [r["price"] for r in plan_rows(fake("BROKEN"))[0]] == [90.0]),
                     ("chưa phá: mũi tên 2 vẫn vẽ (phá, test lại, đi tiếp) nhưng không nhắm mục tiêu nào",
                      wait_paths[2] == 0 and wait_paths[1] is not None and abs(wait_paths[1][-1][1] - (100.0 - NO_TARGET_ATR * 2.0)) < 1e-9
                      and all(abs(y - 90.0) > 1e-9 for _x, y in wait_paths[1])),
                     ("đã phá: mũi tên 2 đi tới mục tiêu extension", done_paths[2] == 1 and done_paths[1][-1][1] == 90.0),
                     ("đã phá nhưng mức không lấy từ chu kỳ (JSON cũ hoặc chu kỳ chưa phá): không vẽ mức, mũi tên vẫn có",
                      plan_rows(fake("BROKEN", None)) == ([], None, None) and scenario_paths(fake("BROKEN", None), 100, None)[1] is not None
                      and scenario_paths(fake("BROKEN", None), 100, None)[2] == 0)):
        if not ok:
            bad.append(name)
    gone = fake("BROKEN")                       # giá đã đi qua hết các mức của chu kỳ
    gone.plan["plans"]["wide"] = {"rows": [{"price": 110.0, "level": 1.0, "usable": False, "rr": None, "beyond_entry": False}],
                                  "tp1": None, "tp2": None, "all_passed": True}
    gone.cycle = {"frame": "H4", "direction": "DOWN", "state": "CONFIRMED"}
    for name, ok in (("đã qua hết mức chu kỳ: mũi tên 2 không nhắm mục tiêu, nhãn nói chốt theo cản",
                      scenario_paths(gone, 100, None)[2] == 0 and "chốt theo cản" in no_target_label(gone, "1h", 100.0)
                      and "RR" not in no_target_label(gone, "1h", 100.0)),):
        if not ok:
            bad.append(name)
    paid = fake("BROKEN")                       # RR trên hình tính sau phí: vào 100, dừng 101, đích 98, phí 0.1%/chiều
    paid.plan = {"stops": {"wide": 101.0}, "anchors": {"P1": 98.0}}
    paid.costs = {"fee_pct_side": 0.1, "spread_pips": 0.0}
    old_json = fake("BROKEN")
    old_json.plan = paid.plan
    for name, ok in (("RR ví dụ sau phí: (2 - 0.2) / (1 + 0.2) = 1.5", abs(example_plan(paid, (100.0, 103.0))["rr"] - 1.5) < 1e-9),
                     ("JSON cũ không có phí: RR thô 2.0", abs(example_plan(old_json, (100.0, 103.0))["rr"] - 2.0) < 1e-9),
                     ("phí theo pip cho cặp JPY", abs(cost_price(type("C", (), {"costs": {"spread_pips": 2.0, "pip": 0.01}})(), 162.0)
                                                  - 0.02) < 1e-12)):
        if not ok:
            bad.append(name)
    # RR của setup A khi kích hoạt (v1.7): P1 còn phía trước thì giữ đúng công thức cũ; P1 đã bị vượt thì không bao giờ lấy P1 làm mục tiêu
    def near_all(got, want, tol=1e-3):
        return len(got) == len(want) and all(abs(g - w) <= tol for g, w in zip(got, want))

    s_ahead = trigger_rr(100.0, 102.0, -1, 90.0, 103.0, 1.0, 2.0, [95.0, 92.0, 120.0, 85.0], [], 0.0, 4)
    l_ahead = trigger_rr(100.0, 98.0, +1, 110.0, 97.0, 1.0, 2.0, [105.0, 108.0, 90.0, 115.0], [], 0.0, 4)
    bnb = trigger_rr(946.79, 940.0, +1, 923.93, 930.0, 4.0, 12.0, [900.0, 920.0], [], 1.0, 2)    # BNBUSDT 18/01/2026 19:00: P1 đã bị vượt
    ext_up = trigger_rr(100.0, 98.0, +1, 95.0, 96.0, 1.0, 2.0, [], [99.0, 130.0, 104.0, 112.0], 0.0, 4)
    ext_dn = trigger_rr(100.0, 102.0, -1, 105.0, 104.0, 1.0, 2.0, [], [96.0, 70.0, 90.0], 0.0, 4)
    ext_low = trigger_rr(100.0, 98.0, +1, 95.0, 96.0, 1.0, 2.0, [], [100.5], 0.0, 4)
    for name, ok in (
            ("RR setup A, bán, P1 còn phía trước: mục tiêu là cản 95, 92 rồi P1 90 (cản ngoài khoảng bị loại); RR sát 2.17/3.48/4.35, rộng 1.67/2.67/3.33; đạt",
             s_ahead["basis"] == "c1_end" and not s_ahead["beyond"] and s_ahead["targets"] == [95.0, 92.0, 90.0]
             and abs(s_ahead["stop_t"] - 102.3) < 1e-9 and near_all(s_ahead["rr_t"], [5 / 2.3, 8 / 2.3, 10 / 2.3])
             and near_all(s_ahead["rr_w"], [5 / 3, 8 / 3, 10 / 3]) and s_ahead["ok"] is True),
            ("RR setup A, mua, P1 còn phía trước: mục tiêu 105, 108 rồi P1 110; RR sát 2.17/3.48/4.35; đạt",
             l_ahead["basis"] == "c1_end" and l_ahead["targets"] == [105.0, 108.0, 110.0] and abs(l_ahead["stop_t"] - 97.7) < 1e-9
             and near_all(l_ahead["rr_t"], [5 / 2.3, 8 / 2.3, 10 / 2.3]) and l_ahead["ok"] is True),
            ("RR setup A, P1 đã bị vượt và chưa có mức extension (BNBUSDT 18/01/2026): KHÔNG lấy P1 làm mục tiêu, không có con số RR nào, ok = None",
             bnb["beyond"] and bnb["basis"] is None and bnb["targets"] == [] and bnb["rr_t"] == [] and bnb["rr_w"] == [] and bnb["ok"] is None),
            ("RR setup A, mua, P1 đã bị vượt, có mức extension: chỉ lấy mức còn phía trước (99 đã qua bị loại), gần trước xa sau; RR sát 1.74/5.22/13.04; "
             "đạt, TP1 là mức gần nhất (104) với dừng lỗ sát",
             ext_up["beyond"] and ext_up["basis"] == "extension" and ext_up["targets"] == [104.0, 112.0, 130.0]
             and near_all(ext_up["rr_t"], [4 / 2.3, 12 / 2.3, 30 / 2.3]) and near_all(ext_up["rr_w"], [1.0, 3.0, 7.5]) and ext_up["ok"] is True
             and ext_up["tp1"] == (0, "sát")),
            ("RR setup A, P1 đã bị vượt, dừng lỗ sát nhỏ hơn 1 ATR khung chính nên không dùng: TP1 là mức thứ hai (120) với dừng lỗ rộng",
             (lambda r: r["basis"] == "extension" and r["targets"] == [101.0, 120.0, 150.0] and r["risk_t"] < 3.0 and r["ok"] is True
              and r["tp1"] == (1, "rộng") and near_all(r["rr_w"], [0.1, 2.0, 5.0]))(
                 trigger_rr(100.0, 99.5, +1, 95.0, 90.0, 0.5, 3.0, [], [101.0, 150.0, 120.0], 0.0, 4))),
            ("RR setup A, bán, P1 đã bị vượt, có mức extension: 96, 90, 70 gần trước xa sau; đạt",
             ext_dn["beyond"] and ext_dn["basis"] == "extension" and ext_dn["targets"] == [96.0, 90.0, 70.0] and ext_dn["ok"] is True),
            ("RR setup A, P1 đã bị vượt, mức extension quá gần nên RR < 1: không đạt (False, không phải None)",
             ext_low["basis"] == "extension" and ext_low["ok"] is False and ext_low["rr_t"][0] < 1.0),
            ("mục tiêu lên hình: cản và P1 luôn vẽ; extension cách giá quá 10 ATR khung chính (130 cách 30 điểm, ATR 2) chỉ ghi trong thẻ",
             rr_visible_targets(s_ahead, 2.0) == [95.0, 92.0, 90.0] and rr_visible_targets(ext_up, 2.0) == [104.0, 112.0])):
        if not ok:
            bad.append(name)
    sp_ok = {"side": "SHORT", "stage": "NEAR", "entry": {"price": 100.0}, "stops": [{"name": "rộng", "price": 101.0}],
             "targets": [{"price": 97.0, "rr": {"rộng": 3.0}}], "main": {"rộng": 0}}
    for name, ok in (("validate_plan: kế hoạch bán đúng phía không có lỗi", validate_plan(sp_ok) == []),
                     ("validate_plan: dừng lỗ của lệnh bán nằm dưới điểm vào bị chặn",
                      any("sai phía" in e for e in validate_plan(dict(sp_ok, stops=[{"name": "rộng", "price": 99.0}])))),
                     ("validate_plan: mục tiêu của lệnh bán nằm trên điểm vào bị chặn",
                      any("sai phía" in e for e in validate_plan(dict(sp_ok, targets=[{"price": 103.0, "rr": {}}])))),
                     ("validate_plan: lệnh mua cần dừng lỗ dưới và mục tiêu trên điểm vào",
                      validate_plan(dict(sp_ok, side="LONG", stops=[{"name": "rộng", "price": 99.0}], targets=[{"price": 103.0, "rr": {}}])) == []),
                     ("validate_plan: thiếu mục tiêu chính của một dừng lỗ", any("mục tiêu chính" in e for e in validate_plan(dict(sp_ok, main={})))),
                     ("validate_plan: thiếu hướng", bool(validate_plan({"stage": "NEAR"}))),
                     ("rr_text bỏ phương án không có RR và ghi n/a khi rỗng", rr_text({"sát": 2.1, "rộng": None}) == "RR 2.10 sát" and rr_text({}) == "RR n/a"),
                     ("rr_text đủ chữ", rr_text({"sát": 2.1, "rộng": 1.4}, True) == "RR 2.10 với dừng lỗ sát, 1.40 với dừng lỗ rộng"),
                     ("thư mục mặc định cho EUR/USD", default_out_dir("EUR/USD") == os.path.join(OUTPUT_ROOT, "EURUSD")),
                     ("tên mã không có ký tự hợp lệ", safe_symbol("?") == "MA"),
                     ("nice_step", nice_step(0.9) in (0.1, 0.2, 0.25)), ("step_decimals", step_decimals(0.25) == 2),
                     ("decimals_of", cc.decimals_of("6.99100000") == 3)):
        if not ok:
            bad.append(name)
    def one(h, l, closed=True):
        return {"t": None, "o": l, "h": h, "l": l, "c": h, "v": 0, "closed": closed}
    flats = type("C", (), {})()
    flats.frames = {"entry": {"bars": [one(2, 1), one(3, 3), one(4, 3), one(5, 5, False)], "dec": 2, "ind": None}}
    drop_flat_bars(flats, "entry")
    drop_flat_bars(flats, "context")                               # khung không có: không làm gì
    if [b["h"] for b in flats.frames["entry"]["bars"]] != [2, 4, 5] or flats.frames["entry"]["ind"]["n_closed"] != 2:
        bad.append("drop_flat_bars: phải bỏ nến đứng im đã đóng, giữ nến đang chạy và tính lại EMA")
    _selftest_frames(btc, bad)
    _selftest_other_python(bad)
    _selftest_prune(bad)
    if bad:
        print("LỖI:\n- " + "\n- ".join(bad))
        return 1
    print(f"Result: ALL PASSED ({3 * len(runs)} hình: " + ", ".join(r[0] for r in runs) + ")")
    return 0


def _nonneg_int(text):
    try:
        v = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} không phải số nguyên") from None
    if v < 0:
        raise argparse.ArgumentTypeError("phải là số nguyên không âm")
    return v


def _positive_int(text):
    v = _nonneg_int(text)
    if v < 1:
        raise argparse.ArgumentTypeError("phải từ 1 trở lên")
    return v


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="Vẽ hình minh họa cho nhận định từ kết quả analyze --json và các CSV nến.")
    sub = ap.add_subparsers(dest="cmd")
    au = sub.add_parser("auto", help="vẽ tối đa ba hình từ kết quả phân tích")
    au.add_argument("--analysis", required=True, help="tệp JSON do `chart_calc.py analyze --json` tạo ra")
    au.add_argument("--dir", help="thư mục có CSV đặt tên theo khung (h4.csv, h1.csv, d1.csv, m15.csv), cùng thư mục đã đưa vào `analyze --dir`: "
                                  "tự chọn tệp theo nhãn khung trong kết quả phân tích; tệp truyền riêng thắng")
    au.add_argument("--primary", help="CSV khung chính (crypto: H4 · FX: H1), đúng tệp đã đưa vào analyze; bắt buộc nếu không có --dir")
    au.add_argument("--entry-frame", help="CSV khung vào lệnh (crypto: H1 · FX: M15; hoặc cùng tệp với --primary), đúng tệp đã đưa vào analyze")
    au.add_argument("--context", help="CSV khung bối cảnh (crypto: D1 · FX: H4), đúng tệp đã đưa vào analyze")
    au.add_argument("--out", help='thư mục lưu PNG; bỏ trống thì lưu vào "nhận định/<MÃ>/" trong thư mục làm việc')
    au.add_argument("--exchange", default=None,
                    help="nguồn dữ liệu ghi trên hình; mặc định Binance (crypto) hoặc Yahoo Finance (FX); nguồn khác thì nêu rõ")
    au.add_argument("--headline", help="dòng KẾT LUẬN của báo cáo, để hình khung chính ghi đúng như văn bản")
    au.add_argument("--only", default="primary,entry,context")
    au.add_argument("--keep", type=_nonneg_int, default=DEFAULT_KEEP,
                    help="khi lưu vào thư mục mặc định (không truyền --out): giữ bấy nhiêu bộ hình mới nhất của mã, xóa bộ cũ hơn "
                         "(mặc định 1; 0 là không dọn)")
    pn = sub.add_parser("plan", help="vẽ hình kế hoạch (điểm vào, dừng lỗ, mũi tên tới mục tiêu) từ tệp ke-hoach.json do scan_fx.py ghi")
    pn.add_argument("--spec", required=True, help="tệp ke-hoach.json (xem validate_plan trong render_chart.py về các trường)")
    pn.add_argument("--analysis", required=True, help="tệp JSON do `chart_calc.py analyze --json` tạo ra, cùng lượt phân tích với kế hoạch")
    pn.add_argument("--dir", help="thư mục có CSV đặt tên theo khung (m15.csv, h1.csv, h4.csv...), như ở lệnh auto")
    pn.add_argument("--primary", help="CSV khung chính; bắt buộc nếu không có --dir")
    pn.add_argument("--entry-frame", help="CSV khung vào lệnh")
    pn.add_argument("--context", help="CSV khung bối cảnh")
    pn.add_argument("--out", help='thư mục lưu PNG; bỏ trống thì lưu vào "nhận định/<MÃ>/" trong thư mục làm việc')
    pn.add_argument("--exchange", default=None, help="nguồn dữ liệu ghi trên hình (mặc định Yahoo Finance với FX)")
    pn.add_argument("--headline", default=None)
    pn.add_argument("--keep", type=_nonneg_int, default=DEFAULT_KEEP,
                    help="khi lưu vào thư mục mặc định (không truyền --out): giữ bấy nhiêu bộ hình mới nhất của mã, xóa bộ cũ hơn "
                         "(mặc định 1; 0 là không dọn)")
    pr = sub.add_parser("prune", help="dọn các bộ hình cũ trong nhận định/ (mặc định chỉ liệt kê; thêm --apply mới xóa; không cần matplotlib)")
    pr.add_argument("--root", default=OUTPUT_ROOT, help='thư mục gốc có một thư mục con cho mỗi mã (mặc định "nhận định" trong thư mục làm việc)')
    pr.add_argument("--symbol", help="chỉ dọn một mã")
    pr.add_argument("--keep", type=_positive_int, default=DEFAULT_KEEP, help="số bộ mới nhất giữ lại cho mỗi mã (mặc định 1)")
    pr.add_argument("--apply", action="store_true", help="xóa thật; không có cờ này chỉ liệt kê các tệp sẽ bị xóa")
    sub.add_parser("selftest", help="vẽ thử từ dữ liệu mẫu BTCUSDT (cần matplotlib)")
    args = ap.parse_args(argv)
    other = drawing_python() if args.cmd in ("auto", "plan", "selftest") and not HAVE_MPL else None
    if other:                                                       # giữ nguyên đối số, đầu ra và mã thoát
        return subprocess.run([other, "-B", "-I", os.path.abspath(__file__), *(sys.argv[1:] if argv is None else argv)]).returncode
    if args.cmd == "auto":
        return cmd_auto(args)
    if args.cmd == "plan":
        return cmd_plan(args)
    if args.cmd == "prune":
        return cmd_prune(args)
    if args.cmd == "selftest":
        return cmd_selftest(args)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
