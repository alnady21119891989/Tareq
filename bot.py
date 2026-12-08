import os, time, json
from datetime import datetime, timezone, timedelta
import ccxt

ex = ccxt.gate({'apiKey': os.environ.get('GATE_API_KEY', ''), 'secret': os.environ.get('GATE_SECRET_KEY', ''), 'enableRateLimit': True, 'options': {'defaultType': 'spot'}})
USDT_AMT, MAX_OP, TP_START, TRAIL_DROP, SL_PCT, CD_MIN = 25.0, 4, 12.0, 3.0, -3.5, 120
SF = 'pump_hunter_30.json'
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
            for k, v in [('sold',{}),('meta',{}),('wins',0),('fails',0),('usd',0.0),('w_list',[]),('day',ds()),('dw',0),('df',0),('d_usd',0.0)]: d.setdefault(k, v)
            return d
    except Exception: pass
    return {'sold':{},'meta':{},'wins':0,'fails':0,'usd':0.0,'w_list':[],'day':ds(),'dw':0,'df':0,'d_usd':0.0}

def save_st(st):
    try: json.dump(st, open(SF,'w')); os.system('git config user.name "b" && git config user.email "b@g.c" && git add pump_hunter_30.json && git commit -m "u" >/dev/null 2>&1 && git push >/dev/null 2>&1 &')
    except Exception: pass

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

def scan_pump(tk, st, act):
    # يشمل العملات ضعيفة السيولة (من 5,000$) وحتى القوية (15 مليون$) التي بدأت بالانطلاق (+3% إلى +18%)
    cands = sorted([(d['quoteVolume'],s,d['last'],d['percentage']) for s,d in tk.items() if s not in act and clean(s,st) and d.get('last') and d.get('percentage') is not None and 3.0<=d['percentage']<=18.0 and 5000<=(d.get('quoteVolume') or 0)<=15000000], reverse=True)
    picks = []
    for vol, s, p, chg in cands[:200]:
        try:
            c15 = ex.fetch_ohlcv(s, '15m', limit=26)
            if len(c15) < 22: continue
            # مقارنة سيولة آخر شمعة بمتوسط آخر 20 شمعة (5 ساعات)
            av_vol = sum(x[5] for x in c15[-21:-1]) / 20.0
            cur_vol = c15[-1][5]
            hi_5h = max(x[2] for x in c15[-21:-1])
            candle_gain = ((c15[-1][4] - c15[-1][1]) / c15[-1][1]) * 100.0 if c15[-1][1] > 0 else 0
            # شرط البامب المبكر: تضاعف السيولة 5 مرات على الأقل + اختراق قمة آخر 5 ساعات + صعود الشمعة >= 2.5%
            if av_vol > 0 and cur_vol >= av_vol * 5.0 and candle_gain >= 2.5 and p > hi_5h:
                tr = ex.fetch_trades(s, limit=30)
                if len(tr) < 8: continue
                buy_u = sum((t['cost'] or t['price']*t['amount']) for t in tr if t.get('side') == 'buy')
                tot_u = sum((t['cost'] or t['price']*t['amount']) for t in tr)
                if tot_u < 200 or (buy_u / tot_u) < 0.70: continue
                ob = ex.fetch_order_book(s, limit=3)
                if not ob['bids'] or not ob['asks']: continue
                sp = ((ob['asks'][0][0] - ob['bids'][0][0]) / ob['bids'][0][0]) * 100.0
                if sp <= 0.80:
                    vm = cur_vol / av_vol
                    picks.append((vm, s, p, f"بامب مبكر | سيولة {vm:.1f}x | شراء {(buy_u/tot_u)*100:.0f}%"))
            if len(picks) >= 2: break
        except Exception: continue
    return sorted(picks, reverse=True)

st = load_st(); pos = {}; ex.load_markets()
print(f"{C}[{ts()}] 🚀 قناص البامب المبكر (+30% Target | Trailing من +{TP_START}% | SL {SL_PCT}%) | اليوم: 🏆 {st['dw']} / 🛑 {st['df']}{X}", flush=True)

for s, m in list(st['meta'].items()):
    if clean(s, {'sold':{}}): m.setdefault('pk', 0.0); pos[s] = m

