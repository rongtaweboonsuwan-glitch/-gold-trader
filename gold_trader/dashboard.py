import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime, timezone, timedelta

from gold_trader.data_fetcher import get_data, get_current_price
from gold_trader.signals import generate_signals, get_latest_signal
from gold_trader.risk_manager import calculate_trade_plan
from gold_trader.backtest import run_backtest
from gold_trader.mt5_trader import get_account_info, get_open_positions
from gold_trader import config
import os
import requests
import anthropic
import streamlit.components.v1 as components
from gold_trader.news_fetcher import get_gold_news
from gold_trader.calendar_fetcher import get_economic_calendar, get_next_event

CHART_CONFIG = {
    "scrollZoom": True, "displayModeBar": True, "displaylogo": False,
    "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d"],
    "modeBarButtonsToAdd": ["drawline", "eraseshape"],
    "toImageButtonOptions": {"format": "png", "filename": "xauusd_chart", "scale": 2},
}
MINI_CONFIG = {"scrollZoom": True, "displayModeBar": False}

# ── Page ──────────────────────────────────────────────────────────────────────
st.set_page_config(page_title="AI Trading Command Center", page_icon="🤖", layout="wide",
                   initial_sidebar_state="expanded")

# ── CSS ───────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@400;600;700;800;900&family=Rajdhani:wght@400;500;600;700&family=Sarabun:wght@400;600;700&display=swap');

