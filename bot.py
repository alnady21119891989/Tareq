import os, time, json
from datetime import datetime, timezone, timedelta
import ccxt

ex = ccxt.gate({'apiKey': os.environ.get('GATE_API_KEY', ''), 'secret': os.environ.get('GATE_SECRET_KEY', ''), 'enableRateLimit': True, 'options': {'defaultType': 'spot'}})

USDT_PER_TRADE, MAX_OPEN, MAX_HR_FAST, DROP_MIN_PCT, COOLDOWN_HRS = 25.0, 3, 6, 90.0, 2
SF = 'no_sl_state.json'
IGNORE = {'USDT', 'GT', 'SNFT1', 'USDC', 'FDUSD', 'DAI', 'USDD', 'USDE', 'USD1', 'PYUSD', 'EURC', 'PAXG', 'XAUT'}
BAD_TAGS = ('3L/', '3S/', '5L/', '5S/', 'UP/', 'DOWN/', 'BEAR/', 'BULL/', 'ETF')
BANNED_KW = (
    'MEME', 'DOGE', 'SHIB', 'PEPE', 'FLOKI', 'BONK', 'WIF', 'INU', 'ELON', 'TRUMP', 'MAGA',
    'CAT', 'DOG', 'FROG', 'MOG', 'BABY', 'PUP', 'APE', 'MONKEY', 'DUCK', 'FOX', 'PIG', 'WOLF',
    'NEIRO', 'POPCAT', 'BRETT', 'TURBO', 'BOME', 'MEW', 'MYRO', 'LADYS', 'WOJAK', 'CHAD',
    'BET', 'CASINO', 'DICE', 'POKER', 'LOTTO', 'ROLL', 'GAMBLE', 'WIN', 'SPIN', 'SLOT', 'FUN',
    'LEV', 'MARGIN', 'BEAR', 'BULL', '3L', '3S', '5L', '5S', 'DISC', 'CD', 'PUMP', 'UAI', 'UNIFAI',
    'LEND', 'BORROW', 'LOAN', 'AAVE', 'COMP', 'MKR', 'YIELD', 'INTEREST', 'STAKE', 'VAULT', 'GOLD', 'PAXG', 'XAUT'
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
             for s, d in tickers.items() if s not in active and is_clean(s, st) and d.get('last') and d.get('percentage') is not None and (d.get('quoteVolume') or 0) >= 50000]
    cands.sort(reverse=True); cpicks, fpicks = [], []
    for vol, sym, p, chg, lo, hi in cands[:200]:
        try:
            if need_c and not cpicks and vol >= 150000:
                d1 = ex.fetch_ohlcv(sym, '1d', limit=120)
                if len(d1) >= 30:
                    pk = max(x[2] for x in d1); dp = ((pk - p) / pk) * 100.0 if pk > 0 else 0
                    if dp >= DROP_MIN_PCT:
                        l7 = min(x[3] for x in d1[-7:]); bnc = ((p - l7) / l7) * 100.0 if l7 > 0 else 0
                        if (2.0 <= bnc <= 45.0) and (d1[-1][4] > d1[-1][1]):
                            cpicks.append((dp, sym, p, f"انهيار -{dp:.1f}% | ارتداد +{bnc:.1f}%")); continue
            if need_f and len(fpicks) < 2 and (-4.0 <= chg <= 22.0) and lo and hi and hi > lo and (0.10 <= (p - lo)/(hi - lo) <= 0.88):
                c15 = ex.fetch_ohlcv(sym, '15m', limit=10)
                if len(c15) >= 8:
                    av = sum(x[5] for x in c15[-7:-1]) / 6.0; cv = c15[-1][5]
                    hg = ((p - c15[-4][1]) / c15[-4][1]) * 100.0
                    o, c = c15[-1][1], c15[-1][4]; r1 = max(x[2] for x in c15[-5:-1])
                    if av > 0 and (cv >= av * 1.25) and (0.15 <= hg <= 6.5) and (p >= r1 * 0.992) and (c > o):
                        ob = ex.fetch_order_book(sym, limit=3)
                        if ob['bids'] and ob['asks'] and (((ob['asks'][0][0] - ob['bids'][0][0]) / ob['bids'][0][0]) * 100.0) <= 1.0:
                            vm = cv / av; fpicks.append((vm, sym, p, f"سيولة {vm:.1f}x | صعود +{hg:.2f}%"))
            if (not need_c or cpicks) and (not need_f or len(fpicks) >= 2): break
        except Exception: continue
    cpicks.sort(reverse=True); fpicks.sort(reverse=True); return cpicks, fpicks

def buy_now(sym, p, usdt):
    o = ex.create_market_buy_order(sym, float(ex.amount_to_precision(sym, usdt / p)))
    time.sleep(1.5); inf = ex.fetch_order(o['id'], sym)
    return inf.get('average') or p, ex.fetch_balance().get(sym.split('/')[0], {}).get('free', 0)

def sell_now(sym, qty): ex.create_market_sell_order(sym, float(ex.amount_to_precision(sym, qty)))

st = load_st(); pos = {}; l_scan = 0; l_mon = 0; ex.load_markets()
print(f"{CYN}[{fts()}] 🌐 البوت يعمل (مراقبة كل دقيقة | 200 عملة) | الناجحة: #{st['wins']} | الأرباح: +${st['usd']:.2f}{RST}", flush=True)

