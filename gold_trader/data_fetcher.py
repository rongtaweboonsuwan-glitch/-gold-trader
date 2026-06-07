import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta

try:
    import MetaTrader5 as mt5
    MT5_AVAILABLE = True
except ImportError:
    MT5_AVAILABLE = False

from gold_trader.config import MT5_LOGIN, MT5_PASSWORD, MT5_SERVER, SYMBOL

TIMEFRAME_MAP = {
    "M1":  1,
    "M5":  5,
    "M15": 15,
    "M30": 30,
    "H1":  60,
    "H4":  240,
    "D1":  1440,
}

YFINANCE_INTERVAL_MAP = {
    "M1": "1m", "M5": "5m", "M15": "15m", "M30": "30m",
    "H1": "1h", "H4": "4h", "D1": "1d",
}

YFINANCE_PERIOD_MAP = {
    "M1": "7d", "M5": "60d", "M15": "60d", "M30": "60d",
    "H1": "730d", "H4": "730d", "D1": "5y",
}


def connect_mt5() -> bool:
    if not MT5_AVAILABLE:
        return False
    if not mt5.initialize():
        return False
    if MT5_LOGIN:
        return mt5.login(MT5_LOGIN, MT5_PASSWORD, MT5_SERVER)
    return True


def disconnect_mt5():
    if MT5_AVAILABLE:
        mt5.shutdown()


def fetch_mt5(symbol: str, timeframe: str, bars: int = 500) -> pd.DataFrame:
    tf_map = {
        "M1": mt5.TIMEFRAME_M1, "M5": mt5.TIMEFRAME_M5,
        "M15": mt5.TIMEFRAME_M15, "M30": mt5.TIMEFRAME_M30,
        "H1": mt5.TIMEFRAME_H1, "H4": mt5.TIMEFRAME_H4,
        "D1": mt5.TIMEFRAME_D1,
    }
    tf = tf_map.get(timeframe, mt5.TIMEFRAME_H1)
    rates = mt5.copy_rates_from_pos(symbol, tf, 0, bars)
    if rates is None or len(rates) == 0:
        return pd.DataFrame()
    df = pd.DataFrame(rates)
    df["time"] = pd.to_datetime(df["time"], unit="s")
    df = df.rename(columns={"time": "datetime", "tick_volume": "volume"})
    df = df.set_index("datetime")[["open", "high", "low", "close", "volume"]]
    return df


def fetch_yfinance(timeframe: str = "H1") -> pd.DataFrame:
    ticker = yf.Ticker("GC=F")
    interval = YFINANCE_INTERVAL_MAP.get(timeframe, "1h")
    period = YFINANCE_PERIOD_MAP.get(timeframe, "730d")
    df = ticker.history(period=period, interval=interval)
    if df.empty:
        return pd.DataFrame()
    df.index = df.index.tz_localize(None)
    df.index.name = "datetime"
    df = df.rename(columns={"Open": "open", "High": "high", "Low": "low",
                             "Close": "close", "Volume": "volume"})
    return df[["open", "high", "low", "close", "volume"]]


def get_data(timeframe: str = "H1", bars: int = 500, use_mt5: bool = True) -> pd.DataFrame:
    if use_mt5 and MT5_AVAILABLE and connect_mt5():
        df = fetch_mt5(SYMBOL, timeframe, bars)
        disconnect_mt5()
        if not df.empty:
            return df
    return fetch_yfinance(timeframe)


def get_current_price() -> dict:
    if MT5_AVAILABLE and connect_mt5():
        tick = mt5.symbol_info_tick(SYMBOL)
        disconnect_mt5()
        if tick:
            return {"bid": tick.bid, "ask": tick.ask, "time": datetime.fromtimestamp(tick.time)}
    ticker = yf.Ticker("GC=F")
    info = ticker.fast_info
    price = getattr(info, "last_price", 0)
    return {"bid": price, "ask": price, "time": datetime.now()}
