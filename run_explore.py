"""Run the local demo or manage a persistent, bounded exploration."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from julius.curiosity import DOMAIN
from julius.exploration import Exploration
from julius.modes import create
from julius.core import require


def demo():
    def observe(name, x):
        return sum(x) % 2 if name == 'A' else int(x[0] + x[2] + x[5] >= 2)

    sources = {name: dict(known=[[x, observe(name, x)] for x in DOMAIN[::5]],
                          allowed=[x for i, x in enumerate(DOMAIN) if i % 5 in (1, 2, 3)])
               for name in ('A', 'B')}
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / 'demo.db'
        create(path)
        db = Exploration(path)
        db.switch('exploratory', db.status()['anchor'])
        first = db.start('demo', sources, 16, db.status()['anchor'])
        last = db.run('demo', observe)
        return dict(reason=last['reason'], trace=last['trace'],
                    models={k: [first['reports'][k]['models'], r['models']]
                            for k, r in last['reports'].items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest='action', required=True)
    actions.add_parser('demo')
    for name in ('start', 'show', 'answer'):
        sub = actions.add_parser(name)
        sub.add_argument('database')
        sub.add_argument('key')
        if name == 'start':
            sub.add_argument('request', type=Path)
        if name == 'answer':
            sub.add_argument('anchor')
            sub.add_argument('source')
            sub.add_argument('value', type=int, choices=(0, 1))
    args = parser.parse_args()
    if args.action == 'demo':
        result = demo()
    else:
        db = Exploration(args.database)
        if args.action == 'start':
            spec = json.loads(args.request.read_bytes())
            require(set(spec) == {'sources', 'limit'}, 'request fields')
            result = db.start(args.key, spec['sources'], spec['limit'], db.status()['anchor'])
        elif args.action == 'show':
            result = db.inspect(args.key)
        else:
            result = db.answer(args.key, args.anchor, args.source, args.value, db.status()['anchor'])
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
