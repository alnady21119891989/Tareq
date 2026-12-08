import os, time, json
from datetime import datetime, timezone, timedelta
import ccxt

ex = ccxt.gate({'enableRateLimit': True, 'options': {'defaultType': 'spot'}})
USDT_AMT, MAX_OP, TP_NORM, TP_DCA, CD_MIN = 20.0, 4, 1.5, 4.0, 60
SF = 'indicators_no_sl.json'

IGN = {'USDT','GT','SNFT1','USDC','FDUSD','DAI','USDD','USDE','USD1','PYUSD','EURC','PAXG','XAUT','TAUR','BTC','ETH','XRP','BNB','SOL','ADA','LTC','BCH','TRX','TON','DOT','LINK','XLM','HBAR','AVAX','ATOM','ETC','UNI'}
BAD_T = ('3L/','3S/','5L/','5S/','UP/','DOWN/','BEAR/','BULL/','ETF')
BAD_K = ('MEME','DOGE','SHIB','PEPE','FLOKI','BONK','WIF','INU','ELON','TRUMP','MAGA','CAT','DOG','FROG','MOG','BABY','PUP','APE','MONKEY','DUCK','FOX','PIG','WOLF','NEIRO','POPCAT','BRETT','TURBO','BOME','MEW','MYRO','LADYS','WOJAK','CHAD','BET','CASINO','DICE','POKER','LOTTO','ROLL','GAMBLE','WIN','SPIN','SLOT','FUN','LEV','MARGIN','BEAR','BULL','3L','3S','5L','5S','DISC','CD','PUMP','UAI','UNIFAI','LEND','BORROW','LOAN','AAVE','COMP','MKR','YIELD','INTEREST','STAKE','VAULT','GOLD','STOCK','EQUITY','XSTOCK','GSTOCK')

G, C, Y, R, W, M, X = '\033[1;32m', '\033[1;36m', '\033[1;33m', '\033[1;31m', '\033[1;97m', '\033[1;35m', '\033[0m'

def ntz(): return datetime.now(timezone(timedelta(hours=3)))
def fts(): return ntz().strftime('%Y-%m-%d %H:%M:%S')
def ts(): return ntz().strftime('%H:%M:%S')
def ds(): return ntz().strftime('%Y-%m-%d')

def load_st():
    try:
        if os.path.exists(SF):
            d = json.load(open(SF))
            for k, v in [('sold',{}),('meta',{}),('wins',0),('fails',0),('usd',0.0),('day',ds()),('dw',0),('df',0),('d_usd',0.0)]: d.setdefault(k, v)
            return d
    except Exception: pass
    return {'sold':{},'meta':{},'wins':0,'fails':0,'usd':0.0,'day':ds(),'dw':0,'df':0,'d_usd':0.0}

def save_st(st):
    try: json.dump(st, open(SF,'w')); os.system('git config user.name "b" && git config user.email "b@g.c" && git add indicators_no_sl.json && git commit -m "u" >/dev/null 2>&1 && git push >/dev/null 2>&1 &')
    except Exception: pass

def ema_series(vals, period):
    k = 2.0 / (period + 1)
    res = [vals[0]]
    for v in vals[1:]:
        res.append(v * k + res[-1] * (1 - k))
    return res

def calc_rsi(c, p=14):
    if len(c) < p + 1: return 50
    g = [max(c[i]-c[i-1], 0) for i in range(1, len(c))]
    l = [max(c[i-1]-c[i], 0) for i in range(1, len(c))]
    ag, al = sum(g[-p:])/p, sum(l[-p:])/p
    return 100 if al == 0 else 100 - (100 / (1 + ag/al))

def analyze_indicators(s):
    c1h = ex.fetch_ohlcv(s, '1h', limit=60)
    if len(c1h) < 55: return False, ""
    cl_1h = [x[4] for x in c1h]
    if cl_1h[-1] <= ema_series(cl_1h, 50)[-1]: return False, ""

    c15 = ex.fetch_ohlcv(s, '15m', limit=50)
    if len(c15) < 40: return False, ""
    cl = [x[4] for x in c15]; vols = [x[5] for x in c15]

    e9 = ema_series(cl, 9); e21 = ema_series(cl, 21)
    ema_bull = (e9[-1] > e21[-1]) and (e9[-2] <= e21[-2] or e9[-1] > e9[-2])

    e12 = ema_series(cl, 12); e26 = ema_series(cl, 26)
    macd_line = [a - b for a, b in zip(e12, e26)]
    sig_line = ema_series(macd_line, 9)
    hist_cur = macd_line[-1] - sig_line[-1]
    hist_prev = macd_line[-2] - sig_line[-2]
    macd_bull = (macd_line[-1] > sig_line[-1]) and (hist_cur > hist_prev) and (hist_cur > 0)

    rsi = calc_rsi(cl, 14)
    rsi_ok = (48.0 <= rsi <= 64.0)

    av_vol = sum(vols[-11:-1]) / 10.0
    vol_ok = av_vol > 0 and vols[-1] >= av_vol * 1.3 and cl[-1] > c15[-1][1]

    if ema_bull and macd_bull and rsi_ok and vol_ok:
        return True, f"EMA9>21 | MACD+ | RSI:{rsi:.1f} | Vol:{vols[-1]/av_vol:.1f}x"
    return False, ""

