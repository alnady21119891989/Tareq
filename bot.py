import time
import urllib.request
import json
from collections import deque
import ccxt

API_KEY = '93112ba916eec98ca77830cd67b3b744'
SECRET_KEY = 'd040ee504020be52b547d27c1e3993af0d8794a2129fa2d2ffd84dd4e092824f'

exchange = ccxt.gate({'apiKey': API_KEY, 'secret': SECRET_KEY, 'enableRateLimit': True, 'options': {'defaultType': 'spot'}})

TRADE_USDT = 12.2
IGNORE_COINS = {'USDT', 'GT', 'SNFT1'} # عملات المحفظة التي يتجاهلها البوت ولا يبيعها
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
            for coin in json.loads(resp.read().decode()):
                MEME_SET.add(coin['symbol'].upper())
        print(f"Loaded {len(MEME_SET)} meme coins!", flush=True)
    except Exception:
        print("Deep meme filter active.", flush=True)

def has_coin_or_low_usdt(symbol, price):
    try:
        bal = exchange.fetch_balance()
        free_usdt = bal.get('USDT', {}).get('free', 0)
        if free_usdt < TRADE_USDT:
            return True
        base, _ = symbol.split('/')
        owned_qty = bal.get(base.upper(), {}).get('total', 0)
        if (owned_qty * price) > 3.0:
            return True
        return False
    except Exception:
        return True

def is_clean(symbol):
    base, _ = symbol.split('/')
    base = base.upper()
    if any(t in symbol for t in BAD_TAGS) or base in MEME_SET or any(k in base for k in BAD_KEYWORDS):
        return False
    try:
        m = exchange.market(symbol)
        info = m.get('info', {})
        full = f"{info.get('name', '')} {info.get('base_name', '')} {info.get('tags', '')} {info.get('category', '')}".upper()
        if any(k in full for k in BAD_KEYWORDS) or any(ms in full.split() for ms in MEME_SET):
            return False
        dt = info.get('delisting_time') or info.get('delist_time')
        if dt and ((float(dt) / (1000.0 if float(dt) > 1e12 else 1.0)) - time.time()) / 3600.0 <= 120:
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
        if ((ask - bid) / bid) * 100 > 4.0 or sum(p * q for p, q in ob['bids']) < 120:
            return False
        tr = exchange.fetch_trades(symbol, limit=25)
        now_ms = time.time() * 1000
        buys = sum(t['cost'] for t in tr if t['side'] == 'buy' and (now_ms - t['timestamp']) <= 300000)
        sells = sum(t['cost'] for t in tr if t['side'] == 'sell' and (now_ms - t['timestamp']) <= 300000)
        return buys >= 150 and buys > sells
    except Exception:
        return False

def place_limit_buy(symbol, price, usdt_amount):
    lim = price * 1.015
    order = exchange.create_limit_buy_order(symbol, usdt_amount / lim, lim)
    time.sleep(3)
    st = exchange.fetch_order(order['id'], symbol)
    filled = st.get('filled', 0)
    if filled > 0:
        if st['status'] == 'open':
            exchange.cancel_order(order['id'], symbol)
        avg = st.get('average') or lim
        return avg, filled, filled * avg
    exchange.cancel_order(order['id'], symbol)
    return None, 0, 0

def manage(symbol, entry, amt, spent, is_dca_already=False):
    rem_initial = 0.0 if is_dca_already else max(0.0, TRADE_USDT - spent)
    dca_done = is_dca_already
    print(f"Managing {symbol} | AvgEntry:{entry} | Qty:{amt} | DCA:{dca_done}", flush=True)
    while True:
        try:
            curr = exchange.fetch_ticker(symbol)['last']
            pnl = ((curr - entry) / entry) * 100
            target = 15.0 if dca_done else 10.0
            print(f"[{symbol}] Price:{curr} | Avg:{entry} | PnL:{pnl:.2f}% | Target:+{target}%", flush=True)

            if rem_initial >= 2.0 and pnl <= -2.0:
                _, t_amt, t_spent = place_limit_buy(symbol, curr, rem_initial)
                if t_amt > 0:
                    entry = ((entry * amt) + t_spent) / (amt + t_amt)
                    amt += t_amt; rem_initial = 0.0
                    print(f"Top-up done! New Avg:{entry}", flush=True)

            if not dca_done and pnl <= -10.0:
                _, dca_amt, dca_spent = place_limit_buy(symbol, curr, TRADE_USDT)
                if dca_amt > 0:
                    entry = ((entry * amt) + dca_spent) / (amt + dca_amt)
                    amt += dca_amt; dca_done = True; rem_initial = 0.0
                    print(f"DCA done! New Avg:{entry} | New Target: +15%", flush=True)

            if pnl >= target:
                exchange.create_market_sell_order(symbol, amt)
                print(f"Target +{target}% Hit ({pnl:.2f}%)! Sold 100% of Qty!", flush=True)
                break

            time.sleep(3)
        except Exception as e:
            print(f"Err: {e}", flush=True)
            time.sleep(3)

