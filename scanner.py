import os
import requests
import yfinance as yf
import pandas as pd

tickers = ["SPY", "QQQ", "NVDA", "BTC-USD", "GLD"]
status_rows = []

for ticker in tickers:
    df = yf.download(ticker, period="1y", auto_adjust=True, progress=False)
    df.columns = df.columns.get_level_values(0)
    
    close = df["Close"]
    price = close.iloc[-1]
    sma20 = close.rolling(20).mean().iloc[-1]
    sma50 = close.rolling(50).mean().iloc[-1]
    sma200 = close.rolling(200).mean().iloc[-1]
    
    if price > sma200 and sma20 > sma50:
        signal = "UPTREND"
    elif price > sma200:
        signal = "WEAKENING"
    else:
        signal = "DOWNTREND"
        
    status_rows.append({
        "Ticker": ticker,
        "Price": round(price, 2),
        "vs 200 SMA [%]": round(((price - sma200) / sma200) * 100, 2),
        "Signal": signal
    })

table = pd.DataFrame(status_rows).to_string(index=False)
print(table)

webhook_url = os.environ.get("DISCORD_WEBHOOK_URL")
if webhook_url:
    payload = {"content": f"**Daily Market Scan**\n```\n{table}\n```"}
    requests.post(webhook_url, json=payload)
