import time, urllib.request
from datetime import datetime, timezone, timedelta
import ccxt

# اسم قناتك في تطبيق ntfy (اكتب نفس الاسم في التطبيق على هاتفك)
NTFY_TOPIC = "tareq_pump_2119"

ex = ccxt.gate({'enableRateLimit': True, 'options': {'defaultType': 'spot'}})

WATCHLIST = [
    'ZKL/USDT', 'FOXY/USDT', 'ARCH/USDT', 'ADAPAD/USDT', 'CWS/USDT',
    'PLANET/USDT', 'NODE/USDT', 'RVV/USDT', 'BIFIF/USDT', 'ALPA/USDT',
    'D2T/USDT', 'BTS/USDT', 'DHV/USDT', 'HOPPY/USDT', 'SHIRO/USDT',
    'STIK/USDT', 'DUREV/USDT', 'AOG/USDT', 'FLY/USDT', 'SMB/USDT',
    'SWAY/USDT', 'NFE/USDT', 'MART/USDT', 'LOA/USDT', 'ES/USDT'
]

alerted = {}

def ts():
    return datetime.now(timezone(timedelta(hours=3))).strftime('%H:%M:%S')

def send_alert(title, msg):
    print(f"\n🚨 {title}\n{msg}\n", flush=True)
    try:
        req = urllib.request.Request(
            f"https://ntfy.sh{NTFY_TOPIC}",
            data=msg.encode('utf-8'),
            headers={'Title': title.encode('utf-8'), 'Priority': 'high', 'Tags': 'rotating_light,chart_with_upwards_trend'}
        )
        urllib.request.urlopen(req, timeout=10)
        print(f"[{ts()}] ✅ تم إرسال الإشعار إلى هاتفك بنجاح!", flush=True)
    except Exception as e:
        print(f"[{ts()}] ❌ خطأ إرسال: {e}", flush=True)

ex.load_markets()
active_list = [s for s in WATCHLIST if s in ex.markets]
send_alert("رادار البامب بدأ العمل!", f"يراقب الآن {len(active_list)} عملة من قائمة الحذف لحظة بلحظة.")

while True:
    try:
        tk = ex.fetch_tickers()
        for s in active_list:
            if time.time() - alerted.get(s, 0) < 1800: continue
            d = tk.get(s, {})
            p = d.get('last')
            chg = d.get('percentage') or 0
            if not p: continue

            c5 = ex.fetch_ohlcv(s, '5m', limit=15)
            if len(c5) < 12: continue
            av5 = sum(x[5] for x in c5[-12:-1]) / 11.0
            cv5 = c5[-1][5]
            vol_mult = (cv5 / av5) if av5 > 0 else 0

            if vol_mult >= 4.0 and c5[-1][4] > c5[-1][1]:
                tr = ex.fetch_trades(s, limit=25)
                buy_u = sum((t['cost'] or t['price']*t['amount']) for t in tr if t.get('side') == 'buy')
                tot_u = sum((t['cost'] or t['price']*t['amount']) for t in tr)
                buy_pct = (buy_u / tot_u * 100.0) if tot_u > 0 else 0

                ob = ex.fetch_order_book(s, limit=5)
                bv = sum(b[1] for b in ob['bids']) if ob['bids'] else 0
                av = sum(a[1] for a in ob['asks']) if ob['asks'] else 0
                ob_ratio = (bv / av) if av > 0 else 0

                if tot_u >= 150 and buy_pct >= 72 and ob_ratio >= 1.8:
                    alerted[s] = time.time()
                    msg = (
                        f"السعر: {p} ({chg:+.2f}% اليوم)\n"
                        f"انفجار السيولة (5m): {vol_mult:.1f}x فوق المتوسط\n"
                        f"نسبة الشراء الحقيقي: {buy_pct:.0f}% (${buy_u:.0f})\n"
                        f"قوة دفتر الأوامر: {ob_ratio:.1f}x لصالح المشترين\n"
                        f"التوقيت (عدن): {ts()}"
                    )
                    send_alert(f"بداية بامب مبكر: {s}", msg)

        print(f"[{ts()}] 📡 مسح {len(active_list)} عملة من قائمة الحذف...", flush=True)
    except Exception as e:
        print(f"[{ts()}] ⚠️ تنبيه: {e}", flush=True)
    time.sleep(15)
