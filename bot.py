import os, time, json
from datetime import datetime, timezone, timedelta
import ccxt

ex = ccxt.gate({'apiKey': os.environ.get('GATE_API_KEY', ''), 'secret': os.environ.get('GATE_SECRET_KEY', ''), 'enableRateLimit': True, 'options': {'defaultType': 'spot'}})

# الإعدادات: 25 دولار للصفقة + بدون وقف خسارة + تجديد العملات كل 6 ساعات + حفظ تلقائي في GitHub
USDT_PER_TRADE, MAX_OPEN, MAX_HR_FAST, DROP_MIN_PCT, COOLDOWN_HRS = 25.0, 3, 3, 90.0, 6
SF = 'no_sl_state.json'
IGNORE = {'USDT', 'GT', 'SNFT1', 'USDC', 'FDUSD', 'DAI', 'USDD', 'USDE', 'USD1', 'PYUSD', 'EURC'}
BAD_TAGS = ('3L/', '3S/', '5L/', '5S/', 'UP/', 'DOWN/', 'BEAR/', 'BULL/', 'ETF')
BANNED_KW = (
    'MEME', 'DOGE', 'SHIB', 'PEPE', 'FLOKI', 'BONK', 'WIF', 'INU', 'ELON', 'TRUMP', 'MAGA',
    'CAT', 'DOG', 'FROG', 'MOG', 'BABY', 'PUP', 'APE', 'MONKEY', 'DUCK', 'FOX', 'PIG', 'WOLF',
    'NEIRO', 'POPCAT', 'BRETT', 'TURBO', 'BOME', 'MEW', 'MYRO', 'LADYS', 'WOJAK', 'CHAD',
    'BET', 'CASINO', 'DICE', 'POKER', 'LOTTO', 'ROLL', 'GAMBLE', 'WIN', 'SPIN', 'SLOT', 'FUN',
    'LEV', 'MARGIN', 'BEAR', 'BULL', '3L', '3S', '5L', '5S', 'DISC', 'CD', 'PUMP', 'UAI', 'UNIFAI',
    'LEND', 'BORROW', 'LOAN', 'AAVE', 'COMP', 'MKR', 'YIELD', 'INTEREST', 'STAKE', 'VAULT'
)
GRN, CYN, YEL, RED, WHT, MAG, RST = '\033[1;32m', '\033[1;36m', '\033[1;33m', '\033[1;31m', '\033[1;97m', '\033[1;35m', '\033[0m'

