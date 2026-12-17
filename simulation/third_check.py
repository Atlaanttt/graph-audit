"""Additional independent full-graph replay for the first large five-level graph."""
from simulate import *
import networkx as nx
def run_check():
    a,b,order,cl=generate(2,5,0)
    pairs=make_queries(2,5,0,a)
    with (ROOT/'results/events.csv').open() as f: rows=[x for x in csv.DictReader(f) if x['size']=='2' and x['levels']=='5' and x['seed']=='0']
    assert len(rows)==1000
    configs=[('intact',b)]
    for n,p,m in scenarios(b,order,cl):
        if p==20:
            configs.extend([(n+'_low',[s&~x for s,x in zip(b,m)]),(n+'_high',[s|x for s,x in zip(b,m)])])
    for n,z in configs:
        g=nx.DiGraph()
        g.add_nodes_from(range(65500))
        for i,frame in enumerate(z):
            for r,c in np.argwhere(frame):
                rid=int(r);target=10000+int(a[i][r,c])
                s,t=[(rid,target),(10000+rid,target),(target,10500+rid),(target,15500+rid)][i]
                g.add_edge(s,t)
        g.add_edges_from((10500+d//10,15500+d) for d in range(50000))
        assert nx.is_directed_acyclic_graph(g) and g.number_of_edges()==50000+sum(int(x.sum()) for x in z)
        for (u,t),r in zip(pairs.tolist(),rows,strict=True):
            assert int(r['user'])==u and int(r['doc'])==t
            actual=nx.has_path(g,u,15500+t)
            if n=='intact':expected=r['truth']=='1'
            else:
                mode,bound=n.split('_')
                s=r[mode+'20']
                expected=s=='1' if bound=='low' else s!='0'
            assert actual==expected
        print(n,g.number_of_nodes(),g.number_of_edges(),'1000 PASS')
if __name__=='__main__':run_check()

