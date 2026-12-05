import os, time, urllib.request, json
from datetime import datetime, timezone, timedelta
from collections import deque
import ccxt

ex = ccxt.gate({'apiKey': os.environ.get('GATE_API_KEY', ''), 'secret': os.environ.get('GATE_SECRET_KEY', ''), 'enableRateLimit': True, 'options': {'defaultType': 'spot'}})
USDT_AMT, IGNORE, SF = 24.0, {'USDT', 'GT', 'SNFT1'}, 'state.json'
BAD_TAGS = ('3L/', '3S/', '5L/', '5S/', 'UP/', 'DOWN/', 'BEAR/', 'BULL/')
BAD_KW = ('USELESS','GT','OKB','KCS','HT','MX','BGB','CRO','LEO','FTT','BTC','ETH','SOL','XRP','BNB','ADA','AVAX','DOT','LINK','TRX','TON','LTC','BCH','XLM','SUI','APT','NEAR','ICP','ATOM','ETC','FIL','HBAR','VET','ARB','OP','TIA','INJ','SEI','STX','IMX','ALGO','FTM','RENDER','FET','TAO','DOGE','SHIB','PEPE','FLOKI','BONK','WIF','MEME','BABY','INU','ELON','CAT','FROG','MOG','WOLF','LOBO','RUNE','PUP','DOG','APE','MONKEY','PIG','FOX','DUCK','MYRO','FUN','WIN','BET','DICE','CASINO','ROLL','POKER','LOTTO','CHZ','SANTOS','LAZIO','PORTO','BAR','PSG','JUV','AAVE','COMP','MKR','CRV','LQTY','RDNT','ALPACA','XVS','SNX','DYDX','GMX','PERP','LEND','YFI','SUSHI','UNI','CAKE','BAL','KAVA','JST','SUN','SPELL','TRU','ENA','ETHFI','MORPHO','LOAN','BORROW','STOCK','EQUITY','XSTOCK','GSTOCK','ORCL','CRM','IBM','QCOM','AVGO','MU','ARM','SMCI','TSLA','AAPL','NVDA','MSFT','AMZN','GOOGL','GOOG','META','NFLX','AMD','INTC','COIN','MSTR','HOOD','GME','AMC','SPY','QQQ','DIA','IWM','ARKK','BABA','NIO','PLTR','UBER','DIS','BA','JPM','GS','V','MA','WMT','KO','MCD','NKE','PFE','JNJ','XOM','CVX','GOLD','SLV','OIL','SPX','NDX','NAS100','US30')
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

def confirm_signal(sym, p, mode):
    try:
        ob = ex.fetch_order_book(sym, limit=5)
        if not ob['bids'] or not ob['asks'] or sum(x * y for x, y in ob['bids']) < 250: return False
        tr = ex.fetch_trades(sym, limit=30); ms = time.time() * 1000
        buys = sum(t['cost'] for t in tr if t['side'] == 'buy' and (ms - t['timestamp']) <= 180000)
        sells = sum(t['cost'] for t in tr if t['side'] == 'sell' and (ms - t['timestamp']) <= 180000)
        if buys < 180 or buys < sells * 1.2: return False
        c = ex.fetch_ohlcv(sym, '5m', limit=8)
        if len(c) < 6: return False
        co, ch, cl, cc = c[-1][1], c[-1][2], c[-1][3], c[-1][4]
        if mode == 'WICK':
            ref = max(co, c[-2][1]); drop = ((ref - cl) / ref) * 100; bnc = ((p - cl) / cl) * 100
            return drop >= 3.5 and 0.4 <= bnc <= 1.5 and (min(co, p) - cl) > abs(p - co) * 0.65
        if mode == 'LOW24':
            return cc > co and c[-2][4] < c[-2][1] and 0.4 <= ((p - co) / co) * 100 <= 1.6
        if mode == 'DIP':
            hi_r = max(x[2] for x in c[-6:-1]); dip = ((hi_r - cl) / hi_r) * 100
            return 1.5 <= dip <= 3.5 and cc > co and 0.3 <= ((p - cl) / cl) * 100 <= 1.2
        return False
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

sd = load_st()
pos, sim, bots, dips, hist, alt, wins, tot, rt = {}, sd.get('sim', {}), {}, {}, {}, {}, sd.get('wins', 0), sd.get('tot', 0), time.time()
print(f"{CYN}[{ts()}] 3-MODE FAST-WIN SNIPER (Wick + Low24 + TrendDip | +3.2% Tgt | $24) Starting...{RST}", flush=True)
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
                avg_c = (cost / qty) if qty > 0 else cp
                pos[sym] = {'entry': avg_c, 'amt': amt, 'pk_pnl': 0.0, 'tgt': 3.2}
                print(f"{CYN}[{ts()}] Resumed {sym} | Avg:{avg_c:.7f} | TgtP:{avg_c*1.032:.7f}{RST}", flush=True)
except Exception: pass

