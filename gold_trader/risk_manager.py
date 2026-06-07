from gold_trader.config import RISK_PERCENT, ACCOUNT_BALANCE

XAUUSD_CONTRACT_SIZE = 100  # oz per lot


def calculate_position_size(account_balance: float, risk_percent: float,
                             stop_loss_pips: float, pip_value: float = 1.0) -> float:
    risk_amount = account_balance * (risk_percent / 100)
    if stop_loss_pips <= 0:
        return 0.0
    lot_size = risk_amount / (stop_loss_pips * pip_value * XAUUSD_CONTRACT_SIZE)
    return round(max(0.01, min(lot_size, 100.0)), 2)


def calculate_sl_tp_atr(entry_price: float, atr_value: float, direction: str,
                         atr_sl_mult: float = 1.5, atr_tp_mult: float = 2.5) -> dict:
    sl_distance = atr_value * atr_sl_mult
    tp_distance = atr_value * atr_tp_mult

    if direction.upper() == "BUY":
        stop_loss = round(entry_price - sl_distance, 2)
        take_profit = round(entry_price + tp_distance, 2)
    else:
        stop_loss = round(entry_price + sl_distance, 2)
        take_profit = round(entry_price - tp_distance, 2)

    risk_reward = round(tp_distance / sl_distance, 2)
    return {
        "entry": entry_price,
        "stop_loss": stop_loss,
        "take_profit": take_profit,
        "sl_distance": round(sl_distance, 2),
        "tp_distance": round(tp_distance, 2),
        "risk_reward": risk_reward,
    }


def calculate_trade_plan(entry_price: float, atr_value: float, direction: str,
                          account_balance: float = ACCOUNT_BALANCE,
                          risk_percent: float = RISK_PERCENT,
                          atr_sl_mult: float = 1.5, atr_tp_mult: float = 2.5) -> dict:
    levels = calculate_sl_tp_atr(entry_price, atr_value, direction, atr_sl_mult, atr_tp_mult)
    pip_value = 1.0
    lot_size = calculate_position_size(account_balance, risk_percent,
                                       levels["sl_distance"], pip_value)
    risk_amount = account_balance * (risk_percent / 100)
    potential_profit = risk_amount * levels["risk_reward"]

    return {
        **levels,
        "lot_size": lot_size,
        "direction": direction.upper(),
        "risk_amount": round(risk_amount, 2),
        "potential_profit": round(potential_profit, 2),
        "account_balance": account_balance,
        "risk_percent": risk_percent,
    }


def breakeven_price(entry: float, commission_per_lot: float,
                    lot_size: float, direction: str) -> float:
    total_cost = commission_per_lot * lot_size * 2
    offset = total_cost / (lot_size * XAUUSD_CONTRACT_SIZE)
    if direction.upper() == "BUY":
        return round(entry + offset, 2)
    return round(entry - offset, 2)
