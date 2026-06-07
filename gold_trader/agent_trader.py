"""
Claude AI Agent Trader
ใช้ claude-opus-4-8 วิเคราะห์ตลาดและตัดสินใจเทรด XAUUSD อัตโนมัติ
"""
import time
import json
import logging
import os
import requests
from datetime import datetime

import anthropic

from gold_trader.data_fetcher import get_data, get_current_price
from gold_trader.indicators import add_all_indicators
from gold_trader.risk_manager import calculate_trade_plan
from gold_trader.mt5_trader import place_order, get_open_positions, get_account_info
from gold_trader import config

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("agent_trader.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger("ClaudeAgent")

# ── Telegram ──────────────────────────────────────────────────────────────────
TELEGRAM_TOKEN = ""
TELEGRAM_CHAT_ID = ""


def telegram(msg: str):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        return
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
        requests.post(
            url,
            json={"chat_id": TELEGRAM_CHAT_ID, "text": msg, "parse_mode": "HTML"},
            timeout=5,
        )
    except Exception:
        pass


# ── Claude Client ─────────────────────────────────────────────────────────────
def _make_claude_client():
    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        raise EnvironmentError(
            "ไม่พบ ANTHROPIC_API_KEY — กรุณาตั้งค่า environment variable:\n"
            "  Windows: set ANTHROPIC_API_KEY=sk-ant-...\n"
            "  หรือสร้างไฟล์ .env แล้วใส่ ANTHROPIC_API_KEY=sk-ant-..."
        )
    return anthropic.Anthropic(api_key=api_key)


SYSTEM_PROMPT = """คุณคือผู้เชี่ยวชาญการเทรดทองคำ (XAUUSD) ระดับมืออาชีพ มีประสบการณ์วิเคราะห์ตลาดมากกว่า 10 ปี

## หน้าที่ของคุณ
1. วิเคราะห์ข้อมูลตลาดทองคำอย่างละเอียด
2. ประเมิน indicators ทางเทคนิค (RSI, MACD, EMA, Bollinger Bands, ATR, Stochastic)
3. ตัดสินใจว่าควร BUY, SELL หรือ HOLD
4. ให้เหตุผลที่ชัดเจนเป็นภาษาไทย

## กฎการวิเคราะห์
- EMA 20 > EMA 50 = Bullish bias | EMA 20 < EMA 50 = Bearish bias
- RSI > 70 = Overbought (ระวัง BUY) | RSI < 30 = Oversold (ระวัง SELL)
- MACD Histogram เป็นบวกและเพิ่มขึ้น = momentum bullish
- ราคาใกล้ BB Upper = แนวต้าน | ราคาใกล้ BB Lower = แนวรับ
- ATR สูง = ตลาด volatile ควรระวัง

## กฎการเทรด
- เทรดเฉพาะเมื่อมั่นใจ 70% ขึ้นไปเท่านั้น
- ถ้ามี open position อยู่แล้ว ให้ HOLD เสมอ
- ต้องดู timeframe ใหญ่ก่อน (H4/D1) แล้วค่อย entry ใน timeframe เล็ก
- ให้ความสำคัญกับ confluence ของ signals หลายตัว

## ขั้นตอนการทำงาน
1. เรียก get_market_data เพื่อดูข้อมูลตลาด
2. เรียก get_current_price เพื่อดูราคาปัจจุบัน
3. เรียก get_open_positions เพื่อดู positions ที่เปิดอยู่
4. วิเคราะห์ข้อมูลทั้งหมด
5. เรียก submit_decision เพื่อส่งผลการตัดสินใจ (ต้องเรียกเสมอ)"""

TOOLS = [
    {
        "name": "get_market_data",
        "description": "ดึงข้อมูลราคา XAUUSD พร้อม indicators ทางเทคนิคทั้งหมด — เรียกก่อนตัดสินใจเสมอ",
        "input_schema": {
            "type": "object",
            "properties": {
                "timeframe": {
                    "type": "string",
                    "description": "Timeframe: M15, M30, H1, H4, D1",
                    "enum": ["M15", "M30", "H1", "H4", "D1"],
                },
                "bars": {
                    "type": "integer",
                    "description": "จำนวน bars (100-300)",
                    "minimum": 50,
                    "maximum": 300,
                },
            },
            "required": ["timeframe"],
        },
    },
    {
        "name": "get_current_price",
        "description": "ดูราคา bid/ask ปัจจุบันของ XAUUSD",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_account_info",
        "description": "ดูข้อมูลบัญชีเทรด: balance, equity, free margin",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_open_positions",
        "description": "ดู positions ที่เปิดอยู่ทั้งหมด",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "submit_decision",
        "description": (
            "ส่งผลการตัดสินใจเทรดขั้นสุดท้าย — ต้องเรียก tool นี้เสมอหลังวิเคราะห์เสร็จ "
            "ไม่ว่าจะ BUY SELL หรือ HOLD"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "description": "การตัดสินใจ: BUY, SELL หรือ HOLD",
                    "enum": ["BUY", "SELL", "HOLD"],
                },
                "confidence": {
                    "type": "integer",
                    "description": "ระดับความมั่นใจ 0-100 (เทรดเฉพาะ 70+ เท่านั้น)",
                    "minimum": 0,
                    "maximum": 100,
                },
                "reasoning": {
                    "type": "string",
                    "description": "เหตุผลการตัดสินใจ อธิบายโดยละเอียดเป็นภาษาไทย",
                },
                "key_signals": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "รายการ signals สำคัญที่ใช้ตัดสินใจ เช่น ['RSI=65 bullish', 'EMA cross up']",
                },
            },
            "required": ["action", "confidence", "reasoning"],
        },
    },
]


