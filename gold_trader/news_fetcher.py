import yfinance as yf
from datetime import datetime


def get_gold_news(max_items: int = 10) -> list:
    """Fetch gold news from yfinance (GC=F gold futures)."""
    try:
        raw = yf.Ticker("GC=F").news or []
        result = []
        for n in raw[:max_items]:
            inner = n.get("content", n) if isinstance(n.get("content"), dict) else n
            title = inner.get("title", "")
            if not title:
                continue
            summary = inner.get("summary", "")
            publisher = inner.get("publisher", "")
            link = inner.get("link", inner.get("canonicalUrl", ""))
            if isinstance(link, dict):
                link = link.get("url", "")
            pub_ts = n.get("providerPublishTime", 0)
            pub_str = datetime.fromtimestamp(pub_ts).strftime("%Y-%m-%d %H:%M") if pub_ts else ""
            result.append({
                "title": title,
                "publisher": publisher,
                "link": link,
                "published": pub_str,
                "summary": summary[:300] if summary else "",
            })
        return result
    except Exception:
        return []
