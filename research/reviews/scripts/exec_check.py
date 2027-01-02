"""执行质量: 事件延迟 / 编号断档 / 重复 / state 与 feed 对账。python3 exec_check.py <仓库目录>"""
import json,glob,sys,collections as C
from datetime import datetime,timezone
R=sys.argv[1]
def pt(s): return datetime.strptime(s,'%Y-%m-%d %H:%M UTC').replace(tzinfo=timezone.utc).timestamp()
H=json.load(open(f'{R}/state_N_H.json')); J=json.load(open(f'{R}/state_JN.json')); G=json.load(open(f'{R}/state_N_G_v2.json'))
NOW=max(s['last_5m_ts'] for s in H['syms'].values())+300; CUT=NOW-14*86400
T={k:{t['seq']:t for t in v} for s in(H,J) for k,v in s['trades'].items()}
T.update({k:{t['seq']:t for t in v['trades']} for k,v in G['horses'].items()})
OP={(c,p['seq']) for s in(H,J) for v in s['syms'].values() for c,p in v['pos'].items()}
OP|={(c,sl['pos']['seq']) for v in G['syms'].values() for c,sl in v['slots'].items() if sl.get('pos')}
lag=C.defaultdict(list); tot=C.Counter()
for fn in sorted(glob.glob(f'{R}/*_feed_*_*.json')+glob.glob(f'{R}/breakout_feed*.json')+glob.glob(f'{R}/jiangnan_feed.json')):
    b=fn.split('/')[-1]
    if 'neckline' in b: continue
    j=json.load(open(fn)); ev=j['events']; tot['文件']+=1
    ids=[e['event_id'] for e in ev]
    if ids!=list(range(ids[0],ids[0]+len(ids))) if ids else False: print(b,'编号断档')
    dup=[k for k,v in C.Counter(e['dedup'] for e in ev).items() if v>1]
    if dup: print(b,'重复',dup)
    up=(NOW-pt(j['updated_at']))/60
    if up>20: print(b,'updated_at 距最新行情',round(up),'分')
    o,cl={},{}
    for e in ev:
        k=(e['strategy'],e['signal_no'])
        if e['action'].startswith('open'): o[k]=e
        if e['action']=='close': cl[k]=e
        if e['action'].startswith('open') and e['ts']>=CUT and b.count('_')>=3: lag[b.split('_feed_')[1].rsplit('_',1)[0]].append((pt(e['time'])-e['ts'])/60)
    for k in cl:
        if k not in o and ids[0]==1: print(b,'有平无开',k)
        t=T.get(k[0],{}).get(k[1])
        if not t: print(b,'feed 有平仓 state 无',k, cl[k].get('reason'))
        elif abs(t['net_base']-cl[k].get('pnl_usd',0))>0.02: print(b,'盈亏不一致',k,t['net_base'],cl[k].get('pnl_usd'))
    for k in o:
        if k not in cl and k not in OP: print(b,'feed 仍开着但 state 没有',k)
    snap={(p.get('strategy',j.get('strategy')),p.get('signal_no')) for p in j['open_positions']}
    want={k for k in o if k not in cl}
    if snap!=want: print(b,'快照与事件不一致',snap^want)
    # 近14天 state 有、feed 没有
    strat=j.get('strategy'); sym=(j.get('symbol') or '').replace('USDT','')
    if strat and sym:
        miss=[s for s,t in T.get(strat,{}).items() if t['sym']==sym and t['ts']>=CUT and (strat,s) not in o]
        if miss: print(b,'state 有单 feed 缺',miss)
print(dict(tot))
for k,v in sorted(lag.items()): print(k,len(v),'延迟分 min/中位/max',min(v),sorted(v)[len(v)//2],max(v))