# ── Tool Execution ────────────────────────────────────────────────────────────
def _execute_tool(name: str, tool_input: dict) -> str:
    try:
        if name == "get_market_data":
            return _tool_market_data(tool_input)
        elif name == "get_current_price":
            return _tool_current_price()
        elif name == "get_account_info":
            return _tool_account_info()
        elif name == "get_open_positions":
            return _tool_open_positions()
        elif name == "submit_decision":
            return json.dumps(tool_input, ensure_ascii=False)
        else:
            return f"ไม่รู้จัก tool: {name}"
    except Exception as e:
        return f"Tool error ({name}): {e}"


def _tool_market_data(tool_input: dict) -> str:
    timeframe = tool_input.get("timeframe", "H1")
    bars = tool_input.get("bars", 200)
    df = get_data(timeframe=timeframe, bars=bars, use_mt5=True)
    if df.empty:
        return "ไม่สามารถดึงข้อมูลได้"

    df = add_all_indicators(df)

    latest = df.iloc[-1]
    prev = df.iloc[-2] if len(df) >= 2 else latest

    # Price summary
    lines = [
        f"=== XAUUSD {timeframe} | {df.index[-1].strftime('%Y-%m-%d %H:%M')} ===",
        f"ราคาปิดล่าสุด: ${latest['close']:,.2f}",
        f"High: ${latest['high']:,.2f}  Low: ${latest['low']:,.2f}",
        "",
        "[ Indicators ]",
    ]

    def _fmt(col, fmt=".2f"):
        v = latest.get(col, None)
        if v is None or (hasattr(v, "__float__") and __import__("math").isnan(float(v))):
            return "N/A"
        return f"{float(v):{fmt}}"

    lines += [
        f"  RSI(14)   : {_fmt('rsi', '.1f')}",
        f"  MACD      : {_fmt('macd', '.4f')}  Signal: {_fmt('macd_signal', '.4f')}  Hist: {_fmt('macd_hist', '.4f')}",
        f"  EMA 20/50 : {_fmt('ema_20')} / {_fmt('ema_50')}",
        f"  EMA 200   : {_fmt('ema_200')}",
        f"  BB Upper  : {_fmt('bb_upper')}  Mid: {_fmt('bb_mid')}  Lower: {_fmt('bb_lower')}",
        f"  ATR(14)   : {_fmt('atr')}",
        f"  Stoch K/D : {_fmt('stoch_k', '.1f')} / {_fmt('stoch_d', '.1f')}",
    ]

    # Trend summary
    ema20 = latest.get("ema_20")
    ema50 = latest.get("ema_50")
    if ema20 and ema50 and not __import__("math").isnan(float(ema20)):
        trend = "📈 Bullish" if float(ema20) > float(ema50) else "📉 Bearish"
        lines.append(f"\nTrend (EMA20 vs EMA50): {trend}")

    # Last 5 candles
    lines.append("\n[ 5 แท่งล่าสุด ]")
    for idx, row in df.tail(5).iterrows():
        lines.append(
            f"  {idx.strftime('%m-%d %H:%M')} | "
            f"O:{row['open']:.1f} H:{row['high']:.1f} L:{row['low']:.1f} C:{row['close']:.1f}"
        )

    return "\n".join(lines)


def _tool_current_price() -> str:
    p = get_current_price()
    if not p:
        return "ไม่สามารถดูราคาได้"
    bid = p.get("bid", 0)
    ask = p.get("ask", 0)
    spread = p.get("spread", (ask - bid) * 10)
    return f"XAUUSD | Bid: ${bid:,.2f}  Ask: ${ask:,.2f}  Spread: {spread:.1f} pts"


