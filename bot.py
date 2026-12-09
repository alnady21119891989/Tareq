import os, time, urllib.request, urllib.parse, urllib.error
from datetime import datetime, timezone, timedelta
import ccxt

# 1. ضع التوكن الذي نسخته من BotFather هنا مكان الكلمة العربية (أو اتركه إذا أضفته في Secrets):
MY_TOKEN = '9175339120:AAGd1Unl9Lqsh2OPrwt5W2rpKkLgyS9CZMI'
TG_TOKEN = os.environ.get('TG_TOKEN') or MY_TOKEN
TG_CHAT_ID = '8103906041'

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

def send_tg(msg):
    print(f"\n🚨 {msg}\n", flush=True)
    if not TG_TOKEN or 'ضع_' in TG_TOKEN:
        print(f"[{ts()}] ❌ تنبيه: لم تضع التوكن الصحيح في MY_TOKEN!", flush=True)
        return
    try:
        url = f"https://telegram.org{TG_TOKEN.strip()}/sendMessage"
        data = urllib.parse.urlencode({'chat_id': TG_CHAT_ID, 'text': msg, 'parse_mode': 'HTML'}).encode()
        urllib.request.urlopen(url, data=data, timeout=10)
        print(f"[{ts()}] ✅ تم إرسال رسالة تيليجرام بنجاح!", flush=True)
    except urllib.error.HTTPError as e:
        print(f"[{ts()}] ❌ خطأ من تيليجرام ({e.code}): {e.read().decode()}", flush=True)
    except Exception as e:
        print(f"[{ts()}] ❌ خطأ اتصال: {e}", flush=True)

ex.load_markets()
active_list = [s for s in WATCHLIST if s in ex.markets]
send_tg(f"📡 <b>رادار البامب المبكر بدأ العمل!</b>\nيراقب الآن {len(active_list)} عملة من قائمة الحذف.")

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
                        f"🚨 <b>إشارة بداية بامب مبكر: {s}</b>\n"
                        f"💰 السعر الحالي: <code>{p}</code> ({chg:+.2f}% اليوم)\n"
                        f"📊 انفجار السيولة (5m): <b>{vol_mult:.1f}x</b> فوق المتوسط\n"
                        f"🟢 نسبة الشراء الحقيقي: <b>{buy_pct:.0f}%</b> (${buy_u:.0f})\n"
                        f"🧱 قوة دفتر الأوامر: <b>{ob_ratio:.1f}x</b> لصالح المشترين\n"
                        f"⏰ التوقيت (عدن): {ts()}"
                    )
                    send_tg(msg)

        print(f"[{ts()}] 📡 مسح {len(active_list)} عملة من قائمة الحذف...", flush=True)
    except Exception as e:
        print(f"[{ts()}] ⚠️ تنبيه: {e}", flush=True)
    time.sleep(15)
    
