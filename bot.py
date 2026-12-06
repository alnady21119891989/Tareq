import os, time, urllib.request, json, ccxt
from datetime import datetime, timezone, timedelta
from collections import deque

ex = ccxt.gate({'apiKey': os.environ.get('GATE_API_KEY', ''), 'secret': os.environ.get('GATE_SECRET_KEY', ''), 'enableRateLimit': True, 'options': {'defaultType': 'spot'}})
USDT_AMT, CRASH_AMT, IGNORE, SF = 20.0, 10.0, {'USDT', 'GT', 'SNFT1'}, 'state.json'
BAD_TAGS = ('3L/', '3S/', '5L/', '5S/', 'UP/', 'DOWN/', 'BEAR/', 'BULL/')
BAD_KW = ('USELESS','GT','OKB','KCS','HT','MX','BGB','CRO','LEO','FTT','BTC','ETH','SOL','XRP','BNB','ADA','AVAX','DOT','LINK','TRX','TON','LTC','BCH','XLM','SUI','APT','NEAR','ICP','ATOM','ETC','FIL','HBAR','VET','ARB','OP','TIA','INJ','SEI','STX','IMX','ALGO','FTM','RENDER','FET','TAO','DOGE','SHIB','PEPE','FLOKI','BONK','WIF','MEME','BABY','INU','ELON','CAT','FROG','MOG','WOLF','LOBO','RUNE','PUP','DOG','APE','MONKEY','PIG','FOX','DUCK','MYRO','FUN','WIN','BET','DICE','CASINO','ROLL','POKER','LOTTO','CHZ','SANTOS','LAZIO','PORTO','BAR','PSG','JUV','AAVE','COMP','MKR','CRV','LQTY','RDNT','ALPACA','XVS','SNX','DYDX','GMX','PERP','LEND','YFI','SUSHI','UNI','CAKE','BAL','KAVA','JST','SUN','SPELL','TRU','ENA','ETHFI','MORPHO','LOAN','BORROW','STOCK','EQUITY','XSTOCK','GSTOCK','ORCL','CRM','IBM','QCOM','AVGO','MU','ARM','SMCI','TSLA','AAPL','NVDA','MSFT','AMZN','GOOGL','GOOG','META','NFLX','AMD','INTC','COIN','MSTR','HOOD','GME','AMC','SPY','QQQ','DIA','IWM','ARKK','BABA','NIO','PLTR','UBER','DIS','BA','JPM','GS','V','MA','WMT','KO','MCD','NKE','PFE','JNJ','XOM','CVX','GOLD','SLV','OIL','SPX','NDX','NAS100','US30')
MEMES = set(BAD_KW)
GRN, CYN, RED, RST = '\033[1;32m', '\033[1;36m', '\033[1;31m', '\033[0m'

def nz(): return datetime.now(timezone(timedelta(hours=3)))
def ts(): return nz().strftime('%H:%M:%S')
def ds(): return nz().strftime('%Y-%m-%d')
def hs(): return nz().strftime('%Y-%m-%d %H:00')
def ld():
    try: return json.load(open(SF))
    except Exception: return {'d': ds(), 'h': hs(), 'sim': {}, 'dw': 0, 'dt': 0, 'hw': 0, 'ht': 0, 'aw': 0, 'at': 0}
def sv(st, p=False):
    try:
        json.dump(st, open(SF, 'w'))
        if p: os.system('git config user.name b && git config user.email b@g.c && git add state.json && git commit -m u >/dev/null 2>&1 && git push >/dev/null 2>&1 &')
    except Exception: pass

try:
    req = urllib.request.Request('https://coingecko.com', headers={'User-Agent': 'Mozilla/5.0'})
    for c in json.loads(urllib.request.urlopen(req, timeout=10).read().decode()): MEMES.add(c['symbol'].upper())
except Exception: pass

def cln(s):
    b = s.split('/')[0].upper()
    if any(t in s for t in BAD_TAGS) or b in MEMES or any(k in b for k in BAD_KW) or (len(b) >= 4 and b[-1] in ('X', 'G') and b[:-1] in BAD_KW): return False
    try:
        m = ex.market(s); inf = m.get('info', {}); txt = f"{inf.get('name','')} {inf.get('tags','')} {inf.get('category','')}".upper()
        if any(k in txt for k in BAD_KW) or any(ms in txt.split() for ms in MEMES): return False
        dt = inf.get('delisting_time') or inf.get('delist_time')
        return m.get('active', True) and not (dt and ((float(dt)/(1000.0 if float(dt)>1e12 else 1.0)) - time.time())/3600.0 <= 120)
    except Exception: return True

