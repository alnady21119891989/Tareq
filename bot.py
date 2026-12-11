import time, urllib.request
from datetime import datetime, timezone, timedelta
import ccxt

ex = ccxt.gate({'enableRateLimit': True, 'options': {'defaultType': 'spot'}})

# قائمة عملات الحذف المحددة (مضافة إليها ALPH و ITA)
DELIST_TIERS = {
    # الفئة 1: عملات خفيفة وميتة جداً (عتبة Net Inflow: +35$)
    'BIFIF/USDT': (35.0, 'خفيفة'), 'DHV/USDT': (35.0, 'خفيفة'),
    'STIK/USDT': (35.0, 'خفيفة'),  'AOG/USDT': (35.0, 'خفيفة'),
    'FLY/USDT': (35.0, 'خفيفة'),   'SMB/USDT': (35.0, 'خفيفة'),
    'SWAY/USDT': (35.0, 'خفيفة'),  'NFE/USDT': (35.0, 'خفيفة'),
    'MART/USDT': (35.0, 'خفيفة'),  'LOA/USDT': (35.0, 'خفيفة'),
    'ES/USDT': (35.0, 'خفيفة'),
    # الفئة 2: عملات متوسطة (عتبة Net Inflow: +120$ إلى +200$)
    'CWS/USDT': (120.0, 'متوسطة'),    'ADAPAD/USDT': (120.0, 'متوسطة'),
    'D2T/USDT': (120.0, 'متوسطة'),    'BTS/USDT': (120.0, 'متوسطة'),
    'NODE/USDT': (120.0, 'متوسطة'),   'RVV/USDT': (120.0, 'متوسطة'),
    'ITA/USDT': (120.0, 'متوسطة'),    'ALPH/USDT': (200.0, 'متوسطة'),
    # الفئة 3: عملات كبيرة السيولة (عتبة Net Inflow: +450$)
    'ZKL/USDT': (450.0, 'كبيرة'),     'ARCH/USDT': (450.0, 'كبيرة'),
    'PLANET/USDT': (450.0, 'كبيرة')
}

prev_tk, p_hist, alerted, silent_alerted = {}, {}, {}, {}

def ts():
    return datetime.now(timezone(timedelta(hours=3))).strftime('%H:%M:%S')

def day_ms():
    u = datetime.now(timezone.utc)
    d = u.replace(hour=16, minute=0, second=0, microsecond=0)
    return int((d - timedelta(days=1) if u < d else d).timestamp() * 1000)

def send_alert(title, msg, sym=None):
    print(f"\n🚨 {title}\n{msg}\n", flush=True)
    try:
        url = "https://" + "ntfy" + "." + "sh" + "/tareq_pump_2119"
        hd = {'Title': title.encode('utf-8'), 'Priority': 'urgent'}
        if sym:
            u = f"https://gate.io{sym.replace('/','_')}"
            hd['Click'] = u
            hd['Actions'] = f"view, فتح التداول فورا {sym}, {u}".encode('utf-8')
        urllib.request.urlopen(urllib.request.Request(url, data=msg.encode('utf-8'), headers=hd), timeout=8)
    except Exception as e:
        print(f"[{ts()}] ❌ خطأ: {e}", flush=True)

def netflows(s):
    tr = ex.fetch_trades(s, limit=150)
    if not tr:
        return 0, 0, 0, 0, 0, 0, 0, 0
    nm, dm = int(time.time() * 1000), day_ms()
    i5 = o5 = bc = idy = ody = 0
    for t in tr:
        tm = t.get('timestamp') or 0
        c = t.get('cost') or (t['price'] * t['amount'])
        ib = (t.get('side') == 'buy')
        if tm >= dm:
            if ib: idy += c
            else: ody += c
        if (nm - tm) <= 300000:
            if ib: i5 += c; bc += 1
            else: o5 += c
    tot = i5 + o5
    return i5, o5, i5 - o5, (i5 / tot * 100 if tot else 0), bc, idy, ody, idy - ody

ex.load_markets()
delist = sorted([s for s in DELIST_TIERS if s in ex.markets and ex.markets[s].get('active', True)])
send_alert("رادار عملات الحذف يعمل!", f"يراقب الآن {len(delist)} عملة حذف (بما فيها ITA و ALPH) كل 3 ثوانٍ.")

loop_cnt = 0
while True:
    try:
        tk = ex.fetch_tickers()
        now = time.time()

        # 1. الصيد الفوري للشرارة في أول 3 ثوانٍ (قبل ابتعاد السعر)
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
                        obr = (bv / av) if av else 0
                        alerted[s] = now
                        msg = (
                            f"⚡ شرارة فورية ({tn})\n"
                            f"السعر: {p} (حركة 5m: {move_5m:+.2f}% | اليوم: {chg:+.1f}%)\n"
                            f"💰 5m Net: +${n5:.2f} (شراء ${i5:.0f}/بيع ${o5:.0f})\n"
                            f"📅 اليوم Net: +${ndy:.2f} | شراء:{bp:.0f}% | الدفتر:{obr:.1f}x | {ts()}"
                        )
                        send_alert(f"🚨 بداية بامب الآن: {s}", msg, s)
            prev_tk[s] = (p, v24)

        loop_cnt += 1

        # 2. مسح كل 60 ثانية لكشف عملات الحذف ذات الـ Net Inflow اليومي العالي والسعر الثابت
        if loop_cnt % 20 == 0:
            for s in delist:
                if now - silent_alerted.get(s, 0) < 3600: continue
                d = tk.get(s, {}); p = d.get('last'); chg = d.get('percentage') or 0
                if not p or not (-3.0 <= chg <= 5.0): continue
                rq, tn = DELIST_TIERS[s]
                try:
                    i5, o5, n5, bp, bc, idy, ody, ndy = netflows(s)
                    tot_d = idy + ody
                    day_bpct = (idy / tot_d * 100.0) if tot_d > 0 else 0
                    if ndy >= (rq * 1.5) and day_bpct >= 68.0:
                        ob = ex.fetch_order_book(s, limit=5)
                        bv = sum(b[1] for b in ob['bids']) if ob['bids'] else 0
                        av = sum(a[1] for a in ob['asks']) if ob['asks'] else 0
                        obr = (bv / av) if av else 0
                        silent_alerted[s] = now
                        msg = (
                            f"🤫 تجميع يومي صامت ({tn})\n"
                            f"السعر ثابت عند: {p} (تغير اليوم: {chg:+.2f}%)\n"
                            f"📅 صافي اليوم (Net Inflow): +${ndy:.2f} (شراء ${idy:.0f} / بيع ${ody:.0f})\n"
                            f"نسبة الشراء اليومي: {day_bpct:.0f}% | قوة الدفتر: {obr:.1f}x | {ts()}"
                        )
                        send_alert(f"🤫 [تجميع صامت عالي ST] {s}", msg, s)
                except Exception: continue
            print(f"[{ts()}] 🎯 رادار عملات الحذف نشط ({len(delist)} عملة)...", flush=True)

    except Exception as e:
        print(f"[{ts()}] ⚠️ تنبيه: {e}", flush=True)
    time.sleep(3)
