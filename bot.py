import time
import urllib.request
import json
import ccxt

API_KEY = '93112ba916eec98ca77830cd67b3b744'
SECRET_KEY = 'd040ee504020be52b547d27c1e3993af0d8794a2129fa2d2ffd84dd4e092824f'

exchange = ccxt.gate({'apiKey': API_KEY, 'secret': SECRET_KEY, 'enableRateLimit': True, 'options': {'defaultType': 'spot'}})

TRADE_USDT = 12.2
BAD_TAGS = ('3L/', '3S/', '5L/', '5S/', 'UP/', 'DOWN/', 'BEAR/', 'BULL/')
MEME_SET = {
    'DOGE','SHIB','PEPE','FLOKI','BONK','WIF','MEME','BABY','INU','ELON','CAT','FROG','MOG','BOME','MEW',
    'POPCAT','BRETT','TURBO','TRUMP','PENGU','HPOS','HPOS10I','SHIRO','NEKO','KUMA','WOJAK','LADYS','COQ',
    'SLERF','NEIRO','GOAT','PNUT','FART','MUMU','PONKE','GIGA','TOSHI','MYRO','KISHU','AKITA','SAMO','HOGE'
}
BAD_KEYWORDS = (
    'DOGE','SHIB','PEPE','FLOKI','BONK','WIF','MEME','BABY','INU','ELON','CAT','FROG','MOG','SHIRO','HPOS',
    'FUN','WIN','BET','DICE','CASINO','ROLL','RLB','POKER','LOTTO','SPIN','SLOT','CHZ','SANTOS','LAZIO','PORTO',
    'BAR','PSG','JUV','ACM','ASR','OG','GAMBL','AAVE','COMP','MKR','CRV','LQTY','RDNT','ALPACA','XVS','VENUS',
    'SNX','DYDX','GMX','PERP','LEND','CREAM','YFI','SUSHI','UNI','CAKE','BAL','KAVA','JST','SUN','SPELL','TRU',
    'ENA','ETHFI','MORPHO','LOAN','INTEREST','BORROW'
)

def load_all_memes():
    try:
        req = urllib.request.Request(
            'https://coingecko.com',
            headers={'User-Agent': 'Mozilla/5.0'}
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode())
            for coin in data:
                MEME_SET.add(coin['symbol'].upper())
        print(f"Loaded {len(MEME_SET)} meme coins into blocklist!", flush=True)
    except Exception as e:
        print(f"Meme list fallback active: {e}", flush=True)

def is_clean(symbol):
    base, _ = symbol.split('/')
    base = base.upper()
    if any(t in symbol for t in BAD_TAGS) or base in MEME_SET:
        return False
    if any(k in base for k in BAD_KEYWORDS):
        return False
    try:
        m = exchange.market(symbol)
        info = m.get('info', {})
        full_text = f"{info.get('name', '')} {info.get('base_name', '')} {info.get('tags', '')} {info.get('category', '')}".upper()
        if any(k in full_text for k in BAD_KEYWORDS) or any(m_sym in full_text.split() for m_sym in MEME_SET):
            return False
        dt = info.get('delisting_time') or info.get('delist_time')
        if dt:
            ts = float(dt) / (1000.0 if float(dt) > 1e12 else 1.0)
            if (ts - time.time()) / 3600.0 <= 120:
                return False
        return m.get('active', True)
    except Exception:
        return True

def check_active_surge(symbol):
    try:
        ob = exchange.fetch_order_book(symbol, limit=5)
        if not ob['bids'] or not ob['asks']:
            return False
        bid, _ = next(iter(ob['bids']))
        ask, _ = next(iter(ob['asks']))
        if ((ask - bid) / bid) * 100 > 4.0 or sum(p * q for p, q in ob['bids']) < 150:
            return False
        
        tr = exchange.fetch_trades(symbol, limit=20)
        now_ms = time.time() * 1000
        recent_buys = sum(t['cost'] for t in tr if t['side'] == 'buy' and (now_ms - t['timestamp']) <= 120000)
        recent_sells = sum(t['cost'] for t in tr if t['side'] == 'sell' and (now_ms - t['timestamp']) <= 120000)
        return recent_buys >= 150 and recent_buys > recent_sells
    except Exception:
        return False

def place_limit_buy(symbol, price):
    lim = price * 1.02
    order = exchange.create_limit_buy_order(symbol, TRADE_USDT / lim, lim)
    time.sleep(3)
    st = exchange.fetch_order(order['id'], symbol)
    filled = st.get('filled', 0)
    if filled > 0:
        if st['status'] == 'open':
            exchange.cancel_order(order['id'], symbol)
        return st.get('average') or lim, filled
    exchange.cancel_order(order['id'], symbol)
    return None, 0

