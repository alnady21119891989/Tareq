import os, time, urllib.request, json
from datetime import datetime, timezone, timedelta
import ccxt

ex = ccxt.gate({'apiKey': os.environ.get('GATE_API_KEY', ''), 'secret': os.environ.get('GATE_SECRET_KEY', ''), 'enableRateLimit': True, 'options': {'defaultType': 'spot'}})
USDT_AMT, IGNORE, SF = 20.0, {'USDT', 'GT', 'SNFT1'}, 'state.json'
BAD_TAGS = ('3L/', '3S/', '5L/', '5S/', 'UP/', 'DOWN/', 'BEAR/', 'BULL/')
BAD_KW = ('USELESS','GT','OKB','KCS','HT','MX','BGB','CRO','LEO','FTT','BTC','ETH','SOL','XRP','BNB','ADA','AVAX','DOT','LINK','TRX','TON','LTC','BCH','XLM','SUI','APT','NEAR','ICP','ATOM','ETC','FIL','HBAR','VET','ARB','OP','TIA','INJ','SEI','STX','IMX','ALGO','FTM','RENDER','FET','TAO','DOGE','SHIB','PEPE','FLOKI','BONK','WIF','MEME','BABY','INU','ELON','CAT','FROG','MOG','WOLF','LOBO','RUNE','PUP','DOG','APE','MONKEY','PIG','FOX','DUCK','MYRO','FUN','WIN','BET','DICE','CASINO','ROLL','POKER','LOTTO','CHZ','SANTOS','LAZIO','PORTO','BAR','PSG','JUV','AAVE','COMP','MKR','CRV','LQTY','RDNT','ALPACA','XVS','SNX','DYDX','GMX','PERP','LEND','YFI','SUSHI','UNI','CAKE','BAL','KAVA','JST','SUN','SPELL','TRU','ENA','ETHFI','MORPHO','LOAN','BORROW','STOCK','EQUITY','XSTOCK','GSTOCK','ORCL','CRM','IBM','QCOM','AVGO','MU','ARM','SMCI','TSLA','AAPL','NVDA','MSFT','AMZN','GOOGL','GOOG','META','NFLX','AMD','INTC','COIN','MSTR','HOOD','GME','AMC','SPY','QQQ','DIA','IWM','ARKK','BABA','NIO','PLTR','UBER','DIS','BA','JPM','GS','V','MA','WMT','KO','MCD','NKE','PFE','JNJ','XOM','CVX','GOLD','SLV','OIL','SPX','NDX','NAS100','US30')
MEMES = set(BAD_KW)
GRN, CYN, YEL, MAG, WHT, RED, RST = '\033[1;32m', '\033[1;36m', '\033[1;33m', '\033[1;35m', '\033[1;97m', '\033[1;31m', '\033[0m'
COLS = [GRN, CYN, YEL, MAG, WHT]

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

def candle_bounce_ok(sym, p):
    try:
        c = ex.fetch_ohlcv(sym, '5m', limit=5)
        if len(c) < 3: return False
        co, ch, cl, cc = c[-1][1], c[-1][2], c[-1][3], c[-1][4]
        return cc > co and p >= cl * 1.003 and (min(co, cc) - cl) >= abs(cc - co) * 0.3
    except Exception: return False

def pick_top5(tickers):
    cands = []
    for s, d in tickers.items():
        if not s.endswith('/USDT') or not clean(s): continue
        p, chg, vol, lo, hi = d.get('last'), d.get('percentage'), d.get('quoteVolume'), d.get('low'), d.get('high')
        if not p or vol is None or not (80000<=vol<=15000000) or not lo or not hi or hi<=lo or chg is None: continue
        if 0.8 <= chg <= 14.0 and 0.25 <= (p - lo) / (hi - lo) <= 0.65: cands.append((chg * 2 + (vol / 500000.0), s, p))
    cands.sort(reverse=True); picks = {}
    for _, s, p in cands[:18]:
        try:
            ob = ex.fetch_order_book(s, limit=5)
            if not ob['bids'] or not ob['asks'] or ((ob['asks'][0][0]-ob['bids'][0][0])/ob['bids'][0][0])*100 > 0.8: continue
            c = ex.fetch_ohlcv(s, '15m', limit=20)
            if len(c)>=15 and p >= (sum(x[4] for x in c)/len(c)) and c[-1][4] >= c[-1][1]:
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
print(f"{CYN}[{ts()}] COLORED TOP-5 SNIPER ($20 Per Trade | +2.5% Trailing) Starting...{RST}", flush=True)
ex.load_markets()
try:
    for c, amt in ex.fetch_balance().get('free', {}).items():
        if c not in IGNORE and amt > 0 and f"{c}/USDT" in ex.markets:
            sym = f"{c}/USDT"; cp = ex.fetch_ticker(sym)['last']
            if amt*cp >= 3.0:
                bt = [t for t in ex.fetch_my_trades(sym, limit=30) if t['side']=='buy']; cost, qty = 0.0, 0.0
                for t in reversed(bt):
                    cost += t['cost']; qty += t['amount']
                    if qty >= amt*0.98: break
                avg_c = (cost/qty) if qty>0 else cp; dca_done = cost > 28.0
                pos[sym] = {'entry': avg_c, 'amt': amt, 'pk': 0.0, 'dca': dca_done, 'tgt': 5.0 if dca_done else 2.5, 'trl': 0.8 if dca_done else 0.5}
