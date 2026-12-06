import os, time, urllib.request, json
from datetime import datetime, timezone, timedelta
from collections import deque
import ccxt

ex = ccxt.gate({'apiKey': os.environ.get('GATE_API_KEY', ''), 'secret': os.environ.get('GATE_SECRET_KEY', ''), 'enableRateLimit': True, 'options': {'defaultType': 'spot'}})
USDT_AMT, IGNORE, SF = 24.0, {'USDT', 'GT', 'SNFT1'}, 'state.json'
BAD_TAGS = ('3L/', '3S/', '5L/', '5S/', 'UP/', 'DOWN/', 'BEAR/', 'BULL/')
BAD_KW = ('USELESS','GT','OKB','KCS','HT','MX','BGB','CRO','LEO','FTT','BTC','ETH','SOL','XRP','BNB','ADA','AVAX','DOT','LINK','TRX','TON','LTC','BCH','XLM','SUI','APT','NEAR','ICP','ATOM','ETC','FIL','HBAR','VET','ARB','OP','TIA','INJ','SEI','STX','IMX','ALGO','FTM','RENDER','FET','TAO','DOGE','SHIB','PEPE','FLOKI','BONK','WIF','MEME','BABY','INU','ELON','CAT','FROG','MOG','WOLF','LOBO','RUNE','PUP','DOG','APE','MONKEY','PIG','FOX','DUCK','MYRO','FUN','WIN','BET','DICE','CASINO','ROLL','POKER','LOTTO','CHZ','SANTOS','LAZIO','PORTO','BAR','PSG','JUV','AAVE','COMP','MKR','CRV','LQTY','RDNT','ALPACA','XVS','SNX','DYDX','GMX','PERP','LEND','YFI','SUSHI','UNI','CAKE','BAL','KAVA','JST','SUN','SPELL','TRU','ENA','ETHFI','MORPHO','LOAN','BORROW','STOCK','EQUITY','XSTOCK','GSTOCK','ORCL','CRM','IBM','QCOM','AVGO','MU','ARM','SMCI','TSLA','AAPL','NVDA','MSFT','AMZN','GOOGL','GOOG','META','NFLX','AMD','INTC','COIN','MSTR','HOOD','GME','AMC','SPY','QQQ','DIA','IWM','ARKK','BABA','NIO','PLTR','UBER','DIS','BA','JPM','GS','V','MA','WMT','KO','MCD','NKE','PFE','JNJ','XOM','CVX','GOLD','SLV','OIL','SPX','NDX','NAS100','US30')
MEMES = set(BAD_KW)
GRN, CYN, RED, RST = '\033[1;32m', '\033[1;36m', '\033[1;31m', '\033[0m'

def now_tz(): return datetime.now(timezone(timedelta(hours=3)))
def ts(): return now_tz().strftime('%H:%M:%S')
def day_str(): return now_tz().strftime('%Y-%m-%d')
def hr_str(): return now_tz().strftime('%Y-%m-%d %H:00')
def load_st():
    try:
        if os.path.exists(SF): return json.load(open(SF))
    except Exception: pass
    return {'day': day_str(), 'hr': hr_str(), 'sim': {}, 'dw': 0, 'dt': 0, 'hw': 0, 'ht': 0, 'aw': 0, 'at': 0}
def save_st(st, push=False):
    try:
        json.dump(st, open(SF, 'w'))
        if push: os.system('git config user.name "bot" && git config user.email "bot@github.com" && git add state.json && git commit -m "upd" >/dev/null 2>&1 && git push >/dev/null 2>&1 &')
    except Exception: pass

try:
    req = urllib.request.Request('https://coingecko.com', headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=10) as r:
        for c in json.loads(r.read().decode()): MEMES.add(c['symbol'].upper())
except Exception: pass

def clean(sym):
    b = sym.split('/')[0].upper()
    if any(t in sym for t in BAD_TAGS) or b in MEMES or any(k in b for k in BAD_KW) or (len(b) >= 4 and b[-1] in ('X', 'G') and b[:-1] in BAD_KW): return False
    try:
        m = ex.market(sym); inf = m.get('info', {})
        txt = f"{inf.get('name','')} {inf.get('tags','')} {inf.get('category','')}".upper()
        if any(k in txt for k in BAD_KW) or any(ms in txt.split() for ms in MEMES): return False
        dt = inf.get('delisting_time') or inf.get('delist_time')
        return m.get('active', True) and not (dt and ((float(dt)/(1000.0 if float(dt)>1e12 else 1.0)) - time.time())/3600.0 <= 120)
    except Exception: return True

