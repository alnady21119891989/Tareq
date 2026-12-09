import time, urllib.request
from datetime import datetime, timezone, timedelta
import ccxt

ex = ccxt.gate({'enableRateLimit': True, 'options': {'defaultType': 'spot'}})
BAD_T = ('3L/', '3S/', '5L/', '5S/', 'UP/', 'DOWN/', 'BEAR/', 'BULL/', 'ETF')
STABLES = {'USDC/USDT', 'FDUSD/USDT', 'DAI/USDT', 'USDD/USDT', 'USDE/USDT', 'USD1/USDT', 'PYUSD/USDT', 'EURC/USDT', 'PAXG/USDT', 'XAUT/USDT'}

DELIST_WATCH = {
    'ZKL/USDT', 'FOXY/USDT', 'ARCH/USDT', 'ADAPAD/USDT', 'CWS/USDT',
    'PLANET/USDT', 'NODE/USDT', 'RVV/USDT', 'BIFIF/USDT', 'ALPA/USDT',
    'D2T/USDT', 'BTS/USDT', 'DHV/USDT', 'HOPPY/USDT', 'SHIRO/USDT',
    'STIK/USDT', 'DUREV/USDT', 'AOG/USDT', 'FLY/USDT', 'SMB/USDT',
    'SWAY/USDT', 'NFE/USDT', 'MART/USDT', 'LOA/USDT', 'ES/USDT'
}

prev_data = {}
vol_hist = {}
alerted = {}

def ts():
    return datetime.now(timezone(timedelta(hours=3))).strftime('%H:%M:%S')

def send_alert(title, msg):
    print(f"\n🚨 {title}\n{msg}\n", flush=True)
    try:
        url = "https://" + "ntfy" + "." + "sh" + "/tareq_pump_2119"
        req = urllib.request.Request(
            url,
            data=msg.encode('utf-8'),
            headers={'Title': title.encode('utf-8'), 'Priority': 'high'}
        )
        urllib.request.urlopen(req, timeout=10)
    except Exception as e:
        print(f"[{ts()}] ❌ خطأ إرسال: {e}", flush=True)

def verify_real_inflow(s, limit=40):
    tr = ex.fetch_trades(s, limit=limit)
    if len(tr) < 4:
        return 0.0, 0.0, 0.0, 0.0
    inflow = sum((t['cost'] or t['price'] * t['amount']) for t in tr if t.get('side') == 'buy')
    outflow = sum((t['cost'] or t['price'] * t['amount']) for t in tr if t.get('side') == 'sell')
    net_flow = inflow - outflow
    tot = inflow + outflow
    buy_pct = (inflow / tot * 100.0) if tot > 0 else 0.0
    return inflow, outflow, net_flow, buy_pct

ex.load_markets()
valid_symbols = {
    s for s, m in ex.markets.items()
    if s.endswith('/USDT') and m.get('active', True) and s not in STABLES and not any(t in s for t in BAD_T)
}

send_alert("الرادار الشامل يعمل!", "يراقب الآن: عملات الحذف + العملات الميتة + العملات النشطة المرشحة للبامب.")

while True:
    try:
        tk = ex.fetch_tickers()
        cands = []

        for s in valid_symbols:
            d = tk.get(s)
            if not d: continue
            p = d.get('last')
            v24 = d.get('quoteVolume')
            chg24 = d.get('percentage') or 0
            if not p or v24 is None: continue

            is_delist = s in DELIST_WATCH
            is_dead = (v24 <= 15000.0)
            is_mid = (15000.0 < v24 <= 2000000.0)

            if not (is_delist or is_dead or is_mid):
                continue

            if s in prev_data:
                old_p, old_v = prev_data[s]
                delta_v = max(0.0, v24 - old_v)
                p_jump = ((p - old_p) / old_p) * 100.0 if old_p > 0 else 0

                hist = vol_hist.setdefault(s, [])
                if len(hist) >= 3 and time.time() - alerted.get(s, 0) >= 1800:
                    avg_1m = sum(hist) / len(hist)
                    mult = (delta_v / avg_1m) if avg_1m > 0 else 10.0

                    if is_delist and delta_v >= 60.0 and mult >= 3.0 and p_jump >= 0.6:
                        cands.append((3, delta_v, mult, s, p, p_jump, chg24, v24, "عملة حذف ST"))
                    elif is_dead and delta_v >= 80.0 and mult >= 6.0 and p_jump >= 0.8:
                        cands.append((2, delta_v, mult, s, p, p_jump, chg24, v24, "عملة ميتة استيقظت"))
                    elif is_mid and delta_v >= 1000.0 and mult >= 6.0 and 1.5 <= p_jump <= 8.0 and chg24 <= 25.0:
                        cands.append((1, delta_v, mult, s, p, p_jump, chg24, v24, "بامب عملة نشطة"))

                hist.append(delta_v)
                if len(hist) > 10:
                    hist.pop(0)

            prev_data[s] = (p, v24)

        for prio, delta_v, mult, s, p, p_jump, chg24, v24, tag in sorted(cands, reverse=True)[:5]:
            try:
                inf, outf, net_f, bpct = verify_real_inflow(s, 40)
                ob = ex.fetch_order_book(s, limit=5)
                bv = sum(b[1] for b in ob['bids']) if ob['bids'] else 0
                av = sum(a[1] for a in ob['asks']) if ob['asks'] else 0
                ob_ratio = (bv / av) if av > 0 else 0

                min_net = 60.0 if prio == 3 else (75.0 if prio == 2 else 800.0)
                min_bpct = 72.0 if prio >= 2 else 70.0

                if net_f >= min_net and bpct >= min_bpct and ob_ratio >= 1.5:
                    alerted[s] = time.time()
                    msg = (
                        f"السعر: {p} (قفزة دقيقة: +{p_jump:.2f}% | اليوم: {chg24:+.1f}%)\n"
                        f"صافي التدفق المؤكد (Net Inflow): +${net_f:.2f} (شراء ${inf:.0f} / بيع ${outf:.0f})\n"
                        f"نسبة الشراء الحقيقي: {bpct:.0f}% | تضاعف السيولة: {mult:.1f}x\n"
                        f"سيولة 24h: ${v24:.0f} | قوة الدفتر: {ob_ratio:.1f}x\n"
                        f"التوقيت (عدن): {ts()}"
                    )
                    send_alert(f"[{tag}] سيولة مؤكدة: {s}", msg)
            except Exception:
                continue

        print(f"[{ts()}] 📡 مسح شامل (حذف + ميتة + نشطة) | المرشحة: {len(cands)}", flush=True)
    except Exception as e:
        print(f"[{ts()}] ⚠️ تنبيه: {e}", flush=True)

    time.sleep(60)
    
