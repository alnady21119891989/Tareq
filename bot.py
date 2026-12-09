import time, urllib.request
from datetime import datetime, timezone, timedelta
import ccxt

ex = ccxt.gate({'enableRateLimit': True, 'options': {'defaultType': 'spot'}})

# حظر الرافعة المالية، الميم كوين، الإقراض الربوي، الرهانات، والقمار
BAD_T = ('3L/', '3S/', '5L/', '5S/', 'UP/', 'DOWN/', 'BEAR/', 'BULL/', 'ETF')
BAD_K = (
    'LEV', 'MARGIN', 'BEAR', 'BULL', '3L', '3S', '5L', '5S', '3ULL',
    'MEME', 'DOGE', 'SHIB', 'PEPE', 'FLOKI', 'BONK', 'WIF', 'INU', 'ELON',
    'TRUMP', 'MAGA', 'CAT', 'DOG', 'FROG', 'MOG', 'BABY', 'PUP', 'APE',
    'MONKEY', 'DUCK', 'FOX', 'PIG', 'WOLF', 'NEIRO', 'POPCAT', 'BRETT',
    'TURBO', 'BOME', 'MEW', 'MYRO', 'LADYS', 'WOJAK', 'CHAD', 'HOPPY',
    'SHIRO', 'DUREV', 'CHEEMS', 'COQ', 'TOSHI', 'SPX', 'PNUT', 'ACT',
    'GOAT', 'MOODENG', 'CHILLGUY', 'FART', 'SLERF', 'BOOK', 'WEN', 'SAMO',
    'KISHU', 'AKITA', 'HOGE', 'PIT', 'LEASH', 'BONE', 'TREAT',
    'BET', 'CASINO', 'DICE', 'POKER', 'LOTTO', 'LOTTERY', 'ROLL', 'GAMBLE',
    'GAMBLING', 'WAGER', 'WIN', 'SPIN', 'SLOT', 'JACKPOT', 'ROULETTE',
    'BINGO', 'PREDICT', 'PREDICTION', 'BOOKIE', 'ODDS', 'SPORTBET', 'FUN',
    'RLB', 'BCG', 'WINR', 'BETS', 'SHFL', 'CHZ',
    'LEND', 'LENDING', 'BORROW', 'LOAN', 'AAVE', 'COMP', 'COMPOUND', 'MKR',
    'MAKER', 'VENUS', 'XVS', 'ALPACA', 'ALPA', 'CREAM', 'YIELD', 'INTEREST',
    'STAKE', 'STAKING', 'VAULT', 'MORPHO', 'EUL', 'EULER', 'RDNT', 'RADIANT',
    'KAVA', 'JST', 'SUN', 'SPELL', 'QI', 'BENQI', 'TRU', 'TRUEFI', 'MPL',
    'MAPLE', 'CFG', 'CENTRIFUGE', 'GFI', 'GOLDFINCH', 'PENDLE', 'ETHENA', 'ENA'
)
STABLES = {'USDC/USDT', 'FDUSD/USDT', 'DAI/USDT', 'USDD/USDT', 'USDE/USDT', 'USD1/USDT', 'PYUSD/USDT', 'EURC/USDT', 'PAXG/USDT', 'XAUT/USDT'}
MAJORS = {'BTC/USDT', 'ETH/USDT', 'BNB/USDT', 'SOL/USDT', 'XRP/USDT', 'ADA/USDT', 'TRX/USDT', 'TON/USDT', 'LTC/USDT', 'BCH/USDT'}

DELIST_WATCH = {
    'ZKL/USDT', 'ARCH/USDT', 'ADAPAD/USDT', 'CWS/USDT',
    'PLANET/USDT', 'NODE/USDT', 'RVV/USDT', 'BIFIF/USDT',
    'D2T/USDT', 'BTS/USDT', 'DHV/USDT', 'STIK/USDT', 'AOG/USDT',
    'FLY/USDT', 'SMB/USDT', 'SWAY/USDT', 'NFE/USDT', 'MART/USDT',
    'LOA/USDT', 'ES/USDT'
}

prev_data = {}
vol_hist = {}
alerted = {}

def ts():
    return datetime.now(timezone(timedelta(hours=3))).strftime('%H:%M:%S')

def is_clean_coin(s, m):
    if not s.endswith('/USDT') or not m.get('active', True) or s in STABLES or s in MAJORS:
        return False
    if any(t in s for t in BAD_T):
        return False
    base = s.split('/')[0].upper()
    if any(k == base or (len(k) >= 4 and k in base) for k in BAD_K):
        return False
    inf = m.get('info', {})
    meta_txt = f"{inf.get('name', '')} {inf.get('tags', '')} {inf.get('category', '')}".upper()
    if any(k in meta_txt for k in BAD_K):
        return False
    return True

