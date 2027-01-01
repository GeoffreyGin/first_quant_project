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

    def daily_closes(self, symbols, start, end, adjustment):
        """end must be at least 15 minutes old on the free data plan."""
        rows, token = [], None
        while True:
            params = {"symbols": ",".join(symbols), "timeframe": "1Day", "start": start,
                      "end": end, "adjustment": adjustment, "feed": "sip", "limit": 10000}
            if token:
                params["page_token"] = token
            page = self._get(f"{DATA}/stocks/bars", **params)
            for sym, bars in (page.get("bars") or {}).items():
                rows += [(pd.Timestamp(b["t"]).tz_convert("America/New_York").tz_localize(None).normalize(),
                          sym, float(b["c"])) for b in bars]
            token = page.get("next_page_token")
            if not token:
                break
        df = pd.DataFrame(rows, columns=["date", "symbol", "close"])
        return df.pivot(index="date", columns="symbol", values="close").reindex(columns=symbols)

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