def resume_open_trade():
    """يفحص المحفظة عند بدء أي جلسة جديدة ويكمل مراقبة وبيع أي صفقة مفتوحة تلقائياً"""
    try:
        bal = exchange.fetch_balance()
        for coin, info in bal.get('total', {}).items():
            if coin in IGNORE_COINS or info <= 0:
                continue
            sym = f"{coin}/USDT"
            if sym not in exchange.markets:
                continue
            curr_p = exchange.fetch_ticker(sym)['last']
            val_usdt = info * curr_p
            if val_usdt >= 3.0:
                # حساب متوسط سعر الشراء من سجل صفقات المستخدم الأخيرة
                my_trades = exchange.fetch_my_trades(sym, limit=10)
                buy_trades = [t for t in my_trades if t['side'] == 'buy']
                if buy_trades:
                    tot_cost = sum(t['cost'] for t in buy_trades[-2:])
                    tot_qty = sum(t['amount'] for t in buy_trades[-2:])
                    avg_entry = (tot_cost / tot_qty) if tot_qty > 0 else curr_p
                    already_dca = tot_cost > 16.0
                    print(f"Resuming open trade from previous session: {sym} (Val: {val_usdt:.2f}$)", flush=True)
                    manage(sym, avg_entry, info, tot_cost, is_dca_already=already_dca)
                    return
    except Exception as e:
        print(f"Resume check note: {e}", flush=True)

def run():
    print("Continuous Auto-Resume Scalper (+10% / +15% DCA) Starting...", flush=True)
    load_all_memes()
    exchange.load_markets()
    resume_open_trade()
    lows, history, reload_t = {}, {}, time.time()
    while True:
        try:
            if time.time() - reload_t > 900:
                exchange.load_markets(True); reload_t = time.time()
            for sym, d in exchange.fetch_tickers().items():
                if not sym.endswith('/USDT') or not is_clean(sym):
                    continue
                p, chg, vol = d.get('last'), d.get('percentage'), d.get('quoteVolume')
                if not p or vol is None:
                    continue
                if chg is not None and -99.0 <= chg <= -70.0:
                    if sym not in lows or p < lows[sym]:
                        lows[sym] = p; continue
                    if ((p - lows[sym]) / lows[sym]) * 100 >= 6.0 and check_active_surge(sym):
                        if not has_coin_or_low_usdt(sym, p):
                            avg_p, filled, spent = place_limit_buy(sym, p, TRADE_USDT)
                            if filled > 0:
                                manage(sym, avg_p, filled, spent); lows.clear(); history.clear(); break
                else:
                    lows.pop(sym, None)

                if vol <= 50000:
                    if sym not in history:
                        history[sym] = deque(maxlen=30)
                    history[sym].append((p, vol))
                    old_p, old_vol = next(iter(history[sym]))
                    pump_5m = ((p - old_p) / old_p) * 100
                    if 5.0 <= pump_5m <= 11.0 and (vol - old_vol) >= 250 and check_active_surge(sym):
                        if not has_coin_or_low_usdt(sym, p):
                            print(f"Early Surge in {sym} (+{pump_5m:.1f}%)!", flush=True)
                            avg_p, filled, spent = place_limit_buy(sym, p, TRADE_USDT)
                            if filled > 0:
                                manage(sym, avg_p, filled, spent); lows.clear(); history.clear(); break
            time.sleep(10)
        except Exception as e:
            print(f"Net err: {e}", flush=True)
            time.sleep(5)

if __name__ == '__main__':
    run()
        
