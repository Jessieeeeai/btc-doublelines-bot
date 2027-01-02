"""对账 + 判定 + 前向分位。python3 judge.py <仓库> <pkl>"""
import sys, json, pickle
REPO, P = sys.argv[1:3]; R = pickle.load(open(P, "rb"))
S7 = ["BTC","ETH","SOL","BNB","XRP","DOGE","ADA"]; MID, FWD, END = 1738368000, 1794528000, 1796601600
def dd(t, k="net_base"):
    e = p = m = 0
    for x in sorted(t, key=lambda x: x["xts"]): e += x[k]; p = max(p, e); m = max(m, p - e)
    return m
N = lambda t, k="net_base": sum(x[k] for x in t)
st = json.load(open(f"{REPO}/state_N_H.json")); jn = json.load(open(f"{REPO}/state_JN.json"))
base = {**R["base"], **R["JN"]}; live = {**st["trades"], **jn["trades"]}
print("== 对账: 11-13 之后进场且 12-07 前平仓, 不含 HYPE")
for c in live:
    f = lambda T: {(t["sym"], t["d"], t["ts"]): t for t in T if t["ts"] >= FWD + 86400 and t["xts"] < END and t["sym"] != "HYPE"}
    a, b = f(base[c]), f(live[c]); k = a.keys() & b.keys()
    print(f"{c:5s} 重放{len(a)} 线上{len(b)} 共同{len(k)} 共同净利 {N([a[x] for x in k]):.0f}/{N([b[x] for x in k]):.0f} 只重放{len(a.keys()-k)} 只线上{len(b.keys()-k)}")
print("== 基准全历史 与 前向同笔数窗口分位 (7币)")
for c in live:
    t = sorted([x for x in base[c] if x["ts"] < FWD], key=lambda x: x["xts"]); l = [x for x in live[c] if x["sym"] != "HYPE"]; n = len(l); v = N(l)
    w = [N(t[i:i+n]) for i in range(len(t)-n)]; span = l and (max(x["xts"] for x in l)-min(x["ts"] for x in l))/86400
    w14 = []
    d0 = t[0]["xts"]
    lf = N([x for x in l if x["xts"] >= 1798860600-14*86400])
    for s in range(int(d0), FWD-14*86400, 86400): w14.append(N([x for x in t if s <= x["xts"] < s+14*86400]))
    wn = [x["net_base"] for x in t]
    print(f"{c:5s} 历史{len(t)}笔 净{N(t):+.0f} 胜{sum(x>0 for x in wn)/len(wn)*100:.0f}% 单均{N(t)/len(t):+.2f} 回撤{dd(t):.0f} 到期{sum(x['why']=='time' for x in t)/len(t)*100:.0f}% 止盈{sum(x['why']=='tp' for x in t)/len(t)*100:.0f}% | 前向{n}笔 {v:+.0f} 单均{v/n:+.1f} 分位{sum(x<=v for x in w)/len(w)*100:.1f}% | 近14天{lf:+.0f} 在14天窗口分位{sum(x<=lf for x in w14)/len(w14)*100:.0f}%")
print("== 波动门 (回测段)")
for c in ("N-H1","N-H2","N-H3","N-H4"):
    g = {}
    for r in ("base","1.3","1.0","1.6","~1.3"):
        t = [x for x in R[r][c] if x["ts"] < FWD]; a = [x for x in t if x["ts"] < MID]; b = [x for x in t if x["ts"] >= MID]
        g[r] = dict(n=len(t), net=N(t), a=N(a), b=N(b), cons=N(t,"net_cons"), dd=dd(t), avg=N(t)/len(t), coin={s: N([x for x in t if x["sym"]==s]) for s in S7}, w=sum(x["net_base"]>0 for x in t)/len(t))
        fw = [x for x in R[r][c] if x["ts"] >= FWD]; q = g[r]
        print(f"{c} {r:5s} {q['n']:4d}笔 胜{q['w']*100:.0f}% 净{q['net']:+.0f} ({q['net']/70:+.1f}%) 前{q['a']:+.0f} 后{q['b']:+.0f} 单均{q['avg']:+.2f} 回撤{q['dd']:.0f} 保守{q['cons']:+.0f} 不差的币{sum(q['coin'][s]>=g['base']['coin'][s] for s in S7)}/7 | 前向对照 {len(fw)}笔 {N(fw):+.0f}")
    o, m = g["base"], g["1.3"]
    ck = [m["a"]>0 and m["b"]>0 and m["a"]>=o["a"] and m["b"]>=o["b"], m["cons"]>=o["cons"] and m["dd"]<=o["dd"], sum(m["coin"][s]>=o["coin"][s] for s in S7)>=4, all(g[r]["net"]>o["net"] for r in ("1.0","1.3","1.6")), g["~1.3"]["avg"]<o["avg"]]
    print("   条件1-5:", ["过" if x else "不过" for x in ck], "→", "过关" if all(ck) else "不过关")
