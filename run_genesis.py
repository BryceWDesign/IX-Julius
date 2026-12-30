"""Run a supervised local cognitive experiment with no prompts between steps."""
import argparse
import json
from pathlib import Path
import sys
from julius.core import require
from julius.genesis import MODES, MAX_STEPS, summary, forecast
from julius.genesis_aegis import World
from julius.genesis_store import Store


def world(path):
    p = Path(path)
    require(p.stat().st_size<=1_000_000, 'dataset size')
    return World(json.loads(p.read_bytes()))


def main():
    if len(sys.argv)>1 and sys.argv[1]=='research':
        from run_asc import main as research_main
        return research_main(sys.argv[2:])
    if len(sys.argv)>1 and sys.argv[1]=='knowledge':
        from run_knowledge import main as knowledge_main
        return knowledge_main(sys.argv[2:])
    if len(sys.argv)>1 and sys.argv[1]=='expansion':
        from run_expansion import main as expansion_main
        return expansion_main(sys.argv[2:])
    parser = argparse.ArgumentParser(description=__doc__, epilog='For heterogeneous spontaneous cognition: research --help; knowledge --help; expansion --help')
    cmd = parser.add_subparsers(dest='command', required=True)
    run = cmd.add_parser('run', help='initialize/resume, then think without prompts up to the budget')
    run.add_argument('dataset')
    run.add_argument('checkpoint')
    run.add_argument('--steps', type=int, default=24)
    run.add_argument('--seconds', type=int, default=60)
    run.add_argument('--per-source', type=int)
    run.add_argument('--mode', choices=MODES)
    run.add_argument('--seed', type=int)
    run.add_argument('--inherit', help='explicitly import representation weights from a previous GENESIS checkpoint')
    for name in ('status','trace','evaluate','predict'):
        p = cmd.add_parser(name)
        p.add_argument('checkpoint')
        if name=='evaluate':
            p.add_argument('dataset')
        if name=='predict':
            p.add_argument('source')
    args = parser.parse_args()
    if args.command=='run':
        require(Path(args.dataset).resolve()!=Path(args.checkpoint).resolve(), 'dataset is not checkpoint')
        inherited = None
        if args.inherit:
            require(Path(args.inherit).is_file() and Path(args.inherit).resolve()!=Path(args.checkpoint).resolve(),
                    'inherit checkpoint missing or same as destination')
            with Store(args.inherit) as previous:
                inherited = previous.load()
                require(inherited is not None, 'inherit checkpoint empty')
        with Store(args.checkpoint) as store:
            out = store.run(world(args.dataset), steps=args.steps, seconds=args.seconds, mode=args.mode,
                            per_source=args.per_source, seed=args.seed, inherit=inherited)
    else:
        require(Path(args.checkpoint).is_file(),'checkpoint missing')
        with Store(args.checkpoint) as store:
            state = store.load()
            require(state is not None, 'checkpoint not initialized')
            if args.command=='status':
                out = summary(state)
            elif args.command=='trace':
                out = state['trace']
            elif args.command=='predict':
                require(args.source in state['sources'], 'unknown source')
                from julius.curiosity import DOMAIN
                fit = forecast(state, state['sources'][args.source]['rows'])
                out = {'source': args.source, 'leader': fit['leader'],
                       'predictions': [{'input': x, 'probability': p,
                                        'answer': 1 if p>=.9 else 0 if p<=.1 else None}
                                       for x,p in zip(DOMAIN,fit['probabilities'])]}
            else:
                host = world(args.dataset)
                require(host.identity==state['dataset'], 'dataset changed')
                out = host.evaluate(state, lambda rows:forecast(state,rows))
    print(json.dumps(out, indent=2, sort_keys=True, allow_nan=False))


if __name__=='__main__':
    main()
