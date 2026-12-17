"""Offline reproduction of synthetic extension using the recorded environment."""
from pathlib import Path
import subprocess,tempfile,csv,sys,hashlib,json
if not __debug__:raise RuntimeError('Run without -O')
root=Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
if (root/'SHA256SUMS.txt').exists():
    for line in (root/'SHA256SUMS.txt').read_text().splitlines():
        digest,name=line.split('  ',1)
        assert sha(root/name)==digest,name
meta=json.loads((root/'results/provenance.json').read_text())
assert meta['plan']==sha(root/'PLAN.md') and meta['code']==sha(root/'simulate.py')
def run(cmd,*args):subprocess.run([sys.executable,'-B',str(root/cmd),*map(str,args)],check=True)
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as folder:
        d=Path(folder)/'results'
        run('simulate.py',d,4)
        run('inventory.py',d/'inventory.csv')
        run('fixed.py',d/'fixed.csv')
        run('summarize.py',d)
        for p in (root/'results').glob('*.csv'):assert sha(p)==sha(d/p.name),p
        print('PASS all reconstructed CSV files')
        run('engine.py',root/'engine.jsonl')
        run('third_check.py')
        print('PASS all corporate checks')

