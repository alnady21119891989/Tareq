import os, time, json, math
from datetime import datetime, timezone, timedelta
import ccxt

ex = ccxt.gate({'apiKey': os.environ.get('GATE_API_KEY', ''), 'secret': os.environ.get('GATE_SECRET_KEY', ''), 'enableRateLimit': True, 'options': {'defaultType': 'spot'}})
USDT_AMT, MAX_OP, TP_NORM, TP_DCA, CD_MIN = 25.0, 8, 1.2, 4.0, 20
SF = 'scalp_turbo_state.json'
IGN = {'USDT','GT','SNFT1','USDC','FDUSD','DAI','USDD','USDE','USD1','PYUSD','EURC','PAXG','XAUT','TAUR','BTC','ETH','XRP','BNB','SOL','ADA','LTC','BCH','TRX','TON','DOT','LINK','XLM','HBAR','AVAX','ATOM','ETC','UNI'}
BAD_T = ('3L/','3S/','5L/','5S/','UP/','DOWN/','BEAR/','BULL/','ETF')
BAD_K = ('MEME','DOGE','SHIB','PEPE','FLOKI','BONK','WIF','INU','ELON','TRUMP','MAGA','CAT','DOG','FROG','MOG','BABY','PUP','APE','MONKEY','DUCK','FOX','PIG','WOLF','NEIRO','POPCAT','BRETT','TURBO','BOME','MEW','MYRO','LADYS','WOJAK','CHAD','BET','CASINO','DICE','POKER','LOTTO','ROLL','GAMBLE','WIN','SPIN','SLOT','FUN','LEV','MARGIN','BEAR','BULL','3L','3S','5L','5S','DISC','CD','PUMP','UAI','UNIFAI','LEND','BORROW','LOAN','AAVE','COMP','MKR','YIELD','INTEREST','STAKE','VAULT','GOLD','STOCK','EQUITY','XSTOCK','GSTOCK')
G, C, Y, R, W, X = '\033[1;32m', '\033[1;36m', '\033[1;33m', '\033[1;31m', '\033[1;97m', '\033[0m'

def ntz(): return datetime.now(timezone(timedelta(hours=3)))
def fts(): return ntz().strftime('%Y-%m-%d %H:%M:%S')
def ts(): return ntz().strftime('%H:%M:%S')

def load_st():
    try:
        if os.path.exists(SF):
            d = json.load(open(SF))
            for k, v in [('sold',{}),('meta',{}),('wins',0),('usd',0.0),('w_list',[])]: d.setdefault(k, v)
            return d
    except Exception: pass
    return {'sold':{},'meta':{},'wins':0,'usd':0.0,'w_list':[]}

def save_st(st):
    try: json.dump(st, open(SF,'w')); os.system('git config user.name "b" && git config user.email "b@g.c" && git add scalp_turbo_state.json && git commit -m "u" >/dev/null 2>&1 && git push >/dev/null 2>&1 &')
    except Exception: pass

def indicators_5m(c5):
    closes = [x[4] for x in c5]
    # 1. حساب RSI السريع (فترة 7)
    g = [max(closes[i]-closes[i-1], 0) for i in range(1, len(closes))]
    l = [max(closes[i-1]-closes[i], 0) for i in range(1, len(closes))]
    ag, al = sum(g[-7:])/7.0, sum(l[-7:])/7.0
    rsi7 = 100.0 if al == 0 else 100.0 - (100.0 / (1.0 + ag/al))
    # 2. حساب البولينجر باند (20 شمعة، انحراف 2)
    win = closes[-20:]
    sma = sum(win) / 20.0
    std = math.sqrt(sum((p - sma)**2 for p in win) / 20.0)
    lower_bb = sma - (2.0 * std)
    # 3. حساب VWAP اللحظي
    tp_vol = sum(((x[2]+x[3]+x[4])/3.0) * x[5] for x in c5[-20:])
    tot_vol = sum(x[5] for x in c5[-20:])
    vwap = (tp_vol / tot_vol) if tot_vol > 0 else sma
    return rsi7, lower_bb, vwap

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

