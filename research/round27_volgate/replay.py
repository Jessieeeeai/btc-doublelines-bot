"""用线上 breakout_race.py / jiangnan_race.py 的状态机重放全历史。
python3 replay.py <仓库> <K线目录> <输出pkl>"""
import sys, pickle, numpy as np, pandas as pd, time
from multiprocessing import Pool
REPO, DD, OUT = sys.argv[1:4]; sys.path.insert(0, REPO)
import breakout_race as B, jiangnan_race as J
S7 = ["BTC","ETH","SOL","BNB","XRP","DOGE","ADA"]; H = 3600
def load(s):
    d = pd.read_csv(f"{DD}/{s}.csv.gz", usecols=["ts","open","high","low","close"])
    if d.ts.iloc[0] > 1e11: d["ts"] //= 1000
    d = d.drop_duplicates("ts").sort_values("ts"); g = d.groupby(d.ts // H * H)
    h = g.agg(open=("open","first"), high=("high","max"), low=("low","min"), close=("close","last"), n=("ts","size"))
    h = h[h.n == 12].drop(columns="n"); h.index.name = "ts"
    return d, h.reset_index()
def ratio(h):
    pc = h.close.shift(1); tr = pd.concat([h.high-h.low, (h.high-pc).abs(), (h.low-pc).abs()], axis=1).max(axis=1)
    a = tr.rolling(14).mean() / h.close
    r = a / a.rolling(720).median()
    return dict(zip(h.ts, r.shift(2)))      # eligible 传进来的 h 是跟进K; 往前两根 = 突破K之前那根
def rec(d): return d.to_dict("records")
def job(a):
    sym, rule = a
    HB = {s: rec(G[s][1]) for s in S7}
    M = G[sym][0]; hour = {}
    for b in rec(M): hour.setdefault(b["ts"] // H * H, []).append(b)
    X = J if rule == "JN" else B
    ft = X.Feats(HB); st = X.new_state(); ss = st["syms"][sym] = X.new_sym(); hb, idx = HB[sym], ft.idx[sym]; msgs = []
    if rule not in ("JN", "base"):
        rt = ratio(G[sym][1]); e0 = B.eligible; m = float(rule.strip("~"))
        def elig(code, sy, side, h, f):
            r = rt.get(h)
            if r is None or r != r or ((r > m) if rule[0] == "~" else (r <= m)): return False, "波动门"
            return e0(code, sy, side, h, f)
        B.eligible = elig; B.amd_scan = lambda *a: None
    for h in sorted(hour):
        for b in hour[h]:
            if ss["pos"] or ss["pend"] or ss.get("pend5"): X.process_5m(st, ss, sym, b, msgs)
        if h in idx:
            X.hour_close(st, ss, sym, hb, idx, h, ft, msgs) if X is J else X.hour_close(st, ss, sym, hb, idx, h, ft)
        msgs.clear()
    if rule not in ("JN", "base"): B.eligible = e0
    return sym, rule, st["trades"]
if __name__ == "__main__":
    t = time.time()
    with Pool(4) as p: G = dict(zip(S7, p.map(load, S7)))
    print("load", round(time.time()-t)); R = {}
    with Pool(4, maxtasksperchild=1) as p:
        for sym, rule, tr in p.imap_unordered(job, [(s, r) for r in ("base","JN","1.3","1.0","1.6","~1.3") for s in S7]):
            for c, v in tr.items(): R.setdefault(rule, {}).setdefault(c, []).extend(v)
    pickle.dump(R, open(OUT, "wb")); print("done", round(time.time()-t))
