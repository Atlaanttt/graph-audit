"""Independent offline verification and exhaustive analysis. Only standard library."""
import csv,itertools,json,hashlib,sys,collections,functools,math
from pathlib import Path
base=Path(__file__).resolve().parent
if not __debug__: raise RuntimeError("Use Python without -O")
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
design={k:v.split() for k,v in json.loads((base/'design.json').read_text()).items()}
codes=[128>>i for i in range(8)]
def bits(i):return format(i,'08b')
def subset(a,b):return a&b==a
def reach(edges,x):
    seen={'S'}
    while True:
        nxt=seen|{b for (a,b),c in zip(edges,codes) if c&x and a in seen}
        if nxt==seen:return 'T' in seen
        seen=nxt
def simple(edges,cur='S',seen=frozenset()):
    if cur=='T':yield 0
    for (a,b),c in zip(edges,codes):
        if cur==a and b not in seen:
            for tail in simple(edges,b,seen|{cur}):yield c|tail
def capture(file):
    states={k:{} for k in design};ids=set()
    with file.open(encoding='utf8') as f:
        meta=json.loads(next(f))
        assert meta['design']==sha(base/'design.json') and meta['plan']==sha(base/'PLAN.md')
        assert meta['casbin']=='1.43.0' and meta['openfga']=='a2a7d388b054771042d237a26828bf8e8fe44f11260b26969540c05748bccb34'
        for line in f:
            d=json.loads(line);k=d['template'];s=d['state'];i=int(s,2)
            assert s==bits(i) and i not in states[k]
            fg=d['fg'];ca=d['ca']
            assert fg['store'] not in ids
            ids.add(fg['store'])
            active=[edge for edge,t in zip(design[k],s,strict=True) if t=='1']
            for mode in ['before','after']:
                rel=[];mem=[];perm=[]
                if mode=='before':
                    rel.append(('user:employee','temporary_reader','document:report'))
                    perm.append(['employee','report','read'])
                for a,b in active:
                    if b=='T':
                        rel.append(('team:'+a,'team','document:report'))
                        perm.append([a,'report','read'])
                    else:
                        rel.append(('user:employee' if a=='S' else 'team:'+a+'#member','member','team:'+b))
                        mem.append(['employee' if a=='S' else a,b])
                actual=fg[mode]['relationships']
                assert sorted(rel)==sorted((t['user'],t['relation'],t['object']) for t in actual)
                assert sorted(mem)==sorted(ca[mode]['m']) and sorted(perm)==sorted(ca[mode]['p'])
                answer=fg[mode]['check']['allowed']
                assert type(answer) is bool and answer is ca[mode]['allowed']
                assert answer is (mode=='before' or reach(design[k],i))
            deletion=fg['deletion']
            assert deletion['operation']=='TUPLE_OPERATION_DELETE'
            assert [deletion['tuple_key'][a] for a in ['user','relation','object']]==['user:employee','temporary_reader','document:report']
            states[k][i]=answer
    assert all(set(x)==set(range(256)) for x in states.values())
    return states,ids
def save(path,rows):
    with path.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader();w.writerows(rows)
def submasks(x):
    i=x
    while True:
        yield i
        if not i:break
        i=(i-1)&x
def groups(mask,edges):
    return '+'.join(e for e,c in zip(edges,codes) if mask&c)
def paths(mask,edges):
    chain=['S']
    while chain[-1]!='T':
        chain.append(next(b for (a,b),c in zip(edges,codes) if a==chain[-1] and mask&c))
    return ''.join(chain)
