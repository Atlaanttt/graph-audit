"""Count outcomes independently via transitive closure and grouping full decisions."""
from pathlib import Path
import itertools,json,csv,sys
base=Path(__file__).resolve().parent
def closure(edges,s):
    nodes=set(''.join(edges))
    mat={x:{x} for x in nodes}
    for edge,a in zip(edges,s):
        if a=='1':mat[edge[0]].add(edge[1])
    for i in sorted(nodes):
        for j in nodes:
            if i in mat[j]:mat[j].update(mat[i])
    return 'T' in mat['S']
def calc():
    for name,data in json.loads((base/'design.json').read_text()).items():
        edges=data.split()
        outcomes={''.join(x):closure(edges,x) for x in itertools.product('01',repeat=len(edges))}
        for m in itertools.product('01',repeat=len(edges)):
            if m.count('1')!=2:continue
            groups={}
            for s,a in outcomes.items():
                key=''.join(v for v,i in zip(s,m) if i=='0')
                groups.setdefault(key,[]).append(a)
            counts=[sum(all(t==a for t in z) for z in groups.values()) for a in (True,False)]
            yield (name,''.join(m),'+'.join(e for e,t in zip(edges,m) if t=='1'),*counts,sum(counts),sum(len(z) for z in groups.values() if not any(z)),sum(not t for t in outcomes.values()))
if __name__=='__main__':
    if len(sys.argv)==1:
        for rec in calc():print(*rec)
    else:
        with Path(sys.argv[1]).open() as f:
            for rec,r in zip(calc(),csv.DictReader(f),strict=True):
                assert tuple(map(str,rec))==tuple(r[k] for k in ['graph','mask','hidden','retained','revoked','coverage_count','certified','denied'])
        print('PASS independent closure and grouping for every two-gap placement.')

