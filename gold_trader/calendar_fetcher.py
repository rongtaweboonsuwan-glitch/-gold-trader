"""
Economic Calendar — ดึงข้อมูล ForexFactory calendar (USD high-impact events)
ผ่าน public JSON proxy ที่ nfs.faireconomy.media
"""
import requests
from datetime import datetime, timezone, timedelta

_URLS = [
    "https://nfs.faireconomy.media/ff_calendar_thisweek.json",
    "https://nfs.faireconomy.media/ff_calendar_nextweek.json",
]
THAI_TZ = timezone(timedelta(hours=7))
_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; GoldTrader/1.0)"}

GOLD_KEYWORDS = {
    "Non-Farm", "NFP", "CPI", "Inflation", "Fed", "FOMC", "Interest Rate",
    "GDP", "Unemployment", "Retail Sales", "PPI", "PMI", "ISM",
    "Consumer Price", "Producer Price", "Core", "Payroll",
}

_IMPACT_RANK = {"Holiday": -1, "Low": 0, "Medium": 1, "High": 2}


def get_economic_calendar(
    currencies: list | None = None,
    min_impact: str = "Medium",
    days_ahead: int = 7,
) -> list:
    """
    Returns list of economic events sorted by time.
    Each item: title, country, impact, date (datetime), date_str, forecast,
               previous, actual, minutes_until, is_gold_relevant
    """
    if currencies is None:
        currencies = ["USD"]

    min_rank = _IMPACT_RANK.get(min_impact, 1)
    now = datetime.now(timezone.utc)
    cutoff = now + timedelta(days=days_ahead)
    results = []

    for url in _URLS:
        try:
            resp = requests.get(url, headers=_HEADERS, timeout=8)
            resp.raise_for_status()
            raw = resp.json()
        except Exception:
            continue

        for ev in raw:
            country = ev.get("country", "")
            if country not in currencies:
                continue

            impact = ev.get("impact", "Low")
            if _IMPACT_RANK.get(impact, 0) < min_rank:
                continue

            date_str = ev.get("date", "")
            try:
                dt = datetime.fromisoformat(date_str)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
            except Exception:
                continue

            if dt > cutoff:
                continue

            minutes_until = (dt - now).total_seconds() / 60
            title = ev.get("title", "")
            is_gold = any(kw.lower() in title.lower() for kw in GOLD_KEYWORDS)

            results.append({
                "title": title,
                "country": country,
                "impact": impact,
                "date": dt,
                "date_str": dt.astimezone(THAI_TZ).strftime("%d/%m %H:%M"),
                "forecast": ev.get("forecast", "—"),
                "previous": ev.get("previous", "—"),
                "actual": ev.get("actual", ""),
                "minutes_until": minutes_until,
                "is_gold_relevant": is_gold,
            })

    results.sort(key=lambda x: x["date"])
    seen = set()
    unique = []
    for r in results:
        key = (r["title"], r["date_str"])
        if key not in seen:
            seen.add(key)
            unique.append(r)
    return unique


def get_next_event(events: list) -> dict | None:
    """คืนค่า event ถัดไปที่ยังไม่เกิดขึ้น"""
    for ev in events:
        if ev["minutes_until"] > -60:
            return ev
    return None
