import os, time, urllib.request, json
from datetime import datetime, timezone, timedelta
import ccxt

ex = ccxt.gate({'apiKey': os.environ.get('GATE_API_KEY', ''), 'secret': os.environ.get('GATE_SECRET_KEY', ''), 'enableRateLimit': True, 'options': {'defaultType': 'spot'}})
USDT_AMT, IGNORE, SF = 24.0, {'USDT', 'GT', 'SNFT1'}, 'state.json'
BAD_TAGS = ('3L/', '3S/', '5L/', '5S/', 'UP/', 'DOWN/', 'BEAR/', 'BULL/')
BAD_KW = ('USELESS','GT','OKB','KCS','HT','MX','BGB','CRO','LEO','FTT','BTC','ETH','SOL','XRP','BNB','ADA','AVAX','DOT','LINK','TRX','TON','LTC','BCH','XLM','SUI','APT','NEAR','ICP','ATOM','ETC','FIL','HBAR','VET','ARB','OP','TIA','INJ','SEI','STX','IMX','ALGO','FTM','RENDER','FET','TAO','DOGE','SHIB','PEPE','FLOKI','BONK','WIF','MEME','BABY','INU','ELON','CAT','FROG','MOG','WOLF','LOBO','RUNE','PUP','DOG','APE','MONKEY','PIG','FOX','DUCK','MYRO','FUN','WIN','BET','DICE','CASINO','ROLL','POKER','LOTTO','CHZ','SANTOS','LAZIO','PORTO','BAR','PSG','JUV','AAVE','COMP','MKR','CRV','LQTY','RDNT','ALPACA','XVS','SNX','DYDX','GMX','PERP','LEND','YFI','SUSHI','UNI','CAKE','BAL','KAVA','JST','SUN','SPELL','TRU','ENA','ETHFI','MORPHO','LOAN','BORROW','STOCK','EQUITY','XSTOCK','GSTOCK','ORCL','CRM','IBM','QCOM','AVGO','MU','ARM','SMCI','TSLA','AAPL','NVDA','MSFT','AMZN','GOOGL','GOOG','META','NFLX','AMD','INTC','COIN','MSTR','HOOD','GME','AMC','SPY','QQQ','DIA','IWM','ARKK','BABA','NIO','PLTR','UBER','DIS','BA','JPM','GS','V','MA','WMT','KO','MCD','NKE','PFE','JNJ','XOM','CVX','GOLD','SLV','OIL','SPX','NDX','NAS100','US30')
MEMES = set(BAD_KW)
GRN, CYN, RED, YEL, RST = '\033[1;32m', '\033[1;36m', '\033[1;31m', '\033[1;33m', '\033[0m'

def now_tz(): return datetime.now(timezone(timedelta(hours=3)))
def ts(): return now_tz().strftime('%H:%M:%S')
def hr_s(): return now_tz().strftime('%Y-%m-%d %H:00')
def load_st():
    try:
        if os.path.exists(SF):
            d = json.load(open(SF))
            if 'picks' in d and 'hr' in d: return d
    except Exception: pass
    return {'hr': '', 'picks': {}, 'aw': 0, 'at': 0}
def save_st(st):
    try:
        json.dump(st, open(SF, 'w'))
        os.system('git config user.name "b" && git config user.email "b@g.c" && git add state.json && git commit -m "u" >/dev/null 2>&1 && git push >/dev/null 2>&1 &')
    except Exception: pass

try:
    with urllib.request.urlopen(urllib.request.Request('https://coingecko.com', headers={'User-Agent': 'Mozilla/5.0'}), timeout=10) as r:
        for c in json.loads(r.read().decode()): MEMES.add(c['symbol'].upper())
except Exception: pass

def clean(sym):
    b = sym.split('/')[0].upper()
    if any(t in sym for t in BAD_TAGS) or b in MEMES or any(k in b for k in BAD_KW) or (len(b)>=4 and b[-1] in ('X','G') and b[:-1] in BAD_KW): return False
    try:
        m = ex.market(sym); inf = m.get('info', {}); txt = f"{inf.get('name','')} {inf.get('tags','')} {inf.get('category','')}".upper()
        if any(k in txt for k in BAD_KW) or any(ms in txt.split() for ms in MEMES): return False
        dt = inf.get('delisting_time') or inf.get('delist_time')
        return m.get('active', True) and not (dt and ((float(dt)/(1000.0 if float(dt)>1e12 else 1.0)) - time.time())/3600.0 <= 120)
    except Exception: return True

def pick_top5(tickers):
    cands = []
    for s, d in tickers.items():
        if not s.endswith('/USDT') or not clean(s): continue
        p, chg, vol, lo, hi = d.get('last'), d.get('percentage'), d.get('quoteVolume'), d.get('low'), d.get('high')
        if not p or vol is None or not (60000<=vol<=15000000) or not lo or not hi or hi<=lo or chg is None: continue
        pos_r = (p - lo) / (hi - lo)
        if 0.5 <= chg <= 12.0 and 0.25 <= pos_r <= 0.65:
            cands.append((chg * 2 + (vol / 500000.0), s, p))
    cands.sort(reverse=True); picks = {}
    for _, s, p in cands[:18]:
        try:
            ob = ex.fetch_order_book(s, limit=5)
            if not ob['bids'] or not ob['asks'] or ((ob['asks'][0][0]-ob['bids'][0][0])/ob['bids'][0][0])*100 > 0.8: continue
            c = ex.fetch_ohlcv(s, '15m', limit=20)
            if len(c)>=15 and p >= (sum(x[4] for x in c)/len(c)):
                picks[s] = {'p': p, 'pk': 0.0, 'won': False}
                if len(picks) == 5: break
        except Exception: continue
    return picks

