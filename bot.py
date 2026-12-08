import os, time, json
from datetime import datetime, timezone, timedelta
import ccxt

ex = ccxt.gate({'apiKey': os.environ.get('GATE_API_KEY', ''), 'secret': os.environ.get('GATE_SECRET_KEY', ''), 'enableRateLimit': True, 'options': {'defaultType': 'spot'}})
USDT_AMT, MAX_OP, TP_NORM, TP_DCA, TR_D, CD_MIN = 25.0, 6, 1.0, 4.0, 0.20, 45
SF = 'flash_dip_no_sl.json'
IGN = {'USDT','GT','SNFT1','USDC','FDUSD','DAI','USDD','USDE','USD1','PYUSD','EURC','PAXG','XAUT','TAUR','BTC','ETH','XRP','BNB','SOL','ADA','LTC','BCH','TRX','TON','DOT','LINK','XLM','HBAR','AVAX','ATOM','ETC','UNI','MNT','PI','SUI','WLD','FIL','XDC','STONK','APT','ARB','OP','NEAR','ICP','VET','ALGO','FTM','INJ','TIA','SEI','CRO','CFX','OKB','KCS','MX','SWARMS','PIPPIN'}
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
    try: json.dump(st, open(SF,'w')); os.system('git config user.name "b" && git config user.email "b@g.c" && git add flash_dip_no_sl.json && git commit -m "u" >/dev/null 2>&1 && git push >/dev/null 2>&1 &')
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

def btc_safe():
    try: b = ex.fetch_ohlcv('BTC/USDT','5m',limit=4); return len(b)>=3 and b[-1][4] >= b[-3][1]*0.996
    except Exception: return True

def scan_dip(tk, st, act):
    if not btc_safe(): return []
    cands = sorted([(d['quoteVolume'],s,d['last'],d['percentage']) for s,d in tk.items() if s not in act and clean(s,st) and d.get('last') and d.get('percentage') is not None and -6.0<=d['percentage']<=12.0 and 250000<=(d.get('quoteVolume') or 0)<=15000000], reverse=True)
    picks = []
    for vol, s, p, chg in cands[:130]:
        try:
            c5 = ex.fetch_ohlcv(s, '5m', limit=8)
            if len(c5) < 6: continue
            hi_15m = max(x[2] for x in c5[-4:-1])
            drop_pct = ((hi_15m - c5[-2][3]) / hi_15m) * 100.0 if hi_15m > 0 else 0
            if 2.2 <= drop_pct <= 5.5 and c5[-1][4] > c5[-1][1] and p > c5[-2][4]:
                ob = ex.fetch_order_book(s, limit=5)
                if not ob['bids'] or not ob['asks']: continue
                sp = ((ob['asks'][0][0] - ob['bids'][0][0]) / ob['bids'][0][0]) * 100.0
                bv = sum(b[1] for b in ob['bids']); av = sum(a[1] for a in ob['asks'])
                if sp <= 0.30 and av > 0 and (bv / av) >= 1.3:
                    picks.append((drop_pct + (bv/av), s, p, f"ارتداد من هبوط -{drop_pct:.1f}% | OB:{bv/av:.1f}x"))
            if len(picks) >= 2: break
        except Exception: continue
    return sorted(picks, reverse=True)

st = load_st(); pos = {}; ex.load_markets()
print(f"{C}[{ts()}] 🛡️ قناص الهبوط الخاطف (تتبع متحرك Trailing +{TP_NORM}% | معزّز +{TP_DCA}%) | اليوم: 🏆 {st['dw']} / ⚠️ {st['df']}{X}", flush=True)

for s, m in list(st['meta'].items()):
    if clean(s, {'sold':{}}): m.setdefault('pk', 0.0); pos[s] = m

