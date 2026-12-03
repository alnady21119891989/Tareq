import os, time, urllib.request, json
from datetime import datetime, timezone, timedelta
from collections import deque
import ccxt

ex = ccxt.gate({'apiKey': os.environ.get('GATE_API_KEY', ''), 'secret': os.environ.get('GATE_SECRET_KEY', ''), 'enableRateLimit': True, 'options': {'defaultType': 'spot'}})
USDT_AMT, IGNORE = 20.0, {'USDT', 'GT', 'SNFT1'}
BAD_TAGS = ('3L/', '3S/', '5L/', '5S/', 'UP/', 'DOWN/', 'BEAR/', 'BULL/')
BAD_KW = ('DOGE','SHIB','PEPE','FLOKI','BONK','WIF','MEME','BABY','INU','ELON','CAT','FROG','MOG','WOLF','LOBO','RUNE','PUP','DOG','APE','MONKEY','PIG','FOX','DUCK','MYRO','FUN','WIN','BET','DICE','CASINO','ROLL','POKER','LOTTO','CHZ','SANTOS','LAZIO','PORTO','BAR','PSG','JUV','AAVE','COMP','MKR','CRV','LQTY','RDNT','ALPACA','XVS','SNX','DYDX','GMX','PERP','LEND','YFI','SUSHI','UNI','CAKE','BAL','KAVA','JST','SUN','SPELL','TRU','ENA','ETHFI','MORPHO','LOAN','BORROW','STOCK','EQUITY','XSTOCK','TSLA','AAPL','NVDA','MSFT','AMZN','GOOGL','META','NFLX','AMD','INTC','COIN','MSTR','HOOD','GME','AMC','SPY','QQQ','DIA','IWM','ARKK','BABA','NIO','PLTR','UBER','DIS','BA','JPM','GS','V','MA','WMT','KO','MCD','NKE','PFE','JNJ','XOM','CVX','GOLD','SLV','OIL','SPX','NDX','NAS100','US30')
MEMES = set(BAD_KW)
YEL, GRN, CYN, RED, RST = '\033[1;33m', '\033[1;32m', '\033[1;36m', '\033[1;31m', '\033[0m'

def ts(): return datetime.now(timezone(timedelta(hours=3))).strftime('%H:%M:%S')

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

def candle_ok(sym, p, mode):
    try:
        c = ex.fetch_ohlcv(sym, '15m', limit=16)
        if len(c) < 10: return False
        co, ch, cl, cc = c[-1][1], c[-1][2], c[-1][3], c[-1][4]
        if (ch - max(co, cc)) > abs(cc - co) * 1.1: return False
        if mode == 'CHEAP':
            lo4, hi4 = min(x[3] for x in c), max(x[2] for x in c)
            if hi4 <= lo4 or (p - lo4) / (hi4 - lo4) > 0.32: return False
            return p >= co and ((p - co) / co) * 100 <= 2.2
        return p >= co and ((p - co) / co) * 100 <= 3.5 and (p - cl) / max(1e-9, ch - cl) <= 0.70
    except Exception: return False

def flow_ok(sym, min_buy):
    try:
        ob = ex.fetch_order_book(sym, limit=5)
        if not ob['bids'] or not ob['asks']: return False
        bid, ask = ob['bids'][0][0], ob['asks'][0][0]
        if ((ask-bid)/bid)*100 > 2.0 or sum(p*q for p,q in ob['bids']) < 250: return False
        tr = ex.fetch_trades(sym, limit=30); ms = time.time()*1000
        buys = sum(t['cost'] for t in tr if t['side']=='buy' and (ms-t['timestamp'])<=300000)
        sells = sum(t['cost'] for t in tr if t['side']=='sell' and (ms-t['timestamp'])<=300000)
        return buys >= min_buy and buys > sells * 1.3
    except Exception: return False

def buy_lim(sym, p, usdt):
    lim = float(ex.price_to_precision(sym, p * 1.005))
    qty = float(ex.amount_to_precision(sym, usdt / lim))
    o = ex.create_limit_buy_order(sym, qty, lim)
    time.sleep(3); st = ex.fetch_order(o['id'], sym); f = st.get('filled', 0)
    if f > 0:
        if st['status'] == 'open': ex.cancel_order(o['id'], sym)
        avg = st.get('average') or lim
        return avg, ex.fetch_balance().get(sym.split('/')[0], {}).get('free', f * 0.997), f * avg
    ex.cancel_order(o['id'], sym); return None, 0, 0

print(f"{CYN}[{ts()}] $20 Dual-Pro (High-Liq Cheap + Low-Liq Surge) Starting...{RST}", flush=True)
ex.load_markets()
pos, bots, hist, alt, sold_mem, rt = {}, {}, {}, {}, {}, time.time()
try:
    for c, amt in ex.fetch_balance().get('free', {}).items():
        if c not in IGNORE and amt > 0 and f"{c}/USDT" in ex.markets:
            sym = f"{c}/USDT"; cp = ex.fetch_ticker(sym)['last']
            if amt * cp >= 3.0:
                bt = [t for t in ex.fetch_my_trades(sym, limit=30) if t['side']=='buy']
                cost, qty = 0.0, 0.0
                for t in reversed(bt):
                    cost += t['cost']; qty += t['amount']
                    if qty >= amt * 0.98: break
                avg_c = (cost / qty) if qty > 0 else cp
                pos[sym] = {'entry': avg_c, 'amt': amt, 'dca': cost > 28.0, 'pk_pnl': 0.0}
                print(f"{CYN}[{ts()}] Resumed {sym} | Avg:{avg_c:.7f} | DCA:{pos[sym]['dca']}{RST}", flush=True)
