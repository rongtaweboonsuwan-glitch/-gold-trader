import pandas as pd
from gold_trader.config import RSI_OVERBOUGHT, RSI_OVERSOLD
from gold_trader.indicators import add_all_indicators


def generate_signals(df: pd.DataFrame) -> pd.DataFrame:
    df = add_all_indicators(df)

    # บันทึก MACD signal line ก่อน overwrite
    df["macd_sl"] = df["signal"].copy()

    df["signal"] = 0  # 0=hold, 1=buy, -1=sell

    # ── EMA Crossover ─────────────────────────────────────────────────────────
    ema_cross_up   = (df["ema_fast"] > df["ema_slow"]) & (df["ema_fast"].shift(1) <= df["ema_slow"].shift(1))
    ema_cross_down = (df["ema_fast"] < df["ema_slow"]) & (df["ema_fast"].shift(1) >= df["ema_slow"].shift(1))

    # ── EMA200 Trend Filter (ซื้อเฉพาะขาขึ้น / ขายเฉพาะขาลง) ──────────────
    trend_up   = df["close"] > df["ema_200"]
    trend_down = df["close"] < df["ema_200"]

    # ── RSI ───────────────────────────────────────────────────────────────────
    rsi_ok_buy  = df["rsi"] < RSI_OVERBOUGHT
    rsi_ok_sell = df["rsi"] > RSI_OVERSOLD
    rsi_oversold    = df["rsi"] < 35
    rsi_overbought  = df["rsi"] > 65

    # ── MACD (proper crossover ใช้ macd_sl แทน 0) ────────────────────────────
    macd_cross_up   = (df["macd"] > df["macd_sl"]) & (df["macd"].shift(1) <= df["macd_sl"].shift(1))
    macd_cross_down = (df["macd"] < df["macd_sl"]) & (df["macd"].shift(1) >= df["macd_sl"].shift(1))
    macd_bull = (df["macd"] > df["macd_sl"]) & (df["hist"] > 0)
    macd_bear = (df["macd"] < df["macd_sl"]) & (df["hist"] < 0)

    # ── Bollinger Band ────────────────────────────────────────────────────────
    bb_bounce_up   = df["close"] <= df["bb_lower"]
    bb_bounce_down = df["close"] >= df["bb_upper"]

    # ── Stochastic ────────────────────────────────────────────────────────────
    stoch_buy  = (df["stoch_k"] < 25) & (df["stoch_k"] > df["stoch_d"])
    stoch_sell = (df["stoch_k"] > 75) & (df["stoch_k"] < df["stoch_d"])

    # ── Combined Signals (improved with confluence) ───────────────────────────
    buy_condition = trend_up & rsi_ok_buy & (
        (ema_cross_up & macd_bull) |
        (bb_bounce_up & rsi_oversold) |
        (macd_cross_up & stoch_buy)
    )
    sell_condition = trend_down & rsi_ok_sell & (
        (ema_cross_down & macd_bear) |
        (bb_bounce_down & rsi_overbought) |
        (macd_cross_down & stoch_sell)
    )

    df.loc[buy_condition,  "signal"] = 1
    df.loc[sell_condition, "signal"] = -1

    df["signal_strength"] = _signal_strength(df)
    df["signal_label"]    = df["signal"].map({1: "BUY", -1: "SELL", 0: "HOLD"})

    return df


def _signal_strength(df: pd.DataFrame) -> pd.Series:
    score = pd.Series(0.0, index=df.index)

    # RSI momentum (0.20)
    score += ((df["rsi"] < 35) | (df["rsi"] > 65)).astype(float) * 0.20

    # MACD histogram above average (0.20)
    hist_avg = df["hist"].abs().rolling(20).mean()
    score += (df["hist"].abs() > hist_avg).astype(float) * 0.20

    # BB extreme position (0.20)
    score += ((df["close"] < df["bb_lower"]) | (df["close"] > df["bb_upper"])).astype(float) * 0.20

    # EMA spread strength (0.20)
    ema_spread = (df["ema_fast"] - df["ema_slow"]).abs() / df["close"]
    spread_avg = ema_spread.rolling(20).mean()
    score += (ema_spread > spread_avg).astype(float) * 0.20

    # Stochastic extreme (0.20)
    score += ((df["stoch_k"] < 25) | (df["stoch_k"] > 75)).astype(float) * 0.20

    return score.round(2)


def get_latest_signal(df: pd.DataFrame) -> dict:
    df = generate_signals(df)
    last = df.iloc[-1]
    return {
        "signal":       last["signal_label"],
        "strength":     last["signal_strength"],
        "close":        last["close"],
        "rsi":          round(float(last["rsi"]), 2),
        "macd":         round(float(last["macd"]), 4),
        "macd_signal":  round(float(last["macd_sl"]), 4),
        "ema_fast":     round(float(last["ema_fast"]), 2),
        "ema_slow":     round(float(last["ema_slow"]), 2),
        "ema_200":      round(float(last["ema_200"]), 2),
        "bb_upper":     round(float(last["bb_upper"]), 2),
        "bb_lower":     round(float(last["bb_lower"]), 2),
        "atr":          round(float(last["atr"]), 2),
        "stoch_k":      round(float(last["stoch_k"]), 2),
        "stoch_d":      round(float(last["stoch_d"]), 2),
    }