def fam(x):return 'M' if x[0]=='S' else ('G' if x[1]=='T' else 'H')
R,V,U='RETAINED','REVOKED','UNKNOWN'
def analyze(dest):
    dest.mkdir(exist_ok=False,parents=True)
    first,ids=capture(base/'run1.jsonl')
    second,ids2=capture(base/'run2.jsonl')
    assert first==second and not (ids&ids2)
    print('PASS two disjoint runs, 3072 paired cases, all snapshots, deletions, decisions and graph traversal')
    with (base/'flat_reference.csv').open(encoding='utf-8-sig') as fp:
        old={r['view']:r['oracle'] for r in csv.DictReader(fp)}
    assert len(old)==6561
    stats=[];masks=[];methods=[];details=[];mcounts=[];pairs=[]
    for k,edges in design.items():
        assert len(set(edges))==len(edges)==8
        dec=first[k];denied=256-sum(dec.values())
        P=sorted(simple(edges),key=lambda i:(i.bit_count(),i))
        cut=[i for i in range(256) if all(i&p for p in P)]
        cut=sorted([i for i in cut if not any(c!=i and subset(c,i) for c in cut)],key=lambda i:(i.bit_count(),i))
        assert all(any(subset(p,i) for p in P)==dec[i] for i in range(256))
        def cname(v,m):
            return ''.join('?' if m&c else ('1' if v&c else '0') for c in codes)
        oracle={}
        for m in range(256):
            for v in submasks(255^m):
                comp=[v|q for q in submasks(m)]
                pos=sum(dec[q] for q in comp)
                truth=R if pos==len(comp) else (U if pos else V)
                oracle[v,m]=truth
        assert len(oracle)==6561
        total=collections.Counter();counts=collections.defaultdict(collections.Counter)
        certs={R:collections.Counter(),V:collections.Counter()}
        tall=collections.Counter()
        for m in range(256):
            by=collections.Counter();hiddenpath=any(subset(p,m) for p in P)
            for v in submasks(255^m):
                z=255^(v|m);view=cname(v,m);answer=oracle[v,m]
                if k=='flat':assert old[view]==answer
                by[answer]+=1;total[answer]+=1
                lower,upper=reach(edges,v),reach(edges,v|m)
                bounds=R if lower else U if upper else V
                pos=next((p for p in P if subset(p,v)),0)
                neg=next((p for p in cut if subset(p,z)),0)
                audit=R if pos else V if neg else U
                assert bounds==audit==answer
                for rule,guess in dict(absent=R if lower else V,wait=U if m else bounds,visible=R if pos else U if m else V,bounds=bounds,path_cut=audit).items():
                    t=counts[rule]
                    t['unresolved' if guess==U else 'supported' if guess==answer else 'unsupported']+=1
                    if guess==U and answer!=U:t['needless']+=1
                cert=pos|neg;maybe=0;infl=0
                if answer!=U:
                    known=255^m
                    # Free every bit outside a chosen set of facts, including known negatives.
                    assert oracle[v&cert,255^cert]==answer
                    minimum=min(q.bit_count() for q in submasks(known) if oracle[v&q,255^q]==answer)
                    assert cert.bit_count()==minimum
                    certs[answer][minimum]+=1
                else:
                    for bit in codes:
                        if not m&bit:continue
                        tall['gaps']+=1
                        candidates=[p for p in P if p&bit and not p&z]
                        if candidates:maybe|=bit
                        # Paired completions from engine outputs vs path-specific witnesses.
                        relevant=any(dec[v|q]!=dec[v|q|bit] for q in submasks(m^bit))
                        witness=any(not reach(edges,(v|p)^bit) for p in candidates)
                        assert relevant==witness
                        if relevant:infl|=bit
                    assert subset(infl,maybe)
                    tall['influential']+=infl.bit_count()
                    tall['overcount']+=(maybe^infl).bit_count()
                    tall['overviews']+=int(maybe!=infl)
                details.append(dict(graph=k,view=view,oracle=answer,proof=groups(cert,edges),relevant=groups(infl,edges),extra=groups(maybe^infl,edges)))
            assert by.total()==2**(8-m.bit_count())
            assert hiddenpath==(by[V]==0)
            key=''.join(sorted(fam(e) for e,c in zip(edges,codes) if c&m))
            label=groups(m,edges)
            row=dict(graph=k,mask=bits(m),gaps=m.bit_count(),sources=key,hidden=label,views=by.total(),retained=by[R],revoked=by[V],unresolved=by[U],coverage_count=by[R]+by[V],certified=by[V]*2**m.bit_count(),denied=denied,hidden_path=int(hiddenpath))
            masks.append(row)
            if m.bit_count()==2:pairs.append(row)
        for rule,t in counts.items():
            methods.append(dict(graph=k,rule=rule,**{x:t[x] for x in ['supported','unsupported','unresolved','needless']}))
        for outcome in certs:
            for size,n in sorted(certs[outcome].items()):mcounts.append(dict(graph=k,outcome=outcome,minimum=size,views=n))
        stats.append(dict(graph=k,paths=' '.join(paths(p,edges) for p in P),denied=denied,allowed=256-denied,retained=total[R],revoked=total[V],unresolved=total[U],min_cut=cut[0].bit_count(),max_min_proof=max(certs[V]),**{x:tall[x] for x in ['gaps','influential','overcount','overviews']}))
        print(stats[-1])
    assert len(pairs)==168 and len(details)==39366
    save(dest/'summary.csv',stats);save(dest/'masks.csv',masks);save(dest/'two_gaps.csv',pairs)
    save(dest/'methods.csv',methods);save(dest/'views.csv',details);save(dest/'proof_sizes.csv',mcounts)
    print('PASS all views, certificates, relevance witnesses, masks and legacy regression')
if __name__=='__main__':analyze(Path(sys.argv[1]))

