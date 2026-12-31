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

# 1. Pull Macro Fear Gauge (^VIX)
vix_df = yf.download("^VIX", period="5d", auto_adjust=True, progress=False)
if isinstance(vix_df.columns, pd.MultiIndex):
    vix_df.columns = vix_df.columns.get_level_values(0)

if not vix_df.empty:
    vix_val = float(vix_df["Close"].dropna().iloc[-1])
    if vix_val < 15:
        vix_label = f"`{vix_val:.2f}` (Calm)"
    elif vix_val < 25:
        vix_label = f"`{vix_val:.2f}` (Elevated)"
    else:
        vix_label = f"`{vix_val:.2f}` (High Fear)"
else:
    vix_label = "N/A"

rows = []
flips = []
extremes = []
vol_spikes = []
uptrend_count = 0

# 2. Scan Watchlist
for ticker in WATCHLIST:
    df = yf.download(ticker, period="1y", auto_adjust=True, progress=False)
    if df.empty or len(df) < 202:
        continue
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    close = df["Close"].dropna()
    volume = df["Volume"].dropna()

    sma20 = close.rolling(20).mean()
    sma50 = close.rolling(50).mean()
    sma200 = close.rolling(200).mean()
    rsi = calc_rsi(close)

    # Today vs Yesterday
    p_now, p_prev = float(close.iloc[-1]), float(close.iloc[-2])
    day_chg = ((p_now - p_prev) / p_prev) * 100
    vs_200 = ((p_now - float(sma200.iloc[-1])) / float(sma200.iloc[-1])) * 100
    rsi_now = float(rsi.iloc[-1])

    # Relative Volume (Today's volume vs 20-day average)
    avg_vol_20 = float(volume.rolling(20).mean().iloc[-1])
    rvol = float(volume.iloc[-1]) / avg_vol_20 if avg_vol_20 > 0 else 0.0

    sig_now = get_regime(p_now, float(sma20.iloc[-1]), float(sma50.iloc[-1]), float(sma200.iloc[-1]))
    sig_prev = get_regime(p_prev, float(sma20.iloc[-2]), float(sma50.iloc[-2]), float(sma200.iloc[-2]))

    if sig_now == "UPTREND":
        uptrend_count += 1
    if sig_now != sig_prev:
        flips.append(f"**{ticker}**: `{sig_prev}` → `{sig_now}` (${p_now:,.2f} | RVOL `{rvol:.1f}x`)")
    if rsi_now <= 30:
        extremes.append(f"🟢 **{ticker}** Oversold (RSI `{rsi_now:.1f}`)")
    elif rsi_now >= 70:
        extremes.append(f"🔴 **{ticker}** Overbought (RSI `{rsi_now:.1f}`)")
    if rvol >= 1.5:
        vol_spikes.append(f"🔥 **{ticker}**: `{rvol:.1f}x` avg volume ({day_chg:+.1f}%)")

    icon = "🟢" if sig_now == "UPTREND" else ("🟡" if sig_now == "WEAKENING" else "🔴")
    rows.append({
        "Ticker": ticker,
        "Price": f"{p_now:,.2f}",
        "1D%": f"{day_chg:+.1f}%",
        "200SMA": f"{vs_200:+.1f}%",
        "RSI": f"{rsi_now:.0f}",
        "RVOL": f"{rvol:.1f}x",
        "Regime": f"{icon} {sig_now[:4]}"
    })

# 3. Market Breadth & Dynamic Card Color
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

# 4. Build Pro Discord Embed
fields = [
    {
        "name": "🚨 Regime Flips Today",
        "value": "\n".join(flips) if flips else "No regime flips today.",
        "inline": False
    },
    {
        "name": "🔥 Volume Spikes (RVOL >= 1.5x)",
        "value": "\n".join(vol_spikes) if vol_spikes else "No unusual volume spikes.",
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
    "description": (
        f"**Market Breadth:** `{uptrend_count}/{total}` in Uptrend (`{breadth_pct:.0f}%`)  |  "
        f"**VIX:** {vix_label}\n"
        f"```\n{table}\n```"
    ),
    "color": color,
    "fields": fields,
    "footer": {"text": "Automated SMA 20/50/200 • RSI(14) • RVOL • VIX"},
    "timestamp": datetime.now(timezone.utc).isoformat()
}

webhook_url = os.environ.get("DISCORD_WEBHOOK_URL")
if webhook_url:
    resp = requests.post(webhook_url, json={"embeds": [embed]})
    print(f"Discord response: {resp.status_code}")