html, body, [class*="css"] { font-family: 'Rajdhani', 'Sarabun', sans-serif !important; }
.stApp { background: #020817; }
#MainMenu, footer, header { visibility: hidden; }
::-webkit-scrollbar { width: 5px; }
::-webkit-scrollbar-track { background: #0a1628; }
::-webkit-scrollbar-thumb { background: #06B6D4; border-radius: 3px; }

/* ══ Command Panel Cards ══ */
.gpanel {
  background: rgba(6,182,212,0.03);
  border: 1px solid rgba(6,182,212,0.18);
  border-radius: 12px;
  padding: 16px 18px;
  margin-bottom: 10px;
  box-shadow: 0 0 20px rgba(6,182,212,0.05), inset 0 1px 0 rgba(255,255,255,0.04);
  position: relative; overflow: hidden;
  transition: border-color 0.3s, box-shadow 0.3s;
}
.gpanel::before {
  content:''; position:absolute; top:0; left:0; right:0; height:1px;
  background: linear-gradient(90deg, transparent, rgba(6,182,212,0.5), transparent);
}
.gpanel:hover { border-color: rgba(6,182,212,0.35); box-shadow: 0 0 30px rgba(6,182,212,0.10); }
.gpanel-red   { border-color: rgba(244,63,94,0.25); box-shadow: 0 0 20px rgba(244,63,94,0.06); }
.gpanel-green { border-color: rgba(16,185,129,0.25); box-shadow: 0 0 20px rgba(16,185,129,0.06); }

/* ══ Signal Badge ══ */
.sig-badge {
  display: inline-block; padding: 10px 28px; border-radius: 6px;
  font-weight: 900; font-size: 20px; letter-spacing: 4px;
  font-family: 'Orbitron', sans-serif;
  animation: pulse-badge 2s ease-in-out infinite;
}
.sig-buy  { background: rgba(16,185,129,0.12); color: #10B981; border: 1.5px solid #10B981;
            box-shadow: 0 0 20px rgba(16,185,129,0.25), inset 0 0 20px rgba(16,185,129,0.05); }
.sig-sell { background: rgba(244,63,94,0.12); color: #F43F5E; border: 1.5px solid #F43F5E;
            box-shadow: 0 0 20px rgba(244,63,94,0.25), inset 0 0 20px rgba(244,63,94,0.05); }
.sig-hold { background: rgba(6,182,212,0.10); color: #06B6D4; border: 1.5px solid #06B6D4;
            box-shadow: 0 0 20px rgba(6,182,212,0.20), inset 0 0 20px rgba(6,182,212,0.04); }
@keyframes pulse-badge {
  0%,100% { transform: scale(1); }
  50% { transform: scale(1.03); }
}

/* ══ Neon Stat Bars ══ */
.stat-row { margin: 7px 0; }
.stat-label {
  font-size: 10px; color: #64748B; font-weight: 600; letter-spacing: 0.8px;
  text-transform: uppercase; display: flex; justify-content: space-between; margin-bottom: 4px;
}
.stat-bar { height: 4px; background: rgba(255,255,255,0.05); border-radius: 2px; overflow: visible; }
.stat-fill { height: 100%; border-radius: 2px; transition: width 0.7s ease; position: relative;
             box-shadow: 0 0 8px currentColor; }
.stat-fill::after {
  content:''; position:absolute; top:-2px; right:-1px; width:8px; height:8px;
  border-radius:50%; background: inherit; box-shadow: 0 0 8px inherit;
}

/* ══ Holographic Speech Bubble ══ */
.bubble {
  background: rgba(6,182,212,0.08); border: 1px solid rgba(6,182,212,0.3);
  border-radius: 10px 10px 10px 2px; padding: 8px 13px;
  font-size: 11px; color: #94A3B8; position: relative;
  box-shadow: 0 0 15px rgba(6,182,212,0.1); animation: bubble-fade 0.4s ease;
}
@keyframes bubble-fade { from{opacity:0;transform:translateY(-4px)} to{opacity:1;transform:translateY(0)} }

/* ══ Agent Animations ══ */
.char-float  { animation: afloat 3.5s ease-in-out infinite; display:inline-block; }
.char-bounce { animation: abounce 1s ease-in-out infinite alternate; display:inline-block; }
.char-shake  { animation: apulse 0.8s ease-in-out infinite; display:inline-block; }
@keyframes afloat  { 0%,100%{transform:translateY(0) rotate(0deg)} 50%{transform:translateY(-6px) rotate(1deg)} }
@keyframes abounce { from{transform:translateY(0) scale(1)} to{transform:translateY(-8px) scale(1.02)} }
@keyframes apulse  { 0%,100%{filter:brightness(1)} 50%{filter:brightness(1.2) drop-shadow(0 0 6px #F43F5E)} }

/* ══ Agent Card ══ */
.agent-card {
  background: rgba(6,18,40,0.9); border: 1px solid rgba(6,182,212,0.15); border-radius: 10px;
  padding: 12px 10px; text-align:center; transition: all 0.3s; position:relative; overflow:hidden;
}
.agent-card::after {
  content:''; position:absolute; inset:0; border-radius:10px;
  background: linear-gradient(135deg, rgba(6,182,212,0.04) 0%, transparent 60%);
  pointer-events:none;
}
.agent-card:hover { border-color: rgba(6,182,212,0.4); box-shadow: 0 0 20px rgba(6,182,212,0.12); }
.agent-online { border-color: rgba(16,185,129,0.35); }
.agent-online:hover { box-shadow: 0 0 20px rgba(16,185,129,0.15); }

/* ══ Status Dot ══ */
.dot-pulse {
  display:inline-block; width:7px; height:7px; border-radius:50%;
  animation: dot-glow 1.4s ease-in-out infinite;
}
.dot-green { background:#10B981; box-shadow:0 0 6px #10B981; }
.dot-cyan  { background:#06B6D4; box-shadow:0 0 6px #06B6D4; }
.dot-amber { background:#F59E0B; box-shadow:0 0 6px #F59E0B; }
.dot-red   { background:#F43F5E; box-shadow:0 0 6px #F43F5E; }
@keyframes dot-glow {
  0%,100% { opacity:1; transform:scale(1); }
  50% { opacity:0.5; transform:scale(0.7); }
}

/* ══ Session Badge ══ */
.session-badge { display:inline-block; padding:3px 10px; border-radius:4px; font-size:10px; font-weight:700; font-family:'Orbitron',sans-serif; letter-spacing:1px; }
.session-tokyo  { background:rgba(245,158,11,0.12); color:#F59E0B; border:1px solid rgba(245,158,11,0.35); }
.session-london { background:rgba(129,140,248,0.12); color:#818CF8; border:1px solid rgba(129,140,248,0.35); }
.session-ny     { background:rgba(16,185,129,0.12); color:#10B981; border:1px solid rgba(16,185,129,0.35); }
.session-off    { background:rgba(100,116,139,0.12); color:#64748B; border:1px solid rgba(100,116,139,0.3); }

/* ══ Tabs ══ */
.stTabs [data-baseweb="tab-list"] {
  background: rgba(6,18,40,0.8); border-radius: 8px; padding: 4px; gap: 2px;
  border: 1px solid rgba(6,182,212,0.12);
}
.stTabs [data-baseweb="tab"] {
  background: transparent; color: #64748B; border: none; border-radius: 6px;
  padding: 7px 14px; font-size: 11px; font-weight: 600; letter-spacing: 0.5px;
  transition: all 0.2s; font-family: 'Rajdhani', sans-serif;
}
.stTabs [aria-selected="true"] {
  background: rgba(6,182,212,0.12) !important; color: #06B6D4 !important; border-radius: 6px;
  border: 1px solid rgba(6,182,212,0.3) !important;
  box-shadow: 0 0 10px rgba(6,182,212,0.15);
}
.stTabs [data-baseweb="tab-panel"] { padding: 14px 0 0 0; }

/* ══ Sidebar ══ */
section[data-testid="stSidebar"] {
  background: linear-gradient(180deg, #050d1f 0%, #0a1628 100%);
  border-right: 1px solid rgba(6,182,212,0.12);
}
section[data-testid="stSidebar"] label { color: #64748B !important; font-size:11px !important; letter-spacing:0.5px !important; }
section[data-testid="stSidebar"] .stSelectbox > div > div {
  background: rgba(6,182,212,0.06) !important; border-color: rgba(6,182,212,0.2) !important; color: #E2E8F0 !important;
}
section[data-testid="stSidebar"] .stTextInput input,
section[data-testid="stSidebar"] .stNumberInput input {
  background: rgba(6,182,212,0.05) !important; border-color: rgba(6,182,212,0.2) !important;
  color: #E2E8F0 !important; border-radius: 6px !important;
}
section[data-testid="stSidebar"] input::placeholder { color: rgba(100,116,139,0.6) !important; }
section[data-testid="stSidebar"] .stButton > button {
  background: rgba(6,182,212,0.1) !important; color: #06B6D4 !important;
  border: 1px solid rgba(6,182,212,0.3) !important; border-radius: 6px !important;
  font-weight: 700 !important; transition: all 0.2s !important; letter-spacing: 0.5px !important;
}
section[data-testid="stSidebar"] .stButton > button:hover {
  background: rgba(6,182,212,0.18) !important; box-shadow: 0 0 10px rgba(6,182,212,0.2) !important;
}
section[data-testid="stSidebar"] hr { border-color: rgba(6,182,212,0.1) !important; }
section[data-testid="stSidebar"] details { background: rgba(6,182,212,0.04) !important; border-color: rgba(6,182,212,0.15) !important; border-radius: 6px !important; }
section[data-testid="stSidebar"] details summary { color: #06B6D4 !important; }

/* ══ Metrics ══ */
[data-testid="metric-container"] {
  background: rgba(6,182,212,0.04); border: 1px solid rgba(6,182,212,0.18); border-radius: 10px;
  padding: 14px 16px; transition: all 0.3s;
}
[data-testid="metric-container"]:hover { border-color: rgba(6,182,212,0.3); box-shadow: 0 0 15px rgba(6,182,212,0.08); }
[data-testid="stMetricLabel"] > div { color: #64748B !important; font-size:10px!important; font-weight:600!important; letter-spacing:1px!important; text-transform:uppercase!important; }
[data-testid="stMetricValue"] > div { color: #E2E8F0 !important; font-size:22px!important; font-weight:700!important; font-family:'Orbitron',sans-serif!important; }
[data-testid="stMetricDelta"] > div { font-size: 11px !important; }

/* ══ Buttons ══ */
.stButton > button {
  background: rgba(6,182,212,0.1) !important; color: #06B6D4 !important;
  border: 1px solid rgba(6,182,212,0.3) !important; border-radius: 6px !important;
  font-weight: 700 !important; letter-spacing: 1px !important;
  transition: all 0.25s !important;
}
.stButton > button:hover {
  background: rgba(6,182,212,0.18) !important; box-shadow: 0 0 15px rgba(6,182,212,0.25) !important;
  border-color: rgba(6,182,212,0.5) !important;
}

/* ══ Inputs ══ */
.stSelectbox > div > div, .stNumberInput input, .stTextInput input {
  background: rgba(6,182,212,0.05) !important; border-color: rgba(6,182,212,0.2) !important;
  color: #E2E8F0 !important; border-radius: 6px !important;
}
div[data-testid="stSlider"] label, div[data-testid="stNumberInput"] label { color: #64748B !important; font-size:11px!important; font-weight:600!important; }
.stSlider [data-baseweb="slider"] [role="slider"] { background: #06B6D4 !important; box-shadow: 0 0 8px #06B6D4 !important; }

/* ══ Table / Expander / Divider ══ */
.stDataFrame { border: 1px solid rgba(6,182,212,0.18) !important; border-radius: 8px !important; overflow: hidden; }
hr { border-color: rgba(6,182,212,0.1) !important; margin: 10px 0 !important; }
details { background: rgba(6,182,212,0.03) !important; border: 1px solid rgba(6,182,212,0.15) !important; border-radius: 8px !important; }
details summary { color: #06B6D4 !important; font-weight: 700 !important; }

/* ══ Monitor Frame ══ */
.monitor-frame {
  background: rgba(6,18,40,0.8); border-radius: 12px; border: 1px solid rgba(6,182,212,0.2);
  padding: 18px; position: relative; overflow: hidden;
  box-shadow: 0 0 30px rgba(6,182,212,0.06);
}
.monitor-frame::before {
  content: ''; position:absolute; top:0; left:0; right:0; height:1px;
  background: linear-gradient(90deg, transparent, #06B6D4, transparent);
}

/* ══ Scan line ══ */
@keyframes scanline {
  0% { top: -2%; } 100% { top: 102%; }
}

/* ══ Progress Bar (sidebar) ══ */
.sk-bar { height: 2px; background: rgba(6,182,212,0.1); border-radius: 1px; overflow: hidden; margin-top: 6px; }
.sk-fill { height: 100%; border-radius: 1px;
  background: linear-gradient(90deg, transparent, #06B6D4, #818CF8, #06B6D4, transparent);
  background-size: 200% auto; animation: sk-move 2s linear infinite; }
@keyframes sk-move { 0%{background-position:0%} 100%{background-position:200%} }

/* ══ Grid mini-cards ══ */
.mini-card {
  background: rgba(6,18,40,0.9); padding:10px; border-radius:8px;
  border:1px solid rgba(6,182,212,0.12); transition: border-color 0.3s;
}
.mini-card:hover { border-color: rgba(6,182,212,0.3); }
</style>
""", unsafe_allow_html=True)


# ── Helpers ───────────────────────────────────────────────────────────────────
def stat_bar(label: str, val: float, mn: float, mx: float, color: str, fmt=".1f") -> str:
    pct = max(0, min(100, (val - mn) / (mx - mn) * 100)) if mx != mn else 0
    return (
        f'<div class="stat-row">'
        f'<div class="stat-label"><span>{label}</span><span style="color:{color};font-weight:700">{val:{fmt}}</span></div>'
        f'<div class="stat-bar"><div class="stat-fill" style="width:{pct}%;background:{color};color:{color}"></div></div>'
        f'</div>'
    )


def _telegram_alert(msg: str):
    token   = (st.session_state.get("telegram_token", "") or os.environ.get("TELEGRAM_TOKEN", "")).strip()
    chat_id = (st.session_state.get("telegram_chat_id", "") or os.environ.get("TELEGRAM_CHAT_ID", "")).strip()
    if not token or not chat_id:
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": msg, "parse_mode": "HTML"},
            timeout=5,
        )
    except Exception:
        pass


def _market_context_str(sig: dict, price: float, signal: str) -> str:
    return (
        f"ราคา XAUUSD: ${price:,.2f} | Signal: {signal}\n"
        f"RSI: {sig['rsi']:.1f} | MACD: {sig['macd']:.4f} (Signal: {sig['macd_signal']:.4f})\n"
        f"EMA20/50: {sig['ema_fast']:.2f}/{sig['ema_slow']:.2f} | EMA200: {sig.get('ema_200', 0):.2f}\n"
        f"BB: {sig['bb_upper']:.2f}/{sig['bb_lower']:.2f} | ATR: {sig['atr']:.2f}\n"
        f"Stoch K/D: {sig.get('stoch_k', 0):.1f}/{sig.get('stoch_d', 0):.1f}"
    )


def _call_claude(system: str, user: str, messages: list | None = None, max_tokens: int = 1024) -> str:
    api_key = (st.session_state.get("anthropic_api_key", "") or os.environ.get("ANTHROPIC_API_KEY", "")).strip()
    if not api_key:
        return "❌ ยังไม่ได้ตั้ง API Key — กรอก Anthropic API Key ใน sidebar (🔑 API Keys)"
    try:
        client = anthropic.Anthropic(api_key=api_key)
        msgs = messages if messages is not None else [{"role": "user", "content": user}]
        resp = client.messages.create(
            model="claude-opus-4-8",
            max_tokens=max_tokens,
            system=system,
            messages=msgs,
        )
        return resp.content[0].text
    except Exception as e:
        return f"❌ Claude Error: {e}"


def mascot_svg(signal: str, size: int = 130) -> str:
    """AI Chief Strategist Agent — Sci-Fi Command Center design"""
    import base64 as _b64

    if signal == "BUY":
        visor_color = "#10B981"
        visor_glow  = "rgba(16,185,129,0.6)"
        eye_scan    = '#rect x="38" y="71" width="49" height="6" rx="3" fill="#10B981" opacity="0.9"/>'
        badge_fill  = "#10B981"
        badge_text  = "BUY ▲"
        chest_light = "#10B981"
        anim = "char-bounce"
    elif signal == "SELL":
        visor_color = "#F43F5E"
        visor_glow  = "rgba(244,63,94,0.6)"
        eye_scan    = '<rect x="38" y="71" width="49" height="6" rx="3" fill="#F43F5E" opacity="0.9"/>'
        badge_fill  = "#F43F5E"
        badge_text  = "SELL ▼"
        chest_light = "#F43F5E"
        anim = "char-shake"
    else:
        visor_color = "#06B6D4"
        visor_glow  = "rgba(6,182,212,0.5)"
        eye_scan    = '<rect x="38" y="71" width="49" height="6" rx="3" fill="#06B6D4" opacity="0.7"/>'
        badge_fill  = "#06B6D4"
        badge_text  = "HOLD ◆"
        chest_light = "#06B6D4"
        anim = "char-float"

    _svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 125 200">
  <defs>
    <filter id="glow"><feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
    <radialGradient id="hbg" cx="50%" cy="50%"><stop offset="0%" stop-color="#0a1e3d"/><stop offset="100%" stop-color="#050d1f"/></radialGradient>
    <radialGradient id="visor" cx="50%" cy="40%"><stop offset="0%" stop-color="{visor_color}" stop-opacity="0.4"/><stop offset="100%" stop-color="{visor_color}" stop-opacity="0.05"/></radialGradient>
  </defs>

  <!-- Base glow -->
  <ellipse cx="62" cy="196" rx="35" ry="4" fill="{visor_color}" opacity="0.15" filter="url(#glow)"/>

  <!-- Body — armored suit -->
  <rect x="24" y="116" width="77" height="76" rx="18" fill="#0a1628"/>
  <rect x="24" y="116" width="77" height="76" rx="18" fill="none" stroke="{visor_color}" stroke-width="1" opacity="0.4"/>
  <!-- Chest panel lines -->
  <line x1="62" y1="120" x2="62" y2="188" stroke="{visor_color}" stroke-width="0.5" opacity="0.3"/>
  <line x1="30" y1="145" x2="94" y2="145" stroke="{visor_color}" stroke-width="0.5" opacity="0.3"/>
  <!-- Chest core light -->
  <circle cx="62" cy="135" r="10" fill="rgba(6,18,40,0.9)" stroke="{visor_color}" stroke-width="1.5"/>
  <circle cx="62" cy="135" r="6" fill="{chest_light}" opacity="0.8" filter="url(#glow)"/>
  <circle cx="62" cy="135" r="3" fill="white" opacity="0.9"/>
  <!-- Shoulder pads -->
  <rect x="4" y="118" width="26" height="14" rx="7" fill="#0d1e36" stroke="{visor_color}" stroke-width="0.8" opacity="0.5"/>
  <rect x="95" y="118" width="26" height="14" rx="7" fill="#0d1e36" stroke="{visor_color}" stroke-width="0.8" opacity="0.5"/>
  <!-- Arm units -->
  <rect x="5" y="130" width="23" height="50" rx="11" fill="#0a1628" stroke="{visor_color}" stroke-width="0.8" opacity="0.4"/>
  <rect x="97" y="130" width="23" height="50" rx="11" fill="#0a1628" stroke="{visor_color}" stroke-width="0.8" opacity="0.4"/>
  <!-- Arm accent lines -->
  <line x1="10" y1="148" x2="24" y2="148" stroke="{visor_color}" stroke-width="0.8" opacity="0.5"/>
  <line x1="101" y1="148" x2="115" y2="148" stroke="{visor_color}" stroke-width="0.8" opacity="0.5"/>

  <!-- Head unit — helmet -->
  <rect x="16" y="28" width="93" height="90" rx="26" fill="url(#hbg)"/>
  <rect x="16" y="28" width="93" height="90" rx="26" fill="none" stroke="{visor_color}" stroke-width="1.5" opacity="0.6"/>
  <!-- Helmet top ridge -->
  <rect x="36" y="24" width="53" height="10" rx="5" fill="#0d1e36" stroke="{visor_color}" stroke-width="1" opacity="0.5"/>
  <line x1="62" y1="24" x2="62" y2="14" stroke="{visor_color}" stroke-width="1.5" opacity="0.6"/>
  <circle cx="62" cy="12" r="4" fill="{visor_color}" opacity="0.8" filter="url(#glow)"/>
  <!-- Side antenna -->
  <line x1="16" y1="58" x2="4" y2="44" stroke="{visor_color}" stroke-width="1.2" opacity="0.5"/>
  <circle cx="4" cy="44" r="3" fill="{visor_color}" opacity="0.7"/>
  <line x1="109" y1="58" x2="121" y2="44" stroke="{visor_color}" stroke-width="1.2" opacity="0.5"/>
  <circle cx="121" cy="44" r="3" fill="{visor_color}" opacity="0.7"/>

  <!-- Visor — holographic display -->
  <rect x="28" y="56" width="69" height="40" rx="12" fill="url(#visor)" stroke="{visor_color}" stroke-width="1.5"/>
  <!-- Scan line in visor -->
  {eye_scan}
  <!-- Visor data lines -->
  <line x1="34" y1="64" x2="91" y2="64" stroke="{visor_color}" stroke-width="0.5" opacity="0.4"/>
  <line x1="34" y1="84" x2="91" y2="84" stroke="{visor_color}" stroke-width="0.5" opacity="0.4"/>
  <!-- Corner brackets on visor -->
  <path d="M30 58 L30 62 L34 62" fill="none" stroke="{visor_color}" stroke-width="1.5"/>
  <path d="M95 58 L95 62 L91 62" fill="none" stroke="{visor_color}" stroke-width="1.5"/>
  <path d="M30 94 L30 90 L34 90" fill="none" stroke="{visor_color}" stroke-width="1.5"/>
  <path d="M95 94 L95 90 L91 90" fill="none" stroke="{visor_color}" stroke-width="1.5"/>

  <!-- Signal badge -->
  <rect x="72" y="8" width="48" height="18" rx="4" fill="{badge_fill}" opacity="0.15" stroke="{badge_fill}" stroke-width="1"/>
  <text x="96" y="21" font-size="9" font-weight="bold" fill="{badge_fill}" text-anchor="middle" font-family="Arial,sans-serif" letter-spacing="1">{badge_text}</text>

  <!-- Bottom chest indicators -->
  <circle cx="42" cy="165" r="4" fill="{visor_color}" opacity="0.6"/>
  <circle cx="55" cy="165" r="4" fill="{visor_color}" opacity="0.4"/>
  <circle cx="68" cy="165" r="4" fill="{visor_color}" opacity="0.2"/>
  <rect x="78" y="161" width="16" height="8" rx="3" fill="rgba(6,182,212,0.1)" stroke="{visor_color}" stroke-width="0.8" opacity="0.5"/>
</svg>"""

    _enc = _b64.b64encode(_svg.encode("utf-8")).decode("ascii")
    return (
        f'<div class="{anim}" style="display:inline-block;filter:drop-shadow(0 0 12px {visor_glow})">'
        f'<img src="data:image/svg+xml;base64,{_enc}" '
        f'width="{size}" height="{int(size * 160 / 100)}" />'
        f"</div>"
    )


def market_session() -> tuple[str, str]:
    """Returns (session_name, css_class)"""
    utc_hour = datetime.now(timezone.utc).hour
    if 0 <= utc_hour < 7:
        return "🌏 โตเกียว", "session-tokyo"
    elif 7 <= utc_hour < 12:
        return "🌍 ลอนดอน", "session-london"
    elif 12 <= utc_hour < 21:
        return "🌎 นิวยอร์ก", "session-ny"
    else:
        return "😴 ตลาดปิด", "session-off"


def sig_class(s: str) -> str:
    return {"BUY": "sig-buy", "SELL": "sig-sell"}.get(s, "sig-hold")


def agent_cards_html(signal: str, cur_price: float, rsi_val: float, atr_val: float, use_mt5: bool) -> str:
    """5 AI agent status cards for the command center header."""
    # Chief Strategist
    cs_status = ("● พร้อมตัดสินใจ", "dot-green") if signal != "HOLD" else ("● กำลังวิเคราะห์", "dot-cyan")
    cs_data   = f'<span style="color:#10B981;font-weight:700">{signal}</span>' if signal == "BUY" else (
                 f'<span style="color:#F43F5E;font-weight:700">{signal}</span>' if signal == "SELL" else
                 f'<span style="color:#06B6D4;font-weight:700">HOLD</span>')

    # Market Scanner
    ms_status = ("● กำลังสแกน", "dot-cyan")
    ms_data   = f'<span style="color:#E2E8F0">${cur_price:,.1f}</span>'

    # News Intelligence
    ni_status = ("● กำลังติดตาม", "dot-amber")
    ni_data   = f'<span style="color:#F59E0B">ฟีดข่าว</span>'

    # Risk Manager
    rm_status = ("● กำลังคำนวณ", "dot-cyan")
    rm_data   = f'<span style="color:#818CF8">ATR {atr_val:.1f}</span>'

    # Execution Agent
    ex_status = ("● เชื่อมต่อแล้ว", "dot-green") if use_mt5 else ("● รอสั่งการ", "dot-amber")
    ex_data   = f'<span style="color:#10B981">MT5 ออนไลน์</span>' if use_mt5 else '<span style="color:#64748B">MT5 ปิดอยู่</span>'

    def card(icon, name, role, status_text, dot_cls, data_html, border=""):
        return f"""
        <div class="agent-card{" " + border if border else ""}" style="flex:1;min-width:0">
          <div style="font-size:22px;margin-bottom:6px">{icon}</div>
          <div style="font-family:'Orbitron',sans-serif;font-size:9px;color:#06B6D4;font-weight:700;letter-spacing:1px;margin-bottom:2px">{name}</div>
          <div style="font-size:9px;color:#64748B;margin-bottom:8px;letter-spacing:0.5px">{role}</div>
          <div style="font-size:9px;color:#94A3B8;margin-bottom:4px">
            <span class="dot-pulse {dot_cls}" style="margin-right:4px"></span>{status_text}
          </div>
          <div style="font-size:11px;font-weight:700">{data_html}</div>
        </div>"""

    cards = (
        card("🧠", "หัวหน้านักวางแผน", "วิเคราะห์สัญญาณ",   cs_status[0], cs_status[1], cs_data, "agent-online") +
        card("📡", "สแกนตลาด",        "ติดตามราคา",         ms_status[0], ms_status[1], ms_data) +
        card("📰", "ข่าวกรอง",         "วิเคราะห์ข่าว",      ni_status[0], ni_status[1], ni_data) +
        card("🛡️", "จัดการความเสี่ยง", "ควบคุมความเสี่ยง",  rm_status[0], rm_status[1], rm_data) +
        card("⚡", "ส่งคำสั่ง",        "จัดการออเดอร์",      ex_status[0], ex_status[1], ex_data)
    )
    return f'<div style="display:flex;gap:8px;margin-bottom:12px">{cards}</div>'


# ── Cached Loaders ────────────────────────────────────────────────────────────
@st.cache_data(ttl=60, show_spinner=False)
def load_market_data(tf: str, bars: int, use_mt5: bool):
    return get_data(timeframe=tf, bars=bars, use_mt5=use_mt5)

@st.cache_data(ttl=10, show_spinner=False)
def load_price():
    return get_current_price()

@st.cache_data(ttl=300, show_spinner=False)
def load_backtest(tf, bars, risk, sl, tp):
    df = get_data(timeframe=tf, bars=bars, use_mt5=False)
    return run_backtest(df, risk_percent=risk, atr_sl_mult=sl, atr_tp_mult=tp) if not df.empty else None

@st.cache_data(ttl=300, show_spinner=False)
def load_calendar(currencies_key: str):
    return get_economic_calendar(currencies=currencies_key.split(","), min_impact="Medium")

@st.cache_data(ttl=120, show_spinner=False)
def load_multitf(use_mt5: bool):
    result = {}
    for tf, b in [("M15", 200), ("M30", 200), ("H1", 300), ("H4", 300), ("D1", 200)]:
        df = get_data(timeframe=tf, bars=b, use_mt5=use_mt5)
        result[tf] = get_latest_signal(df) if not df.empty else None
    return result


# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("""
    <div style="text-align:center;padding:16px 0 10px">
      <div style="font-family:'Orbitron',sans-serif;color:#06B6D4;font-size:13px;font-weight:900;letter-spacing:2px;text-shadow:0 0 10px rgba(6,182,212,0.5)">
        ⬡ ระบบ AI
      </div>
      <div style="color:#64748B;font-size:9px;margin-top:3px;letter-spacing:2px">ศูนย์สั่งการเทรด v4.0</div>
      <div class="sk-bar" style="margin:8px 16px 0"><div class="sk-fill"></div></div>
    </div>""", unsafe_allow_html=True)

    # Character preview in sidebar
    with st.container():
        _prev_df = get_data(timeframe="H1", bars=50, use_mt5=False)
        _prev_sig = get_latest_signal(_prev_df)["signal"] if not _prev_df.empty else "HOLD"
        st.markdown(f"""
        <div style="text-align:center;padding:4px 0 8px">
          {mascot_svg(_prev_sig, size=80)}
          <div style="font-size:9px;color:#64748B;margin-top:2px;letter-spacing:1px;font-family:'Orbitron',sans-serif">หัวหน้านักวางแผน</div>
        </div>""", unsafe_allow_html=True)

    st.markdown('<p style="color:#64748B;font-size:9px;font-weight:700;letter-spacing:1.5px;margin:0 0 6px;font-family:\'Orbitron\',sans-serif">⚙ การตั้งค่า</p>', unsafe_allow_html=True)
    timeframe   = st.selectbox("กรอบเวลา", ["M5","M15","M30","H1","H4","D1"], index=3)
    bars        = st.slider("จำนวนแท่ง", 100, 1000, 500, 50)

    st.markdown('<p style="color:#64748B;font-size:9px;font-weight:700;letter-spacing:1.5px;margin:8px 0 6px;font-family:\'Orbitron\',sans-serif">⚠ ตั้งค่าความเสี่ยง</p>', unsafe_allow_html=True)
    risk_pct    = st.slider("ความเสี่ยง (%)", 0.5, 5.0, 1.0, 0.5)
    account_bal = st.number_input("ยอดบัญชี ($)", value=config.ACCOUNT_BALANCE, step=100.0, min_value=100.0)
    atr_sl      = st.slider("SL (ATR ×)", 1.0, 3.0, 1.5, 0.1)
    atr_tp      = st.slider("TP (ATR ×)", 1.5, 5.0, 2.5, 0.1)

    st.divider()
    use_mt5      = st.toggle("🔌 เชื่อมต่อ MT5", value=False)
    auto_refresh = st.toggle("🔄 รีเฟรชอัตโนมัติ (60วิ)", value=False)
    if auto_refresh:
        import time; time.sleep(60); st.rerun()

    if st.button("⚡ รีเฟรชทันที"):
        st.cache_data.clear(); st.rerun()

    # ── Price Alert ───────────────────────────────────────────────────────────
    st.divider()
    st.markdown('<p style="color:#64748B;font-size:9px;font-weight:700;letter-spacing:1.5px;margin:0 0 6px;font-family:\'Orbitron\',sans-serif">🔔 PRICE ALERT</p>', unsafe_allow_html=True)
    alert_price = st.number_input("ราคาเป้าหมาย ($)", value=0.0, step=0.5, min_value=0.0, key="alert_price_input")
    alert_dir   = st.radio("เตือนเมื่อ", ["📈 ขึ้นถึง", "📉 ลงถึง"], horizontal=True, key="alert_dir_input")
    if st.button("🔄 รีเซ็ตการแจ้งเตือน", use_container_width=True, key="reset_alert"):
        st.session_state["alert_fired"] = False
        st.toast("รีเซ็ตการแจ้งเตือนแล้ว ✅")

    # ── API Keys ──────────────────────────────────────────────────────────────
    st.divider()
    st.markdown('<p style="color:#64748B;font-size:9px;font-weight:700;letter-spacing:1.5px;margin:0 0 6px;font-family:\'Orbitron\',sans-serif">🔑 API KEYS</p>', unsafe_allow_html=True)
    if "anthropic_api_key" not in st.session_state:
        st.session_state["anthropic_api_key"] = os.environ.get("ANTHROPIC_API_KEY", "")
    if "telegram_token" not in st.session_state:
        st.session_state["telegram_token"] = os.environ.get("TELEGRAM_TOKEN", "")
    if "telegram_chat_id" not in st.session_state:
        st.session_state["telegram_chat_id"] = os.environ.get("TELEGRAM_CHAT_ID", "")
    st.text_input("คีย์ Anthropic API", type="password", placeholder="sk-ant-api03-...",
                  key="anthropic_api_key", help="ต้องการสำหรับ AI Chat และวิเคราะห์ข่าว")
    _ak_ok = bool(st.session_state.get("anthropic_api_key", "").strip())
    st.markdown(
        f'<div style="font-size:10px;margin-top:-8px;margin-bottom:6px;color:{"#00c896" if _ak_ok else "#ff4d6d"}">'
        f'{"✅ พร้อมใช้งาน" if _ak_ok else "❌ ยังไม่ได้ตั้งค่า"}</div>',
        unsafe_allow_html=True,
    )
    with st.expander("Telegram (ไม่บังคับ)"):
        st.text_input("Bot Token", type="password", placeholder="123456:ABC-...", key="telegram_token")
        st.text_input("Chat ID", placeholder="-100xxxxxxxxx", key="telegram_chat_id")

    session_name, session_cls = market_session()
    st.markdown(f"""
    <div style="text-align:center;margin-top:10px">
      <span class="session-badge {session_cls}">{session_name}</span>
      <div style="color:#475569;font-size:9px;margin-top:6px;letter-spacing:1px">ศูนย์สั่งการ AI v4.0</div>
    </div>""", unsafe_allow_html=True)


# ── Load Data ─────────────────────────────────────────────────────────────────
with st.spinner("⚡ กำลังเริ่มต้นระบบ AI..."):
    df = load_market_data(timeframe, bars, use_mt5)

if df.empty:
    st.error("❌ โหลดข้อมูลไม่ได้ — ตรวจสอบการเชื่อมต่ออินเทอร์เน็ต")
    st.stop()

df_sig     = generate_signals(df)
latest     = get_latest_signal(df)
price_data = load_price()
cur_price  = price_data.get("bid", latest["close"])
atr_val    = latest["atr"]
signal     = latest["signal"]
rsi_val    = latest["rsi"]

SIG_COLOR = {"BUY": "#10B981", "SELL": "#F43F5E", "HOLD": "#06B6D4"}
sig_color = SIG_COLOR[signal]

# ── Price Alert Check ─────────────────────────────────────────────────────────
_ap = st.session_state.get("alert_price_input", 0.0)
if _ap > 0 and not st.session_state.get("alert_fired", False):
    _ad = st.session_state.get("alert_dir_input", "📈 ขึ้นถึง")
    if "ขึ้น" in _ad and cur_price >= _ap:
        st.toast(f"🔔 PRICE ALERT! XAUUSD ขึ้นถึง ${_ap:,.2f}", icon="🔔")
        _telegram_alert(f"🔔 <b>Price Alert!</b>\nXAUUSD ขึ้นถึง ${_ap:,.2f}\nราคาปัจจุบัน: ${cur_price:,.2f}")
        st.session_state["alert_fired"] = True
    elif "ลง" in _ad and cur_price <= _ap:
        st.toast(f"🔔 PRICE ALERT! XAUUSD ลงถึง ${_ap:,.2f}", icon="🔔")
        _telegram_alert(f"🔔 <b>Price Alert!</b>\nXAUUSD ลงถึง ${_ap:,.2f}\nราคาปัจจุบัน: ${cur_price:,.2f}")
        st.session_state["alert_fired"] = True

# ── Header ────────────────────────────────────────────────────────────────────
now_str = datetime.now().strftime("%d/%m/%Y  %H:%M")
spread = round(price_data.get("ask", cur_price) - cur_price, 2)
ema_up = latest["ema_fast"] > latest["ema_slow"]
trend_color = "#10B981" if ema_up else "#EF4444"
trend_bg    = "#ECFDF5" if ema_up else "#FFF1F2"

# Command Center header bar
st.markdown(f"""
<div style="background:rgba(6,18,40,0.9);border:1px solid rgba(6,182,212,0.2);border-radius:10px;
            padding:10px 20px;margin-bottom:10px;display:flex;align-items:center;gap:16px;
            box-shadow:0 0 30px rgba(6,182,212,0.06);">
  <div style="width:8px;height:8px;border-radius:50%;background:#10B981;box-shadow:0 0 8px #10B981;flex-shrink:0"></div>
  <div>
    <div style="font-family:'Orbitron',sans-serif;font-size:14px;font-weight:900;color:#06B6D4;
                letter-spacing:3px;text-shadow:0 0 12px rgba(6,182,212,0.5)">
      ศูนย์สั่งการเทรดอัจฉริยะ AI
    </div>
    <div style="font-size:9px;color:#475569;margin-top:2px;letter-spacing:2px">XAUUSD · ทองคำฟิวเจอร์ส · ระบบหลายตัวแทน AI</div>
  </div>
  <div style="margin-left:auto;display:flex;align-items:center;gap:12px">
    <span style="background:rgba({("16,185,129" if ema_up else "244,63,94")},0.1);
                 color:{trend_color};font-size:9px;font-weight:700;font-family:'Orbitron',sans-serif;
                 padding:4px 10px;border-radius:4px;border:1px solid {trend_color};letter-spacing:1px">
      {"▲ แนวโน้มขึ้น" if ema_up else "▼ แนวโน้มลง"}
    </span>
    <span style="color:#475569;font-size:9px;font-family:'Orbitron',sans-serif;letter-spacing:1px">⏱ {now_str}</span>
  </div>
</div>""", unsafe_allow_html=True)

# Agent cards row
st.markdown(agent_cards_html(signal, cur_price, rsi_val, atr_val, use_mt5), unsafe_allow_html=True)

col_char, col_info, col_sig = st.columns([1, 3, 1.2])

with col_char:
    bubble_text = {
        "BUY":  "ยืนยันสัญญาณ — เปิดสถานะซื้อ",
        "SELL": "แจ้งเตือน — รูปแบบขาลง",
        "HOLD": "สแกน — รอสัญญาณยืนยัน",
    }[signal]
    st.markdown(f"""
    <div style="text-align:center">
      <div class="bubble" style="margin-bottom:8px;text-align:left;font-family:'Sarabun',sans-serif;font-size:12px;color:{sig_color}">{bubble_text}</div>
      {mascot_svg(signal, size=110)}
      <div style="font-family:'Sarabun',sans-serif;font-size:9px;color:#475569;margin-top:6px;letter-spacing:0.5px">หัวหน้านักวางแผน · ออนไลน์</div>
    </div>""", unsafe_allow_html=True)

with col_info:
    price_change = latest["close"] - df_sig["close"].iloc[-2] if len(df_sig) >= 2 else 0
    price_arrow = "▲" if price_change >= 0 else "▼"
    price_chg_color = "#10B981" if price_change >= 0 else "#EF4444"
    _hbars = (
        stat_bar("RSI(14)", rsi_val, 0, 100, "#8B5CF6") +
        stat_bar("ความผันผวน ATR", atr_val, 0, atr_val * 3, "#F59E0B") +
        stat_bar("ความแข็งแกร่งสัญญาณ", latest["strength"] * 100, 0, 100, sig_color)
    )
    st.markdown(
        f'<div class="gpanel monitor-frame" style="height:100%">'
        f'<div style="font-family:\'Orbitron\',sans-serif;font-size:9px;font-weight:700;color:#06B6D4;letter-spacing:2px;margin-bottom:8px">'
        f'📡 XAUUSD · ราคาสด</div>'
        f'<div style="display:flex;align-items:baseline;gap:10px;margin-bottom:8px">'
        f'<span style="color:#E2E8F0;font-size:36px;font-weight:700;font-family:\'Orbitron\',sans-serif;text-shadow:0 0 20px rgba(6,182,212,0.3)">${cur_price:,.2f}</span>'
        f'<span style="color:{price_chg_color};font-size:14px;font-weight:700;font-family:\'Rajdhani\',sans-serif">{price_arrow} {abs(price_change):.2f}</span>'
        f'<span style="color:#334155;font-size:10px">สเปรด {spread:.2f}</span>'
        f'</div>'
        f'<div style="display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-bottom:12px">'
        f'<span style="color:#475569;font-size:9px;font-family:\'Orbitron\',sans-serif;letter-spacing:1px">{timeframe} · {bars} แท่ง</span>'
        f'</div>'
        f'{_hbars}'
        f'</div>',
        unsafe_allow_html=True,
    )

with col_sig:
    rsi_label = "ซื้อมากเกิน 🔴" if rsi_val > 70 else ("ขายมากเกิน 🟢" if rsi_val < 30 else "ปกติ ⚪")
    macd_bull_bear = "ขาขึ้น" if latest["macd"] > latest["macd_signal"] else "ขาลง"
    macd_col = "#10B981" if latest["macd"] > latest["macd_signal"] else "#EF4444"
    ema200_pos = "เหนือ" if cur_price > latest.get("ema_200", cur_price) else "ใต้"
    st.markdown(
        f'<div class="gpanel" style="text-align:center;height:100%;">'
        f'<div style="color:#475569;font-size:9px;font-weight:700;letter-spacing:1px;margin-bottom:10px;font-family:\'Sarabun\',sans-serif">ฉันทามติ AI</div>'
        f'<div class="sig-badge {sig_class(signal)}">{signal}</div>'
        f'<div style="margin-top:12px">'
        f'<div style="color:#475569;font-size:9px;margin-bottom:4px;letter-spacing:0.5px;font-family:\'Sarabun\',sans-serif">ความเชื่อมั่น</div>'
        f'<div style="color:{sig_color};font-size:28px;font-weight:700;font-family:\'Orbitron\',sans-serif;text-shadow:0 0 15px {sig_color}40">{latest["strength"]*100:.0f}%</div>'
        f'</div>'
        f'<div style="margin-top:12px;text-align:left">'
        f'<div style="color:#475569;font-size:9px;margin-bottom:6px;font-weight:700;font-family:\'Sarabun\',sans-serif">ตัวชี้วัด</div>'
        f'<div style="font-size:11px;color:#64748B;margin-bottom:3px;font-family:\'Sarabun\',sans-serif">RSI <b style="color:#818CF8">{rsi_val:.1f}</b> · {rsi_label}</div>'
        f'<div style="font-size:11px;color:#64748B;margin-bottom:3px;font-family:\'Sarabun\',sans-serif">MACD <b style="color:{macd_col}">{macd_bull_bear}</b></div>'
        f'<div style="font-size:11px;color:#64748B;margin-bottom:3px;font-family:\'Sarabun\',sans-serif">Stoch K <b style="color:#06B6D4">{latest.get("stoch_k",0):.1f}</b></div>'
        f'<div style="font-size:11px;color:#64748B;font-family:\'Sarabun\',sans-serif">EMA200 <b style="color:{trend_color}">{ema200_pos}</b></div>'
        f'</div></div>',
        unsafe_allow_html=True,
    )

st.markdown("<div style='margin:6px 0'></div>", unsafe_allow_html=True)

# ── Tabs ──────────────────────────────────────────────────────────────────────
tab_tv, tab_chart, tab_backtest, tab_multitf, tab_account, tab_chat, tab_news, tab_cal = st.tabs([
    "📺  กราฟ TradingView",
    "📊  กราฟ & สัญญาณ",
    "🔬  ทดสอบกลยุทธ์",
    "📡  หลายกรอบเวลา",
    "💼  บัญชี MT5",
    "💬  AI แชท",
    "📰  ข่าว & ความรู้สึกตลาด",
    "📅  ปฏิทินเศรษฐกิจ",
])


# ════════════════════════════════════════════════════════════════════════════════
# TAB 1 : CHART
# ════════════════════════════════════════════════════════════════════════════════
with tab_chart:
    _sg1, _sg2 = st.columns([1, 1], gap="medium")

    with _sg1:
        st.markdown(
            '<div style="font-family:\'Sarabun\',sans-serif;color:#06B6D4;font-size:13px;'
            'font-weight:700;margin-bottom:10px">📊 การวิเคราะห์ตัวชี้วัด</div>',
            unsafe_allow_html=True,
        )
        _rsi_c     = "#ff4d6d" if rsi_val > 70 else ("#00c896" if rsi_val < 30 else "#a78bfa")
        _mh        = latest["macd"] - latest["macd_signal"]
        _bbr       = latest["bb_upper"] - latest["bb_lower"]
        _bbp       = (latest["close"] - latest["bb_lower"]) / _bbr * 100 if _bbr > 0 else 50
        _sk        = float(latest.get("stoch_k", 50))
        _ec        = "#00c896" if latest["ema_fast"] > latest["ema_slow"] else "#ff4d6d"
        _et        = "ขาขึ้น ▲" if latest["ema_fast"] > latest["ema_slow"] else "ขาลง ▼"
        _e2c       = "#00c896" if latest["close"] > latest.get("ema_200", 0) else "#ff4d6d"
        _e2t       = "เหนือ ▲" if latest["close"] > latest.get("ema_200", 0) else "ใต้ ▼"
        _mc        = "#00c896" if _mh > 0 else "#ff4d6d"
        _mt        = "ขาขึ้น ▲" if _mh > 0 else "ขาลง ▼"
        _rsc       = "#ff4d6d" if rsi_val > 70 else ("#00c896" if rsi_val < 30 else "#f5c518")
        _rst       = "ซื้อมากเกิน" if rsi_val > 70 else ("ขายมากเกิน" if rsi_val < 30 else "เป็นกลาง")
        _bars_html = (stat_bar("RSI(14)", rsi_val, 0, 100, _rsi_c) +
                      stat_bar("Stoch K", _sk, 0, 100, "#38bdf8") +
                      stat_bar("ตำแหน่ง BB %", _bbp, 0, 100, "#60a5fa") +
                      stat_bar("ความแข็งแกร่งสัญญาณ", latest["strength"] * 100, 0, 100, sig_color))
        _grid_html = (
            f'<div style="margin-top:12px;display:grid;grid-template-columns:1fr 1fr;gap:6px">'
            f'<div class="mini-card">'
            f'<div style="color:#475569;font-size:9px;font-weight:700;font-family:\'Sarabun\',sans-serif">EMA {config.EMA_FAST}/{config.EMA_SLOW}</div>'
            f'<div style="color:{_ec};font-size:13px;font-weight:700;font-family:\'Sarabun\',sans-serif">{_et}</div>'
            f'<div style="color:#334155;font-size:9px">{latest["ema_fast"]:.1f} / {latest["ema_slow"]:.1f}</div></div>'
            f'<div class="mini-card">'
            f'<div style="color:#475569;font-size:9px;font-weight:700;font-family:\'Sarabun\',sans-serif">EMA 200</div>'
            f'<div style="color:{_e2c};font-size:13px;font-weight:700;font-family:\'Sarabun\',sans-serif">{_e2t}</div>'
            f'<div style="color:#334155;font-size:9px">{latest.get("ema_200", 0):.1f}</div></div>'
            f'<div class="mini-card">'
            f'<div style="color:#475569;font-size:9px;font-weight:700;font-family:\'Sarabun\',sans-serif">MACD</div>'
            f'<div style="color:{_mc};font-size:13px;font-weight:700;font-family:\'Sarabun\',sans-serif">{_mt}</div>'
            f'<div style="color:#334155;font-size:9px">Hist {_mh:.4f}</div></div>'
            f'<div class="mini-card">'
            f'<div style="color:#475569;font-size:9px;font-weight:700;font-family:\'Sarabun\',sans-serif">สถานะ RSI</div>'
            f'<div style="color:{_rsc};font-size:13px;font-weight:700;font-family:\'Sarabun\',sans-serif">{_rst}</div>'
            f'<div style="color:#334155;font-size:9px">{rsi_val:.1f}</div></div>'
            f'</div>'
        )
        st.markdown(
            f'<div class="gpanel">{_bars_html}{_grid_html}</div>',
            unsafe_allow_html=True,
        )

    with _sg2:
        st.markdown(
            '<div style="font-family:\'Sarabun\',sans-serif;color:#06B6D4;font-size:13px;'
            'font-weight:700;margin-bottom:10px">📋 ประวัติสัญญาณ</div>',
            unsafe_allow_html=True,
        )
        _hcols   = [c for c in ["signal_label", "close", "rsi", "signal_strength"] if c in df_sig.columns]
        _hist_df = df_sig[df_sig["signal"] != 0][_hcols].tail(20).copy()
        _hist_df.index = _hist_df.index.strftime("%d/%m %H:%M")
        _hist_df = _hist_df.rename(columns={
            "signal_label": "สัญญาณ", "close": "ราคา", "rsi": "RSI", "signal_strength": "ความแข็ง",
        })
        if "ราคา" in _hist_df.columns:
            _hist_df["ราคา"] = _hist_df["ราคา"].map("${:,.2f}".format)
        if "RSI" in _hist_df.columns:
            _hist_df["RSI"] = _hist_df["RSI"].round(1)
        if "ความแข็ง" in _hist_df.columns:
            _hist_df["ความแข็ง"] = (_hist_df["ความแข็ง"] * 100).round(0).astype(int).astype(str) + "%"
        if not _hist_df.empty:
            st.dataframe(
                _hist_df.style.map(
                    lambda v: "color:#00c896;font-weight:bold" if v == "BUY"
                    else ("color:#ff4d6d;font-weight:bold" if v == "SELL" else ""),
                    subset=["สัญญาณ"],
                ),
                use_container_width=True, height=420,
            )
        else:
            st.info("ยังไม่มี Signal ใน period นี้")

    _exp_cols = ["open", "high", "low", "close", "volume", "rsi", "macd", "macd_sl",
                 "ema_fast", "ema_slow", "ema_200", "bb_upper", "bb_lower", "atr",
                 "stoch_k", "stoch_d", "signal_label", "signal_strength"]
    _exp_df = df_sig[[c for c in _exp_cols if c in df_sig.columns]].copy()
    st.download_button("📥 ดาวน์โหลดข้อมูล CSV", _exp_df.to_csv(),
                       f"xauusd_{timeframe}.csv", "text/csv")

    with st.expander("📋 ตัวชี้วัดทั้งหมด", expanded=False):
        ind_data = [
            ("ราคาปิด",        f"${latest['close']:,.2f}"),
            ("RSI(14)",        f"{rsi_val:.2f}"),
            ("MACD",           f"{latest['macd']:.4f}"),
            ("สัญญาณ MACD",    f"{latest['macd_signal']:.4f}"),
            ("Histogram MACD", f"{latest['macd'] - latest['macd_signal']:.4f}"),
            (f"EMA{config.EMA_FAST}", f"${latest['ema_fast']:,.2f}"),
            (f"EMA{config.EMA_SLOW}", f"${latest['ema_slow']:,.2f}"),
            ("EMA200",         f"${latest.get('ema_200', 0):,.2f}"),
            ("BB บน",          f"${latest['bb_upper']:,.2f}"),
            ("BB ล่าง",        f"${latest['bb_lower']:,.2f}"),
            ("ATR(14)",        f"${atr_val:,.2f}"),
            ("Stoch K",        f"{latest.get('stoch_k', 0):.2f}"),
            ("Stoch D",        f"{latest.get('stoch_d', 0):.2f}"),
            ("สัญญาณ",         latest["signal"]),
            ("ความแข็งแกร่ง", f"{latest['strength']*100:.0f}%"),
        ]
        st.dataframe(
            pd.DataFrame(ind_data, columns=["ตัวชี้วัด", "ค่า"]),
            use_container_width=True, hide_index=True,
        )



# ════════════════════════════════════════════════════════════════════════════════
# TAB 3 : BACKTEST
# ════════════════════════════════════════════════════════════════════════════════
with tab_backtest:
    st.markdown("""
    <div style="font-family:'Sarabun',sans-serif;color:#06B6D4;font-size:16px;font-weight:700;
                margin-bottom:4px">🔬 ผลทดสอบกลยุทธ์</div>
    <div style="color:#334155;font-size:11px;margin-bottom:12px">ทดสอบกลยุทธ์กับข้อมูลในอดีต</div>
    """, unsafe_allow_html=True)

    bc1, bc2, bc3, bc4 = st.columns(4)
    bt_risk = bc1.slider("ความเสี่ยง %",    0.5, 3.0, 1.0, 0.5, key="bt_r")
    bt_sl   = bc2.slider("SL (ATR ×)",      1.0, 3.0, 1.5, 0.1, key="bt_s")
    bt_tp   = bc3.slider("TP (ATR ×)",      1.5, 5.0, 2.5, 0.1, key="bt_t")
    run_bt  = bc4.button("▶ เริ่มทดสอบ",   use_container_width=True)

    if run_bt:
        with st.spinner("⚔️ กำลังทดสอบกลยุทธ์..."):
            result = load_backtest(timeframe, bars, bt_risk, bt_sl, bt_tp)
        if result is None:
            st.error("โหลดข้อมูลไม่ได้")
        elif result["total_trades"] == 0:
            st.warning("ไม่มี trade — ลองเพิ่มแท่งเทียนหรือเปลี่ยน timeframe")
        else:
            st.session_state["bt_result"] = result

    if "bt_result" in st.session_state:
        r = st.session_state["bt_result"]
        profit_c = "#00c896" if r["net_profit"] >= 0 else "#ff4d6d"

        st.markdown(f"""
        <div style="display:grid;grid-template-columns:repeat(5,1fr);gap:8px;margin-bottom:16px">
          <div class="gpanel" style="text-align:center">
            <div style="color:#475569;font-size:10px;font-weight:700">เทรดทั้งหมด</div>
            <div style="color:#94A3B8;font-size:20px;font-weight:800">{r['total_trades']}</div>
          </div>
          <div class="gpanel" style="text-align:center">
            <div style="color:#475569;font-size:10px;font-weight:700">อัตราชนะ</div>
            <div style="color:#06B6D4;font-size:20px;font-weight:800">{r['win_rate']}%</div>
          </div>
          <div class="gpanel" style="text-align:center">
            <div style="color:#475569;font-size:10px;font-weight:700">กำไรสุทธิ</div>
            <div style="color:{profit_c};font-size:20px;font-weight:800">${r['net_profit']:,.0f}</div>
          </div>
          <div class="gpanel" style="text-align:center">
            <div style="color:#475569;font-size:10px;font-weight:700">ปัจจัยกำไร</div>
            <div style="color:#38bdf8;font-size:20px;font-weight:800">{r['profit_factor']}</div>
          </div>
          <div class="gpanel" style="text-align:center">
            <div style="color:#475569;font-size:10px;font-weight:700">DD สูงสุด</div>
            <div style="color:#ff4d6d;font-size:20px;font-weight:800">{r['max_drawdown']}%</div>
          </div>
        </div>""", unsafe_allow_html=True)

        eq_fig = go.Figure(go.Scatter(
            x=r["equity_curve"].index, y=r["equity_curve"].values,
            fill="tozeroy", fillcolor="rgba(0,200,150,0.06)",
            line=dict(color="#00c896", width=2),
            hovertemplate="$%{y:,.2f}<extra></extra>",
        ))
        eq_fig.add_hline(y=r["equity_curve"].values[0],
                         line_dash="dot", line_color="rgba(255,255,255,0.1)")
        eq_fig.update_layout(
            height=220, template="plotly_dark",
            paper_bgcolor="#060a12", plot_bgcolor="#0b1220",
            margin=dict(l=4, r=4, t=4, b=4), showlegend=False,
            xaxis=dict(gridcolor="#0d1520"),
            yaxis=dict(gridcolor="#0d1520", tickformat="$,.0f"),
        )

        wl_fig = go.Figure(go.Bar(
            x=["ชนะ 🏆", "แพ้ 💀"],
            y=[r["win_trades"], r["loss_trades"]],
            marker_color=["#00c896", "#ff4d6d"],
            text=[r["win_trades"], r["loss_trades"]],
            textposition="auto", textfont=dict(color="white"),
        ))
        wl_fig.update_layout(
            height=220, template="plotly_dark",
            paper_bgcolor="#060a12", plot_bgcolor="#0b1220",
            margin=dict(l=4, r=4, t=4, b=4), showlegend=False,
        )

        col_eq, col_wl = st.columns([3, 1])
        col_eq.markdown("**📈 เส้นทุน**")
        col_eq.plotly_chart(eq_fig, use_container_width=True, config=MINI_CONFIG)
        col_wl.markdown("**🏆 ชนะ/แพ้**")
        col_wl.plotly_chart(wl_fig, use_container_width=True, config=MINI_CONFIG)

        if not r["trades"].empty:
            st.markdown("**📋 20 เทรดล่าสุด**")
            trades_show = r["trades"].tail(20).copy()
            if "pnl" in trades_show.columns:
                st.dataframe(
                    trades_show.style.map(
                        lambda v: f"color:{'#00c896' if v > 0 else '#ff4d6d'}", subset=["pnl"]
                    ), use_container_width=True, hide_index=True)
            st.download_button("📥 ดาวน์โหลดผลลัพธ์ทั้งหมด CSV", r["trades"].to_csv(index=False),
                               "backtest_trades.csv", "text/csv")


# ════════════════════════════════════════════════════════════════════════════════
# TAB 4 : MULTI-TIMEFRAME (NEW)
# ════════════════════════════════════════════════════════════════════════════════
with tab_multitf:
    st.markdown("""
    <div style="font-family:'Sarabun',sans-serif;color:#06B6D4;font-size:16px;font-weight:700;
                margin-bottom:4px">📡 เรดาร์หลายกรอบเวลา</div>
    <div style="color:#334155;font-size:11px;margin-bottom:12px">วิเคราะห์สัญญาณพร้อมกันทุกกรอบเวลา</div>
    """, unsafe_allow_html=True)

    with st.spinner("📡 สแกน Multi-Timeframe..."):
        mtf = load_multitf(use_mt5)

    # Overall consensus
    all_signals = [v["signal"] for v in mtf.values() if v]
    buy_count  = all_signals.count("BUY")
    sell_count = all_signals.count("SELL")
    hold_count = all_signals.count("HOLD")
    total = len(all_signals) or 1
    consensus = "BUY" if buy_count > sell_count and buy_count >= 3 else \
                "SELL" if sell_count > buy_count and sell_count >= 3 else "HOLD"
    cons_color = SIG_COLOR[consensus]

    st.markdown(f"""
    <div class="gpanel" style="text-align:center;margin-bottom:12px">
      <div style="color:#334155;font-size:12px;font-weight:700;margin-bottom:8px;font-family:'Sarabun',sans-serif">ฉันทามติโดยรวม</div>
      <div class="sig-badge {sig_class(consensus)}" style="font-size:22px;padding:8px 24px">{consensus}</div>
      <div style="margin-top:10px;display:flex;justify-content:center;gap:24px">
        <span style="color:#00c896;font-size:13px;font-weight:700">ซื้อ: {buy_count}/{total}</span>
        <span style="color:#ff4d6d;font-size:13px;font-weight:700">ขาย: {sell_count}/{total}</span>
        <span style="color:#06B6D4;font-size:13px;font-weight:700">รอ: {hold_count}/{total}</span>
      </div>
    </div>""", unsafe_allow_html=True)

    # Per-TF panels
    tf_cols = st.columns(5)
    for i, (tf_name, data) in enumerate(mtf.items()):
        with tf_cols[i]:
            if data is None:
                st.markdown(f"""
                <div class="gpanel" style="text-align:center;min-height:200px">
                  <div style="color:#c8900a;font-size:12px;font-weight:700">{tf_name}</div>
                  <div style="color:#334155;font-size:11px;margin-top:8px">ไม่มีข้อมูล</div>
                </div>""", unsafe_allow_html=True)
                continue
            s = data["signal"]
            sc = SIG_COLOR[s]
            strength = data["strength"] * 100
            rsi_v = data["rsi"]
            rsi_c = "#ff4d6d" if rsi_v > 70 else ("#00c896" if rsi_v < 30 else "#a78bfa")
            macd_bull2 = data["macd"] > data["macd_signal"]
            macd_c = "#00c896" if macd_bull2 else "#ff4d6d"
            ema_up2 = data["ema_fast"] > data["ema_slow"]
            ema_c = "#00c896" if ema_up2 else "#ff4d6d"
            trend_filter = data["close"] > data.get("ema_200", data["close"])
            tf_c = "#00c896" if trend_filter else "#ff4d6d"
            stk = data.get("stoch_k", 50)
            stk_c = "#ff4d6d" if stk > 75 else ("#00c896" if stk < 25 else "#38bdf8")

            st.markdown(f"""
            <div class="gpanel" style="text-align:center">
              <div style="font-family:'Orbitron',sans-serif;color:#c8900a;font-size:13px;font-weight:700;margin-bottom:8px">{tf_name}</div>
              <div class="sig-badge {sig_class(s)}" style="font-size:13px;padding:3px 12px">{s}</div>
              <div style="margin-top:10px">
                {stat_bar("ความแข็ง", strength, 0, 100, sc)}
                {stat_bar("RSI", rsi_v, 0, 100, rsi_c)}
                {stat_bar("Stoch K", stk, 0, 100, stk_c)}
              </div>
              <div style="margin-top:10px;text-align:left;font-size:10px">
                <div style="color:#334155;margin:2px 0">MACD: <b style="color:{macd_c}">{'↑' if macd_bull2 else '↓'}</b></div>
                <div style="color:#334155;margin:2px 0">EMA: <b style="color:{ema_c}">{'ขาขึ้น' if ema_up2 else 'ขาลง'}</b></div>
                <div style="color:#334155;margin:2px 0">EMA200: <b style="color:{tf_c}">{'↑' if trend_filter else '↓'}</b></div>
                <div style="color:#334155;margin:2px 0">Stoch: <b style="color:{stk_c}">{stk:.0f}</b></div>
              </div>
            </div>""", unsafe_allow_html=True)

    # Heatmap style summary
    st.markdown("<div style='margin-top:12px'></div>", unsafe_allow_html=True)
    heat_cols = st.columns(len(mtf))
    indicators_to_show = ["RSI", "MACD", "EMA", "Stoch", "BB"]
    for i, (tf_name, data) in enumerate(mtf.items()):
        with heat_cols[i]:
            if not data:
                continue
            cells = []
            # RSI
            rsi_v = data["rsi"]
            cells.append(("RSI", "#00c896" if rsi_v < 40 else ("#ff4d6d" if rsi_v > 60 else "#f5c518")))
            # MACD
            cells.append(("MACD", "#00c896" if data["macd"] > data["macd_signal"] else "#ff4d6d"))
            # EMA trend
            cells.append(("EMA", "#00c896" if data["ema_fast"] > data["ema_slow"] else "#ff4d6d"))
            # Stochastic
            stk2 = data.get("stoch_k", 50)
            cells.append(("STOCH", "#00c896" if stk2 < 30 else ("#ff4d6d" if stk2 > 70 else "#f5c518")))
            # BB position
            close_v = data["close"]
            bb_pos = (close_v - data["bb_lower"]) / max(data["bb_upper"] - data["bb_lower"], 0.01)
            cells.append(("BB%", "#00c896" if bb_pos < 0.2 else ("#ff4d6d" if bb_pos > 0.8 else "#f5c518")))

            heat_html = "".join([
                f'<div style="background:{c}22;border:1px solid {c}44;border-radius:3px;'
                f'padding:3px 6px;font-size:10px;color:{c};font-weight:700;text-align:center;margin:2px">'
                f'{n}</div>' for n, c in cells])
            st.markdown(f"""
            <div style="background:#060d1a;border:1px solid rgba(6,182,212,0.15);border-radius:6px;padding:8px">
              <div style="font-size:10px;color:#475569;font-weight:700;text-align:center;margin-bottom:4px">{tf_name}</div>
              {heat_html}
            </div>""", unsafe_allow_html=True)


# ════════════════════════════════════════════════════════════════════════════════
# TAB 5 : MT5 ACCOUNT
# ════════════════════════════════════════════════════════════════════════════════
with tab_account:
    st.markdown("""
    <div style="font-family:'Sarabun',sans-serif;color:#06B6D4;font-size:16px;font-weight:700;
                margin-bottom:12px">💼 สถานะบัญชี MT5</div>
    """, unsafe_allow_html=True)

    if not use_mt5:
        st.markdown("""
        <div class="gpanel" style="text-align:center;padding:30px">
          <div style="font-size:40px;margin-bottom:8px">🔌</div>
          <div style="color:#c8900a;font-size:14px;font-weight:700">เปิด MT5 Toggle ในแถบซ้ายก่อน</div>
        </div>""", unsafe_allow_html=True)
    else:
        acc = get_account_info()
        if not acc:
            st.error("เชื่อมต่อ MT5 ไม่ได้ — ตรวจสอบว่า MT5 เปิดอยู่")
        else:
            profit_c = "#00c896" if acc.get("profit", 0) >= 0 else "#ff4d6d"
            a1, a2, a3, a4 = st.columns(4)
            a1.metric("💰 Balance",     f"${acc.get('balance',0):,.2f}")
            a2.metric("📊 Equity",      f"${acc.get('equity',0):,.2f}")
            a3.metric("📈 Float P&L",   f"${acc.get('profit',0):,.2f}",
                      delta_color="normal" if acc.get("profit",0)>=0 else "inverse")
            a4.metric("🆓 Free Margin", f"${acc.get('free_margin',0):,.2f}")

            st.divider()
            st.markdown("#### ออเดอร์ที่เปิดอยู่")
            positions = get_open_positions()
            if positions:
                pos_df = pd.DataFrame(positions)
                cols_ok = [c for c in ["ticket","type","volume","price_open","sl","tp","profit"]
                           if c in pos_df.columns]
                if "profit" in pos_df.columns:
                    st.dataframe(
                        pos_df[cols_ok].style.map(
                            lambda v: f"color:{'#00c896' if v > 0 else '#ff4d6d'}", subset=["profit"]
                        ), use_container_width=True, hide_index=True)
                else:
                    st.dataframe(pos_df[cols_ok], use_container_width=True, hide_index=True)
            else:
                st.markdown("""
                <div style="text-align:center;padding:20px;color:#1e2d3d">
                  <div style="font-size:30px">😴</div>
                  <div>ไม่มีออเดอร์ที่เปิดอยู่</div>
                </div>""", unsafe_allow_html=True)


# ════════════════════════════════════════════════════════════════════════════════
# TAB 6 : AI CHAT
# ════════════════════════════════════════════════════════════════════════════════
with tab_chat:
    st.markdown("""
    <div style="font-family:'Sarabun',sans-serif;color:#06B6D4;font-size:16px;font-weight:700;
                margin-bottom:4px">💬 นักวิเคราะห์ตลาด AI</div>
    <div style="color:#334155;font-size:11px;margin-bottom:12px">
      ถาม Claude AI เกี่ยวกับตลาดทองคำ — ใช้ข้อมูลตลาดปัจจุบันเป็นบริบทอัตโนมัติ
    </div>
    """, unsafe_allow_html=True)

    _mctx = _market_context_str(latest, cur_price, signal)
    _chat_sys = (
        "คุณคือผู้เชี่ยวชาญการเทรดทองคำ (XAUUSD) ตอบเป็นภาษาไทย กระชับ ตรงประเด็น "
        "ให้ข้อมูลที่เป็นประโยชน์ต่อการตัดสินใจเทรด\n\nข้อมูลตลาดปัจจุบัน:\n" + _mctx
    )

    _c_res, _c_ctx = st.columns([1, 3])
    with _c_res:
        if st.button("🗑️ ล้างประวัติแชท", use_container_width=True, key="clear_chat"):
            st.session_state["chat_history"] = []
            st.rerun()
    with _c_ctx:
        with st.expander("📊 ข้อมูลตลาดที่ส่งให้ Claude", expanded=False):
            st.code(_mctx, language=None)

    st.divider()

    if "chat_history" not in st.session_state:
        st.session_state["chat_history"] = []

    for _m in st.session_state["chat_history"]:
        with st.chat_message(_m["role"], avatar="🧑" if _m["role"] == "user" else "🤖"):
            st.markdown(_m["content"])

    if _prompt := st.chat_input("ถามเกี่ยวกับตลาดทอง เช่น 'ตอนนี้ควรซื้อหรือขาย?' หรือ 'RSI บอกอะไร?'"):
        st.session_state["chat_history"].append({"role": "user", "content": _prompt})
        with st.chat_message("user", avatar="🧑"):
            st.markdown(_prompt)

        _api_msgs = [{"role": m["role"], "content": m["content"]}
                     for m in st.session_state["chat_history"]]
        with st.chat_message("assistant", avatar="🤖"):
            with st.spinner("🤖 Claude กำลังวิเคราะห์..."):
                _reply = _call_claude(_chat_sys, _prompt, messages=_api_msgs)
            st.markdown(_reply)
        st.session_state["chat_history"].append({"role": "assistant", "content": _reply})


# ════════════════════════════════════════════════════════════════════════════════
# TAB 7 : NEWS & SENTIMENT
# ════════════════════════════════════════════════════════════════════════════════
with tab_news:
    st.markdown("""
    <div style="font-family:'Sarabun',sans-serif;color:#06B6D4;font-size:16px;font-weight:700;
                margin-bottom:4px">📰 ข่าวทองคำ & ความรู้สึกตลาด</div>
    <div style="color:#334155;font-size:11px;margin-bottom:12px">
      ข่าวทองคำล่าสุด + วิเคราะห์ความรู้สึกตลาดด้วย Claude AI
    </div>
    """, unsafe_allow_html=True)

    with st.spinner("📡 กำลังดึงข่าว..."):
        _news_list = get_gold_news(12)

    if not _news_list:
        st.warning("ไม่สามารถดึงข่าวได้ — ตรวจสอบการเชื่อมต่ออินเทอร์เน็ต")
    else:
        _nc1, _nc2 = st.columns([3, 2])

        with _nc1:
            st.markdown(f"**{len(_news_list)} ข่าวล่าสุด**")
            for _ni in _news_list:
                _href = f'href="{_ni["link"]}" target="_blank"' if _ni["link"] else ""
                _t_html = (
                    f'<a {_href} style="color:#94A3B8;text-decoration:none;font-weight:600">'
                    f'{_ni["title"]}</a>'
                )
                _s_html = (
                    f'<div style="color:#475569;font-size:11px;margin-top:3px">{_ni["summary"]}</div>'
                    if _ni["summary"] else ""
                )
                st.markdown(f"""
                <div class="gpanel" style="padding:10px 14px;margin-bottom:6px">
                  <div style="font-size:13px">{_t_html}</div>
                  {_s_html}
                  <div style="color:#334155;font-size:10px;margin-top:6px">
                    🏢 {_ni["publisher"]} &nbsp;|&nbsp; 🕐 {_ni["published"]}
                  </div>
                </div>""", unsafe_allow_html=True)

        with _nc2:
            st.markdown("**🤖 วิเคราะห์ความรู้สึกตลาดด้วย AI**")
            if st.button("▶ วิเคราะห์ด้วย Claude AI", use_container_width=True, key="btn_analyze_news"):
                _headlines = "\n".join([f"{i+1}. {n['title']}" for i, n in enumerate(_news_list)])
                _mctx2 = _market_context_str(latest, cur_price, signal)
                _sent_user = (
                    f"ข่าวทองคำล่าสุด:\n{_headlines}\n\n"
                    f"ข้อมูลตลาดปัจจุบัน:\n{_mctx2}\n\n"
                    f"กรุณาวิเคราะห์:\n"
                    f"1. Sentiment โดยรวม (Bullish / Bearish / Neutral) พร้อมเหตุผล\n"
                    f"2. ปัจจัยหลักที่กระทบราคาทอง\n"
                    f"3. คำแนะนำสั้นๆ สำหรับนักเทรด"
                )
                with st.spinner("🤖 Claude กำลังวิเคราะห์..."):
                    _sent_res = _call_claude(
                        "คุณคือนักวิเคราะห์ตลาดทองคำ ตอบเป็นภาษาไทย กระชับ",
                        _sent_user,
                        max_tokens=1500,
                    )
                st.session_state["sentiment_result"] = _sent_res

            if "sentiment_result" in st.session_state:
                _sr = st.session_state["sentiment_result"]
                _sr_col = (
                    "#00c896" if any(w in _sr for w in ["Bullish", "bullish", "ขาขึ้น", "บวก"])
                    else "#ff4d6d" if any(w in _sr for w in ["Bearish", "bearish", "ขาลง", "ลบ"])
                    else "#f5c518"
                )
                st.markdown(f"""
                <div class="gpanel" style="margin-top:8px;border-color:{_sr_col}88">
                  <div style="color:{_sr_col};font-size:11px;font-weight:700;margin-bottom:8px">
                    📊 ผลการวิเคราะห์
                  </div>
                  <div style="color:#94A3B8;font-size:12px;line-height:1.7">
                    {_sr.replace(chr(10), '<br>')}
                  </div>
                </div>""", unsafe_allow_html=True)


# ════════════════════════════════════════════════════════════════════════════════
# TAB 8 : ECONOMIC CALENDAR
# ════════════════════════════════════════════════════════════════════════════════
with tab_cal:
    st.markdown("""
    <div style="font-family:'Sarabun',sans-serif;color:#06B6D4;font-size:16px;font-weight:700;
                margin-bottom:4px">📅 ปฏิทินเศรษฐกิจ</div>
    <div style="color:#334155;font-size:11px;margin-bottom:12px">
      ข่าวเศรษฐกิจที่กระทบราคาทองคำ (USD High/Medium Impact) · เวลาไทย (UTC+7) · อัปเดตทุก 5 นาที
    </div>
    """, unsafe_allow_html=True)

    _cal_c1, _cal_c2 = st.columns([3, 1])
    with _cal_c2:
        _cal_cur = st.multiselect("สกุลเงิน", ["USD", "EUR", "GBP", "JPY", "CNY"],
                                  default=["USD"], key="cal_currencies")
        _cal_impact = st.radio("Impact ต่ำสุด", ["High", "Medium"], index=1,
                               horizontal=True, key="cal_impact")
        _cal_tg = st.toggle("🔔 Telegram ก่อนข่าว 30 นาที", key="cal_tg_alert")

    with _cal_c1:
        with st.spinner("📅 กำลังดึง calendar..."):
            _cal_events = load_calendar(",".join(_cal_cur) if _cal_cur else "USD")

        if not _cal_events:
            st.warning("ไม่สามารถดึง calendar ได้ — ตรวจสอบอินเทอร์เน็ต")
        else:
            _impact_color = {"High": "#ff4d6d", "Medium": "#f5c518", "Low": "#4a6070", "Holiday": "#1e2d3d"}
            _now_events = [e for e in _cal_events if e["minutes_until"] > -120]

            # ── Next Event Countdown ───────────────────────────────────────────
            _nxt = get_next_event(_cal_events)
            if _nxt:
                _min_left = _nxt["minutes_until"]
                _cnt_color = "#ff4d6d" if _min_left <= 30 else ("#f5c518" if _min_left <= 120 else "#4a6070")
                if _min_left > 0:
                    _days = int(_min_left // 1440)
                    _hrs  = int((_min_left % 1440) // 60)
                    _mins = int(_min_left % 60)
                    if _days > 0:
                        _cnt_str = f"{_days}d {_hrs}h"
                    elif _hrs > 0:
                        _cnt_str = f"{_hrs}h {_mins}m"
                    else:
                        _cnt_str = f"{_mins}m"
                    _cnt_label = f"อีก {_cnt_str}"
                else:
                    _cnt_label = "เพิ่งออก"

                # Telegram alert when < 30 min
                if _cal_tg and 0 < _min_left <= 30 and not st.session_state.get(f"cal_alert_{_nxt['title'][:20]}", False):
                    _telegram_alert(
                        f"⚠️ <b>ข่าวสำคัญใน {int(_min_left)} นาที!</b>\n"
                        f"📅 {_nxt['title']} ({_nxt['country']})\n"
                        f"⏰ {_nxt['date_str']}\n"
                        f"คาดการณ์: {_nxt['forecast']} | ก่อนหน้า: {_nxt['previous']}"
                    )
                    st.session_state[f"cal_alert_{_nxt['title'][:20]}"] = True
                    st.toast(f"⚠️ ข่าวสำคัญใน {int(_min_left)} นาที: {_nxt['title']}", icon="⚠️")

                _ic = _impact_color.get(_nxt["impact"], "#4a6070")
                st.markdown(f"""
                <div class="gpanel" style="margin-bottom:12px;border-color:{_ic}88">
                  <div style="display:flex;justify-content:space-between;align-items:center">
                    <div>
                      <div style="color:#475569;font-size:10px;font-weight:700;margin-bottom:4px">⏭ ข่าวถัดไป</div>
                      <div style="color:#94A3B8;font-size:15px;font-weight:700">{_nxt["title"]}</div>
                      <div style="color:#475569;font-size:11px;margin-top:2px">
                        🕐 {_nxt["date_str"]} &nbsp;|&nbsp;
                        <span style="color:{_ic};font-weight:700">{_nxt["impact"]}</span> &nbsp;|&nbsp;
                        คาดการณ์: <b style="color:#94A3B8">{_nxt["forecast"]}</b> &nbsp;
                        ก่อนหน้า: <b style="color:#475569">{_nxt["previous"]}</b>
                      </div>
                    </div>
                    <div style="text-align:right">
                      <div style="color:{_cnt_color};font-family:'Orbitron',sans-serif;font-size:22px;font-weight:900">{_cnt_label}</div>
                    </div>
                  </div>
                </div>""", unsafe_allow_html=True)

            # ── Event List ─────────────────────────────────────────────────────
            _upcoming = [e for e in _cal_events if e["minutes_until"] > -60]
            _past     = [e for e in _cal_events if e["minutes_until"] <= -60]

            if _upcoming:
                st.markdown("**⏰ กำลังจะเกิดขึ้น**")
                for _ev in _upcoming:
                    _ic = _impact_color.get(_ev["impact"], "#4a6070")
                    _gold_badge = '<span style="color:#06B6D4;font-size:10px;margin-left:4px">⭐ ทอง</span>' if _ev["is_gold_relevant"] else "<span></span>"
                    _min = _ev["minutes_until"]
                    _time_badge = (
                        f'<span style="color:#ff4d6d;font-size:10px;font-weight:700">🔴 {int(_min)}m</span>'
                        if _min <= 30 else
                        f'<span style="color:#06B6D4;font-size:10px">{_ev["date_str"]}</span>'
                    )
                    _actual_html = (
                        f'&nbsp; ผลจริง: <b style="color:#00c896">{_ev["actual"]}</b>'
                        if _ev["actual"] else ""
                    )
                    st.markdown(f"""
                    <div class="gpanel" style="padding:8px 14px;margin-bottom:5px;border-color:{_ic}55">
                      <div style="display:flex;justify-content:space-between;align-items:center">
                        <div>
                          <span style="color:{_ic};font-size:10px;font-weight:700;background:{_ic}22;
                            padding:1px 6px;border-radius:10px">{_ev["impact"]}</span>
                          <span style="color:#94A3B8;font-size:13px;font-weight:600;margin-left:8px">{_ev["title"]}</span>{_gold_badge}<div style="color:#475569;font-size:10px;margin-top:3px">
                            🌍 {_ev["country"]} &nbsp;|&nbsp;
                            คาด: <b style="color:#94A3B8">{_ev["forecast"]}</b> &nbsp;
                            ก่อนหน้า: {_ev["previous"]}{_actual_html}
                          </div>
                        </div>
                        <div style="text-align:right">{_time_badge}</div>
                      </div>
                    </div>""", unsafe_allow_html=True)

            if _past:
                with st.expander(f"📋 ข่าวที่ผ่านมาแล้ว ({len(_past)} รายการ)", expanded=False):
                    for _ev in reversed(_past):
                        _ic = _impact_color.get(_ev["impact"], "#4a6070")
                        _actual_html = (
                            f'ผลจริง: <b style="color:#00c896">{_ev["actual"]}</b> &nbsp;|&nbsp; '
                            if _ev["actual"] else ""
                        )
                        st.markdown(f"""
                        <div style="padding:6px 10px;margin-bottom:4px;border-left:3px solid {_ic}44;
                                    background:#060d1a;border-radius:0 4px 4px 0">
                          <span style="color:{_ic};font-size:9px;font-weight:700">{_ev["impact"]}</span>
                          <span style="color:#475569;font-size:12px;margin-left:8px">{_ev["title"]}</span>
                          <span style="color:#334155;font-size:10px;margin-left:8px">
                            🕐 {_ev["date_str"]} &nbsp;|&nbsp;
                            {_actual_html}คาด: {_ev["forecast"]} &nbsp;|&nbsp; ก่อนหน้า: {_ev["previous"]}
                          </span>
                        </div>""", unsafe_allow_html=True)


# ════════════════════════════════════════════════════════════════════════════════
# TAB 9 : TRADINGVIEW CHART
# ════════════════════════════════════════════════════════════════════════════════
with tab_tv:
    st.markdown("""
    <div style="font-family:'Sarabun',sans-serif;color:#06B6D4;font-size:16px;font-weight:700;
                margin-bottom:4px">📺 กราฟ TradingView</div>
    <div style="color:#334155;font-size:11px;margin-bottom:12px">
      กราฟ Interactive ครบทุกฟังก์ชัน — เครื่องมือวาด · Fibonacci · ตัวชี้วัด · หลายกรอบเวลา
    </div>
    """, unsafe_allow_html=True)

    _tv_c1, _tv_c2, _tv_c3, _tv_c4 = st.columns([2, 1, 2, 1])
    with _tv_c1:
        _tv_symbol = st.selectbox(
            "สัญลักษณ์",
            ["OANDA:XAUUSD", "TVC:GOLD", "COMEX:GC1!", "TVC:DXY", "OANDA:XAGUSD"],
            key="tv_symbol",
        )
    with _tv_c2:
        _tv_tf_map = {"M1":"1","M5":"5","M15":"15","M30":"30","H1":"60","H4":"240","D1":"D","W1":"W","MN":"M"}
        _tv_tf_default = list(_tv_tf_map.keys()).index(timeframe) if timeframe in _tv_tf_map else 5
        _tv_tf = st.selectbox("กรอบเวลา", list(_tv_tf_map.keys()), index=_tv_tf_default, key="tv_tf")
    with _tv_c3:
        _tv_studies_sel = st.multiselect(
            "ตัวชี้วัด",
            ["RSI", "MACD", "Bollinger Bands", "EMA", "Stochastic", "ATR", "Volume", "Ichimoku"],
            default=["RSI", "MACD", "Bollinger Bands"],
            key="tv_studies",
        )
    with _tv_c4:
        _tv_h = st.slider("ความสูงกราฟ", 500, 900, 720, 50, key="tv_height")

    _study_id = {
        "RSI":             "RSI@tv-basicstudies",
        "MACD":            "MACD@tv-basicstudies",
        "Bollinger Bands": "BB@tv-basicstudies",
        "EMA":             "MAExp@tv-basicstudies",
        "Stochastic":      "Stochastic@tv-basicstudies",
        "ATR":             "ATR@tv-basicstudies",
        "Volume":          "Volume@tv-basicstudies",
        "Ichimoku":        "IchimokuCloud@tv-basicstudies",
    }
    _studies_json = str([_study_id[s] for s in _tv_studies_sel if s in _study_id]).replace("'", '"')

    _tv_html = f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <style>
    * {{ margin:0; padding:0; box-sizing:border-box; }}
    body {{ background:#060a12; overflow:hidden; }}
  </style>
</head>
<body>
  <div id="tv_chart" style="width:100%;height:{_tv_h}px;"></div>
  <script src="https://s3.tradingview.com/tv.js"></script>
  <script>
    new TradingView.widget({{
      "container_id"      : "tv_chart",
      "width"             : "100%",
      "height"            : {_tv_h},
      "symbol"            : "{_tv_symbol}",
      "interval"          : "{_tv_tf_map.get(_tv_tf, '60')}",
      "timezone"          : "Asia/Bangkok",
      "theme"             : "dark",
      "style"             : "1",
      "locale"            : "th",
      "toolbar_bg"        : "#0b1220",
      "enable_publishing" : false,
      "withdateranges"    : true,
      "hide_side_toolbar" : false,
      "allow_symbol_change": true,
      "save_image"        : true,
      "studies"           : {_studies_json},
      "show_popup_button" : true,
      "popup_width"       : "1400",
      "popup_height"      : "900",
      "overrides"         : {{
        "paneProperties.background"          : "#0b1220",
        "paneProperties.backgroundType"      : "solid",
        "paneProperties.vertGridProperties.color" : "#0d1520",
        "paneProperties.horzGridProperties.color" : "#0d1520",
        "scalesProperties.textColor"         : "#4a6070",
        "mainSeriesProperties.candleStyle.upColor"        : "#00c896",
        "mainSeriesProperties.candleStyle.downColor"      : "#ff4d6d",
        "mainSeriesProperties.candleStyle.borderUpColor"  : "#00c896",
        "mainSeriesProperties.candleStyle.borderDownColor": "#ff4d6d",
        "mainSeriesProperties.candleStyle.wickUpColor"    : "#00c896",
        "mainSeriesProperties.candleStyle.wickDownColor"  : "#ff4d6d"
      }}
    }});
  </script>
</body>
</html>"""

    _tvcol_chart, _tvcol_sig = st.columns([3, 1], gap="small")

    with _tvcol_chart:
        components.html(_tv_html, height=_tv_h + 4, scrolling=False)
        st.markdown("""
    <div style="color:#334155;font-size:10px;margin-top:6px;display:flex;gap:16px">
      <span>📐 <b style="color:#475569">Fibonacci</b> — ลากจาก toolbar ซ้าย</span>
      <span>📏 <b style="color:#475569">Trendline</b> — Alt+T</span>
      <span>🔲 <b style="color:#475569">Rectangle</b> — Alt+R</span>
      <span>⊞ <b style="color:#475569">Fullscreen</b> — ปุ่มมุมขวาบนของกราฟ</span>
    </div>""", unsafe_allow_html=True)

    with _tvcol_sig:
        _tvs_bg  = "#00251a" if signal == "BUY" else ("#250010" if signal == "SELL" else "#0d1520")
        _tvs_bd  = "#00c896" if signal == "BUY" else ("#ff4d6d" if signal == "SELL" else "#1e2d3d")
        _tvs_em  = "🟢" if signal == "BUY" else ("🔴" if signal == "SELL" else "⚪")
        _tv_mh   = latest["macd"] - latest["macd_signal"]
        _tv_bbr  = latest["bb_upper"] - latest["bb_lower"]
        _tv_bbp  = (latest["close"] - latest["bb_lower"]) / _tv_bbr * 100 if _tv_bbr > 0 else 50
        _tv_sk   = float(latest.get("stoch_k", 50))
        _tv_rc   = "#ff4d6d" if rsi_val > 70 else ("#00c896" if rsi_val < 30 else "#a78bfa")
        _tv_ec   = "#00c896" if latest["ema_fast"] > latest["ema_slow"] else "#ff4d6d"
        _tv_et   = "ขาขึ้น ▲" if latest["ema_fast"] > latest["ema_slow"] else "ขาลง ▼"
        _tv_mc   = "#00c896" if _tv_mh > 0 else "#ff4d6d"
        _tv_mt   = "ขาขึ้น ▲" if _tv_mh > 0 else "ขาลง ▼"
        _tv_bars = (stat_bar("RSI", rsi_val, 0, 100, _tv_rc) +
                    stat_bar("Stoch K", _tv_sk, 0, 100, "#38bdf8") +
                    stat_bar("ตำแหน่ง BB%", _tv_bbp, 0, 100, "#60a5fa") +
                    stat_bar("ความแข็งแกร่ง", latest["strength"] * 100, 0, 100, sig_color))
        _badge = (
            f'<div style="background:{_tvs_bg};border:1px solid {_tvs_bd};border-radius:8px;'
            f'padding:10px;margin-bottom:8px;text-align:center">'
            f'<div style="font-family:\'Sarabun\',sans-serif;font-size:11px;color:#475569;'
            f'margin-bottom:4px;font-weight:700">สัญญาณ</div>'
            f'<div style="font-size:24px;font-weight:900;color:{sig_color};letter-spacing:2px">'
            f'{_tvs_em} {signal}</div>'
            f'<div style="color:#475569;font-size:11px;margin-top:4px">${latest["close"]:,.2f}</div>'
            f'</div>'
        )
        _ind_panel = (
            f'<div style="font-family:\'Sarabun\',sans-serif;font-size:11px;color:#475569;'
            f'margin:8px 0 4px;font-weight:700">ตัวชี้วัด</div>'
            f'<div style="background:#060d1a;border-radius:6px;padding:8px;border:1px solid rgba(6,182,212,0.15)">'
            f'{_tv_bars}'
            f'<div style="margin-top:8px;font-size:10px">'
            f'<div style="display:flex;justify-content:space-between;padding:3px 0;border-top:1px solid #1e2d3d">'
            f'<span style="color:#475569">EMA</span><span style="color:{_tv_ec};font-weight:700">{_tv_et}</span></div>'
            f'<div style="display:flex;justify-content:space-between;padding:3px 0;border-top:1px solid #1e2d3d">'
            f'<span style="color:#475569">MACD</span><span style="color:{_tv_mc};font-weight:700">{_tv_mt}</span></div>'
            f'<div style="display:flex;justify-content:space-between;padding:3px 0;border-top:1px solid #1e2d3d">'
            f'<span style="color:#475569">ATR</span><span style="color:#f59e0b">${atr_val:.2f}</span></div>'
            f'</div></div>'
        )
        st.markdown(_badge + _ind_panel, unsafe_allow_html=True)

        _tv_hist = df_sig[df_sig["signal"] != 0][["signal_label", "close"]].tail(6).copy()
        _tv_hist.index = _tv_hist.index.strftime("%d/%m %H:%M")
        if not _tv_hist.empty:
            st.markdown(
                '<div style="font-family:\'Orbitron\',sans-serif;font-size:10px;color:#475569;'
                'margin:10px 0 4px;font-weight:700">สัญญาณล่าสุด</div>',
                unsafe_allow_html=True,
            )
            for _ts, _row in _tv_hist.iterrows():
                _sc = "#00c896" if _row["signal_label"] == "BUY" else "#ff4d6d"
                st.markdown(
                    f'<div style="display:flex;justify-content:space-between;align-items:center;'
                    f'background:#060d1a;padding:4px 8px;border-radius:4px;margin-bottom:2px;'
                    f'border-left:2px solid {_sc}">'
                    f'<span style="color:{_sc};font-size:10px;font-weight:700">{_row["signal_label"]}</span>'
                    f'<span style="color:#475569;font-size:9px">${_row["close"]:,.0f}</span>'
                    f'<span style="color:#334155;font-size:9px">{_ts}</span></div>',
                    unsafe_allow_html=True,
                )


