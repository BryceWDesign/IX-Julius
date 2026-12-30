"""GENESIS research command line: no questions or assigned targets needed."""
import argparse
import json
from pathlib import Path
from julius.core import require
from julius.asc import MODES, summary
from julius.asc_world import World
from julius.asc_store import ResearchStore
from julius.asc_models import fit, output

ROOT=Path(__file__).resolve().parent


def load_world(path):
    p=Path(path)
    require(p.stat().st_size<=2_000_000,'corpus size')
    return World(json.loads(p.read_bytes()))


def main(argv=None):
    parser=argparse.ArgumentParser(prog='python -m julius genesis research',description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    run=sub.add_parser('run',help='start/resume spontaneous research')
    run.add_argument('checkpoint')
    run.add_argument('--corpus',default=str(ROOT/'example-asc.json'))
    run.add_argument('--steps',type=int,default=24)
    run.add_argument('--seconds',type=int,default=60)
    run.add_argument('--mode',choices=MODES)
    run.add_argument('--per-source',type=int)
    run.add_argument('--internal-limit',type=int)
    run.add_argument('--seed',type=int)
    run.add_argument('--append',action='store_true')
    run.add_argument('--capabilities',help='explicit read-only expansion checkpoint, pinned at initialization')
    for name in ('status','trace','discoveries','evaluate'):
        p=sub.add_parser(name);p.add_argument('checkpoint')
        if name=='evaluate':
            p.add_argument('--corpus',default=str(ROOT/'example-asc.json'))
    args=parser.parse_args(argv)
    if args.command=='run':
        require(Path(args.corpus).resolve()!=Path(args.checkpoint).resolve(),'corpus is not checkpoint')
        capabilities=None
        if args.capabilities:
            from julius.expansion_store import read_state
            require(Path(args.capabilities).resolve()!=Path(args.checkpoint).resolve(),'capability and research checkpoints must differ')
            capabilities=read_state(args.capabilities)['library']
        with ResearchStore(args.checkpoint) as store:
            result=store.run(load_world(args.corpus),steps=args.steps,seconds=args.seconds,mode=args.mode,
                             per_source=args.per_source,internal_limit=args.internal_limit,seed=args.seed,append=args.append,capabilities=capabilities)
    else:
        require(Path(args.checkpoint).is_file(),'checkpoint missing')
        with ResearchStore(args.checkpoint) as store:
            state=store.load();require(state is not None,'research checkpoint empty')
        if args.command=='status':
            result=summary(state)
        elif args.command=='trace':
            result=state['trace']
        elif args.command=='discoveries':
            result={name:{'kind':r['kind'],'origin':r['origin'],'discovery':r['discovery'],
                          'question':r.get('question'),'queries':r['queries'],'closed':r['closed']}
                    for name,r in state['sources'].items()}
        else:
            world=load_world(args.corpus)
            require(state['dataset']==world.identity,'corpus changed')
            result=world.score(state)
    print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False))


if __name__=='__main__':main()
