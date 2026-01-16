import requests
import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
import time
from datetime import datetime, time as dt_time
import pytz
import schedule
import yfinance as yf
import requests

# === TELEGRAM BOT DETAILS ===
bot_token = '7647726461:AAGBYEUaEMuKDgEdW-3oS930KjNQs1OexmA'
chat_id = '-4692204955'  # Group chat ID

# === Fetch current IST time using a reliable API (ipgeolocation) ===
def get_current_ist_time():
    try:
        url = "https://api.ipgeolocation.io/timezone?apiKey=a30d2eadcb9448fb8ab9f14c0f1f0968&tz=Asia/Kolkata"  # Replace with your API key
        response = requests.get(url, timeout=30)  # Increased timeout
        data = response.json()
        if response.status_code == 200:
            current_time_str = data["date_time"]
            current_time = datetime.fromisoformat(current_time_str)
            print("Fetched IST time from API:", current_time)
            return current_time
        else:
            print(f"Failed to fetch time from API. Response code: {response.status_code}")
            return None
    except Exception as e:
        print(f"Error fetching time from API: {e}")
        return None

# === Fallback to system time if API fails ===
ist_time = get_current_ist_time()

if not ist_time:
    # Fallback to system time if API call fails
    ist = pytz.timezone('Asia/Kolkata')
    ist_time = datetime.now(ist)
    print("Using system time instead of API:", ist_time)

# Extract current time and weekday
current_time = ist_time.time()
weekday = ist_time.weekday()  # 0 = Monday, 6 = Sunday
current_date = ist_time.date()

print("Current IST time:", current_time)

# === Scraping NSE holidays using Selenium ===
def fetch_nse_holidays():
    try:
        options = Options()
        options.add_argument("--headless")  # Run in headless mode
        
        # Set up the service and pass the options to the driver
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=options)
        
        driver.get('https://www.nseindia.com/products-services/equity-market-timings-holidays')

        # Wait for the page to load
        time.sleep(5)

        # Find the holidays table and extract the dates
        holiday_dates = []
        rows = driver.find_elements(By.XPATH, "//table[@class='table table-bordered table-condensed']/tbody/tr")

        for row in rows:
            cols = row.find_elements(By.tag_name("td"))
            if len(cols) > 1:
                date_str = cols[0].text.strip()
                try:
                    # Attempt to parse date in DD-MMM-YYYY or DD/MM/YYYY format
                    parsed_date = pd.to_datetime(date_str, dayfirst=True).date()
                    holiday_dates.append(str(parsed_date))
                except:
                    continue
        
        driver.quit()  # Close the browser
        return holiday_dates
    except Exception as e:
        print(f"Error fetching holidays: {e}")
        return []
# === Get the market holidays dynamically ===
market_holidays = fetch_nse_holidays()
print("Fetched NSE Holidays:", market_holidays)

# === Check if today is a holiday ===
if str(current_date) in market_holidays:
    print("Market is closed today due to a holiday.")
    
    # Send message to Telegram
    message = f"📉 Market is closed today ({str(current_date)}) due to a holiday.\nMonitoring not started."
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {
        'chat_id': chat_id,
        'text': message,
        'parse_mode': 'Markdown'
    }
    requests.post(url, data=payload)
    exit()

# === Check if it's a business day and within market hours ===
market_start = dt_time(9, 15)
market_end = dt_time(15, 30)

# Check if it's a weekday and market hours
if weekday >= 5 or current_time < market_start or current_time > market_end:
    print("Market is closed. Try again during market hours (Mon–Fri, 9:15 AM - 3:30 PM IST).")
    
    # Send message to Telegram
    message = "📉 Market is closed.\nMonitoring not started.\nTry again during business hours (Mon–Fri, 9:15 AM - 3:30 PM IST)."
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {
        'chat_id': chat_id,
        'text': message,
        'parse_mode': 'Markdown'
    }
    requests.post(url, data=payload)
    exit()

# === Prompt for stock ===
stock_input = input("Enter stock symbols separated by commas (e.g., RELIANCE.NS, ICICIBANK.NS): ")
stock_list = [stock.strip().upper() for stock in stock_input.split(",") if stock.strip()]

# Declare a global variable to track previous MACD signal state
prev_macd_signals = {}  # Initialize globally to track previous signals

def job():
    for stock_name in stock_list:
        try:
            print(f"\n🔍 Checking {stock_name}...")
            df = yf.download(stock_name, period='7d', interval='2m', auto_adjust=True, progress=False)

            if df.empty:
                print(f"No data found for {stock_name}.")
                continue
        

            df['EMA12'] = df['Close'].ewm(span=12, adjust=False).mean()
            df['EMA26'] = df['Close'].ewm(span=26, adjust=False).mean()
            df['MACD'] = df['EMA12'] - df['EMA26']
            df['Signal_Line'] = df['MACD'].ewm(span=9, adjust=False).mean()

            delta = df['Close'].diff()
            gain = delta.where(delta > 0, 0)
            loss = -delta.where(delta < 0, 0)
            avg_gain = gain.rolling(window=14).mean()
            avg_loss = loss.rolling(window=14).mean()
            rs = avg_gain / avg_loss
            df['RSI'] = 100 - (100 / (1 + rs))

            latest_macd = df['MACD'].iloc[-1]
            latest_signal = df['Signal_Line'].iloc[-1]
            prev_macd = df['MACD'].iloc[-2]
            prev_signal = df['Signal_Line'].iloc[-2]
            latest_rsi = df['RSI'].iloc[-1]

            print(f"Latest MACD: {latest_macd:.2f}, Signal Line: {latest_signal:.2f}")
            print(f"Previous MACD: {prev_macd:.2f}, Previous Signal Line: {prev_signal:.2f}")
            new_macd_signal = None

            # Optional crossover threshold to avoid minor fluctuations
            crossover_threshold = 0.05
            if abs(latest_macd - latest_signal) > crossover_threshold:
                if latest_macd > latest_signal and prev_macd <= prev_signal:
                    new_macd_signal = "BUY"
                elif latest_macd < latest_signal and prev_macd >= prev_signal:
                    new_macd_signal = "SELL"

            print(f"MACD Signal: {new_macd_signal}, RSI: {latest_rsi:.2f}")
            prev_signal_value = prev_macd_signals.get(stock_name)

            if new_macd_signal and new_macd_signal != prev_signal_value:
                if new_macd_signal == "BUY" and latest_rsi < 60:
                    send_telegram_alert("SELL", latest_rsi, stock_name)
                elif new_macd_signal == "SELL" and latest_rsi > 40:
                    send_telegram_alert("BUY", latest_rsi, stock_name)

                prev_macd_signals[stock_name] = new_macd_signal

        except Exception as e:
            print(f"Error processing {stock_name}: {e}")

def send_telegram_alert(signal, rsi_value, stock_name):
    message = (
        f"📊 Stock Alert\n"
        f"Symbol: {stock_name}\n"
        f"Triggered Signal: {signal}\n"
        f"Latest RSI: {rsi_value:.2f}"
    )
    print("Sending Telegram Alert:\n", message)
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {'chat_id': chat_id, 'text': message, 'parse_mode': 'Markdown'}
    response = requests.post(url, data=payload)
    #print(f"Telegram Response: {response.status_code}, {response.text}")


schedule.every(3).minutes.do(job)
job()

print("Monitoring started... Press Ctrl+C to stop.")
while True:
    current_time = datetime.now(pytz.timezone('Asia/Kolkata')).time()
    if current_time >= market_end:
        print("Market hours are over. Stopping monitoring.")
        break
    schedule.run_pending()
    time.sleep(1)