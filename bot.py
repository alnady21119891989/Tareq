import os, time, json
from datetime import datetime, timezone, timedelta
import ccxt

ex = ccxt.gate({'apiKey': os.environ.get('GATE_API_KEY', ''), 'secret': os.environ.get('GATE_SECRET_KEY', ''), 'enableRateLimit': True, 'options': {'defaultType': 'spot'}})
USDT_AMT, MAX_OP, MAX_HR, DROP_PCT, CD_MIN, TP_S, TR_D = 25.0, 6, 8, 85.0, 45, 1.2, 0.20
SF = 'smart_flex_state.json'
IGN = {'USDT','GT','SNFT1','USDC','FDUSD','DAI','USDD','USDE','USD1','PYUSD','EURC','PAXG','XAUT','TAUR','BTC','ETH','XRP','BNB','SOL','ADA','LTC','BCH','TRX','TON','DOT','LINK','XLM','HBAR','AVAX','ATOM','ETC','UNI'}
BAD_T = ('3L/','3S/','5L/','5S/','UP/','DOWN/','BEAR/','BULL/','ETF')
BAD_K = ('MEME','DOGE','SHIB','PEPE','FLOKI','BONK','WIF','INU','ELON','TRUMP','MAGA','CAT','DOG','FROG','MOG','BABY','PUP','APE','MONKEY','DUCK','FOX','PIG','WOLF','NEIRO','POPCAT','BRETT','TURBO','BOME','MEW','MYRO','LADYS','WOJAK','CHAD','BET','CASINO','DICE','POKER','LOTTO','ROLL','GAMBLE','WIN','SPIN','SLOT','FUN','LEV','MARGIN','BEAR','BULL','3L','3S','5L','5S','DISC','CD','PUMP','UAI','UNIFAI','LEND','BORROW','LOAN','AAVE','COMP','MKR','YIELD','INTEREST','STAKE','VAULT','GOLD','PAXG','XAUT')
G, C, Y, R, W, M, X = '\033[1;32m', '\033[1;36m', '\033[1;33m', '\033[1;31m', '\033[1;97m', '\033[1;35m', '\033[0m'