def buy_lim(sym, p, usdt):
    lim = float(ex.price_to_precision(sym, p*1.004)); o = ex.create_limit_buy_order(sym, float(ex.amount_to_precision(sym, usdt/lim)), lim)
    time.sleep(2); st = ex.fetch_order(o['id'], sym); f = st.get('filled', 0)
    if f > 0:
        if st['status']=='open': ex.cancel_order(o['id'], sym)
        avg = st.get('average') or lim; return avg, ex.fetch_balance().get(sym.split('/')[0], {}).get('free', f*0.997), f*avg
    ex.cancel_order(o['id'], sym); return None, 0, 0

st = load_st(); pos, trk_t = {}, 0
print(f"{CYN}[{ts()}] TOP-5 HOURLY RADAR & REPORT Starting...{RST}", flush=True)
ex.load_markets()
try:
    for c, amt in ex.fetch_balance().get('free', {}).items():
        if c not in IGNORE and amt > 0 and f"{c}/USDT" in ex.markets:
            sym = f"{c}/USDT"; cp = ex.fetch_ticker(sym)['last']
            if amt*cp >= 3.0: pos[sym] = {'entry': cp, 'amt': amt, 'pk': 0.0}
except Exception: pass

def step():
    global trk_t
    tickers = ex.fetch_tickers(); cur_hr = hr_s()
    if cur_hr != st.get('hr'):
        if st.get('picks'):
            w_cnt = sum(1 for v in st['picks'].values() if v.get('won')); tot_c = len(st['picks'])
            pct = int((w_cnt / tot_c) * 100) if tot_c > 0 else 0
            st['aw'] += w_cnt; st['at'] += tot_c
            det = " | ".join(f"{k}:{'✅' if v['won'] else '❌'}(Peak:{v['pk']:+.2f}%)" for k, v in st['picks'].items())
            print(f"{CYN}=========================================\n⏰ [تقرير الساعة {st['hr']}] الناجحة: {w_cnt}/{tot_c} ({pct}%) | الكلي: {st['aw']}/{st['at']}\n📊 التفاصيل: {det}\n========================================={RST}", flush=True)
        new_p = pick_top5(tickers)
        st['hr'] = cur_hr; st['picks'] = new_p; save_st(st)
        print(f"{GRN}🚀 [أقوى 5 عملات للساعة {cur_hr}] (الهدف +2.80%):{RST}", flush=True)
        for i, (k, v) in enumerate(new_p.items(), 1): print(f"{GRN}   {i}. {k} | الدخول: {v['p']} | الهدف: {v['p']*1.028:.7f}{RST}", flush=True)
        if new_p and not pos and ex.fetch_balance().get('USDT',{}).get('free',0) >= USDT_AMT:
            top1 = next(iter(new_p)); ap, fl, _ = buy_lim(top1, new_p[top1]['p'], USDT_AMT)
            if fl > 0: pos[top1] = {'entry': ap, 'amt': fl, 'pk': 0.0}; print(f"{YEL}[{ts()}] 💰 [AUTO-BUY #1] {top1} @ {ap:.7f}{RST}", flush=True)
    for s in list(pos.keys()):
        x = pos[s]; cp = tickers.get(s, {}).get('last') or ex.fetch_ticker(s)['last']; pnl = ((cp-x['entry'])/x['entry'])*100
        if pnl > x['pk']: x['pk'] = pnl
        if x['pk'] >= 2.8 and (pnl <= x['pk']-0.6 or pnl >= 100.0):
            sq = ex.fetch_balance().get(s.split('/')[0], {}).get('free', 0)
            if sq > 0: ex.create_market_sell_order(s, float(ex.amount_to_precision(s, sq))); print(f"{CYN}[{ts()}] ✅🏆 [SOLD] {s} {pnl:+.2f}%!{RST}", flush=True)
            del pos[s]
    show = (time.time() - trk_t >= 60)
    if show: trk_t = time.time()
    for s, v in st.get('picks', {}).items():
        if s in tickers and tickers[s].get('last'):
            cp = tickers[s]['last']; pnl = ((cp - v['p']) / v['p']) * 100
            if pnl > v['pk']: v['pk'] = pnl
            if not v['won'] and pnl >= 2.8: v['won'] = True; save_st(st); print(f"{CYN}[{ts()}] 🎯✅ [نجحت ضمن الـ5] {s} وصلت الهدف ({pnl:+.2f}%)!{RST}", flush=True)
            if show: print(f"[{ts()}] [TOP-5] {s} | Now:{cp} | PnL:{pnl:+.2f}% | Peak:{v['pk']:+.2f}% {'✅' if v['won'] else ''}", flush=True)

while True:
    try: step()
    except Exception as e: print(f"{RED}[{ts()}] Err: {e}{RST}", flush=True)
    time.sleep(5)
    