def send_alert(title, msg, symbol=None):
    print(f"\n🚨 {title}\n{msg}\n", flush=True)
    try:
        url = "https://" + "ntfy" + "." + "sh" + "/tareq_pump_2119"
        headers = {'Title': title.encode('utf-8'), 'Priority': 'high'}
        if symbol:
            pair = symbol.replace('/', '_')
            trade_url = f"https://gate.io{pair}"
            headers['Click'] = trade_url
            headers['Actions'] = f"view, فتح التداول فورا {symbol}, {trade_url}".encode('utf-8')
        req = urllib.request.Request(url, data=msg.encode('utf-8'), headers=headers)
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
valid_symbols = {s for s, m in ex.markets.items() if is_clean_coin(s, m)}

send_alert("الرادار مع الفتح السريع يعمل!", f"يراقب {len(valid_symbols)} عملة منقاة؛ المس أي إشعار لفتح التداول فوراً.")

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
            is_active = (15000.0 < v24 <= 50000000.0)

            if not (is_delist or is_dead or is_active):
                continue

            if s in prev_data:
                old_p, old_v = prev_data[s]
                delta_v = max(0.0, v24 - old_v)
                p_jump = ((p - old_p) / old_p) * 100.0 if old_p > 0 else 0

                hist = vol_hist.setdefault(s, [])
                if len(hist) >= 6 and time.time() - alerted.get(s, 0) >= 1800:
                    avg_20s = sum(hist) / len(hist)
                    mult = (delta_v / avg_20s) if avg_20s > 0 else 10.0

                    if is_delist and delta_v >= 50.0 and mult >= 3.0 and p_jump >= 0.5:
                        cands.append((3, delta_v, mult, s, p, p_jump, chg24, v24, "عملة حذف ST"))
                    elif is_dead and delta_v >= 70.0 and mult >= 6.0 and p_jump >= 0.8:
                        cands.append((2, delta_v, mult, s, p, p_jump, chg24, v24, "عملة ميتة استيقظت"))
                    elif is_active and delta_v >= 1500.0 and mult >= 6.0 and 1.2 <= p_jump <= 10.0 and chg24 <= 30.0:
                        cands.append((1, delta_v, mult, s, p, p_jump, chg24, v24, "انفجار عملة قوية"))

                hist.append(delta_v)
                if len(hist) > 15:
                    hist.pop(0)

            prev_data[s] = (p, v24)

        for prio, delta_v, mult, s, p, p_jump, chg24, v24, tag in sorted(cands, reverse=True)[:5]:
            try:
                inf, outf, net_f, bpct = verify_real_inflow(s, 40)
                ob = ex.fetch_order_book(s, limit=5)
                bv = sum(b[1] for b in ob['bids']) if ob['bids'] else 0
                av = sum(a[1] for a in ob['asks']) if ob['asks'] else 0
                ob_ratio = (bv / av) if av > 0 else 0

                min_net = 50.0 if prio == 3 else (65.0 if prio == 2 else 1000.0)
                min_bpct = 72.0 if prio >= 2 else 70.0

                if net_f >= min_net and bpct >= min_bpct and ob_ratio >= 1.4:
                    alerted[s] = time.time()
                    msg = (
                        f"السعر: {p} (قفزة 20s: +{p_jump:.2f}% | اليوم: {chg24:+.1f}%)\n"
                        f"صافي التدفق المؤكد (Net Inflow): +${net_f:.2f} (شراء ${inf:.0f} / بيع ${outf:.0f})\n"
                        f"نسبة الشراء الحقيقي: {bpct:.0f}% | تضاعف السيولة: {mult:.1f}x\n"
                        f"سيولة 24h: ${v24:.0f} | قوة الدفتر: {ob_ratio:.1f}x\n"
                        f"التوقيت (عدن): {ts()}"
                    )
                    send_alert(f"[{tag}] سيولة مؤكدة: {s}", msg, symbol=s)
            except Exception:
                continue

        print(f"[{ts()}] ⚡ مسح شامل منقى ({len(valid_symbols)} عملة) | المرشحة: {len(cands)}", flush=True)
    except Exception as e:
        print(f"[{ts()}] ⚠️ تنبيه: {e}", flush=True)

    time.sleep(20)
