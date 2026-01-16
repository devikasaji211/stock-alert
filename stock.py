import yfinance as yf
import pandas as pd

def calculate_macd(data, short=12, long=26, signal=9):
    data['EMA12'] = data['Close'].ewm(span=short, adjust=False).mean()
    data['EMA26'] = data['Close'].ewm(span=long, adjust=False).mean()
    data['MACD'] = data['EMA12'] - data['EMA26']
    data['Signal_Line'] = data['MACD'].ewm(span=signal, adjust=False).mean()
    return data

def check_signal(data):
    if data['MACD'].iloc[-1] > data['Signal_Line'].iloc[-1] and data['MACD'].iloc[-2] <= data['Signal_Line'].iloc[-2]:
        return "🟢 BUY Signal - MACD crossed above Signal Line"
    elif data['MACD'].iloc[-1] < data['Signal_Line'].iloc[-1] and data['MACD'].iloc[-2] >= data['Signal_Line'].iloc[-2]:
        return "🔴 SELL Signal - MACD crossed below Signal Line"
    else:
        return "⚪️ No Clear Signal"

# === MAIN PROGRAM ===
symbol = input("Enter stock symbol (e.g., RELIANCE.NS): ").upper()
data = yf.download(symbol, period='3mo', interval='1d')
data = calculate_macd(data)

print(f"\nLatest MACD: {data['MACD'].iloc[-1]:.2f}")
print(f"Latest Signal Line: {data['Signal_Line'].iloc[-1]:.2f}")
print(check_signal(data))