def clean(s, st):
    if not s.endswith('/USDT') or time.time()-st['sold'].get(s,0)<CD_MIN*60 or any(t in s for t in BAD_T): return False
    b = s.split('/')[0].upper()
    if b in IGN or any(k in b for k in BAD_K): return False
    try:
        m = ex.market(s); inf = m.get('info', {})
        if not m.get('active',True) or any(k in f"{inf.get('name','')} {inf.get('tags','')} {inf.get('category','')}".upper() for k in BAD_K): return False
        dt = inf.get('delisting_time') or inf.get('delist_time')
        return not (dt and float(dt) > 0)
    except Exception: return False

def scan_pro(tk, st, act):
    cands = sorted([(d['quoteVolume'],s,d['last'],d['percentage']) for s,d in tk.items() if s not in act and clean(s,st) and d.get('last') and d.get('percentage') is not None and 0.5<=d['percentage']<=15.0 and 300000<=(d.get('quoteVolume') or 0)<=25000000], reverse=True)
    picks = []
    for vol, s, p, chg in cands[:100]:
        try:
            ok, desc = analyze_indicators(s)
            if ok:
                ob = ex.fetch_order_book(s, limit=3)
                if ob['bids'] and ob['asks'] and ((ob['asks'][0][0] - ob['bids'][0][0]) / ob['bids'][0][0]) * 100.0 <= 0.35:
                    picks.append((vol, s, p, desc))
            if len(picks) >= 2: break
        except Exception: continue
    return picks

st = load_st(); pos = {}; ex.load_markets()
print(f"{C}[{ts()}] 📊 بوت المؤشرات المتقدمة (بدون وقف خسارة | عادي +{TP_NORM}% | معزّز +{TP_DCA}%) | اليوم: 🏆 {st['dw']} / ⚠️ {st['df']}{X}", flush=True)

for s, m in list(st['meta'].items()):
    if clean(s, {'sold':{}}): pos[s] = m

l_sc, l_mn = 0, 0
while True:
    try:
        if ds() != st.get('day'):
            print(f"\n{M}==================================================\n📅 [التقرير اليومي {st['day']}] 🏆 ناجحة: {st['dw']} | ⚠️ متعثرة (DCA): {st['df']} | الصافي: +${st['d_usd']:.2f}\n=================================================={X}\n", flush=True)
            st['day'], st['dw'], st['df'], st['d_usd'] = ds(), 0, 0, 0.0; save_st(st)

        tk = ex.fetch_tickers(); lv = []
        for s in list(pos.keys()):
            x = pos[s]; cp = tk.get(s,{}).get('last') or ex.fetch_ticker(s)['last']
            pnl = ((cp - x['e']) / x['e']) * 100.0

            # تعزيز تلقائي DCA عند هبوط -3.5% بدون بيع بخسارة
            if not x.get('dca') and pnl <= -3.5:
                aq = USDT_AMT / cp
                x['e'] = ((x['e'] * x['amt']) + (cp * aq)) / (x['amt'] + aq)
                x['amt'] += aq; x['dca'] = True
                st['fails'] += 1; st['df'] += 1; st['meta'][s] = x; save_st(st)
                print(f"{Y}[{ts()}] ⚠️ [صفقة متعثرة -> تعزيز DCA $20] {s} @ {cp:.6f} | الهدف الجديد: +{TP_DCA}%{X}", flush=True)

            tgt = TP_DCA if x.get('dca') else TP_NORM
            lv.append(f"{s}{'[DCA]' if x.get('dca') else ''}: {G if pnl>=0 else R}{pnl:+.2f}%{X}(هدف:{tgt}%)")

            if pnl >= tgt:
                net = (cp - x['e']) * x['amt']
                st['wins'] += 1; st['dw'] += 1; st['usd'] += net; st['d_usd'] += net
                print(f"\n{G}**************************************************\n🏆💰 [صفقة مؤشرات ناجحة #{st['wins']}] {s} {'(بعد التعزيز DCA)' if x.get('dca') else ''}\n⏰ {fts()} | الربح: +{pnl:.2f}% (+${net:.2f})\n📅 اليوم ({st['day']}): 🏆 {st['dw']} ناجحة | ⚠️ {st['df']} متعثرة | الصافي: +${st['d_usd']:.2f}\n**************************************************{X}\n", flush=True)
                st['sold'][s] = time.time(); st['meta'].pop(s,None); del pos[s]; save_st(st)

        if lv and time.time()-l_mn>=60:
            l_mn = time.time()
            print(f"{C}[{ts()}] 📊 المفتوحة ({len(pos)}/{MAX_OP}) | اليوم [🏆 {st['dw']} ناجحة / ⚠️ {st['df']} متعثرة]: " + " | ".join(lv) + f"{X}", flush=True)

        if len(pos) < MAX_OP and time.time()-l_sc>=25:
            l_sc = time.time()
            pks = scan_pro(tk, st, set(pos.keys()))
            for _, s, p, dsc in pks:
                if len(pos) >= MAX_OP: break
                pos[s] = {'e': p, 'amt': USDT_AMT / p, 'dca': False}
                st['meta'][s] = pos[s]; save_st(st)
                print(f"{W}[{ts()}] 🎯 [تأكيد 4 مؤشرات $20] {s} @ {p:.6f} | {dsc} | هدف: +{TP_NORM}%{X}", flush=True)
            if not pks:
                print(f"[{ts()}] 🔍 قراءة المؤشرات (EMA + MACD + RSI + Vol) | اليوم: 🏆 {st['dw']} ناجحة / ⚠️ {st['df']} متعثرة | مفتوحة: {len(pos)}/{MAX_OP}", flush=True)

    except Exception as e: print(f"{R}[{ts()}] ⚠️ خطأ: {e}{X}", flush=True)
    time.sleep(3)
    