def trend_ok(sym, p):
    try:
        ob = ex.fetch_order_book(sym, limit=5)
        if not ob['bids'] or not ob['asks'] or ((ob['asks'][0][0] - ob['bids'][0][0]) / ob['bids'][0][0]) * 100 > 1.0 or sum(x * y for x, y in ob['bids']) < 150: return False
        tr = ex.fetch_trades(sym, limit=35); ms = time.time() * 1000
        buys = sum(t['cost'] for t in tr if t['side'] == 'buy' and (ms - t['timestamp']) <= 300000)
        sells = sum(t['cost'] for t in tr if t['side'] == 'sell' and (ms - t['timestamp']) <= 300000)
        if buys < 60 or buys < sells * 1.15: return False
        c = ex.fetch_ohlcv(sym, '15m', limit=20)
        if len(c) < 15: return False
        closes = [x[4] for x in c]; co, ch, cl, cc = c[-1][1], c[-1][2], c[-1][3], c[-1][4]
        return p >= (sum(closes) / len(closes)) * 0.998 and cc >= co and (ch - cc) <= (cc - co) * 0.8
    except Exception: return False

def buy_lim(sym, p, usdt):
    lim = float(ex.price_to_precision(sym, p * 1.004))
    o = ex.create_limit_buy_order(sym, float(ex.amount_to_precision(sym, usdt / lim)), lim)
    time.sleep(2); st = ex.fetch_order(o['id'], sym); f = st.get('filled', 0)
    if f > 0:
        if st['status'] == 'open': ex.cancel_order(o['id'], sym)
        avg = st.get('average') or lim
        return avg, ex.fetch_balance().get(sym.split('/')[0], {}).get('free', f * 0.997), f * avg
    ex.cancel_order(o['id'], sym); return None, 0, 0

st = load_st()
pos, hist, alt, rt, trk_t, hb_t = {}, {}, {}, time.time(), 0, time.time()
print(f"{CYN}[{ts()}] 24/7 SCALPER | المسترجع: {len(st['sim'])} مراقبة | اليوم: {st['dw']}/{st['dt']} | الكلي: {st['aw']}/{st['at']}{RST}", flush=True)
ex.load_markets()
try:
    for c, amt in ex.fetch_balance().get('free', {}).items():
        if c not in IGNORE and amt > 0 and f"{c}/USDT" in ex.markets:
            sym = f"{c}/USDT"; cp = ex.fetch_ticker(sym)['last']
            if amt * cp >= 3.0:
                bt = [t for t in ex.fetch_my_trades(sym, limit=30) if t['side']=='buy']; cost, qty = 0.0, 0.0
                for t in reversed(bt):
                    cost += t['cost']; qty += t['amount']
                    if qty >= amt * 0.98: break
                avg_c = (cost / qty) if qty > 0 else cp
                pos[sym] = {'entry': avg_c, 'amt': amt, 'pk_pnl': 0.0}
                print(f"{CYN}[{ts()}] Resumed {sym} | Avg:{avg_c:.7f} | TgtP:{avg_c*1.028:.7f}{RST}", flush=True)
except Exception: pass