def manage(symbol, entry, amt):
    high = entry
    dca_done = False
    print(f"Bought {symbol} at {entry} | Qty:{amt}", flush=True)
    while True:
        try:
            curr = exchange.fetch_ticker(symbol)['last']
            high = max(high, curr)
            pnl = ((curr - entry) / entry) * 100
            drop = ((high - curr) / high) * 100
            print(f"[{symbol}] Price:{curr} | AvgEntry:{entry} | PnL:{pnl:.2f}% | DCA:{dca_done}", flush=True)

            # 1. التعزيز مرة واحدة إذا هبط السعر بأكثر من 10%
            if not dca_done and pnl <= -10.0:
                print(f"Drop > 10% ({pnl:.2f}%)! Executing DCA buy...", flush=True)
                dca_price, dca_amt = place_limit_buy(symbol, curr)
                if dca_amt > 0:
                    total_cost = (entry * amt) + (dca_price * dca_amt)
                    amt += dca_amt
                    entry = total_cost / amt
                    high = max(entry, curr)
                    dca_done = True
                    print(f"DCA Success! New AvgEntry:{entry} | Target now: +10% full exit", flush=True)

            # 2. إذا تم التعزيز: بيع كامل الكميات (100%) فور الوصول لربح +10%
            if dca_done and pnl >= 10.0:
                exchange.create_market_sell_order(symbol, amt)
                print(f"DCA Recovery Target +10% Hit ({pnl:.2f}%)! Sold 100% of Qty!", flush=True)
                break

            # 3. إذا لم يتم التعزيز (صعود مباشر): البيع بالوقف المتحرك العالي بعد +50% وهبوط 15% من القمة
            if not dca_done and pnl >= 50.0 and drop >= 15.0:
                exchange.create_market_sell_order(symbol, amt)
                print(f"Moonshot Trailing Stop Hit at +{pnl:.2f}% (High:{high})! Sold 100%!", flush=True)
                break

            time.sleep(3)
        except Exception as e:
            print(f"Err: {e}", flush=True)
            time.sleep(3)

def run():
    print("Smart Volume-Surge + DCA (+10% Exit) + Moonshot Radar Starting...", flush=True)
    load_all_memes()
    exchange.load_markets()
    lows, prev_p, prev_v, reload_t = {}, {}, {}, time.time()
    while True:
        try:
            if time.time() - reload_t > 900:
                exchange.load_markets(True)
                reload_t = time.time()
            for sym, d in exchange.fetch_tickers().items():
                if not sym.endswith('/USDT') or not is_clean(sym):
                    continue
                p, chg, vol = d.get('last'), d.get('percentage'), d.get('quoteVolume')
                if not p or vol is None:
                    continue
                
                if chg is not None and -99.0 <= chg <= -70.0:
                    if sym not in lows or p < lows[sym]:
                        lows[sym] = p
                        print(f"Crash: {sym} ({chg:.1f}%) Low:{p}", flush=True)
                        continue
                    if ((p - lows[sym]) / lows[sym]) * 100 >= 6.0 and check_active_surge(sym):
                        avg_p, filled = place_limit_buy(sym, p)
                        if filled > 0:
                            manage(sym, avg_p, filled)
                            lows.clear(); prev_p.clear(); prev_v.clear(); break
                else:
                    lows.pop(sym, None)

                if vol <= 50000:
                    if sym not in prev_p:
                        prev_p[sym] = p; prev_v[sym] = vol; continue
                    pump = ((p - prev_p[sym]) / prev_p[sym]) * 100
                    vol_jump = vol - prev_v[sym]
                    prev_p[sym] = p; prev_v[sym] = vol
                    
                    if 6.0 <= pump <= 22.0 and vol_jump >= 200 and check_active_surge(sym):
                        print(f"Volume Surge in {sym}! Price:+{pump:.1f}% | NewVol:+{vol_jump:.0f}$", flush=True)
                        avg_p, filled = place_limit_buy(sym, p)
                        if filled > 0:
                            manage(sym, avg_p, filled)
                            lows.clear(); prev_p.clear(); prev_v.clear(); break
            time.sleep(10)
        except Exception as e:
            print(f"Net err: {e}", flush=True)
            time.sleep(5)

if __name__ == '__main__':
    run()