def _tool_account_info() -> str:
    acc = get_account_info()
    if not acc:
        return f"MT5 ไม่ได้เชื่อมต่อ — ใช้ค่า default Balance: ${config.ACCOUNT_BALANCE:,.2f}"
    return (
        f"บัญชี: #{acc.get('login', '?')}\n"
        f"Balance    : ${acc.get('balance', 0):,.2f}\n"
        f"Equity     : ${acc.get('equity', 0):,.2f}\n"
        f"Free Margin: ${acc.get('margin_free', 0):,.2f}"
    )


def _tool_open_positions() -> str:
    positions = get_open_positions()
    if not positions:
        return "ไม่มี open positions"
    lines = [f"Open Positions ({len(positions)}):"]
    for p in positions:
        ptype = "BUY" if p.get("type", -1) == 0 else "SELL"
        lines.append(
            f"  #{p.get('ticket')} {ptype} {p.get('volume', 0)} lot"
            f" @ ${p.get('price_open', 0):,.2f}"
            f" | P&L: ${p.get('profit', 0):,.2f}"
        )
    return "\n".join(lines)


# ── Core: Ask Claude ──────────────────────────────────────────────────────────
def ask_claude(timeframe: str = "H1") -> dict | None:
    """
    ส่ง market context ให้ Claude วิเคราะห์และตัดสินใจ
    Returns dict จาก submit_decision หรือ None ถ้าไม่ได้รับ
    """
    claude = _make_claude_client()
    decision = None

    messages = [
        {
            "role": "user",
            "content": (
                f"กรุณาวิเคราะห์ตลาด XAUUSD และตัดสินใจว่าควรเทรดอะไรตอนนี้\n"
                f"Timeframe: {timeframe} | เวลา: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
                f"ขั้นตอน:\n"
                f"1. ดึงข้อมูล {timeframe}\n"
                f"2. ดูราคาปัจจุบัน\n"
                f"3. ดู open positions\n"
                f"4. วิเคราะห์และส่งผลการตัดสินใจผ่าน submit_decision"
            ),
        }
    ]

    max_iterations = 8
    for iteration in range(max_iterations):
        response = claude.messages.create(
            model="claude-opus-4-8",
            max_tokens=4096,
            thinking={"type": "adaptive"},
            system=SYSTEM_PROMPT,
            tools=TOOLS,
            messages=messages,
        )

        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason == "end_turn":
            break

        if response.stop_reason != "tool_use":
            log.warning(f"Unexpected stop_reason: {response.stop_reason}")
            break

        tool_results = []
        for block in response.content:
            if block.type != "tool_use":
                continue

            log.info(f"  → tool: {block.name}({str(block.input)[:80]})")
            result_str = _execute_tool(block.name, block.input)

            if block.name == "submit_decision":
                decision = block.input
                log.info(f"  ✓ Decision received: {decision.get('action')} ({decision.get('confidence')}%)")

            tool_results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": result_str,
                }
            )

        if not tool_results:
            break

        messages.append({"role": "user", "content": tool_results})

        if decision is not None:
            break

    return decision


