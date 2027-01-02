"""双周复盘统计: python3 stats.py <仓库目录> [截止ts]  (只读记账文件)"""
import json, sys, collections as C
from datetime import datetime, timezone
R=sys.argv[1]; 
H=json.load(open(f'{R}/state_N_H.json')); J=json.load(open(f'{R}/state_JN.json')); G=json.load(open(f'{R}/state_N_G_v2.json'))
NOW=int(sys.argv[2]) if len(sys.argv)>2 else max(s['last_5m_ts'] for s in H['syms'].values())+300
CUT=NOW-14*86400
f=lambda t:datetime.fromtimestamp(t,timezone.utc).strftime('%m-%d %H:%M')
T={}
for s in (H,J): T.update(s['trades'])
for k,v in G['horses'].items(): T[k]=v['trades']
for c in 'ACDE':
    s=json.load(open(f'{R}/state_N_{c}.json'))
    T['N-'+c]=[dict(seq=t['seq'],sym='BTC',d=1 if t['direction']=='long' else -1,e=t['entry'],x=t['exit'],ts=t['entry_ts'],xts=t['exit_ts'],net_base=t['pnl_usd'],net_cons=t['pnl_usd'],why=t['exit_reason'],hold_h=(t['exit_ts']-t['entry_ts'])/3600,n=t['notional'],hit=None,sl0=0) for t in s['trades']]
ACC=lambda k:1000 if k in('N-A','N-C','N-D','N-E') else 8000 if k=='AMD' else 3500 if k.startswith('N-G') else 7000
def st(tr,acct):
    if not tr: return '0笔'
    tr=sorted(tr,key=lambda t:(t['xts'],t['seq'])); n=len(tr); p=[t['net_base'] for t in tr]; w=[x for x in p if x>0]; l=[x for x in p if x<=0]
    eq=pk=dd=0
    for x in p: eq+=x; pk=max(pk,eq); dd=max(dd,pk-eq)
    clusters=len({(t['ts']//3600,t['d']) for t in tr})
    return f"{n:3d}笔({clusters}批) 胜{len(w)/n*100:3.0f}% 净{sum(p):+8.0f} ({sum(p)/acct*100:+.1f}%) 保守{sum(t['net_cons'] for t in tr):+.0f} 回撤{dd:.0f}({dd/acct*100:.1f}%) 单均{sum(p)/n:+.1f} 均盈{(sum(w)/len(w) if w else 0):+.0f} 均亏{(sum(l)/len(l) if l else 0):+.0f} 出场{dict(C.Counter(t['why'] for t in tr))}"
print('现在',f(NOW),'近14天起点',f(CUT))
for lab,sel in (('上线以来',lambda t:True),('近14天',lambda t:t['xts']>=CUT)):
    print('\n##',lab)
    for k,tr in T.items():
        x=[t for t in tr if sel(t)]; print(f'{k:5s}',st(x,ACC(k)))
        for d in (1,-1):
            y=[t for t in x if t['d']==d]; print('      ','多' if d==1 else '空',len(y),sum(t['net_base']>0 for t in y),round(sum(t['net_base'] for t in y)))
        if lab=='近14天' or 1: print('       币',{s:(len(y),round(sum(y))) for s in sorted({t['sym'] for t in x}) for y in [[t['net_base'] for t in x if t['sym']==s]]})
main=[dict(t,h=k) for k,tr in T.items() if k[:3] not in('N-A','N-C','N-D','N-E') for t in tr]
rec=[t for t in main if t['xts']>=CUT]
print('\n主力马近14天合计',len(rec),round(sum(t['net_base'] for t in rec),2),'胜',sum(t['net_base']>0 for t in rec),' 上线以来',len(main),round(sum(t['net_base'] for t in main),2))
print('AMD档位 近14天',C.Counter(t['hit'] for t in T['AMD'] if t['xts']>=CUT),'全部',C.Counter(t['hit'] for t in T['AMD']))
rec.sort(key=lambda t:t['net_base'])
for nm,s in(('最亏',rec[:12]),('最赚',rec[::-1][:12])):
    print(nm)
    for t in s: print(' ',t['h'],t['seq'],t['sym'],t['d'],t['e'],'→',t['x'],f(t['ts']),f(t['xts']),t['why'],t['net_base'],t['hold_h'],'n',t['n'])
print('按日净利'); 
dd=C.defaultdict(C.Counter)
for t in rec: dd[f(t['xts'])[:5]][t['h']]+=t['net_base']
for a in sorted(dd): print(a,{k:round(v) for k,v in dd[a].items()},round(sum(dd[a].values())))
print('持仓')
for nm,s in(('H',H),('JN',J)):
    for y,v in s['syms'].items():
        for c,p in v['pos'].items(): print(c,p['seq'],y,p['d'],p['e'],'sl',p['sl'],f(p['ts']),'hit',p.get('hit'))
print('G持仓',[(y,c,{k:(v if not isinstance(v,(dict,list)) else len(v)) for k,v in s.items()}) for y,v in G['syms'].items() for c,s in v['slots'].items() if s.get('pos')])
