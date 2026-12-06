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
def load_st():
    try:
        if os.path.exists(SF): return json.load(open(SF))
    except Exception: pass
    return {'day': day_str(), 'sim': {}, 'wins': 0, 'tot': 0}
def save_st(d, sim, wins, tot):
    try: json.dump({'day': d, 'sim': sim, 'wins': wins, 'tot': tot}, open(SF, 'w'))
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

def trend_and_flow_ok(sym, p):
    try:
        ob = ex.fetch_order_book(sym, limit=5)
        if not ob['bids'] or not ob['asks']: return False
        bid, ask = ob['bids'][0][0], ob['asks'][0][0]
        if ((ask - bid) / bid) * 100 > 0.7 or sum(x * y for x, y in ob['bids']) < 300: return False
        tr = ex.fetch_trades(sym, limit=35); ms = time.time() * 1000
        buys = sum(t['cost'] for t in tr if t['side'] == 'buy' and (ms - t['timestamp']) <= 180000)
        sells = sum(t['cost'] for t in tr if t['side'] == 'sell' and (ms - t['timestamp']) <= 180000)
        if buys < 200 or buys < sells * 1.4: return False
        c = ex.fetch_ohlcv(sym, '15m', limit=20)
        if len(c) < 15: return False
        closes = [x[4] for x in c]; ma20 = sum(closes) / len(closes)
        co, ch, cl, cc = c[-1][1], c[-1][2], c[-1][3], c[-1][4]
        return p > ma20 and cc > co and (ch - cc) <= (cc - co) * 0.6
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

sd = load_st(); cur_day = sd.get('day', day_str())
pos, sim, hist, alt, wins, tot, rt, st_t, trk_t = {}, sd.get('sim', {}), {}, {}, sd.get('wins', 0), sd.get('tot', 0), time.time(), 0, 0
print(f"{CYN}[{ts()}] TREND-SHIELD SCALPER (Live % Movement + +2.8% Tgt) Starting...{RST}", flush=True)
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
    global cur_day, rt, st_t, trk_t, wins, tot
    if day_str() != cur_day: cur_day = day_str(); wins = 0; tot = 0; save_st(cur_day, sim, wins, tot)
    if time.time() - rt > 900: ex.load_markets(True); rt = time.time()
    if time.time() - st_t > 900:
        st_t = time.time(); rate = int((wins / tot) * 100) if tot > 0 else 0
        print(f"{CYN}[{ts()}] 📊 [ملخص اليوم {cur_day}] الصفقات الناجحة: {wins} | قيد المراقبة: {len(sim)} | الإجمالي: {tot} ({rate}%){RST}", flush=True)
    for s in list(pos.keys()):
        x = pos[s]; cp = ex.fetch_ticker(s)['last']; pnl = ((cp - x['entry'])/x['entry'])*100
        if pnl > x.get('pk_pnl', 0.0): x['pk_pnl'] = pnl
        print(f"[{ts()}] [{s}] P:{cp} | Avg:{x['entry']:.7f} | TgtP:{x['entry']*1.028:.7f} | PnL:{pnl:+.2f}% | Peak:{x['pk_pnl']:+.2f}% {'🎯' if x['pk_pnl']>=2.8 else ''}", flush=True)
        if x['pk_pnl'] >= 2.8 and (pnl <= x['pk_pnl'] - 0.6 or pnl >= 100.0):
            sq = ex.fetch_balance().get(s.split('/')[0], {}).get('free', 0)
            if sq > 0:
                ex.create_market_sell_order(s, float(ex.amount_to_precision(s, sq)))
                wins += 1; save_st(cur_day, sim, wins, tot)
                print(f"{CYN}[{ts()}] ✅🏆 [نجاح اليوم #{wins}] {s} {pnl:+.2f}%!{RST}", flush=True)
            alt[s] = time.time(); del pos[s]
    tickers = ex.fetch_tickers()
    show_trk = (time.time() - trk_t >= 30)
    if show_trk: trk_t = time.time()
    for s in list(sim.keys()):
        if s in tickers and tickers[s].get('last'):
            cp = tickers[s]['last']; ep = sim[s]['p']; spnl = ((cp - ep) / ep) * 100
            spk = max(sim[s].get('pk', 0.0), spnl); sim[s]['pk'] = spk
            if show_trk:
                print(f"[{ts()}] [TRACK] {s} | Entry:{ep:.7f} | Now:{cp} | TgtP:{ep*1.028:.7f} | PnL:{spnl:+.2f}% | Peak:{spk:+.2f}%", flush=True)
            if spnl >= 2.8: wins += 1; del sim[s]; save_st(cur_day, sim, wins, tot); print(f"{CYN}[{ts()}] 🎯✅ [نجاح اليوم #{wins} من {tot}] {s} وصلت الهدف ({spnl:+.2f}%){RST}", flush=True)
            elif time.time() - sim[s]['t'] > 21600: del sim[s]; save_st(cur_day, sim, wins, tot)
    for s, d in tickers.items():
        if not s.endswith('/USDT') or s in pos or s in sim or not clean(s): continue
        p, chg, vol, low24, high24 = d.get('last'), d.get('percentage'), d.get('quoteVolume'), d.get('low'), d.get('high')
        if not p or vol is None or not (100000 <= vol <= 15000000) or not low24 or not high24 or high24 <= low24 or chg is None or time.time() - alt.get(s, 0) <= 900: continue
        if not (0.5 <= chg <= 12.0) or (p - low24) / (high24 - low24) > 0.65: continue
        hl = hist.setdefault(s, deque(maxlen=12)); hl.append((p, vol))
        op, ov = hl[0]; p2 = ((p - op) / op) * 100
        if 1.2 <= p2 <= 3.8 and (vol - ov) >= 250 and trend_and_flow_ok(s, p):
            alt[s] = time.time(); tot += 1
            if ex.fetch_balance().get('USDT',{}).get('free',0) >= USDT_AMT:
                ap, fl, _ = buy_lim(s, p, USDT_AMT)
                if fl > 0: pos[s] = {'entry': ap, 'amt': fl, 'pk_pnl': 0.0}; print(f"{GRN}[{ts()}] [SAFE BUY #{tot}] {s} @ {ap:.7f} | TgtP:{ap*1.028:.7f} (+2.80%){RST}", flush=True)
            else: sim[s] = {'p': p, 't': time.time(), 'pk': 0.0}; print(f"{GRN}[{ts()}] [SAFE SIGNAL #{tot}] {s} @ {p} | TgtP:{p*1.028:.7f} (+2.80%) - Tracking{RST}", flush=True)
            save_st(cur_day, sim, wins, tot); break

while True:
    try: step()
    except Exception as e: print(f"{RED}[{ts()}] Err: {e}{RST}", flush=True)
    time.sleep(5)
