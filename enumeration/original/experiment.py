"""Finite check of an audit rule. No employee records or simulated observed frequencies.
Uses the same unmodified model, server wrapper, and Check as the original pilot.
Run with --openfga /path/to/openfga, or with --offline full_states.json.
"""
from pathlib import Path
from itertools import product
from datetime import datetime, timezone
from collections import Counter
import argparse, csv, hashlib, json, subprocess
from urllib.parse import urlencode
import document_access_openfga_pilot as engine

R, D, U = "RETAINED", "REVOKED", "UNKNOWN"
SIZES=(1,2,3,4)
EDGES = tuple(k+"_"+t for t in "ABCD" for k in ("member","grant"))
METHODS = ("visible", "all_known", "visible_or_wait", "path_audit", "bounds", "oracle")
def require(ok, message):
    if not ok:
        raise ValueError(message)

def assignments(alphabet, length):
    return ("".join(row) for row in product(alphabet, repeat=length))

def edges(n):
    return [row for c in "ABCD"[:n] for row in [
        dict(user=engine.USER, relation="member", object="team:"+c),
        dict(user="team:"+c, relation="team", object=engine.DOCUMENT)]]

def observed_execution(url, n, state):
    keys = [e for e,b in zip(edges(n),state) if b=="1"]
    store,mid = engine.setup_store(url, "verify-"+str(n)+"-"+state,
                                    [engine.TEMPORARY_ACCESS]+keys)
    before = engine.read_snapshot(url, store, mid)
    engine.request(url, store+"/write",dict(authorization_model_id=mid,
                       deletes=dict(tuple_keys=[engine.TEMPORARY_ACCESS])))
    after = engine.read_snapshot(url,store,mid)
    changes, token = [], ""
    for _ in range(10):
        params={"type":"document", "page_size":20}
        if token:
            params["continuation_token"]=token
        change = engine.request(url,store+"/changes?"+urlencode(params))
        rows = change.get("changes", [])
        changes.extend(rows)
        nxt=change.get("continuation_token")
        if not rows or not nxt or token==nxt:
            break
        token=nxt
    else:
        raise ValueError("Change stream did not end")
    require(len(changes)==2+state[1::2].count("1"),"Unexpected document change count")
    deleted=[v for v in changes if v["operation"]=="TUPLE_OPERATION_DELETE"]
    return dict(teams=n,state=state,model_id=mid,store_id=store.split("/")[-1],before=before,after=after,deletions=deleted)

def verify_run(row):
    n, state = row['teams'],row['state']
    def norm(rs): return sorted(json.dumps(r,sort_keys=True) for r in rs)
    keys=[e for e,b in zip(edges(n),state) if b=="1"]
    require(norm(row['before']['relationships'])==norm(keys+[engine.TEMPORARY_ACCESS]), state)
    require(norm(row['after']['relationships'])==norm(keys), state)
    require(len(row['deletions'])==1 and row['deletions'][0]["operation"]=="TUPLE_OPERATION_DELETE" and engine.unconditional_relationship(
        row['deletions'][0]['tuple_key'])==engine.TEMPORARY_ACCESS,"Removal check")
    require(row['before']['check']['allowed'] is True and isinstance(
        row['after']['check']['allowed'],bool),"Bad decision")
    require(row['after']['check']['allowed']==any(state[i:i+2]=="11"
        for i in range(0,len(state),2)), "Engine vs Boolean rule")
    return R if row['after']['check']['allowed'] else D

def path_audit(view):
    """Only the view is available to this evaluator. No full state or oracle."""
    blocks, relevant = [], []
    for j in range(0,len(view),2):
        part=view[j:j+2]
        if part=="11":
            return R,"+".join(EDGES[j:j+2])
        if "0" in part:
            blocks.append(EDGES[j+part.index("0")])
        else:
            relevant.extend(EDGES[k] for k in [j,j+1] if view[k]=="?")
    if relevant:
        return U,",".join(relevant)
    return D,",".join(blocks)

