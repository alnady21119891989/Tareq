import os, time, urllib.request, json
from datetime import datetime, timezone, timedelta
from collections import deque
import ccxt

ex = ccxt.gate({'apiKey': os.environ.get('GATE_API_KEY', ''), 'secret': os.environ.get('GATE_SECRET_KEY', ''), 'enableRateLimit': True, 'options': {'defaultType': 'spot'}})
USDT_AMT, IGNORE = 12.0, {'USDT', 'GT', 'SNFT1'}
BAD_TAGS = ('3L/', '3S/', '5L/', '5S/', 'UP/', 'DOWN/', 'BEAR/', 'BULL/')
MAJORS = ('BTC','ETH','SOL','XRP','BNB','ADA','AVAX','DOT','LINK','TRX','TON','LTC','BCH','XLM','SUI','APT','NEAR','ICP','ATOM','ETC','FIL','HBAR','VET','ARB','OP','TIA','INJ','SEI','STX','IMX','ALGO','FTM','RENDER','FET','TAO','PEPE','DOGE','SHIB')
BAD_KW = MAJORS + ('FLOKI','BONK','WIF','MEME','BABY','INU','ELON','CAT','FROG','MOG','WOLF','LOBO','RUNE','PUP','DOG','APE','MONKEY','PIG','FOX','DUCK','MYRO','FUN','WIN','BET','DICE','CASINO','ROLL','POKER','LOTTO','CHZ','SANTOS','LAZIO','PORTO','BAR','PSG','JUV','AAVE','COMP','MKR','CRV','LQTY','RDNT','ALPACA','XVS','SNX','DYDX','GMX','PERP','LEND','YFI','SUSHI','UNI','CAKE','BAL','KAVA','JST','SUN','SPELL','TRU','ENA','ETHFI','MORPHO','LOAN','BORROW','STOCK','EQUITY','XSTOCK','TSLA','AAPL','NVDA','MSFT','AMZN','GOOGL','META','NFLX','AMD','INTC','COIN','MSTR','HOOD','GME','AMC','SPY','QQQ','DIA','IWM','ARKK','BABA','NIO','PLTR','UBER','DIS','BA','JPM','GS','V','MA','WMT','KO','MCD','NKE','PFE','JNJ','XOM','CVX','GOLD','SLV','OIL','SPX','NDX','NAS100','US30')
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

def safe_zone_ok(sym, p, mode):
    try:
        c = ex.fetch_ohlcv(sym, '15m', limit=20)
        if len(c) < 15: return False
        closes = [x[4] for x in c]
        ma20 = sum(closes) / len(closes)
        ub = ma20 + 2 * ((sum((x - ma20) ** 2 for x in closes) / len(closes)) ** 0.5)
        if p >= ub * 0.998: return False
        co, ch, cl, cc = c[-1][1], c[-1][2], c[-1][3], c[-1][4]
        if (ch - max(co, cc)) > abs(cc - co) * 1.25: return False
        lo4, hi4 = min(x[3] for x in c[-16:]), max(x[2] for x in c[-16:])
        if hi4 <= lo4: return False
        pos4 = (p - lo4) / (hi4 - lo4)
        return (pos4 <= 0.45 and p >= co) if mode == 'BOT' else (pos4 <= 0.72 and p >= co and ((p - co) / co) * 100 <= 4.0)
    except Exception: return False

def flow_ok(sym, min_buy):
    try:
        ob = ex.fetch_order_book(sym, limit=5)
        if not ob['bids'] or not ob['asks']: return False
        bid, ask = ob['bids'][0][0], ob['asks'][0][0]
        if ((ask-bid)/bid)*100 > 2.5 or sum(p*q for p,q in ob['bids']) < 100: return False
        tr = ex.fetch_trades(sym, limit=30); ms = time.time()*1000
        buys = sum(t['cost'] for t in tr if t['side']=='buy' and (ms-t['timestamp'])<=300000)
        sells = sum(t['cost'] for t in tr if t['side']=='sell' and (ms-t['timestamp'])<=300000)
        return buys >= min_buy and buys > sells * 1.15
    except Exception: return False

def buy_lim(sym, p, usdt):
    lim = float(ex.price_to_precision(sym, p * 1.005))
    o = ex.create_limit_buy_order(sym, float(ex.amount_to_precision(sym, usdt / lim)), lim)
    time.sleep(3); st = ex.fetch_order(o['id'], sym); f = st.get('filled', 0)
    if f > 0:
        if st['status'] == 'open': ex.cancel_order(o['id'], sym)
        avg = st.get('average') or lim
        return avg, ex.fetch_balance().get(sym.split('/')[0], {}).get('free', f * 0.997), f * avg
    ex.cancel_order(o['id'], sym); return None, 0, 0

print(f"{CYN}[{ts()}] Fast-Altcoins Only (No BTC/ETH/SOL) Win-Tracker Starting...{RST}", flush=True)
ex.load_markets()
pos, sim, bots, hist, alt, wins, rt = {}, {}, {}, {}, {}, 0, time.time()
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
                dca_f = cost > 18.0
                pos[sym] = {'entry': avg_c, 'amt': amt, 'dca': dca_f, 'pk_pnl': 0.0}
                print(f"{CYN}[{ts()}] Resumed {sym} | Avg:{avg_c:.7f} | TgtP:{avg_c*(1.085 if dca_f else 1.04):.7f}{RST}", flush=True)
except Exception: pass

