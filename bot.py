import os, time, urllib.request, json
from datetime import datetime, timezone, timedelta
from collections import deque
import ccxt

ex = ccxt.gate({'apiKey': os.environ.get('GATE_API_KEY', ''), 'secret': os.environ.get('GATE_SECRET_KEY', ''), 'enableRateLimit': True, 'options': {'defaultType': 'spot'}})
USDT_AMT, IGNORE, SF = 30.0, {'USDT', 'GT', 'SNFT1'}, 'state.json'
BAD_TAGS = ('3L/', '3S/', '5L/', '5S/', 'UP/', 'DOWN/', 'BEAR/', 'BULL/')
BAD_KW = ('GT','OKB','KCS','HT','MX','BGB','CRO','LEO','FTT','BTC','ETH','SOL','XRP','BNB','ADA','AVAX','DOT','LINK','TRX','TON','LTC','BCH','XLM','SUI','APT','NEAR','ICP','ATOM','ETC','FIL','HBAR','VET','ARB','OP','TIA','INJ','SEI','STX','IMX','ALGO','FTM','RENDER','FET','TAO','DOGE','SHIB','PEPE','FLOKI','BONK','WIF','MEME','BABY','INU','ELON','CAT','FROG','MOG','WOLF','LOBO','RUNE','PUP','DOG','APE','MONKEY','PIG','FOX','DUCK','MYRO','FUN','WIN','BET','DICE','CASINO','ROLL','POKER','LOTTO','CHZ','SANTOS','LAZIO','PORTO','BAR','PSG','JUV','AAVE','COMP','MKR','CRV','LQTY','RDNT','ALPACA','XVS','SNX','DYDX','GMX','PERP','LEND','YFI','SUSHI','UNI','CAKE','BAL','KAVA','JST','SUN','SPELL','TRU','ENA','ETHFI','MORPHO','LOAN','BORROW','STOCK','EQUITY','XSTOCK','GSTOCK','ORCL','CRM','IBM','QCOM','AVGO','MU','ARM','SMCI','TSLA','AAPL','NVDA','MSFT','AMZN','GOOGL','GOOG','META','NFLX','AMD','INTC','COIN','MSTR','HOOD','GME','AMC','SPY','QQQ','DIA','IWM','ARKK','BABA','NIO','PLTR','UBER','DIS','BA','JPM','GS','V','MA','WMT','KO','MCD','NKE','PFE','JNJ','XOM','CVX','GOLD','SLV','OIL','SPX','NDX','NAS100','US30')
MEMES = set(BAD_KW)
YEL, GRN, CYN, RED, RST = '\033[1;33m', '\033[1;32m', '\033[1;36m', '\033[1;31m', '\033[0m'

def ts(): return datetime.now(timezone(timedelta(hours=3))).strftime('%H:%M:%S')
def load_st():
    try:
        if os.path.exists(SF): return json.load(open(SF))
    except Exception: pass
    return {'sim': {}, 'wins': 0, 'tot': 0}
def save_st(sim, wins, tot):
    try: json.dump({'sim': sim, 'wins': wins, 'tot': tot}, open(SF, 'w'))
    except Exception: pass

try:
    req = urllib.request.Request('https://coingecko.com', headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=10) as r:
        for c in json.loads(r.read().decode()): MEMES.add(c['symbol'].upper())
except Exception: pass

def clean(sym):
    b = sym.split('/')[0].upper()
    if any(t in sym for t in BAD_TAGS) or b in MEMES or any(k in b for k in BAD_KW) or (len(b) >= 4 and b[-1] in ('X', 'G') and b[:-1] in BAD_KW): return False
    try:
        m = ex.market(sym); inf = m.get('info', {})
        txt = f"{inf.get('name','')} {inf.get('tags','')} {inf.get('category','')}".upper()
        if any(k in txt for k in BAD_KW) or any(ms in txt.split() for ms in MEMES): return False
        dt = inf.get('delisting_time') or inf.get('delist_time')
        return m.get('active', True) and not (dt and ((float(dt)/(1000.0 if float(dt)>1e12 else 1.0)) - time.time())/3600.0 <= 120)
    except Exception: return True

