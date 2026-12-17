from simulate import *
from statistics import median
def read(p):return list(csv.DictReader(p.open()))
def ratio(a,b):return round(100*a/b,6) if b else None
def summarize(out):
    groups=defaultdict(list);groups2=defaultdict(list)
    for x in read(out/'cells.csv'):groups[tuple(x[k] for k in ['employees','levels','sample','mode','rate'])].append(x)
    totals=[];diff=[]
    for key,rows in groups.items():
        u,h,s,m,p=key
        assert len(rows)==20 and [int(r['seed']) for r in rows]==list(range(20))
        d={k:sum(int(x[k]) for x in rows) for k in ['N','allowed','denied','retained','revoked','unknown','false_if_zero','unknown_denials']}
        assert d['N']==10000==d['allowed']+d['denied']==d['retained']+d['revoked']+d['unknown']
        per=[100*int(x['revoked'])/int(x['denied']) for x in rows if int(x['denied'])]
        totals.append(dict(employees=u,levels=h,sample=s,mode=m,rate=p,**d,coverage=ratio(10000-d['unknown'],10000),certification=ratio(d['revoked'],d['denied']),retention=ratio(d['retained'],d['allowed']),seeds_with_denials=len(per),min_cert=round(min(per),6),median_cert=round(median(per),6),max_cert=round(max(per),6)))
        if m=='scattered':
            other=groups[u,h,s,'cluster',p];ds=[]
            for x,y in zip(rows,other):
                assert x['denied']==y['denied'] and all(x['missing_'+k]==y['missing_'+k] for k in SOURCES)
                if int(x['denied']):ds.append(100*(int(y['revoked'])-int(x['revoked']))/int(x['denied']))
            diff.append(dict(employees=u,levels=h,sample=s,rate=p,pooled_pp=ratio(sum(int(y['revoked'])-int(x['revoked']) for x,y in zip(rows,other)),d['denied']),less=sum(q<0 for q in ds),same=ds.count(0),more=sum(q>0 for q in ds),median_pp=round(median(ds),5),min_pp=round(min(ds),5),max_pp=round(max(ds),5)))
    for x in read(out/'influence.csv'):groups2[tuple(x[k] for k in ['employees','levels','mode','rate'])].append(x)
    infl=[]
    for (u,h,m,p),rows in groups2.items():
        infl.append(dict(employees=u,levels=h,mode=m,rate=p,cases=len(rows),affected=sum(int(x['extra'])>0 for x in rows),**{k:sum(int(x[k]) for x in rows) for k in ['positions','influential','extra','enumerated']}))
    write(out/'summary.csv',totals);write(out/'paired.csv',diff);write(out/'subsample.csv',infl)
if __name__=='__main__':summarize(Path(sys.argv[1]))

