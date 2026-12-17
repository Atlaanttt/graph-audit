"""Exploratory sensitivity. No changes to the actual authorizations or original masks."""
from simulate import *
def compute(seed):
    choices,active,orders,cluster=generate(2,5,seed)
    pairs=make_queries(2,5,seed,choices)
    Q=pairs[500:];idx=Q[:,1]
    truth=solve(500,choices,active,Q)
    mask=next(m for n,p,m in scenarios(active,orders,cluster) if n=='scattered' and p==20)
    upper=[a|m for a,m in zip(active,mask)]
    hi=solve(500,choices,upper,Q)
    lo=solve(500,choices,[a&~m for a,m in zip(active,mask)],Q)
    # Lazy materialization of additional absent document grants for distinct queried documents.
    # A separate independent 0.20 chance of hiding each additional fact. Same ordering for all widths.
    docs,rank=np.unique(idx,return_inverse=True)
    g=np.arange(500)
    candidates=np.broadcast_to(g,(len(docs),500))
    options=choices[3][docs]
    extra=candidates[(candidates!=options[:,0,None])&(candidates!=options[:,1,None])].reshape(len(docs),498)
    r=np.random.default_rng([9901,seed])
    extras=r.permuted(extra,axis=1)
    absent_mask=r.random(extras.shape)<.2
    prev=hi
    for width in [2,10,50,500]:
        ext=choices.copy();up=upper.copy()
        # Use compact rows for the projection of extra edges to the sampled documents.
        parents=ancestors(500,choices[1].tolist(),upper[1].tolist())
        current=hi.copy()
        for j,(u,t) in enumerate(Q):
            if current[j]:continue
            reach=0
            for b,v in zip(choices[0][u],upper[0][u]):
                if v:reach|=parents[b]
            x=rank[j]
            opt=extras[x,:width-2][absent_mask[x,:width-2]]
            current[j]=any((reach>>int(b))&1 for b in opt)
        assert not (prev&~current).any()
        prev=current
        yield dict(seed=seed,doc_candidates=width,documents=len(docs),extra_facts=len(docs)*(width-2),
            extra_hidden=int(absent_mask[:,:width-2].sum()),allowed=int(truth.sum()),denied=int((~truth).sum()),
            proved_allowed=int(lo.sum()),proved_denied=int((~current).sum()),unresolved=int((current&~lo).sum()))
if __name__=='__main__':
    rows=[r for s in range(20) for r in compute(s)]
    for w in [2,10,50,500]:
        sub=[r for r in rows if r['doc_candidates']==w]
        count=lambda key:sum(x[key] for x in sub)
        print(w,count('denied'),count('proved_denied'),count('proved_allowed'),count('extra_hidden'),count('extra_facts'))
    write(Path(sys.argv[1]),rows)

