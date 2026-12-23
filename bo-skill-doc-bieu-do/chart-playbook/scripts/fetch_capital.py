#!/usr/bin/env python3
"""fetch_capital.py - tải nến vàng (epic GOLD) từ API chính thức của Capital.com (CHỈ ĐỌC) cho chart_calc.py.

NGUỒN: giá của chính sàn Capital.com. Cột giá là BID (giá bán); cột spread là ask - bid lúc đóng nến. Nến 4h và 1d là nến GỐC của
Capital.com (đúng như biểu đồ trên sàn), không gộp lại. Cần tài khoản Capital.com (demo được), bật 2FA và tự tạo API key: xem
chart-playbook/references/capital-com.md.

THÔNG TIN ĐĂNG NHẬP (không bao giờ in ra): tệp ~/.capital.env (đổi chỗ bằng biến CAPITAL_ENV_FILE) gồm các dòng
    CAPITAL_API_KEY=...          khóa tạo ở Settings > API integrations
    CAPITAL_IDENTIFIER=...       email đăng nhập Capital.com
    CAPITAL_API_PASSWORD=...     mật khẩu riêng đặt cho API key (KHÔNG phải mật khẩu tài khoản)
    CAPITAL_ENV=demo             demo (mặc định) hoặc live
    CAPITAL_EPIC=GOLD            tùy chọn
Biến môi trường cùng tên thắng tệp.

CẢNH BÁO: Capital.com chỉ có một loại API key, có quyền ĐẶT LỆNH (không có khóa chỉ đọc). Script chỉ đăng nhập, đọc giá, tìm mã và đăng
xuất (mọi lệnh gọi khác bị chặn ngay trong mã), nhưng ai lấy được tệp thì đặt được lệnh: đừng chia sẻ, đừng commit.

    python fetch_capital.py check                              # đăng nhập thử rồi đăng xuất (không in khóa)
    python fetch_capital.py search gold                        # tìm epic
    python fetch_capital.py --out-dir du_lieu --frames h1,h4,d1
    python fetch_capital.py selftest                           # không cần mạng

Thường không cần gọi trực tiếp: fetch_gold.py (và analyze_gold.py, scan_fx.py) tự dùng Capital.com khi đã có thông tin đăng nhập.
Mã thoát: 0 xong · 1 lỗi đăng nhập hoặc tải, selftest lỗi · 2 đối số sai.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:                      # chạy bằng python -I thì thư mục của script không tự vào sys.path
    sys.path.insert(0, HERE)
import fetch_fx as fx  # noqa: E402

UA = "Mozilla/5.0 (compatible; chart-reader/1.12)"
BASES = {"demo": "https://demo-api-capital.backend-capital.com", "live": "https://api-capital.backend-capital.com"}
KEYS = ("CAPITAL_API_KEY", "CAPITAL_IDENTIFIER", "CAPITAL_API_PASSWORD")
DEFAULT_EPIC = "GOLD"
SOURCE_PREFIX = "capital-com-"                # cột source: capital-com-<EPIC>-bid
MAX = 1000                                    # số nến tối đa một yêu cầu
# khung -> (resolution của API, giây mỗi nến, số ngày mỗi lần hỏi để dưới 1000 nến, số nến muốn có)
RESOLUTION = {"m15": ("MINUTE_15", 900, 10, 600), "h1": ("HOUR", 3600, 40, 600), "h4": ("HOUR_4", 14400, 160, 3000),
              "d1": ("DAY", 86400, 990, 1000)}
MIN_BARS = 100                                # ít hơn thì EMA 89 và cấu trúc không đọc được
MAX_WINDOWS = 40
# chỉ những lệnh gọi này được phép (khóa có quyền đặt lệnh nên chặn ở đây, không chỉ dựa vào việc không viết lời gọi đó)
ALLOWED = (("POST", "/api/v1/session"), ("DELETE", "/api/v1/session"), ("GET", "/api/v1/prices/"), ("GET", "/api/v1/markets"),
           ("GET", "/api/v1/markets/"))


class CapitalError(RuntimeError):
    """Lỗi đăng nhập hoặc tải. Thông báo không bao giờ chứa khóa, email, mật khẩu hay token."""


class PriceError(CapitalError):
    def __init__(self, status: int, code: str):
        super().__init__(f"Capital.com trả HTTP {status} {code}".strip())
        self.status, self.code = status, code


# ---------------------------------------------------------------- thông tin đăng nhập

def env_file(env) -> str:
    return env.get("CAPITAL_ENV_FILE") or os.path.join(os.path.expanduser("~"), ".capital.env")


def read_env_file(path: str) -> dict:
    """Đọc dòng TÊN=giá trị. Chấp nhận BOM của Notepad và UTF-16 của PowerShell 5.1 (lệnh > mặc định)."""
    with open(path, "rb") as fh:
        raw = fh.read()
    text = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8-sig", errors="replace")
    out = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
            v = v[1:-1]
        out[k.strip().upper()] = v
    return out


def configured(env=None) -> bool:
    """Đã có tệp hoặc biến đăng nhập chưa (chưa kiểm đúng sai): dùng để chọn nguồn tự động."""
    env = os.environ if env is None else env
    return os.path.isfile(env_file(env)) or any(env.get(k) for k in KEYS)


def load_credentials(env=None) -> dict:
    env = os.environ if env is None else env
    path = env_file(env)
    values = read_env_file(path) if os.path.isfile(path) else {}
    values.update({k: env[k] for k in KEYS + ("CAPITAL_ENV", "CAPITAL_EPIC") if env.get(k)})
    missing = [k for k in KEYS if not values.get(k)]
    if missing:
        raise CapitalError(f"thiếu {', '.join(missing)} (trong tệp {path} hoặc biến môi trường; xem references/capital-com.md)")
    mode = (values.get("CAPITAL_ENV") or "demo").strip().lower()
    if mode not in BASES:
        raise CapitalError("CAPITAL_ENV phải là demo hoặc live")
    return {"key": values["CAPITAL_API_KEY"], "identifier": values["CAPITAL_IDENTIFIER"], "password": values["CAPITAL_API_PASSWORD"],
            "env": mode, "epic": (values.get("CAPITAL_EPIC") or DEFAULT_EPIC).strip().upper()}


# ---------------------------------------------------------------- gọi API

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Không đi theo chuyển hướng: header khóa và token không được gửi tiếp sang địa chỉ khác."""

    def redirect_request(self, *args, **kwargs):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def http(method: str, url: str, headers: dict, body):
    """Một yêu cầu HTTPS. Trả về (mã trạng thái, {header chữ thường: giá trị}, bytes)."""
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with _OPENER.open(req, timeout=40) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read()
    except urllib.error.HTTPError as exc:
        return exc.code, {k.lower(): v for k, v in (exc.headers or {}).items()}, exc.read()
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise CapitalError(f"không kết nối được Capital.com ({type(exc).__name__}): kiểm tra mạng rồi chạy lại") from None