except Exception: pass

def step():
    global rt
    if time.time() - rt > 900: ex.load_markets(True); rt = time.time()
    for s in list(pos.keys()):
        x = pos[s]; cp = ex.fetch_ticker(s)['last']; pnl = ((cp - x['entry'])/x['entry'])*100
        tgt = 9.0 if x['dca'] else 4.8
        if pnl > x.get('pk_pnl', 0.0): x['pk_pnl'] = pnl
        print(f"[{ts()}] [{s}] P:{cp} | Avg:{x['entry']:.7f} | PnL:{pnl:.2f}% | Peak:{x['pk_pnl']:.2f}%", flush=True)
        if not x['dca'] and pnl <= -9.0 and ex.fetch_balance().get('USDT',{}).get('free',0) >= USDT_AMT:
            _, da, ds = buy_lim(s, cp, USDT_AMT)
            if da > 0: x['entry'] = ((x['entry']*x['amt'])+ds)/(x['amt']+da); x['amt']+=da; x['dca']=True; x['pk_pnl']=0.0
        if x['pk_pnl'] >= tgt and (pnl <= x['pk_pnl'] - 1.8 or pnl >= 100.0):
            sq = ex.fetch_balance().get(s.split('/')[0], {}).get('free', 0)
            if sq > 0:
                sq_clean = float(ex.amount_to_precision(s, sq))
                ex.create_market_sell_order(s, sq_clean)
                print(f"{CYN}[{ts()}] SOLD {s} ({sq_clean}) +{pnl:.2f}% (Peak:+{x['pk_pnl']:.2f}%)!{RST}", flush=True)
            alt[s] = time.time(); sold_mem[s] = {'p': cp, 't': time.time(), 'low': None}; del pos[s]
    for s, d in ex.fetch_tickers().items():
        if not s.endswith('/USDT') or s in pos or not clean(s): continue
        p, chg, vol, low24 = d.get('last'), d.get('percentage'), d.get('quoteVolume'), d.get('low')
        if not p or vol is None or vol < 25000 or not low24 or low24 <= 0 or chg is None: continue
        if s in sold_mem:
            sm = sold_mem[s]
            if time.time() - sm['t'] > 5400: del sold_mem[s]
            elif p <= sm['p'] * 0.91:
                if sm['low'] is None or p < sm['low']: sm['low'] = p
                elif p >= sm['low'] * 1.006 and candle_ok(s, p, 'CHEAP'):
                    del sold_mem[s]; alt[s] = time.time()
                    res = USDT_AMT if any(not k['dca'] for k in pos.values()) else 0.0
                    if ex.fetch_balance().get('USDT',{}).get('free',0) >= USDT_AMT + res:
                        print(f"{GRN}[{ts()}] [RE-ENTRY] {s} @ {p}{RST}", flush=True)
                        ap, fl, _ = buy_lim(s, p, USDT_AMT)
                        if fl > 0: pos[s] = {'entry': ap, 'amt': fl, 'dca': False, 'pk_pnl': 0.0}
            continue
        if time.time() - alt.get(s, 0) <= 5400: continue
        if vol >= 500000 and -18.0 <= chg <= 6.0 and p <= low24 * 1.05:
            if s not in bots or p < bots[s]['low']: bots[s] = {'low': p, 't': time.time()}; continue
            bnc = ((p - bots[s]['low']) / bots[s]['low']) * 100
            if 0.5 <= bnc <= 1.6 and (time.time() - bots[s]['t']) <= 600:
                del bots[s]; alt[s] = time.time()
                if candle_ok(s, p, 'CHEAP') and flow_ok(s, 600):
                    res = USDT_AMT if any(not k['dca'] for k in pos.values()) else 0.0
                    if ex.fetch_balance().get('USDT',{}).get('free',0) >= USDT_AMT + res:
                        print(f"{GRN}[{ts()}] [HIGH-LIQ CHEAP BUY] {s} @ {p}{RST}", flush=True)
                        ap, fl, _ = buy_lim(s, p, USDT_AMT)
                        if fl > 0: pos[s] = {'entry': ap, 'amt': fl, 'dca': False, 'pk_pnl': 0.0}
                    else: print(f"{GRN}[{ts()}] [HIGH-LIQ SIGNAL] {s} @ {p} - Busy{RST}", flush=True)
        elif 25000 <= vol < 500000 and p <= low24 * 1.15:
            hl = hist.setdefault(s, deque(maxlen=12)); hl.append((p, vol))
            op, ov = hl[0]
            p2 = ((p - op) / op) * 100
            if 1.8 <= p2 <= 5.5 and (vol - ov) >= 400:
                alt[s] = time.time()
                if candle_ok(s, p, 'SURGE') and flow_ok(s, 350):
                    res = USDT_AMT if any(not k['dca'] for k in pos.values()) else 0.0
                    if ex.fetch_balance().get('USDT',{}).get('free',0) >= USDT_AMT + res:
                        print(f"{GRN}[{ts()}] [LOW-LIQ SURGE BUY] {s} @ {p} (+{p2:.1f}%){RST}", flush=True)
                        ap, fl, _ = buy_lim(s, p, USDT_AMT)
                        if fl > 0: pos[s] = {'entry': ap, 'amt': fl, 'dca': False, 'pk_pnl': 0.0}
                    else: print(f"{GRN}[{ts()}] [SURGE SIGNAL] {s} @ {p} - Busy{RST}", flush=True)

while True:
    try: step()
    except Exception as e: print(f"{RED}[{ts()}] Err: {e}{RST}", flush=True)
    time.sleep(10)
        