def ok(s, p, cm=False):
    try:
        ob = ex.fetch_order_book(s, limit=5)
        if not ob['bids'] or not ob['asks'] or ((ob['asks'][0][0]-ob['bids'][0][0])/ob['bids'][0][0])*100 > (1.5 if cm else 1.0) or sum(x*y for x,y in ob['bids']) < 150: return False
        tr = ex.fetch_trades(s, limit=35); ms = time.time()*1000
        buys = sum(t['cost'] for t in tr if t['side']=='buy' and (ms-t['timestamp'])<=300000)
        sells = sum(t['cost'] for t in tr if t['side']=='sell' and (ms-t['timestamp'])<=300000)
        if buys < (100 if cm else 60) or buys < sells*(1.5 if cm else 1.15): return False
        c = ex.fetch_ohlcv(s, '15m', limit=20)
        if len(c) < 15: return False
        cl = [x[4] for x in c]; co, ch, cc = c[-1][1], c[-1][2], c[-1][4]
        return (cc > co and (ch-cc) <= (cc-co)*0.7) if cm else (p >= (sum(cl)/len(cl))*0.998 and cc >= co and (ch-cc) <= (cc-co)*0.8)
    except Exception: return False

def buy(s, p, u):
    lim = float(ex.price_to_precision(s, p*1.005))
    o = ex.create_limit_buy_order(s, float(ex.amount_to_precision(s, u/lim)), lim)
    time.sleep(2); st = ex.fetch_order(o['id'], s); f = st.get('filled', 0)
    if f > 0:
        if st['status'] == 'open': ex.cancel_order(o['id'], s)
        avg = st.get('average') or lim
        return avg, ex.fetch_balance().get(s.split('/')[0], {}).get('free', f*0.997)
    ex.cancel_order(o['id'], s); return None, 0

st = ld(); pos, hist, crsh, alt, rt, tt, ht = {}, {}, {}, {}, time.time(), 0, time.time()
print(f"{CYN}[{ts()}] 24/7 SCALPER ($20/$10) | المسترجع: {len(st['sim'])}{RST}", flush=True)
ex.load_markets()
try:
    for c, a in ex.fetch_balance().get('free', {}).items():
        if c not in IGNORE and a > 0 and f"{c}/USDT" in ex.markets and a*ex.fetch_ticker(f"{c}/USDT")['last'] >= 3.0:
            s = f"{c}/USDT"; bt = [t for t in ex.fetch_my_trades(s, limit=30) if t['side']=='buy']; cost = qty = 0.0
            for t in reversed(bt):
                cost += t['cost']; qty += t['amount']
                if qty >= a*0.98: break
            pos[s] = {'e': (cost/qty) if qty>0 else ex.fetch_ticker(s)['last'], 'pk': 0.0, 't': 2.8}
except Exception: pass