def error_code(js) -> str:
    return str(js.get("errorCode") or "")[:80] if isinstance(js, dict) else ""


class Client:
    def __init__(self, creds: dict, send=http, sleep=time.sleep):
        self.creds, self.send, self.sleep = creds, send, sleep
        self.base = BASES[creds["env"]]
        self.tokens: dict = {}

    def call(self, method: str, path: str, params=None, body=None, headers=None):
        if not any(method == m and (path == p or (p.endswith("/") and path.startswith(p))) for m, p in ALLOWED):
            raise CapitalError(f"lệnh gọi bị chặn: {method} {path} (script chỉ đọc giá)")
        url = self.base + path + ("?" + urllib.parse.urlencode(params) if params else "")
        head = {"User-Agent": UA, **(headers or {}), **self.tokens}
        for attempt in range(4):
            status, rhead, raw = self.send(method, url, head, body)
            if status == 429 and attempt < 3:
                self.sleep(1.5 * (attempt + 1))
                continue
            try:
                js = json.loads(raw.decode("utf-8")) if raw else {}
            except (ValueError, UnicodeDecodeError):
                js = {}
            return status, rhead, js
        return status, rhead, {}

    def login(self) -> None:
        body = json.dumps({"identifier": self.creds["identifier"], "password": self.creds["password"],
                           "encryptedPassword": False}).encode("utf-8")
        status, rhead, js = self.call("POST", "/api/v1/session", body=body,
                                      headers={"X-CAP-API-KEY": self.creds["key"], "Content-Type": "application/json"})
        if status != 200 or not rhead.get("cst") or not rhead.get("x-security-token"):
            raise CapitalError(f"đăng nhập Capital.com ({self.creds['env']}) không được: HTTP {status} {error_code(js)}. Kiểm tra API "
                               f"key còn hạn và đang bật, email, mật khẩu CỦA API KEY (không phải mật khẩu tài khoản), CAPITAL_ENV "
                               f"demo hay live")
        self.tokens = {"CST": rhead["cst"], "X-SECURITY-TOKEN": rhead["x-security-token"]}

    def logout(self) -> None:
        if self.tokens:
            try:
                self.call("DELETE", "/api/v1/session")
            except CapitalError:
                pass                              # phiên tự hết hạn sau 10 phút
            self.tokens = {}

    def prices(self, epic: str, resolution: str, start=None, end=None, limit: int = MAX) -> list:
        params = {"resolution": resolution, "max": limit}
        if start:
            params["from"] = start.strftime("%Y-%m-%dT%H:%M:%S")
        if end:
            params["to"] = end.strftime("%Y-%m-%dT%H:%M:%S")
        status, _head, js = self.call("GET", f"/api/v1/prices/{urllib.parse.quote(epic)}", params=params)
        if status == 200:
            return js.get("prices") or []
        code = error_code(js)
        if status == 404 and "prices" in code:     # khoảng không có nến (cuối tuần, trước khi có lịch sử)
            return []
        raise PriceError(status, code)

    def sizing(self, epic: str) -> str:
        """Đơn vị khối lượng của sàn cho mã (dealingRules): để người dùng đổi lot của bộ skill (1 lot = 100 oz) sang khối lượng sàn."""
        status, _head, js = self.call("GET", f"/api/v1/markets/{urllib.parse.quote(epic)}")
        if status != 200:
            raise CapitalError(f"không đọc được thông tin mã {epic}: HTTP {status} {error_code(js)}")
        rules, inst = js.get("dealingRules") or {}, js.get("instrument") or {}
        low = (rules.get("minDealSize") or {}).get("value")
        step = (rules.get("minSizeIncrement") or {}).get("value")
        return (f"{epic} trên sàn: lotSize {inst.get('lotSize', '?')}, khối lượng tối thiểu {low if low is not None else '?'}, bước "
                f"{step if step is not None else '?'} (đơn vị của sàn, kiểm xem 1 đơn vị là mấy ounce)")

    def search(self, term: str) -> list:
        status, _head, js = self.call("GET", "/api/v1/markets", params={"searchTerm": term})
        if status != 200:
            raise CapitalError(f"tìm mã không được: HTTP {status} {error_code(js)}")
        return js.get("markets") or []