def elite_score(sym, p, p2, mode):
    try:
        c = ex.fetch_ohlcv(sym, '15m', limit=20)
        if len(c) < 15: return 0
        closes = [x[4] for x in c]; ma20 = sum(closes) / len(closes)
        if p >= (ma20 + 2 * ((sum((x - ma20) ** 2 for x in closes) / len(closes)) ** 0.5)) * 0.990: return 0
        co, ch, cl, cc = c[-1][1], c[-1][2], c[-1][3], c[-1][4]; body = abs(cc - co)
        if body <= 0 or (ch - max(co, cc)) > body * 0.55: return 0
        lo4, hi4 = min(x[3] for x in c[-16:]), max(x[2] for x in c[-16:])
        if hi4 <= lo4: return 0
        pos4, c_gain = (p - lo4) / (hi4 - lo4), ((p - co) / co) * 100
        if (mode == 'BOT' and not (pos4 <= 0.32 and 0.6 <= c_gain <= 2.2)) or (mode == 'SURGE' and not (pos4 <= 0.58 and 1.4 <= c_gain <= 3.4)): return 0
        ob = ex.fetch_order_book(sym, limit=5)
        if not ob['bids'] or not ob['asks'] or ((ob['asks'][0][0] - ob['bids'][0][0]) / ob['bids'][0][0]) * 100 > 1.2 or sum(x * y for x, y in ob['bids']) < 350: return 0
        tr = ex.fetch_trades(sym, limit=45); ms = time.time() * 1000
        buys = sum(t['cost'] for t in tr if t['side'] == 'buy' and (ms - t['timestamp']) <= 300000)
        sells = sum(t['cost'] for t in tr if t['side'] == 'sell' and (ms - t['timestamp']) <= 300000)
        min_b = 700 if mode == 'BOT' else 400
        if buys < min_b or buys < sells * 2.0: return 0
        return min(100, int(55 + min(20, (buys / max(1.0, sells)) * 6) + min(15, (buys / min_b) * 8) + min(10, p2 * 2)))
    except Exception: return 0

def buy_lim(sym, p, usdt):
    lim = float(ex.price_to_precision(sym, p * 1.005))
    o = ex.create_limit_buy_order(sym, float(ex.amount_to_precision(sym, usdt / lim)), lim)
    time.sleep(3); st = ex.fetch_order(o['id'], sym); f = st.get('filled', 0)
    if f > 0:
        if st['status'] == 'open': ex.cancel_order(o['id'], sym)
        avg = st.get('average') or lim
        return avg, ex.fetch_balance().get(sym.split('/')[0], {}).get('free', f * 0.997), f * avg
    ex.cancel_order(o['id'], sym); return None, 0, 0

sd = load_st()
pos, sim, bots, hist, alt, wins, tot, rt = {}, sd.get('sim', {}), {}, {}, {}, sd.get('wins', 0), sd.get('tot', 0), time.time()
print(f"{CYN}[{ts()}] TOP-1 SNIPER ($30 | Memory: {len(sim)} Tracked, {wins}/{tot} Wins) Starting...{RST}", flush=True)
ex.load_markets()
try:
    for c, amt in ex.fetch_balance().get('free', {}).items():
        if c not in IGNORE and amt > 0 and f"{c}/USDT" in ex.markets:
            sym = f"{c}/USDT"; cp = ex.fetch_ticker(sym)['last']
            if amt * cp >= 3.0:
                bt = [t for t in ex.fetch_my_trades(sym, limit=30) if t['side']=='buy']; cost, qty = 0.0, 0.0
                for t in reversed(bt):
                    cost += t['cost']; qty += t['amount']
                    if qty >= amt * 0.98: break
                avg_c = (cost / qty) if qty > 0 else cp; dca_f = cost > 42.0
                pos[sym] = {'entry': avg_c, 'amt': amt, 'dca': dca_f, 'pk_pnl': 0.0}
                print(f"{CYN}[{ts()}] Resumed {sym} | Avg:{avg_c:.7f} | TgtP:{avg_c*(1.075 if dca_f else 1.035):.7f}{RST}", flush=True)
except Exception: pass

