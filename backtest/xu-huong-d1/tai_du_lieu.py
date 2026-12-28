"""Tải nến D1 công khai (chỉ GET) vào du-lieu/: Yahoo cho forex và vàng, Binance cho crypto."""
import csv, datetime as dt, json, os, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "du-lieu")
FX = ("EURUSD GBPUSD USDJPY AUDUSD USDCAD USDCHF NZDUSD EURGBP EURJPY EURAUD EURCAD EURCHF EURNZD "
      "GBPJPY GBPAUD GBPCAD GBPCHF GBPNZD AUDJPY AUDCAD AUDCHF AUDNZD NZDJPY NZDCAD").split()
GOLD = ["XAUUSD"]
CRYPTO = "BTCUSDT ETHUSDT BNBUSDT LINKUSDT SOLUSDT XRPUSDT".split()
CUTOFF = "2026-12-25"          # chỉ giữ nến trước ngày này (đã đóng)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for i in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except Exception:
            if i == 3:
                raise
            time.sleep(3 * (i + 1))


def yahoo(ticker):
    j = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?period1=0&period2=1900000000&interval=1d")
    res = j["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    for i, t in enumerate(res["timestamp"]):
        # nến forex mở 00:00 giờ London (23:00 UTC mùa hè): cộng 2 giờ để ra đúng ngày
        d = dt.datetime.fromtimestamp(t + 7200, dt.timezone.utc).date().isoformat()
        yield d, q["open"][i], q["high"][i], q["low"][i], q["close"][i]


def binance(sym):
    start = 0
    while True:
        rows = get(f"https://api.binance.com/api/v3/klines?symbol={sym}&interval=1d&startTime={start}&limit=1000")
        for k in rows:
            d = dt.datetime.fromtimestamp(k[0] / 1000, dt.timezone.utc).date().isoformat()
            yield d, float(k[1]), float(k[2]), float(k[3]), float(k[4])
        if len(rows) < 1000:
            return
        start = rows[-1][0] + 1


def main():
    os.makedirs(OUT, exist_ok=True)
    jobs = [(s, lambda s=s: yahoo(s + "=X")) for s in FX]
    jobs += [("XAUUSD", lambda: yahoo("GC=F"))]
    jobs += [(s, lambda s=s: binance(s)) for s in CRYPTO]
    for sym, fn in jobs:
        rows = {}
        for d, *v in fn():
            if d < CUTOFF:
                rows[d] = v
        with open(os.path.join(OUT, sym + ".csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow("date open high low close".split())
            for d in sorted(rows):
                w.writerow([d, *["" if x is None else x for x in rows[d]]])
        print(sym, len(rows), min(rows), max(rows))


if __name__ == "__main__":
    main()
