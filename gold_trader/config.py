SYMBOL = "XAUUSD"
TIMEFRAME_DEFAULT = "H1"

MT5_LOGIN = 0          # ใส่เลข account MT5
MT5_PASSWORD = ""      # ใส่ password
MT5_SERVER = ""        # ใส่ชื่อ server broker

# Risk Management
RISK_PERCENT = 1.0     # % ของ balance ต่อ trade
ACCOUNT_BALANCE = 10000.0
ACCOUNT_CURRENCY = "USD"

# Strategy Parameters
RSI_PERIOD = 14
RSI_OVERBOUGHT = 70
RSI_OVERSOLD = 30
EMA_FAST = 20
EMA_SLOW = 50
MACD_FAST = 12
MACD_SLOW = 26
MACD_SIGNAL = 9
BB_PERIOD = 20
BB_STD = 2.0
ATR_PERIOD = 14

# Backtest
BACKTEST_INITIAL_BALANCE = 10000.0
BACKTEST_COMMISSION = 0.07  # USD per lot per side
