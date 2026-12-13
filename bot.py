import time, urllib.request
from datetime import datetime, timezone, timedelta
import ccxt

ex = ccxt.gate({'enableRateLimit': True, 'options': {'defaultType': 'spot'}})
SYM = 'BTS/USDT'
TARGET_1 = 0.0008960
TARGET_2 = 0.0026800

seen_trade_ids = set()
last_buy_alert = 0
last_nf_alert = 0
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

ex.load_markets()
init_trades = ex.fetch_trades(SYM, limit=100)
for t in init_trades:
    if t.get('id'):
        seen_trade_ids.add(t['id'])

send_alert("رادار الشراء + Net Inflow لعملة BTS يعمل!", "يرصد أي شراء جديد (+15$+) وتدفق Net Inflow (+25$+) في BTS/USDT كل ثانيتين.")

loop_cnt = 0
while True:
    try:
        tk = ex.fetch_ticker(SYM)
        p = tk.get('last')
        chg = tk.get('percentage') or 0
        now = time.time()
        now_ms = int(now * 1000)
        dm = day_ms()

        # 1. تنبيه الأهداف المعلقة
        if p:
            if p >= TARGET_1 and not hit_t1:
                hit_t1 = True
                send_alert("🎯 مبروك! BTS وصلت للهدف الأول (0.0008960)!", f"السعر: {p} (+{chg:.1f}%)\nتم الوصول لأمر البيع الأول!\n⏰ {ts()}")
            if p >= TARGET_2 and not hit_t2:
                hit_t2 = True
                send_alert("🚀🏆 انفجار! BTS وصلت للهدف الثاني (0.0026800)!", f"السعر: {p} (+{chg:.1f}%)\nتم الوصول لأمر البيع الثاني!\n⏰ {ts()}")

        # 2. سحب الصفقات لحساب الشراء الجديد + صافي Net Inflow (5 دقائق واليوم)
        trades = ex.fetch_trades(SYM, limit=150)
        new_buy_usd = 0.0
        new_sell_usd = 0.0
        new_buy_cnt = 0

        inf_5m = out_5m = cnt_5m = 0.0
        inf_day = out_day = 0.0

        for t in trades:
            tid = t.get('id')
            tms = t.get('timestamp') or 0
            cost = t.get('cost') or (t['price'] * t['amount'])
            is_buy = (t.get('side') == 'buy')

            # حساب Net Inflow اليومي (منذ 7:00 مساءً بتوقيت عدن)
            if tms >= dm:
                if is_buy: inf_day += cost
                else: out_day += cost

            # حساب Net Inflow لآخر 5 دقائق
            if (now_ms - tms) <= 300000:
                if is_buy:
                    inf_5m += cost
                    cnt_5m += 1
                else:
                    out_5m += cost

            # رصد الصفقات الجديدة منذ الفحص السابق
            if tid and tid not in seen_trade_ids:
                seen_trade_ids.add(tid)
                if is_buy:
                    new_buy_usd += cost
                    new_buy_cnt += 1
                else:
                    new_sell_usd += cost

        if len(seen_trade_ids) > 1000:
            seen_trade_ids = set(list(seen_trade_ids)[-500:])

        net_5m = inf_5m - out_5m
        net_day = inf_day - out_day
        tot_5m = inf_5m + out_5m
        bpct_5m = (inf_5m / tot_5m * 100.0) if tot_5m > 0 else 0.0

        # أ. إشعار فوري عند دخول صفقة/صفقات شراء جديدة (+15$ فأكثر)
        if new_buy_usd >= 15.0 and new_buy_usd > new_sell_usd and (now - last_buy_alert >= 40):
            last_buy_alert = now
            ob = ex.fetch_order_book(SYM, limit=5)
            bv = sum(b[1] for b in ob['bids']) if ob['bids'] else 0
            av = sum(a[1] for a in ob['asks']) if ob['asks'] else 0
            obr = (bv / av) if av else 0

            msg = (
                f"💵 شراء دخل الآن: +${new_buy_usd:.2f} ({new_buy_cnt} صفقات) | السعر: {p:.7f} ({chg:+.2f}%)\n"
                f"⚡ تدفق 5 دقائق (Net): +${net_5m:.2f} (شراء ${inf_5m:.0f} / بيع ${out_5m:.0f})\n"
                f"📅 صافي اليوم (Net Inflow): +${net_day:.2f} (دخول ${inf_day:.0f} / خروج ${out_day:.0f})\n"
                f"🧱 قوة الدفتر: {obr:.1f}x لصالح المشترين | ⏰ {ts()}"
            )
            send_alert(f"⚡ شراء جديد في BTS (+${new_buy_usd:.0f})", msg)

        # ب. إشعار خاص عند تراكم Net Inflow إيجابي في آخر 5 دقائق (+25$ فأكثر وبنسبة شراء >= 70%)
        elif net_5m >= 25.0 and bpct_5m >= 70.0 and (now - last_nf_alert >= 300):
            last_nf_alert = now
            ob = ex.fetch_order_book(SYM, limit=5)
            bv = sum(b[1] for b in ob['bids']) if ob['bids'] else 0
            av = sum(a[1] for a in ob['asks']) if ob['asks'] else 0
            obr = (bv / av) if av else 0

            msg = (
                f"📊 ارتفاع صافي التدفق (5m Net Inflow): +${net_5m:.2f} ({bpct_5m:.0f}% شراء)\n"
                f"💰 السعر: {p:.7f} ({chg:+.2f}% اليوم) | شراء 5m: ${inf_5m:.0f} / بيع: ${out_5m:.0f}\n"
                f"📅 صافي اليوم (Net Inflow): +${net_day:.2f} (دخول ${inf_day:.0f} / خروج ${out_day:.0f})\n"
                f"🧱 قوة الدفتر: {obr:.1f}x | ⏰ {ts()}"
            )
            send_alert(f"📈 تدفق Net Inflow إيجابي في BTS (+${net_5m:.0f})", msg)

        loop_cnt += 1
        if loop_cnt % 15 == 0 and p:
            print(f"[{ts()}] 👁️ BTS: {p:.7f} ({chg:+.2f}%) | 5m Net: ${net_5m:+.2f} | اليوم Net: ${net_day:+.2f}", flush=True)

    except Exception as e:
        print(f"[{ts()}] ⚠️ تنبيه: {e}", flush=True)

    time.sleep(2)
        
