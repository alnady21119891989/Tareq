import time, urllib.request
from datetime import datetime, timezone, timedelta
import ccxt

ex = ccxt.gate({'enableRateLimit': True, 'options': {'defaultType': 'spot'}})

BAD_T = ('3L/','3S/','5L/','5S/','UP/','DOWN/','BEAR/','BULL/','ETF')
BAD_K = ('LEV','MARGIN','BEAR','BULL','3L','3S','5L','5S','3ULL','MEME','DOGE','SHIB','PEPE','FLOKI','BONK','WIF','INU','ELON','TRUMP','MAGA','CAT','DOG','FROG','MOG','BABY','PUP','APE','MONKEY','DUCK','FOX','PIG','WOLF','NEIRO','POPCAT','BRETT','TURBO','BOME','MEW','MYRO','LADYS','WOJAK','CHAD','HOPPY','SHIRO','DUREV','CHEEMS','COQ','TOSHI','SPX','PNUT','ACT','GOAT','MOODENG','CHILLGUY','FART','SLERF','BOOK','WEN','SAMO','KISHU','AKITA','HOGE','PIT','LEASH','BONE','TREAT','BET','CASINO','DICE','POKER','LOTTO','LOTTERY','ROLL','GAMBLE','GAMBLING','WAGER','WIN','SPIN','SLOT','JACKPOT','ROULETTE','BINGO','PREDICT','PREDICTION','BOOKIE','ODDS','SPORTBET','FUN','RLB','BCG','WINR','BETS','SHFL','CHZ','LEND','LENDING','BORROW','LOAN','AAVE','COMP','COMPOUND','MKR','MAKER','VENUS','XVS','ALPACA','ALPA','CREAM','YIELD','INTEREST','STAKE','STAKING','VAULT','MORPHO','EUL','EULER','RDNT','RADIANT','KAVA','JST','SUN','SPELL','QI','BENQI','TRU','TRUEFI','MPL','MAPLE','CFG','CENTRIFUGE','GFI','GOLDFINCH','PENDLE','ETHENA','ENA','STOCK','XSTOCK','EQUITY','GSTOCK')
STABLES = {'USDC/USDT','FDUSD/USDT','DAI/USDT','USDD/USDT','USDE/USDT','USD1/USDT','PYUSD/USDT','EURC/USDT','PAXG/USDT','XAUT/USDT'}
MAJORS = {'BTC/USDT','ETH/USDT','BNB/USDT','SOL/USDT','XRP/USDT','ADA/USDT','TRX/USDT','TON/USDT','LTC/USDT','BCH/USDT'}

DELIST_TIERS = {
    'BIFIF/USDT':(35.0,'خفيفة'),'DHV/USDT':(35.0,'خفيفة'),'STIK/USDT':(35.0,'خفيفة'),'AOG/USDT':(35.0,'خفيفة'),
    'FLY/USDT':(35.0,'خفيفة'),'SMB/USDT':(35.0,'خفيفة'),'SWAY/USDT':(35.0,'خفيفة'),'NFE/USDT':(35.0,'خفيفة'),
    'MART/USDT':(35.0,'خفيفة'),'LOA/USDT':(35.0,'خفيفة'),'ES/USDT':(35.0,'خفيفة'),
    'CWS/USDT':(120.0,'متوسطة'),'ADAPAD/USDT':(120.0,'متوسطة'),'D2T/USDT':(120.0,'متوسطة'),
    'BTS/USDT':(120.0,'متوسطة'),'NODE/USDT':(120.0,'متوسطة'),'RVV/USDT':(120.0,'متوسطة'),
    'ZKL/USDT':(450.0,'كبيرة'),'ARCH/USDT':(450.0,'كبيرة'),'PLANET/USDT':(450.0,'كبيرة')
}

prev_data, vol_hist, alerted = {}, {}, {}

def ts(): return datetime.now(timezone(timedelta(hours=3))).strftime('%H:%M:%S')

