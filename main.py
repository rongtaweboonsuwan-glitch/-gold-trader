    """
Gold Trader — entry point

Usage:
  python main.py dashboard           # เปิด Streamlit dashboard
  python main.py signal              # ดู signal ล่าสุด
  python main.py backtest            # รัน backtest แล้วแสดงผล
  python main.py auto                # เปิด Rule-Based Auto Trading Bot
  python main.py auto H4 0.5        # auto พร้อมระบุ timeframe และ risk%
  python main.py agent               # เปิด Claude AI Agent Trader (claude-opus-4-8)
  python main.py agent H1 1.0 70    # agent: timeframe risk% min_confidence
"""
import sys


def run_dashboard():
    import subprocess
    subprocess.run([sys.executable, "-m", "streamlit", "run",
                    "gold_trader/dashboard.py", "--server.port", "8501"])


def run_signal():
    from gold_trader.data_fetcher import get_data
    from gold_trader.signals import get_latest_signal
    df = get_data(timeframe="H1", bars=300, use_mt5=False)
    if df.empty:
        print("ไม่สามารถโหลดข้อมูลได้")
        return
    signal = get_latest_signal(df)
    print("\n=== XAUUSD Signal ===")
    for k, v in signal.items():
        print(f"  {k:15s}: {v}")


def run_backtest():
    from gold_trader.data_fetcher import get_data
    from gold_trader.backtest import run_backtest as bt
    df = get_data(timeframe="H1", bars=500, use_mt5=False)
    if df.empty:
        print("ไม่สามารถโหลดข้อมูลได้")
        return
    result = bt(df)
    print("\n=== Backtest Results ===")
    for k, v in result.items():
        if k not in ("trades", "equity_curve"):
            print(f"  {k:20s}: {v}")
    if not result["trades"].empty:
        print("\nLast 5 trades:")
        print(result["trades"].tail(5).to_string(index=False))


def run_auto():
    from gold_trader.auto_trader import start_auto_trader
    timeframe = sys.argv[2] if len(sys.argv) > 2 else "H1"
    risk = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
    print(f"GoldAutoTrader: {timeframe} | Risk {risk}%")
    start_auto_trader(timeframe=timeframe, risk=risk)


def run_agent():
    from gold_trader.agent_trader import start_agent_trader
    timeframe = sys.argv[2] if len(sys.argv) > 2 else "H1"
    risk = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
    min_conf = int(sys.argv[4]) if len(sys.argv) > 4 else 70
    print(f"ClaudeAgentTrader: {timeframe} | Risk {risk}% | Min confidence {min_conf}%")
    print("Model: claude-opus-4-8 with adaptive thinking")
    print("ต้องตั้งค่า ANTHROPIC_API_KEY ก่อนรัน")
    start_agent_trader(timeframe=timeframe, risk=risk, min_confidence=min_conf)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "dashboard"
    if cmd == "dashboard":
        run_dashboard()
    elif cmd == "signal":
        run_signal()
    elif cmd == "backtest":
        run_backtest()
    elif cmd == "auto":
        run_auto()
    elif cmd == "agent":
        run_agent()
    else:
        print(__doc__)