# ── Agent Class ───────────────────────────────────────────────────────────────
class ClaudeAgentTrader:
    def __init__(
        self,
        timeframe: str = "H1",
        check_interval_sec: int = 60,
        risk_percent: float = None,
        atr_sl_mult: float = 1.5,
        atr_tp_mult: float = 2.5,
        max_positions: int = 1,
        min_confidence: int = 70,
    ):
        self.timeframe = timeframe
        self.check_interval = check_interval_sec
        self.risk_percent = risk_percent or config.RISK_PERCENT
        self.atr_sl_mult = atr_sl_mult
        self.atr_tp_mult = atr_tp_mult
        self.max_positions = max_positions
        self.min_confidence = min_confidence
        self.last_candle_time = None

    def run(self):
        log.info("=" * 60)
        log.info("ClaudeAgentTrader เริ่มทำงาน")
        log.info(f"  Model     : claude-opus-4-8")
        log.info(f"  Timeframe : {self.timeframe}")
        log.info(f"  Risk      : {self.risk_percent}%")
        log.info(f"  Min Conf  : {self.min_confidence}%")
        log.info(f"  SL/TP ATR : {self.atr_sl_mult}x / {self.atr_tp_mult}x")
        log.info("=" * 60)
        telegram("🤖 <b>ClaudeAgentTrader</b> เริ่มทำงานแล้ว\nModel: claude-opus-4-8")

        while True:
            try:
                self._tick()
            except KeyboardInterrupt:
                log.info("หยุดทำงาน")
                telegram("🛑 ClaudeAgentTrader หยุดทำงาน")
                break
            except Exception as e:
                log.error(f"Error: {e}", exc_info=True)
                telegram(f"⚠️ ClaudeAgent Error: {e}")
            time.sleep(self.check_interval)

    def _tick(self):
        df = get_data(timeframe=self.timeframe, bars=5, use_mt5=True)
        if df.empty:
            log.warning("ไม่ได้รับข้อมูลราคา")
            return

        latest_candle = df.index[-1]
        if latest_candle == self.last_candle_time:
            return
        self.last_candle_time = latest_candle

        log.info(f"[{latest_candle}] แท่งใหม่ — กำลังถาม Claude AI...")

        open_positions = get_open_positions()
        if len(open_positions) >= self.max_positions:
            log.info(f"มี {len(open_positions)} positions — ข้าม")
            return

        decision = ask_claude(timeframe=self.timeframe)

        if not decision:
            log.warning("ไม่ได้รับ decision จาก Claude")
            return

        action = decision.get("action", "HOLD")
        confidence = decision.get("confidence", 0)
        reasoning = decision.get("reasoning", "")
        signals = decision.get("key_signals", [])

        log.info(f"Decision: {action} | Confidence: {confidence}% | Signals: {signals}")
        log.info(f"Reasoning: {reasoning[:200]}")

        if action == "HOLD":
            log.info("Claude แนะนำ HOLD")
            return

        if confidence < self.min_confidence:
            log.info(f"Confidence {confidence}% < min {self.min_confidence}% — ข้าม")
            return

        self._execute_trade(action, reasoning, confidence)

    def _execute_trade(self, action: str, reasoning: str, confidence: int):
        df = get_data(timeframe=self.timeframe, bars=100, use_mt5=True)
        if df.empty:
            log.error("ไม่มีข้อมูลสำหรับคำนวณ")
            return

        df = add_all_indicators(df)
        latest = df.iloc[-1]
        price = float(latest["close"])

        atr_val = latest.get("atr", None)
        if atr_val is None or (hasattr(atr_val, "__float__") and __import__("math").isnan(float(atr_val))):
            atr_val = price * 0.005  # fallback: 0.5% ของราคา
        else:
            atr_val = float(atr_val)

        acc = get_account_info()
        balance = acc.get("balance", config.ACCOUNT_BALANCE) if acc else config.ACCOUNT_BALANCE

        plan = calculate_trade_plan(
            entry_price=price,
            atr_value=atr_val,
            direction=action,
            account_balance=balance,
            risk_percent=self.risk_percent,
            atr_sl_mult=self.atr_sl_mult,
            atr_tp_mult=self.atr_tp_mult,
        )

        log.info(
            f"Plan: {action} | Entry={plan['entry']:.2f}"
            f" | SL={plan['stop_loss']:.2f} | TP={plan['take_profit']:.2f}"
            f" | Lot={plan['lot_size']}"
        )

        result = place_order(
            direction=action,
            lot=plan["lot_size"],
            sl=plan["stop_loss"],
            tp=plan["take_profit"],
            comment=f"ClaudeAI-{confidence}%",
        )

        if result["success"]:
            msg = (
                f"🤖 <b>Claude AI: {action}</b>\n"
                f"ความมั่นใจ : {confidence}%\n"
                f"Entry      : ${plan['entry']:,.2f}\n"
                f"SL         : ${plan['stop_loss']:,.2f}\n"
                f"TP         : ${plan['take_profit']:,.2f}\n"
                f"Lot        : {plan['lot_size']}\n"
                f"R:R        : 1:{plan['risk_reward']}\n"
                f"Ticket     : #{result['ticket']}\n"
                f"เหตุผล: {reasoning[:250]}"
            )
            log.info(f"✓ Order สำเร็จ ticket=#{result['ticket']}")
            telegram(msg)
        else:
            log.error(f"✗ Order ไม่สำเร็จ: {result['error']}")
            telegram(f"❌ Claude AI ส่งออเดอร์ไม่สำเร็จ: {result['error']}")


def start_agent_trader(
    timeframe: str = "H1",
    risk: float = 1.0,
    interval_sec: int = 60,
    min_confidence: int = 70,
):
    agent = ClaudeAgentTrader(
        timeframe=timeframe,
        check_interval_sec=interval_sec,
        risk_percent=risk,
        max_positions=1,
        min_confidence=min_confidence,
    )
    agent.run()