def day_ms():
    u = datetime.now(timezone.utc)
    d = u.replace(hour=16, minute=0, second=0, microsecond=0)
    return int((d - timedelta(days=1) if u < d else d).timestamp() * 1000)

def get_other_exchanges_coins():
    # جمع كل العملات الموجودة في المنصات الكبرى الأخرى لاستبعادها
    others = set()
    ex_ids = ['binance', 'bybit', 'okx', 'kucoin', 'bitget', 'mexc', 'htx']
    for eid in ex_ids:
        try:
            e = getattr(ccxt, eid)({'enableRateLimit': True})
            mk = e.load_markets()
            for sym, info in mk.items():
                if info.get('active', True) and info.get('base'):
                    others.add(info['base'].upper())
        except Exception:
            continue
    return others

def clean(s, m, other_bases):
    if not s.endswith('/USDT') or not m.get('active',True) or s in STABLES or s in MAJORS or any(t in s for t in BAD_T): return False
    b = s.split('/')[0].upper()
    # استبعاد أي عملة موجودة في أي منصة أخرى (تُبقى الحصرية في Gate.io فقط)
    if b in other_bases: return False
    if len(b) >= 5 and b.endswith('X') and b[:-1].isalpha(): return False
    if any(k == b or (len(k) >= 4 and k in b) for k in BAD_K): return False
    inf = m.get('info', {})
    return not any(k in f"{inf.get('name','')} {inf.get('tags','')} {inf.get('category','')}".upper() for k in BAD_K)

def send_alert(title, msg, sym=None):
    print(f"\n🚨 {title}\n{msg}\n", flush=True)
    try:
        url = "https://" + "ntfy" + "." + "sh" + "/tareq_pump_2119"
        hd = {'Title': title.encode('utf-8'), 'Priority': 'high'}
        if sym:
            u = f"https://gate.io{sym.replace('/','_')}"
            hd['Click'] = u; hd['Actions'] = f"view, فتح التداول {sym}, {u}".encode('utf-8')
        urllib.request.urlopen(urllib.request.Request(url, data=msg.encode('utf-8'), headers=hd), timeout=10)
    except Exception as e: print(f"[{ts()}] ❌ خطأ: {e}", flush=True)

def netflows(s):
    tr = ex.fetch_trades(s, limit=150)
    if not tr: return 0,0,0,0,0,0,0,0
    nm, dm = int(time.time()*1000), day_ms()
    i5 = o5 = bc = idy = ody = 0
    for t in tr:
        tm = t.get('timestamp') or 0
        c = t.get('cost') or (t['price']*t['amount'])
        ib = (t.get('side') == 'buy')
        if tm >= dm:
            if ib: idy += c
            else: ody += c
        if (nm - tm) <= 300000:
            if ib: i5 += c; bc += 1
            else: o5 += c
    tot = i5 + o5
    return i5, o5, i5-o5, (i5/tot*100 if tot else 0), bc, idy, ody, idy-ody

print(f"[{ts()}] 🔍 جاري فحص المنصات الأخرى لعزل العملات الحصرية في Gate.io فقط...", flush=True)
other_bases = get_other_exchanges_coins()
ex.load_markets()
valid = {s for s, m in ex.markets.items() if clean(s, m, other_bases)}
delist = sorted([s for s in DELIST_TIERS if s in valid])

send_alert("رادار العملات الحصرية في Gate.io يعمل!", f"تم عزل {len(valid)} عملة حصرية في Gate.io فقط (منها {len(delist)} عملة حذف) غير موجودة في 7 منصات كبرى.")

