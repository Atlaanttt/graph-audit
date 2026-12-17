from compare import *
def build(results,path):
    with (results/'pairs.csv').open() as f:records=list(csv.DictReader(f))[:10000]
    total=json.loads((results/'totals.json').read_text())
    out=[]
    for seed in range(20):
        a,b,order,cluster=generate(2,5,seed)
        m=next(x for n,r,x in scenarios(b,order,cluster) if n=='scattered' and r==20)
        for x in records[seed*500:(seed+1)*500]:
            u,t=int(x['user']),int(x['document'])
            ps,idx=paths(a,u,t)
            def node(z):
                typ,g,r=z
                return ('G' if typ in 'MH' else typ)+str(r)
            # The last row is always the file; append the known folder inheritance edge.
            rendered=[]
            for p in ps:
                nodes=['E'+str(u)]+[node(e) for e in p]
                state=''.join(('?' if m[j][r,c] else str(int(b[j][r,c]))) for j,r,c in map(idx.get,p))
                gold=''.join(str(int(b[j][r,c])) for j,r,c in map(idx.get,p))
                if nodes[-1].startswith('F'):
                    nodes.append('D'+str(t));state+='1';gold+='1'
                rendered.append([nodes,state,gold])
            out.append([u,t,x['truth'],x['scattered20'],rendered])
    assert len(out)==10000
    page=(root/'screen.html').read_text(encoding='utf8').replace('SYNTHETIC_DATA',json.dumps(out,separators=(',',':'))).replace('TOTAL_DATA',json.dumps(total,separators=(',',':')))
    path.write_bytes(page.encode('utf8'))
if __name__=='__main__':build(Path(sys.argv[1]),Path(sys.argv[2]))

