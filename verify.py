"""Offline replication of the comparison. Run without -O."""
import sys,tempfile,subprocess,hashlib,json,csv,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
if not __debug__:raise RuntimeError('Run without -O')
root=Path(__file__).resolve().parent
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
for s in (root/'SHA256SUMS.txt').read_text().splitlines():
    digest,rel=s.split('  ',1)
    assert digest==sha(root/rel)
def run(*args):subprocess.run([sys.executable,'-B',*map(str,args)],check=True,cwd=root)
with tempfile.TemporaryDirectory() as td:
    t=Path(td)
    run('compare.py',t/'run')
    for f in (root/'results').glob('*'):assert sha(f)==sha(t/'run'/f.name)
    run('demo.py',t/'run',t/'report.html')
    assert sha(t/'report.html')==sha(root/'Graph_Audit_Demo_RU.html')
with (root/'results/pairs.csv').open() as f:pairs=list(csv.DictReader(f))[:10000]
assert sum(x['truth']=='1' and x['first_both']==x['recursive_doc']=='0' and x['scattered20']=='?' for x in pairs)==164
case=pairs[48]
assert (case['seed'],case['index'],case['user'],case['document'],case['scattered20_proof'])==('0','548','1531','18555','M1531.36 H36.180 H180.269 H269.384 F384.1855')
assert sum(x['truth']=='1' and x['scattered20']=='?' for x in pairs)==284
assert sum(x['scattered20']=='1' for x in pairs)==252
assert sum(x['scattered20']=='0' for x in pairs)==8920
print("PASS. Reproduced Table I inputs, disclosure counts and demonstration.")
if "--all" in sys.argv:
    run(root/"enumeration"/"verify.py")
    run(root/"simulation"/"verify.py")
