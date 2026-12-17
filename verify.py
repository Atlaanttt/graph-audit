"""Offline replication of the comparison. Run without -O."""
import sys,tempfile,subprocess,hashlib,json,csv
from paper_tables import build
from pathlib import Path
if not __debug__:raise RuntimeError('Run without -O')
root=Path(__file__).resolve().parent
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
for s in (root/'SHA256SUMS.txt').read_text().splitlines():
    digest,rel=s.split('  ',1)
    assert digest==sha(root/rel),rel
def run(*args):subprocess.run([sys.executable,'-B',*map(str,args)],check=True,cwd=root)
with tempfile.TemporaryDirectory() as td:
    t=Path(td)
    run('compare.py',t/'run')
    for f in (root/'results').glob('*'):
        assert f.read_text(encoding='utf8')==(t/'run'/f.name).read_text(encoding='utf8'), f.name
    run('demo.py',t/'run',t/'report.html')
    assert sha(t/'report.html')==sha(root/'Graph_Audit_Demo_RU.html')
    run('audit_tables.py', t/'validation')
    for f in (root/'validation').glob('*.csv'):
        assert sha(f)==sha(t/'validation'/f.name), f.name
with (root/'results/pairs.csv').open() as f:pairs=list(csv.DictReader(f))[:10000]
assert sum(x['truth']=='1' and x['first_both']==x['recursive_doc']=='0' and x['scattered20']=='?' for x in pairs)==164
case=pairs[48]
assert (case['seed'],case['index'],case['user'],case['document'],case['scattered20_proof'])==('0','548','1531','18555','M1531.36 H36.180 H180.269 H269.384 F384.1855')
assert sum(x['truth']=='1' and x['scattered20']=='?' for x in pairs)==284
assert sum(x['scattered20']=='1' for x in pairs)==252
assert sum(x['scattered20']=='0' for x in pairs)==8920
assert build()==json.loads((root/'tables.json').read_text(encoding='utf8'))
print("PASS. Reconstructed all six tables, disclosure counts, graph resampling and demonstration.")
if "--all" in sys.argv:
    run(root/"enumeration"/"verify.py")
    run(root/"simulation"/"verify.py")
