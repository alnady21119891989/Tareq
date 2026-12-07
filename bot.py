import os, time, json
from datetime import datetime, timezone, timedelta
import ccxt

ex = ccxt.gate({'apiKey': os.environ.get('GATE_API_KEY', ''), 'secret': os.environ.get('GATE_SECRET_KEY', ''), 'enableRateLimit': True, 'options': {'defaultType': 'spot'}})
USDT_AMT, MAX_OP, MAX_HR, CD_MIN, TP_S, TR_D = 25.0, 6, 8, 45, 1.0, 0.20
SF = 'uptrend_state.json'
IGN = {'USDT','GT','SNFT1','USDC','FDUSD','DAI','USDD','USDE','USD1','PYUSD','EURC','PAXG','XAUT','TAUR','BTC','ETH','XRP','BNB','SOL','ADA','LTC','BCH','TRX','TON','DOT','LINK','XLM','HBAR','AVAX','ATOM','ETC','UNI','ONE','CRCLX','PLTRON'}
BAD_T = ('3L/','3S/','5L/','5S/','UP/','DOWN/','BEAR/','BULL/','ETF')
BAD_K = ('MEME','DOGE','SHIB','PEPE','FLOKI','BONK','WIF','INU','ELON','TRUMP','MAGA','CAT','DOG','FROG','MOG','BABY','PUP','APE','MONKEY','DUCK','FOX','PIG','WOLF','NEIRO','POPCAT','BRETT','TURBO','BOME','MEW','MYRO','LADYS','WOJAK','CHAD','BET','CASINO','DICE','POKER','LOTTO','ROLL','GAMBLE','WIN','SPIN','SLOT','FUN','LEV','MARGIN','BEAR','BULL','3L','3S','5L','5S','DISC','CD','PUMP','UAI','UNIFAI','LEND','BORROW','LOAN','AAVE','COMP','MKR','YIELD','INTEREST','STAKE','VAULT','GOLD','PAXG','XAUT','STOCK','EQUITY','XSTOCK','GSTOCK','CRCL','PLTR','TSLA','NVDA','AAPL','MSFT','AMZN','GOOGL','META')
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
    try: json.dump(st, open(SF,'w')); os.system('git config user.name "b" && git config user.email "b@g.c" && git add uptrend_state.json && git commit -m "u" >/dev/null 2>&1 && git push >/dev/null 2>&1 &')
    except Exception: pass

def clean(s, st):
    if not s.endswith('/USDT') or time.time()-st['sold'].get(s,0)<CD_MIN*60 or any(t in s for t in BAD_T): return False
    b = s.split('/')[0].upper()
    if b in IGN or any(k in b for k in BAD_K) or (len(b)>=5 and b.endswith(('X','ON')) and b[:-1] in BAD_K): return False
    try:
        m = ex.market(s); inf = m.get('info', {})
        if not m.get('active',True) or any(k in f"{inf.get('name','')} {inf.get('tags','')} {inf.get('category','')}".upper() for k in BAD_K): return False
        dt = inf.get('delisting_time') or inf.get('delist_time')
        return not (dt and float(dt) > 0)
    except Exception: return False

def btc_ok():
    try: b = ex.fetch_ohlcv('BTC/USDT','15m',limit=5); return len(b)>=4 and b[-1][4] >= b[-4][1] * 0.997
    except Exception: return True

def scan_up(tk, st, act):
    if not btc_ok(): return []
    cands = sorted([(d['quoteVolume'],s,d['last'],d['percentage'],d.get('low'),d.get('high')) for s,d in tk.items() if s not in act and clean(s,st) and d.get('last') and d.get('percentage') is not None and 2.0<=d['percentage']<=18.0 and 250000<=(d.get('quoteVolume') or 0)<=35000000], reverse=True)
    picks = []
    for vol, s, p, chg, lo, hi in cands[:150]:
        try:
            if not lo or not hi or hi<=lo or not (0.35<=(p-lo)/(hi-lo)<=0.82): continue
            c15 = ex.fetch_ohlcv(s,'15m',limit=20)
            if len(c15)<18: continue
            sma15 = sum(x[4] for x in c15)/len(c15); av15 = sum(x[5] for x in c15[-8:-1])/7.0; cv15 = c15[-1][5]
            if not (p>sma15 and c15[-1][4]>c15[-1][1] and c15[-1][4]>c15[-2][4] and av15>0 and cv15>=av15*1.3): continue
            c5 = ex.fetch_ohlcv(s,'5m',limit=15)
            if len(c5)<12: continue
            sma5 = sum(x[4] for x in c5)/len(c5); av5 = sum(x[5] for x in c5[-7:-1])/6.0; cv5 = c5[-1][5]
            if not (p>sma5 and c5[-1][4]>c5[-1][1] and av5>0 and cv5>=av5*1.5): continue
            ob = ex.fetch_order_book(s,limit=3)
            if ob['bids'] and ob['asks'] and ((ob['asks'][0][0]-ob['bids'][0][0])/ob['bids'][0][0])*100<=0.5:
                v5, v15 = cv5/av5, cv15/av15; picks.append((v5+v15+chg*0.2,s,p,f"صاعد +{chg:.1f}% | سيولة 5m:{v5:.1f}x 15m:{v15:.1f}x"))
            if len(picks)>=3: break
        except Exception: continue
    return sorted(picks,reverse=True)