# ---------------------------------------------------------------- nến

def parse_price(item: dict):
    """Một phần tử của /prices -> (giờ mở UTC, open, high, low, close theo BID, spread lúc đóng); thiếu giá thì None."""
    try:
        t = datetime.fromisoformat(str(item["snapshotTimeUTC"]).replace("Z", "")).replace(tzinfo=timezone.utc)
        o, h, l, c = (float(item[k]["bid"]) for k in ("openPrice", "highPrice", "lowPrice", "closePrice"))
    except (KeyError, TypeError, ValueError):
        return None
    ask = item["closePrice"].get("ask")
    spread = float(ask) - c if isinstance(ask, (int, float)) else None
    return t, o, h, l, c, spread


def fetch_series(client: Client, epic: str, frame: str, end: datetime) -> list:
    """Nến của một khung, lùi dần từng cửa sổ thời gian tới khi đủ số nến muốn có hoặc hết lịch sử. Đã sắp xếp, bỏ trùng."""
    resolution, _step, days, want = RESOLUTION[frame]
    rows: dict = {}
    empty, to = 0, end
    for _ in range(MAX_WINDOWS):
        if len(rows) >= want or empty >= 2:
            break
        frm = to - timedelta(days=days)
        try:
            items = client.prices(epic, resolution, frm, to)
        except PriceError as exc:
            if exc.status == 400 and "daterange" in exc.code and days > 1:
                days = max(1, days // 2)          # khoảng hỏi quá rộng: thu hẹp rồi hỏi lại
                continue
            if exc.status == 404 and "epic" in exc.code:
                raise CapitalError(f"không có mã '{epic}' trên Capital.com: tìm bằng `fetch_capital.py search gold` rồi đặt CAPITAL_EPIC") from None
            if rows and exc.status == 400:        # hỏi quá xa về quá khứ: dùng phần đã có
                break
            raise CapitalError(f"không tải được nến {frame} ({exc})") from None
        new = 0
        for item in items:
            row = parse_price(item)
            if row and row[0] not in rows:
                rows[row[0]] = row
                new += 1
        empty = 0 if new else empty + 1
        to = frm - timedelta(seconds=1)
        client.sleep(0.15)                        # giới hạn 10 yêu cầu mỗi giây
    return [rows[t] for t in sorted(rows)]


def write_csv(path: str, rows: list, step: int, now: datetime, source: str) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["time", "open", "high", "low", "close", "volume", "closed", "source", "spread"])
        for t, o, h, l, c, spread in rows:
            w.writerow([int(t.timestamp() * 1000), f"{o:.2f}", f"{h:.2f}", f"{l:.2f}", f"{c:.2f}", 0,
                        1 if t + timedelta(seconds=step) <= now else 0, source, "" if spread is None else f"{spread:.2f}"])


