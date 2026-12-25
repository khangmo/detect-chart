#!/usr/bin/env python3
"""grid_fx.py - một trang HTML: mỗi cặp FOREX một dòng, bốn biểu đồ 1d, 4h, 1h, 15m; bấm vào ảnh để xem toàn màn hình.

Không thêm quy tắc và không thêm kiểu vẽ: nến tải bằng fetch_fx.py, phân tích và kết luận lấy từ scan_fx.run_scan, hình do
render_chart.py vẽ. Khung 4h, 1h, 15m giống hệt ba hình bối cảnh, khung chính, khung vào lệnh của bộ skill. Khung 1d chỉ để tham khảo:
vẽ bằng cùng kiểu hình bối cảnh từ nến ngày, không kéo chu kỳ Fibo (FX kéo chu kỳ trên 4h) và không tham gia kết luận.

    python grid_fx.py                                    # 24 cặp, ghi vào bieu-do-fx/<ngày-giờ>/bieu-do.html
    python grid_fx.py --pairs EUR/USD,NZDUSD             # chỉ vài cặp
    python grid_fx.py --out-dir bieu-do-fx/x --no-fetch  # vẽ lại từ nến đã tải
    python grid_fx.py selftest                           # kiểm phần dựng trang, không cần mạng và matplotlib
"""
from __future__ import annotations

import argparse
import base64
import contextlib
import copy
import html
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import chart_calc as c  # noqa: E402
import render_chart as rc  # noqa: E402
import scan_fx as s  # noqa: E402

VERSION = "1.12.4"
FRAMES = ("1d", "4h", "1h", "15m")


