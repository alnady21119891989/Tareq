import time
import ccxt

API_KEY = '93112ba916eec98ca77830cd67b3b744'
SECRET_KEY = 'd040ee504020be52b547d27c1e3993af0d8794a2129fa2d2ffd84dd4e092824f'

exchange = ccxt.gate({'apiKey': API_KEY, 'secret': SECRET_KEY, 'enableRateLimit': True, 'options': {'defaultType': 'spot'}})

TRADE_USDT = 12.2
BAD_TAGS = ('3L/', '3S/', '5L/', '5S/', 'UP/', 'DOWN/', 'BEAR/', 'BULL/')
BAD_KEYWORDS = (
    'DOGE','SHIB','PEPE','FLOKI','BONK','WIF','MEME','BABY','INU','ELON','CAT','FROG','MOG','BOME','MEW',
    'POPCAT','BRETT','TURBO','TRUMP','PENGU','HPOS','SONIC','OBAMA','HARRY','POTTER','WOJAK','LADYS','COQ',
    'SLERF','NEIRO','GOAT','PNUT','FART','MUMU','PONKE','GIGA','TOSHI','MYRO','KISHU','AKITA','SAMO','HOGE',
    'FUN','WIN','BET','DICE','CASINO','ROLL','RLB','POKER','LOTTO','SPIN','SLOT','CHZ','SANTOS','LAZIO','PORTO',
    'BAR','PSG','JUV','ACM','ASR','OG','GAMBL','AAVE','COMP','MKR','CRV','LQTY','RDNT','ALPACA','XVS','VENUS',
    'SNX','DYDX','GMX','PERP','LEND','CREAM','YFI','SUSHI','UNI','CAKE','BAL','KAVA','JST','SUN','SPELL','TRU',
    'ENA','ETHFI','MORPHO','LOAN','INTEREST','BORROW'
)

def is_clean(symbol):
    base, _ = symbol.split('/')
    base = base.upper()
    if any(t in symbol for t in BAD_TAGS):
        return False
    if any(k in base for k in BAD_KEYWORDS):
        return False
    try:
        m = exchange.market(symbol)
        info = m.get('info', {})
        # فحص الاسم الكامل للعملة وتصنيفها داخل بيانات Gate.io
        full_text = f"{info.get('name', '')} {info.get('base_name', '')} {info.get('tags', '')} {info.get('category', '')}".upper()
        if any(k in full_text for k in BAD_KEYWORDS):
            return False
        dt = info.get('delisting_time') or info.get('delist_time')
        if dt:
            ts = float(dt) / (1000.0 if float(dt) > 1e12 else 1.0)
            if (ts - time.time()) / 3600.0 <= 120:
                return False
        return m.get('active', True)
    except Exception:
        return True

def check_liq(symbol):
    try:
        ob = exchange.fetch_order_book(symbol, limit=5)
        if not ob['bids'] or not ob['asks']:
            return False
        bid, _ = next(iter(ob['bids']))
        ask, _ = next(iter(ob['asks']))
        if ((ask - bid) / bid) * 100 > 5.0 or sum(p * q for p, q in ob['bids']) < 100:
            return False
        tr = exchange.fetch_trades(symbol, limit=20)
        buys = sum(t['cost'] for t in tr if t['side'] == 'buy')
        sells = sum(t['cost'] for t in tr if t['side'] == 'sell')
        return buys >= 100 and buys > sells
    except Exception:
        return False

def manage(symbol, entry, amt, is_crash):
    high = entry
    half_sold = False
    print(f"Bought {symbol} at {entry} | CrashMode={is_crash}", flush=True)
    while True:
        try:
            curr = exchange.fetch_ticker(symbol)['last']
            high = max(high, curr)
            pnl = ((curr - entry) / entry) * 100
            drop = ((high - curr) / high) * 100
            print(f"[{symbol}] Price:{curr} | PnL:{pnl:.2f}%", flush=True)
            if is_crash and pnl >= 50.0:
                exchange.create_market_sell_order(symbol, amt)
                print("Sold 100% at +50%!", flush=True)
                break
            if not is_crash:
                if not half_sold and pnl >= 50.0:
                    exchange.create_market_sell_order(symbol, amt / 2.0)
                    amt /= 2.0
                    half_sold = True
                if half_sold and pnl >= 100.0 and drop >= 15.0:
                    exchange.create_market_sell_order(symbol, amt)
                    print("Sold remaining 50% after moonshot!", flush=True)
                    break
            time.sleep(3)
        except Exception as e:
            print(f"Err: {e}", flush=True)
            time.sleep(3)

def buy_now(symbol, price, is_crash):
    lim = price * 1.02
    order = exchange.create_limit_buy_order(symbol, TRADE_USDT / lim, lim)
    time.sleep(3)
    st = exchange.fetch_order(order['id'], symbol)
    filled = st.get('filled', 0)
    if filled > 0:
        if st['status'] == 'open':
            exchange.cancel_order(order['id'], symbol)
        manage(symbol, st.get('average') or lim, filled, is_crash)
        return True
    exchange.cancel_order(order['id'], symbol)
    return False

def run():
    print("Deep-Filtered Radar Started (Blocks Hidden Meme/Gambling/Riba)...", flush=True)
    exchange.load_markets()
    lows, prev, reload_t = {}, {}, time.time()
    while True:
        try:
            if time.time() - reload_t > 900:
                exchange.load_markets(True)
                reload_t = time.time()
            for sym, d in exchange.fetch_tickers().items():
                if not sym.endswith('/USDT') or not is_clean(sym):
                    continue
                p, chg, vol = d.get('last'), d.get('percentage'), d.get('quoteVolume')
                if not p:
                    continue
                if chg is not None and -99.0 <= chg <= -70.0:
                    if sym not in lows or p < lows[sym]:
                        lows[sym] = p
                        print(f"Crash: {sym} ({chg:.1f}%) Low:{p}", flush=True)
                        continue
                    if ((p - lows[sym]) / lows[sym]) * 100 >= 6.0 and check_liq(sym):
                        if buy_now(sym, p, True):
                            lows.clear(); prev.clear(); break
                else:
                    lows.pop(sym, None)
                if vol is not None and vol <= 50000:
                    if sym not in prev:
                        prev[sym] = p; continue
                    pump = ((p - prev[sym]) / prev[sym]) * 100
                    prev[sym] = p
                    if 6.0 <= pump <= 22.0 and check_liq(sym):
                        if buy_now(sym, p, False):
                            lows.clear(); prev.clear(); break
            time.sleep(10)
        except Exception as e:
            print(f"Net err: {e}", flush=True)
            time.sleep(5)

if __name__ == '__main__':
    run()
            
