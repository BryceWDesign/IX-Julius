"""Induce typed concepts and transfer their hypotheses without executing generated code."""
import argparse,json
from pathlib import Path
from julius.understanding import solve,reuse
from julius.core import require

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='op',required=True)
    q=sub.add_parser('solve');q.add_argument('request',type=Path);q.add_argument('--checkpoint',type=Path);q.add_argument('--budget',type=int)
    q=sub.add_parser('transfer');q.add_argument('model',type=Path);q.add_argument('targets',type=Path)
    a=p.parse_args(argv)
    def load(path):
        require(path.is_file() and path.stat().st_size<=1_200_000,'input size')
        return json.loads(path.read_bytes())
    if a.op=='solve':
        request=load(a.request);require(type(request) is dict and set(request)=={'domain','train','targets'},'request fields')
        library=[]
        if a.checkpoint:
            from julius.unified_store import read_state
            library=read_state(a.checkpoint)['expansion']['library']
        r=solve(request['domain'],request['train'],request['targets'],library,a.budget)
    else:
        model=load(a.model)
        if type(model) is dict and 'model' in model:model=model['model']
        r=reuse(model,load(a.targets))
    print(json.dumps(r,indent=2,sort_keys=True,allow_nan=False))

if __name__=='__main__':main()
