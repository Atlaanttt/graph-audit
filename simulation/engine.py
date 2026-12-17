"""Optional local OpenFGA cross-check. Project unrelated employees and resources away."""
from simulate import *
import document_access_openfga_pilot as f
import datetime
f.MODEL['type_definitions'][1]['metadata']['relations']['member']['directly_related_user_types'].append(dict(type='team',relation='member'))
def event(u,t,relation):
    return dict(user='user:E'+str(u),relation=relation,object='document:T'+str(t))
def render(A,X,Q):
    users=set(u for u,t in Q);docs=set(t for u,t in Q);folders=set(t//10 for t in docs)
    edges=[]
    def put(a,b,r):edges.append(dict(user=a,relation=r,object=b))
    for idx in range(4):
        for i in sorted([users,range(len(A[1])),folders,docs][idx]):
            for c in [0,1]:
                if not X[idx][i,c]:continue
                j='team:G'+str(A[idx][i,c])
                if idx==0:put('user:E'+str(i),j,'member')
                if idx==1:put('team:G'+str(i)+'#member',j,'member')
                if idx==2:put(j+'#member','team:F'+str(i),'member')
                if idx==3:put(j,'document:T'+str(i),'team')
    for d in sorted(docs):put('team:F'+str(d//10),'document:T'+str(d),'team')
    return edges
def scenarios_selected(h):
    A,B,U,C=generate(2,h,0)
    idx=list(range(15))+list(range(500,515))
    Q=[tuple(map(int,x)) for x in make_queries(2,h,0,A)[idx]]
    yield 'intact',Q,render(A,B,Q),solve(500,A,B,np.array(Q)).tolist()
    for mode,rate,m in scenarios(B,U,C):
        if rate!=20:continue
        for how in ['lower','upper']:
            E=[a&~b if how=='lower' else a|b for a,b in zip(B,m)]
            yield mode+'_'+how,Q,render(A,E,Q),solve(500,A,E,np.array(Q)).tolist()
def record(url,h,k,Q,edges):
    temporary=[event(u,t,'temporary_reader') for u,t in Q]
    store,mid=f.setup_store(url,'synthetic-'+str(h)+'-'+k,temporary)
    for offset in range(0,len(edges),90):
        f.request(url,store+'/write',dict(authorization_model_id=mid,writes=dict(tuple_keys=edges[offset:offset+90])))
    def snapshot(required):
        token='';got=[];seen=set()
        while True:
            arg=dict(page_size=100,consistency='HIGHER_CONSISTENCY')
            if token:arg['continuation_token']=token
            r=f.request(url,store+'/read',arg)
            got.extend(f.unconditional_relationship(o['key']) for o in r.get('tuples',[]))
            token=r.get('continuation_token')
            if not token:break
            assert token not in seen
            seen.add(token)
        key=lambda z:(z['user'],z['relation'],z['object'])
        assert sorted(got,key=key)==sorted(required,key=key)
        answers=[]
        for u,t in Q:
            r=f.request(url,store+'/check',dict(authorization_model_id=mid,consistency='HIGHER_CONSISTENCY',tuple_key=event(u,t,'reader')))
            assert type(r['allowed'])==bool
            answers.append(r['allowed'])
        return dict(tuples=sorted(got,key=key),answers=answers)
    before=snapshot(edges+temporary)
    assert all(before['answers'])
    f.request(url,store+'/write',dict(authorization_model_id=mid,deletes=dict(tuple_keys=temporary)))
    after=snapshot(edges)
    return dict(levels=h,configuration=k,queries=Q,store=store,mid=mid,before=before,after=after)
def verify(path):
    with path.open() as fh:
        header=json.loads(next(fh))
        assert header['model']==f.MODEL and header['sha256']==expected
        for h in [2,5,10]:
            for k,Q,edges,dec in scenarios_selected(h):
                x=json.loads(next(fh))
                assert x['levels']==h and x['configuration']==k and x['queries']==list(map(list,Q))
                for name in ('before','after'):
                    tmp=[event(u,t,'temporary_reader') for u,t in Q] if name=='before' else []
                    assert x[name]['tuples']==sorted(edges+tmp,key=lambda z:(z['user'],z['relation'],z['object']))
                    assert x[name]['answers']==([True]*len(Q) if name=='before' else dec)
        assert not fh.read().strip()
    print('PASS 90 distinct queries on 3 projected graphs, 450 before/after checks across five configurations')
expected='a2a7d388b054771042d237a26828bf8e8fe44f11260b26969540c05748bccb34'
if __name__=='__main__':
    out=Path(sys.argv[1])
    if len(sys.argv)>2:
        binary=Path(sys.argv[2]).resolve()
        assert sha(binary)==expected
        with f.local_openfga(binary) as url,out.open('x') as fh:
            print(json.dumps(dict(model=f.MODEL,sha256=expected,utc=datetime.datetime.now(datetime.timezone.utc).isoformat())),file=fh)
            for h in [2,5,10]:
                for k,Q,edges,dec in scenarios_selected(h):
                    row=record(url,h,k,Q,edges)
                    print(json.dumps(row,separators=(',',':')),file=fh,flush=True)
                    assert row['after']['answers']==dec
                    print(h,k,len(dec),sum(dec),flush=True)
    verify(out)