def step():
    global rt, tt, ht
    if hs() != st.get('h'):
        print(f"{CYN}⏰ [تقرير الساعة {st.get('h')}] الناجحة: {st['hw']}/{st['ht']} | مراقبة: {len(st['sim'])}{RST}", flush=True)
        st['h'], st['hw'], st['ht'] = hs(), 0, 0; sv(st, True)
    if ds() != st.get('d'):
        print(f"{CYN}📅 [تقرير اليوم {st.get('d')}] الناجحة: {st['dw']}/{st['dt']} | الكلي: {st['aw']}/{st['at']}{RST}", flush=True)
        st['d'], st['dw'], st['dt'] = ds(), 0, 0; sv(st, True)
    if time.time()-rt > 900: ex.load_markets(True); rt = time.time()
    if time.time()-ht >= 300: ht = time.time(); print(f"[{ts()}] 💓 نشط | اليوم: {st['dw']}/{st['dt']} | مراقبة: {len(st['sim'])}", flush=True)
    for s in list(pos.keys()):
        x = pos[s]; cp = ex.fetch_ticker(s)['last']; pnl = ((cp-x['e'])/x['e'])*100; x['pk'] = max(x['pk'], pnl)
        print(f"[{ts()}] [{s}] P:{cp} | Avg:{x['e']:.7f} | Tgt:{x['e']*(1+x['t']/100):.7f} | PnL:{pnl:+.2f}% | Pk:{x['pk']:+.2f}% {'🎯' if x['pk']>=x['t'] else ''}", flush=True)
        if x['pk'] >= x['t'] and (pnl <= x['pk']-0.8 or pnl >= 120.0):
            sq = ex.fetch_balance().get(s.split('/')[0], {}).get('free', 0)
            if sq > 0: ex.create_market_sell_order(s, float(ex.amount_to_precision(s, sq))); st['hw']+=1; st['dw']+=1; st['aw']+=1; sv(st, True); print(f"{CYN}[{ts()}] ✅🏆 [نجاح #{st['dw']}] {s} {pnl:+.2f}%!{RST}", flush=True)
            alt[s] = time.time(); del pos[s]
    tk = ex.fetch_tickers(); sh = (time.time()-tt >= 30)
    if sh: tt = time.time()
    for s in list(st['sim'].keys()):
        if s in tk and tk[s].get('last'):
            cp = tk[s]['last']; ep = st['sim'][s]['p']; sp = ((cp-ep)/ep)*100; st['sim'][s]['pk'] = max(st['sim'][s].get('pk', 0.0), sp)
            if sh: print(f"[{ts()}] [TRACK] {s} | Entry:{ep:.7f} | Now:{cp} | PnL:{sp:+.2f}% | Pk:{st['sim'][s]['pk']:+.2f}%", flush=True)
            if sp >= st['sim'][s].get('t', 2.8): st['hw']+=1; st['dw']+=1; st['aw']+=1; del st['sim'][s]; sv(st, True); print(f"{CYN}[{ts()}] 🎯✅ [نجاح #{st['dw']}] {s} ({sp:+.2f}%){RST}", flush=True)
            elif time.time()-st['sim'][s]['tm'] > 21600: del st['sim'][s]; sv(st, False)
    for s, d in tk.items():
        if not s.endswith('/USDT') or s in pos or s in st['sim'] or not cln(s): continue
        p, chg, vol, lo, hi = d.get('last'), d.get('percentage'), d.get('quoteVolume'), d.get('low'), d.get('high')
        if not p or vol is None or not (40000<=vol<=15000000) or not lo or not hi or hi<=lo or chg is None or time.time()-alt.get(s,0)<=600: continue
        if -90.0 <= chg <= -40.0 and p <= lo*1.25:
            if s not in crsh or p < crsh[s]['lo']: crsh[s] = {'lo': p, 'tm': time.time()}; continue
            if 3.0 <= ((p-crsh[s]['lo'])/crsh[s]['lo'])*100 <= 12.0 and time.time()-crsh[s]['tm'] >= 300 and ok(s, p, True):
                del crsh[s]; alt[s] = time.time(); st['ht']+=1; st['dt']+=1; st['at']+=1
                if ex.fetch_balance().get('USDT',{}).get('free',0) >= CRASH_AMT:
                    ap, fl = buy(s, p, CRASH_AMT)
                    if fl > 0: pos[s] = {'e': ap, 'pk': 0.0, 't': 5.0}; print(f"{GRN}[{ts()}] [CRASH BUY #{st['dt']}] {s} @ {ap:.7f}{RST}", flush=True)
                else: st['sim'][s] = {'p': p, 'tm': time.time(), 'pk': 0.0, 't': 5.0}; print(f"{GRN}[{ts()}] [CRASH SIG #{st['dt']}] {s} @ {p}{RST}", flush=True)
                sv(st, True); break
        if not (-2.0 <= chg <= 15.0) or (p-lo)/(hi-lo) > 0.65: continue
        hl = hist.setdefault(s, deque(maxlen=12)); hl.append((p, vol)); op, ov = hl[0]; p2 = ((p-op)/op)*100
        if 0.9 <= p2 <= 4.0 and (vol-ov) >= 100 and ok(s, p, False):
            alt[s] = time.time(); st['ht']+=1; st['dt']+=1; st['at']+=1
            if ex.fetch_balance().get('USDT',{}).get('free',0) >= USDT_AMT:
                ap, fl = buy(s, p, USDT_AMT)
                if fl > 0: pos[s] = {'e': ap, 'pk': 0.0, 't': 2.8}; print(f"{GRN}[{ts()}] [BUY #{st['dt']}] {s} @ {ap:.7f}{RST}", flush=True)
            else: st['sim'][s] = {'p': p, 'tm': time.time(), 'pk': 0.0, 't': 2.8}; print(f"{GRN}[{ts()}] [SIG #{st['dt']}] {s} @ {p}{RST}", flush=True)
            sv(st, True); break

while True:
    try: step()
    except Exception as e: print(f"{RED}[{ts()}] Err: {e}{RST}", flush=True)
    time.sleep(5)