def download(out_dir: str, frames, until: datetime | None = None, limit: int = 600, client: Client | None = None,
             now: datetime | None = None, log=print) -> int:
    """Đăng nhập, tải các khung, ghi CSV, đăng xuất. Lỗi thì ném CapitalError; trả về 0."""
    client = client or Client(load_credentials())
    epic = client.creds["epic"]
    now = now or datetime.now(timezone.utc)
    cut = min(until, now) if until else None
    end = cut or now
    client.login()
    try:
        data = {f: fetch_series(client, epic, f, end) for f in frames}
    finally:
        client.logout()
    source = f"{SOURCE_PREFIX}{epic}-bid"
    os.makedirs(out_dir, exist_ok=True)
    log(f"XAUUSD = giá BID của sàn Capital.com (epic {epic}, tài khoản {client.creds['env']}), chỉ đọc.")
    unclosed, last = [], None
    for f in frames:
        step = RESOLUTION[f][1]
        rows = data[f]
        if cut:                                   # --until: bỏ nến chưa đóng tại mốc (nến đó mang giá sau mốc)
            rows = [r for r in rows if r[0] + timedelta(seconds=step) <= cut]
        if f in ("m15", "h1") and limit:
            rows = rows[-limit:]
        if len(rows) < MIN_BARS:
            raise CapitalError(f"quá ít nến {f} ({len(rows)}) từ Capital.com; cần ít nhất {MIN_BARS}")
        write_csv(os.path.join(out_dir, f"{f}.csv"), rows, step, now, source)
        done = [r for r in rows if r[0] + timedelta(seconds=step) <= now]
        log(f"{f}: {len(rows)} nến, {rows[0][0]:%Y-%m-%d %H:%M} đến {rows[-1][0]:%Y-%m-%d %H:%M} UTC")
        unclosed.append(f"{f} {len(rows) - len(done)}")
        if done and f in ("m15", "h1") and last is None:
            last = (done[-1], step)
    log("nến chưa đóng: " + ", ".join(unclosed) + f" (chart_calc.py sẽ bỏ nến chưa đóng); đã ghi vào {out_dir}")
    if last:
        bar, step = last
        log(f"giá đóng cửa của nến đã đóng cuối: {bar[4]:.2f} (đóng lúc {bar[0] + timedelta(seconds=step):%Y-%m-%d %H:%M} UTC)"
            + (f", spread lúc đó {bar[5]:.2f}" if bar[5] is not None else ""))
    return 0


# ---------------------------------------------------------------- tự kiểm tra (không cần mạng)