l_sc, l_mn = 0, 0
while True:
    try:
        if ds() != st.get('day'):
            print(f"\n{M}==================================================\n📅 [التقرير اليومي {st['day']}] 🏆 بامب ناجح: {st['dw']} | 🛑 إغلاق حماية: {st['df']} | الصافي: ${st['d_usd']:+.2f}\n=================================================={X}\n", flush=True)
            st['day'], st['dw'], st['df'], st['d_usd'] = ds(), 0, 0, 0.0; save_st(st)
        tk = ex.fetch_tickers(); lv = []
        for s in list(pos.keys()):
            x = pos[s]; cp = tk.get(s,{}).get('last') or ex.fetch_ticker(s)['last']; pnl = ((cp-x['e'])/x['e'])*100.0
            if pnl > x.get('pk', 0.0): x['pk'] = pnl
            lv.append(f"{s}: {G if pnl>=0 else R}{pnl:+.2f}%{X}[قمة:{x['pk']:+.2f}%]")
            # بيع عند تحقيق هدف التتبع (+12% فأكثر) أو تفعيل وقف الخسارة الصارم (-3.5%)
            win_exit = (x['pk'] >= TP_START and (x['pk'] - pnl) >= TRAIL_DROP)
            sl_exit = (pnl <= SL_PCT and x['pk'] < TP_START)
            if win_exit or sl_exit:
                sq = x['amt']
                if not x.get('sim'):
                    sq = min(sq, ex.fetch_balance().get(s.split('/')[0],{}).get('free',0))
                    if sq*cp>=3.0: ex.create_market_sell_order(s, float(ex.amount_to_precision(s, sq)))
                net = (cp-x['e'])*sq
                if win_exit:
                    st['wins'] += 1; st['dw'] += 1; st['usd'] += max(0.0, net); st['d_usd'] += max(0.0, net)
                    print(f"\n{G}**************************************************\n🚀🏆 [صيد بامب ناجح #{st['wins']}] {s}\n⏰ {fts()} | الربح: +{pnl:.2f}% (القمة: +{x['pk']:.2f}%) | +${net:.2f}\n📅 اليوم ({st['day']}): 🏆 {st['dw']} ناجحة | 🛑 {st['df']} فاشلة | الصافي: ${st['d_usd']:+.2f}\n**************************************************{X}\n", flush=True)
                else:
                    st['fails'] += 1; st['df'] += 1; st['usd'] += net; st['d_usd'] += net
                    print(f"{R}🛑 [خروج سريع من فخ #{st['fails']}] {s} | {pnl:.2f}% (${net:.2f}) | اليوم: 🏆 {st['dw']} / 🛑 {st['df']}{X}", flush=True)
                st['sold'][s] = time.time(); st['meta'].pop(s,None); del pos[s]; save_st(st)
        if lv and time.time()-l_mn>=60: l_mn = time.time(); print(f"{C}[{ts()}] 📊 المفتوحة ({len(pos)}/{MAX_OP}) | اليوم [🏆 {st['dw']} / 🛑 {st['df']}]: " + " | ".join(lv) + f"{X}", flush=True)
        if len(pos)<MAX_OP and time.time()-l_sc>=15:
            l_sc = time.time(); fu = ex.fetch_balance().get('USDT',{}).get('free',0); pks = scan_pump(tk, st, set(pos.keys()))
            for _, s, p, dsc in pks:
                if len(pos)>=MAX_OP: break
                sf = fu < 6.0; ap, bq = (p, USDT_AMT/p) if sf else (p, 0)
                if not sf:
                    o = ex.create_market_buy_order(s, float(ex.amount_to_precision(s, min(USDT_AMT, fu*0.98)/p))); time.sleep(1.5)
                    ap = ex.fetch_order(o['id'],s).get('average') or p; bq = ex.fetch_balance().get(s.split('/')[0],{}).get('free',0)
                if bq>0:
                    pos[s] = {'e':ap,'amt':bq,'pk':0.0,'sim':sf}; st['meta'][s] = pos[s]; save_st(st)
                    print(f"{W}[{ts()}] 🔥 {'[محاكاة]' if sf else '[اقتناص بامب]'} {s} @ {ap:.6f} | {dsc}{X}", flush=True)
            if not pks: print(f"[{ts()}] 🔍 مراقبة انفجارات السيولة (5x Vol) | اليوم: 🏆 {st['dw']} ناجحة / 🛑 {st['df']} فاشلة | مفتوحة: {len(pos)}/{MAX_OP}", flush=True)
    except Exception as e: print(f"{R}[{ts()}] ⚠️ خطأ: {e}{X}", flush=True)
    time.sleep(2)
