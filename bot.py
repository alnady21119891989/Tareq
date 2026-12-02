import os, time, urllib.request, json
from datetime import datetime, timezone, timedelta
from collections import deque
import ccxt

ex = ccxt.gate({'apiKey': os.environ.get('GATE_API_KEY', ''), 'secret': os.environ.get('GATE_SECRET_KEY', ''), 'enableRateLimit': True, 'options': {'defaultType': 'spot'}})
USDT_AMT, IGNORE = 10.5, {'USDT', 'GT', 'SNFT1'}
BAD_TAGS = ('3L/', '3S/', '5L/', '5S/', 'UP/', 'DOWN/', 'BEAR/', 'BULL/')
BAD_KW = ('DOGE','SHIB','PEPE','FLOKI','BONK','WIF','MEME','BABY','INU','ELON','CAT','FROG','MOG','WOLF','LOBO','RUNE','PUP','DOG','APE','MONKEY','PIG','FOX','DUCK','MYRO','FUN','WIN','BET','DICE','CASINO','ROLL','POKER','LOTTO','CHZ','SANTOS','LAZIO','PORTO','BAR','PSG','JUV','AAVE','COMP','MKR','CRV','LQTY','RDNT','ALPACA','XVS','SNX','DYDX','GMX','PERP','LEND','YFI','SUSHI','UNI','CAKE','BAL','KAVA','JST','SUN','SPELL','TRU','ENA','ETHFI','MORPHO','LOAN','BORROW','STOCK','EQUITY','XSTOCK','TSLA','AAPL','NVDA','MSFT','AMZN','GOOGL','META','NFLX','AMD','INTC','COIN','MSTR','HOOD','GME','AMC','SPY','QQQ','DIA','IWM','ARKK','BABA','NIO','PLTR','UBER','DIS','BA','JPM','GS','V','MA','WMT','KO','MCD','NKE','PFE','JNJ','XOM','CVX','GOLD','SLV','OIL','SPX','NDX','NAS100','US30')
MEMES = set(BAD_KW)
YEL, GRN, CYN, RED, RST = '\033[1;33m', '\033[1;32m', '\033[1;36m', '\033[1;31m', '\033[0m'

def ts(): return datetime.now(timezone(timedelta(hours=3))).strftime('%H:%M:%S')

def load_memes():
    try:
        req = urllib.request.Request('https://coingecko.com', headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=10) as r:
            for c in json.loads(r.read().decode()): MEMES.add(c['symbol'].upper())
    except Exception: pass

def clean(sym):
    b = sym.split('/')[0].upper()
    if any(t in sym for t in BAD_TAGS) or b in MEMES or any(k in b for k in BAD_KW): return False
    if len(b) >= 4 and b.endswith('X') and b[:-1] in BAD_KW: return False
    try:
        m = ex.market(sym); inf = m.get('info', {})
        txt = f"{inf.get('name','')} {inf.get('tags','')} {inf.get('category','')}".upper()
        if any(k in txt for k in BAD_KW) or any(ms in txt.split() for ms in MEMES): return False
        dt = inf.get('delisting_time') or inf.get('delist_time')
        if dt and ((float(dt)/(1000.0 if float(dt)>1e12 else 1.0)) - time.time())/3600.0 <= 120: return False
        return m.get('active', True)
    except Exception: return True

def trend_15m_ok(sym, p):
    try:
        c = ex.fetch_ohlcv(sym, '15m', limit=6)
        if len(c) < 4: return True
        if p < (sum(x[4] for x in c) / len(c)): return False
        if c[-2][1] > 0 and ((c[-2][4] - c[-2][1]) / c[-2][1]) * 100 <= -3.5: return False
        if c[-1][1] > 0 and ((p - c[-1][1]) / c[-1][1]) * 100 > 4.0: return False
        if c[-1][2] > c[-1][3] and (p - c[-1][3]) / (c[-1][2] - c[-1][3]) > 0.65: return False
        return True
    except Exception: return True

