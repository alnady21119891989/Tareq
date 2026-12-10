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

prev_tk, p_hist, vol_hist, alerted, silent_alerted = {}, {}, {}, {}, {}

def ts(): return datetime.now(timezone(timedelta(hours=3))).strftime('%H:%M:%S')

def day_ms():
    u = datetime.now(timezone.utc)
    d = u.replace(hour=16, minute=0, second=0, microsecond=0)
    return int((d - timedelta(days=1) if u < d else d).timestamp() * 1000)

def get_others():
    others = set()
    for eid in ['binance', 'bybit', 'okx', 'kucoin', 'bitget', 'mexc', 'htx']:
        try:
            mk = getattr(ccxt, eid)({'enableRateLimit': True}).load_markets()
            for sym, inf in mk.items():
                if inf.get('active', True) and inf.get('base'): others.add(inf['base'].upper())
        except Exception: continue
    return others

def clean(s, m, others):
    if not s.endswith('/USDT') or not m.get('active',True) or s in STABLES or s in MAJORS or any(t in s for t in BAD_T): return False
    b = s.split('/')[0].upper()
    if b in others or (len(b) >= 5 and b.endswith('X') and b[:-1].isalpha()): return False
    if any(k == b or (len(k) >= 4 and k in b) for k in BAD_K): return False
    inf = m.get('info', {})
    return not any(k in f"{inf.get('name','')} {inf.get('tags','')} {inf.get('category','')}".upper() for k in BAD_K)

def send_alert(title, msg, sym=None):
    print(f"\n🚨 {title}\n{msg}\n", flush=True)
    try:
        url = "https://" + "ntfy" + "." + "sh" + "/tareq_pump_2119"
        hd = {'Title': title.encode('utf-8'), 'Priority': 'urgent'}
        if sym:
            u = f"https://gate.io{sym.replace('/','_')}"
            hd['Click'] = u; hd['Actions'] = f"view, فتح التداول فورا {sym}, {u}".encode('utf-8')
        urllib.request.urlopen(urllib.request.Request(url, data=msg.encode('utf-8'), headers=hd), timeout=8)
    except Exception as e: print(f"[{ts()}] ❌ خطأ: {e}", flush=True)

def netflows(s):
    tr = ex.fetch_trades(s, limit=150)
    if not tr: return 0,0,0,0,0,0,0,0
    nm, dm = int(time.time()*1000), day_ms()
    i5 = o5 = bc = idy = ody = 0
    for t in tr:
        tm = t.get('timestamp') or 0; c = t.get('cost') or (t['price']*t['amount']); ib = (t.get('side') == 'buy')
        if tm >= dm:
            if ib: idy += c
            else: ody += c
        if (nm - tm) <= 300000:
            if ib: i5 += c; bc += 1
            else: o5 += c
    tot = i5 + o5
    return i5, o5, i5-o5, (i5/tot*100 if tot else 0), bc, idy, ody, idy-ody

others = get_others()
ex.load_markets()
valid = {s for s, m in ex.markets.items() if clean(s, m, others)}
delist = sorted([s for s in DELIST_TIERS if s in valid])
send_alert("رادار الشرارة + التجميع الصامت يعمل!", f"يرصد الشرارة الفورية (3s) + عملات الحذف ذات الـ Net Inflow العالي والسعر الثابت ({len(delist)} حذف + {len(valid)} حصرية).")