def ntz(): return datetime.now(timezone(timedelta(hours=3)))
def fts(): return ntz().strftime('%Y-%m-%d %H:%M:%S')
def ts(): return ntz().strftime('%H:%M:%S')
def chs(): return ntz().strftime('%Y-%m-%d %H:00')
def durs(s): h, m = divmod(int(s//60), 60); return f"{h}س {m}د" if h else f"{m}د {int(s%60)}ث"

def load_st():
    try:
        if os.path.exists(SF):
            d = json.load(open(SF))
            for k, v in [('hr',chs()),('ht',0),('hw',0),('sold',{}),('meta',{}),('wins',0),('usd',0.0)]: d.setdefault(k, v)
            return d
    except Exception: pass
    return {'hr':chs(),'ht':0,'hw':0,'sold':{},'meta':{},'wins':0,'usd':0.0}

def save_st(st):
    try: json.dump(st, open(SF,'w')); os.system('git config user.name "b" && git config user.email "b@g.c" && git add smart_flex_state.json && git commit -m "u" >/dev/null 2>&1 && git push >/dev/null 2>&1 &')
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

def btc_ok():
    try: b = ex.fetch_ohlcv('BTC/USDT','15m',limit=5); return len(b)>=4 and b[-1][4] >= b[-4][1] * 0.996
    except Exception: return True

def scan(tk, st, act, nc, nf):
    if not btc_ok(): return [], []
    cands = sorted([(d['quoteVolume'],s,d['last'],d['percentage'],d.get('low'),d.get('high')) for s,d in tk.items() if s not in act and clean(s,st) and d.get('last') and d.get('percentage') is not None and 200000<=(d.get('quoteVolume') or 0)<=35000000], reverse=True)
    cp, fp = [], []
    for vol, s, p, chg, lo, hi in cands[:160]:
        try:
            if nc and not cp and vol>=300000:
                d1 = ex.fetch_ohlcv(s,'1d',limit=90)
                if len(d1)>=25:
                    pk = max(x[2] for x in d1); dp = ((pk-p)/pk)*100.0 if pk>0 else 0
                    if dp>=DROP_PCT:
                        l7 = min(x[3] for x in d1[-7:]); bnc = ((p-l7)/l7)*100.0 if l7>0 else 0
                        if 3.0<=bnc<=30.0 and d1[-1][4]>d1[-1][1]: cp.append((dp,s,p,f"قاع -{dp:.1f}% | ارتداد +{bnc:.1f}%")); continue
            if nf and len(fp)<2 and 0.5<=chg<=16.0 and lo and hi and hi>lo and 0.20<=(p-lo)/(hi-lo)<=0.75:
                c15 = ex.fetch_ohlcv(s,'15m',limit=10)
                if len(c15)>=8:
                    av15 = sum(x[5] for x in c15[-7:-1])/6.0; cv15 = c15[-1][5]; r15 = max(x[2] for x in c15[-5:-1])
                    if av15>0 and cv15>=av15*1.3 and c15[-1][4]>c15[-1][1] and p>=r15*0.997:
                        c5 = ex.fetch_ohlcv(s,'5m',limit=8)
                        if len(c5)>=6:
                            av5 = sum(x[5] for x in c5[-6:-1])/5.0; cv5 = c5[-1][5]
                            if av5>0 and cv5>=av5*1.5 and c5[-1][4]>c5[-1][1]:
                                ob = ex.fetch_order_book(s,limit=3)
                                if ob['bids'] and ob['asks'] and ((ob['asks'][0][0]-ob['bids'][0][0])/ob['bids'][0][0])*100<=0.55:
                                    v5, v15 = cv5/av5, cv15/av15; fp.append((v5+v15,s,p,f"سيولة 5m:{v5:.1f}x + 15m:{v15:.1f}x"))
            if (not nc or cp) and (not nf or len(fp)>=2): break
        except Exception: continue
    return sorted(cp,reverse=True), sorted(fp,reverse=True)

def buy(s, p, u):
    o = ex.create_market_buy_order(s, float(ex.amount_to_precision(s, u/p))); time.sleep(1.5)
    return (ex.fetch_order(o['id'],s).get('average') or p), ex.fetch_balance().get(s.split('/')[0],{}).get('free',0)

st = load_st(); pos, l_sc, l_mn = {}, 0, 0; ex.load_markets()
print(f"{C}[{fts()}] ⚡ قناص العملات السريعة (5m+15m | محظور الكبرى | تتبع +{TP_S}%) | الناجحة: #{st['wins']}{X}", flush=True)

try:
    for c, amt in ex.fetch_balance().get('free',{}).items():
        if c not in IGN and amt>0 and f"{c}/USDT" in ex.markets and clean(f"{c}/USDT",{'sold':{}}):
            s = f"{c}/USDT"; cp = ex.fetch_ticker(s)['last']
            if amt*cp>=3.0: m = st['meta'].get(s,{}); pos[s] = {'e':m.get('e',cp),'amt':amt,'pk':0.0,'m':m.get('m','FAST'),'bt':m.get('bt',time.time()),'bs':m.get('bs',fts()),'sim':False,'dca':m.get('dca',False)}
    for s, m in list(st['meta'].items()):
        if s not in pos and m.get('sim') and clean(s,{'sold':{}}): pos[s] = {'e':m['e'],'amt':m.get('amt',USDT_AMT/m['e']),'pk':0.0,'m':m['m'],'bt':m['bt'],'bs':m['bs'],'sim':True,'dca':m.get('dca',False)}
except Exception as e: print(f"{R}[{ts()}] تنبيه: {e}{X}", flush=True)

while True:
    try:
        if chs() != st.get('hr'):
            print(f"{M}[{fts()}] ⏰ تقرير {st['hr']} | الساعة: {st['hw']} | الكلي: #{st['wins']} (+${st['usd']:.2f}){X}", flush=True)
            st['hr'], st['ht'], st['hw'] = chs(), 0, 0; save_st(st)
        tk = ex.fetch_tickers(); lv = []
        for s in list(pos.keys()):
            x = pos[s]; cp = tk.get(s,{}).get('last') or ex.fetch_ticker(s)['last']; pnl = ((cp-x['e'])/x['e'])*100.0
            if pnl > x['pk']: x['pk'] = pnl
            if x['m']=='FAST' and not x.get('dca') and pnl<=-3.0:
                fu = ex.fetch_balance().get('USDT',{}).get('free',0)
                if x.get('sim'):
                    aq = USDT_AMT/cp; x['e'] = ((x['e']*x['amt'])+(cp*aq))/(x['amt']+aq); x['amt'] += aq; x['dca'], x['pk'] = True, 0.0
                    st['meta'][s].update({'e':x['e'],'amt':x['amt'],'dca':True}); save_st(st); print(f"{Y}[{ts()}] ➕ [DCA] {s} @ {cp:.6f}{X}", flush=True)
                elif fu>=6.0:
                    ap, bq = buy(s, cp, min(USDT_AMT, fu*0.98))
                    if bq > x['amt']:
                        x['e'] = ((x['e']*x['amt'])+(ap*(bq-x['amt'])))/bq; x['amt'], x['dca'], x['pk'] = bq, True, 0.0
                        st['meta'][s].update({'e':x['e'],'dca':True}); save_st(st); print(f"{Y}[{ts()}] ➕ [DCA] {s} @ {ap:.6f}{X}", flush=True)
            lv.append(f"{s}({x['m']}): {G if pnl>=0 else R}{pnl:+.2f}%{X}[قمة:{x['pk']:+.2f}%]")
            if x['pk']>=TP_S and (x['pk']-pnl)>=TR_D:
                sq = x['amt'] if x.get('sim') else min(x['amt'], ex.fetch_balance().get(s.split('/')[0],{}).get('free',0))
                if not x.get('sim') and sq*cp>=3.0: ex.create_market_sell_order(s, float(ex.amount_to_precision(s, sq)))
                st['wins'] += 1; st['hw'] += 1; net = (cp-x['e'])*sq; st['usd'] += max(0.0, net)
                print(f"{G}🏆 {'[محاكاة]' if x.get('sim') else '[حقيقي]'} [#{st['wins']}] {s} | {x['bs']}->{fts()} ({durs(time.time()-x['bt'])}) | ربح: {pnl:+.2f}% (+${net:.2f}){X}", flush=True)
                st['sold'][s] = time.time(); st['meta'].pop(s,None); del pos[s]; save_st(st)
        if lv and time.time()-l_mn>=60: l_mn = time.time(); print(f"{C}[{ts()}] 📊 المفتوحة ({len(pos)}/{MAX_OP}): " + " | ".join(lv) + f"{X}", flush=True)
        co, fo = sum(1 for v in pos.values() if v['m']=='CRASH'), sum(1 for v in pos.values() if v['m']=='FAST')
        nc, nf = (co<1 and len(pos)<MAX_OP), (fo<5 and len(pos)<MAX_OP and st['ht']<MAX_HR)
        if (nc or nf) and time.time()-l_sc>=20:
            l_sc = time.time(); fu = ex.fetch_balance().get('USDT',{}).get('free',0); cpk, fpk = scan(tk, st, set(pos.keys()), nc, nf)
            for md, pks in [('CRASH',cpk[:1]),('FAST',fpk[:MAX_HR-st['ht']])]:
                for _, s, p, dsc in pks:
                    fu = ex.fetch_balance().get('USDT',{}).get('free',0)
                    if len(pos)>=MAX_OP: break
                    ap, bq, sf = (*buy(s, p, min(USDT_AMT, fu*0.98)), False) if fu>=6.0 else (p, USDT_AMT/p, True)
                    if bq>0:
                        bn, bs = time.time(), fts(); pos[s] = {'e':ap,'amt':bq,'pk':0.0,'m':md,'bt':bn,'bs':bs,'sim':sf,'dca':False}
                        st['meta'][s] = {'e':ap,'amt':bq,'m':md,'bt':bn,'bs':bs,'sim':sf,'dca':False}
                        if md=='FAST': st['ht'] += 1
                        save_st(st); print(f"{W}[{bs}] 🎯 {'[محاكاة]' if sf else '[شراء]'} ({md}) {s} @ {ap:.6f} | {dsc}{X}", flush=True)
            if not cpk and not fpk: print(f"[{ts()}] 🔍 مسح 160 عملة سريعة (5m+15m) [{'محاكاة' if fu<6 else 'حقيقي'} ${fu:.1f}] | الناجحة: #{st['wins']} | المفتوحة: {len(pos)}/{MAX_OP}", flush=True)
    except Exception as e: print(f"{R}[{ts()}] ⚠️ خطأ: {e}{X}", flush=True)
    time.sleep(3)
                        
