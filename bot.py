import time
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
import ccxt

# ================= 1. ضع مفاتيح Gate.io هنا =================
API_KEY = '93112ba916eec98ca77830cd67b3b744'
SECRET_KEY = 'd040ee504020be52b547d27c1e3993af0d8794a2129fa2d2ffd84dd4e092824f'

exchange = ccxt.gate({
    'apiKey': API_KEY,
    'secret': SECRET_KEY,
    'enableRateLimit': True,
    'options': {'defaultType': 'spot'}
})

# ================= 2. إعدادات صيد القيعان والبامب الحقيقي =================
TRADE_AMOUNT_USDT = 12.2       # مبلغ الدخول للصفقة الواحدة (نصف الـ 25$)
MAX_24H_VOLUME = 5000          # استهداف العملات الضعيفة (< 5000$)
MIN_PUMP_PERCENT = 5.0         # بداية البامب (5%)
MAX_PUMP_PERCENT = 15.0        # أقصى صعود للدخول (15%)
MIN_DIP_DROP = -8.0            # رصد هبوط مفاجئ لا يقل عن -8% لصيد القاع
MAX_SLIPPAGE_BUY = 1.015       # أقصى سعر شراء: +1.5% فوق السعر الحالي
MIN_REAL_TRADES_USDT = 100     # أقل سيولة صفقات شراء منفذة فعلياً في آخر دقائق (100$)
MIN_BUY_WALL_USDT = 70         # وجود طلبات شراء جاهزة لا تقل عن 70$
TRAILING_STOP_PERCENT = 7.0    # جني الأرباح عند ارتداد 7% من أعلى قمة
STOP_LOSS_PERCENT = 50.0       # وقف خسارة 50% كما طلبت

LEVERAGED_TAGS = ('3L/', '3S/', '5L/', '5S/', 'UP/', 'DOWN/', 'BEAR/', 'BULL/')

# ================= 3. خادم ويب مصغر لإبقاء البوت حياً 24/7 =================
class KeepAliveHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is running 24/7!")

def run_web_server():
    server = HTTPServer(('0.0.0.0', 10000), KeepAliveHandler)
    server.serve_forever()

# ================= 4. فحص السيولة الحقيقية (دفتر الأوامر + الصفقات المنفذة) =================
def check_real_liquidity(symbol):
    """يتأكد أن السيولة حقيقية وليست أوامر وهمية"""
    try:
        # 1. فحص دفتر الأوامر (Order Book)
        orderbook = exchange.fetch_order_book(symbol, limit=5)
        if not orderbook['bids'] or not orderbook['asks']:
            return False
        best_bid = orderbook['bids']
        best_ask = orderbook['asks']
        spread = ((best_ask - best_bid) / best_bid) * 100
        if spread > 4.0:
            return False
        bids_usdt = sum([bid * bid for bid in orderbook['bids']])
        if bids_usdt < MIN_BUY_WALL_USDT:
            return False

        # 2. فحص الصفقات المنفذة فعلياً (Recent Trades) للتأكد من وجود شراء حقيقي
        trades = exchange.fetch_trades(symbol, limit=15)
        buy_volume_usdt = sum([t['cost'] for t in trades if t['side'] == 'buy'])
        sell_volume_usdt = sum([t['cost'] for t in trades if t['side'] == 'sell'])

        # يشترط وجود شراء فعلي منفذ بقيمة 100$ على الأقل وأكبر من البيع
        return buy_volume_usdt >= MIN_REAL_TRADES_USDT and buy_volume_usdt > sell_volume_usdt
    except Exception:
        return False

def catch_the_dip(symbol, drop_price):
    """ينتظر استقرار القاع وبداية الارتداد بعد الهبوط المفاجئ"""
    print(f"📉 هبوط مفاجئ في {symbol} عند {drop_price} | انتظار القاع والارتداد...", flush=True)
    lowest_price = drop_price
    for _ in range(15): # يراقب لمدة 30 ثانية (15 * 2 ثانية)
        try:
            time.sleep(2)
            ticker = exchange.fetch_ticker(symbol)
            current = ticker['last']
            if current < lowest_price:
                lowest_price = current # تحديث القاع الجديد إذا استمر الهبوط
            
            # حساب نسبة الارتداد من القاع
            bounce = ((current - lowest_price) / lowest_price) * 100
            if bounce >= 2.0: # إذا ارتد السعر 2% من القاع، فهذا تأكيد لبداية الصعود
                print(f"🔄 ارتداد مؤكد من القاع ({lowest_price} -> {current})! فحص السيولة...", flush=True)
                return current
        except Exception:
            pass
    return None

def manage_position(symbol, entry_price, amount):
    highest_price = entry_price
    print(f"🎯 تم الشراء في {symbol} بسعر {entry_price} | مراقبة الصعود...", flush=True)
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

# ================= 5. الرادار الذكي (صيد القيعان + البامب الحقيقي) =================
def start_bot():
    print("🔍 بدأ البوت الذكي (صيد القيعان + السيولة الحقيقية | وقف 50%)...", flush=True)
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
                
                change_percent = ((last_price - initial_prices[symbol]) / initial_prices[symbol]) * 100
                initial_prices[symbol] = last_price
                
                target_price = None
                
                # الحالة 1: هبوط مفاجئ -> انتظار القاع والارتداد
                if change_percent <= MIN_DIP_DROP:
                    target_price = catch_the_dip(symbol, last_price)
                
                # الحالة 2: بداية بامب حقيقي
                elif MIN_PUMP_PERCENT <= change_percent <= MAX_PUMP_PERCENT:
                    print(f"⚡ رصد صعود في {symbol} (+{change_percent:.2f}%) | فحص الصفقات الحقيقية...", flush=True)
                    target_price = last_price

                if target_price and check_real_liquidity(symbol):
                    limit_price = target_price * MAX_SLIPPAGE_BUY
                    amount_to_buy = TRADE_AMOUNT_USDT / limit_price
                    print(f"✅ سيولة حقيقية مؤكدة 100%! شراء {symbol} بسعر {limit_price}...", flush=True)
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
                        print("⏳ السعر ابتعد، إلغاء الأمر للسلامة.", flush=True)
                        exchange.cancel_order(order['id'], symbol)
            time.sleep(10)
        except Exception as e:
            print(f"خطأ في الاتصال: {e}", flush=True)
            time.sleep(5)

if __name__ == '__main__':
    threading.Thread(target=run_web_server, daemon=True).start()
    start_bot()
