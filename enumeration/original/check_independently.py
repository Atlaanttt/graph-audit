"""Re-analyze measured Boolean outcomes without importing the evaluator.
Given a full state and a visibility mask, group measured decisions by the observed view.
A second grouping (hide just one fact) checks which coordinates can flip decisions.
"""
from pathlib import Path
from itertools import product
from collections import Counter,defaultdict
import argparse, json, csv, hashlib

def require(test,report):
    if not test:
        raise ValueError(report)

def audit(folder):
    raw=json.loads((folder/"full_states.json").read_text(encoding="utf-8"))
    output={}
    for n in range(1,5):
        rows=[r for r in raw["runs"] if r["teams"]==n]
        require(len(rows)==len({r['state'] for r in rows})==4**n,"missing states")
        width=n*2
        classes=defaultdict(lambda:[set(),set()])
        measured={}
        labels=['member_'+letter if k==0 else 'grant_'+letter
                for letter in "ABCD"[:n] for k in [0,1]]
        for run in rows:
            require(run["before"]["check"]["allowed"] is True,run["state"])
            # Read the post-event links directly, rather than using a generated state label.
            edges=set()
            for t in run['after']['relationships']:
                if t['relation']=='member' and t['user']=='user:employee':
                    edges.add('member_'+t['object'].split(':')[1])
                elif t['relation']=='team' and t['object']=='document:report':
                    edges.add('grant_'+t['user'].split(':')[1])
                else:
                    raise ValueError(t)
            state="".join("1" if tag in edges else "0" for tag in labels)
            require(state==run['state'] and edges<=set(labels),state)
            status=run['after']['check']['allowed']
            measured[state]=status
            for m in range(1<<width):
                v=''.join('?' if m>>i&1 else x for i,x in enumerate(state))
                classes[v][int(status)].add(state)
        require(len(classes)==9**n,"view count")
        with (folder/f"views_{n}.csv").open(encoding="utf-8-sig",newline='') as inp:
            table={r['view']:r for r in csv.DictReader(inp)}
        require(classes.keys()==table.keys(),"coverage")
        c=Counter()
        for v,(no,yes) in classes.items():
            row=table[v]
            name="UNKNOWN" if no and yes else ("RETAINED" if yes else "REVOKED")
            c[name]+=1
            if '?' in v:c['partial_'+name]+=1
            require(name==row['oracle']==row['path_audit']==row['bounds'],v)
            require((len(no),len(yes))==(int(row['deny']),int(row['allow'])),v)
            if no: require(row['witness_deny'] in no, v)
            if yes: require(row['witness_allow'] in yes, v)
            src=all(v[j::2]=='?'*n or '?' not in v[j::2] for j in (0,1))
            require(src==bool(int(row["per_source_mask"])), v)
            if src and '?' in v:c['whole_'+name]+=1
            if name=='UNKNOWN':
                relevant=set()
                # Find pairs that agree outside i by projecting onto the other coordinates.
                for i,tag in enumerate(labels):
                    if v[i]!='?':continue
                    if {q[:i]+q[i+1:] for q in no} & {q[:i]+q[i+1:] for q in yes}:
                        relevant.add(tag)
                require(relevant==set(row['certificate'].split(',')),v)
                c['relevant_unknown_facts']+=len(relevant)
                c['unknown_facts_in_ambiguous_views']+=v.count('?')
                if len(relevant)<v.count('?'):c["ambiguous_with_irrelevant_facts"]+=1
            else:
                chosen=set(row['certificate'].replace('+',',').split(','))
                ev=''.join(v[i] if tag in chosen else '?' for i,tag in enumerate(labels))
                ref=1 if name=='RETAINED' else 0
                require(not classes[ev][1-ref],v)
                for tag in chosen:
                    i=labels.index(tag)
                    less=ev[:i]+'?'+ev[i+1:]
                    require(all(classes[less]),"non-minimal evidence "+v)
                c["minimal_certificates"]+=1
        expected={'RETAINED':9**n-8**n, 'REVOKED':5**n, 'UNKNOWN':8**n-5**n,
                  'partial_RETAINED':9**n-8**n-4**n+3**n,'partial_REVOKED':5**n-3**n,
                  'partial_UNKNOWN':8**n-5**n, 'whole_RETAINED':0, 'whole_REVOKED':2,
                  'whole_UNKNOWN':2**(n+1)-1}
        for k,val in expected.items():
            require(c[k]==val, (k,val,c[k]))
        output[str(n)]=dict(full=len(rows),views=len(classes),pairs=16**n,
                            counts={k:c[k] for k in sorted(set(c)|set(expected))})
    return output

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--save",type=Path)
    args=parser.parse_args()
    data=json.dumps(audit(args.folder),indent=2)+"\n"
    if args.save:args.save.write_text(data,encoding="utf-8")
    print(data)