def step():
    global rt, wins, tot
    if time.time() - rt > 900: ex.load_markets(True); rt = time.time()
    for s in list(pos.keys()):
        x = pos[s]; cp = ex.fetch_ticker(s)['last']; pnl = ((cp - x['entry'])/x['entry'])*100; tgt = x.get('tgt', 3.2)
        if pnl > x.get('pk_pnl', 0.0): x['pk_pnl'] = pnl
        print(f"[{ts()}] [{s}] P:{cp} | Avg:{x['entry']:.7f} | TgtP:{x['entry']*(1+tgt/100):.7f} | PnL:{pnl:.2f}% | Peak:{x['pk_pnl']:.2f}% {'🎯' if x['pk_pnl']>=tgt else ''}", flush=True)
        if x['pk_pnl'] >= tgt and (pnl <= x['pk_pnl'] - 0.8 or pnl >= 120.0):
            sq = ex.fetch_balance().get(s.split('/')[0], {}).get('free', 0)
            if sq > 0: ex.create_market_sell_order(s, float(ex.amount_to_precision(s, sq))); wins += 1; save_st(sim, wins, tot); print(f"{CYN}[{ts()}] ✅🏆 [REAL WIN #{wins}/{tot}] {s} +{pnl:.2f}%!{RST}", flush=True)
            alt[s] = time.time(); del pos[s]
    tickers = ex.fetch_tickers()
    for s in list(sim.keys()):
        if s in tickers and tickers[s].get('last'):
            cp = tickers[s]['last']; spnl = ((cp - sim[s]['p']) / sim[s]['p']) * 100
            if spnl >= 3.2: wins += 1; del sim[s]; save_st(sim, wins, tot); print(f"{CYN}[{ts()}] 🎯✅ [WIN #{wins} من {tot}] {s} وصلت الهدف (+{spnl:.2f}%){RST}", flush=True)
            elif time.time() - sim[s]['t'] > 14400: del sim[s]; save_st(sim, wins, tot)
    for s, d in tickers.items():
        if not s.endswith('/USDT') or s in pos or s in sim or not clean(s): continue
        p, chg, vol, low24, high24 = d.get('last'), d.get('percentage'), d.get('quoteVolume'), d.get('low'), d.get('high')
        if not p or vol is None or not (40000 <= vol <= 5000000) or not low24 or not high24 or high24 <= low24 or chg is None or time.time() - alt.get(s, 0) <= 1200: continue
        if chg > 12.0 or (p - low24) / (high24 - low24) > 0.50: continue
        hl = hist.setdefault(s, deque(maxlen=15)); hl.append(p)
        mode = None
        if ((max(hl) - p) / max(hl)) * 100 >= 2.2 and confirm_signal(s, p, 'WICK'): mode = 'WICK'
        elif chg <= -4.5 and p <= low24 * 1.03:
            if s not in bots or p < bots[s]['low']: bots[s] = {'low': p, 't': time.time()}; continue
            if 0.4 <= ((p - bots[s]['low']) / bots[s]['low']) * 100 <= 1.5 and (time.time() - bots[s]['t']) <= 900:
                del bots[s]
                if confirm_signal(s, p, 'LOW24'): mode = 'LOW24'
        elif 1.5 <= chg <= 11.0:
            if s not in dips or (p > dips[s]['pk'] and dips[s]['lo'] is None): dips[s] = {'pk': p, 'lo': None, 't': time.time()}; continue
            if time.time() - dips[s]['t'] > 900: del dips[s]; continue
            dp = ((dips[s]['pk'] - p) / dips[s]['pk']) * 100
            if 1.5 <= dp <= 3.5:
                if dips[s]['lo'] is None or p < dips[s]['lo']: dips[s]['lo'] = p; continue
            if dips[s]['lo'] and p >= dips[s]['lo'] * 1.003:
                del dips[s]
                if confirm_signal(s, p, 'DIP'): mode = 'DIP'
        if mode:
            alt[s] = time.time(); tot += 1
            if ex.fetch_balance().get('USDT',{}).get('free',0) >= USDT_AMT:
                ap, fl, _ = buy_lim(s, p, USDT_AMT)
                if fl > 0: pos[s] = {'entry': ap, 'amt': fl, 'pk_pnl': 0.0, 'tgt': 3.2}; print(f"{GRN}[{ts()}] [{mode} BUY #{tot}] {s} @ {ap:.7f} | TgtP:{ap*1.032:.7f}{RST}", flush=True)
            elif len(sim) < 25: sim[s] = {'p': p, 't': time.time(), 'tgt': 3.2}; print(f"{GRN}[{ts()}] [{mode} SIGNAL #{tot}] {s} @ {p} | TgtP:{p*1.032:.7f} - Tracking{RST}", flush=True)
            save_st(sim, wins, tot); break

while True:
    try: step()
    except Exception as e: print(f"{RED}[{ts()}] Err: {e}{RST}", flush=True)
    time.sleep(5)