def step():
    global rt, trk_t, hb_t
    if hr_str() != st.get('hr'):
        hr_r = int((st['hw'] / st['ht']) * 100) if st['ht'] > 0 else 0
        print(f"{CYN}⏰ [تقرير الساعة {st.get('hr')}] الناجحة: {st['hw']}/{st['ht']} ({hr_r}%) | مراقبة: {len(st['sim'])}{RST}", flush=True)
        st['hr'] = hr_str(); st['hw'] = 0; st['ht'] = 0; save_st(st, True)
    if day_str() != st.get('day'):
        d_r = int((st['dw'] / st['dt']) * 100) if st['dt'] > 0 else 0
        print(f"{CYN}📅 [تقرير اليوم {st.get('day')}] الناجحة: {st['dw']}/{st['dt']} ({d_r}%) | الكلي: {st['aw']}/{st['at']}{RST}", flush=True)
        st['day'] = day_str(); st['dw'] = 0; st['dt'] = 0; save_st(st, True)
    if time.time() - rt > 900: ex.load_markets(True); rt = time.time()
    if time.time() - hb_t >= 300: hb_t = time.time(); print(f"[{ts()}] 💓 البوت نشط | اليوم: {st['dw']}/{st['dt']} | مراقبة: {len(st['sim'])}", flush=True)
    for s in list(pos.keys()):
        x = pos[s]; cp = ex.fetch_ticker(s)['last']; pnl = ((cp - x['entry'])/x['entry'])*100
        if pnl > x.get('pk_pnl', 0.0): x['pk_pnl'] = pnl
        print(f"[{ts()}] [{s}] P:{cp} | Avg:{x['entry']:.7f} | TgtP:{x['entry']*1.028:.7f} | PnL:{pnl:+.2f}% | Peak:{x['pk_pnl']:+.2f}% {'🎯' if x['pk_pnl']>=2.8 else ''}", flush=True)
        if x['pk_pnl'] >= 2.8 and (pnl <= x['pk_pnl'] - 0.6 or pnl >= 100.0):
            sq = ex.fetch_balance().get(s.split('/')[0], {}).get('free', 0)
            if sq > 0: ex.create_market_sell_order(s, float(ex.amount_to_precision(s, sq))); st['hw']+=1; st['dw']+=1; st['aw']+=1; save_st(st, True); print(f"{CYN}[{ts()}] ✅🏆 [نجاح #{st['dw']} اليوم | #{st['hw']} الساعة] {s} {pnl:+.2f}%!{RST}", flush=True)
            alt[s] = time.time(); del pos[s]
    tickers = ex.fetch_tickers()
    show_trk = (time.time() - trk_t >= 30)
    if show_trk: trk_t = time.time()
    for s in list(st['sim'].keys()):
        if s in tickers and tickers[s].get('last'):
            cp = tickers[s]['last']; ep = st['sim'][s]['p']; spnl = ((cp - ep) / ep) * 100
            spk = max(st['sim'][s].get('pk', 0.0), spnl); st['sim'][s]['pk'] = spk
            if show_trk: print(f"[{ts()}] [TRACK] {s} | Entry:{ep:.7f} | Now:{cp} | TgtP:{ep*1.028:.7f} | PnL:{spnl:+.2f}% | Peak:{spk:+.2f}%", flush=True)
            if spnl >= 2.8: st['hw']+=1; st['dw']+=1; st['aw']+=1; del st['sim'][s]; save_st(st, True); print(f"{CYN}[{ts()}] 🎯✅ [نجاح #{st['dw']} اليوم | #{st['hw']} الساعة] {s} وصلت الهدف ({spnl:+.2f}%){RST}", flush=True)
            elif time.time() - st['sim'][s]['t'] > 21600: del st['sim'][s]; save_st(st, False)
    for s, d in tickers.items():
        if not s.endswith('/USDT') or s in pos or s in st['sim'] or not clean(s): continue
        p, chg, vol, low24, high24 = d.get('last'), d.get('percentage'), d.get('quoteVolume'), d.get('low'), d.get('high')
        if not p or vol is None or not (40000 <= vol <= 15000000) or not low24 or not high24 or high24 <= low24 or chg is None or time.time() - alt.get(s, 0) <= 600: continue
        if not (-2.0 <= chg <= 15.0) or (p - low24) / (high24 - low24) > 0.65: continue
        hl = hist.setdefault(s, deque(maxlen=12)); hl.append((p, vol)); op, ov = hl[0]; p2 = ((p - op) / op) * 100
        if 0.9 <= p2 <= 4.0 and (vol - ov) >= 100 and trend_ok(s, p):
            alt[s] = time.time(); st['ht']+=1; st['dt']+=1; st['at']+=1
            if ex.fetch_balance().get('USDT',{}).get('free',0) >= USDT_AMT:
                ap, fl, _ = buy_lim(s, p, USDT_AMT)
                if fl > 0: pos[s] = {'entry': ap, 'amt': fl, 'pk_pnl': 0.0}; print(f"{GRN}[{ts()}] [SAFE BUY #{st['dt']}] {s} @ {ap:.7f} | TgtP:{ap*1.028:.7f}{RST}", flush=True)
            else: st['sim'][s] = {'p': p, 't': time.time(), 'pk': 0.0}; print(f"{GRN}[{ts()}] [SAFE SIGNAL #{st['dt']}] {s} @ {p} | TgtP:{p*1.028:.7f} - Tracking{RST}", flush=True)
            save_st(st, True); break

while True:
    try: step()
    except Exception as e: print(f"{RED}[{ts()}] Err: {e}{RST}", flush=True)
    time.sleep(5)
    
