"""Deterministic synthetic enterprise graphs. Requires Python 3.13 and NumPy."""
from pathlib import Path
import sys, csv, json, hashlib, platform, multiprocessing as mp
from collections import defaultdict
import numpy as np
if not __debug__: raise RuntimeError('Assertions required')
ROOT=Path(__file__).resolve().parent
SIZES=[(100,20,500),(1000,100,5000),(10000,500,50000)]
RATES=[5,10,20,30,50]
SOURCES='MHFD'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(path,rows):
    with path.open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader();w.writerows(rows)
def sample2(r,n,first,width):
    a=r.integers(width,size=n)
    b=r.integers(width-1,size=n)
    return np.column_stack((first+a,first+b+(b>=a)))
def generate(size,h,seed):
    u,g,d=SIZES[size]
    rng=np.random.default_rng([20261216,size,h,seed])
    levels=np.array_split(np.arange(g),h)
    choices=[sample2(rng,u,0,len(levels[0])),
             np.vstack([sample2(rng,len(a),int(b[0]),len(b)) for a,b in zip(levels,levels[1:])]),
             sample2(rng,d//10,0,g),sample2(rng,d,0,g)]
    active=[rng.random(a.shape)<p for a,p in zip(choices,[[1,.25],[.80,.20],[1,.10],[.45,.05]])]
    owner=[a.ravel() if t!=1 else np.repeat(np.arange(len(a)),2) for t,a in enumerate(choices)]
    priority=rng.permutation(g)
    orders=[rng.permutation(len(a)) for a in owner]
    cluster=[o[np.argsort(priority[a[o]],kind='stable')] for a,o in zip(owner,orders)]
    assert all((a[:,0]!=a[:,1]).all() for a in choices)
    return choices,active,orders,cluster
def scenarios(active,orders,cluster):
    yield 'intact',0,[np.zeros_like(a) for a in active]
    for name,order in zip(('scattered','cluster'),(orders,cluster)):
        for rate in RATES:
            masks=[]
            for a,o in zip(active,order):
                v=np.zeros_like(a)
                k=(v.size*rate+50)//100
                v.ravel()[o[:k]]=True
                assert v.sum()==k
                masks.append(v)
            yield name,rate,masks
    for x in ['M','H','F','D','FD']:
        yield 'outage_'+x,100,[np.full_like(a,c in x) for a,c in zip(active,SOURCES)]
def ancestors(G,parents,enabled):
    # Bottom-up union of reachability bitsets, including self.
    result=[1<<i for i in range(G)]
    for i in range(len(parents)-1,-1,-1):
        for j in (0,1):
            if enabled[i][j]: result[i]|=result[parents[i][j]]
    return result
def make_queries(size,h,seed,choices):
    U,G,D=SIZES[size];m,p,f,d=[x.tolist() for x in choices]
    anc=ancestors(G,p,[[True,True]]*len(p))
    reach=[anc[a]|anc[b] for a,b in m]
    r=np.random.default_rng([417,size,h,seed])
    pairs=[];seen=set()
    while len(pairs)<1000:
        for idx in r.integers(0,U*D,size=4096).tolist():
            if idx in seen:continue
            u,t=divmod(idx,D)
            if len(pairs)>=500 and not any((reach[u]>>j)&1 for j in f[t//10]+d[t]):continue
            pairs.append((u,t));seen.add(idx)
            if len(pairs)==1000:break
    return np.array(pairs)
def forward(G,choices,on,pairs):
    m,p,f,d=choices;u,t=pairs.T
    anc=ancestors(G,p.tolist(),on[1].tolist())
    reach=[]
    for groups,valid in zip(m[u].tolist(),on[0][u].tolist()):
        reach.append((anc[groups[0]] if valid[0] else 0)|(anc[groups[1]] if valid[1] else 0))
    dest=np.column_stack((f[t//10],d[t])).tolist()
    grant=np.column_stack((on[2][t//10],on[3][t])).tolist()
    return np.array([any(a and ((bits>>j)&1) for j,a in zip(gs,gs_on)) for bits,gs,gs_on in zip(reach,dest,grant)],dtype=bool)
def backward(G,choices,on,pairs):
    # Independent computation. For each group store 1000 bits for the queries it can grant.
    targets=[0]*G
    for src,idx in [(2,pairs[:,1]//10),(3,pairs[:,1])]:
        for r,c in zip(*np.where(on[src][idx])):
            targets[choices[src][idx[r],c]] |= 1<<int(r)
    for row in reversed(range(len(choices[1]))):
        ids=choices[1][row]
        for col,j in enumerate(ids):
            if on[1][row,col]:targets[row]|=targets[j]
    out=0
    for r,c in zip(*np.where(on[0][pairs[:,0]])):
        out |= targets[choices[0][pairs[r,0],c]] & (1<<int(r))
    return np.array([bool(out&(1<<i)) for i in range(len(pairs))])
def solve(G,choices,on,pairs):
    a=forward(G,choices,on,pairs);b=backward(G,choices,on,pairs)
    assert np.array_equal(a,b)
    return a
def relevance(G,choices,active,masks,u,t):
    # Local graph with folder-to-document link contracted. Preserve parallel edge IDs.
    S=G;T=G+1
    adj=[[] for _ in range(G+2)];names={};num=0
    def add(a,b,i,r,c):
        nonlocal num
        if masks[i][r,c]:
            bit=1<<num;num+=1
            names[bit]=SOURCES[i]+str(r)+'.'+str(c)
        elif active[i][r,c]:bit=0
        else:return
        adj[int(a)].append((int(b),bit))
    for c in (0,1):
        add(S,choices[0][u,c],0,u,c)
        for i,q in enumerate(choices[1]):add(i,q[c],1,i,c)
        add(choices[2][t//10,c],T,2,t//10,c)
        add(choices[3][t,c],T,3,t,c)
    valid=[False]*(G+2);valid[T]=True
    for i in range(G-1,-1,-1):valid[i]=any(valid[b] for b,_ in adj[i])
    def walk(i,z):
        if i==T:yield z;return
        for j,bit in adj[i]:
            if valid[j]:yield from walk(j,z|bit)
    def reach(mask):
        seen={S};stack=[S]
        while stack:
            i=stack.pop()
            for j,bit in adj[i]:
                if bit and not bit&mask:continue
                if j==T:return True
                if j not in seen:
                    stack.append(j);seen.add(j)
        return False
    paths=set(walk(S,0))
    assert paths and 0 not in paths
    may=rel=0
    for x in sorted(paths,key=int.bit_count):
        may|=x
        z=x&~rel
        while z:
            b=z&-z;z-=b
            if not reach(x^b):rel|=b
    assert rel and not rel&~may
    # Independent brute force over all possible-path positions; no off-path bit can change reachability.
    exhaustive=may.bit_count()<=10
    if exhaustive:
        bits=[b for b in names if b&may]
        outcomes={}
        for k in range(1<<len(bits)):
            z=sum(b for j,b in enumerate(bits) if k>>j&1)
            outcomes[z]=reach(z)
        assert outcomes[0]==False and outcomes[may]==True
        test=sum(b for b in bits if any(outcomes[x]!=outcomes[x^b] for x in outcomes))
        assert test==rel
    text=lambda code:' '.join(label for bit,label in names.items() if bit&code)
    return dict(positions=may.bit_count(),influential=rel.bit_count(),extra=(may^rel).bit_count(),enumerated=int(exhaustive),essential_ids=text(rel),extra_ids=text(may^rel))
def run(params):
    size,h,seed=params
    U,G,D=SIZES[size]
    choices,active,orders,cluster=generate(*params)
    pairs=make_queries(*params,choices)
    truth=solve(G,choices,active,pairs)
    pot=solve(G,choices,[np.ones_like(a) for a in active],pairs)
    assert pot[500:].all()
    key=dict(employees=U,groups=G,documents=D,levels=h,seed=seed)
    graph={**key,'folders':D//10,'facts':sum(a.size for a in active),'true_edges':sum(int(a.sum()) for a in active)+D//10,
        'sha256':hashlib.sha256(b''.join(a.astype('<i8').tobytes() for a in choices+active+[pairs])).hexdigest()}
    detail=[];flags=[];events=[]
    previous={}
    results=[]
    for mode,rate,masks in scenarios(active,orders,cluster):
        lo=solve(G,choices,[a&~m for a,m in zip(active,masks)],pairs)
        hi=solve(G,choices,[a|m for a,m in zip(active,masks)],pairs)
        assert not (lo&~truth).any() and not (truth&~hi).any()
        if mode=='intact':assert np.array_equal(lo,hi)
        if mode in previous:
            l,r=previous[mode]
            assert not (lo&~l).any() and not (r&~hi).any()
        previous[mode]=lo,hi
        status=np.where(lo,'1',np.where(hi,'?','0'))
        results.append((mode+str(rate),status.tolist()))
        for label,sl in [('uniform',slice(500)),('route',slice(500,1000))]:
            a=int(truth[sl].sum());d=500-a
            rp=int(lo[sl].sum());rv=int((~hi[sl]).sum())
            assert 0<=rp<=a and 0<=rv<=d
            detail.append({**key,'sample':label,'mode':mode,'rate':rate,'N':500,'allowed':a,'denied':d,'retained':rp,'revoked':rv,
                'unknown':500-rp-rv,'false_if_zero':a-rp,'unknown_denials':d-rv,
                **{'missing_'+s:int(m.sum()) for s,m in zip(SOURCES,masks)},'hidden_positive':sum(int((a&m).sum()) for a,m in zip(active,masks))})
        if rate in (20,50):
            for i in np.flatnonzero(status[500:]=='?')[:10]+500:
                u,t=map(int,pairs[i])
                flags.append({**key,'mode':mode,'rate':rate,'index':int(i),'user':u,'doc':t,**relevance(G,choices,active,masks,u,t)})
    for i,(u,t) in enumerate(pairs):
        events.append(dict(size=size,levels=h,seed=seed,index=i,user=int(u),doc=int(t),possible=int(pot[i]),truth=int(truth[i]),**{k:v[i] for k,v in results}))
    return graph,detail,flags,events
def main(dest,workers):
    dest.mkdir(parents=True,exist_ok=False)
    rows=[];graphs=[];flags=[]
    tasks=[(i,h,seed) for i in range(3) for h in (2,5,10) for seed in range(20)]
    with (dest/'events.csv').open('w',newline='') as fp,mp.Pool(workers) as pool:
        for i,(g,r,f,events) in enumerate(pool.imap(run,tasks),1):
            if i==1:
                writer=csv.DictWriter(fp,fieldnames=list(events[0]),lineterminator='\n');writer.writeheader()
            writer.writerows(events)
            rows.extend(r);graphs.append(g);flags.extend(f)
            if i%20==0: print('Completed graphs',i,'of',len(tasks),flush=True)
    write(dest/'graphs.csv',graphs);write(dest/'cells.csv',rows);write(dest/'influence.csv',flags)
    assert len(rows)==180*16*2 and len(set(r['sha256'] for r in graphs))==180
    (dest/'provenance.json').write_text(json.dumps(dict(python=platform.python_version(),numpy=np.__version__,plan=sha(ROOT/'PLAN.md'),code=sha(ROOT/'simulate.py')),indent=2))
    print('PASS decisions, nested losses, no unsupported verdicts and relevance cross-checks')
if __name__=='__main__':main(Path(sys.argv[1]),int(sys.argv[2]) if len(sys.argv)>2 else 4)

