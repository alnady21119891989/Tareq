import time
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
import ccxt

API_KEY = '93112ba916eec98ca77830cd67b3b744'
SECRET_KEY = 'd040ee504020be52b547d27c1e3993af0d8794a2129fa2d2ffd84dd4e092824f'

exchange = ccxt.gate({
    'apiKey': API_KEY,
    'secret': SECRET_KEY,
    'enableRateLimit': True,
    'options': {'defaultType': 'spot'}
})

# ================= الإعدادات العامة =================
TRADE_AMOUNT_USDT = 12.2
SAFE_HOURS_BEFORE_DELIST = 120
MAX_SLIPPAGE_BUY = 1.02
MIN_REAL_TRADES_USDT = 150
MIN_BUY_WALL_USDT = 100

# 1. إعدادات الجبهة الأولى: صيد الانهيارات (-70% إلى -99%)
MIN_24H_CRASH = -70.0
MAX_24H_CRASH = -99.0
BOUNCE_CONFIRM_PERCENT = 6.0
CRASH_FULL_SELL_PROFIT = 50.0

# 2. إعدادات الجبهة الثانية: صيد السيولة المفاجئة في العملات ضعيفة السيولة (< 5000$ وتشمل < 1000$)
MAX_LOW_CAP_VOLUME = 5000
MIN_SUDDEN_PUMP = 6.0
MAX_SUDDEN_PUMP = 18.0
FIRST_TARGET_PROFIT = 50.0
SECOND_TARGET_MIN = 100.0
TRAILING_DROP_SECOND = 15.0

LEVERAGED_TAGS = ('3L/', '3S/', '5L/', '5S/', 'UP/', 'DOWN/', 'BEAR/', 'BULL/')

MEME_KEYWORDS = (
    'DOGE', 'SHIB', 'PEPE', 'FLOKI', 'BONK', 'WIF', 'MEME', 'BABY', 'INU',
    'ELON', 'KISHU', 'AKITA', 'SAMO', 'HOGE', 'PIG', 'CAT', 'FROG', 'MOG',
    'BOME', 'MEW', 'POPCAT', 'BRETT', 'TURBO', 'WOJAK', 'LADYS', 'TOSHI',
    'MYRO', 'COQ', 'WEN', 'SLERF', 'NEIRO', 'GOAT', 'PNUT', 'ACT', 'CHILLGUY',
    'FART', 'TRUMP', 'MELANIA', 'PENGU', 'SPX', 'GIGA', 'PONKE', 'MUMU'
)

GAMBLING_COINS = {
    'FUN', 'WIN', 'BET', 'DICE', 'CASINO', 'ROLL', 'RLB', 'WGR', 'POKER',
    'LOTTO', 'SPIN', 'SLOT', 'BETS', 'BXB', 'DBET', 'EDG', 'VEE', 'SOC',
    'CHZ', 'SANTOS', 'LAZIO', 'PORTO', 'BAR', 'PSG', 'JUV', 'ACM', 'ASR', 'OG'
}

RIBA_LENDING_COINS = {
    'AAVE', 'COMP', 'MKR', 'CRV', 'LQTY', 'RDNT', 'ALPACA', 'XVS', 'VENUS',
    'SNX', 'DYDX', 'GMX', 'PERP', 'LEND', 'CREAM', 'YFI', 'SUSHI', 'UNI',
    'CAKE', 'BAL', 'KAVA', 'JST', 'SUN', 'SPELL', 'ICE', 'TRU', 'MPL', 'CFG',
    'GFI', 'PENDLE', 'ENA', 'ETHFI', 'MORPHO', 'EUL', 'SILO', 'GEAR'
}

def is_excluded_coin(symbol):
    base_coin, _ = symbol.split('/')
    base_coin = base_coin.upper()
    if any(tag in symbol for tag in LEVERAGED_TAGS):
        return True
    if any(meme in base_coin for meme in MEME_KEYWORDS):
        return True
    if base_coin in GAMBLING_COINS or 'BET' in base_coin or 'CASINO' in base_coin or 'DICE' in base_coin:
        return True
    if base_coin in RIBA_LENDING_COINS or 'LEND' in base_coin or 'LOAN' in base_coin:
        return True
    return False

class KeepAliveHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Dual Strategy Bot 24/7 Active!")

def run_web_server():
    server = HTTPServer(('0.0.0.0', 10000), KeepAliveHandler)
    server.serve_forever()

def is_safe_to_enter_delisting(symbol):
    try:
        market = exchange.market(symbol)
        info = market.get('info', {})
        delist_time = info.get('delisting_time') or info.get('delist_time') or info.get('sell_end')
        if delist_time:
            delist_ts = float(delist_time)
            if delist_ts > 1e12:
                delist_ts /= 1000.0
            hours_left = (delist_ts - time.time()) / 3600.0
            if hours_left <= SAFE_HOURS_BEFORE_DELIST:
                return False
        return market.get('active', True)
    except Exception:
        return True

def check_real_liquidity(symbol):
    try:
        orderbook = exchange.fetch_order_book(symbol, limit=5)
        if not orderbook['bids'] or not orderbook['asks']:
            return False
        best_bid, _ = next(iter(orderbook['bids']))
        best_ask, _ = next(iter(orderbook['asks']))
        spread = ((best_ask - best_bid) / best_bid) * 100
        if spread > 5.0:
            return False
        bids_usdt = sum(price * qty for price, qty in orderbook['bids'])
        if bids_usdt < MIN_BUY_WALL_USDT:
            return False

        trades = exchange.fetch_trades(symbol, limit=20)
        buy_volume_usdt = sum(t['cost'] for t in trades if t['side'] == 'buy')
        sell_volume_usdt = sum(t['cost'] for t in trades if t['side'] == 'sell')

        return buy_volume_usdt >= MIN_REAL_TRADES_USDT and buy_volume_usdt > sell_volume_usdt
    except Exception:
        return False