def surge_ok(sym):
    try:
        ob = ex.fetch_order_book(sym, limit=5)
        if not ob['bids'] or not ob['asks']: return False
        bid, ask = ob['bids'][0][0], ob['asks'][0][0]
        if ((ask-bid)/bid)*100 > 4.0 or sum(p*q for p,q in ob['bids']) < 100: return False
        tr = ex.fetch_trades(sym, limit=25); ms = time.time()*1000
        buys = sum(t['cost'] for t in tr if t['side']=='buy' and (ms-t['timestamp'])<=300000)
        sells = sum(t['cost'] for t in tr if t['side']=='sell' and (ms-t['timestamp'])<=300000)
        return buys >= 120 and buys > sells
    except Exception: return False

def buy_lim(sym, p, usdt):
    lim = p * 1.01
    o = ex.create_limit_buy_order(sym, usdt/lim, lim)
    time.sleep(3); st = ex.fetch_order(o['id'], sym); f = st.get('filled', 0)
    if f > 0:
        if st['status'] == 'open': ex.cancel_order(o['id'], sym)
        avg = st.get('average') or lim
        return avg, ex.fetch_balance().get(sym.split('/')[0], {}).get('free', f * 0.997), f * avg
    ex.cancel_order(o['id'], sym); return None, 0, 0

def resume():
    pos = {}
    try:
        for c, amt in ex.fetch_balance().get('free', {}).items():
            if c in IGNORE or amt <= 0 or f"{c}/USDT" not in ex.markets: continue
            sym = f"{c}/USDT"; cp = ex.fetch_ticker(sym)['last']
            if amt * cp >= 3.0:
                bt = [t for t in ex.fetch_my_trades(sym, limit=30) if t['side']=='buy']
                cost, qty = 0.0, 0.0
                for t in reversed(bt):
                    cost += t['cost']; qty += t['amount']
                    if qty >= amt * 0.98: break
                avg_c = (cost / qty) if qty > 0 else cp
                pos[sym] = {'entry': avg_c, 'amt': amt, 'rem': 0.0, 'dca': cost > 15.0, 'pk_pnl': 0.0}
                print(f"{CYN}[{ts()}] Resumed {sym} | Avg:{avg_c:.7f} | DCA:{pos[sym]['dca']}{RST}", flush=True)
    except Exception: pass
    return pos

