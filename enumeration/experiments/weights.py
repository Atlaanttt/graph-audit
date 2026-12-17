"""Sensitivity analysis added after the primary analysis. All sums are exact."""
from pathlib import Path
from collections import defaultdict
from fractions import Fraction as F
import csv,json
if not __debug__:raise SystemExit('Run without -O.')
here=Path(__file__).resolve().parent
small=(here/'recordings/small.jsonl').read_text().splitlines()
db={r['state']:r['after']['allowed'] for r in map(json.loads,small) if len(r['state'])==8}
assert len(db)==256
out=[]
for p in (F(1,5),F(1,2),F(4,5)):
    weights={s:p**s.count('1')*(1-p)**s.count('0') for s in db}
    total_d=sum(w for s,w in weights.items() if not db[s])
    assert sum(weights.values())==1 and total_d==(1-p*p)**4
    for i in range(0,8,2):
        for j in range(1,8,2):
            same=j==i+1
            groups=defaultdict(list)
            for s in db:groups[''.join('?' if k in (i,j) else t for k,t in enumerate(s))].append(s)
            retained=denied=F(0)
            for v,ss in groups.items():
                decisions={db[s] for s in ss}
                if decisions=={True}:retained+=sum(weights[s] for s in ss)
                if decisions=={False}:denied+=sum(weights[s] for s in ss)
            assert 1-retained-denied==((1-p*p)**3 if same else (1-p*p)**2*(1-(1-p)**2))
            assert denied/total_d==(0 if same else 1/(1+p)**2)
            out.append(dict(p=float(p),membership_team=i//2+1,grant_team=j//2+1,same=same,
                coverage=str(retained+denied),conditional=str(denied/total_d),
                coverage_pct=round(float(100*(retained+denied)),4),denial_cert_pct=round(float(100*denied/total_d),4)))
with (here/'results/weights.csv').open('w',newline='') as stream:
    wr=csv.DictWriter(stream,fieldnames=list(out[0]));wr.writeheader();wr.writerows(out)
print('Verified',len(out),'source patterns and weights.',[row for row in out if row['membership_team']==1 and row['grant_team']<=2])