class _Fake:
    """Giả lập API: một chuỗi nến mỗi khung; kiểm khóa và mật khẩu; trả lỗi giống tài liệu Capital.com."""

    def __init__(self, start: datetime, end: datetime, reject_wide: int = 0):
        self.series, self.calls, self.reject_wide = {}, [], reject_wide
        for res, step, _days, _want in RESOLUTION.values():
            t, bars = start, []
            while t <= end:
                if t.weekday() < 5:
                    bars.append(t)
                t += timedelta(seconds=step)
            self.series[res] = bars

    def __call__(self, method, url, headers, body):
        u = urllib.parse.urlsplit(url)
        q = dict(urllib.parse.parse_qsl(u.query))
        self.calls.append((method, u.path, q, dict(headers)))
        if method == "POST" and u.path == "/api/v1/session":
            data = json.loads(body)
            if headers.get("X-CAP-API-KEY") != "KEY123" or data["password"] != "S3cret!" or data["identifier"] != "me@example.com":
                return 401, {}, b'{"errorCode":"error.invalid.details"}'
            return 200, {"cst": "CST1", "x-security-token": "TOK1"}, b"{}"
        if headers.get("CST") != "CST1":
            return 401, {}, b'{"errorCode":"error.invalid.session.token"}'
        if method == "DELETE":
            return 200, {}, b"{}"
        if u.path.startswith("/api/v1/markets/"):
            return 200, {}, json.dumps({"instrument": {"lotSize": 1}, "dealingRules": {"minDealSize": {"value": 0.01},
                                                                                       "minSizeIncrement": {"value": 0.01}}}).encode()
        if u.path == "/api/v1/markets":
            return 200, {}, json.dumps({"markets": [{"epic": "GOLD", "instrumentName": "Gold", "instrumentType": "COMMODITIES"}]}).encode()
        epic = u.path.rsplit("/", 1)[1]
        if epic != "GOLD":
            return 404, {}, b'{"errorCode":"error.not-found.epic"}'
        frm = datetime.fromisoformat(q["from"]).replace(tzinfo=timezone.utc) if "from" in q else None
        to = datetime.fromisoformat(q["to"]).replace(tzinfo=timezone.utc) if "to" in q else None
        if self.reject_wide and frm and to and (to - frm).days > self.reject_wide:
            return 400, {}, b'{"errorCode":"error.invalid.daterange"}'
        hit = [t for t in self.series[q["resolution"]] if (frm is None or t >= frm) and (to is None or t <= to)][-int(q["max"]):]
        if not hit:
            return 404, {}, b'{"errorCode":"error.prices.not-found"}'
        prices = [{"snapshotTime": t.strftime("%Y-%m-%dT%H:%M:%S"), "snapshotTimeUTC": t.strftime("%Y-%m-%dT%H:%M:%S"),
                   "openPrice": {"bid": 100.0, "ask": 100.4}, "highPrice": {"bid": 101.0, "ask": 101.4},
                   "lowPrice": {"bid": 99.0, "ask": 99.4}, "closePrice": {"bid": 100.5, "ask": 100.9}, "lastTradedVolume": 5} for t in hit]
        return 200, {}, json.dumps({"prices": prices}).encode()


