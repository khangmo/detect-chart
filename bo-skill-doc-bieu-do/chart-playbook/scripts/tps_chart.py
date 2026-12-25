#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tps_chart.py - vẽ hình mẫu TPS (cần matplotlib, Pillow đi kèm) và trang xem lại có lọc, bấm vào hình thì phóng to (bộ skill chart-*, v1.13.0).

Chỉ vẽ con số tps.py đã tính, không thêm quy tắc. scan_tps.py gọi script này qua tệp việc (job) vì Python đang chạy có thể thiếu matplotlib:

    python tps_chart.py JOB.json      # {"data_dir": ..., "tz": 7, "spread_pips": 2, "items": [{"pair", "signal", "path"}]}
"""
from __future__ import annotations

import html
import io
import json
import os
import sys
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import tps  # noqa: E402

VERSION = "1.13.0"
UP, DOWN, C34, C89 = "#1a9e6e", "#d9534f", "#f28c28", "#1f4fd1"
OUTCOME = {"win": "chạm", "loss": "dính dừng lỗ", "open": "chưa ngã ngũ"}


def have_matplotlib():
    try:
        import matplotlib  # noqa: F401
        from PIL import Image  # noqa: F401
    except ImportError:
        return False
    return True


def draw(pair, x, F, path, tz=7.0, spread_pips=2.0):
    """Một hình 1920x960 cho một ca x (từ tps.py), F là mảng giá thật của khung đó (tps.prepare)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from PIL import Image

    sell = x["side"] == "SHORT"
    pending = x.get("pending", False)
    f = lambda v: tps.price_text(pair, v)
    local = lambda k: F["t"][k] + timedelta(hours=tz)
    i = x["i"]
    a_i, p1_i, p2_i, p3_i = x["a"][0], x["p1"][0], x["p2"][0], x["p3"][0]
    s0 = max(0, a_i - 25)
    s1 = min(len(F["c"]), i + (50 if not pending else 6))
    idx = list(range(s0, s1))
    n = len(idx)
    X = list(range(n))
    fig, ax = plt.subplots(figsize=(12, 6), dpi=160)
    cols = [UP if F["c"][k] >= F["o"][k] else DOWN for k in idx]
    ax.vlines(X, [F["l"][k] for k in idx], [F["h"][k] for k in idx], colors=cols, linewidth=0.9)
    width = max(1.2, min(6.0, 600.0 / n))
    ax.vlines(X, [min(F["o"][k], F["c"][k]) for k in idx], [max(F["o"][k], F["c"][k]) + 1e-9 for k in idx], colors=cols, linewidth=width)
    ax.plot(X, [F["e34"][k] for k in idx], color=C34, linewidth=1.3, label="EMA34")
    ax.plot(X, [F["e89"][k] for k in idx], color=C89, linewidth=1.5, label="EMA89")
    xi = i - s0
    if not pending and s1 > i + 1:                                          # chỉ khi đã có nến sau tín hiệu
        ax.axvspan(xi + 0.5, n - 0.5, color="#000000", alpha=0.035)
        if s1 - i - 1 >= 6:                                                # ít nến quá thì chữ đè lên nhãn mức giá
            ax.text(xi + 1, 0.015, "sau tín hiệu", transform=ax.get_xaxis_transform(), fontsize=8, color="#777777")
    ln = x.get("line")
    if ln:
        (b_i, b_price), (q_i, q_price), brk = ln["b"][:2], ln["q"][:2], ln["break"]
        x_end = xi + 0.6
        ax.plot([b_i - s0, x_end], [b_price, b_price + ln["slope"] * (x_end + s0 - b_i)], color="#111111", linewidth=1.4)
        ax.scatter([b_i - s0, q_i - s0], [b_price, q_price], s=22, color="#111111", zorder=5)
        if brk != i:
            ax.scatter([brk - s0], [F["c"][brk]], s=120, facecolors="none", edgecolors="#111111", linewidths=1.3, zorder=5)
            ax.annotate("phá trend", (brk - s0, F["c"][brk]), textcoords="offset points", xytext=(-44, 30), ha="center", fontsize=8,
                        color="#111111", zorder=6, bbox=dict(boxstyle="square,pad=0.15", fc="white", ec="#111111", lw=0.6),
                        arrowprops=dict(arrowstyle="-", color="#111111", lw=0.7))
    ax.hlines(x["p2"][1], p2_i - s0, xi + (1 if not pending else 6), colors="#7b2cbf", linestyles="--", linewidth=1.2)
    ax.text(p2_i - s0 - 0.8, x["p2"][1], "mức Dow ", fontsize=8, color="#7b2cbf", ha="right", va="center")
    for label, pt, is_high in (("neo", x["a"], not sell), ("1", x["p1"], sell), ("2", x["p2"], not sell), ("3", x["p3"], sell)):
        ax.annotate(label, (pt[0] - s0, pt[1]), textcoords="offset points", xytext=(0, 9 if is_high else -15), ha="center", fontsize=10,
                    fontweight="bold", color="#111111", bbox=dict(boxstyle="round,pad=0.15", fc="#fff3b0", ec="#b59f00", lw=0.7))
    entry, stop, wide, target, r2 = x["entry"], x["stop"], x["stop_wide"], x["target"], x["r2"]
    right = n - 0.5
    ax.hlines(stop, p3_i - s0, right, colors="#c0392b", linewidth=1.4)
    ax.hlines(wide, p1_i - s0, right, colors="#c0392b", linewidth=0.9, linestyles=":")
    ax.hlines(target, xi, right, colors="#1e8449", linewidth=1.0, linestyles="-.")
    ax.hlines(r2, xi, right, colors="#1e8449", linewidth=1.4)
    lows = [F["l"][k] for k in idx] + [stop, wide, target, r2]
    highs = [F["h"][k] for k in idx] + [stop, wide, target, r2]
    anchor_word = "đáy neo" if sell else "đỉnh neo"
    labels = [(stop, f"SL sát {f(stop)}", "#c0392b"), (wide, f"SL rộng {f(wide)}", "#c0392b"), (r2, f"2R {f(r2)}", "#1e8449"),
              (target, f"neo {f(target)}", "#1e8449"),
              (entry, f"chờ phá {f(entry)}" if pending else f"VÀO {f(entry)}", "#7b2cbf" if pending else "#000000")]
    gap = (max(highs) - min(lows)) * 0.033
    placed = []
    for price, text, color in sorted(labels, key=lambda v: v[0]):              # nhãn mép phải không đè lên nhau
        y = price if not placed or price - placed[-1][0] >= gap else placed[-1][0] + gap
        placed.append((y, text, color))
    for y, text, color in placed:
        ax.text(n + 0.3, y, text, fontsize=8.5, color=color, va="center", fontweight="bold" if text.startswith(("VÀO", "chờ")) else "normal")
    if not pending:
        ax.scatter([xi], [entry], marker="v" if sell else "^", s=130, color="#111111", zorder=5)
        ax.hlines(entry, xi, right, colors="#000000", linewidth=0.8, linestyles=":")
    where = "dưới" if sell else "trên"
    rows = [("…" if pending else "✔", "Phá Dow: ĐANG CHỜ (bắt buộc)" if pending else "Phá Dow 1-2-3 (bắt buộc)"),
            ("…" if pending else "✔", f"Giá {where} EMA34/89 ở 15m, 1h, 4h (bắt buộc)"),
            ("✔", f"EMA34 {where} EMA89 ở khung {x['tf']} (bắt buộc)")]
    rows += [("✔" if x["cond"][k] else "✘", name) for k, name in tps.CONDITIONS]
    y0 = 0.975 if not sell else 0.04 + 0.047 * len(rows)
    for j, (mark, name) in enumerate(rows):
        ax.text(0.008, y0 - j * 0.047, f"{mark}  {name}", transform=ax.transAxes, fontsize=9, va="top",
                color="#b03a2e" if mark == "✘" else ("#7b2cbf" if mark == "…" else "#14532d"),
                bbox=dict(boxstyle="square,pad=0.15", fc="white", ec="none", alpha=0.85))
    title = (f"{pair} · {x['tf']} · {tps.side_text(x['side'])} · {'CHỜ PHÁ DOW · ' if pending else ''}nến {local(i):%d/%m %H:%M} (UTC{tz:+g}) · "
             f"đạt {x['have']}/3 điều kiện phụ")
    ax.set_title(title, fontsize=12, fontweight="bold", loc="left")
    pip = tps.c.pip_size(pair)
    risk = abs(entry - stop)
    ahead = (target - entry) * (-1 if sell else 1)
    spread = spread_pips * pip
    foot = f"Rủi ro (SL sát) {risk / pip:.0f} pip · tới {anchor_word} được {(ahead - spread) / (risk + spread):.2f}R (đã trừ spread {spread_pips:g} pip)"
    if not pending and x.get("res_r2"):
        foot += f" · sau đó: 1R {OUTCOME[x['res_r1']]} · 2R {OUTCOME[x['res_r2']]} · neo {OUTCOME[x['res_anchor']]}"
    ax.text(0.0, -0.085, foot, transform=ax.transAxes, fontsize=9, color="#333333")
    ticks = list(range(0, n, max(1, n // 9)))
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{local(idx[k]):%d/%m %H:%M}" for k in ticks], fontsize=8)
    ax.set_xlim(-1, n + max(9, n * 0.11))
    pad = (max(highs) - min(lows)) * 0.05
    ax.set_ylim(min(lows) - pad * (7 if sell else 1), max(highs) + pad * (7 if not sell else 2))
    ax.grid(alpha=0.18)
    ax.legend(loc="upper right", fontsize=8, ncol=2)
    fig.subplots_adjust(left=0.065, right=0.99, top=0.93, bottom=0.11)
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    buf.seek(0)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    Image.open(buf).convert("RGB").quantize(colors=128).save(path)          # 128 màu: tệp nhỏ mà biểu đồ vẫn nét


def run_job(job, log=print):
    """Vẽ mọi mục trong job; nến đọc từ data_dir/<CẶP>/. Trả về các đường dẫn đã vẽ."""
    frames, done = {}, []
    for k, item in enumerate(job["items"], 1):
        pair, x = item["pair"], item["signal"]
        key = (pair, x["tf"])
        if key not in frames:
            name = "m15.csv" if x["tf"] == "15m" else "h1.csv"
            frames[key] = tps.prepare(tps.c.closed_only(tps.c.load_ohlcv(os.path.join(job["data_dir"], pair, name))), x["tf"])
        draw(pair, x, frames[key], item["path"], job.get("tz", 7.0), job.get("spread_pips", 2.0))
        done.append(item["path"])
        if k % 200 == 0:
            log(f"  đã vẽ {k} hình")
    return done


# ---------------------------------------------------------------- trang xem lại

def _avg(v):
    v = [y for y in v if y is not None]
    return sum(v) / len(v) if v else None


def _win(xs, key):
    done = [x for x in xs if x.get(key) in ("win", "loss")]
    return 100 * sum(x[key] == "win" for x in done) / len(done) if done else None


def stats_rows(signals):
    """Bảng thống kê theo khung và số điều kiện phụ: (nhãn, số ca, thắng 1R, TB 1R, ngẫu nhiên 1R, thắng 2R, TB 2R, ngẫu nhiên 2R)."""
    out = []
    for tf in tps.TFS:
        for have in (3, 2, 1):
            xs = [x for x in signals if x["tf"] == tf and x["have"] == have]
            out.append((f"{tf} · {have}/3", len(xs), _win(xs, "res_r1"), _avg(x.get("R_r1") for x in xs), _avg(x.get("rnd_r1") for x in xs),
                        _win(xs, "res_r2"), _avg(x.get("R_r2") for x in xs), _avg(x.get("rnd_r2") for x in xs)))
    return out


STATS_HEAD = ("Khung · điều kiện phụ", "Số ca", "Chạm 1R trước SL", "Lãi/lỗ TB (1R)", "Vào ngẫu nhiên (1R)", "Chạm 2R trước SL", "Lãi/lỗ TB (2R)",
              "Vào ngẫu nhiên (2R)")


def stats_cells(row):
    pct = lambda v: "–" if v is None else f"{v:.0f}%"
    rr = lambda v: "–" if v is None else f"{v:+.2f}R"
    name, n, w1, a1, r1, w2, a2, r2 = row
    return [name, str(n), pct(w1), rr(a1), rr(r1), pct(w2), rr(a2), rr(r2)]


LIGHTBOX = """<style>
main img{cursor:zoom-in}
#lb{position:fixed;inset:0;background:#111;display:none;flex-direction:column;z-index:10}
#lb.on{display:flex}
#lbi{flex:1;min-height:0;width:100%;height:100%;aspect-ratio:auto;object-fit:contain;cursor:zoom-out}
#lbbar{display:flex;gap:10px;align-items:center;justify-content:center;padding:6px 10px;color:#eee;font-size:14px}
#lbbar button{border:1px solid #555;border-radius:5px;background:#222;color:#fff;cursor:pointer;padding:4px 14px;font-size:14px}
#lbbar button:hover{background:#444}
</style>
<div id="lb" role="dialog" aria-modal="true"><img id="lbi" alt="">
<div id="lbbar"><button id="lbp" title="Phím ←">‹ Trước</button><span id="lbc"></span><button id="lbn" title="Phím →">Sau ›</button>
<button id="lbx" title="Phím Esc">✕ Đóng</button></div></div>
<script>
const lb=document.getElementById('lb'),lbi=document.getElementById('lbi'),lbc=document.getElementById('lbc');
let cur=null;
const shown=()=>Array.from(document.querySelectorAll('figure')).filter(f=>f.style.display!=='none');
function show(f){cur=f;const all=shown();lbi.src=f.querySelector('img').getAttribute('src');
lbc.textContent=f.querySelector('figcaption').textContent+'  ('+(all.indexOf(f)+1)+'/'+all.length+')';
lb.classList.add('on');document.body.style.overflow='hidden';}
function hide(){lb.classList.remove('on');document.body.style.overflow='';if(cur)cur.scrollIntoView({block:'center'});}
function step(d){const all=shown();if(all.length)show(all[(all.indexOf(cur)+d+all.length)%all.length]);}
document.querySelector('main').addEventListener('click',e=>{const a=e.target.closest('figure a');
if(!a||e.ctrlKey||e.metaKey||e.shiftKey)return;e.preventDefault();show(a.closest('figure'));});
lbi.addEventListener('click',hide);
document.getElementById('lbx').addEventListener('click',hide);
document.getElementById('lbp').addEventListener('click',()=>step(-1));
document.getElementById('lbn').addEventListener('click',()=>step(1));
document.addEventListener('keydown',e=>{if(!lb.classList.contains('on'))return;
if(e.key==='Escape')hide();else if(e.key==='ArrowLeft'){e.preventDefault();step(-1);}else if(e.key==='ArrowRight'){e.preventDefault();step(1);}});
</script>"""

PAGE_STYLE = """<style>
body{font-family:Segoe UI,Arial,sans-serif;margin:16px;background:#fafafa;color:#222}
table{border-collapse:collapse;margin:8px 0 14px;font-size:14px} td,th{border:1px solid #ccc;padding:4px 8px;text-align:right} td:first-child{text-align:left}
.f{position:sticky;top:0;background:#fafafa;padding:8px 0;border-bottom:1px solid #ddd} .f label{margin-right:12px}
main{display:grid;grid-template-columns:repeat(auto-fill,minmax(520px,1fr));gap:14px;margin-top:12px}
figure{margin:0;background:#fff;border:1px solid #ddd;border-radius:6px;padding:6px} img{width:100%;height:auto;aspect-ratio:2/1}
figcaption{font-size:13px;padding:4px 2px}
</style>"""

FILTER_SCRIPT = """<script>
const ids=['p','tf','s','m','r'];
function apply(){let n=0;const v=Object.fromEntries(ids.map(i=>[i,document.getElementById(i).value]));
document.querySelectorAll('figure').forEach(f=>{const ok=ids.every(i=>!v[i]||f.dataset[i]===v[i]);f.style.display=ok?'':'none';if(ok)n++;});
document.getElementById('count').textContent=n+' hình';}
ids.forEach(i=>document.getElementById(i).addEventListener('change',apply));apply();
</script>"""


def gallery(path, items, signals, meta, tz=7.0):
    """Trang index.html: bảng thống kê, bộ lọc và mọi hình (ca đang chờ trước, rồi mới nhất trước). items: [{pair, signal, path}]."""
    root = os.path.dirname(os.path.abspath(path))
    cards = []
    order = sorted(items, key=lambda it: (not it["signal"].get("pending"), it["signal"]["t_close"], it["pair"]))
    order = [it for it in order if it["signal"].get("pending")] + list(reversed([it for it in order if not it["signal"].get("pending")]))
    for it in order:
        pair, x = it["pair"], it["signal"]
        pend = x.get("pending", False)
        t = datetime.strptime(x["t"], "%Y-%m-%d %H:%M") + timedelta(hours=tz)
        cap = (f"{pair} · {x['tf']} · {tps.side_text(x['side'])} · {t:%d/%m %H:%M} · {x['have']}/3"
               + (" · CHỜ PHÁ DOW" if pend else (f" · 2R: {OUTCOME[x['res_r2']]}" if x.get("res_r2") else "")))
        src = html.escape(os.path.relpath(it["path"], root).replace(os.sep, "/"))
        cards.append(f"<figure data-p='{pair}' data-tf='{x['tf']}' data-s='{x['side']}' data-m='{x['have']}' data-r='{'cho' if pend else x.get('res_r2', '')}'>"
                     f"<a href='{src}' target='_blank'><img loading='lazy' src='{src}' alt=''></a><figcaption>{html.escape(cap)}</figcaption></figure>")
    table = ("<table><tr>" + "".join(f"<th>{h}</th>" for h in STATS_HEAD) + "</tr>"
             + "".join("<tr>" + "".join(f"<td>{v}</td>" for v in stats_cells(r)) + "</tr>" for r in stats_rows(signals)) + "</table>")
    select = lambda i, label, opts: (f"<label>{label} <select id='{i}'><option value=''>tất cả</option>"
                                     + "".join(f"<option value='{v}'>{t}</option>" for v, t in opts) + "</select></label>")
    pairs = sorted({it["pair"] for it in items})
    filters = "".join([select("p", "Cặp", [(p, p) for p in pairs]), select("tf", "Khung", [("15m", "15m"), ("1h", "1h")]),
                       select("s", "Phía", [("LONG", "MUA"), ("SHORT", "BÁN")]), select("m", "Đạt", [("3", "3/3"), ("2", "2/3"), ("1", "1/3")]),
                       select("r", "Sau đó (2R)", [("win", "chạm 2R"), ("loss", "dính SL"), ("open", "chưa ngã ngũ"), ("cho", "đang chờ phá Dow")])])
    page = f"""<!doctype html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>TPS: xem lại quá khứ</title>{PAGE_STYLE}</head><body>
<h2>Mẫu TPS trên {meta['pairs']} cặp, khung 15m và 1h</h2>
<p>Nến Yahoo Finance từ {meta['first']} đến {meta['last']} (không phải giá sàn của bạn, lệch vài pip). Bắt buộc tại lúc vào: giá trên (bán: dưới) EMA34
và EMA89 ở 15m, 1h, 4h; EMA34 trên (bán: dưới) EMA89 ở khung vào; phá Dow (đóng cửa vượt đỉnh 2 sau đáy 3 cao hơn đáy 1; bán là ngược lại). Điều kiện
phụ: phá trend (đường qua 2 đỉnh của nhịp hồi, bán là 2 đáy, không cắt thân nến nào cho tới nến phá), hồi về VGT, test lại. Không nhìn trước: mỗi ca
chỉ dùng nến đã đóng tới lúc vào.</p>
<p>SL sát = sau điểm 3 thêm 0,25 ATR; SL rộng = sau điểm 1. 1R, 2R = chốt ở 1 lần, 2 lần khoảng cách tới SL sát. Đã trừ spread {meta['spread_pips']:g} pip.
"Vào ngẫu nhiên" = vào ở những nến bất kỳ cũng thỏa điều kiện EMA, cùng dừng lỗ và chốt lời. Mẫu {meta['days']} ngày: số liệu chỉ để tham khảo.</p>
{table}
<div class="f">{filters}<span id="count"></span></div>
<main>{''.join(cards)}</main>
{FILTER_SCRIPT}{LIGHTBOX}</body></html>"""
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(page)


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("cách dùng: python tps_chart.py JOB.json", file=sys.stderr)
        return 2
    if not have_matplotlib():
        print("Không vẽ được hình: Python đang dùng không có matplotlib (python -m pip install matplotlib, nên dùng môi trường ảo).", file=sys.stderr)
        return 3
    with open(argv[0], encoding="utf-8") as fh:
        job = json.load(fh)
    for p in run_job(job, log=lambda *x: print(*x, file=sys.stderr)):
        print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