def fetch(pair: str, data_dir: str):
    cmd = [sys.executable, "-B", "-I", os.path.join(HERE, "fetch_fx.py"), pair, "--out-dir", os.path.join(data_dir, pair),
           "--frames", "m15,h1,h4,d1"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    except subprocess.TimeoutExpired:
        return False, "quá thời gian chờ khi tải"
    lines = [ln for ln in (r.stdout or "").splitlines() if ln.strip()]
    return r.returncode == 0, (lines[-1] if lines else (r.stderr or "").strip()[-200:])


def daily_context(ctx, pair: str, d1_path: str):
    """Ngữ cảnh vẽ hình 1d: bản sao của ngữ cảnh FX, thay khung bối cảnh bằng nến ngày."""
    res = c.analyze(c.closed_only(c.load_ohlcv(d1_path)), None, None, pair, "margin", ctx.tz,
                    {"entry": None, "stop": None, "equity": None, "risk": None}, asset_class="fx")
    fr = res["frames"]["primary"]
    d = copy.copy(ctx)
    d.cycle = None
    d.lean = 0                                  # hướng đọc trên hình 1d theo chính xu thế ngày, không theo khung chính
    d.fr = {**ctx.fr, "context": fr}
    bars, dec = rc.load_frame(d1_path, fr.get("dropped_open_bars", 0))
    d.frames = {**ctx.frames, "context": dict(bars=bars, dec=dec, ind=rc.indicators(bars))}
    main_trend, day_trend = (ctx.a.get("bias") or {}).get("primary_trend"), fr["trend"]["state"]
    agree = "UNCLEAR"
    if main_trend in ("UP", "DOWN") and day_trend in ("UP", "DOWN"):
        agree = "AGREE" if main_trend == day_trend else "CONFLICT"
    d.a = {**ctx.a, "bias": {**(ctx.a.get("bias") or {}), "context_agreement": agree}}
    return d


def draw_pair(row: dict, img_dir: str):
    """{khung: đường dẫn PNG} và {khung: lý do không vẽ được}."""
    imgs, errs = {}, {}
    pdir, pair = row["files"]["dir"], row["pair"]
    args = argparse.Namespace(analysis=row["files"]["analysis"], exchange=None, headline=row["headline"] or None, dir=pdir,
                              primary=None, entry_frame=None, context=None)
    try:
        ctx = rc.build_ctx(args)
    except (OSError, ValueError, KeyError) as exc:
        return imgs, {f: f"lỗi dữ liệu: {exc}" for f in FRAMES}

    def draw(frame, make):
        try:
            imgs[frame] = make()
        except Exception as exc:  # noqa: BLE001 - một hình lỗi không làm mất cả trang
            errs[frame] = f"không vẽ được: {type(exc).__name__}: {exc}"

    def daily():
        d = daily_context(ctx, pair, os.path.join(pdir, "d1.csv"))
        if rc.short_history(d, "context"):
            raise ValueError("chưa đủ nến ngày cho EMA 89")
        return rc.draw_context(d, img_dir)

    draw("1d", daily)
    for frame, role, fn in (("4h", "context", rc.draw_context), ("1h", "primary", rc.draw_primary), ("15m", "entry", rc.draw_entry)):
        if role not in ctx.frames or rc.short_history(ctx, role):
            errs[frame] = "không đủ nến cho khung này"
        else:
            draw(frame, lambda f=fn: f(ctx, img_dir))
    return imgs, errs


def data_uri(path: str) -> str:
    """Ảnh nhúng thẳng vào trang; giảm còn 256 màu cho nhẹ (hình ít màu nên nhìn như cũ)."""
    with contextlib.suppress(ImportError, OSError):
        from PIL import Image
        with Image.open(path) as im:
            im.convert("RGB").convert("P", palette=Image.ADAPTIVE, colors=256).save(path, optimize=True)
    with open(path, "rb") as fh:
        return "data:image/png;base64," + base64.b64encode(fh.read()).decode("ascii")


PAGE = """<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Biểu đồ FOREX {generated}</title>
<style>
body{{margin:0;padding:0 12px 24px;background:#f4f5f7;color:#1a1f2b;font-family:"Segoe UI",Arial,sans-serif}}
h1{{font-size:20px;margin:14px 0 4px}}
.note{{font-size:13px;color:#555;margin:0 0 12px}}
.cols,.row{{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}}
.cols{{position:sticky;top:0;background:#f4f5f7;padding:6px 0;font-weight:700;text-align:center;z-index:1}}
section{{margin-top:14px}}
h2{{font-size:15px;margin:0 0 4px}}
h2 small{{font-weight:400;color:#555;margin-left:8px}}
figure{{margin:0;background:#fff;border:1px solid #d8dbe2;border-radius:6px;overflow:hidden;min-height:60px}}
figure img{{display:block;width:100%;cursor:zoom-in}}
figure p{{font-size:12px;color:#a33;padding:8px;margin:0}}
#box{{position:fixed;inset:0;background:rgba(10,12,16,.95);display:none;z-index:9}}
#box.on{{display:block}}
#box img{{position:absolute;inset:36px 0 0;margin:auto;max-width:100%;max-height:calc(100% - 36px);cursor:zoom-out}}
#cap{{position:absolute;top:8px;left:12px;color:#fff;font-size:14px}}
</style>
</head>
<body>
<h1>Biểu đồ FOREX: 1d · 4h · 1h · 15m</h1>
<p class="note">{note}</p>
<div class="cols">{cols}</div>
{rows}
<div id="box" role="dialog" aria-modal="true"><span id="cap"></span><img alt=""></div>
<script>
const rows=[...document.querySelectorAll("section")].map(s=>[...s.querySelectorAll("figure img")]).filter(r=>r.length);
const box=document.getElementById("box"),big=box.querySelector("img"),cap=document.getElementById("cap");
let r=0,k=0;
function show(i,j){{r=(i+rows.length)%rows.length;k=(j+rows[r].length)%rows[r].length;const im=rows[r][k];
big.src=im.src;cap.textContent=im.alt+"   (← → đổi khung · ↑ ↓ đổi cặp · Esc đóng)";box.classList.add("on");document.body.style.overflow="hidden";}}
function hide(){{box.classList.remove("on");document.body.style.overflow="";}}
rows.forEach((row,i)=>row.forEach((im,j)=>im.addEventListener("click",()=>show(i,j))));
box.addEventListener("click",hide);
document.addEventListener("keydown",e=>{{if(!box.classList.contains("on"))return;
const step={{ArrowLeft:[0,-1],ArrowRight:[0,1],ArrowUp:[-1,0],ArrowDown:[1,0]}}[e.key];
if(e.key==="Escape")hide();else if(step){{e.preventDefault();show(r+step[0],k+step[1]);}}}});
</script>
</body>
</html>
"""


def build_html(rows, generated: str, data_until: str) -> str:
    """rows: [{name, info, images: {khung: src}, errors: {khung: lý do}}]"""
    esc = html.escape
    out = []
    for row in rows:
        cells = []
        for f in FRAMES:
            src = row["images"].get(f)
            cells.append(f'<figure><img src="{src}" alt="{esc(row["name"])} · {f}" loading="lazy"></figure>' if src else
                         f'<figure><p>{f}: {esc(row["errors"].get(f, "không có hình"))}</p></figure>')
        out.append(f'<section><h2>{esc(row["name"])}<small>{esc(row["info"])}</small></h2><div class="row">{"".join(cells)}</div></section>')
    note = (f"Dựng lúc {esc(generated)} · nến 15m đã đóng đến {esc(data_until)} (UTC+7) · dữ liệu Yahoo Finance, lệch vài pip so với sàn. "
            "Khung 1d chỉ để tham khảo, kết luận đọc từ 4h + 1h, vào lệnh ở 15m. Kịch bản có điều kiện, không phải lời khuyên đầu tư; "
            "backtest của bộ quy tắc chưa thấy lợi thế.")
    return PAGE.format(generated=esc(generated), note=note, cols="".join(f"<div>{f}</div>" for f in FRAMES), rows="\n".join(out))


def selftest() -> int:
    page = build_html([{"name": "NZD/USD", "info": "<x>", "images": {"15m": "D", "1d": "A", "4h": "B"}, "errors": {"1h": "lỗi & thử"}}],
                      "2026-01-01 00:00", "?")
    body = page[page.index("<section>"):page.index('<div id="box"')]
    checks = {
        "bốn ô theo thứ tự 1d, 4h, 1h, 15m": body.index('src="A"') < body.index('src="B"') < body.index("1h: lỗi") < body.index('src="D"'),
        "chữ được thoát ký tự": "&lt;x&gt;" in body and "lỗi &amp; thử" in body,
        "có hộp xem toàn màn hình": 'id="box"' in page and "Escape" in page,
    }
    for name, ok in checks.items():
        print(("OK   " if ok else "FAIL ") + name)
    return 0 if all(checks.values()) else 1


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(AttributeError, ValueError):
            stream.reconfigure(encoding="utf-8", errors="replace")
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv == ["selftest"]:
        return selftest()
    ap = argparse.ArgumentParser(description="Trang HTML dạng lưới: mỗi cặp FOREX một dòng, biểu đồ 1d, 4h, 1h, 15m.")
    ap.add_argument("--pairs", help="chỉ vài cặp, ví dụ EUR/USD,NZDUSD (mặc định: đủ 24 cặp của bộ skill)")
    ap.add_argument("--out-dir", help="thư mục ghi kết quả (mặc định bieu-do-fx/<ngày-giờ>)")
    ap.add_argument("--no-fetch", action="store_true", help="dùng nến đã tải trong OUT_DIR/du-lieu")
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args(argv)
    if not rc.HAVE_MPL:
        other = rc.drawing_python()
        if other and os.path.abspath(other) != os.path.abspath(sys.executable):
            return subprocess.run([other, "-B", "-I", os.path.abspath(__file__), *argv]).returncode
        print("Không có matplotlib: python -m pip install matplotlib (nên dùng môi trường ảo).", file=sys.stderr)
        return 3
    try:
        pairs = s.parse_pairs(a.pairs) if a.pairs else list(s.FX_PAIRS)
    except ValueError as exc:
        print("Lỗi:", exc, file=sys.stderr)
        return 2
    if s.GOLD in pairs:
        print("Trang này chỉ vẽ cặp tiền; vàng XAUUSD dùng analyze_gold.py.", file=sys.stderr)
        return 2
    now = datetime.now()
    out_dir = a.out_dir or os.path.join("bieu-do-fx", now.strftime("%Y%m%d-%H%M"))
    data_dir, img_dir = os.path.join(out_dir, "du-lieu"), os.path.join(out_dir, "anh")
    os.makedirs(img_dir, exist_ok=True)

    failed = {}
    if not a.no_fetch:
        print(f"Tải nến {len(pairs)} cặp từ Yahoo Finance...", flush=True)
        with ThreadPoolExecutor(max_workers=max(1, a.workers)) as pool:
            for pair, (ok, msg) in zip(pairs, pool.map(lambda p: fetch(p, data_dir), pairs)):
                if not ok:
                    failed[pair] = msg
                    print(f"  {pair}: LỖI tải: {msg}")
    good = [p for p in pairs if p not in failed]
    scanned = {}
    if good:
        rows, meta, _ = s.run_scan(good, data_dir, fetch=False, log=lambda *_: None)
        scanned = {r["pair"]: r for r in rows}
    else:
        meta = {"data_until": "?"}

    rc.setup_mpl()
    page_rows, n_ok = [], 0
    for i, pair in enumerate(pairs, 1):
        row = scanned.get(pair)
        if row is None or "files" not in row:
            why = failed.get(pair) or (row or {}).get("reason") or "không phân tích được"
            imgs, errs, info = {}, {f: why for f in FRAMES}, "lỗi dữ liệu"
        else:
            paths, errs = draw_pair(row, img_dir)
            imgs = {f: data_uri(p) for f, p in paths.items()}
            info = f"{s.STAGE_VI[row['stage']]} · {row['headline'].replace('KẾT LUẬN: ', '')}"
        n_ok += len(imgs)
        page_rows.append({"name": s.display(pair), "info": info, "images": imgs, "errors": errs})
        print(f"  [{i}/{len(pairs)}] {s.display(pair)}: {len(imgs)}/4 hình" + "".join(f" · {f}: {e}" for f, e in errs.items()), flush=True)

    path = os.path.join(out_dir, "bieu-do.html")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(build_html(page_rows, now.strftime("%Y-%m-%d %H:%M"), meta["data_until"]))
    print(f"Xong: {n_ok}/{4 * len(pairs)} hình · {os.path.getsize(path) / 1e6:.1f} MB\n{os.path.abspath(path)}")
    return 0 if n_ok else 1


if __name__ == "__main__":
    sys.exit(main())
