import time
import logging
import requests
from datetime import datetime
from gold_trader.data_fetcher import get_data, get_current_price
from gold_trader.signals import get_latest_signal, generate_signals
from gold_trader.risk_manager import calculate_trade_plan
from gold_trader.mt5_trader import place_order, get_open_positions, get_account_info, close_position
from gold_trader import config

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("gold_trader.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger("GoldBot")

# ── Telegram ─────────────────────────────────────────────────────────────────
TELEGRAM_TOKEN = ""   # ใส่ Bot Token จาก @BotFather
TELEGRAM_CHAT_ID = "" # ใส่ Chat ID ของคุณ


def telegram(msg: str):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        return
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
        requests.post(url, json={"chat_id": TELEGRAM_CHAT_ID, "text": msg, "parse_mode": "HTML"}, timeout=5)
    except Exception:
        pass


# ── Core Bot ──────────────────────────────────────────────────────────────────
class GoldAutoTrader:
    def __init__(self,
                 timeframe: str = "H1",
                 check_interval_sec: int = 60,
                 risk_percent: float = None,
                 atr_sl_mult: float = 1.5,
                 atr_tp_mult: float = 2.5,
                 max_positions: int = 1,
                 trailing_stop: bool = True):

        self.timeframe = timeframe
        self.check_interval = check_interval_sec
        self.risk_percent = risk_percent or config.RISK_PERCENT
        self.atr_sl_mult = atr_sl_mult
        self.atr_tp_mult = atr_tp_mult
        self.max_positions = max_positions
        self.trailing_stop = trailing_stop
        self.last_signal = None
        self.last_candle_time = None

    def run(self):
        log.info("GoldAutoTrader เริ่มทำงาน")
        log.info(f"  Timeframe : {self.timeframe}")
        log.info(f"  Risk      : {self.risk_percent}%")
        log.info(f"  SL/TP ATR : {self.atr_sl_mult}x / {self.atr_tp_mult}x")
        telegram("GoldAutoTrader เริ่มทำงานแล้ว")

        while True:
            try:
                self._tick()
            except KeyboardInterrupt:
                log.info("หยุดทำงาน")
                telegram("GoldAutoTrader หยุดทำงานแล้ว")
                break
            except Exception as e:
                log.error(f"Error: {e}", exc_info=True)
                telegram(f"⚠️ GoldBot Error: {e}")
            time.sleep(self.check_interval)

    def _tick(self):
        df = get_data(timeframe=self.timeframe, bars=300, use_mt5=True)
        if df.empty:
            log.warning("ไม่ได้รับข้อมูลราคา")
            return

        # ตรวจสอบว่า candle ใหม่หรือยัง
        latest_candle = df.index[-1]
        if latest_candle == self.last_candle_time:
            return  # candle เดิม ยังไม่ต้องทำอะไร
        self.last_candle_time = latest_candle

        signal_data = get_latest_signal(df)
        signal = signal_data["signal"]
        atr = signal_data["atr"]
        price = signal_data["close"]

        log.info(f"[{latest_candle}] Signal={signal} | Price={price:.2f} | RSI={signal_data['rsi']} | ATR={atr:.2f}")

        # Trailing stop สำหรับ positions ที่เปิดอยู่
        if self.trailing_stop:
            self._update_trailing_stops(atr)

        # ตรวจสอบจำนวน positions ที่เปิดอยู่
        open_positions = get_open_positions()
        if len(open_positions) >= self.max_positions:
            log.info(f"มี {len(open_positions)} positions อยู่แล้ว ข้ามการเปิดออเดอร์ใหม่")
            return

        # ไม่เทรดถ้า signal เดิม
        if signal == self.last_signal or signal == "HOLD":
            return

        # เทรด!
        self._execute_trade(signal, price, atr)
        self.last_signal = signal

    def _execute_trade(self, signal: str, price: float, atr: float):
        acc = get_account_info()
        balance = acc.get("balance", config.ACCOUNT_BALANCE) if acc else config.ACCOUNT_BALANCE

        plan = calculate_trade_plan(
            entry_price=price,
            atr_value=atr,
            direction=signal,
            account_balance=balance,
            risk_percent=self.risk_percent,
            atr_sl_mult=self.atr_sl_mult,
            atr_tp_mult=self.atr_tp_mult,
        )

        log.info(f"เปิด {signal} | Entry={plan['entry']:.2f} | SL={plan['stop_loss']:.2f} | TP={plan['take_profit']:.2f} | Lot={plan['lot_size']}")

        result = place_order(
            direction=signal,
            lot=plan["lot_size"],
            sl=plan["stop_loss"],
            tp=plan["take_profit"],
            comment="GoldAutoBot",
        )

        if result["success"]:
            msg = (
                f"✅ <b>เปิด {signal}</b>\n"
                f"Entry  : ${plan['entry']:,.2f}\n"
                f"SL     : ${plan['stop_loss']:,.2f}  (-${plan['risk_amount']:.2f})\n"
                f"TP     : ${plan['take_profit']:,.2f}  (+${plan['potential_profit']:.2f})\n"
                f"Lot    : {plan['lot_size']}\n"
                f"R:R    : 1:{plan['risk_reward']}\n"
                f"Ticket : #{result['ticket']}"
            )
            log.info(f"สำเร็จ ticket=#{result['ticket']}")
            telegram(msg)
        else:
            log.error(f"ส่งออเดอร์ไม่สำเร็จ: {result['error']}")
            telegram(f"❌ ส่งออเดอร์ไม่สำเร็จ: {result['error']}")

    def _update_trailing_stops(self, atr: float):
        positions = get_open_positions()
        if not positions:
            return

        price_data = get_current_price()
        current_price = price_data.get("bid", 0)
        if not current_price:
            return

        for pos in positions:
            ticket = pos.get("ticket")
            pos_type = pos.get("type", -1)   # 0=BUY, 1=SELL
            open_price = pos.get("price_open", 0)
            current_sl = pos.get("sl", 0)

            trail_distance = atr * self.atr_sl_mult

            if pos_type == 0:  # BUY
                new_sl = round(current_price - trail_distance, 2)
                if new_sl > current_sl + 0.5:
                    self._modify_sl(ticket, new_sl, pos_type)
            elif pos_type == 1:  # SELL
                new_sl = round(current_price + trail_distance, 2)
                if new_sl < current_sl - 0.5 or current_sl == 0:
                    self._modify_sl(ticket, new_sl, pos_type)

    def _modify_sl(self, ticket: int, new_sl: float, pos_type: int):
        try:
            import MetaTrader5 as mt5
            from gold_trader.data_fetcher import connect_mt5, disconnect_mt5
            if not connect_mt5():
                return
            positions = mt5.positions_get(ticket=ticket)
            if not positions:
                disconnect_mt5()
                return
            pos = positions[0]
            request = {
                "action": mt5.TRADE_ACTION_SLTP,
                "symbol": config.SYMBOL,
                "position": ticket,
                "sl": new_sl,
                "tp": pos.tp,
            }
            mt5.order_send(request)
            disconnect_mt5()
            log.info(f"Trailing stop ticket=#{ticket} SL -> {new_sl:.2f}")
        except Exception as e:
            log.warning(f"Trailing stop error: {e}")


def start_auto_trader(timeframe: str = "H1", risk: float = 1.0,
                      interval_sec: int = 60, max_positions: int = 1):
    bot = GoldAutoTrader(
        timeframe=timeframe,
        check_interval_sec=interval_sec,
        risk_percent=risk,
        max_positions=max_positions,
        trailing_stop=True,
    )
    bot.run()
