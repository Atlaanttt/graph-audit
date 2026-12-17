"""Python 3.10+, standard library only. Offline reanalysis of the two recorded runs."""
import csv, json
from itertools import product
from collections import Counter, defaultdict
from pathlib import Path
from math import comb

root=Path(__file__).resolve().parent
data=root/'data'
out=root/'results'
out.mkdir(exist_ok=True)
if not __debug__:
    raise SystemExit("Run without -O.")

def save(name,rows):
    with (out/name).open('w',newline='',encoding='utf8') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

def load(name):
    with (data/name).open(encoding='utf8') as f:
        raw=json.load(f)
    res=defaultdict(dict)
    for r in raw['runs']:
        n=r['teams']
        keys=['ABCD'[t]+kind for t in range(n) for kind in ('M','G')]
        present=set()
        for edge in r['after']['relationships']:
            if edge['relation']=='member' and edge['user']=='user:employee':
                present.add(edge['object'].split(':')[1]+'M')
            elif edge['relation']=='team' and edge['object']=='document:report':
                present.add(edge['user'].split(':')[1]+'G')
            else:
                raise ValueError(edge)
        assert present<=set(keys)
        s=''.join('1' if k in present else '0' for k in keys)
        y=r['after']['check']['allowed']
        assert r['before']['check']['allowed'] is True and isinstance(y,bool)
        assert s==r['state'] and s not in res[n]
        res[n][s]=y
    return raw,res

raw,X=load('full_states.json')
other,Y=load('repeat_full_states.json')
assert X==Y and raw['model']==other['model'] and raw['sha256']==other['sha256']
assert raw['recorded_at_utc']!=other['recorded_at_utc']
assert {r['store_id'] for r in raw['runs']}.isdisjoint({r['store_id'] for r in other['runs']})
labels=('RETAINED','REVOKED','UNKNOWN')
def group_answers(states,mask):
    table=defaultdict(Counter)
    for s,y in states.items():
        v=''.join('?' if m=='1' else x for m,x in zip(mask,s))
        table[v][y]+=1
    return table

def theoretical(a,b,c):
    total=4**a*2**b
    retained=total-3**a*2**b
    revoked=3**a if c==0 else 0
    return retained,revoked,total-retained-revoked

masks=[]
summary=defaultdict(list)
for n in range(1,5):
    assert len(X[n])==4**n
    with (data/f'views_{n}.csv').open(encoding='utf-8-sig') as file:
        recorded={r['view']:r for r in csv.DictReader(file)}
    assert len(recorded)==9**n
    for mask in map(''.join,product('01',repeat=2*n)):
        k=mask.count('1')
        m=mask[::2].count('1')
        g=mask[1::2].count('1')
        team=Counter(int(i)+int(j) for i,j in zip(mask[::2],mask[1::2]))
        a,b,c=(team[i] for i in range(3))
        obs=group_answers(X[n],mask)
        assert obs==group_answers(Y[n],mask) and len(obs)==2**(2*n-k)
        tally=Counter()
        for v,answers in obs.items():
            assert sum(answers.values())==2**k
            outcome='UNKNOWN' if len(answers)>1 else 'RETAINED' if answers[True] else 'REVOKED'
            old=recorded.pop(v)
            assert old['oracle']==old['path_audit']==old['bounds']==outcome
            assert (answers[True],answers[False])==(int(old['allow']),int(old['deny']))
            tally[outcome]+=1
        counts=tuple(tally[x] for x in labels)
        assert counts==theoretical(a,b,c)
        masks.append(dict(n=n,hidden=k,M=m,G=g,intact=a,one_missing=b,both_missing=c,
                        mask='m'+mask,observations=len(obs),**dict(zip(labels,counts))))
        for stratum in ['all']+(['balanced'] if m==g else []):
            summary[n,k,stratum,a,b,c].append(counts)
    assert not recorded

rows=[]
for (n,k,stratum,a,b,c),records in sorted(summary.items()):
    assert len(set(records))==1
    expected=comb(n,c)*comb(n-c,b)*(2**b if stratum=='all' else comb(b,b//2))
    assert len(records)==expected
    yes,no,unknown=map(sum,zip(*records))
    total=yes+no+unknown
    rows.append(dict(n=n,hidden=k,stratum=stratum,intact=a,one_missing=b,both_missing=c,
                masks=len(records),observations=total,retained=yes,revoked=no,unknown=unknown,
                decided_pct=round(100*(yes+no)/total,6)))
    if n==4 and k in (2,4) and stratum=='balanced':
        print(rows[-1])
assert len(masks)==340 and sum(r['observations'] for r in masks)==7380
assert sum(r['UNKNOWN'] for r in masks)==3900
save('masks.csv',masks)
save('summary.csv',rows)

# Omit the last team entirely. Pair four-team outcomes with the measured
# three-team outcomes under the same visible prefix. The latter are the
# decisions of an auditor who incorrectly assumes a complete inventory.
stress=[]
for s,y in sorted(X[4].items()):
    audited=X[3][s[:6]]
    possibilities={X[4][s[:6]+suffix] for suffix in ('00','01','10','11')}
    assert (len(possibilities)==1)==audited
    stress.append(dict(state='s'+s,visible='v'+s[:6]+'??',actual=int(y),
                  assumed_three_teams=int(audited),honest='RETAINED' if audited else 'UNKNOWN',
                  unsupported_revocation=int(not audited and True in possibilities),
                  false_revocation=int(not audited and y)))
assert len(stress)==256 and sum(r['false_revocation'] for r in stress)==27
assert sum(r['unsupported_revocation'] for r in stress)==108
save('omitted_team.csv',stress)
print('PASS. 340 masks, 7380 views. Two recordings agree. 27 false revocations among 108 unsupported revocations.')