def now_tz(): return datetime.now(timezone(timedelta(hours=3)))
def fts(): return now_tz().strftime('%Y-%m-%d %H:%M:%S')
def ts(): return now_tz().strftime('%H:%M:%S')
def chr_s(): return now_tz().strftime('%Y-%m-%d %H:00')
def dur_s(s): h, m = divmod(int(s // 60), 60); return f"{h}س {m}د" if h > 0 else f"{m}د {int(s%60)}ث"

def load_st():
    try:
        if os.path.exists(SF):
            d = json.load(open(SF))
            for k, v in [('hr', chr_s()), ('ht', 0), ('hw', 0), ('sold', {}), ('meta', {}), ('wins', 0), ('usd', 0.0)]: d.setdefault(k, v)
            return d
    except Exception: pass
    return {'hr': chr_s(), 'ht': 0, 'hw': 0, 'sold': {}, 'meta': {}, 'wins': 0, 'usd': 0.0}

def save_st(st):
    try:
        json.dump(st, open(SF, 'w'))
        os.system('git config user.name "bot" && git config user.email "bot@github.com" && git add no_sl_state.json && git commit -m "u" >/dev/null 2>&1 && git push >/dev/null 2>&1 &')
    except Exception: pass

def is_clean(sym, st):
    if not sym.endswith('/USDT') or (time.time() - st['sold'].get(sym, 0)) < COOLDOWN_HRS * 3600: return False
    if any(t in sym for t in BAD_TAGS): return False
    b = sym.split('/')[0].upper()
    if b in IGNORE or any(k in b for k in BANNED_KW): return False
    try:
        m = ex.market(sym)
        if not m.get('active', True): return False
        inf = m.get('info', {})
        if any(k in f"{inf.get('name','')} {inf.get('tags','')} {inf.get('category','')}".upper() for k in BANNED_KW): return False
        dt = inf.get('delisting_time') or inf.get('delist_time')
        if dt and float(dt) > 0: return False
    except Exception: return False
    return True

def scan_opps(tickers, st, active, need_c, need_f):
    cands = [(d['quoteVolume'], s, d['last'], d['percentage'], d.get('low'), d.get('high'))
             for s, d in tickers.items() if s not in active and is_clean(s, st) and d.get('last') and d.get('percentage') is not None and (d.get('quoteVolume') or 0) >= 400000]
    cands.sort(reverse=True); cpicks, fpicks = [], []
    for vol, sym, p, chg, lo, hi in cands[:50]:
        try:
            ob = ex.fetch_order_book(sym, limit=5)
            if not ob['bids'] or not ob['asks']: continue
            sp = ((ob['asks'][0][0] - ob['bids'][0][0]) / ob['bids'][0][0]) * 100.0
            if sp > 0.7: continue
            if need_c and not cpicks and vol >= 500000:
                d1 = ex.fetch_ohlcv(sym, '1d', limit=120)
                if len(d1) >= 30:
                    pk = max(x[2] for x in d1); dp = ((pk - p) / pk) * 100.0 if pk > 0 else 0
                    if dp >= DROP_MIN_PCT:
                        l7 = min(x[3] for x in d1[-7:]); bnc = ((p - l7) / l7) * 100.0 if l7 > 0 else 0
                        av = sum(x[5] for x in d1[-6:-1]) / 5.0
                        if (5.0 <= bnc <= 35.0) and (d1[-1][4] > d1[-1][1]) and (d1[-1][5] >= av * 1.2):
                            cpicks.append((dp, sym, p, f"انهيار -{dp:.1f}% | ارتداد +{bnc:.1f}%")); continue
            if need_f and len(fpicks) < 2 and sp <= 0.55 and (-1.0 <= chg <= 11.0) and lo and hi and hi > lo and (0.25 <= (p - lo)/(hi - lo) <= 0.72):
                c15 = ex.fetch_ohlcv(sym, '15m', limit=16)
                if len(c15) >= 14:
                    av = sum(x[5] for x in c15[-13:-1]) / 12.0; cv, pv = c15[-1][5], c15[-2][5]
                    hg = ((p - c15[-4][1]) / c15[-4][1]) * 100.0
                    o, h, l, c = c15[-1][1], c15[-1][2], c15[-1][3], c15[-1][4]
                    bd = ((c - o) / (h - l)) if h > l else 0; r2 = max(x[2] for x in c15[-9:-1])
                    if av > 0 and (cv >= av * 2.2 or (cv > pv * 1.5 and cv > av * 1.6)) and (0.4 <= hg <= 3.5) and (p >= r2 * 0.998) and (c > o) and (bd >= 0.55):
                        vm = cv / av; fpicks.append((vm, sym, p, f"سيولة {vm:.1f}x | صعود +{hg:.2f}%"))
        except Exception: continue
    cpicks.sort(reverse=True); fpicks.sort(reverse=True); return cpicks, fpicks

def buy_now(sym, p, usdt):
    o = ex.create_market_buy_order(sym, float(ex.amount_to_precision(sym, usdt / p)))
    time.sleep(1.5); inf = ex.fetch_order(o['id'], sym)
    return inf.get('average') or p, ex.fetch_balance().get(sym.split('/')[0], {}).get('free', 0)

def sell_now(sym, qty): ex.create_market_sell_order(sym, float(ex.amount_to_precision(sym, qty)))

st = load_st(); pos = {}; l_scan = 0; ex.load_markets()
print(f"{CYN}[{fts()}] 🛡️ البوت يعمل ($25/صفقة | بدون وقف خسارة | GitHub Sync) | الناجحة: #{st['wins']} | الأرباح: +${st['usd']:.2f}{RST}", flush=True)

try:
    for c, amt in ex.fetch_balance().get('free', {}).items():
        if c not in IGNORE and amt > 0 and f"{c}/USDT" in ex.markets:
            s = f"{c}/USDT"
            if is_clean(s, {'sold': {}}):
                cp = ex.fetch_ticker(s)['last']
                if amt * cp >= 3.0:
                    m = st['meta'].get(s, {}); ent, md, bt, bs = m.get('e', cp), m.get('m', 'FAST'), m.get('bt', time.time()), m.get('bs', fts())
                    pos[s] = {'e': ent, 'amt': amt, 'pk': 0.0, 'm': md, 'bt': bt, 'bs': bs}
                    print(f"{YEL}[{ts()}] 🔄 استئناف {s} [{md}] | شراء: {bs} @ {ent:.6f}{RST}", flush=True)
except Exception as e: print(f"{RED}[{ts()}] تنبيه: {e}{RST}", flush=True)

while True:
    try:
        if chr_s() != st.get('hr'):
            print(f"{MAG}[{fts()}] ⏰ تقرير الساعة {st['hr']} | ربح الساعة: {st['hw']} | الكلي: #{st['wins']} (+${st['usd']:.2f}){RST}", flush=True)
            st['hr'] = chr_s(); st['ht'] = 0; st['hw'] = 0; save_st(st)
        tickers = ex.fetch_tickers()
        for s in list(pos.keys()):
            x = pos[s]; cp = tickers.get(s, {}).get('last') or ex.fetch_ticker(s)['last']
            pnl = ((cp - x['e']) / x['e']) * 100.0
            if pnl > x['pk']: x['pk'] = pnl
            tps, trd = (100.0, 8.0) if x['m'] == 'CRASH' else (2.0, 0.4)
            if x['pk'] >= tps and (x['pk'] - pnl) >= trd:
                sq = min(x['amt'], ex.fetch_balance().get(s.split('/')[0], {}).get('free', 0))
                if sq * cp >= 3.0:
                    sell_now(s, sq); st['wins'] += 1; st['hw'] += 1; net = (cp - x['e']) * sq; st['usd'] += max(0.0, net)
                    print(f"{GRN}🏆 [الصفقة الناجحة #{st['wins']}] {s} ({x['m']}) | شراء: {x['bs']} -> بيع: {fts()} ({dur_s(time.time()-x['bt'])}) | ربح: {pnl:+.2f}% (+${net:.2f}) | الإجمالي: #{st['wins']} (+${st['usd']:.2f}){RST}", flush=True)
                st['sold'][s] = time.time(); st['meta'].pop(s, None); del pos[s]; save_st(st)
        co = sum(1 for v in pos.values() if v['m'] == 'CRASH'); fo = sum(1 for v in pos.values() if v['m'] == 'FAST')
        nc, nf = (co < 1 and len(pos) < MAX_OPEN), (fo < 2 and len(pos) < MAX_OPEN and st['ht'] < MAX_HR_FAST)
        if (nc or nf) and (time.time() - l_scan >= 35):
            l_scan = time.time()
            if ex.fetch_balance().get('USDT', {}).get('free', 0) >= 6.0:
                cpk, fpk = scan_opps(tickers, st, set(pos.keys()), nc, nf)
                for md, pks in [('CRASH', cpk[:1]), ('FAST', fpk[:MAX_HR_FAST - st['ht']])]:
                    for _, s, p, dsc in pks:
                        fu = ex.fetch_balance().get('USDT', {}).get('free', 0)
                        if len(pos) >= MAX_OPEN or fu < 6.0: break
                        ap, bq = buy_now(s, p, min(USDT_PER_TRADE, fu * 0.98))
                        if bq > 0:
                            bn, bs = time.time(), fts(); pos[s] = {'e': ap, 'amt': bq, 'pk': 0.0, 'm': md, 'bt': bn, 'bs': bs}
                            st['meta'][s] = {'e': ap, 'm': md, 'bt': bn, 'bs': bs}
                            if md == 'FAST': st['ht'] += 1
                            save_st(st); print(f"{WHT}[{bs}] 🎯 [شراء {md}] {s} @ {ap:.6f} | {dsc} | هدف: {'+100%' if md=='CRASH' else '+2%'} Trailing{RST}", flush=True)
                if not cpk and not fpk: print(f"[{ts()}] 🔍 مراقبة | الناجحة: #{st['wins']} | المفتوحة: {len(pos)}/{MAX_OPEN}", flush=True)
    except Exception as e: print(f"{RED}[{ts()}] ⚠️ خطأ: {e}{RST}", flush=True)
    time.sleep(3)
    
