"""Small Alpaca client. It can only reach the paper (simulated money) API."""
import pandas as pd
import requests

TRADING = "https://paper-api.alpaca.markets/v2"
DATA = "https://data.alpaca.markets/v2"


class Alpaca:
    def __init__(self, key, secret, session=None):
        self.http = session or requests.Session()
        self.http.headers.update({"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret})

    def _get(self, url, **params):
        r = self.http.get(url, params=params, timeout=30)
        r.raise_for_status()
        return r.json()

    def account(self):
        return self._get(f"{TRADING}/account")

    def positions(self):
        return {p["symbol"]: float(p["qty"]) for p in self._get(f"{TRADING}/positions")}

    def open_orders(self):
        return self._get(f"{TRADING}/orders", status="open", limit=500)

    def clock(self):
        return self._get(f"{TRADING}/clock")

    def calendar(self, start, end):
        """Trading days, as dates with their New York closing time."""
        return [(pd.Timestamp(d["date"]), pd.Timestamp(f"{d['date']} {d['close']}", tz="America/New_York"))
                for d in self._get(f"{TRADING}/calendar", start=start, end=end)]

    def daily_bars(self, symbols, start, end, adjustment, chunk=100):
        """{"open"|"close"|"volume": date-by-symbol table}.
        end must be at least 15 minutes old on the free data plan."""
        rows = []
        for i in range(0, len(symbols), chunk):
            params = {"symbols": ",".join(symbols[i:i + chunk]), "timeframe": "1Day", "start": start,
                      "end": end, "adjustment": adjustment, "feed": "sip", "limit": 10000}
            while True:
                page = self._get(f"{DATA}/stocks/bars", **params)
                for sym, bars in (page.get("bars") or {}).items():
                    rows += [(b["t"], sym, b["o"], b["c"], b["v"]) for b in bars]
                if not page.get("next_page_token"):
                    break
                params["page_token"] = page["next_page_token"]
        df = pd.DataFrame(rows, columns=["date", "symbol", "open", "close", "volume"])
        df["date"] = (pd.to_datetime(df["date"], utc=True).dt.tz_convert("America/New_York")
                      .dt.tz_localize(None).dt.normalize())
        return {c: df.pivot(index="date", columns="symbol", values=c).reindex(columns=symbols).astype(float)
                for c in ("open", "close", "volume")}

    def order_exists(self, client_id):
        r = self.http.get(f"{TRADING}/orders:by_client_order_id",
                          params={"client_order_id": client_id}, timeout=30)
        if r.status_code == 404:
            return False
        r.raise_for_status()
        return True

    def submit(self, symbol, qty, side, client_id):
        r = self.http.post(f"{TRADING}/orders", timeout=30, json={
            "symbol": symbol, "qty": str(qty), "side": side, "type": "market",
            "time_in_force": "day", "client_order_id": client_id})
        r.raise_for_status()
        return r.json()