loop_cnt = 0
while True:
    try:
        tk = ex.fetch_tickers()
        now = time.time()

        # 1. الصيد الفوري للشرارة في أول 3 ثوانٍ لعملات الحذف
        for s in delist:
            d = tk.get(s, {}); p = d.get('last'); v24 = d.get('quoteVolume'); chg = d.get('percentage') or 0
            if not p or v24 is None: continue
            ph = p_hist.setdefault(s, [])
            ph.append((now, p))
            while ph and now - ph[0][0] > 300: ph.pop(0)

            if s in prev_tk and now - alerted.get(s, 0) >= 900:
                op, ov = prev_tk[s]
                dv = max(0.0, v24 - ov)
                rq, tn = DELIST_TIERS[s]
                base_5m = ph[0][1] if ph else p
                move_5m = ((p - base_5m) / base_5m * 100.0) if base_5m else 0.0

                if dv >= rq and p >= op and -1.0 <= move_5m <= 12.0:
                    i5, o5, n5, bp, bc, idy, ody, ndy = netflows(s)
                    if n5 >= rq and bp >= 70 and bc >= 2:
                        ob = ex.fetch_order_book(s, limit=5)
                        bv = sum(b[1] for b in ob['bids']) if ob['bids'] else 0
                        av = sum(a[1] for a in ob['asks']) if ob['asks'] else 0
                        obr = (bv/av) if av else 0
                        alerted[s] = now
                        msg = f"⚡ شرارة فورية (حصرية Gate - {tn})\nالسعر: {p} (حركة 5m: {move_5m:+.2f}% | اليوم: {chg:+.1f}%)\n💰 5m Net: +${n5:.2f} (شراء ${i5:.0f}/بيع ${o5:.0f})\n📅 اليوم Net: +${ndy:.2f} | شراء:{bp:.0f}% | الدفتر:{obr:.1f}x | {ts()}"
                        send_alert(f"🚨 بداية بامب الآن: {s}", msg, s)
            prev_tk[s] = (p, v24)

        loop_cnt += 1

        # 2. مسح كل 60 ثانية (20 دورة × 3s) لكشف عملات الحذف ذات الـ Net Inflow اليومي العالي والسعر الثابت
        if loop_cnt % 20 == 0:
            for s in delist:
                if now - silent_alerted.get(s, 0) < 3600: continue # تنبيه مرة كل ساعة لكل عملة تتجمع بصمت
                d = tk.get(s, {}); p = d.get('last'); chg = d.get('percentage') or 0
                if not p or not (-3.0 <= chg <= 4.0): continue # شرط ثبات السعر اليومي
                rq, tn = DELIST_TIERS[s]
                try:
                    i5, o5, n5, bp, bc, idy, ody, ndy = netflows(s)
                    tot_d = idy + ody
                    day_bpct = (idy / tot_d * 100.0) if tot_d > 0 else 0
                    # إذا كان صافي التدفق اليومي >= ضعف عتبة العملة وبنسبة شراء يومية >= 68% والسعر لا يزال ثابتاً
                    if ndy >= (rq * 1.5) and day_bpct >= 68.0:
                        ob = ex.fetch_order_book(s, limit=5)
                        bv = sum(b[1] for b in ob['bids']) if ob['bids'] else 0
                        av = sum(a[1] for a in ob['asks']) if ob['asks'] else 0
                        obr = (bv/av) if av else 0
                        silent_alerted[s] = now
                        msg = f"🤫 تجميع يومي صامت (الفئة: {tn})\nالسعر ثابت عند: {p} (تغير اليوم: {chg:+.2f}%)\n📅 صافي اليوم (Net Inflow): +${ndy:.2f} (شراء ${idy:.0f} / بيع ${ody:.0f})\nنسبة الشراء اليومي: {day_bpct:.0f}% | قوة الدفتر: {obr:.1f}x\n⏰ {ts()}"
                        send_alert(f"🤫 [تجميع صامت عالي ST] {s}", msg, s)
                except Exception: continue

        # 3. مسح باقي العملات الحصرية في Gate.io كل 15 ثانية
        if loop_cnt % 5 == 0:
            for s in valid:
                if s in DELIST_TIERS: continue
                d = tk.get(s, {}); p = d.get('last'); v24 = d.get('quoteVolume'); chg = d.get('percentage') or 0
                if not p or v24 is None or v24 > 50000000: continue
                if s in prev_tk and now - alerted.get(s, 0) >= 1800:
                    op, ov = prev_tk[s]; dv = max(0.0, v24-ov); pj = ((p-op)/op*100) if op else 0
                    h = vol_hist.setdefault(s, [])
                    if len(h) >= 4:
                        av15 = sum(h)/len(h); ml = (dv/av15) if av15 else 10.0
                        dead = (v24 <= 15000)
                        if (dead and dv >= 75 and ml >= 6 and 0.5 <= pj <= 6) or (not dead and dv >= 1200 and ml >= 6 and 1.2 <= pj <= 8 and chg <= 25):
                            i5, o5, n5, bp, bc, idy, ody, ndy = netflows(s)
                            if n5 >= (65 if dead else 900) and bp >= 70 and ndy > 0:
                                alerted[s] = now
                                msg = f"السعر: {p} (قفزة: {pj:+.2f}% | اليوم: {chg:+.1f}%)\n⚡ 5m Net: +${n5:.2f} | 📅 اليوم Net: +${ndy:.2f}\nشراء:{bp:.0f}% | سيولة:{ml:.1f}x | {ts()}"
                                send_alert(f"[حصرية Gate] شرارة سيولة: {s}", msg, s)
                    h.append(dv)
                    if len(h) > 12: h.pop(0)
                prev_tk[s] = (p, v24)
            print(f"[{ts()}] ⚡ رادار 3s + كاشف التجميع الصامت نشط ({len(delist)} حذف + {len(valid)} حصرية)", flush=True)

    except Exception as e: print(f"[{ts()}] ⚠️ تنبيه: {e}", flush=True)
    time.sleep(3)