def execute_buy(symbol, price, is_crash_coin):
    limit_price = price * MAX_SLIPPAGE_BUY
    amount_to_buy = TRADE_AMOUNT_USDT / limit_price
    print(f"Liquidity confirmed! Buying {symbol} at {limit_price}...", flush=True)
    order = exchange.create_limit_buy_order(symbol, amount_to_buy, limit_price)
    time.sleep(3)
    order_status = exchange.fetch_order(order['id'], symbol)
    filled = order_status.get('filled', 0)
    if filled > 0:
        if order_status['status'] == 'open':
            exchange.cancel_order(order['id'], symbol)
        avg_price = order_status.get('average') or limit_price
        manage_position(symbol, avg_price, filled, is_crash_coin=is_crash_coin)
        return True
    else:
        print("Price moved away, order cancelled.", flush=True)
        exchange.cancel_order(order['id'], symbol)
        return False

def manage_position(symbol, entry_price, total_amount, is_crash_coin=True):
    highest_price = entry_price
    half_sold = False
    remaining_amount = total_amount
    mode = "CRASH (Sell 100% at +50%)" if is_crash_coin else "LOW-CAP PUMP (50% at +50%, rest > +100%)"
    print(f"Position active: {symbol} at {entry_price} | Mode: {mode}", flush=True)
    
    while True:
        try:
            ticker = exchange.fetch_ticker(symbol)
            current_price = ticker['last']
            if current_price > highest_price:
                highest_price = current_price
            
            drop_from_high = ((highest_price - current_price) / highest_price) * 100
            pnl_percent = ((current_price - entry_price) / entry_price) * 100
            print(f"[{symbol}] Price: {current_price} | High: {highest_price} | PnL: {pnl_percent:.2f}%", flush=True)
            
            if is_crash_coin:
                if pnl_percent >= CRASH_FULL_SELL_PROFIT:
                    print("Crash target +50% hit! Selling 100%...", flush=True)
                    exchange.create_market_sell_order(symbol, remaining_amount)
                    break
            else:
                if not half_sold and pnl_percent >= FIRST_TARGET_PROFIT:
                    half_amount = remaining_amount / 2.0
                    print("First target +50% hit! Selling 50%...", flush=True)
                    exchange.create_market_sell_order(symbol, half_amount)
                    remaining_amount -= half_amount
                    half_sold = True
                    time.sleep(2)

                if half_sold and pnl_percent >= SECOND_TARGET_MIN and drop_from_high >= TRAILING_DROP_SECOND:
                    print(f"Moonshot trailing stop hit from {highest_price}! Selling remaining 50%...", flush=True)
                    exchange.create_market_sell_order(symbol, remaining_amount)
                    break
                
            time.sleep(3)
        except Exception as e:
            print(f"Monitor error: {e}", flush=True)
            time.sleep(3)

def start_bot():
    print("Dual Radar Started: Hunting Crashes (-70%+) AND Low-Cap Sudden Liquidity (<5000$)...", flush=True)
    exchange.load_markets()
    lowest_recorded = {}
    initial_prices = {}
    last_market_reload = time.time()

    while True:
        try:
            if time.time() - last_market_reload > 900:
                exchange.load_markets(True)
                last_market_reload = time.time()

            tickers = exchange.fetch_tickers()
            for symbol, data in tickers.items():
                if not symbol.endswith('/USDT') or is_excluded_coin(symbol):
                    continue
                
                last_price = data.get('last')
                daily_change = data.get('percentage')
                quote_vol = data.get('quoteVolume')
                
                if not last_price:
                    continue

                # الجبهة 1: فحص الانهيارات العنيفة (-70% إلى -99%)
                if daily_change is not None and MAX_24H_CRASH <= daily_change <= MIN_24H_CRASH:
                    if not is_safe_to_enter_delisting(symbol):
                        continue

                    if symbol not in lowest_recorded or last_price < lowest_recorded[symbol]:
                        lowest_recorded[symbol] = last_price
                        print(f"Crash detected: {symbol} ({daily_change:.2f}%) | Low: {last_price}", flush=True)
                        continue

                    bounce_percent = ((last_price - lowest_recorded[symbol]) / lowest_recorded[symbol]) * 100
                    if bounce_percent >= BOUNCE_CONFIRM_PERCENT:
                        print(f"Crash bounce in {symbol} (+{bounce_percent:.2f}%)! Checking liquidity...", flush=True)
                        if check_real_liquidity(symbol):
                            if execute_buy(symbol, last_price, is_crash_coin=True):
                                lowest_recorded.clear()
                                initial_prices.clear()
                                break
                else:
                    if symbol in lowest_recorded:
                        del lowest_recorded[symbol]

                # الجبهة 2: فحص دخول السيولة المفاجئة في العملات ضعيفة السيولة (< 5000$ وتشمل < 1000$)
                if quote_vol is not None and quote_vol <= MAX_LOW_CAP_VOLUME:
                    if not is_safe_to_enter_delisting(symbol):
                        continue

                    if symbol not in initial_prices:
                        initial_prices[symbol] = last_price
                        continue

                    quick_pump = ((last_price - initial_prices[symbol]) / initial_prices[symbol]) * 100
                    initial_prices[symbol] = last_price