def buy(s, p, u):
    o = ex.create_market_buy_order(s, float(ex.amount_to_precision(s, u/p))); time.sleep(1.5)
    return (ex.fetch_order(o['id'],s).get('average') or p), ex.fetch_balance().get(s.split('/')[0],{}).get('free',0)

st = load_st(); pos, l_sc, l_mn = {}, 0, 0; ex.load_markets()
print(f"{C}[{fts()}] 🚀 قناص الصعود فقط (بدون عملات منهارة | 5m+15m | تتبع +{TP_S}%) | الناجحة: #{st['wins']}{X}", flush=True)

try:
    for c, amt in ex.fetch_balance().get('free',{}).items():
        if c not in IGN and amt>0 and f"{c}/USDT" in ex.markets and clean(f"{c}/USDT",{'sold':{}}):
            s = f"{c}/USDT"; cp = ex.fetch_ticker(s)['last']
            if amt*cp>=3.0: m = st['meta'].get(s,{}); pos[s] = {'e':m.get('e',cp),'amt':amt,'pk':0.0,'bt':m.get('bt',time.time()),'bs':m.get('bs',fts()),'sim':False,'dca':m.get('dca',False)}
    for s, m in list(st['meta'].items()):
        if s not in pos and m.get('sim') and clean(s,{'sold':{}}): pos[s] = {'e':m['e'],'amt':m.get('amt',USDT_AMT/m['e']),'pk':0.0,'bt':m['bt'],'bs':m['bs'],'sim':True,'dca':m.get('dca',False)}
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
            if not x.get('dca') and pnl<=-3.0:
                fu = ex.fetch_balance().get('USDT',{}).get('free',0)
                if x.get('sim'):
                    aq = USDT_AMT/cp; x['e'] = ((x['e']*x['amt'])+(cp*aq))/(x['amt']+aq); x['amt'] += aq; x['dca'], x['pk'] = True, 0.0
                    st['meta'][s].update({'e':x['e'],'amt':x['amt'],'dca':True}); save_st(st); print(f"{Y}[{ts()}] ➕ [DCA] {s} @ {cp:.6f}{X}", flush=True)
                elif fu>=6.0:
                    ap, bq = buy(s, cp, min(USDT_AMT, fu*0.98))
                    if bq > x['amt']:
                        x['e'] = ((x['e']*x['amt'])+(ap*(bq-x['amt'])))/bq; x['amt'], x['dca'], x['pk'] = bq, True, 0.0
                        st['meta'][s].update({'e':x['e'],'dca':True}); save_st(st); print(f"{Y}[{ts()}] ➕ [DCA] {s} @ {ap:.6f}{X}", flush=True)
            lv.append(f"{s}: {G if pnl>=0 else R}{pnl:+.2f}%{X}[قمة:{x['pk']:+.2f}%]")
            if x['pk']>=TP_S and (x['pk']-pnl)>=TR_D:
                sq = x['amt'] if x.get('sim') else min(x['amt'], ex.fetch_balance().get(s.split('/')[0],{}).get('free',0))
                if not x.get('sim') and sq*cp>=3.0: ex.create_market_sell_order(s, float(ex.amount_to_precision(s, sq)))
                st['wins'] += 1; st['hw'] += 1; net = (cp-x['e'])*sq; st['usd'] += max(0.0, net)
                print(f"{G}🏆 {'[محاكاة]' if x.get('sim') else '[حقيقي]'} [#{st['wins']}] {s} | {x['bs']}->{fts()} ({durs(time.time()-x['bt'])}) | ربح: {pnl:+.2f}% (+${net:.2f}){X}", flush=True)
                st['sold'][s] = time.time(); st['meta'].pop(s,None); del pos[s]; save_st(st)
        if lv and time.time()-l_mn>=60: l_mn = time.time(); print(f"{C}[{ts()}] 📊 المفتوحة ({len(pos)}/{MAX_OP}): " + " | ".join(lv) + f"{X}", flush=True)
        if len(pos)<MAX_OP and st['ht']<MAX_HR and time.time()-l_sc>=20:
            l_sc = time.time(); fu = ex.fetch_balance().get('USDT',{}).get('free',0); pks = scan_up(tk, st, set(pos.keys()))
            for _, s, p, dsc in pks[:MAX_HR-st['ht']]:
                fu = ex.fetch_balance().get('USDT',{}).get('free',0)
                if len(pos)>=MAX_OP: break
                ap, bq, sf = (*buy(s, p, min(USDT_AMT, fu*0.98)), False) if fu>=6.0 else (p, USDT_AMT/p, True)
                if bq>0:
                    bn, bs = time.time(), fts(); pos[s] = {'e':ap,'amt':bq,'pk':0.0,'bt':bn,'bs':bs,'sim':sf,'dca':False}
                    st['meta'][s] = {'e':ap,'amt':bq,'bt':bn,'bs':bs,'sim':sf,'dca':False}; st['ht'] += 1
                    save_st(st); print(f"{W}[{bs}] 🎯 {'[محاكاة]' if sf else '[شراء صاعد]'} {s} @ {ap:.6f} | {dsc}{X}", flush=True)
            if not pks: print(f"[{ts()}] 🔍 مسح العملات الصاعدة (5m+15m) [{'محاكاة' if fu<6 else 'حقيقي'} ${fu:.1f}] | الناجحة: #{st['wins']} | المفتوحة: {len(pos)}/{MAX_OP}", flush=True)
    except Exception as e: print(f"{R}[{ts()}] ⚠️ خطأ: {e}{X}", flush=True)
    time.sleep(3)
