"""Offline audit. Run python -B analyze.py. A new capture can be supplied with --input."""
from pathlib import Path
from collections import Counter,defaultdict
import json,csv,argparse,sys
from itertools import product
from fractions import Fraction
from capture import designs
here=Path(__file__).resolve().parent
root=here.parent
if not __debug__:raise SystemExit('Run without -O.')
parser=argparse.ArgumentParser()
parser.add_argument('--input',type=Path,default=here/'recordings')
parser.add_argument('--output',type=Path,default=here/'results')
args=parser.parse_args()
args.output.mkdir(exist_ok=True,parents=True)
def read(name):
    return [json.loads(t) for t in (args.input/(name+'.jsonl')).read_text().splitlines()]
def save(name,rows):
    with (args.output/(name+'.csv')).open('w',encoding='utf8',newline='') as stream:
        w=csv.DictWriter(stream,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def cas(s,row):
    g=[['employee','group'+str(i)] for i in range(len(s)//2) if s[2*i]=='1']
    p=[['group'+str(i),'report','read'] for i in range(len(s)//2) if s[2*i+1]=='1']
    for t in ['before','after']:
        raw=row[t]
        assert sorted(raw['membership'])==sorted(g)
        assert sorted(raw['policy'])==sorted(p+([['employee','report','read']] if t=='before' else []))
        assert isinstance(raw['allowed'],bool)
    assert row['before']['allowed']
    return row['after']['allowed']
def checkfg(s,row):
    expected=set()
    for i,pair in enumerate(zip(s[::2],s[1::2])):
        name='team:T'+str(i)
        if pair[0]=='1':expected.add(('user:employee','member',name))
        if pair[1]=='1':expected.add((name,'team','document:report'))
    for t in ['after','before']:
        if t=='before':expected.add(('user:employee','temporary_reader','document:report'))
        keys=[(p['user'],p['relation'],p['object']) for p in row[t]['tuples']]
        assert len(keys)==len(expected) and set(keys)==expected
        assert isinstance(row[t]['allowed'],bool)
    assert row['before']['allowed']
    return row['after']['allowed']
def classify(v):
    paths=[x+y for x,y in zip(v[::2],v[1::2])]
    if '11' in paths:return 'RETAINED'
    if all('0' in path for path in paths):return 'REVOKED'
    return 'UNKNOWN'
def outcome(values):
    return {frozenset([True]):'RETAINED',frozenset([False]):'REVOKED',frozenset([False,True]):'UNKNOWN'}[frozenset(values)]
def setat(s,i,val):
    return s[:i]+val+s[i+1:]
meta,=read('metadata')
small=read('small')
truth={r['state']:cas(r['state'],r) for r in small}
assert len(truth)==len(small)==340
for name in ['results/full_states.json','repeat_full_states.json']:
    raw=json.loads((root/'original'/name).read_text())
    assert raw['model']==meta['model']
    assert {r['state']:r['after']['check']['allowed'] for r in raw['runs']}==truth
metrics=[];patterns=[]; totals=Counter()
for n in range(1,5):
    db={s:y for s,y in truth.items() if len(s)==n*2}
    assert len(db)==4**n
    with (root/'original'/'results'/f'views_{n}.csv').open(encoding='utf-8-sig') as f:
        recorded={r['view']:r for r in csv.DictReader(f)}
    label=[kind+'_'+t for t in 'ABCD'[:n] for kind in ('member','grant')]
    m=Counter()
    for mask in product((0,1),repeat=2*n):
        groups=defaultdict(list)
        for s,y in db.items():
            v=''.join('?' if j else bit for bit,j in zip(s,mask))
            groups[v].append((s,y))
        a,b,c=[sum(mask[i]+mask[i+1]==j for i in range(0,2*n,2)) for j in range(3)]
        d=Counter()
        for v,states in groups.items():
            r=recorded.pop(v)
            y=outcome(t for _,t in states)
            lo=v.replace('?','0'); hi=v.replace('?','1')
            assert y==classify(v)==r['oracle']==r['bounds']==r['path_audit']==outcome([truth[lo],truth[hi]])
            d[y]+=1;m[y]+=1
            if y=='UNKNOWN':
                # Full sensitivity search vs two targeted completions per missing bit.
                for i,hidden in enumerate(mask):
                    if not hidden:continue
                    u=setat(hi,i,'0')
                    base=setat(lo,i^1,'1') if v[i^1]=='?' else lo
                    flip=any(db[s]!=db[setat(s,i,'1')] for s,_ in states if s[i]=='0')
                    assert flip==(label[i] in r['certificate'].split(','))
                    assert flip==(db[base]!=db[setat(base,i,'1')])
                    assert db[u]==db[hi] or flip
                    m['relevant']+=int(flip)
                    m['detected_at_upper']+=int(db[u]!=db[hi])
            else:
                positions=[label.index(q) for q in r['certificate'].replace('+',',').split(',')]
                assert len(positions)==(2 if y=='RETAINED' else n)
                cert=''.join(x if i in positions else '?' for i,x in enumerate(v))
                def extremes(q):
                    return outcome([db[q.replace('?','0')],db[q.replace('?','1')]])
                assert extremes(cert)==y and all(extremes(setat(cert,i,'?'))=='UNKNOWN' for i in positions)
        assert d['RETAINED']==(4**a-3**a)*2**b and d['REVOKED']==(3**a if not c else 0)
        cert_denials=d['REVOKED']*2**sum(mask)
        assert cert_denials==sum(not y and classify(v)=='REVOKED' for v,group in groups.items() for _,y in group)
        assert Fraction(cert_denials,3**n)==(Fraction(2,3)**b if c==0 else 0)
        patterns.append(dict(n=n,mask='m'+''.join(map(str,mask)),denied=3**n,certified=cert_denials))
    assert not recorded
    totals.update(m)
    metrics.append(dict(n=n,full=len(db),views=9**n,**m))
assert totals['UNKNOWN']==3900 and totals['RETAINED']==2700 and totals['REVOKED']==780
save('small',metrics);save('denied',patterns)
large=read('large')
assert [(r['n'],r['kind'],r['state']) for r in large]==list(designs())
assert len({r['openfga']['store'] for r in large})==len(large)==68
wide=[]
for n in [10,50,100,1000]:
    db={}
    for r in large:
        if r['n']!=n: continue
        s=r['state']; y=cas(s,r['casbin'])
        assert y==checkfg(s,r['openfga'])==(classify(s)=='RETAINED')
        if r['kind']=='control': assert y
        else:db[s]=y
    assert len(db)==16 and sum(db.values())==7
    for where,second in [('same',1),('split',2*n-1)]:
        groups=defaultdict(list)
        for s,y in db.items():groups[setat(setat(s,0,'?'),second,'?')].append(y)
        d=Counter()
        for v,ys in groups.items():
            ref=outcome(ys)
            assert len(ys)==4 and ref==classify(v)==outcome([db[v.replace('?',b)] for b in '01'])
            d[ref]+=1
        assert (d['RETAINED'],d['REVOKED'],d['UNKNOWN'])==((1,0,3) if where=='same' else (0,1,3))
        wide.append(dict(n=n,location=where,views=len(groups),retained=d['RETAINED'],revoked=d['REVOKED'],
                 unresolved=d['UNKNOWN'],denied=9,certified=d['REVOKED']*4))
save('large',wide)
print('PASS',totals,'large paired states:',len(large))
