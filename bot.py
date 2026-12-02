import os, time, urllib.request, json
from datetime import datetime, timezone, timedelta
from collections import deque
import ccxt

ex = ccxt.gate({'apiKey': os.environ.get('GATE_API_KEY', ''), 'secret': os.environ.get('GATE_SECRET_KEY', ''), 'enableRateLimit': True, 'options': {'defaultType': 'spot'}})
USDT_AMT, IGNORE = 12.2, {'USDT', 'GT', 'SNFT1'}
BAD_TAGS = ('3L/', '3S/', '5L/', '5S/', 'UP/', 'DOWN/', 'BEAR/', 'BULL/')
BAD_KW = ('DOGE','SHIB','PEPE','FLOKI','BONK','WIF','MEME','BABY','INU','ELON','CAT','FROG','MOG','WOLF','LOBO','RUNE','PUP','DOG','APE','MONKEY','PIG','FOX','DUCK','FUN','WIN','BET','DICE','CASINO','ROLL','POKER','LOTTO','CHZ','SANTOS','LAZIO','PORTO','BAR','PSG','JUV','AAVE','COMP','MKR','CRV','LQTY','RDNT','ALPACA','XVS','SNX','DYDX','GMX','PERP','LEND','YFI','SUSHI','UNI','CAKE','BAL','KAVA','JST','SUN','SPELL','TRU','ENA','ETHFI','MORPHO','LOAN','BORROW')
MEMES = set(BAD_KW)

YEL, GRN, CYN, RED, RST = '\033[1;33m', '\033[1;32m', '\033[1;36m', '\033[1;31m', '\033[0m'

def ts():
    return datetime.now(timezone(timedelta(hours=3))).strftime('%H:%M:%S')

def load_memes():
    try:
        req = urllib.request.Request('https://coingecko.com', headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=10) as r:
            for c in json.loads(r.read().decode()): MEMES.add(c['symbol'].upper())
    except Exception: pass

def clean(sym):
    b, _, _ = sym.partition('/')
    b = b.upper()
    if any(t in sym for t in BAD_TAGS) or b in MEMES or any(k in b for k in BAD_KW): return False
    try:
        m = ex.market(sym); inf = m.get('info', {})
        txt = f"{inf.get('name','')} {inf.get('tags','')} {inf.get('category','')}".upper()
        if any(k in txt for k in BAD_KW) or any(ms in txt.split() for ms in MEMES): return False
        dt = inf.get('delisting_time') or inf.get('delist_time')
        if dt and ((float(dt)/(1000.0 if float(dt)>1e12 else 1.0)) - time.time())/3600.0 <= 120: return False
        return m.get('active', True)
    except Exception: return True

def surge_ok(sym):
    try:
        ob = ex.fetch_order_book(sym, limit=5)
        if not ob['bids'] or not ob['asks']: return False
        bid, _ = next(iter(ob['bids']))
        ask, _ = next(iter(ob['asks']))
        if ((ask-bid)/bid)*100 > 4.0 or sum(p*q for p,q in ob['bids']) < 120: return False
        tr = ex.fetch_trades(sym, limit=25); ms = time.time()*1000
        buys = sum(t['cost'] for t in tr if t['side']=='buy' and (ms-t['timestamp'])<=300000)
        sells = sum(t['cost'] for t in tr if t['side']=='sell' and (ms-t['timestamp'])<=300000)
        return buys >= 150 and buys > sells
    except Exception: return False

def buy_lim(sym, p, usdt):
    lim = p * 1.01
    o = ex.create_limit_buy_order(sym, usdt/lim, lim)
    time.sleep(3); st = ex.fetch_order(o['id'], sym); f = st.get('filled', 0)
    if f > 0:
        if st['status'] == 'open': ex.cancel_order(o['id'], sym)
        avg = st.get('average') or lim
        return avg, f, f*avg
    ex.cancel_order(o['id'], sym)
    return None, 0, 0

def resume():
    pos = {}
    try:
        for c, amt in ex.fetch_balance().get('total', {}).items():
            if c in IGNORE or amt <= 0 or f"{c}/USDT" not in ex.markets: continue
            sym = f"{c}/USDT"; cp = ex.fetch_ticker(sym)['last']
            if amt * cp >= 3.0:
                bt = [t for t in ex.fetch_my_trades(sym, limit=30) if t['side']=='buy']
                cost, qty = 0.0, 0.0
                for t in reversed(bt):
                    cost += t['cost']; qty += t['amount']
                    if qty >= amt * 0.98: break
                avg_c = (cost / qty) if qty > 0 else cp
                pos[sym] = {'entry': avg_c, 'amt': amt, 'rem': 0.0, 'dca': cost > 16.0}
                print(f"{CYN}[{ts()}] Resumed {sym} | TrueAvg:{avg_c:.7f} | Cost:{cost:.2f}$ | DCA:{pos[sym]['dca']}{RST}", flush=True)
    except Exception: pass
    return pos

