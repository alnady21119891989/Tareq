import time
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
import ccxt

# ================= 1. ضع مفاتيح Gate.io الجديدة هنا =================
API_KEY = '93112ba916eec98ca77830cd67b3b744'
SECRET_KEY = 'd040ee504020be52b547d27c1e3993af0d8794a2129fa2d2ffd84dd4e092824f'

exchange = ccxt.gate({
    'apiKey': API_KEY,
    'secret': SECRET_KEY,
    'enableRateLimit': True,
    'options': {'defaultType': 'spot'}
})

# ================= 2. إعدادات صيد العملات الميتة =================
TRADE_AMOUNT_USDT = 12.2       # الدخول بـ 12.2$ لكل صفقة
MAX_24H_VOLUME = 5000          # استهداف العملات الضعيفة (< 5000$)
MIN_PUMP_PERCENT = 5.0         # بداية الصعود (5%)
MAX_PUMP_PERCENT = 20.0        # أقصى صعود مسموح للدخول (20%)
MAX_SLIPPAGE_BUY = 1.02        # أقصى سعر شراء: +2% فوق السعر الحالي
MIN_BUY_WALL_USDT = 70         # وجود طلبات شراء لا تقل عن 70$
TRAILING_STOP_PERCENT = 7.0    # البيع عند ارتداد 7% من أعلى قمة
STOP_LOSS_PERCENT = 6.0        # وقف خسارة 6%

LEVERAGED_TAGS = ('3L/', '3S/', '5L/', '5S/', 'UP/', 'DOWN/', 'BEAR/', 'BULL/')

# ================= 3. خادم ويب مصغر لإبقاء البوت حياً 24 ساعة مجاناً =================
class KeepAliveHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is running 24/7!")

def run_web_server():
    server = HTTPServer(('0.0.0.0', 10000), KeepAliveHandler)
    server.serve_forever()

# ================= 4. فحص أمان السيولة =================
def check_micro_cap_safety(symbol):
    try:
        orderbook = exchange.fetch_order_book(symbol, limit=5)
        if not orderbook['bids'] or not orderbook['asks']:
            return False
        best_bid = orderbook['bids'][0][0]
        best_ask = orderbook['asks'][0][0]
        spread = ((best_ask - best_bid) / best_bid) * 100
        if spread > 4.0:
            return False
        bids_usdt = sum([bid[0] * bid[1] for bid in orderbook['bids']])
        return bids_usdt >= MIN_BUY_WALL_USDT
    except Exception:
        return False

def manage_position(symbol, entry_price, amount):
    highest_price = entry_price
    print(f"🎯 تم الشراء في {symbol} بسعر {entry_price} | جاري مراقبة البامب...", flush=True)
    while True:
        try:
            ticker = exchange.fetch_ticker(symbol)
            current_price = ticker['last']
            if current_price > highest_price:
                highest_price = current_price
            drop_from_high = ((highest_price - current_price) / highest_price) * 100
            pnl_percent = ((current_price - entry_price) / entry_price) * 100
            print(f"[{symbol}] السعر: {current_price} | القمة: {highest_price} | الربح: {pnl_percent:.2f}%", flush=True)
            
            if pnl_percent >= 4.0 and drop_from_high >= TRAILING_STOP_PERCENT:
                print(f"💰 جني أرباح! هبوط {TRAILING_STOP_PERCENT}% من القمة. جاري البيع...", flush=True)
                exchange.create_market_sell_order(symbol, amount)
                break
            if pnl_percent <= -STOP_LOSS_PERCENT:
                print(f"🛑 وقف خسارة عند {pnl_percent:.2f}%. جاري البيع...", flush=True)
                exchange.create_market_sell_order(symbol, amount)
                break
            time.sleep(2)
        except Exception as e:
            print(f"خطأ في المراقبة: {e}", flush=True)
            time.sleep(2)

# ================= 5. الرادار المستمر =================
def start_bot():
    print("🔍 بدأ البوت بفحص العملات الفورية على Gate.io (يعمل 24/7)...", flush=True)
    initial_prices = {}
    while True:
        try:
            tickers = exchange.fetch_tickers()
            for symbol, data in tickers.items():
                if not symbol.endswith('/USDT') or any(tag in symbol for tag in LEVERAGED_TAGS):
                    continue
                last_price = data.get('last')
                quote_vol = data.get('quoteVolume')
                if not last_price or quote_vol is None or quote_vol > MAX_24H_VOLUME:
                    continue
                if symbol not in initial_prices:
                    initial_prices[symbol] = last_price
                    continue
                quick_pump = ((last_price - initial_prices[symbol]) / initial_prices[symbol]) * 100
                initial_prices[symbol] = last_price
                
                if MIN_PUMP_PERCENT <= quick_pump <= MAX_PUMP_PERCENT:
                    print(f"⚡ رصد تحرك في {symbol} (+{quick_pump:.2f}%) | السيولة: {quote_vol:.0f}$", flush=True)
                    if check_micro_cap_safety(symbol):
                        limit_price = last_price * MAX_SLIPPAGE_BUY
                        amount_to_buy = TRADE_AMOUNT_USDT / limit_price
                        print(f"✅ سيولة الشراء مؤكدة! إرسال أمر شراء بسعر {limit_price}...", flush=True)
                        order = exchange.create_limit_buy_order(symbol, amount_to_buy, limit_price)
                        time.sleep(3)
                        order_status = exchange.fetch_order(order['id'], symbol)
                        filled = order_status.get('filled', 0)
                        if filled > 0:
                            if order_status['status'] == 'open':
                                exchange.cancel_order(order['id'], symbol)
                            avg_price = order_status.get('average') or limit_price
                            manage_position(symbol, avg_price, filled)
                            initial_prices.clear()
                            break
                        else:
                            print("⏳ السعر طار بسرعة، إلغاء الأمر للسلامة.", flush=True)
                            exchange.cancel_order(order['id'], symbol)
            time.sleep(10)
        except Exception as e:
            print(f"خطأ في الاتصال: {e}", flush=True)
            time.sleep(5)

if __name__ == '__main__':
    threading.Thread(target=run_web_server, daemon=True).start()
    start_bot()