l_sc, l_mn = 0, 0
while True:
    try:
        if ds() != st.get('day'):
            print(f"\n{M}==================================================\n📅 [التقرير اليومي {st['day']}] 🏆 ناجحة: {st['dw']} | ⚠️ متعثرة (DCA): {st['df']} | ربح اليوم: +${st['d_usd']:.2f}\n=================================================={X}\n", flush=True)
            st['day'], st['dw'], st['df'], st['d_usd'] = ds(), 0, 0, 0.0; save_st(st)
        tk = ex.fetch_tickers(); lv = []
        for s in list(pos.keys()):
            x = pos[s]; cp = tk.get(s,{}).get('last') or ex.fetch_ticker(s)['last']; pnl = ((cp-x['e'])/x['e'])*100.0
            if pnl > x.get('pk', 0.0): x['pk'] = pnl
            if not x.get('dca') and pnl <= -3.5:
                fu = ex.fetch_balance().get('USDT',{}).get('free',0)
                if x.get('sim'):
                    aq = USDT_AMT/cp; x['e'] = ((x['e']*x['amt'])+(cp*aq))/(x['amt']+aq); x['amt'] += aq; x['dca'] = True; x['pk'] = 0.0
                    st['fails'] += 1; st['df'] += 1; st['meta'][s] = x; save_st(st)
                    print(f"{Y}[{ts()}] ⚠️ [صفقة متعثرة -> تعزيز DCA] {s} @ {cp:.6f} | التتبع الجديد: +{TP_DCA}%{X}", flush=True)
                elif fu >= 6.0:
                    o = ex.create_market_buy_order(s, float(ex.amount_to_precision(s, min(USDT_AMT, fu*0.98)/cp))); time.sleep(1.5)
                    ap = ex.fetch_order(o['id'],s).get('average') or cp; bq = ex.fetch_balance().get(s.split('/')[0],{}).get('free',0)
                    if bq > x['amt']:
                        x['e'] = ((x['e']*x['amt'])+(ap*(bq-x['amt'])))/bq; x['amt'] = bq; x['dca'] = True; x['pk'] = 0.0
                        st['fails'] += 1; st['df'] += 1; st['meta'][s] = x; save_st(st)
                        print(f"{Y}[{ts()}] ⚠️ [صفقة متعثرة -> تعزيز DCA] {s} @ {ap:.6f} | التتبع الجديد: +{TP_DCA}%{X}", flush=True)
            tgt = TP_DCA if x.get('dca') else TP_NORM
            lv.append(f"{s}{'[DCA]' if x.get('dca') else ''}: {G if pnl>=0 else R}{pnl:+.2f}%{X}[قمة:{x['pk']:+.2f}%]")
            if x['pk'] >= tgt and (x['pk'] - pnl) >= TR_D:
                sq = x['amt']
                if not x.get('sim'):
                    sq = min(sq, ex.fetch_balance().get(s.split('/')[0],{}).get('free',0))
                    if sq*cp>=3.0: ex.create_market_sell_order(s, float(ex.amount_to_precision(s, sq)))
                net = (cp-x['e'])*sq; st['wins'] += 1; st['dw'] += 1; st['usd'] += max(0.0, net); st['d_usd'] += max(0.0, net)
                print(f"\n{G}**************************************************\n🏆💰 [صفقة ناجحة مميزة #{st['wins']}] {s} {'(بعد التعزيز DCA)' if x.get('dca') else ''}\n⏰ التوقيت: {fts()} | الربح: +{pnl:.2f}% (قمة: +{x['pk']:.2f}%) | +${net:.2f}\n📅 اليوم ({st['day']}): 🏆 {st['dw']} ناجحة | ⚠️ {st['df']} متعثرة | ربح اليوم: +${st['d_usd']:.2f}\n**************************************************{X}\n", flush=True)
                st['sold'][s] = time.time(); st['meta'].pop(s,None); del pos[s]; save_st(st)
        if lv and time.time()-l_mn>=60: l_mn = time.time(); print(f"{C}[{ts()}] 📊 المفتوحة ({len(pos)}/{MAX_OP}) | اليوم [🏆 {st['dw']} / ⚠️ {st['df']}]: " + " | ".join(lv) + f"{X}", flush=True)
        if len(pos)<MAX_OP and time.time()-l_sc>=15:
            l_sc = time.time(); fu = ex.fetch_balance().get('USDT',{}).get('free',0); pks = scan_dip(tk, st, set(pos.keys()))
            for _, s, p, dsc in pks:
                if len(pos)>=MAX_OP: break
                sf = fu < 6.0; ap, bq = (p, USDT_AMT/p) if sf else (p, 0)
                if not sf:
                    o = ex.create_market_buy_order(s, float(ex.amount_to_precision(s, min(USDT_AMT, fu*0.98)/p))); time.sleep(1.5)
                    ap = ex.fetch_order(o['id'],s).get('average') or p; bq = ex.fetch_balance().get(s.split('/')[0],{}).get('free',0)
                if bq>0:
                    pos[s] = {'e':ap,'amt':bq,'pk':0.0,'sim':sf,'dca':False}; st['meta'][s] = pos[s]; save_st(st)
                    print(f"{W}[{ts()}] 🎯 {'[محاكاة]' if sf else '[شراء ارتداد]'} {s} @ {ap:.6f} | {dsc} | تتبع +{TP_NORM}%{X}", flush=True)
            if not pks: print(f"[{ts()}] 🔍 انتظار هبوط خاطف | اليوم: 🏆 {st['dw']} ناجحة / ⚠️ {st['df']} متعثرة | مفتوحة: {len(pos)}/{MAX_OP}", flush=True)
    except Exception as e: print(f"{R}[{ts()}] ⚠️ خطأ: {e}{X}", flush=True)
    time.sleep(2)
