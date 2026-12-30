"""Bounded autonomous acquisition from an explicitly authorized local corpus."""
import argparse
import json
from pathlib import Path
from julius.core import require
from julius.knowledge_sources import Corpus
from julius.knowledge_store import KnowledgeStore, read_state
from julius.knowledge import summary, catalog, agenda, query

DEFAULT=Path(__file__).resolve().parent/'knowledge_demo'/'manifest.json'


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='command',required=True)
    run=sub.add_parser('run',help='acquire selected evidence without further prompts')
    run.add_argument('checkpoint',type=Path)
    run.add_argument('--manifest',type=Path,default=DEFAULT)
    run.add_argument('--steps',type=int,default=32)
    run.add_argument('--seconds',type=int,default=60)
    run.add_argument('--mode',choices=('active','random','scheduled'))
    run.add_argument('--seed',type=int)
    run.add_argument('--focus',action='append')
    run.add_argument('--append',action='store_true')
    for name in ('status','trace','catalog','agenda','query','revoke'):
        cmd=sub.add_parser(name)
        cmd.add_argument('checkpoint',type=Path)
        if name=='query':
            cmd.add_argument('question')
        if name=='revoke':
            cmd.add_argument('source')
            cmd.add_argument('--reason',required=True)
    args=p.parse_args(argv)
    if args.command=='run':
        corpus=Corpus(args.manifest)
        require(args.checkpoint.resolve() not in corpus.paths | {corpus.manifest},'checkpoint overlaps source')
        with KnowledgeStore(args.checkpoint) as store:
            out=store.run(corpus,steps=args.steps,seconds=args.seconds,mode=args.mode,
                          seed=args.seed,focus=args.focus,append=args.append)
    elif args.command=='revoke':
        require(args.checkpoint.is_file(),'checkpoint missing')
        with KnowledgeStore(args.checkpoint) as store:
            out=store.revoke(args.source,args.reason)
    else:
        state=read_state(args.checkpoint)
        if args.command=='status': out=summary(state)
        elif args.command=='catalog': out=list(catalog(state).values())
        elif args.command=='agenda': out=agenda(state)
        elif args.command=='trace': out=state['trace']
        else: out=query(state,args.question)
    print(json.dumps(out,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False))


if __name__=='__main__':
    main()
