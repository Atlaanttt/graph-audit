"""Writes new runs only to a new destination. Use python -B capture.py --help."""
from pathlib import Path
from itertools import product
from datetime import datetime,timezone
import hashlib, json, argparse, importlib.metadata, platform, sys
import document_access_openfga_pilot as f
HERE=Path(__file__).resolve().parent
def require(b,msg):
    if not b: raise ValueError(msg)
def designs():
    for n in (10,50,100,1000):
        body=''.join(('00','10','01')[i%3] for i in range(n-2))
        for left,right in product(('00','01','10','11'),repeat=2):
            yield n,'endpoints',left+body+right
        state='00'+body+'00'
        m=2*(n//2)
        yield n,'control',state[:m]+'11'+state[m+2:]
def role_test(bits):
    import casbin
    e=casbin.Enforcer(str(HERE/'roles.conf'))
    members=[['employee','group'+str(i)] for i,t in enumerate(bits[::2]) if t=='1']
    grants=[['group'+str(i),'report','read'] for i,t in enumerate(bits[1::2]) if t=='1']
    direct=['employee','report','read']
    if members: require(e.add_grouping_policies(members),'members')
    if grants: require(e.add_policies(grants),'grants')
    require(e.add_policy(*direct),'initial')
    def snap(expected):
        p=e.get_policy()
        g=e.get_grouping_policy()
        require(sorted(p)==sorted(expected) and sorted(g)==sorted(members),'Casbin snapshot')
        answer=e.enforce(*direct)
        require(type(answer)==bool,'Casbin response')
        return dict(policy=p.copy(),membership=g.copy(),allowed=answer)
    before=snap(grants+[direct])
    require(before['allowed'] and e.remove_policy(*direct),'Casbin change')
    return dict(before=before,after=snap(grants))
def fga_test(url,s):
    ts=[f.TEMPORARY_ACCESS]
    for i,(m,g) in enumerate(zip(s[::2],s[1::2])):
        team='team:T'+str(i)
        if m=='1':ts.append(dict(user=f.USER,relation='member',object=team))
        if g=='1':ts.append(dict(user=team,relation='team',object=f.DOCUMENT))
    store,mid=f.setup_store(url,'audit-'+str(len(s)),ts[:80])
    for start in range(80,len(ts),80):
        f.request(url,store+'/write',dict(authorization_model_id=mid,writes=dict(tuple_keys=ts[start:start+80])))
    def snap(expected):
        token=''; seen=set(); tuples=[]
        while True:
            params=dict(page_size=100,consistency='HIGHER_CONSISTENCY')
            if token:params['continuation_token']=token
            got=f.request(url,store+'/read',params)
            tuples.extend(f.unconditional_relationship(t['key']) for t in got.get('tuples',[]))
            token=got.get('continuation_token')
            if not token:break
            require(token not in seen,'repeated page');seen.add(token)
        key=lambda v:(v['object'],v['relation'],v['user'])
        require(sorted(tuples,key=key)==sorted(expected,key=key),'OpenFGA snapshot')
        check=f.check(url,store,mid)
        require(type(check.get('allowed'))==bool,'OpenFGA response')
        return dict(tuples=sorted(tuples,key=key),allowed=check['allowed'])
    before=snap(ts)
    require(before['allowed'],'OpenFGA initial')
    f.request(url,store+'/write',dict(authorization_model_id=mid,deletes=dict(tuple_keys=[f.TEMPORARY_ACCESS])))
    after=snap(ts[1:])
    return dict(store=store,model_id=mid,before=before,after=after)
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--openfga',type=Path,required=True)
    ap.add_argument('--dest',type=Path,required=True)
    a=ap.parse_args(); binary=a.openfga.resolve()
    digest=hashlib.sha256(binary.read_bytes()).hexdigest()
    a.dest.mkdir(parents=True,exist_ok=False)
    def log(name,row):
        with (a.dest/(name+'.jsonl')).open('a',encoding='utf8') as out:
            print(json.dumps(row,separators=(',',':')),file=out)
    log('metadata',dict(utc=datetime.now(timezone.utc).isoformat(),python=platform.python_version(),
        casbin=importlib.metadata.version('casbin'),simpleeval=importlib.metadata.version('simpleeval'),
        openfga_sha256=digest,model=f.MODEL))
    for n in range(1,5):
        for bits in product('01',repeat=n*2):
            s=''.join(bits)
            log('small',dict(state=s,**role_test(s)))
        print('Casbin complete',n,flush=True)
    with f.local_openfga(binary) as url:
        for n,tag,s in designs():
            ca=role_test(s);fg=fga_test(url,s)
            log('large',dict(n=n,kind=tag,state=s,casbin=ca,openfga=fg))
            require(ca['after']['allowed']==fg['after']['allowed'],'engine disagreement')
            if tag=='control':print('Both engines complete',n,flush=True)
if __name__=='__main__':main()