def verify_view(answers,v):
    states = ["".join(words) for words in product(*("01" if bit=="?" else bit for bit in v))]
    positive=[s for s in states if answers[s]==R]
    negative=[s for s in states if answers[s]==D]
    oracle=U if positive and negative else R if positive else D
    status,certificate=path_audit(v)
    require(oracle==status, "Oracle mismatch "+v)
    # Independently check a proof by fixing just the certificate and testing every full state.
    if status==U:
        relevant={EDGES[i] for s in positive for i,b in enumerate(s)
                  if v[i]=="?" and b=="1" and answers[s[:i]+"0"+s[i+1:]]==D}
        require(relevant==set(certificate.split(",")), "Relevant facts "+v)
    else:
        cert=[EDGES.index(x) for x in certificate.replace("+",",").split(",")]
        require(all(v[i]==("1" if status==R else "0") for i in cert), "Invalid witness")
        require(all(answers[s]==status for s in answers if all(s[i]==v[i] for i in cert)),
                "Insufficient witness "+v)
    visible=answers[v.replace("?","0")]
    upper=answers[v.replace("?","1")]
    bounds=visible if upper==visible else U
    require(bounds==oracle,"Bound mismatch "+v)
    by_source=(len({x=="?" for x in v[::2]})==1 and len({x=="?" for x in v[1::2]})==1)
    return dict(view=v,unknown_bits=v.count("?"),per_source_mask=int(by_source),
                completions=len(states),allow=len(positive),deny=len(negative),
                visible=visible,all_known=U if "?" in v else visible,
                visible_or_wait=U if "?" in v and visible==D else visible,
                path_audit=status,bounds=bounds,oracle=oracle,certificate=certificate,
                witness_allow=next(iter(positive),""),witness_deny=next(iter(negative),""))

def stats(rows):
    counts={}
    for method in METHODS:
        c=Counter(r[method] for r in rows)
        counts[method]=dict(retained=c[R],revoked=c[D],unknown=c[U],
            justified=sum(r[method]==r['oracle']!=U for r in rows),
            unsupported_revocation=sum(r[method]==D and r['allow']>0 for r in rows),
            unsupported_retention=sum(r[method]==R and r['deny']>0 for r in rows),
            avoidable_unknown=sum(r[method]==U and r['oracle']!=U for r in rows))
    return dict(views=len(rows),pairs=sum(r['completions'] for r in rows),
                counts=counts)

def run():
    parser=argparse.ArgumentParser(description=__doc__)
    inp=parser.add_mutually_exclusive_group(required=True)
    inp.add_argument("--openfga",type=Path)
    inp.add_argument("--offline",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    opts=parser.parse_args()
    opts.out.mkdir(parents=True,exist_ok=True)
    if opts.openfga:
        binary=opts.openfga.resolve(strict=True)
        version=subprocess.check_output([str(binary),"version"],stderr=subprocess.STDOUT,
                                         text=True,timeout=15).strip()
        with engine.local_openfga(binary) as url:
            runs=[observed_execution(url,n,s) for n in SIZES for s in assignments("01",2*n)]
        data=dict(recorded_at_utc=datetime.now(timezone.utc).isoformat(),version=version,
            sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),
            model=engine.MODEL,consistency="HIGHER_CONSISTENCY",runs=runs)
        (opts.out/"full_states.json").write_text(json.dumps(data,indent=2),encoding="utf-8")
    else:
        data=json.loads(opts.offline.read_text(encoding="utf-8"))
    require(data["model"]==engine.MODEL,"Different model")
    require(len(data["runs"])==sum(4**n for n in SIZES),"Wrong number of complete states")
    result={}
    for n in SIZES:
        answers={r['state']:verify_run(r) for r in data['runs'] if r['teams']==n}
        require(set(answers)==set(assignments("01",2*n)),"Missing states")
        views=[verify_view(answers,v) for v in assignments("01?",2*n)]
        with (opts.out/("views_"+str(n)+".csv")).open('w',encoding="utf-8-sig",newline="") as f:
            writer=csv.DictWriter(f,fieldnames=list(views[0]))
            writer.writeheader()
            writer.writerows(views)
        result[str(n)]=dict(all=stats(views),incomplete=stats([v for v in views if v['unknown_bits']]),
            by_source=stats([v for v in views if v['per_source_mask']]),
            by_unknown_count={str(i):stats([v for v in views if v['unknown_bits']==i])
                              for i in range(0,2*n+1)})
    result['unit']='Unique ternary observations in a finite policy model. No population weights.'
    (opts.out/"summary.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print("All recorded decisions and certificates verified.")
    for n in SIZES:
        print(n, result[str(n)]['all']['counts']['path_audit'])

if __name__=="__main__":
    run()
