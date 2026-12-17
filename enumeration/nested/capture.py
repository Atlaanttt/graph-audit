"""Run locally. Requires casbin, simpleeval and the specified OpenFGA binary."""
import argparse,hashlib,json,itertools,importlib.metadata as md,platform,datetime
from pathlib import Path
import casbin
import document_access_openfga_pilot as f
base=Path(__file__).resolve().parent
spec=base/'design.json'
f.MODEL['type_definitions'][1]['metadata']['relations']['member']['directly_related_user_types'].append(dict(type='team',relation='member'))
def require(cond):
    if not cond:raise ValueError('Integrity check failed')
def edge(a,b):
    if b=='T':return dict(user='team:'+a,relation='team',object=f.DOCUMENT)
    return dict(user=f.USER if a=='S' else 'team:'+a+'#member',relation='member',object='team:'+b)
def role(edges):
    e=casbin.Enforcer(str(base/'roles.conf'))
    m=[['employee' if a=='S' else a,b] for a,b in edges if b!='T']
    g=[[a,'report','read'] for a,b in edges if b=='T']
    direct=['employee','report','read']
    if m:require(e.add_grouping_policies(m))
    if g:require(e.add_policies(g))
    require(e.add_policy(*direct))
    def snap(p):
        a=e.enforce(*direct)
        require(type(a)==bool and sorted(e.get_policy())==sorted(p) and sorted(e.get_grouping_policy())==sorted(m))
        return dict(m=e.get_grouping_policy().copy(),p=e.get_policy().copy(),allowed=a)
    before=snap(g+[direct])
    require(before['allowed'] and e.remove_policy(*direct))
    return dict(before=before,after=snap(g))
def run(url,name,edges):
    ts=[edge(*x) for x in edges]
    store,mid=f.setup_store(url,name,ts+[f.TEMPORARY_ACCESS])
    def snap(expected):
        s=f.read_snapshot(url,store,mid)
        require(s['relationships']==sorted(expected,key=lambda x:(x['object'],x['relation'],x['user'])) and type(s['check']['allowed'])==bool)
        return s
    before=snap(ts+[f.TEMPORARY_ACCESS])
    require(before['check']['allowed'])
    f.request(url,store+'/write',dict(authorization_model_id=mid,deletes=dict(tuple_keys=[f.TEMPORARY_ACCESS])))
    after=snap(ts)
    deleted=[c for c in f.request(url,store+'/changes?type=document&page_size=20')['changes'] if c['operation']=='TUPLE_OPERATION_DELETE']
    require(len(deleted)==1 and f.unconditional_relationship(deleted[0]['tuple_key'])==f.TEMPORARY_ACCESS)
    return dict(store=store,model=mid,before=before,after=after,deletion=deleted[0])
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('binary',type=Path);ap.add_argument('output',type=Path)
    args=ap.parse_args()
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    require(sha(args.binary)=='a2a7d388b054771042d237a26828bf8e8fe44f11260b26969540c05748bccb34')
    with args.output.open('x',encoding='utf8') as fh, f.local_openfga(args.binary.resolve()) as url:
        def log(row):print(json.dumps(row,separators=(',',':')),file=fh,flush=True)
        log(dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),design=sha(spec),plan=sha(base/'PLAN.md'),openfga=sha(args.binary),model=f.MODEL,casbin=md.version('casbin'),simpleeval=md.version('simpleeval'),python=platform.python_version()))
        for k,raw in json.loads(spec.read_text()).items():
            for i in range(256):
                s=f'{i:08b}'
                edges=[x for x,a in zip(raw.split(),s,strict=True) if a=='1']
                fg=run(url,k+'-'+s,edges)
                ca=role(edges)
                log(dict(template=k,state=s,fg=fg,ca=ca))
                require(ca['after']['allowed']==fg['after']['check']['allowed'])
            print(k,'256 both engines',flush=True)