print(f"{CYN}[{ts()}] Trailing-Profit Rocket Radar Starting...{RST}", flush=True)
load_memes(); ex.load_markets()
pos = resume(); lows, hist, watch, alt, sold_mem, rt = {}, {}, {}, {}, {}, time.time()
while True:
    try:
        if time.time() - rt > 900: ex.load_markets(True); rt = time.time()
        for s in list(pos.keys()):
            x = pos[s]; cp = ex.fetch_ticker(s)['last']; pnl = ((cp - x['entry'])/x['entry'])*100
            tgt = 16.0 if x['dca'] else 6.5
            if pnl > x.get('pk_pnl', 0.0): x['pk_pnl'] = pnl
            print(f"[{ts()}] [{s}] P:{cp} | Avg:{x['entry']:.7f} | PnL:{pnl:.2f}% | Peak:{x['pk_pnl']:.2f}%", flush=True)
            if x['rem'] >= 2.0 and pnl <= -2.0:
                _, ta, ts_val = buy_lim(s, cp, x['rem'])
                if ta > 0: x['entry'] = ((x['entry']*x['amt'])+ts_val)/(x['amt']+ta); x['amt']+=ta; x['rem']=0.0
            if not x['dca'] and pnl <= -10.0 and ex.fetch_balance().get('USDT',{}).get('free',0) >= USDT_AMT:
                _, da, ds = buy_lim(s, cp, USDT_AMT)
                if da > 0: x['entry'] = ((x['entry']*x['amt'])+ds)/(x['amt']+da); x['amt']+=da; x['dca']=True; x['rem']=0.0; x['pk_pnl']=0.0
            if x['pk_pnl'] >= tgt and (pnl <= x['pk_pnl'] - 2.5 or pnl >= 120.0):
                sq = ex.fetch_balance().get(s.split('/')[0], {}).get('free', 0)
                if sq > 0: ex.create_market_sell_order(s, sq); print(f"{CYN}[{ts()}] TRAILING SOLD {s} +{pnl:.2f}% (Peak:+{x['pk_pnl']:.2f}%)!{RST}", flush=True)
                alt[s] = time.time(); sold_mem[s] = {'p': cp, 't': time.time(), 'low': None}; del pos[s]
        for s, d in ex.fetch_tickers().items():
            if not s.endswith('/USDT') or s in pos or not clean(s): continue
            p, chg, vol, low24 = d.get('last'), d.get('percentage'), d.get('quoteVolume'), d.get('low')
            if not p or vol is None: continue
            if s in sold_mem:
                sm = sold_mem[s]
                if time.time() - sm['t'] > 7200: del sold_mem[s]
                elif p <= sm['p'] * 0.90:
                    if sm['low'] is None or p < sm['low']: sm['low'] = p
                    elif p >= sm['low'] * 1.006 and trend_15m_ok(s, p):
                        del sold_mem[s]; alt[s] = time.time()
                        res = USDT_AMT if any(not k['dca'] for k in pos.values()) else 0.0
                        if ex.fetch_balance().get('USDT',{}).get('free',0) >= USDT_AMT + res:
                            print(f"{GRN}[{ts()}] [RE-ENTRY -10%] {s} @ {p}{RST}", flush=True)
                            ap, fl, sp = buy_lim(s, p, USDT_AMT)
                            if fl > 0: pos[s] = {'entry': ap, 'amt': fl, 'rem': max(0.0, USDT_AMT-sp), 'dca': False, 'pk_pnl': 0.0}
                continue
            if time.time() - alt.get(s, 0) <= 7200: continue
            if s in watch:
                pw = watch[s]
                if time.time() - pw['t'] > 900: del watch[s]; continue
                if p > pw['pk'] and pw['low'] is None: pw['pk'] = p; continue
                dip = ((pw['pk'] - p)/pw['pk'])*100
                if dip > 6.5: del watch[s]; continue
                if 2.0 <= dip <= 5.5 and p <= pw['cap']:
                    if pw['low'] is None or p < pw['low']: pw['low'] = p; continue
                if pw['low'] is not None and p >= pw['low'] * 1.005 and p <= pw['cap']:
                    del watch[s]; alt[s] = time.time()
                    if not trend_15m_ok(s, p): print(f"{RED}[{ts()}] [SKIP 15m] {s} @ {p}{RST}", flush=True); continue
                    res = USDT_AMT if any(not k['dca'] for k in pos.values()) else 0.0
                    if ex.fetch_balance().get('USDT',{}).get('free',0) >= USDT_AMT + res:
                        print(f"{GRN}[{ts()}] [SCALP BUY] {s} @ {p}{RST}", flush=True)
                        ap, fl, sp = buy_lim(s, p, USDT_AMT)
                        if fl > 0: pos[s] = {'entry': ap, 'amt': fl, 'rem': max(0.0, USDT_AMT-sp), 'dca': False, 'pk_pnl': 0.0}
                    else: print(f"{GRN}[{ts()}] [SCALP SIGNAL] {s} @ {p} - Busy{RST}", flush=True)
                continue
            if low24 and low24 > 0 and p > low24 * 1.20: continue
            if chg is not None and -99.0 <= chg <= -70.0:
                if s not in lows or p < lows[s]: lows[s] = p; continue
                if ((p-lows[s])/lows[s])*100 >= 5.0 and surge_ok(s):
                    watch[s] = {'pk': p, 'cap': p, 'low': None, 't': time.time()}; print(f"{YEL}[{ts()}] [SURGE] {s} @ {p} -> Wait dip{RST}", flush=True)
            if vol <= 75000 and s not in watch:
                hl = hist.setdefault(s, deque(maxlen=30)); hl.append((p, vol))
                op, ov = hl[0]
                p5 = ((p-op)/op)*100
                if 4.0 <= p5 <= 11.0 and (vol-ov) >= 200 and surge_ok(s):
                    watch[s] = {'pk': p, 'cap': p, 'low': None, 't': time.time()}; print(f"{YEL}[{ts()}] [SURGE] {s} @ {p} (+{p5:.1f}%) -> Wait dip{RST}", flush=True)
        time.sleep(10)
    except Exception as e:
                
