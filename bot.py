import os
import time
import urllib.request
import json
from collections import deque
import ccxt

API_KEY = os.environ.get('GATE_API_KEY', '')
SECRET_KEY = os.environ.get('GATE_SECRET_KEY', '')

exchange = ccxt.gate({'apiKey': API_KEY, 'secret': SECRET_KEY, 'enableRateLimit': True, 'options': {'defaultType': 'spot'}})

TRADE_USDT = 12.2
IGNORE_COINS = {'USDT', 'GT', 'SNFT1'}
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
    lim = price * 1.01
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

def detect_all_existing_trades():
    positions = {}
    try:
        bal = exchange.fetch_balance()
        for coin, info in bal.get('total', {}).items():
            if coin in IGNORE_COINS or info <= 0:
                continue
            sym = f"{coin}/USDT"
            if sym not in exchange.markets:
                continue
            curr_p = exchange.fetch_ticker(sym)['last']
            if (info * curr_p) >= 3.0:
                my_trades = exchange.fetch_my_trades(sym, limit=10)
                buy_trades = [t for t in my_trades if t['side'] == 'buy']
                if buy_trades:
                    tot_cost = sum(t['cost'] for t in buy_trades[-2:])
                    tot_qty = sum(t['amount'] for t in buy_trades[-2:])
                    avg_entry = (tot_cost / tot_qty) if tot_qty > 0 else curr_p
                    already_dca = tot_cost > 16.0
                    positions[sym] = {
                        'entry': avg_entry, 'amt': info,
                        'rem_initial': 0.0, 'dca_done': already_dca
                    }
                    print(f"Resumed Trade #{len(positions)}: {sym} | Avg:{avg_entry} | DCA:{already_dca}", flush=True)
    except Exception as e:
        print(f"Wallet scan note: {e}", flush=True)
    return positions

def run():
    print("Pullback-Entry Smart Radar (-2.5% to -5.5% Dip Buy) Starting...", flush=True)
    load_all_memes()
    exchange.load_markets()
    active_positions = detect_all_existing_trades()
    lows, history, pullback_watch, alerted, reload_t = {}, {}, {}, {}, time.time()

    while True:
        try:
            if time.time() - reload_t > 900:
                exchange.load_markets(True); reload_t = time.time()

            for sym_p in list(active_positions.keys()):
                pos = active_positions[sym_p]
                curr_p = exchange.fetch_ticker(sym_p)['last']
                pnl = ((curr_p - pos['entry']) / pos['entry']) * 100
                target = 15.0 if pos['dca_done'] else 10.0
                print(f"[ACTIVE {sym_p}] Price:{curr_p} | Avg:{pos['entry']} | PnL:{pnl:.2f}% | Target:+{target}%", flush=True)

                if pos['rem_initial'] >= 2.0 and pnl <= -2.0:
                    _, t_amt, t_spent = place_limit_buy(sym_p, curr_p, pos['rem_initial'])
                    if t_amt > 0:
                        pos['entry'] = ((pos['entry'] * pos['amt']) + t_spent) / (pos['amt'] + t_amt)
                        pos['amt'] += t_amt; pos['rem_initial'] = 0.0

                if not pos['dca_done'] and pnl <= -10.0:
                    free_u = exchange.fetch_balance().get('USDT', {}).get('free', 0)
                    if free_u >= TRADE_USDT:
                        _, dca_amt, dca_spent = place_limit_buy(sym_p, curr_p, TRADE_USDT)
                        if dca_amt > 0:
                            pos['entry'] = ((pos['entry'] * pos['amt']) + dca_spent) / (pos['amt'] + dca_amt)
                            pos['amt'] += dca_amt; pos['dca_done'] = True; pos['rem_initial'] = 0.0
                            print(f"DCA Executed for {sym_p}! New Avg:{pos['entry']}", flush=True)

                if pnl >= target:
                    exchange.create_market_sell_order(sym_p, pos['amt'])
                    print(f"SOLD 100% of {sym_p} at +{pnl:.2f}%!", flush=True)
                    del active_positions[sym_p]

            tickers = exchange.fetch_tickers()
            for sym, d in tickers.items():
                if not sym.endswith('/USDT') or sym in active_positions or not is_clean(sym):
                    continue
                p, chg, vol = d.get('last'), d.get('percentage'), d.get('quoteVolume')
                if not p or vol is None:
                    continue

                if sym in pullback_watch:
                    pw = pullback_watch[sym]
                    if time.time() - pw['time'] > 900:
                        del pullback_watch[sym]
                        continue
                    if p > pw['peak']:
                        pw['peak'] = p
                        continue
                    dip = ((pw['peak'] - p) / pw['peak']) * 100
                    if dip > 6.5:
                        print(f"[CANCELLED] {sym} dropped too deep (-{dip:.1f}%)", flush=True)
                        del pullback_watch[sym]
                        continue
                    if 2.5 <= dip <= 5.5:
                        del pullback_watch[sym]
                        alerted[sym] = time.time()
                        free_usdt = exchange.fetch_balance().get('USDT', {}).get('free', 0)
                        needed_dca_reserve = sum(TRADE_USDT for x in active_positions.values() if not x['dca_done'])
                        if free_usdt >= (TRADE_USDT + needed_dca_reserve):
                            print(f"[PULLBACK BUY] {sym} @ {p} (Dipped -{dip:.1f}% from peak {pw['peak']})", flush=True)
                            avg_p, filled, spent = place_limit_buy(sym, p, TRADE_USDT)
                            if filled > 0:
                                active_positions[sym] = {
                                    'entry': avg_p, 'amt': filled,
                                    'rem_initial': max(0.0, TRADE_USDT - spent), 'dca_done': False
                                }
                        else:
                            print(f"[PULLBACK SIGNAL] {sym} @ {p} (-{dip:.1f}% dip from {pw['peak']}) - Waiting for USDT", flush=True)
                        continue

                if chg is not None and -99.0 <= chg <= -70.0:
                    if sym not in lows or p < lows[sym]:
                        lows[sym] = p; continue
                    bounce = ((p - lows[sym]) / lows[sym]) * 100
                    if bounce >= 6.0 and check_active_surge(sym) and (time.time() - alerted.get(sym, 0)) > 600:
                        pullback_watch[sym] = {'peak': p, 'time': time.time()}
                        print(f"[SURGE DETECTED] {sym} @ {p} (+{bounce:.1f}% bounce) -> Waiting for -2.5% dip!", flush=True)
                else:
                    
