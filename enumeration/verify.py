"""Offline replication. Run with Python 3.10 or later, without -O."""
from pathlib import Path
from zipfile import ZipFile
import argparse,csv,hashlib,json,re,shutil,subprocess,sys,tempfile
import xml.etree.ElementTree as ET
if not __debug__:raise RuntimeError('Run without -O.')
root=Path(__file__).resolve().parent
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def run(name,*options):
    x=subprocess.run([sys.executable,'-B',str(root/name),*map(str,options)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    if x.returncode:raise RuntimeError(x.stdout.decode(errors='replace'))
def compare(a,b):
    assert a.read_text(encoding='utf-8-sig')==b.read_text(encoding='utf-8-sig'),a
orig=root/'original'
with tempfile.TemporaryDirectory(prefix='audit-recheck-') as t:
    tmp=Path(t)
    for i,raw in enumerate([orig/'results/full_states.json',orig/'repeat_full_states.json']):
        dest=tmp/str(i)
        run('original/experiment.py','--offline',raw,'--out',dest)
        shutil.copyfile(raw,dest/'full_states.json')
        for file in ['summary.json']+['views_%s.csv'%n for n in range(1,5)]:
            compare(dest/file,orig/'results'/file)
        run('original/check_independently.py',dest,'--save',dest/'check.json')
        assert load(dest/'check.json')==load(orig/'independent.json')
    print('PASS. Reconstructed all views and certificates from both OpenFGA captures.')
    for name in ['patterns','experiments']:
        shutil.copytree(root/name,tmp/name)
    shutil.copytree(orig,tmp/'original')
    for name in ['patterns/check.py','experiments/analyze.py','experiments/weights.py']:
        run(tmp/name)
    for folder in ['patterns','experiments']:
        for file in (root/folder/'results').iterdir():
            compare(file,tmp/folder/'results'/file.name)
    print('PASS. Matched masks, denial counts, inventory test, both engines, controls and weights.')
with tempfile.TemporaryDirectory(prefix='graphs-') as folder:
    td=Path(folder)
    r=td/'results'
    run('nested/analyze.py',r)
    run('nested/independent.py',r/'two_gaps.csv')
    run('nested/pair_check.py',r)
    for f in (root/'nested/results').glob('*.csv'):compare(f,r/f.name)
    assert (root/'nested/flat_reference.csv').read_bytes()==(orig/'results/views_4.csv').read_bytes()
    print("PASS. Six graph templates, 39,366 views, two runs per engine and 168 gap pairs.")
