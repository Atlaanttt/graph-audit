"""Comparing information and proof output on a synthetic allow-only policy."""
from simulate import generate,make_queries,scenarios,solve,write,sha
from pathlib import Path
import csv,sys,json,random,itertools,sqlite3,multiprocessing as mp
from collections import Counter
if not __debug__:raise RuntimeError("Enable assertions")
root=Path(__file__).resolve().parent
N=32
def relational(a,on,q,ablate=False):
    # Project only endpoints that occur in these queries. Keep every group linkage.
    db=sqlite3.connect(':memory:')
    db.executescript('''
      create table q(i integer primary key,u int,t int,f int);
      create table m(u int,g int); create table h(child int,parent int);
      create table f(folder int,g int); create table d(doc int,g int);
    ''')
    db.executemany('insert into q values(?,?,?,?)',((i,u,t,t//10) for i,(u,t) in enumerate(q)))
    for j,ids in enumerate((set(u for u,t in q),range(len(a[1])),set(t//10 for u,t in q),set(t for u,t in q))):
        db.executemany('insert into '+'mhfd'[j]+' values(?,?)',((r,int(a[j][r,c])) for r in ids for c in [0,1] if on[j][r,c]))
    db.executescript('''
      create table recursive_membership as
      with recursive closure(u,g) as (
        select u,g from m union select c.u,h.parent from closure c join h on c.g=h.child
      ) select u,g from closure;
      create index cm on recursive_membership(u,g);
      create index mm on m(u,g);
    ''')
    def positives(table,folder):
        join='join f on f.g=a.g and f.folder=q.f' if folder else 'join d on d.g=a.g and d.doc=q.t'
        return {r[0] for r in db.execute('select distinct q.i from q join '+table+' a on q.u=a.u '+join)}
    doc=positives('recursive_membership',False);parent=positives('recursive_membership',True)
    out=[doc|parent]
    if ablate:
        dm=positives('m',False);df=positives('m',True)
        out=[dm,dm|df,doc,doc|parent]
    db.close()
    return out
def paths(a,u,t):
    # Each scalar fact is represented by (source, from, to), with the known folder link implicit.
    ends={}
    for j,i in ((2,t//10),(3,t)):
        for c in (0,1):
            g=int(a[j][i,c])
            ends.setdefault(g,[]).append((('FD'[j-2],g,i),(j,i,c)))
    def walk(j,i,trail):
        for c in (0,1):
            g=int(a[j][i,c])
            route=trail+[(('MH'[j],i,g),(j,i,c))]
            for end in ends.get(g,[]):yield route+[end]
            if g<len(a[1]):yield from walk(1,g,route)
    indexed=list(walk(0,u,[]))
    assert len(indexed)
    facts=dict(itertools.chain.from_iterable(indexed))
    return [tuple(x[0] for x in p) for p in indexed],facts
def status(ps,known):
    some=False
    for p in ps:
        if any(known.get(x)==0 for x in p):continue
        if all(known.get(x)==1 for x in p):return '1'
        some=True
    return '?' if some else '0'
def residual(ps,known):
    return {frozenset(x for x in p if x not in known) for p in ps if all(known.get(x)!=0 for x in p)}
def reduce_terms(terms):
    return {s for s in terms if not any(t<s for t in terms)}
def certificate(ps,known,label):
    if label=='1':
        x=min((p for p in ps if all(known.get(e)==1 for e in p)),key=lambda p:(len(p),p))
    else:
        x={e for e in known if known[e]==0}
        for e in sorted(x):
            if all(any(f!=e and f in x for f in p) for p in ps):x.remove(e)
        x=tuple(sorted(x))
    # Free every other fact, including observed ones.
    assert status(ps,{e:known[e] for e in x})==label
    for e in x:assert status(ps,{z:known[z] for z in x if z!=e})=='?'
    return x
def select(terms,rank,prioritize):
    # This procedure never reads the full graph labels.
    if prioritize:
        terms=reduce_terms(terms)
        counts=Counter(itertools.chain.from_iterable(terms))
        return min(counts,key=lambda e:(-counts[e],min(len(x) for x in terms if e in x),rank[e]))
    return min(set.union(set(),*terms),key=rank.__getitem__)
def resolve(terms,rank,truth,prioritize):
    asked=[]
    while terms and frozenset() not in terms:
        e=select(terms,rank,prioritize)
        asked.append(e)
        if truth[e]:terms={x-{e} for x in terms}
        else:terms={x for x in terms if e not in x}
    return int(bool(terms)),asked
def enc(items):
    return ' '.join('%s%d.%d'%e for e in items)
def run(seed):
    group='A' if seed<20 else 'B'
    a,b,orders,blocks=generate(2,5,seed)
    Q=make_queries(2,5,seed,a)[500:];q=Q.tolist()
    truth=solve(500,a,b,Q)
    full=relational(a,b,q,True)
    assert full[3]==set(map(int,truth.nonzero()[0]))
    assert full[0]<=full[1]<=full[3] and full[0]<=full[2]<=full[3]
    records=[];details=[];per_graph=[]
    local=[paths(a,u,t) for u,t in q]
    for i,((u,t),(ps,idx)) in enumerate(zip(q,local)):
        true={e:int(b[j][r,c]) for e,(j,r,c) in idx.items()}
        assert status(ps,true)==str(int(truth[i]))
        positive=[p for p in ps if all(true[e] for e in p)]
        assert [i in s for s in full]==[any(len(p)==2 and p[-1][0]=='D' for p in positive),any(len(p)==2 for p in positive),any(p[-1][0]=='D' for p in positive),bool(positive)]
        records.append(dict(series=group,seed=seed,index=i+500,user=u,document=t,truth=int(truth[i]),first_doc=int(i in full[0]),first_both=int(i in full[1]),recursive_doc=int(i in full[2]),recursive_both=int(i in full[3]),n_paths=len(positive),example=enc(min(positive,key=lambda x:(len(x),x))) if positive else ''))
    for name,pct,m in scenarios(b,orders,blocks):
        if (name,pct) not in [('scattered',20),('cluster',20),('scattered',50)]:continue
        mode=name+str(pct)
        lo=relational(a,[x&~z for x,z in zip(b,m)],q)[0]
        hi=relational(a,[x|z for x,z in zip(b,m)],q)[0]
        assert lo<=full[3]<=hi
        stats=Counter()
        for i,((u,t),(ps,idx)) in enumerate(zip(q,local)):
            actual={e:int(b[j][r,c]) for e,(j,r,c) in idx.items()}
            known={e:actual[e] for e,(j,r,c) in idx.items() if not m[j][r,c]}
            ans=status(ps,known)
            assert ans==('1' if i in lo else '?' if i in hi else '0')
            records[i][mode]=ans
            if ans!='?':
                proof=certificate(ps,known,ans)
                records[i][mode+'_proof']=enc(proof)
                stats['path' if ans=='1' else 'cut']+=1
                continue
            records[i][mode+'_proof']=''
            terms=residual(ps,known)
            options=sorted(set.union(set(),*terms))
            assert options and all(terms)
            rng=random.Random(10000000*seed+10000*i+pct+(100 if name=='cluster' else 0))
            rnd=guided=hit0=hit1=worse=better=0
            for z in range(N):
                order=rng.sample(options,len(options));rank={x:j for j,x in enumerate(order)}
                l,plain=resolve(terms,rank,actual,False)
                r,graph=resolve(terms,rank,actual,True)
                assert l==r==truth[i]
                if z==0:
                    example=enc(graph)
                    for seq in [plain,graph]:
                        seen=known.copy()
                        for e in seq:
                            assert status(ps,seen)=='?' and e not in seen
                            seen[e]=actual[e]
                        assert status(ps,seen)==str(int(truth[i]))
                rnd+=len(plain);guided+=len(graph)
                hit0+=int(len(plain)==1);hit1+=int(len(graph)==1)
                worse+=int(len(graph)>len(plain));better+=int(len(graph)<len(plain))
            stats.update(unresolved=1,miss=int(truth[i]),batch=len(options),batch_min=len(set.union(set(),*reduce_terms(terms))),random32=rnd,priority32=guided,first_random32=hit0,first_priority32=hit1,worse32=worse,better32=better)
            details.append(dict(series=group,seed=seed,index=i+500,mode=mode,truth=int(truth[i]),batch=len(options),random32=rnd,priority32=guided,example=example))
        per_graph.append(dict(series=group,seed=seed,mode=mode,**{k:stats[k] for k in 'path cut unresolved miss batch batch_min random32 priority32 first_random32 first_priority32 worse32 better32'.split()}))
    return records,details,per_graph
def main(out):
    out.mkdir(exist_ok=False,parents=True)
    assert sha(root/'simulate.py')=='cfc09812b511408e1f82d728ad0e84faa2db3e6c4b99d5f0afe39ee6d53c6427'
    with mp.Pool(4) as pool:xx=pool.map(run,range(40))
    records,details,per_graph=[[y for x in data for y in x] for data in zip(*xx)]
    with (root/'reference.csv').open() as f:
        for x,y in zip(csv.DictReader(f),records[:10000],strict=True):
            for k in x:assert x[k]==str(y[k]),(x,k)
    for file,data in [('pairs',records),('lookups',details),('graph_results',per_graph)]:write(out/(file+'.csv'),data)
    agg={}
    for series in 'AB':
        rs=[x for x in records if x['series']==series]
        d={k:sum(x[k] for x in rs) for k in ['truth','first_doc','first_both','recursive_doc','recursive_both']}
        d['both_needed']=sum(x['truth'] and not x['first_both'] and not x['recursive_doc'] for x in rs)
        d['multiple']=sum(x['n_paths']>1 for x in rs)
        for m in ['scattered20','cluster20','scattered50']:
            z=[x for x in per_graph if x['series']==series and x['mode']==m]
            d[m]={k:sum(x[k] for x in z) for k in list(z[0])[3:]}
            assert d[m]['path']+d[m]['cut']+d[m]['unresolved']==10000
            d[m]['wins']=sum(x['priority32']<x['random32'] for x in z)
        agg[series]=d
    (out/'totals.json').write_text(json.dumps(agg,indent=2))
    print('PASS. Prior replay, matched SQL, path/cut proofs, 32 orders.');print(json.dumps(agg))
if __name__=='__main__':main(Path(sys.argv[1]))