def step():
    global rt, wins, tot
    if time.time() - rt > 900: ex.load_markets(True); rt = time.time()
    for s in list(pos.keys()):
        x = pos[s]; cp = ex.fetch_ticker(s)['last']; pnl = ((cp - x['entry'])/x['entry'])*100; tgt = 7.5 if x['dca'] else 3.5
        if pnl > x.get('pk_pnl', 0.0): x['pk_pnl'] = pnl
        print(f"[{ts()}] [{s}] P:{cp} | Avg:{x['entry']:.7f} | TgtP:{x['entry']*(1+tgt/100):.7f} | PnL:{pnl:.2f}% | Peak:{x['pk_pnl']:.2f}% {'🎯' if x['pk_pnl']>=tgt else ''}", flush=True)
        if not x['dca'] and pnl <= -9.5 and ex.fetch_balance().get('USDT',{}).get('free',0) >= USDT_AMT:
            _, da, ds = buy_lim(s, cp, USDT_AMT)
            if da > 0: x['entry'] = ((x['entry']*x['amt'])+ds)/(x['amt']+da); x['amt']+=da; x['dca']=True; x['pk_pnl']=0.0
        if x['pk_pnl'] >= tgt and (pnl <= x['pk_pnl'] - 1.0 or pnl >= 120.0):
            sq = ex.fetch_balance().get(s.split('/')[0], {}).get('free', 0)
            if sq > 0: ex.create_market_sell_order(s, float(ex.amount_to_precision(s, sq))); wins += 1; save_st(sim, wins, tot); print(f"{CYN}[{ts()}] ✅🏆 [REAL WIN #{wins}/{tot}] {s} +{pnl:.2f}%!{RST}", flush=True)
            alt[s] = time.time(); del pos[s]
    tickers = ex.fetch_tickers()
    for s in list(sim.keys()):
        if s in tickers and tickers[s].get('last'):
            cp = tickers[s]['last']; spnl = ((cp - sim[s]['p']) / sim[s]['p']) * 100
            if spnl >= 3.5: wins += 1; del sim[s]; save_st(sim, wins, tot); print(f"{CYN}[{ts()}] 🎯✅ [WIN #{wins} من {tot}] {s} وصلت الهدف (+{spnl:.2f}%){RST}", flush=True)
            elif time.time() - sim[s]['t'] > 21600: del sim[s]; save_st(sim, wins, tot)
    cands = []
    for s, d in tickers.items():
        if not s.endswith('/USDT') or s in pos or s in sim or not clean(s): continue
        p, chg, vol, low24, high24 = d.get('last'), d.get('percentage'), d.get('quoteVolume'), d.get('low'), d.get('high')
        if not p or vol is None or not (15000 <= vol <= 3000000) or not low24 or not high24 or low24 <= 0 or chg is None or p >= high24 * 0.988 or time.time() - alt.get(s, 0) <= 1800: continue
        hl = hist.setdefault(s, deque(maxlen=12)); hl.append((p, vol)); op, ov = hl[0]; p2 = ((p - op) / op) * 100
        if 2.0 <= p2 <= 5.2 and (vol - ov) >= 400 and p <= low24 * 1.16: cands.append((p2 * 10 + (vol - ov) / 200.0, s, p, p2, 'SURGE'))
        elif vol >= 300000 and -20.0 <= chg <= 4.0 and p <= low24 * 1.05:
            if s not in bots or p < bots[s]['low']: bots[s] = {'low': p, 't': time.time()}; continue
            bnc = ((p - bots[s]['low']) / bots[s]['low']) * 100
            if 0.6 <= bnc <= 1.5 and (time.time() - bots[s]['t']) <= 600: del bots[s]; cands.append((bnc * 15, s, p, bnc, 'BOT'))
    cands.sort(reverse=True)
    for _, s, p, p2, mode in cands[:4]:
        sc = elite_score(s, p, p2, mode)
        if sc >= 85:
            alt[s] = time.time(); tot += 1; res = USDT_AMT if any(not k['dca'] for k in pos.values()) else 0.0
            if ex.fetch_balance().get('USDT',{}).get('free',0) >= USDT_AMT + res:
                ap, fl, _ = buy_lim(s, p, USDT_AMT)
                if fl > 0: pos[s] = {'entry': ap, 'amt': fl, 'dca': False, 'pk_pnl': 0.0}; print(f"{GRN}[{ts()}] [TOP-1 BUY #{tot} | Score:{sc}] {s} @ {ap:.7f} | TgtP:{ap*1.035:.7f}{RST}", flush=True)
            elif len(sim) < 25: sim[s] = {'p': p, 't': time.time()}; print(f"{GRN}[{ts()}] [SIGNAL #{tot} | Score:{sc}] {s} @ {p} | TgtP:{p*1.035:.7f} - Tracking ({len(sim)}/25){RST}", flush=True)
            save_st(sim, wins, tot); break

while True:
    try: step()
    except Exception as e: print(f"{RED}[{ts()}] Err: {e}{RST}", flush=True)
    time.sleep(10)
