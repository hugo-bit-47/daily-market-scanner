import os
import requests
import yfinance as yf
import pandas as pd
from datetime import datetime, timezone

WATCHLIST = [
    "SPY", "QQQ", "IWM",
    "NVDA", "AAPL", "MSFT", "META", "TSLA",
    "BTC-USD", "ETH-USD",
    "GLD", "TLT"
]

def get_regime(price, s20, s50, s200):
    if price > s200 and s20 > s50:
        return "UPTREND"
    elif price > s200:
        return "WEAKENING"
    return "DOWNTREND"

def calc_rsi(series, period=14):
    delta = series.diff()
    gain = delta.clip(lower=0).ewm(alpha=1/period, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/period, adjust=False).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

rows = []
flips = []
extremes = []
uptrend_count = 0

for ticker in WATCHLIST:
    df = yf.download(ticker, period="1y", auto_adjust=True, progress=False)
    if df.empty or len(df) < 202:
        continue
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    close = df["Close"].dropna()
    sma20 = close.rolling(20).mean()
    sma50 = close.rolling(50).mean()
    sma200 = close.rolling(200).mean()
    rsi = calc_rsi(close)

    # Today vs Yesterday
    p_now, p_prev = close.iloc[-1], close.iloc[-2]
    day_chg = ((p_now - p_prev) / p_prev) * 100
    vs_200 = ((p_now - sma200.iloc[-1]) / sma200.iloc[-1]) * 100
    rsi_now = rsi.iloc[-1]

    sig_now = get_regime(p_now, sma20.iloc[-1], sma50.iloc[-1], sma200.iloc[-1])
    sig_prev = get_regime(p_prev, sma20.iloc[-2], sma50.iloc[-2], sma200.iloc[-2])

    if sig_now == "UPTREND":
        uptrend_count += 1
    if sig_now != sig_prev:
        flips.append(f"**{ticker}**: `{sig_prev}` → `{sig_now}` (${p_now:.2f})")
    if rsi_now <= 30:
        extremes.append(f"🟢 **{ticker}** Oversold (RSI `{rsi_now:.1f}`)")
    elif rsi_now >= 70:
        extremes.append(f"🔴 **{ticker}** Overbought (RSI `{rsi_now:.1f}`)")

    icon = "🟢" if sig_now == "UPTREND" else ("🟡" if sig_now == "WEAKENING" else "🔴")
    rows.append({
        "Ticker": ticker,
        "Price": f"{p_now:,.2f}",
        "1D%": f"{day_chg:+.1f}%",
        "200SMA": f"{vs_200:+.1f}%",
        "RSI": f"{rsi_now:.0f}",
        "Regime": f"{icon} {sig_now[:4]}"
    })

# Market Breadth & Dynamic Card Color
total = len(rows)
breadth_pct = (uptrend_count / total) * 100 if total else 0

if breadth_pct >= 60:
    regime_label, color = "RISK-ON (Bullish Breadth)", 0x2ECC71   # Green
elif breadth_pct >= 30:
    regime_label, color = "MIXED (Choppy Market)", 0xF1C40F       # Yellow
else:
    regime_label, color = "RISK-OFF (Bearish Breadth)", 0xE74C3C  # Red

table = pd.DataFrame(rows).to_string(index=False)
print(table)

# Build Pro Discord Embed
fields = [
    {
        "name": "🚨 Regime Flips Today",
        "value": "\n".join(flips) if flips else "No regime flips today.",
        "inline": False
    },
    {
        "name": "⚡ RSI Extremes (<30 / >70)",
        "value": "\n".join(extremes) if extremes else "No extreme RSI readings.",
        "inline": False
    }
]

embed = {
    "title": f"📊 Daily Quant Scan — {regime_label}",
    "description": f"**Market Breadth:** `{uptrend_count}/{total}` tickers in Uptrend (`{breadth_pct:.0f}%`)\n```\n{table}\n```",
    "color": color,
    "fields": fields,
    "footer": {"text": "Automated SMA 20/50/200 + RSI(14) Scanner"},
    "timestamp": datetime.now(timezone.utc).isoformat()
}

webhook_url = os.environ.get("DISCORD_WEBHOOK_URL")
if webhook_url:
    resp = requests.post(webhook_url, json={"embeds": [embed]})
    print(f"Discord response: {resp.status_code}")
