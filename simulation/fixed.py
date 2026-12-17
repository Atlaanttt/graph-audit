"""Hold the exact per-document counts of hidden negatives and the original hidden positives fixed."""
from simulate import *
def evaluate(seed):
    a,b,orders,cl=generate(2,5,seed)
    q=make_queries(2,5,seed,a)[500:]
    m=next(x for n,r,x in scenarios(b,orders,cl) if n=='scattered' and r==20)
    high=[x|y for x,y in zip(b,m)]
    base=solve(500,a,high,q)
    # Potential recipients for each document are all 500 groups. Redistribute the missing
    # negatives across those groups. Positives keep their exact membership and visibility.
    known=[x.copy() for x in high];known[3]=b[3]
    alt=solve(500,a,known,q)
    assert not (alt&~base).any()
    parents=ancestors(500,a[1].tolist(),high[1].tolist())
    cache={};rng=np.random.default_rng([314,seed])
    for i,(u,t) in enumerate(q.tolist()):
        if t not in cache:
            n=int((m[3][t]&~b[3][t]).sum())
            cache[t]=rng.choice(np.setdiff1d(np.arange(500),a[3][t][b[3][t]]),n,replace=False).tolist() if n else []
        if alt[i]:continue
        reach=0
        for v,j in zip(a[0][u],high[0][u]):
            if j:reach|=parents[v]
        alt[i]=any((reach>>v)&1 for v in cache[t])
    return dict(seed=seed,denied=int((~solve(500,a,b,q)).sum()),hidden_negatives=sum(map(len,cache.values())),
                original=int((~base).sum()),redistributed=int((~alt).sum()))
if __name__=='__main__':
    rows=[evaluate(seed) for seed in range(20)]
    print('Fixed loss control', {k:sum(x[k] for x in rows) for k in list(rows[0])[1:]})
    write(Path(sys.argv[1]),rows)