def step():
    global rt, wins
    if time.time() - rt > 900: ex.load_markets(True); rt = time.time()
    for s in list(pos.keys()):
        x = pos[s]; cp = ex.fetch_ticker(s)['last']; pnl = ((cp - x['entry'])/x['entry'])*100
        tgt = 8.5 if x['dca'] else 4.0
        if pnl > x.get('pk_pnl', 0.0): x['pk_pnl'] = pnl
        mark = "🎯 [TARGET REACHED]" if x['pk_pnl'] >= tgt else ""
        print(f"[{ts()}] [{s}] P:{cp} | Avg:{x['entry']:.7f} | TgtP:{x['entry']*(1+tgt/100):.7f} | PnL:{pnl:.2f}% | Peak:{x['pk_pnl']:.2f}% {mark}", flush=True)
        if not x['dca'] and pnl <= -9.5 and ex.fetch_balance().get('USDT',{}).get('free',0) >= USDT_AMT:
            _, da, ds = buy_lim(s, cp, USDT_AMT)
            if da > 0: x['entry'] = ((x['entry']*x['amt'])+ds)/(x['amt']+da); x['amt']+=da; x['dca']=True; x['pk_pnl']=0.0
        if x['pk_pnl'] >= tgt and (pnl <= x['pk_pnl'] - 1.5 or pnl >= 120.0):
            sq = ex.fetch_balance().get(s.split('/')[0], {}).get('free', 0)
            if sq > 0:
                ex.create_market_sell_order(s, float(ex.amount_to_precision(s, sq)))
                wins += 1
                print(f"{CYN}[{ts()}] =========================================\n✅🏆 [REAL WIN #{wins}] {s} | Buy:{x['entry']:.7f} -> Sell:{cp} | Profit:+{pnl:.2f}%!\n========================================={RST}", flush=True)
            alt[s] = time.time(); del pos[s]
    tickers = ex.fetch_tickers()
    for s in list(sim.keys()):
        if s in tickers and tickers[s].get('last'):
            cp = tickers[s]['last']; spnl = ((cp - sim[s]['p']) / sim[s]['p']) * 100
            if spnl >= 4.0:
                wins += 1
                print(f"{CYN}[{ts()}] =========================================\n🎯✅ [SIGNAL WIN #{wins}] {s} وصلت الهدف! Buy:{sim[s]['p']:.7f} -> Now:{cp} (+{spnl:.2f}%)\n========================================={RST}", flush=True)
                del sim[s]
            elif time.time() - sim[s]['t'] > 14400: del sim[s]
    for s, d in tickers.items():
        if not s.endswith('/USDT') or s in pos or not clean(s): continue
        p, chg, vol, low24, high24 = d.get('last'), d.get('percentage'), d.get('quoteVolume'), d.get('low'), d.get('high')
        if not p or vol is None or not (12000 <= vol <= 3000000) or not low24 or not high24 or low24 <= 0 or chg is None or p >= high24 * 0.994: continue
        if time.time() - alt.get(s, 0) <= 900: continue
        hl = hist.setdefault(s, deque(maxlen=12)); hl.append((p, vol))
        op, ov = hl[0]; p2 = ((p - op) / op) * 100
        res = USDT_AMT if any(not k['dca'] for k in pos.values()) else 0.0
        if 1.2 <= p2 <= 6.5 and (vol - ov) >= 120 and p <= low24 * 1.22:
            if safe_zone_ok(s, p, 'SURGE') and flow_ok(s, 100):
                alt[s] = time.time()
                if ex.fetch_balance().get('USDT',{}).get('free',0) >= USDT_AMT + res:
                    ap, fl, _ = buy_lim(s, p, USDT_AMT)
                    if fl > 0: pos[s] = {'entry': ap, 'amt': fl, 'dca': False, 'pk_pnl': 0.0}; print(f"{GRN}[{ts()}] [SAFE ROCKET BUY] {s} @ {ap:.7f} | TgtP:{ap*1.04:.7f}{RST}", flush=True)
                else: sim[s] = {'p': p, 't': time.time()}; print(f"{GRN}[{ts()}] [ROCKET SIGNAL] {s} @ {p} | TgtP:{p*1.04:.7f} - Tracking{RST}", flush=True)
        elif vol >= 150000 and -22.0 <= chg <= 6.0 and p <= low24 * 1.08:
            if s not in bots or p < bots[s]['low']: bots[s] = {'low': p, 't': time.time()}; continue
            if 0.4 <= ((p - bots[s]['low']) / bots[s]['low']) * 100 <= 1.8 and (time.time() - bots[s]['t']) <= 600:
                del bots[s]
                if safe_zone_ok(s, p, 'BOT') and flow_ok(s, 250):
                    alt[s] = time.time()
                    if ex.fetch_balance().get('USDT',{}).get('free',0) >= USDT_AMT + res:
                        ap, fl, _ = buy_lim(s, p, USDT_AMT)
                        if fl > 0: pos[s] = {'entry': ap, 'amt': fl, 'dca': False, 'pk_pnl': 0.0}; print(f"{GRN}[{ts()}] [BOTTOM BUY] {s} @ {ap:.7f} | TgtP:{ap*1.04:.7f}{RST}", flush=True)
                    else: sim[s] = {'p': p, 't': time.time()}; print(f"{GRN}[{ts()}] [BOTTOM SIGNAL] {s} @ {p} | TgtP:{p*1.04:.7f} - Tracking{RST}", flush=True)

while True:
    try: step()