try:
    for c, amt in ex.fetch_balance().get('free', {}).items():
        if c not in IGNORE and amt > 0 and f"{c}/USDT" in ex.markets:
            s = f"{c}/USDT"
            if is_clean(s, {'sold': {}}):
                cp = ex.fetch_ticker(s)['last']
                if amt * cp >= 3.0:
                    m = st['meta'].get(s, {}); ent, md, bt, bs = m.get('e', cp), m.get('m', 'FAST'), m.get('bt', time.time()), m.get('bs', fts())
                    pos[s] = {'e': ent, 'amt': amt, 'pk': 0.0, 'm': md, 'bt': bt, 'bs': bs, 'sim': False}
    for s, m in list(st['meta'].items()):
        if s not in pos and m.get('sim', False) and is_clean(s, {'sold': {}}):
            pos[s] = {'e': m['e'], 'amt': USDT_PER_TRADE / m['e'], 'pk': 0.0, 'm': m['m'], 'bt': m['bt'], 'bs': m['bs'], 'sim': True}
except Exception as e: print(f"{RED}[{ts()}] تنبيه: {e}{RST}", flush=True)

while True:
    try:
        if chr_s() != st.get('hr'):
            print(f"{MAG}[{fts()}] ⏰ تقرير الساعة {st['hr']} | ربح الساعة: {st['hw']} | الكلي: #{st['wins']} (+${st['usd']:.2f}){RST}", flush=True)
            st['hr'] = chr_s(); st['ht'] = 0; st['hw'] = 0; save_st(st)
        tickers = ex.fetch_tickers(); live = []
        for s in list(pos.keys()):
            x = pos[s]; cp = tickers.get(s, {}).get('last') or ex.fetch_ticker(s)['last']
            pnl = ((cp - x['e']) / x['e']) * 100.0
            if pnl > x['pk']: x['pk'] = pnl
            live.append(f"{s}({x['m']}): {GRN if pnl>=0 else RED}{pnl:+.2f}%{RST}[قمة:{x['pk']:+.2f}%]")
            tps, trd = (100.0, 8.0) if x['m'] == 'CRASH' else (2.0, 0.4)
            if x['pk'] >= tps and (x['pk'] - pnl) >= trd:
                tag = "[محاكاة]" if x.get('sim') else "[حقيقي]"
                sq = x['amt'] if x.get('sim') else min(x['amt'], ex.fetch_balance().get(s.split('/')[0], {}).get('free', 0))
                if not x.get('sim') and sq * cp >= 3.0: sell_now(s, sq)
                st['wins'] += 1; st['hw'] += 1; net = (cp - x['e']) * sq; st['usd'] += max(0.0, net)
                print(f"{GRN}🏆 {tag} [الناجحة #{st['wins']}] {s} ({x['m']}) | {x['bs']}->{fts()} ({dur_s(time.time()-x['bt'])}) | ربح: {pnl:+.2f}% (+${net:.2f}) | الإجمالي: #{st['wins']}{RST}", flush=True)
                st['sold'][s] = time.time(); st['meta'].pop(s, None); del pos[s]; save_st(st)
        if live and (time.time() - l_mon >= 60):
            l_mon = time.time(); print(f"{CYN}[{ts()}] 📊 المفتوحة ({len(pos)}/{MAX_OPEN}): " + " | ".join(live) + f"{RST}", flush=True)
        co = sum(1 for v in pos.values() if v['m'] == 'CRASH'); fo = sum(1 for v in pos.values() if v['m'] == 'FAST')
        nc, nf = (co < 1 and len(pos) < MAX_OPEN), (fo < 2 and len(pos) < MAX_OPEN and st['ht'] < MAX_HR_FAST)
        if (nc or nf) and (time.time() - l_scan >= 20):
            l_scan = time.time(); fu = ex.fetch_balance().get('USDT', {}).get('free', 0)
            cpk, fpk = scan_opps(tickers, st, set(pos.keys()), nc, nf)
            for md, pks in [('CRASH', cpk[:1]), ('FAST', fpk[:MAX_HR_FAST - st['ht']])]:
                for _, s, p, dsc in pks:
                    if len(pos) >= MAX_OPEN: break
                    fu = ex.fetch_balance().get('USDT', {}).get('free', 0)
                    ap, bq, sim_f = (*buy_now(s, p, min(USDT_PER_TRADE, fu * 0.98)), False) if fu >= 6.0 else (p, USDT_PER_TRADE / p, True)
                    if bq > 0:
                        bn, bs = time.time(), fts(); pos[s] = {'e': ap, 'amt': bq, 'pk': 0.0, 'm': md, 'bt': bn, 'bs': bs, 'sim': sim_f}
                        st['meta'][s] = {'e': ap, 'm': md, 'bt': bn, 'bs': bs, 'sim': sim_f}
                        if md == 'FAST': st['ht'] += 1
                        save_st(st); print(f"{WHT}[{bs}] 🎯 {'[محاكاة]' if sim_f else '[شراء]'} ({md}) {s} @ {ap:.6f} | {dsc}{RST}", flush=True)
            if not cpk and not fpk: print(f"[{ts()}] 🔍 مسح 200 عملة [{'محاكاة' if fu<6 else 'حقيقي'} ${fu:.1f}] | الناجحة: #{st['wins']} | المفتوحة: {len(pos)}/{MAX_OPEN}", flush=True)
    except Exception as e: print(f"{RED}[{ts()}] ⚠️ خطأ: {e}{RST}", flush=True)
    time.sleep(3)
                  
