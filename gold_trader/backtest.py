import pandas as pd
import numpy as np
from gold_trader.signals import generate_signals
from gold_trader.risk_manager import calculate_trade_plan
from gold_trader.config import BACKTEST_INITIAL_BALANCE, BACKTEST_COMMISSION


def run_backtest(df: pd.DataFrame, initial_balance: float = BACKTEST_INITIAL_BALANCE,
                 risk_percent: float = 1.0, commission: float = BACKTEST_COMMISSION,
                 atr_sl_mult: float = 1.5, atr_tp_mult: float = 2.5) -> dict:
    df = generate_signals(df).dropna().copy()

    balance = initial_balance
    trades = []
    position = None

    for i in range(1, len(df)):
        row = df.iloc[i]
        prev = df.iloc[i - 1]

        if position is not None:
            hit_sl = (position["direction"] == "BUY" and row["low"] <= position["sl"]) or \
                     (position["direction"] == "SELL" and row["high"] >= position["sl"])
            hit_tp = (position["direction"] == "BUY" and row["high"] >= position["tp"]) or \
                     (position["direction"] == "SELL" and row["low"] <= position["tp"])

            if hit_sl or hit_tp:
                exit_price = position["sl"] if hit_sl else position["tp"]
                pnl = _calculate_pnl(position, exit_price, commission)
                balance += pnl
                trades.append({
                    "entry_time": position["entry_time"],
                    "exit_time": row.name,
                    "direction": position["direction"],
                    "entry": position["entry"],
                    "exit": exit_price,
                    "lot": position["lot"],
                    "pnl": round(pnl, 2),
                    "balance": round(balance, 2),
                    "result": "TP" if hit_tp else "SL",
                })
                position = None

        if position is None and prev["signal"] != 0:
            direction = "BUY" if prev["signal"] == 1 else "SELL"
            plan = calculate_trade_plan(row["open"], row["atr"], direction,
                                        balance, risk_percent, atr_sl_mult, atr_tp_mult)
            position = {
                "direction": direction,
                "entry": row["open"],
                "sl": plan["stop_loss"],
                "tp": plan["take_profit"],
                "lot": plan["lot_size"],
                "entry_time": row.name,
            }

    trades_df = pd.DataFrame(trades)
    return _summarize(trades_df, initial_balance, balance)


def _calculate_pnl(position: dict, exit_price: float, commission: float) -> float:
    multiplier = 1 if position["direction"] == "BUY" else -1
    gross = multiplier * (exit_price - position["entry"]) * position["lot"] * 100
    cost = commission * position["lot"] * 2
    return gross - cost


def _summarize(trades_df: pd.DataFrame, initial_balance: float, final_balance: float) -> dict:
    if trades_df.empty:
        return {"total_trades": 0, "net_profit": 0, "win_rate": 0,
                "trades": trades_df, "equity_curve": pd.Series()}

    wins = trades_df[trades_df["pnl"] > 0]
    losses = trades_df[trades_df["pnl"] <= 0]
    net_profit = final_balance - initial_balance
    win_rate = len(wins) / len(trades_df) * 100

    avg_win = wins["pnl"].mean() if len(wins) else 0
    avg_loss = losses["pnl"].mean() if len(losses) else 0
    profit_factor = wins["pnl"].sum() / abs(losses["pnl"].sum()) if losses["pnl"].sum() != 0 else np.inf

    equity_curve = trades_df.set_index("exit_time")["balance"]
    drawdown = _max_drawdown(equity_curve, initial_balance)

    return {
        "total_trades": len(trades_df),
        "win_trades": len(wins),
        "loss_trades": len(losses),
        "win_rate": round(win_rate, 2),
        "net_profit": round(net_profit, 2),
        "net_profit_pct": round(net_profit / initial_balance * 100, 2),
        "avg_win": round(avg_win, 2),
        "avg_loss": round(avg_loss, 2),
        "profit_factor": round(profit_factor, 2),
        "max_drawdown": round(drawdown, 2),
        "final_balance": round(final_balance, 2),
        "trades": trades_df,
        "equity_curve": equity_curve,
    }


def _max_drawdown(equity: pd.Series, initial: float) -> float:
    curve = pd.concat([pd.Series([initial]), equity])
    peak = curve.cummax()
    drawdown = (curve - peak) / peak * 100
    return abs(drawdown.min())