def scan_turbo(tk, st, act):
    cands = sorted([(d['quoteVolume'],s,d['last'],d['percentage']) for s,d in tk.items() if s not in act and clean(s,st) and d.get('last') and d.get('percentage') is not None and -6.0<=d['percentage']<=15.0 and 200000<=(d.get('quoteVolume') or 0)<=35000000], reverse=True)
    picks = []
    for vol, s, p, chg in cands[:140]:
        try:
            c5 = ex.fetch_ohlcv(s, '5m', limit=25)
            if len(c5) < 22: continue
            rsi7, lower_bb, vwap = indicators_5m(c5)
            # إشارة دخول مزدوجة سريعة:
            # أ) ارتداد من قاع البولينجر باند + RSI(7) < 28 + شمعة خضراء
            # ب) أو اختراق VWAP للأعلى مع زخم شراء
            cond_bb = (c5[-2][3] <= lower_bb * 1.003 or p <= lower_bb * 1.005) and (rsi7 < 28) and (c5[-1][4] > c5[-1][1])
            cond_vwap = (c5[-2][4] < vwap and p > vwap) and (45 <= rsi7 <= 65) and (c5[-1][4] > c5[-1][1])
            if cond_bb or cond_vwap:
                ob = ex.fetch_order_book(s, limit=5)
                if not ob['bids'] or not ob['asks']: continue
                sp = ((ob['asks'][0][0] - ob['bids'][0][0]) / ob['bids'][0][0]) * 100.0
                bid_vol = sum(b[1] for b in ob['bids'])
                ask_vol = sum(a[1] for a in ob['asks'])
                # شرط اختلال دفتر الأوامر: طلبات الشراء أكبر من عروض البيع بـ 1.5 مرة على الأقل
                if sp <= 0.40 and ask_vol > 0 and (bid_vol / ask_vol) >= 1.5:
                    reason = f"BB+RSI7:{rsi7:.0f}" if cond_bb else f"VWAP+OB:{bid_vol/ask_vol:.1f}x"
                    picks.append((bid_vol/ask_vol, s, p, reason))
            if len(picks) >= 3: break
        except Exception: continue
    return sorted(picks, reverse=True)

st = load_st(); pos = {}; ex.load_markets()
print(f"{C}[{ts()}] ⚡ بوت السكالبينج الفائق (BB + RSI7 + VWAP + OrderBook) | الناجحة: 🏆 {st['wins']}{X}", flush=True)
if st['w_list']: print(f"{G}⭐ آخر الصفقات الناجحة: " + " | ".join(st['w_list'][-5:]) + f"{X}", flush=True)

for s, m in list(st['meta'].items()):
    if clean(s, {'sold':{}}): pos[s] = m

