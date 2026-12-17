"""Post hoc decomposition for two gaps. All identities checked using integers."""
import csv,json,sys
from pathlib import Path
base=Path(__file__).resolve().parent
if not __debug__:raise RuntimeError('Run without -O.')
def check(folder):
    graphs=json.loads((base/'design.json').read_text())
    data={k:{} for k in graphs}
    with (base/'run1.jsonl').open() as f:
        next(f)
        for line in f:
            x=json.loads(line);data[x['template']][int(x['state'],2)]=int(x['fg']['after']['check']['allowed'])
    rows=[]
    with (folder/'two_gaps.csv').open() as fp:
        for r in csv.DictReader(fp):
            graph=r['graph'];seq=graphs[graph].split()
            i,j=(128>>seq.index(e) for e in r['hidden'].split('+'))
            a=data[graph]
            piv=lambda b:sum(a[x|b]-a[x] for x in a if not x&b)
            ki,kj=piv(i),piv(j)
            ands=ors=single=0
            for x in a:
                if x&(i|j):continue
                cube=(a[x],a[x|i],a[x|j],a[x|i|j])
                if cube==(0,0,0,1):ands+=1
                elif cube==(0,1,1,1):ors+=1
                elif cube in [(0,0,1,1),(0,1,0,1)]:single+=1
                else:assert len(set(cube))==1
            delta=ands-ors
            assert ki+kj==2*(ands+ors+single)
            assert int(r['coverage_count'])*2==128-ki-kj
            assert int(r['certified'])==int(r['denied'])-ki-kj-delta
            assert 4*int(r['retained'])==sum(a.values())-ki-kj+delta
            rows.append(dict(graph=graph,hidden=r['hidden'],pivotal_first=ki,pivotal_second=kj,both_needed=ands,either_suffices=ors,one_matters=single,interaction=delta))
    assert len(rows)==168
    with (folder/'interaction.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader();w.writerows(rows)
    print('PASS post hoc two-gap identities on all 168 pairs')
if __name__=='__main__':check(Path(sys.argv[1]))