except Exception: pass

def step():
    global trk_t
    tickers = ex.fetch_tickers(); cur_hr = hr_s()
    if cur_hr != st.get('hr'):
        if st.get('picks'):
            w_cnt = sum(1 for v in st['picks'].values() if v.get('won')); tot_c = len(st['picks'])
            pct = int((w_cnt / tot_c) * 100) if tot_c > 0 else 0; st['aw'] += w_cnt; st['at'] += tot_c
            det = " | ".join(f"{COLS[i%5]}{k}:{'✅' if v['won'] else '❌'}({v['pk']:+.2f}%){RST}" for i, (k, v) in enumerate(st['picks'].items()))
            print(f"{CYN}=========================================\n⏰ [تقرير الساعة {st['hr']}] الناجحة: {w_cnt}/{tot_c} ({pct}%) | الكلي: {st['aw']}/{st['at']}\n📊 {det}\n========================================={RST}", flush=True)
        new_p = pick_top5(tickers); st['hr'] = cur_hr; st['picks'] = new_p; save_st(st)
        print(f"{WHT}🚀 [أقوى 5 عملات ملونة للساعة {cur_hr}]:{RST}", flush=True)
        for i, (k, v) in enumerate(new_p.items()): print(f"{COLS[i%5]}   #{i+1} {k} | السعر: {v['p']}{RST}", flush=True)
        if new_p and not pos and ex.fetch_balance().get('USDT',{}).get('free',0) >= USDT_AMT:
            top1 = next(iter(new_p)); ap, fl, _ = buy_lim(top1, new_p[top1]['p'], USDT_AMT)
            if fl > 0: pos[top1] = {'entry': ap, 'amt': fl, 'pk': 0.0, 'dca': False, 'tgt': 2.5, 'trl': 0.5}; print(f"{YEL}[{ts()}] 💰 [BUY #1 ($20)] {top1} @ {ap:.7f} | TgtP:{ap*1.025:.7f} (+2.5%){RST}", flush=True)
    for s in list(pos.keys()):
        x = pos[s]; cp = tickers.get(s, {}).get('last') or ex.fetch_ticker(s)['last']; pnl = ((cp - x['entry']) / x['entry']) * 100
        if pnl > x['pk']: x['pk'] = pnl
        print(f"{WHT}[{ts()}] [POS] {s} | Now:{cp} | Avg:{x['entry']:.7f} | TgtP:{x['entry']*(1+x['tgt']/100):.7f} | PnL:{pnl:+.2f}% | Peak:{x['pk']:+.2f}% {'🎯' if x['pk']>=x['tgt'] else ''}{RST}", flush=True)
        if not x['dca'] and pnl <= -2.5 and candle_bounce_ok(s, cp) and ex.fetch_balance().get('USDT',{}).get('free',0) >= USDT_AMT:
            _, da, ds = buy_lim(s, cp, USDT_AMT)
            if da > 0: x['entry'] = ((x['entry']*x['amt'])+ds)/(x['amt']+da); x['amt']+=da; x['dca']=True; x['pk']=0.0; x['tgt']=5.0; x['trl']=0.8; print(f"{YEL}[{ts()}] 🛡️🕯️ [CANDLE DCA ($20)] تعزيز -> Avg:{x['entry']:.7f} | الهدف: +5.0% Trailing{RST}", flush=True)
        if x['pk'] >= x['tgt'] and (pnl <= x['pk'] - x['trl'] or pnl >= 100.0):
            sq = ex.fetch_balance().get(s.split('/')[0], {}).get('free', 0)
            if sq > 0: ex.create_market_sell_order(s, float(ex.amount_to_precision(s, sq))); print(f"{CYN}[{ts()}] ✅🏆 [SOLD] {s} {pnl:+.2f}%!{RST}", flush=True)
            del pos[s]
    show = (time.time() - trk_t >= 60)
    if show: trk_t = time.time()
    for i, (s, v) in enumerate(st.get('picks', {}).items()):
        if s in tickers and tickers[s].get('last'):
            cp = tickers[s]['last']; pnl_r = ((cp - v['p']) / v['p']) * 100
            if pnl_r > v['pk']: v['pk'] = pnl_r
            if not v['won'] and v['pk'] >= 2.5: v['won'] = True; save_st(st)
            if show: print(f"{COLS[i%5]}[{ts()}] [#{i+1} {s}] Now:{cp} | PnL:{pnl_r:+.2f}% | Peak:{v['pk']:+.2f}% {'✅' if v['won'] else ''}{RST}", flush=True)

while True:
    try: step()
    except Exception as e: print(f"{RED}[{ts()}] Err: {e}{RST}", flush=True)
    time.sleep(5)