def run():
    print(f"{CYN}[{ts()}] Balanced 30m-Base Bounce Radar Starting...{RST}", flush=True)
    load_memes(); ex.load_markets()
    pos = resume(); lows, hist, watch, alt, rt = {}, {}, {}, {}, time.time()
    while True:
        try:
            if time.time() - rt > 900: ex.load_markets(True); rt = time.time()
            for s in list(pos.keys()):
                x = pos[s]; cp = ex.fetch_ticker(s)['last']; pnl = ((cp - x['entry'])/x['entry'])*100
                tgt = 15.0 if x['dca'] else 10.0
                print(f"[{ts()}] [{s}] P:{cp} | Avg:{x['entry']:.7f} | PnL:{pnl:.2f}% | Tgt:+{tgt}%", flush=True)
                if x['rem'] >= 2.0 and pnl <= -2.0:
                    _, ta, ts_val = buy_lim(s, cp, x['rem'])
                    if ta > 0: x['entry'] = ((x['entry']*x['amt'])+ts_val)/(x['amt']+ta); x['amt']+=ta; x['rem']=0.0
                if not x['dca'] and pnl <= -10.0 and ex.fetch_balance().get('USDT',{}).get('free',0) >= USDT_AMT:
                    _, da, ds = buy_lim(s, cp, USDT_AMT)
                    if da > 0: x['entry'] = ((x['entry']*x['amt'])+ds)/(x['amt']+da); x['amt']+=da; x['dca']=True; x['rem']=0.0
                if pnl >= tgt:
                    ex.create_market_sell_order(s, x['amt']); print(f"{CYN}[{ts()}] SOLD {s} +{pnl:.2f}%!{RST}", flush=True); del pos[s]
            for s, d in ex.fetch_tickers().items():
                if not s.endswith('/USDT') or s in pos or not clean(s): continue
                p, chg, vol = d.get('last'), d.get('percentage'), d.get('quoteVolume')
                if not p or vol is None: continue
                hl = hist.setdefault(s, deque(maxlen=180))
                hl.append((time.time(), p, vol))
                base_low = min(item_p for _, item_p, _ in hl)
                if s in watch:
                    pw = watch[s]
                    if time.time() - pw['t'] > 900: del watch[s]; continue
                    if p > pw['pk'] and pw['low'] is None: pw['pk'] = p; continue
                    dip = ((pw['pk'] - p)/pw['pk'])*100
                    if dip > 6.5: del watch[s]; continue
                    if 2.0 <= dip <= 5.5 and p <= pw['cap']:
                        if pw['low'] is None or p < pw['low']: pw['low'] = p; continue
                    if pw['low'] is not None and p >= pw['low'] * 1.006 and p <= pw['cap']:
                        del watch[s]; alt[s] = time.time()
                        fu = ex.fetch_balance().get('USDT',{}).get('free',0)
                        res = sum(USDT_AMT for k in pos.values() if not k['dca'])
                        if fu >= USDT_AMT + res:
                            print(f"{GRN}[{ts()}] [BOUNCE BUY] {s} @ {p} (Low:{pw['low']} <= Cap:{pw['cap']:.6f}){RST}", flush=True)
                            ap, fl, sp = buy_lim(s, p, USDT_AMT)
                            if fl > 0: pos[s] = {'entry': ap, 'amt': fl, 'rem': max(0.0, USDT_AMT-sp), 'dca': False}
                        else: print(f"{GRN}[{ts()}] [BOUNCE SIGNAL] {s} @ {p} (Low:{pw['low']}) - Busy{RST}", flush=True)
                    continue
                if chg is not None and -99.0 <= chg <= -70.0:
                    if s not in lows or p < lows[s]: lows[s] = p; continue
                    if ((p-lows[s])/lows[s])*100 >= 6.0 and surge_ok(s) and time.time()-alt.get(s,0)>600:
                        cap_p = lows[s] * 1.065
                        watch[s] = {'pk': p, 'cap': cap_p, 'low': None, 't': time.time()}; print(f"{YEL}[{ts()}] [SURGE] {s} @ {p} (MaxBuy:{cap_p:.6f}) -> Wait dip{RST}", flush=True)
                if vol <= 50000 and s not in watch:
                    recent_5m = [(tp, tv) for tt, tp, tv in hl if time.time() - tt <= 300]
                    if recent_5m:
                        op, ov = next(iter(recent_5m))
                        p5 = ((p-op)/op)*100
                        if 5.0 <= p5 <= 11.0 and (vol-ov) >= 250 and surge_ok(s) and time.time()-alt.get(s,0)>600:
                            cap_p = base_low * 1.065
                            watch[s] = {'pk': p, 'cap': cap_p, 'low': None, 't': time.time()}; print(f"{YEL}[{ts()}] [SURGE] {s} @ {p} (+{p5:.1f}%, MaxBuy:{cap_p:.6f}) -> Wait dip{RST}", flush=True)
            time.sleep(10)
        except Exception as e: print(f"{RED}[{ts()}] Err: {e}{RST}", flush=True); time.sleep(5)

if __name__ == '__main__': run()
                                     