def selftest() -> int:
    fails = 0
    redirect = _NoRedirect().redirect_request(None, None, 302, "Found", {}, "https://example.com/")

    def check(name: str, ok: bool, detail: str = "") -> None:
        nonlocal fails
        print(("OK   " if ok else "FAIL ") + name + (" | " + detail if detail else ""))
        if not ok:
            fails += 1

    creds = {"key": "KEY123", "identifier": "me@example.com", "password": "S3cret!", "env": "demo", "epic": "GOLD"}
    secrets = ("KEY123", "me@example.com", "S3cret!", "CST1", "TOK1")
    with tempfile.TemporaryDirectory() as tmp:
        missing = {"CAPITAL_ENV_FILE": os.path.join(tmp, "none.env")}
        check("chưa có tệp và biến đăng nhập: configured() False", not configured(missing))
        p = os.path.join(tmp, "cap.env")
        with open(p, "w", encoding="utf-8-sig") as fh:
            fh.write('# ghi chú\nCAPITAL_API_KEY = KEY123\nCAPITAL_IDENTIFIER=me@example.com\nCAPITAL_API_PASSWORD="S3cret!"\n')
        got = load_credentials({"CAPITAL_ENV_FILE": p})
        check("đọc tệp (BOM của Notepad, dấu nháy, khoảng trắng): đủ khóa, mặc định demo và epic GOLD",
              configured({"CAPITAL_ENV_FILE": p}) and got == creds, str({k: v for k, v in got.items() if k in ("env", "epic")}))
        with open(p, "w", encoding="utf-16") as fh:
            fh.write("CAPITAL_API_KEY=KEY123\r\nCAPITAL_IDENTIFIER=me@example.com\r\nCAPITAL_API_PASSWORD=S3cret!\r\nCAPITAL_ENV=LIVE\r\n")
        got = load_credentials({"CAPITAL_ENV_FILE": p, "CAPITAL_EPIC": "silver"})
        check("đọc tệp UTF-16 (PowerShell 5.1); biến môi trường thắng tệp", got["env"] == "live" and got["epic"] == "SILVER"
              and got["password"] == "S3cret!")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write("CAPITAL_API_KEY=KEY123\n")
        try:
            load_credentials({"CAPITAL_ENV_FILE": p})
            msg = ""
        except CapitalError as exc:
            msg = str(exc)
        check("tệp thiếu dòng: báo đúng tên còn thiếu, không in giá trị nào",
              "CAPITAL_IDENTIFIER, CAPITAL_API_PASSWORD" in msg and "KEY123" not in msg, msg)

        now = datetime(2026, 12, 23, 4, 0, tzinfo=timezone.utc)
        fake = _Fake(now - timedelta(days=400), now)
        cl = Client(dict(creds), send=fake, sleep=lambda *_: None)
        out = io.StringIO()
        rc = download(os.path.join(tmp, "d"), ("h1", "h4", "d1"), client=cl, now=now, log=lambda *a: print(*a, file=out))
        login = fake.calls[0]
        check("đăng nhập: X-CAP-API-KEY và thân identifier/password đúng, token gửi kèm mọi lệnh giá, đăng xuất ở cuối",
              rc == 0 and login[:2] == ("POST", "/api/v1/session") and login[3]["X-CAP-API-KEY"] == "KEY123"
              and all(c[3].get("X-SECURITY-TOKEN") == "TOK1" for c in fake.calls[1:]) and fake.calls[-1][:2] == ("DELETE", "/api/v1/session"))
        check("thông báo không chứa khóa, email, mật khẩu hay token", not any(s in out.getvalue() for s in secrets), out.getvalue()[:200])
        import chart_calc as c
        h1 = c.load_ohlcv(os.path.join(tmp, "d", "h1.csv"))
        with open(os.path.join(tmp, "d", "h1.csv"), encoding="utf-8") as fh:
            lines = fh.read().strip().split("\n")
        check("h1.csv: 600 nến cuối, giá bid, cột source và spread, nến đang chạy có closed = 0; load_ohlcv đọc được nguồn",
              len(h1["close"]) == 600 and h1["close"][-1] == 100.5 and h1["source"] == "capital-com-GOLD-bid"
              and lines[0] == "time,open,high,low,close,volume,closed,source,spread" and lines[-1].endswith(",0,capital-com-GOLD-bid,0.40"),
              lines[-1])
        check("nhãn nguồn trong báo cáo là Capital.com", "Capital.com" in c.data_source_label(h1["source"]), c.data_source_label(h1["source"]))
        h4 = c.load_ohlcv(os.path.join(tmp, "d", "h4.csv"))
        d1 = c.load_ohlcv(os.path.join(tmp, "d", "d1.csv"))
        check("h4 và d1 hỏi nhiều cửa sổ tới khi hết lịch sử, đủ và đúng thứ tự (400 ngày giả)",
              len(h4["close"]) > 1600 and len(d1["close"]) > 270 and all(a < b for a, b in zip(h4["time"], h4["time"][1:]))
              and all(a < b for a, b in zip(d1["time"], d1["time"][1:])), f"h4 {len(h4['close'])}, d1 {len(d1['close'])}")
        cut = datetime(2026, 12, 22, 10, 30, tzinfo=timezone.utc)
        download(os.path.join(tmp, "u"), ("h1",), until=cut, client=Client(dict(creds), send=fake, sleep=lambda *_: None), now=now,
                 log=lambda *_: None)
        hu = c.load_ohlcv(os.path.join(tmp, "u", "h1.csv"))
        check("--until: nến cuối đã đóng trước mốc", hu["time"][-1] == datetime(2026, 12, 22, 9, 0, tzinfo=timezone.utc),
              str(hu["time"][-1]))
        narrow = _Fake(now - timedelta(days=60), now, reject_wide=25)
        cl = Client(dict(creds), send=narrow, sleep=lambda *_: None)
        cl.login()
        rows = fetch_series(cl, "GOLD", "h1", now)
        check("máy chủ từ chối khoảng quá rộng: tự thu hẹp rồi tải được", len(rows) >= 600, str(len(rows)))
        try:
            cl.call("POST", "/api/v1/positions", body=b"{}")
            blocked = False
        except CapitalError:
            blocked = True
        check("lệnh đặt lệnh (POST /positions) bị chặn ngay trong mã, không gửi đi",
              blocked and not any(c_[1] == "/api/v1/positions" for c_ in narrow.calls))
        bad = Client(dict(creds, password="WrongPw9"), send=narrow, sleep=lambda *_: None)
        try:
            bad.login()
            msg = ""
        except CapitalError as exc:
            msg = str(exc)
        check("sai mật khẩu: báo HTTP 401 và mã lỗi, không in bí mật", "401" in msg and "error.invalid.details" in msg
              and not any(s in msg for s in secrets + ("WrongPw9",)), msg)
        try:
            fetch_series(cl, "XAU", "h1", now)
            msg = ""
        except CapitalError as exc:
            msg = str(exc)
        check("epic sai: chỉ cách tìm epic", "search gold" in msg, msg)
        check("chuyển hướng HTTP không được đi theo (khóa và token không sang máy khác)", redirect is None)
        check("đọc đơn vị khối lượng của sàn", "tối thiểu 0.01, bước 0.01" in cl.sizing("GOLD"), cl.sizing("GOLD"))
        busy = {"n": 0}

        def throttled(method, url, headers, body):
            busy["n"] += 1
            return (429, {}, b'{"errorCode":"error.too-many.requests"}') if busy["n"] < 3 else narrow(method, url, headers, body)

        t = Client(dict(creds), send=throttled, sleep=lambda *_: None)
        t.login()
        check("HTTP 429: chờ rồi thử lại", t.tokens.get("CST") == "CST1" and busy["n"] == 3)
    print("\nResult:", "ALL PASSED" if fails == 0 else f"{fails} FAILED")
    return 0 if fails == 0 else 1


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
    if argv[:1] in (["check"], ["search"]):
        try:
            client = Client(load_credentials())
            client.login()
            try:
                if argv[0] == "check":
                    n = len(client.prices(client.creds["epic"], "DAY", limit=1))
                    print(f"Đăng nhập Capital.com ({client.creds['env']}) được; đọc được {n} nến ngày của {client.creds['epic']}.")
                    print(client.sizing(client.creds["epic"]))
                else:
                    for m in client.search(argv[1] if len(argv) > 1 else "gold"):
                        print(f"{m.get('epic'):16s} {m.get('instrumentName')} ({m.get('instrumentType')})")
            finally:
                client.logout()
        except CapitalError as exc:
            print("Lỗi:", exc)
            return 1
        return 0
    ap = argparse.ArgumentParser(prog="fetch_capital.py", description="Tải nến vàng từ API Capital.com (chỉ đọc).")
    ap.add_argument("--out-dir", required=True, help="thư mục ghi CSV")
    ap.add_argument("--frames", default="h1,h4,d1", help="các khung cần ghi, chọn trong m15,h1,h4,d1 (mặc định h1,h4,d1)")
    ap.add_argument("--until", help="chỉ dùng nến đã đóng đến thời điểm này (ISO, không ghi múi giờ thì là UTC)")
    ap.add_argument("--limit", type=int, default=600, help="giữ bấy nhiêu nến cuối cho m15 và h1 (0 = giữ hết)")
    a = ap.parse_args(argv)
    try:
        frames = fx.parse_frames(a.frames)
        until = None
        if a.until:
            until = datetime.fromisoformat(a.until.replace("Z", "+00:00"))
            until = until if until.tzinfo else until.replace(tzinfo=timezone.utc)
    except ValueError as exc:
        print("Lỗi:", exc)
        return 2
    try:
        return download(a.out_dir, frames, until, a.limit)
    except CapitalError as exc:
        print("Lỗi:", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