l_sc, l_mn = 0, 0
while True:
    try:
        tk = ex.fetch_tickers(); lv = []
        for s in list(pos.keys()):
            x = pos[s]; cp = tk.get(s,{}).get('last') or ex.fetch_ticker(s)['last']; pnl = ((cp-x['e'])/x['e'])*100.0
            if not x.get('dca') and pnl <= -3.5:
                fu = ex.fetch_balance().get('USDT',{}).get('free',0)
                if x.get('sim'):
                    aq = USDT_AMT/cp; x['e'] = ((x['e']*x['amt'])+(cp*aq))/(x['amt']+aq); x['amt'] += aq; x['dca'] = True
                    st['meta'][s] = x; save_st(st); print(f"{Y}[{ts()}] ➕ [تعزيز DCA] {s} @ {cp:.6f} | الهدف الجديد: +{TP_DCA}%{X}", flush=True)
                elif fu >= 6.0:
                    o = ex.create_market_buy_order(s, float(ex.amount_to_precision(s, min(USDT_AMT, fu*0.98)/cp))); time.sleep(1.5)
                    ap = ex.fetch_order(o['id'],s).get('average') or cp; bq = ex.fetch_balance().get(s.split('/')[0],{}).get('free',0)
                    if bq > x['amt']:
                        x['e'] = ((x['e']*x['amt'])+(ap*(bq-x['amt'])))/bq; x['amt'] = bq; x['dca'] = True
                        st['meta'][s] = x; save_st(st); print(f"{Y}[{ts()}] ➕ [تعزيز DCA] {s} @ {ap:.6f} | الهدف الجديد: +{TP_DCA}%{X}", flush=True)
            tgt = TP_DCA if x.get('dca') else TP_NORM
            lv.append(f"{s}{'[DCA]' if x.get('dca') else ''}: {G if pnl>=0 else R}{pnl:+.2f}%{X}(هدف:{tgt}%)")
            if pnl >= tgt:
                sq = x['amt']
                if not x.get('sim'):
                    sq = min(sq, ex.fetch_balance().get(s.split('/')[0],{}).get('free',0))
                    if sq*cp>=3.0: ex.create_market_sell_order(s, float(ex.amount_to_precision(s, sq)))
                net = (cp-x['e'])*sq; st['wins'] += 1; st['usd'] += max(0.0, net)
                rec = f"#{st['wins']} {s} (+{pnl:.2f}% | {ts()})"
                st['w_list'].append(rec); st['w_list'] = st['w_list'][-20:]
                print(f"\n{G}**************************************************\n🏆💰 [صفقة ناجحة مميزة #{st['wins']}] {s} {'(بعد التعزيز DCA)' if x.get('dca') else ''}\n⏰ التوقيت: {fts()} | الربح: +{pnl:.2f}% (+${net:.2f})\n📊 إجمالي الصفقات الناجحة: 🏆 {st['wins']} | الصافي: +${st['usd']:.2f}\n**************************************************{X}\n", flush=True)
                st['sold'][s] = time.time(); st['meta'].pop(s,None); del pos[s]; save_st(st)
        if lv and time.time()-l_mn>=60: l_mn = time.time(); print(f"{C}[{ts()}] 📊 المفتوحة ({len(pos)}/{MAX_OP}): " + " | ".join(lv) + f"{X}", flush=True)
        if len(pos)<MAX_OP and time.time()-l_sc>=12:
            l_sc = time.time(); fu = ex.fetch_balance().get('USDT',{}).get('free',0); pks = scan_turbo(tk, st, set(pos.keys()))
            for _, s, p, dsc in pks:
                if len(pos)>=MAX_OP: break
                sf = fu < 6.0; ap, bq = (p, USDT_AMT/p) if sf else (p, 0)
                if not sf:
                    o = ex.create_market_buy_order(s, float(ex.amount_to_precision(s, min(USDT_AMT, fu*0.98)/p))); time.sleep(1.5)
                    ap = ex.fetch_order(o['id'],s).get('average') or p; bq = ex.fetch_balance().get(s.split('/')[0],{}).get('free',0)
                if bq>0:
                    pos[s] = {'e':ap,'amt':bq,'sim':sf,'dca':False}; st['meta'][s] = pos[s]; save_st(st)
                    print(f"{W}[{ts()}] ⚡ {'[محاكاة]' if sf else '[شراء سريع]'} {s} @ {ap:.6f} | {dsc} | هدف: +{TP_NORM}%{X}", flush=True)
            if not pks: print(f"[{ts()}] 🔍 مسح 140 عملة (BB+VWAP+OB) | الناجحة: 🏆 {st['wins']} | مفتوحة: {len(pos)}/{MAX_OP}", flush=True)
    except Exception as e: print(f"{R}[{ts()}] ⚠️ خطأ: {e}{X}", flush=True)
    time.sleep(2)
