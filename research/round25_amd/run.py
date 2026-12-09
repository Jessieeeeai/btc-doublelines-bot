import sys, json, pickle, os
sys.path.insert(0, "/home/claude/amdr")
from sim import *
SY = ["BTC","ETH","SOL","BNB","XRP","DOGE","ADA","HYPE"]
if os.path.exists("d.pkl"): D = pickle.load(open("d.pkl","rb"))
else:
    D = {s: load(f"data/{s}.csv.gz") for s in SY}; pickle.dump(D, open("d.pkl","wb"))
B4 = {s: bars4(D[s]) for s in SY}
def run(cap=None, mode="base", rc=None):
    return {s: trades(D[s], signals(B4[s], cap), mode, rc) for s in SY}
VAR = {"V0":{}, "V1":dict(cap=.06), "V2":dict(cap=.10), "V3":dict(rc=(3,6)), "V4":dict(mode="near"),
       "V5":dict(cap=.06, rc=(3,6)), "V6":dict(cap=.06, mode="near")}
NB = {"cap4":dict(cap=.04),"cap8":dict(cap=.08),"cap12":dict(cap=.12),"rc2-4":dict(rc=(2,4)),"rc4-8":dict(rc=(4,8)),
      "cap4+rc":dict(cap=.04,rc=(3,6)),"cap8+rc":dict(cap=.08,rc=(3,6)),"cap10+rc":dict(cap=.10,rc=(3,6)),"cap6+rc2-4":dict(cap=.06,rc=(2,4)),"cap6+rc4-8":dict(cap=.06,rc=(4,8)),
      "cap4+near":dict(cap=.04,mode="near"),"cap8+near":dict(cap=.08,mode="near"),"cap10+near":dict(cap=.10,mode="near")}
import statistics as S
RES = {}
def show(name, kw):
    R = run(**kw); RES[name] = R
    seven = [t for s in SY[:7] for t in R[s]]
    bt = [t for t in seven if t["ts"] < FWD]; a = [t for t in bt if t["ts"] < MID]; b = [t for t in bt if t["ts"] >= MID]
    fw = [t for t in seven if t["ts"] >= FWD]
    sa, sb, sbt, sf = stats(a), stats(b), stats(bt), stats(fw)
    pos = sum(stats([t for t in R[s] if t["ts"] < FWD])["net"] > 0 for s in SY[:7])
    hy = stats([t for t in R["HYPE"] if t["ts"] < FWD])
    print(f"{name:11s} 全{sbt['n']:4d}笔 净{sbt['net']:6d} 胜{sbt['win']}% 回撤{sbt['dd']:5d} TP2+{sbt['h2']:4.1f}% | 前{sa['n']:3d}/{sa['net']:6d} 后{sb['n']:3d}/{sb['net']:6d} | 正币{pos}/7 | r2中位{S.median(t['r2'] for t in bt):.1f}R | HYPE {hy['n']}/{hy['net']} | 前向 {sf['n']}笔 {sf['net']} TP2+{sf['h2']}%")
    return R
for k, v in VAR.items(): show(k, v)
print("--- 邻域")
for k, v in NB.items(): show(k, v)
print("--- 分币 (回测段净利)")
for k in VAR:
    print(k, {s: stats([t for t in RES[k][s] if t["ts"] < FWD])["net"] for s in SY})
pickle.dump(RES, open("res.pkl","wb"))