while True:
    try:
        tk = ex.fetch_tickers()
        for s in delist:
            if time.time() - alerted.get(s,0) < 1200: continue
            d = tk.get(s, {}); p = d.get('last'); chg = d.get('percentage') or 0
            if not p: continue
            rq, tn = DELIST_TIERS[s]
            try:
                i5, o5, n5, bp, bc, idy, ody, ndy = netflows(s)
                if n5 >= rq and bp >= 75 and bc >= 3 and ndy > 0:
                    c15 = ex.fetch_ohlcv(s, '15m', limit=2)
                    op = c15[-1][1] if c15 else p
                    mv = ((p-op)/op*100) if op else 0
                    if -1.5 <= mv <= 2.5:
                        ob = ex.fetch_order_book(s, limit=5)
                        bv = sum(b[1] for b in ob['bids']) if ob['bids'] else 0
                        av = sum(a[1] for a in ob['asks']) if ob['asks'] else 0
                        obr = (bv/av) if av else 0
                        alerted[s] = time.time()
                        msg = f"حصرية في Gate.io | الفئة: {tn}\nالسعر: {p} (15m:{mv:+.2f}% | اليوم:{chg:+.1f}%)\n⚡ 5m Net: +${n5:.2f} (شراء ${i5:.0f}/بيع ${o5:.0f})\n📅 اليوم Net: +${ndy:.2f} (دخول ${idy:.0f}/خروج ${ody:.0f})\nشراء:{bp:.0f}% ({bc} صفقات) | الدفتر:{obr:.1f}x | {ts()}"
                        send_alert(f"[حصرية Gate - حذف {tn}] {s}", msg, s)
            except Exception: continue

        cands = []
        for s in valid:
            if s in DELIST_TIERS: continue
            d = tk.get(s, {}); p = d.get('last'); v24 = d.get('quoteVolume'); chg = d.get('percentage') or 0
            if not p or v24 is None: continue
            dead, act = (v24 <= 15000), (15000 < v24 <= 50000000)
            if not (dead or act): continue
            if s in prev_data:
                op, ov = prev_data[s]; dv = max(0.0, v24-ov); pj = ((p-op)/op*100) if op else 0
                h = vol_hist.setdefault(s, [])
                if len(h) >= 6 and time.time()-alerted.get(s,0) >= 1800:
                    av20 = sum(h)/len(h); ml = (dv/av20) if av20 else 10.0
                    if dead and dv >= 70 and ml >= 6 and 0 <= pj <= 3: cands.append((2, dv, ml, s, p, pj, chg, "حصرية ميتة تتجمع"))
                    elif act and dv >= 1500 and ml >= 6 and 1.2 <= pj <= 10 and chg <= 30: cands.append((1, dv, ml, s, p, pj, chg, "انفجار حصرية نشطة"))
                h.append(dv)
                if len(h) > 15: h.pop(0)
            prev_data[s] = (p, v24)

        for pr, dv, ml, s, p, pj, chg, tg in sorted(cands, reverse=True)[:4]:
            try:
                i5, o5, n5, bp, bc, idy, ody, ndy = netflows(s)
                ob = ex.fetch_order_book(s, limit=5)
                bv = sum(b[1] for b in ob['bids']) if ob['bids'] else 0
                av = sum(a[1] for a in ob['asks']) if ob['asks'] else 0
                obr = (bv/av) if av else 0
                if n5 >= (65 if pr==2 else 1000) and bp >= 70 and ndy > 0 and obr >= 1.4:
                    alerted[s] = time.time()
                    msg = f"حصرية في Gate.io | السعر: {p} (20s:{pj:+.2f}% | اليوم:{chg:+.1f}%)\n⚡ 5m Net: +${n5:.2f} (شراء ${i5:.0f}/بيع ${o5:.0f})\n📅 اليوم Net: +${ndy:.2f} (دخول ${idy:.0f}/خروج ${ody:.0f})\nشراء:{bp:.0f}% | سيولة:{ml:.1f}x | الدفتر:{obr:.1f}x | {ts()}"
                    send_alert(f"[{tg}] سيولة مؤكدة: {s}", msg, s)
            except Exception: continue

        print(f"[{ts()}] 💎 مسح العملات الحصرية في Gate.io ({len(delist)} حذف + {len(valid)} حصرية) | مرشحة: {len(cands)}", flush=True)
    except Exception as e: print(f"[{ts()}] ⚠️ تنبيه: {e}", flush=True)
    time.sleep(20)
                
