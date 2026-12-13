import time, urllib.request
from datetime import datetime, timezone, timedelta
import ccxt

ex = ccxt.gate({'enableRateLimit': True, 'options': {'defaultType': 'spot'}})
SYM = 'BTS/USDT'
TARGET_1 = 0.0008960
TARGET_2 = 0.0026800

prev_p, prev_v = None, None
p_hist = []
last_spark_alert = 0
last_silent_alert = 0
hit_t1 = False
hit_t2 = False

def ts():
    return datetime.now(timezone(timedelta(hours=3))).strftime('%H:%M:%S')

def day_ms():
    u = datetime.now(timezone.utc)
    d = u.replace(hour=16, minute=0, second=0, microsecond=0)
    return int((d - timedelta(days=1) if u < d else d).timestamp() * 1000)

def send_alert(title, msg):
    print(f"\n🚨 {title}\n{msg}\n", flush=True)
    try:
        url = "https://" + "ntfy" + "." + "sh" + "/tareq_pump_2119"
        trade_url = "https://gate.io"
        hd = {
            'Title': title.encode('utf-8'),
            'Priority': 'urgent',
            'Click': trade_url,
            'Actions': f"view, فتح تداول BTS فورا, {trade_url}".encode('utf-8')
        }
        urllib.request.urlopen(urllib.request.Request(url, data=msg.encode('utf-8'), headers=hd), timeout=8)
    except Exception as e:
        print(f"[{ts()}] ❌ خطأ إرسال: {e}", flush=True)

def check_bts_flow():
    tr = ex.fetch_trades(SYM, limit=120)
    if not tr:
        return 0, 0, 0, 0, 0, 0, 0, 0
    nm, dm = int(time.time() * 1000), day_ms()
    i5 = o5 = bc5 = idy = ody = 0
    for t in tr:
        tm = t.get('timestamp') or 0
        c = t.get('cost') or (t['price'] * t['amount'])
        ib = (t.get('side') == 'buy')
        if tm >= dm:
            if ib: idy += c
            else: ody += c
        if (nm - tm) <= 300000:
            if ib: i5 += c; bc5 += 1
            else: o5 += c
    tot5 = i5 + o5
    bpct5 = (i5 / tot5 * 100.0) if tot5 > 0 else 0.0
    return i5, o5, i5 - o5, bpct5, bc5, idy, ody, idy - ody

ex.load_markets()
send_alert("قناص BTS/USDT يعمل الآن!", "يراقب عملة BTS/USDT وحدها كل ثانيتين (السيولة، الدفتر، وأهدافك المعلقة 0.0008960 و 0.0026800).")

loop_cnt = 0
while True:
    try:
        tk = ex.fetch_ticker(SYM)
        p = tk.get('last')
        v24 = tk.get('quoteVolume')
        chg = tk.get('percentage') or 0
        now = time.time()

        if p and v24 is not None:
            p_hist.append((now, p))
            while p_hist and now - p_hist[0][0] > 300:
                p_hist.pop(0)

            # 1. تنبيه فوري عند وصول السعر لأحد أهدافك المعلقة
            if p >= TARGET_1 and not hit_t1:
                hit_t1 = True
                send_alert("🎯 مبروك! BTS وصلت للهدف الأول (0.0008960)!", f"السعر الحالي: {p} (+{chg:.1f}%)\nتم الوصول لأمر البيع الأول (84,351 BTS)!\n⏰ {ts()}")
            if p >= TARGET_2 and not hit_t2:
                hit_t2 = True
                send_alert("🚀🏆 انفجار! BTS وصلت للهدف الثاني (0.0026800)!", f"السعر الحالي: {p} (+{chg:.1f}%)\nتم الوصول لأمر البيع الثاني (161,695 BTS)!\n⏰ {ts()}")

            # 2. رصد شرارة بداية البامب (دخول >= +50$ في ثانيتين أو قفزة سعرية مفاجئة)
            if prev_p is not None and prev_v is not None:
                dv = max(0.0, v24 - prev_v)
                base_5m = p_hist[0][1] if p_hist else p
                move_5m = ((p - base_5m) / base_5m * 100.0) if base_5m else 0.0

                if (dv >= 50.0 or move_5m >= 4.0) and (now - last_spark_alert >= 300):
                    i5, o5, n5, bp5, bc5, idy, ody, ndy = check_bts_flow()
                    if n5 >= 45.0 and bp5 >= 68.0:
                        ob = ex.fetch_order_book(SYM, limit=5)
                        bv = sum(b[1] for b in ob['bids']) if ob['bids'] else 0
                        av = sum(a[1] for a in ob['asks']) if ob['asks'] else 0
                        obr = (bv / av) if av else 0
                        last_spark_alert = now
                        msg = (
                            f"🔥 السعر الآن: {p:.7f} (قفزة 5m: {move_5m:+.2f}% | اليوم: {chg:+.1f}%)\n"
                            f"⚡ تدفق 5 دقائق: +${n5:.2f} (شراء ${i5:.0f} / بيع ${o5:.0f})\n"
                            f"📅 صافي اليوم (Net): +${ndy:.2f} | شراء: {bp5:.0f}% ({bc5} صفقات)\n"
                            f"🧱 قوة دفتر الأوامر: {obr:.1f}x لصالح المشترين | ⏰ {ts()}"
                        )
                        send_alert("🚨 شرارة بامب بدأت في BTS/USDT!", msg)

            # 3. فحص التجميع الصامت كل 60 ثانية (دخول سيولة عالية والسعر لا يزال هادئاً)
            loop_cnt += 1
            if loop_cnt % 30 == 0 and (now - last_silent_alert >= 1800):
                i5, o5, n5, bp5, bc5, idy, ody, ndy = check_bts_flow()
                if n5 >= 75.0 and bp5 >= 75.0 and bc5 >= 3:
                    last_silent_alert = now
                    msg = (
                        f"🤫 تجميع شرائي صامت في القاع!\n"
                        f"السعر الحالي: {p:.7f} (اليوم: {chg:+.1f}%)\n"
                        f"⚡ 5m Net Inflow: +${n5:.2f} (شراء ${i5:.0f} / بيع ${o5:.0f})\n"
                        f"📅 صافي اليوم: +${ndy:.2f} | نسبة الشراء: {bp5:.0f}% | ⏰ {ts()}"
                    )
                    send_alert("🤫 تجميع سيولة صامت في BTS/USDT", msg)

            if loop_cnt % 15 == 0:
                print(f"[{ts()}] 👁️ مراقبة BTS/USDT | السعر: {p:.7f} ({chg:+.2f}%) | 24h Vol: ${v24:.0f}", flush=True)

            prev_p, prev_v = p, v24

    except Exception as e:
        print(f"[{ts()}] ⚠️ تنبيه: {e}", flush=True)

    time.sleep(2)
    
