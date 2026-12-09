import os, time, urllib.request, urllib.parse
from datetime import datetime, timezone, timedelta
import ccxt

# إعدادات تيليجرام (ضع التوكن ورقم الشات في Secrets على GitHub)
TG_TOKEN = os.environ.get('TG_TOKEN', '')
TG_CHAT_ID = os.environ.get('TG_CHAT_ID', '')

ex = ccxt.gate({'enableRateLimit': True, 'options': {'defaultType': 'spot'}})

# قائمة عملات الحذف المختارة من صورتيك (مستبعد منها SUSD و PBTC35A البطيئة)
WATCHLIST = [
    'ZKL/USDT', 'FOXY/USDT', 'ARCH/USDT', 'ADAPAD/USDT', 'CWS/USDT',
    'PLANET/USDT', 'NODE/USDT', 'RVV/USDT', 'BIFIF/USDT', 'ALPA/USDT',
    'D2T/USDT', 'BTS/USDT', 'DHV/USDT', 'HOPPY/USDT', 'SHIRO/USDT',
    'STIK/USDT', 'DUREV/USDT', 'AOG/USDT', 'FLY/USDT', 'SMB/USDT',
    'SWAY/USDT', 'NFE/USDT', 'MART/USDT', 'LOA/USDT', 'ES/USDT'
]

G, C, Y, R, W, X = '\033[1;32m', '\033[1;36m', '\033[1;33m', '\033[1;31m', '\033[1;97m', '\033[0m'
alerted = {} # لمنع تكرار التنبيه لنفس العملة خلال 30 دقيقة

def ts():
    return datetime.now(timezone(timedelta(hours=3))).strftime('%H:%M:%S')

def send_tg(msg):
    print(f"\n{G}🚨 {msg}{X}\n", flush=True)
    if TG_TOKEN and TG_CHAT_ID:
        try:
            url = f"https://telegram.org{TG_TOKEN}/sendMessage"
            data = urllib.parse.urlencode({'chat_id': TG_CHAT_ID, 'text': msg, 'parse_mode': 'HTML'}).encode()
            urllib.request.urlopen(url, data=data, timeout=10)
        except Exception as e:
            print(f"{R}[{ts()}] خطأ تيليجرام: {e}{X}", flush=True)

ex.load_markets()
active_list = [s for s in WATCHLIST if s in ex.markets]
send_tg(f"📡 <b>رادار البامب المبكر بدأ العمل!</b>\nيراقب الآن {len(active_list)} عملة من قائمة الحذف لحظة بلحظة.")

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

            # رصد تضاعف السيولة 4 مرات على الأقل في آخر 5 دقائق بشمعة خضراء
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

        print(f"[{ts()}] 📡 مسح {len(active_list)} عملة من قائمة الحذف — لا يوجد انفجار سيولة مفاجئ حالياً...", flush=True)
    except Exception as e:
        print(f"{R}[{ts()}] ⚠️ تنبيه: {e}{X}", flush=True)
    time.sleep(15)
