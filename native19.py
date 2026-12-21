import sys,gzip
from pathlib import Path
from julius.live import parents
from julius.core import canonical
from study17 import run
from worlds19 import make,SEEDS

if __name__=='__main__':
    rev='--reverse' in sys.argv[4:]
    with parents(sys.argv[2:4]) as roots:
        sys.path[:0]=[str(roots[k]) for k in ('zero','vincent')]
        records={str(s):run(None,[make(s)[0]],rev) for s in (SEEDS[::-1] if rev else SEEDS)}
    with Path(sys.argv[1]).open('xb') as f:f.write(gzip.compress(canonical(records),mtime=0))
