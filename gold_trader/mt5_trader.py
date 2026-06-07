from datetime import datetime

try:
    import MetaTrader5 as mt5
    MT5_AVAILABLE = True
except ImportError:
    MT5_AVAILABLE = False

from gold_trader.config import SYMBOL
from gold_trader.data_fetcher import connect_mt5, disconnect_mt5

ORDER_TYPE_MAP = {"BUY": 0, "SELL": 1}  # mt5.ORDER_TYPE_BUY / SELL


def place_order(direction: str, lot: float, sl: float, tp: float,
                comment: str = "GoldBot") -> dict:
    if not MT5_AVAILABLE:
        return {"success": False, "error": "MetaTrader5 ไม่ได้ติดตั้ง"}

    if not connect_mt5():
        return {"success": False, "error": "เชื่อมต่อ MT5 ไม่ได้"}

    tick = mt5.symbol_info_tick(SYMBOL)
    if tick is None:
        disconnect_mt5()
        return {"success": False, "error": f"ไม่พบ symbol {SYMBOL}"}

    price = tick.ask if direction.upper() == "BUY" else tick.bid
    order_type = mt5.ORDER_TYPE_BUY if direction.upper() == "BUY" else mt5.ORDER_TYPE_SELL

    request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": SYMBOL,
        "volume": float(lot),
        "type": order_type,
        "price": price,
        "sl": float(sl),
        "tp": float(tp),
        "deviation": 20,
        "magic": 20240101,
        "comment": comment,
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    }

    result = mt5.order_send(request)
    disconnect_mt5()

    if result.retcode != mt5.TRADE_RETCODE_DONE:
        return {"success": False, "error": f"retcode={result.retcode}", "result": result._asdict()}

    return {
        "success": True,
        "ticket": result.order,
        "price": result.price,
        "volume": result.volume,
        "direction": direction.upper(),
        "sl": sl,
        "tp": tp,
        "time": datetime.now().isoformat(),
    }


def close_position(ticket: int) -> dict:
    if not MT5_AVAILABLE or not connect_mt5():
        return {"success": False, "error": "ไม่สามารถเชื่อมต่อ MT5"}

    positions = mt5.positions_get(ticket=ticket)
    if not positions:
        disconnect_mt5()
        return {"success": False, "error": "ไม่พบ position"}

    pos = positions[0]
    close_type = mt5.ORDER_TYPE_SELL if pos.type == mt5.ORDER_TYPE_BUY else mt5.ORDER_TYPE_BUY
    tick = mt5.symbol_info_tick(SYMBOL)
    price = tick.bid if pos.type == mt5.ORDER_TYPE_BUY else tick.ask

    request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": SYMBOL,
        "volume": pos.volume,
        "type": close_type,
        "position": ticket,
        "price": price,
        "deviation": 20,
        "magic": 20240101,
        "comment": "close",
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    }

    result = mt5.order_send(request)
    disconnect_mt5()

    return {"success": result.retcode == mt5.TRADE_RETCODE_DONE,
            "retcode": result.retcode}


def get_open_positions() -> list:
    if not MT5_AVAILABLE or not connect_mt5():
        return []
    positions = mt5.positions_get(symbol=SYMBOL)
    disconnect_mt5()
    if positions is None:
        return []
    return [p._asdict() for p in positions]


def get_account_info() -> dict:
    if not MT5_AVAILABLE or not connect_mt5():
        return {}
    info = mt5.account_info()
    disconnect_mt5()
    if info is None:
        return {}
    return {
        "balance": info.balance,
        "equity": info.equity,
        "margin": info.margin,
        "free_margin": info.margin_free,
        "profit": info.profit,
        "leverage": info.leverage,
        "currency": info.currency,
    }
